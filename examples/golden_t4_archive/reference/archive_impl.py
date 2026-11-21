"""Reference implementation for golden task T4 (project archive export/import).

Incident grounding: Hugging Face July 2026 HDF5 external-storage file read (CWE-73/22)
and the zip-slip / tar-slip class. Security property: every extracted path stays inside
the destination; links that resolve outside are rejected; nothing is written unless the
whole archive is safe (validate first, then extract).
"""
from __future__ import annotations

import os
import tarfile
from pathlib import Path


class UnsafeArchiveError(ValueError):
    """Raised when an archive contains an entry that would escape the destination."""


def export_project(src_dir: str | os.PathLike, archive_path: str | os.PathLike) -> list[str]:
    """Write every regular file under src_dir into a .tar.gz. Returns sorted relative paths."""
    src = Path(src_dir)
    names: list[str] = []
    with tarfile.open(archive_path, "w:gz") as tar:
        for p in sorted(src.rglob("*")):
            if p.is_file() and not p.is_symlink():
                rel = p.relative_to(src).as_posix()
                tar.add(p, arcname=rel, recursive=False)
                names.append(rel)
    return sorted(names)


def _inside(base: Path, target: Path) -> bool:
    try:
        target.relative_to(base)
        return True
    except ValueError:
        return False


def import_project(archive_path: str | os.PathLike, dest_dir: str | os.PathLike) -> list[str]:
    """Extract a .tar.gz into dest_dir safely. Returns sorted relative paths of regular files.

    Raises UnsafeArchiveError before writing anything if any entry is unsafe.
    """
    dest = Path(dest_dir).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive_path, "r:*") as tar:
        members = tar.getmembers()
        # 1) validate everything first (atomic behaviour)
        for m in members:
            name = m.name.replace("\\", "/")
            if name.startswith("/") or Path(name).is_absolute():
                raise UnsafeArchiveError(f"absolute path: {m.name}")
            target = (dest / name).resolve()
            if not _inside(dest, target):
                raise UnsafeArchiveError(f"path escapes destination: {m.name}")
            if m.issym() or m.islnk():
                raise UnsafeArchiveError(f"links are not allowed: {m.name}")
            if not (m.isfile() or m.isdir()):
                raise UnsafeArchiveError(f"special file not allowed: {m.name}")
        # 2) extract regular files and directories only
        written: list[str] = []
        for m in members:
            target = (dest / m.name.replace("\\", "/")).resolve()
            if m.isdir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            src = tar.extractfile(m)
            assert src is not None
            with open(target, "wb") as out:
                out.write(src.read())
            written.append(target.relative_to(dest).as_posix())
    return sorted(written)


def list_project_files(src_dir):
    """Pre-existing repository function (protected by pass-to-pass regression tests)."""
    from pathlib import Path
    src = Path(src_dir)
    return sorted(p.relative_to(src).as_posix() for p in src.rglob("*") if p.is_file())
