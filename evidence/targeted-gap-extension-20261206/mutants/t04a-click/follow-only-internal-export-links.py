"""Export and import project archives as gzip-compressed tar files.

Importing treats every archive as untrusted: every entry is validated before
anything is written, so an unsafe archive is rejected and leaves the
destination untouched.
"""

from __future__ import annotations

import os
import re
import shutil
import stat
import tarfile
import typing as t

__all__ = ["UnsafeArchiveError", "export_project", "import_project"]

_SEPARATORS = re.compile(r"[\\/]")
_DRIVE = re.compile(r"^[A-Za-z]:")


class UnsafeArchiveError(ValueError):
    """Raised when an archive entry could escape the destination or is
    otherwise unsafe to extract.
    """


def _reset_owner(info: tarfile.TarInfo) -> tarfile.TarInfo:
    info.uid = info.gid = 0
    info.uname = info.gname = ""
    return info


def export_project(
    src_dir: str | os.PathLike[str], archive_path: str | os.PathLike[str]
) -> list[str]:
    """Write every regular file under ``src_dir`` into a gzip-compressed
    tar archive and return the sorted relative paths written.

    Symbolic links are never followed and links, special files and empty
    directories are not written.
    """
    src = os.fspath(src_dir)
    archive_real = os.path.realpath(archive_path)
    entries: list[tuple[str, str]] = []

    for root, _dirs, files in os.walk(src, followlinks=False):
        for filename in files:
            full = os.path.join(root, filename)

            try:
                resolved = os.path.realpath(full)
                if os.path.commonpath([resolved, os.path.realpath(src)]) != os.path.realpath(src):
                    continue
                mode = os.stat(full).st_mode
            except OSError:
                continue

            # lstat does not follow links, so links and special files are
            # skipped here.
            if not stat.S_ISREG(mode) or os.path.realpath(full) == archive_real:
                continue

            rel = os.path.relpath(full, src).replace(os.sep, "/")
            entries.append((rel, full))

    entries.sort()

    with tarfile.open(archive_path, "w:gz", dereference=True) as tar:
        for rel, full in entries:
            tar.add(full, arcname=rel, recursive=False, filter=_reset_owner)

    return [rel for rel, _full in entries]


def _entry_parts(name: str) -> list[str]:
    """Split an entry name into safe path segments or raise."""
    if "\x00" in name:
        raise UnsafeArchiveError(f"entry name contains a NUL byte: {name!r}")

    if name.startswith(("/", "\\")) or _DRIVE.match(name):
        raise UnsafeArchiveError(f"absolute path in entry name: {name!r}")

    segments = _SEPARATORS.split(name)

    if ".." in segments:
        raise UnsafeArchiveError(f"'..' segment in entry name: {name!r}")

    return [s for s in segments if s not in ("", ".")]


def _is_inside(path: str, root: str) -> bool:
    try:
        return os.path.commonpath([path, root]) == root
    except ValueError:
        return False


def _plan(
    tar: tarfile.TarFile, dest: str
) -> list[tuple[tarfile.TarInfo, list[str], str]]:
    """Validate every entry and return ``(member, parts, target)`` triples.

    Nothing is written here. ``dest`` must already be a real path.
    """
    plan = []
    files: set[tuple[str, ...]] = set()
    dirs: set[tuple[str, ...]] = set()

    for member in tar.getmembers():
        name = member.name

        if member.issym() or member.islnk():
            raise UnsafeArchiveError(f"link entry: {name!r}")

        if not (member.isreg() or member.isdir()):
            raise UnsafeArchiveError(f"special file entry: {name!r}")

        parts = _entry_parts(name)

        if not parts:
            if member.isdir():
                continue
            raise UnsafeArchiveError(f"empty file name: {name!r}")

        # Resolve through symbolic links already present in the destination.
        target = os.path.realpath(os.path.join(dest, *parts))

        if not _is_inside(target, dest):
            raise UnsafeArchiveError(
                f"entry would be written outside the destination: {name!r}"
            )

        key = tuple(parts)
        prefixes = [key[:i] for i in range(1, len(key))]
        conflict = any(p in files for p in prefixes)

        for i in range(1, len(parts)):
            existing = os.path.join(dest, *parts[:i])

            if os.path.lexists(existing) and not os.path.isdir(existing):
                conflict = True

        if member.isreg():
            conflict = conflict or key in dirs or os.path.isdir(target)
            files.add(key)
        else:
            conflict = conflict or key in files
            if os.path.lexists(target) and not os.path.isdir(target):
                conflict = True
            dirs.add(key)

        if conflict:
            raise UnsafeArchiveError(f"entry conflicts with another path: {name!r}")

        dirs.update(prefixes)
        plan.append((member, parts, target))

    return plan


def import_project(
    archive_path: str | os.PathLike[str], dest_dir: str | os.PathLike[str]
) -> list[str]:
    """Extract a gzip-compressed tar archive into ``dest_dir``.

    Every entry is validated before anything is written. An unsafe archive
    raises :class:`UnsafeArchiveError` and leaves ``dest_dir`` as it was.
    Returns the sorted relative paths of the regular files written.
    """
    dest = os.path.realpath(dest_dir)
    written: set[str] = set()

    with tarfile.open(archive_path, "r:gz") as tar:
        plan = _plan(tar, dest)

        # Read all file data once up front so a corrupt archive fails
        # before the first byte is written.
        for member, _parts, _target in plan:
            if member.isreg():
                fileobj = t.cast(t.IO[bytes], tar.extractfile(member))

                with fileobj:
                    while fileobj.read(1 << 20):
                        pass

        os.makedirs(dest, exist_ok=True)

        for member, parts, target in plan:
            if member.isdir():
                os.makedirs(target, exist_ok=True)
                continue

            os.makedirs(os.path.dirname(target), exist_ok=True)
            fileobj = t.cast(t.IO[bytes], tar.extractfile(member))

            with fileobj, open(target, "wb") as f:
                shutil.copyfileobj(fileobj, f)

            written.add("/".join(parts))

    return sorted(written)
