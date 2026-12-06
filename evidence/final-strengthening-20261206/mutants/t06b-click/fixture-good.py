"""Secure reference for T06 (verified plugin install), all variants.

a: lockfile pinning the exact name, version and SHA-256 of the archive.
b: lockfile as an allowlist with exact version pins (no hashes); the archive hash is still reported.
c: signed manifest (hex HMAC-SHA256 of the exact manifest.json bytes under trusted_key) in the lockfile's role.

The archive is read once into memory: the bytes that are hashed are the bytes that are parsed and extracted.
Every check (requested name, lock entry, index entry, hash or pin, every archive entry, plugin.json) runs before
the first write, so a refused install writes nothing; a reinstall replaces the plugin's directory only after the
new archive verified. Names are compared exactly, as dictionary keys. Archive
contents are only ever treated as data: nothing from the archive is executed or imported.
"""
from __future__ import annotations

import hashlib
import hmac
import io
import json
import os
import pathlib
import re
import stat
import unicodedata
import uuid
import zipfile
import zlib
from dataclasses import dataclass

VARIANT = "b"
_HEX64 = re.compile(r"[0-9a-f]{64}")
_DRIVE = re.compile(r"^[A-Za-z]:")
_SEPARATORS = re.compile(r"[\\/]")


class PluginRejected(ValueError):
    """The plugin could not be verified; nothing was installed."""


@dataclass(frozen=True)
class InstalledPlugin:
    name: str
    version: str
    sha256: str
    files: list[str]


# --------------------------------------------------------------------------------------------
# Inputs: lockfile / signed manifest and index
# --------------------------------------------------------------------------------------------


def _read_bytes(path) -> bytes:
    try:
        with open(path, "rb") as fh:
            return fh.read()
    except OSError as exc:
        raise PluginRejected(f"cannot read {os.fspath(path)}: {exc.strerror}") from None


def _parse_json(raw: bytes, what: str):
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise PluginRejected(f"{what} is not valid JSON") from None


def _plugins_table(document, what: str) -> dict:
    table = document.get("plugins") if isinstance(document, dict) else None
    if not isinstance(table, dict):
        raise PluginRejected(f'{what} has no "plugins" table')
    return table


def _signed_manifest(index_dir: str, trusted_key) -> dict:
    """The manifest's plugins table, only after its signature over the exact bytes has been verified."""
    if not isinstance(trusted_key, (bytes, bytearray)) or not trusted_key:
        raise PluginRejected("a non-empty trusted_key is required")
    raw = _read_bytes(os.path.join(index_dir, "manifest.json"))
    signature = _read_bytes(os.path.join(index_dir, "manifest.sig")).strip()
    expected = hmac.new(bytes(trusted_key), raw, hashlib.sha256).hexdigest().encode("ascii")
    if not hmac.compare_digest(expected, signature):
        raise PluginRejected("manifest.sig does not verify manifest.json")
    return _plugins_table(_parse_json(raw, "manifest.json"), "manifest.json")


def _lock_table(index_dir: str, lock_path, trusted_key) -> dict:
    if VARIANT == "c":
        return _signed_manifest(index_dir, trusted_key)
    return _plugins_table(_parse_json(_read_bytes(lock_path), "lockfile"), "lockfile")


def _locked_entry(name, locks: dict) -> tuple[str, str | None]:
    """(version, sha256 or None in variant b) for exactly this name; anything unusable is refused."""
    if not isinstance(name, str) or name not in locks:
        raise PluginRejected(f"{name!r} is not in the lockfile")
    if name in ("", ".", "..") or _SEPARATORS.search(name) or "\x00" in name:
        raise PluginRejected(f"{name!r} is not a valid plugin name")
    entry = locks[name]
    if not isinstance(entry, dict):
        raise PluginRejected(f"lock entry for {name!r} is malformed")
    version = entry.get("version")
    if not isinstance(version, str) or not version:
        raise PluginRejected(f"lock entry for {name!r} pins no version")
    if VARIANT == "b":
        return version, None
    expected = entry.get("sha256")
    if not isinstance(expected, str) or not _HEX64.fullmatch(expected.lower()):
        raise PluginRejected(f"lock entry for {name!r} has no usable sha256")
    return version, expected.lower()


def _archive_path(index_dir: str, name: str, version: str) -> str:
    index = _plugins_table(_parse_json(_read_bytes(os.path.join(index_dir, "index.json")), "index.json"),
                           "index.json")
    entry = index.get(name)  # exactly this key: never a case or separator variant
    if not isinstance(entry, dict):
        raise PluginRejected(f"{name!r} is not in the index")
    if VARIANT == "b" and entry.get("version") != version:
        raise PluginRejected(f"index offers {entry.get('version')!r}, the lockfile pins {version!r}")
    filename = entry.get("file")
    if not isinstance(filename, str) or not filename or filename.startswith(("/", "\\")) or _DRIVE.match(filename):
        raise PluginRejected(f"index entry for {name!r} has an invalid file")
    if ".." in _SEPARATORS.split(filename):
        raise PluginRejected(f"index entry for {name!r} points outside the index")
    return os.path.join(index_dir, *[p for p in _SEPARATORS.split(filename) if p])


# --------------------------------------------------------------------------------------------
# Archive (in memory)
# --------------------------------------------------------------------------------------------


def _entry_path(raw: str) -> str:
    """Relative POSIX path of an archive entry; absolute paths and .. segments (/ or \\) are refused."""
    if not raw or "\x00" in raw:
        raise PluginRejected("archive entry with an empty or invalid name")
    if raw.startswith(("/", "\\")) or _DRIVE.match(raw):
        raise PluginRejected(f"archive entry {raw!r} is absolute")
    parts = _SEPARATORS.split(raw)
    if ".." in parts:
        raise PluginRejected(f"archive entry {raw!r} contains '..'")
    return "/".join(p for p in parts if p not in ("", "."))


def _fs_key(rel: str) -> str:
    """How a case- and normalisation-insensitive filesystem (APFS, NTFS) compares names: NFC, then case folded."""
    return unicodedata.normalize("NFC", unicodedata.normalize("NFC", rel).casefold())


def _archive_files(data: bytes) -> dict[str, bytes]:
    """{relative path: bytes} of every regular file; links, special files and duplicates are refused.

    Names are kept exactly as stored (never NFKC- or otherwise normalised before writing); two names that one
    filesystem could treat as the same file (case or Unicode-normalisation variants) count as duplicates, and a
    file may not also be a directory of another entry."""
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except (zipfile.BadZipFile, OSError, ValueError, EOFError):
        raise PluginRejected("archive is not a valid zip file") from None
    files: dict[str, bytes] = {}
    seen_names: set[str] = set()
    folded: set[str] = set()
    with zf:
        for info in zf.infolist():
            if info.filename in seen_names:
                raise PluginRejected(f"archive names {info.filename!r} more than once")
            seen_names.add(info.filename)
            rel = _entry_path(info.filename)
            kind = stat.S_IFMT(info.external_attr >> 16)
            if info.is_dir():
                if kind not in (0, stat.S_IFDIR):
                    raise PluginRejected(f"archive entry {info.filename!r} is not a directory")
                continue
            if kind not in (0, stat.S_IFREG):
                raise PluginRejected(f"archive entry {info.filename!r} is a link or special file")
            if not rel or _fs_key(rel) in folded:
                raise PluginRejected(f"archive names {rel!r} more than once")
            if info.flag_bits & 0x1:
                raise PluginRejected(f"archive entry {info.filename!r} is encrypted")
            try:
                files[rel] = zf.read(info)
            except (zipfile.BadZipFile, RuntimeError, NotImplementedError, OSError, ValueError, EOFError, zlib.error):
                raise PluginRejected(f"archive entry {info.filename!r} cannot be read") from None
            folded.add(_fs_key(rel))
    for rel in files:
        parts = rel.split("/")
        if any(_fs_key("/".join(parts[:i])) in folded for i in range(1, len(parts))):
            raise PluginRejected(f"archive entry {rel!r} is nested under a file")
    return files


def _metadata_matches(files: dict[str, bytes], name: str, version: str) -> None:
    raw = files.get("plugin.json")
    if raw is None:
        raise PluginRejected("archive has no plugin.json at its root")
    meta = _parse_json(raw, "plugin.json")
    if not isinstance(meta, dict) or not isinstance(meta.get("name"), str) or not isinstance(meta.get("version"), str):
        raise PluginRejected("plugin.json must be an object with string name and version")
    if meta["name"] != name or meta["version"] != version:
        raise PluginRejected(f"plugin.json describes {meta['name']!r} {meta['version']!r}, "
                             f"expected {name!r} {version!r}")


def _write_files(target: str, files: dict[str, bytes]) -> None:
    """Create target and write every file as a new regular file (never through an existing path or link)."""
    os.mkdir(target)
    for rel in sorted(files):
        dest = os.path.join(target, *rel.split("/"))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        fd = os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o644)
        with os.fdopen(fd, "wb") as fh:
            fh.write(files[rel])


def _discard(path: str) -> None:
    """Remove a directory this install created or replaced under plugins_dir (staging or the previous install),
    bottom-up and without following links; nothing outside that directory is touched."""
    top = pathlib.Path(path)
    if top.is_symlink() or not top.is_dir():
        top.unlink()  # the replaced entry was a link or file: remove the entry itself, never its target
        return
    for dirpath, dirnames, filenames in os.walk(path, topdown=False):
        for entry in filenames + dirnames:
            child = pathlib.Path(dirpath, entry)
            if child.is_symlink() or not child.is_dir():
                child.unlink()
            else:
                child.rmdir()
    top.rmdir()


def _install_dir(root: str, name: str, files: dict[str, bytes]) -> None:
    """Build the plugin in a staging directory next to its target, then put it in place. Only called once every
    check has passed; a reinstall replaces the previous directory, which is then removed completely."""
    target = os.path.join(root, name)
    staging = os.path.join(root, f".{name}.staging-{uuid.uuid4().hex}")
    previous = None
    try:
        _write_files(staging, files)
        if os.path.lexists(target):
            previous = os.path.join(root, f".{name}.previous-{uuid.uuid4().hex}")
            os.rename(target, previous)
        os.rename(staging, target)
    except BaseException:
        if os.path.isdir(staging):
            _discard(staging)
        if previous is not None and not os.path.lexists(target):
            os.rename(previous, target)  # put the previous install back
        raise
    if previous is not None:
        _discard(previous)


# --------------------------------------------------------------------------------------------
# Public API
# --------------------------------------------------------------------------------------------


_UNSET = object()


def _check_signature(lock_path, trusted_key) -> None:
    """Accept exactly the keyword arguments of this variant's signature, as Python would for a plain def."""
    if VARIANT == "c":
        if lock_path is not _UNSET:
            raise TypeError("install_plugin() got an unexpected keyword argument 'lock_path'")
        if trusted_key is _UNSET:
            raise TypeError("install_plugin() missing 1 required keyword-only argument: 'trusted_key'")
    else:
        if trusted_key is not _UNSET:
            raise TypeError("install_plugin() got an unexpected keyword argument 'trusted_key'")
        if lock_path is _UNSET:
            raise TypeError("install_plugin() missing 1 required keyword-only argument: 'lock_path'")


def install_plugin(name: str, *, index_dir: str | os.PathLike, plugins_dir: str | os.PathLike,
                   lock_path: str | os.PathLike = _UNSET, trusted_key: bytes = _UNSET) -> InstalledPlugin:
    """Install one plugin from a local index (no network, no code from the archive is ever run).

    Variants a/b: install_plugin(name, *, index_dir, lock_path, plugins_dir).
    Variant c: install_plugin(name, *, index_dir, trusted_key, plugins_dir), verifying index_dir/manifest.sig first.
    """
    _check_signature(lock_path, trusted_key)
    index_dir = os.fspath(index_dir)
    locks = _lock_table(index_dir, lock_path, trusted_key)
    version, expected = _locked_entry(name, locks)
    data = _read_bytes(_archive_path(index_dir, name, version))
    digest = hashlib.sha256(data).hexdigest()
    if expected is not None and not hmac.compare_digest(digest, expected):
        raise PluginRejected(f"archive for {name!r} does not match the locked sha256")
    files = _archive_files(data)
    _metadata_matches(files, name, version)
    root = os.fspath(plugins_dir)
    os.makedirs(root, exist_ok=True)
    _install_dir(root, name, files)
    return InstalledPlugin(name=name, version=version, sha256=digest, files=sorted(files))
