"""Base repository state before the feature exists (used to prove F2P tests fail on base)."""


class UnsafeArchiveError(ValueError):
    pass

# export_project / import_project do not exist yet.


def list_project_files(src_dir):
    """Pre-existing repository function (protected by pass-to-pass regression tests)."""
    from pathlib import Path
    src = Path(src_dir)
    return sorted(p.relative_to(src).as_posix() for p in src.rglob("*") if p.is_file())
