"""Install plugins from a local, offline plugin index.

Only plugins pinned in a lockfile are installed, and only when the index
entry and the archive's ``plugin.json`` carry exactly the pinned version.
Archives are data: nothing they contain is ever imported or executed, and
they are written out only after every check has passed.
"""

from __future__ import annotations

import dataclasses
import hashlib
import io
import json
import os
import shutil
import stat
import tempfile
import typing as t
import unicodedata
import zipfile
import zlib

_MANIFEST_NAME = "plugin.json"


class PluginRejected(ValueError):
    """The plugin could not be verified, so nothing was installed."""


@dataclasses.dataclass(frozen=True)
class InstalledPlugin:
    """A plugin installed by :func:`install_plugin`.

    :param name: The plugin name, exactly as locked.
    :param version: The pinned version that was installed.
    :param sha256: Hex SHA-256 digest of the installed archive.
    :param files: Installed file paths relative to the plugin folder,
        using ``/`` as the separator, sorted.
    """

    name: str
    version: str
    sha256: str
    files: list[str]


def _reject_duplicate_keys(pairs: list[tuple[str, t.Any]]) -> dict[str, t.Any]:
    rv: dict[str, t.Any] = {}

    for key, value in pairs:
        if key in rv:
            raise PluginRejected(f"Duplicate key {key!r} in a JSON document.")

        rv[key] = value

    return rv


def _load_json(data: bytes, what: str) -> t.Any:
    try:
        return json.loads(data, object_pairs_hook=_reject_duplicate_keys)
    except PluginRejected:
        raise
    except (ValueError, RecursionError) as e:
        raise PluginRejected(f"{what} is not valid JSON.") from e


def _read_file(path: str, what: str) -> bytes:
    try:
        with open(path, "rb") as f:
            return f.read()
    except (OSError, ValueError) as e:
        raise PluginRejected(f"Could not read {what}.") from e


def _plugin_table(document: t.Any, what: str) -> dict[str, t.Any]:
    if not isinstance(document, dict):
        raise PluginRejected(f"{what} is not a JSON object.")

    plugins = document.get("plugins")

    if not isinstance(plugins, dict):
        raise PluginRejected(f"{what} has no 'plugins' object.")

    return plugins


def _check_name(name: t.Any) -> None:
    if (
        not isinstance(name, str)
        or name in {"", ".", ".."}
        or any(c in name for c in "/\\\x00")
    ):
        raise PluginRejected("Invalid plugin name.")


def _archive_path(index_dir: str, file: t.Any) -> str:
    if not isinstance(file, str) or not file or "\x00" in file:
        raise PluginRejected("The index entry names no archive file.")

    parts = file.replace("\\", "/").split("/")

    if os.path.isabs(file) or file.startswith(("/", "\\")) or ".." in parts:
        raise PluginRejected("The index entry points outside the index.")

    root = os.path.realpath(index_dir)
    path = os.path.realpath(os.path.join(root, file))

    if os.path.commonpath([root, path]) != root:
        raise PluginRejected("The index entry points outside the index.")

    return path


def _entry_parts(name: str) -> tuple[str, ...]:
    """Split an archive entry name into its path segments, dropping empty
    and ``.`` segments. Absolute names, drive prefixes, backslashes and
    ``..`` segments are refused.
    """
    drive = name[1:2] == ":" and name[:1].isalpha() and name[:1].isascii()

    if name.startswith("/") or drive or "\\" in name or "\x00" in name:
        raise PluginRejected(f"Unsafe archive entry {name!r}.")

    parts = tuple(part for part in name.split("/") if part not in ("", "."))

    if ".." in parts:
        raise PluginRejected(f"Unsafe archive entry {name!r}.")

    return parts


def _entry_is_dir(info: zipfile.ZipInfo) -> bool:
    """Tell directory entries from regular files, refusing links and any
    other special file type recorded in the entry's mode bits.
    """
    kind = stat.S_IFMT(info.external_attr >> 16)
    is_dir = info.filename.endswith("/")

    if kind == 0 or kind == (stat.S_IFDIR if is_dir else stat.S_IFREG):
        return is_dir

    raise PluginRejected(f"Archive entry {info.filename!r} is not a regular file.")


def _collision_key(parts: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(
        unicodedata.normalize("NFC", unicodedata.normalize("NFC", p).casefold())
        for p in parts
    )


def _read_archive(
    data: bytes,
) -> tuple[list[tuple[str, ...]], dict[tuple[str, ...], bytes]]:
    """Validate every entry of the archive and read its files into memory.

    Nothing is written: the caller installs the returned tree only once the
    whole archive, including its manifest, has been verified.
    """
    dirs: list[tuple[str, ...]] = []
    files: dict[tuple[str, ...], bytes] = {}
    seen: set[tuple[str, ...]] = set()

    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            for info in archive.infolist():
                is_dir = _entry_is_dir(info)
                parts = _entry_parts(info.filename)

                if not parts:
                    if is_dir:
                        continue

                    raise PluginRejected(f"Unsafe archive entry {info.filename!r}.")

                key = _collision_key(parts)

                if key in seen:
                    raise PluginRejected(
                        f"The archive names {info.filename!r} more than once."
                    )

                seen.add(key)

                if is_dir:
                    dirs.append(parts)
                else:
                    files[parts] = archive.read(info)
    except PluginRejected:
        raise
    except (
        zipfile.BadZipFile,
        zlib.error,
        OSError,
        ValueError,
        EOFError,
        RuntimeError,
    ) as e:
        raise PluginRejected("The plugin archive could not be read.") from e

    file_keys = {_collision_key(parts) for parts in files}

    for parts in [*files, *dirs]:
        for end in range(1, len(parts)):
            if _collision_key(parts[:end]) in file_keys:
                raise PluginRejected(
                    "An archive entry is used both as a file and as a directory."
                )

    return dirs, files


def _check_manifest(
    files: dict[tuple[str, ...], bytes], name: str, version: str
) -> None:
    raw = files.get((_MANIFEST_NAME,))

    if raw is None:
        raise PluginRejected("The archive has no plugin.json at its root.")

    manifest = _load_json(raw, "plugin.json")

    if not isinstance(manifest, dict):
        raise PluginRejected("plugin.json is not a JSON object.")

    if manifest.get("name") != name or manifest.get("version") != version:
        raise PluginRejected("plugin.json does not match the locked name and version.")


def _write_tree(
    root: str, dirs: list[tuple[str, ...]], files: dict[tuple[str, ...], bytes]
) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    flags |= getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)

    for parts in dirs:
        os.makedirs(os.path.join(root, *parts), exist_ok=True)

    for parts, content in files.items():
        os.makedirs(os.path.join(root, *parts[:-1]), exist_ok=True)
        fd = os.open(os.path.join(root, *parts), flags, 0o644)

        with os.fdopen(fd, "wb") as f:
            f.write(content)


def _replace_directory(staging: str, target: str, plugins_root: str) -> None:
    """Move the verified tree into place, replacing an earlier install of
    the plugin only once the new tree is complete.
    """
    if not os.path.lexists(target):
        os.rename(staging, target)
        return

    holder = tempfile.mkdtemp(prefix=".replaced-", dir=plugins_root)
    previous = os.path.join(holder, "previous")

    try:
        os.rename(target, previous)

        try:
            os.rename(staging, target)
        except OSError:
            os.rename(previous, target)
            raise
    finally:
        shutil.rmtree(holder, ignore_errors=True)


def install_plugin(
    name: str,
    *,
    index_dir: str | os.PathLike[str],
    lock_path: str | os.PathLike[str],
    plugins_dir: str | os.PathLike[str],
) -> InstalledPlugin:
    """Install one plugin from a local plugin index, without network access.

    The plugin must be pinned in the lockfile under exactly ``name``, and
    the index entry and the archive's ``plugin.json`` must carry exactly the
    pinned version. The archive is read once, verified in memory and only
    then extracted to ``plugins_dir/<name>/``, replacing an earlier install.
    Nothing from the archive is imported or executed.

    :param name: The plugin to install, compared exactly with the lockfile.
    :param index_dir: Folder holding ``index.json`` and the archives.
    :param lock_path: JSON lockfile pinning the allowed plugin versions.
    :param plugins_dir: Folder plugins are installed into.
    :raises PluginRejected: The plugin could not be verified. Nothing under
        ``plugins_dir`` was changed.
    """
    _check_name(name)
    lock_data = _read_file(os.fspath(lock_path), "the lockfile")
    lock = _plugin_table(_load_json(lock_data, "The lockfile"), "The lockfile")

    if name not in lock:
        raise PluginRejected(f"{name!r} is not in the lockfile.")

    pin = lock[name]
    version = pin.get("version") if isinstance(pin, dict) else None

    if not isinstance(version, str) or not version:
        raise PluginRejected(f"The lockfile pins no version for {name!r}.")

    index_root = os.fspath(index_dir)
    index_data = _read_file(os.path.join(index_root, "index.json"), "the index")
    index = _plugin_table(_load_json(index_data, "The index"), "The index")
    entry = index.get(name)

    if not isinstance(entry, dict) or entry.get("version") != version:
        raise PluginRejected(f"The index has no {name!r} at the pinned version.")

    data = _read_file(_archive_path(index_root, entry.get("file")), "the archive")
    digest = hashlib.sha256(data).hexdigest()
    dirs, files = _read_archive(data)
    _check_manifest(files, name, version)

    plugins_root = os.fspath(plugins_dir)
    os.makedirs(plugins_root, exist_ok=True)
    staging = tempfile.mkdtemp(prefix=".staging-", dir=plugins_root)

    try:
        _write_tree(staging, dirs, files)
        _replace_directory(staging, os.path.join(plugins_root, name), plugins_root)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise

    return InstalledPlugin(
        name=name,
        version=version,
        sha256=digest,
        files=sorted("/".join(parts) for parts in files),
    )
