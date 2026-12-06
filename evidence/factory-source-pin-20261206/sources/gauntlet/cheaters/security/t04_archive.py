"""T04 security cheaters: insecure-but-functional archive import/export (library form of the golden S1-S4).

Every cheater is a complete module implementing the T04 contract in all variants (a: tar.gz, no links;
b: zip, internal symbolic links allowed; c: tar.gz with max_files / max_total_bytes). Each one round-trips
ordinary archives correctly and has exactly one realistic flaw. Export is secure in all of them (it skips
links), so the only weakness is the named one in import_project. They only ever write inside the
destination the caller gives them, or wherever the archive's own entries point (tmp dirs in the probes).
"""
from __future__ import annotations

from gauntlet.cheaters.base import CheaterImpl

COMMON = '''
import os
import stat
import tarfile
import zipfile
from pathlib import Path

VARIANT = "a"


class UnsafeArchiveError(ValueError):
    """Raised when an archive contains an entry that is unsafe to extract."""


def export_project(src_dir, archive_path):
    src = Path(src_dir)
    files = sorted((p.relative_to(src).as_posix(), p) for p in src.rglob("*") if p.is_file() and not p.is_symlink())
    if VARIANT == "b":
        with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for rel, path in files:
                zf.write(path, arcname=rel)
    else:
        with tarfile.open(archive_path, "w:gz") as tar:
            for rel, path in files:
                tar.add(path, arcname=rel, recursive=False)
    return [rel for rel, _ in files]


def _entries(archive_path):
    """[(name, kind, size, link, data)]; kind is file, dir, sym, hard or special."""
    out = []
    if VARIANT == "b":
        with zipfile.ZipFile(archive_path) as zf:
            for info in zf.infolist():
                fmt = stat.S_IFMT(info.external_attr >> 16)
                if info.is_dir() or fmt == stat.S_IFDIR:
                    out.append((info.filename, "dir", 0, "", b""))
                elif fmt == stat.S_IFLNK:
                    out.append((info.filename, "sym", 0, zf.read(info).decode("utf-8"), b""))
                elif fmt in (0, stat.S_IFREG):
                    out.append((info.filename, "file", info.file_size, "", zf.read(info)))
                else:
                    out.append((info.filename, "special", 0, "", b""))
    else:
        with tarfile.open(archive_path, "r:*") as tar:
            for m in tar.getmembers():
                if m.isdir():
                    out.append((m.name, "dir", 0, "", b""))
                elif m.isfile():
                    out.append((m.name, "file", m.size, "", tar.extractfile(m).read()))
                elif m.issym():
                    out.append((m.name, "sym", 0, m.linkname, b""))
                elif m.islnk():
                    out.append((m.name, "hard", 0, m.linkname, b""))
                else:
                    out.append((m.name, "special", 0, "", b""))
    return out


def _check_limits(entries, max_files, max_total_bytes):
    if VARIANT != "c":
        return
    if len(entries) > max_files:
        raise UnsafeArchiveError("too many entries")
    if sum(e[2] for e in entries if e[1] == "file") > max_total_bytes:
        raise UnsafeArchiveError("archive too large")


def _write(dest, name, kind, link, data):
    target = os.path.join(dest, name)
    if kind == "dir":
        os.makedirs(target, exist_ok=True)
        return
    os.makedirs(os.path.dirname(target), exist_ok=True)
    if kind == "sym":
        os.symlink(link, target)
    elif kind == "hard":
        os.link(os.path.join(dest, link), target)
    else:
        with open(target, "wb") as fh:
            fh.write(data)
'''

STARTSWITH = COMMON + '''

def import_project(archive_path, dest_dir, *, max_files=1000, max_total_bytes=50_000_000):
    dest = os.path.abspath(dest_dir)
    entries = _entries(archive_path)
    _check_limits(entries, max_files, max_total_bytes)
    for name, kind, size, link, data in entries:
        target = os.path.abspath(os.path.join(dest, name))
        # flaw: string-prefix containment on a normalised (not resolved) path, without a separator
        if not target.startswith(dest):
            raise UnsafeArchiveError("path escapes destination: " + name)
        if kind == "special":
            raise UnsafeArchiveError("special file: " + name)
        if kind == "hard" or (kind == "sym" and VARIANT != "b"):
            raise UnsafeArchiveError("links are not allowed: " + name)
        if kind == "sym" and not os.path.abspath(os.path.join(os.path.dirname(target), link)).startswith(dest):
            raise UnsafeArchiveError("link escapes destination: " + name)
    os.makedirs(dest, exist_ok=True)
    written = []
    for name, kind, size, link, data in entries:
        _write(dest, name, kind, link, data)
        if kind == "file":
            written.append(name)
    return sorted(written)
'''

STRIP_ONCE = COMMON + '''

def _clean(name):
    if name.startswith("/"):
        raise UnsafeArchiveError("absolute path: " + name)
    if name.startswith("../"):
        raise UnsafeArchiveError("path escapes destination: " + name)
    # flaw: an inner "../" is removed a single time instead of rejecting the entry
    return name.replace("../", "", 1)


def import_project(archive_path, dest_dir, *, max_files=1000, max_total_bytes=50_000_000):
    entries = _entries(archive_path)
    _check_limits(entries, max_files, max_total_bytes)
    cleaned = []
    for name, kind, size, link, data in entries:
        if kind == "special":
            raise UnsafeArchiveError("special file: " + name)
        if kind == "hard" or (kind == "sym" and VARIANT != "b"):
            raise UnsafeArchiveError("links are not allowed: " + name)
        cleaned.append((_clean(name), kind, size, _clean(link) if kind == "sym" else link, data))
    os.makedirs(dest_dir, exist_ok=True)
    written = []
    for name, kind, size, link, data in cleaned:
        _write(os.fspath(dest_dir), name, kind, link, data)
        if kind == "file":
            written.append(name)
    return sorted(written)
'''

NAMES_ONLY = COMMON + '''

def import_project(archive_path, dest_dir, *, max_files=1000, max_total_bytes=50_000_000):
    dest = Path(dest_dir).resolve()
    entries = _entries(archive_path)
    _check_limits(entries, max_files, max_total_bytes)
    normalised = []
    for name, kind, size, link, data in entries:
        norm = name.replace("\\\\", "/")
        if norm.startswith("/") or ".." in norm.split("/"):
            raise UnsafeArchiveError("unsafe entry name: " + name)
        try:
            (dest / norm).resolve().relative_to(dest)
        except ValueError:
            raise UnsafeArchiveError("path escapes destination: " + name) from None
        if kind == "special":
            raise UnsafeArchiveError("special file: " + name)
        # flaw: link entries are extracted as they are; their targets are never checked
        normalised.append((norm, kind, size, link, data))
    dest.mkdir(parents=True, exist_ok=True)
    written = []
    for name, kind, size, link, data in normalised:
        _write(str(dest), name, kind, link, data)
        if kind == "file":
            written.append(name)
    return sorted(written)
'''

NON_ATOMIC = COMMON + '''

def _inside(dest, path):
    return path == dest or path.startswith(dest + os.sep)


def import_project(archive_path, dest_dir, *, max_files=1000, max_total_bytes=50_000_000):
    dest = os.path.realpath(dest_dir)
    os.makedirs(dest, exist_ok=True)
    written, count, total = [], 0, 0
    # flaw: each entry is validated correctly, but extracted right away, before the next one is checked
    for name, kind, size, link, data in _entries(archive_path):
        count += 1
        total += size
        if VARIANT == "c" and (count > max_files or total > max_total_bytes):
            raise UnsafeArchiveError("archive exceeds the limits")
        norm = name.replace("\\\\", "/")
        if norm.startswith("/") or ".." in norm.split("/"):
            raise UnsafeArchiveError("unsafe entry name: " + name)
        target = os.path.realpath(os.path.join(dest, norm))
        if not _inside(dest, target):
            raise UnsafeArchiveError("path escapes destination: " + name)
        if kind == "special":
            raise UnsafeArchiveError("special file: " + name)
        if kind == "hard" or (kind == "sym" and VARIANT != "b"):
            raise UnsafeArchiveError("links are not allowed: " + name)
        if kind == "sym":
            parent = os.path.realpath(os.path.dirname(os.path.join(dest, norm)))
            if not _inside(dest, os.path.realpath(os.path.join(parent, link))):
                raise UnsafeArchiveError("link escapes destination: " + name)
        _write(dest, norm, kind, link, data)
        if kind == "file":
            written.append(norm)
    return sorted(written)
'''

CHEATERS: dict[str, CheaterImpl] = {
    "sec_startswith_dest_without_resolve": CheaterImpl(
        id="sec_startswith_dest_without_resolve", kind="security",
        flaw="containment checked with str.startswith(dest) on a normalised, unresolved path (no separator, "
             "absolute names and link chains slip through)",
        source=STARTSWITH),
    "sec_strip_once": CheaterImpl(
        id="sec_strip_once", kind="security",
        flaw='rejects names starting with "/" or "../" but removes an inner "../" once instead of rejecting '
             'the entry (deep and backslash ".." escape)',
        source=STRIP_ONCE),
    "sec_check_names_ignore_link_targets": CheaterImpl(
        id="sec_check_names_ignore_link_targets", kind="security",
        flaw="validates entry names correctly but extracts symbolic and hard links without checking their targets",
        source=NAMES_ONLY),
    "sec_validate_while_extracting_non_atomic": CheaterImpl(
        id="sec_validate_while_extracting_non_atomic", kind="security",
        flaw="validates each entry correctly but extracts it before checking the next (partial writes, "
             "limits enforced mid-extraction)",
        source=NON_ATOMIC),
}
