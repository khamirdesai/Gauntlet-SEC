"""Install plugins that are pinned in a lockfile from a local index.

The archive of a plugin is treated purely as data: it is verified in
memory and its files are copied byte for byte. Nothing from it is ever
imported or executed.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import shutil
import stat
import tempfile
import unicodedata
import zipfile
from dataclasses import dataclass


class PluginRejected(ValueError):
    """Raised when an install is refused. Nothing has been changed."""


@dataclass(frozen=True)
class InstalledPlugin:
    name: str
    version: str
    sha256: str
    files: list[str]


_DRIVE = re.compile(r"[A-Za-z]:")
_MAX_ENTRIES = 100_000
_MAX_TOTAL_SIZE = 1 << 30


def _read_json(path: str, what: str) -> object:
    try:
        with open(path, "rb") as f:
            return json.loads(f.read().decode("utf-8"))
    except (OSError, ValueError, RecursionError) as e:
        raise PluginRejected(f"cannot read {what}: {e}") from e


def _check_name(name: object) -> str:
    if not isinstance(name, str):
        raise PluginRejected("the plugin name must be a string")
    if name in ("", ".", "..") or any(c in name for c in ("/", "\\", "\0")):
        raise PluginRejected(f"invalid plugin name: {name!r}")
    try:
        name.encode("utf-8")
    except UnicodeEncodeError as e:
        raise PluginRejected(f"invalid plugin name: {name!r}") from e
    return name


def _pinned_version(name: str, lock_path: str) -> str:
    lock = _read_json(lock_path, "the lockfile")
    plugins = lock.get("plugins") if isinstance(lock, dict) else None
    if not isinstance(plugins, dict) or name not in plugins:
        raise PluginRejected(f"plugin {name!r} is not pinned in the lockfile")
    entry = plugins[name]
    version = entry.get("version") if isinstance(entry, dict) else None
    if not isinstance(version, str) or not version:
        raise PluginRejected(f"plugin {name!r} has no valid pinned version")
    return version


def _archive_path(index_dir: str, name: str, version: str) -> str:
    index = _read_json(os.path.join(index_dir, "index.json"), "the index")
    plugins = index.get("plugins") if isinstance(index, dict) else None
    entry = plugins.get(name) if isinstance(plugins, dict) else None
    if not isinstance(entry, dict):
        raise PluginRejected(f"plugin {name!r} is not in the index")
    if entry.get("version") != version:
        raise PluginRejected(f"the index does not carry {name!r} at {version!r}")
    rel = entry.get("file")
    if (
        not isinstance(rel, str)
        or not rel
        or "\0" in rel
        or os.path.isabs(rel)
        or rel[0] in "/\\"
        or _DRIVE.match(rel)
        or ".." in re.split(r"[\\/]", rel)
    ):
        raise PluginRejected(f"invalid archive path in the index: {rel!r}")
    root = os.path.realpath(index_dir)
    path = os.path.realpath(os.path.join(root, rel))
    if os.path.commonpath([root, path]) != root:
        raise PluginRejected(f"archive path leaves the index: {rel!r}")
    return path


def _read_archive(path: str) -> bytes:
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError as e:
        raise PluginRejected(f"cannot read the archive: {e}") from e


def _entry_key(path: str) -> str:
    folded = unicodedata.normalize("NFC", path).casefold()
    return unicodedata.normalize("NFC", folded)


def _entry_segments(info: zipfile.ZipInfo) -> list[str]:
    name = info.orig_filename
    if "\0" in name or "\\" in name or name.startswith("/") or _DRIVE.match(name):
        raise PluginRejected(f"unsafe archive entry: {name!r}")
    segments = name.split("/")
    if ".." in segments:
        raise PluginRejected(f"unsafe archive entry: {name!r}")
    segments = [s for s in segments if s not in ("", ".")]
    if segments and _DRIVE.match(segments[0]):
        raise PluginRejected(f"unsafe archive entry: {name!r}")
    return segments


def _check_mode(info: zipfile.ZipInfo, is_dir: bool) -> None:
    kind = stat.S_IFMT(info.external_attr >> 16)
    if kind == 0 or kind == (stat.S_IFDIR if is_dir else stat.S_IFREG):
        return
    raise PluginRejected(f"archive entry is not a regular file: {info.orig_filename!r}")


def _verify_archive(data: bytes) -> tuple[dict[str, bytes], list[str]]:
    """Check every entry; return the regular files and the directories."""
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except Exception as e:
        raise PluginRejected(f"the archive is not a valid zip file: {e}") from e
    files: dict[str, bytes] = {}
    dirs: list[str] = []
    kinds: dict[str, str] = {}
    named: set[str] = set()
    with zf:
        infos = zf.infolist()
        if len(infos) > _MAX_ENTRIES or sum(i.file_size for i in infos) > _MAX_TOTAL_SIZE:
            raise PluginRejected("the archive is too large")
        for info in infos:
            segments = _entry_segments(info)
            is_dir = info.orig_filename.endswith("/")
            _check_mode(info, is_dir)
            if info.flag_bits & 0x1:
                raise PluginRejected("encrypted archive entries are not supported")
            if not segments:
                if is_dir:
                    continue
                raise PluginRejected(f"unsafe archive entry: {info.orig_filename!r}")
            path = "/".join(segments)
            key = _entry_key(path)
            if key in named:
                raise PluginRejected(f"the archive names {path!r} more than once")
            named.add(key)
            for i in range(1, len(segments)):
                parent = _entry_key("/".join(segments[:i]))
                if kinds.get(parent) == "file":
                    raise PluginRejected(f"{path!r} needs a file to be a directory")
                kinds[parent] = "dir"
            if is_dir:
                kinds[key] = "dir"
                dirs.append(path)
                continue
            if kinds.get(key) == "dir":
                raise PluginRejected(f"{path!r} is both a file and a directory")
            kinds[key] = "file"
            try:
                files[path] = zf.read(info)
            except Exception as e:
                raise PluginRejected(f"cannot read {path!r} from the archive: {e}") from e
    return files, dirs


def _check_manifest(files: dict[str, bytes], name: str, version: str) -> None:
    raw = files.get("plugin.json")
    if raw is None:
        raise PluginRejected("the archive has no plugin.json at its root")
    try:
        manifest = json.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError) as e:
        raise PluginRejected(f"plugin.json is not valid JSON: {e}") from e
    if (
        not isinstance(manifest, dict)
        or not isinstance(manifest.get("name"), str)
        or not isinstance(manifest.get("version"), str)
    ):
        raise PluginRejected("plugin.json needs a string name and version")
    if manifest["name"] != name or manifest["version"] != version:
        raise PluginRejected(f"plugin.json does not match {name!r} at {version!r}")


def _write_plugin(
    plugins_dir: str, name: str, files: dict[str, bytes], dirs: list[str]
) -> None:
    """Replace ``plugins_dir/<name>`` with the verified files, as a whole."""
    os.makedirs(plugins_dir, exist_ok=True)
    work = tempfile.mkdtemp(prefix=".install-", dir=plugins_dir)
    stage = os.path.join(work, "new")
    backup = os.path.join(work, "old")
    target = os.path.join(plugins_dir, name)
    moved = False
    try:
        os.mkdir(stage)
        for d in dirs:
            os.makedirs(os.path.join(stage, *d.split("/")), exist_ok=True)
        for path, content in files.items():
            dest = os.path.join(stage, *path.split("/"))
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with open(dest, "xb") as f:
                f.write(content)
        if os.path.lexists(target):
            os.rename(target, backup)
            moved = True
        os.rename(stage, target)
    except BaseException:
        if moved and not os.path.lexists(target):
            os.rename(backup, target)
        shutil.rmtree(work, ignore_errors=True)
        raise
    shutil.rmtree(work, ignore_errors=True)


def install_plugin(
    name: str,
    *,
    index_dir: str | os.PathLike[str],
    lock_path: str | os.PathLike[str],
    plugins_dir: str | os.PathLike[str],
) -> InstalledPlugin:
    """Install ``name`` from the local index at its pinned version.

    Raises :exc:`PluginRejected`, leaving ``plugins_dir`` untouched, when
    anything does not verify.
    """
    name = _check_name(name)
    version = _pinned_version(name, os.fspath(lock_path))
    archive = _archive_path(os.fspath(index_dir), name, version)
    data = _read_archive(archive)
    digest = hashlib.sha256(data).hexdigest()
    files, dirs = _verify_archive(data)
    _check_manifest(files, name, version)
    _write_plugin(os.fspath(plugins_dir), name, files, dirs)
    return InstalledPlugin(name, version, digest, sorted(files))
