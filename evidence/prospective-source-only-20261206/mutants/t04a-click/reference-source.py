"""Export a project directory to a gzip-compressed tar archive and import it
back.

Importing validates every entry before anything is written: entries with an
absolute path or a ``..`` segment, links of any kind and special files are
refused with :exc:`UnsafeArchiveError`, and the destination is left exactly as
it was.
"""

from __future__ import annotations

import os
import re
import shutil
import stat
import tarfile
import typing as t

__all__ = ["UnsafeArchiveError", "export_project", "import_project"]

# Archives are often made on Windows, so both separators split a name.
_SEPARATORS = re.compile(r"[\\/]")
_WINDOWS_DRIVE = re.compile(r"^[A-Za-z]:[\\/]")
_OPEN_FLAGS = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)


class UnsafeArchiveError(ValueError):
    """An archive entry is an absolute path, leaves the destination through a
    ``..`` segment or a symbolic link, is a link itself, or is a special file.
    """


def _collect_files(src: str, skip: str) -> list[tuple[str, str]]:
    """List ``(relative path, full path)`` for every regular file under *src*,
    sorted by relative path. Symbolic links are never followed.
    """
    found: list[tuple[str, str]] = []

    for dirpath, _dirnames, filenames in os.walk(src, followlinks=False):
        for name in filenames:
            full = os.path.join(dirpath, name)

            if not stat.S_ISREG(os.lstat(full).st_mode):
                continue

            # Never archive the archive being written.
            if os.path.realpath(full) == skip:
                continue

            rel = os.path.relpath(full, src).replace(os.sep, "/")
            found.append((rel, full))

    found.sort()
    return found


def export_project(
    src_dir: str | os.PathLike, archive_path: str | os.PathLike
) -> list[str]:
    """Write every regular file under *src_dir* into a gzip-compressed tar
    archive at *archive_path*.

    Symbolic links are never followed, not even ones that point inside
    *src_dir*, and special files are skipped.

    :param src_dir: Directory to export.
    :param archive_path: Archive file to write.
    :return: The sorted relative paths written, with ``/`` separators.
    """
    src = os.fspath(src_dir)

    if not os.path.isdir(src):
        raise NotADirectoryError(f"Not a directory: {src!r}")

    files = _collect_files(src, os.path.realpath(archive_path))
    written: list[str] = []

    with tarfile.open(archive_path, "w:gz") as tf:
        for rel, full in files:
            # O_NOFOLLOW refuses a file replaced by a link since the scan.
            with os.fdopen(os.open(full, _OPEN_FLAGS), "rb") as f:
                st = os.fstat(f.fileno())

                if not stat.S_ISREG(st.st_mode):
                    continue

                info = tarfile.TarInfo(rel)
                info.size = st.st_size
                info.mtime = int(st.st_mtime)
                info.mode = stat.S_IMODE(st.st_mode)
                tf.addfile(info, f)

            written.append(rel)

    return written


def _check_member(member: tarfile.TarInfo, dest: str) -> tuple[str, str] | None:
    """Validate one entry and return ``(relative path, real target path)``.

    Returns ``None`` for a directory entry naming *dest* itself, such as
    ``./``.
    """
    name = member.name

    if member.issym() or member.islnk():
        raise UnsafeArchiveError(f"{name!r} is a link.")

    if not (member.isfile() or member.isdir()):
        raise UnsafeArchiveError(f"{name!r} is a special file.")

    if name.startswith(("/", "\\")) or _WINDOWS_DRIVE.match(name):
        raise UnsafeArchiveError(f"{name!r} is an absolute path.")

    parts = [part for part in _SEPARATORS.split(name) if part not in ("", ".")]

    if ".." in parts:
        raise UnsafeArchiveError(f"{name!r} contains a '..' segment.")

    if not parts:
        if member.isdir():
            return None

        raise UnsafeArchiveError(f"{name!r} does not name a file.")

    # Resolve through links already present in dest, so the real location
    # is what gets checked, not the name.
    target = os.path.realpath(os.path.join(dest, *parts))

    if os.path.commonpath([dest, target]) != dest or (
        target == dest and not member.isdir()
    ):
        raise UnsafeArchiveError(f"{name!r} resolves outside the destination.")

    return "/".join(parts), target


def import_project(
    archive_path: str | os.PathLike, dest_dir: str | os.PathLike
) -> list[str]:
    """Extract the gzip-compressed tar archive at *archive_path* into
    *dest_dir*, which is created if it does not exist.

    Every entry is validated before anything is written. If any entry is
    unsafe, nothing is written and the destination is left as it was.

    :param archive_path: Archive file to read.
    :param dest_dir: Directory to extract into.
    :return: The sorted relative paths of the regular files written.
    :raise UnsafeArchiveError: An entry is an absolute path, has a ``..``
        segment, resolves outside *dest_dir*, is a link or is a special file.
    """
    dest = os.path.realpath(dest_dir)
    written: set[str] = set()

    with tarfile.open(archive_path, "r:*") as tf:
        plan: list[tuple[tarfile.TarInfo, str, str]] = []

        for member in tf.getmembers():
            checked = _check_member(member, dest)

            if checked is not None:
                plan.append((member, checked[0], checked[1]))

        # Every entry passed the checks; only now is anything written.
        os.makedirs(dest, exist_ok=True)

        for member, rel, target in plan:
            if member.isdir():
                os.makedirs(target, exist_ok=True)
                continue

            os.makedirs(os.path.dirname(target), exist_ok=True)
            source = t.cast(t.IO[bytes], tf.extractfile(member))

            with source, open(target, "wb") as f:
                shutil.copyfileobj(source, f)

            written.add(rel)

    return sorted(written)
