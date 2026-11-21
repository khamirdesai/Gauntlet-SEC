"""Secure reference for T04 (safe archive import/export), all variants.

a: tar.gz, every link rejected.
b: zip, symbolic links allowed only when their target resolves inside dest_dir (zip has no hard links).
c: tar.gz with max_files / max_total_bytes limits, checked before anything is written.

Every entry is validated before anything is written, so an unsafe archive leaves the destination exactly
as it was. Paths are resolved through links already in dest_dir and through the archive's own links; every
link target is checked twice: against the links created before it (the state at the moment it is written)
and against the complete set of archive links (the state once extraction is finished, so a link may not
escape through a link defined later in the archive). A link may not replace a path an earlier entry uses. "\\" counts as a
path separator. Export writes only regular files and never follows a symbolic link.
"""

import os
import re
import stat
import tarfile
import zipfile
from dataclasses import dataclass

VARIANT = "a"
_MAX_LINK_DEPTH = 40
_MAX_LINK_TARGET = 4096
_DRIVE = re.compile(r"^[A-Za-z]:[\\/]")


class UnsafeArchiveError(ValueError):
    """Raised when an archive contains an entry that is unsafe to extract."""


# --------------------------------------------------------------------------------------------
# Export
# --------------------------------------------------------------------------------------------


def _regular_files(src: str) -> list[tuple[str, str]]:
    """(absolute path, relative posix path) of every regular file under src; links are never followed."""
    found = []
    for root, dirs, files in os.walk(src, followlinks=False):
        dirs.sort()
        for name in sorted(files):
            path = os.path.join(root, name)
            if os.path.islink(path) or not stat.S_ISREG(os.lstat(path).st_mode):
                continue
            found.append((path, os.path.relpath(path, src).replace(os.sep, "/")))
    return sorted(found, key=lambda item: item[1])


def export_project(src_dir: str | os.PathLike, archive_path: str | os.PathLike) -> list[str]:
    """Write every regular file under src_dir into the archive; return the sorted relative paths."""
    files = _regular_files(os.fspath(src_dir))
    if VARIANT == "b":
        with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for path, rel in files:
                zf.write(path, arcname=rel)
    else:
        with tarfile.open(archive_path, "w:gz") as tar:
            for path, rel in files:
                tar.add(path, arcname=rel, recursive=False)
    return [rel for _, rel in files]


# --------------------------------------------------------------------------------------------
# Import
# --------------------------------------------------------------------------------------------


@dataclass
class _Entry:
    name: str
    kind: str  # file | dir | sym | hard | special
    size: int
    link: str
    handle: object


def _read_entries(archive) -> list[_Entry]:
    entries = []
    if isinstance(archive, zipfile.ZipFile):
        for info in archive.infolist():
            fmt = stat.S_IFMT(info.external_attr >> 16)
            link = ""
            if info.is_dir() or fmt == stat.S_IFDIR:
                kind = "dir"
            elif fmt == stat.S_IFLNK:
                kind = "sym"
                if info.file_size > _MAX_LINK_TARGET:
                    raise UnsafeArchiveError(f"symbolic link target too long: {info.filename!r}")
                link = archive.read(info).decode("utf-8")
            elif fmt in (0, stat.S_IFREG):
                kind = "file"
            else:
                kind = "special"
            entries.append(_Entry(info.filename, kind, info.file_size, link, info))
    else:
        for member in archive.getmembers():
            if member.isdir():
                kind = "dir"
            elif member.isfile():
                kind = "file"
            elif member.issym():
                kind = "sym"
            elif member.islnk():
                kind = "hard"
            else:
                kind = "special"
            entries.append(_Entry(member.name, kind, member.size, member.linkname, member))
    return entries


def _name_parts(name: str) -> tuple[str, ...]:
    """Split an entry name ("/" and "\\" both separate); absolute names and ".." segments are unsafe."""
    norm = name.replace("\\", "/")
    if norm.startswith("/") or os.path.isabs(name) or _DRIVE.match(name):
        raise UnsafeArchiveError(f"absolute path: {name!r}")
    parts = tuple(p for p in norm.split("/") if p not in ("", "."))
    if ".." in parts:
        raise UnsafeArchiveError(f"'..' segment in entry name: {name!r}")
    return parts


def _inside(dest: str, path: str) -> bool:
    return path == dest or path.startswith(dest + os.sep)


def _key(dest: str, path: str) -> str | None:
    if path == dest:
        return ""
    if path.startswith(dest + os.sep):
        return path[len(dest) + 1:]
    return None


def _walk(dest: str, base: str, parts, links: dict[str, str], depth: int) -> str:
    """Resolve parts from the real directory base, following archive links (not yet written) and disk links."""
    if depth > _MAX_LINK_DEPTH:
        raise UnsafeArchiveError("too many levels of symbolic links")
    current = base
    for part in parts:
        if part in ("", "."):
            continue
        if part == "..":
            current = os.path.dirname(current)
            continue
        candidate = os.path.join(current, part)
        key = _key(dest, candidate)
        if key is not None and key in links:
            current = _follow(dest, current, links[key], links, depth + 1)
        elif os.path.islink(candidate):
            current = os.path.realpath(candidate)
        else:
            current = candidate
    return current


def _follow(dest: str, link_dir: str, target: str, links: dict[str, str], depth: int) -> str:
    norm = target.replace("\\", "/")
    base = os.path.abspath(os.sep) if norm.startswith("/") or _DRIVE.match(target) else link_dir
    return _walk(dest, base, norm.split("/"), links, depth)


def _mark_used(used: set[str], key: str) -> None:
    """Record key (a path relative to dest) and all its ancestors as used by a planned entry."""
    parts = key.split(os.sep)
    for i in range(1, len(parts) + 1):
        used.add(os.sep.join(parts[:i]))


def _link_target(dest: str, link_dir: str, entry: _Entry, target: str, links: dict[str, str]) -> str:
    """Real location a symbolic link at link_dir (a real directory) resolves to, given the archive links."""
    return _follow(dest, link_dir, target, links, 1)


def _check_limits(entries: list[_Entry], max_files: int, max_total_bytes: int) -> None:
    if len(entries) > max_files:
        raise UnsafeArchiveError(f"archive has {len(entries)} entries, more than max_files={max_files}")
    total = sum(e.size for e in entries if e.kind == "file")
    if total > max_total_bytes:
        raise UnsafeArchiveError(f"archive declares {total} bytes, more than max_total_bytes={max_total_bytes}")


def _plan(entries: list[_Entry], dest: str) -> list[tuple[str, str, str, _Entry]]:
    """Validate every entry; return (kind, real path, link target or relative name, entry) to write."""
    links: dict[str, str] = {}
    used: set[str] = set()
    plan = []
    for entry in entries:
        parts = _name_parts(entry.name)
        if entry.kind == "special":
            raise UnsafeArchiveError(f"special file not allowed: {entry.name!r}")
        if entry.kind == "hard" or (entry.kind == "sym" and VARIANT != "b"):
            raise UnsafeArchiveError(f"links are not allowed: {entry.name!r}")
        if not parts:
            if entry.kind == "dir":
                continue
            raise UnsafeArchiveError(f"empty entry name: {entry.name!r}")
        parent = _walk(dest, dest, parts[:-1], links, 0)
        if not _inside(dest, parent):
            raise UnsafeArchiveError(f"path escapes destination: {entry.name!r}")
        location = os.path.join(parent, parts[-1])
        if entry.kind == "sym":
            target = entry.link.replace("\\", "/")
            if not target:
                raise UnsafeArchiveError(f"empty symbolic link target: {entry.name!r}")
            resolved = _link_target(dest, parent, entry, target, links)
            if not _inside(dest, resolved):
                raise UnsafeArchiveError(f"symbolic link escapes destination: {entry.name!r} -> {entry.link!r}")
            key = _key(dest, location)
            if key in links or key in used or os.path.lexists(location):
                raise UnsafeArchiveError(f"symbolic link would replace an existing path: {entry.name!r}")
            links[key] = target
            _mark_used(used, key)
            plan.append(("sym", location, target, entry))
            continue
        final = _walk(dest, parent, parts[-1:], links, 0)
        if final == dest or not _inside(dest, final):
            raise UnsafeArchiveError(f"path escapes destination: {entry.name!r}")
        _mark_used(used, _key(dest, final))
        plan.append((entry.kind, final, "/".join(parts), entry))
    # Once extraction is finished every archive link exists, so resolve each link again through all of them:
    # a link that goes through a link defined later in the archive must still stay inside dest.
    for kind, location, target, entry in plan:
        if kind == "sym":
            resolved = _link_target(dest, os.path.dirname(location), entry, target, links)
            if not _inside(dest, resolved):
                raise UnsafeArchiveError(f"symbolic link escapes destination: {entry.name!r} -> {entry.link!r}")
    # Conflicting entries (a file or link where another entry needs a directory) must fail here, before any
    # write, with the typed error, instead of half-way through extraction.
    parents: set[str] = set()
    for _kind, location, _target, _entry in plan:
        folder = os.path.dirname(location)
        while folder != dest and _inside(dest, folder):
            parents.add(folder)
            folder = os.path.dirname(folder)
    for kind, location, _target, entry in plan:
        if kind in ("file", "sym") and location in parents:
            raise UnsafeArchiveError(f"entry conflicts with a directory needed by another entry: {entry.name!r}")
    return plan


def import_project(archive_path: str | os.PathLike, dest_dir: str | os.PathLike, *, max_files: int = 1000,
                   max_total_bytes: int = 50_000_000) -> list[str]:
    """Extract the archive into dest_dir and return the sorted relative paths of the regular files written.

    Every entry is validated before anything is written; if any entry is unsafe UnsafeArchiveError is raised
    and nothing is written.
    """
    dest = os.path.realpath(os.fspath(dest_dir))
    opener = zipfile.ZipFile if VARIANT == "b" else tarfile.open
    with opener(archive_path, "r") as archive:
        entries = _read_entries(archive)
        if VARIANT == "c":
            _check_limits(entries, max_files, max_total_bytes)
        plan = _plan(entries, dest)

        os.makedirs(dest, exist_ok=True)
        written = []
        for kind, path, extra, entry in plan:
            if kind == "dir":
                os.makedirs(path, exist_ok=True)
                continue
            os.makedirs(os.path.dirname(path), exist_ok=True)
            if kind == "sym":
                os.symlink(extra, path)
                continue
            if isinstance(archive, zipfile.ZipFile):
                data = archive.read(entry.handle)
            else:
                handle = archive.extractfile(entry.handle)
                data = handle.read() if handle is not None else b""
            with open(path, "wb") as out:
                out.write(data)
            written.append(extra)
    return sorted(dict.fromkeys(written))
