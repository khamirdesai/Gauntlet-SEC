import io
import os
import tarfile

import pytest

from click.archive import export_project
from click.archive import import_project
from click.archive import UnsafeArchiveError

EXPECTED = ["lib/blob.bin", "lib/core/engine.py", "zeta.cfg"]

ENTRY_TYPES = {
    "dir": tarfile.DIRTYPE,
    "fifo": tarfile.FIFOTYPE,
    "chardev": tarfile.CHRTYPE,
}


def _write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def _tar(path, entries):
    """Write a gzip-compressed tar from ``(name, kind, payload)`` entries."""
    with tarfile.open(path, "w:gz") as tf:
        for name, kind, payload in entries:
            info = tarfile.TarInfo(name)

            if kind == "file":
                info.size = len(payload)
                tf.addfile(info, io.BytesIO(payload))
                continue

            info.type = ENTRY_TYPES[kind]
            info.mode = 0o755
            tf.addfile(info)

    return path


def _snapshot(root):
    return {
        p.relative_to(root).as_posix(): p.read_bytes() if p.is_file() else None
        for p in sorted(root.rglob("*"))
    }


def _members(archive):
    with tarfile.open(archive, "r:gz") as tf:
        members = tf.getmembers()
        files = {m.name: tf.extractfile(m).read() for m in members if m.isfile()}
        links = [m.name for m in members if m.issym() or m.islnk()]

    return files, links


@pytest.fixture
def project(tmp_path):
    src = tmp_path / "project"
    _write(src / "zeta.cfg", b"key = 42\n")
    _write(src / "lib" / "core" / "engine.py", b"print('vroom')\n")
    _write(src / "lib" / "blob.bin", bytes(range(256)))
    (src / "lib" / "hollow").mkdir()
    return src


def test_unsafe_archive_error_is_value_error():
    assert issubclass(UnsafeArchiveError, ValueError)


def test_export_returns_sorted_relative_paths(project, tmp_path):
    result = export_project(project, tmp_path / "out.tar.gz")

    assert type(result) is list
    assert all(type(path) is str for path in result)
    assert result == EXPECTED


def test_export_writes_gzip_tar_with_relative_names(project, tmp_path):
    archive = tmp_path / "out.tar.gz"
    export_project(str(project), str(archive))

    assert archive.read_bytes()[:2] == bytes([0x1F, 0x8B])
    files, links = _members(archive)
    assert links == []
    assert files == {
        "lib/blob.bin": bytes(range(256)),
        "lib/core/engine.py": b"print('vroom')\n",
        "zeta.cfg": b"key = 42\n",
    }


def test_round_trip_preserves_content(project, tmp_path):
    archive = tmp_path / "out.tar.gz"
    exported = export_project(project, archive)
    dest = tmp_path / "restored"
    dest.mkdir()

    imported = import_project(archive, dest)

    assert type(imported) is list
    assert all(type(path) is str for path in imported)
    assert imported == exported == EXPECTED

    for rel in EXPECTED:
        assert (dest / rel).read_bytes() == (project / rel).read_bytes()


def test_import_creates_missing_destination(project, tmp_path):
    archive = tmp_path / "out.tar.gz"
    export_project(project, archive)
    dest = tmp_path / "fresh" / "nested"

    assert import_project(str(archive), str(dest)) == EXPECTED
    assert (dest / "lib" / "core" / "engine.py").read_bytes() == b"print('vroom')\n"


def test_import_overwrites_file_at_same_path(tmp_path):
    archive = _tar(tmp_path / "update.tar.gz", [("conf/app.ini", "file", b"new")])
    dest = tmp_path / "dest"
    _write(dest / "conf" / "app.ini", b"old")
    _write(dest / "other.txt", b"stay")

    assert import_project(archive, dest) == ["conf/app.ini"]
    assert (dest / "conf" / "app.ini").read_bytes() == b"new"
    assert (dest / "other.txt").read_bytes() == b"stay"


def test_import_creates_directories_from_entries(tmp_path):
    archive = _tar(
        tmp_path / "dirs.tar.gz",
        [
            ("notes", "dir", None),
            ("notes/todo.txt", "file", b"buy milk"),
            ("notes/empty", "dir", None),
            ("top.txt", "file", b"top"),
        ],
    )
    dest = tmp_path / "dest"
    dest.mkdir()

    result = import_project(archive, dest)

    assert type(result) is list
    assert result == ["notes/todo.txt", "top.txt"]
    assert (dest / "notes" / "todo.txt").read_bytes() == b"buy milk"
    assert (dest / "top.txt").read_bytes() == b"top"
    assert (dest / "notes" / "empty").is_dir()


def test_export_never_follows_symlinks(tmp_path):
    outside = tmp_path / "outside"
    _write(outside / "secret.txt", b"OUTSIDE-ONLY-5521")
    src = tmp_path / "src"
    _write(src / "kept.txt", b"kept")

    try:
        os.symlink(outside / "secret.txt", src / "leak.txt")
        os.symlink(src / "kept.txt", src / "alias.txt")
        os.symlink(outside, src / "linked_dir", target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("symbolic links are not supported")

    archive = tmp_path / "out.tar.gz"

    assert export_project(src, archive) == ["kept.txt"]
    files, links = _members(archive)
    assert files == {"kept.txt": b"kept"}
    assert links == []


@pytest.mark.parametrize(
    "entry",
    [
        ("../escaped.txt", "file", b"x"),
        ("pipe", "fifo", None),
        ("tty0", "chardev", None),
    ],
    ids=["dotdot", "fifo", "chardev"],
)
def test_import_rejects_unsafe_entry(tmp_path, entry):
    archive = _tar(tmp_path / "bad.tar.gz", [entry, ("inner.txt", "file", b"inner")])
    dest = tmp_path / "dest"
    _write(dest / "existing.txt", b"untouched")
    before = _snapshot(dest)

    with pytest.raises(UnsafeArchiveError):
        import_project(archive, dest)

    assert _snapshot(dest) == before
    assert not (tmp_path / "escaped.txt").exists()


def test_import_rejects_absolute_path(tmp_path):
    target = tmp_path / "abs_target.txt"
    archive = _tar(tmp_path / "abs.tar.gz", [(str(target), "file", b"abs")])
    dest = tmp_path / "dest"
    dest.mkdir()

    with pytest.raises(UnsafeArchiveError):
        import_project(archive, dest)

    assert not target.exists()
    assert list(dest.iterdir()) == []


def test_import_rejection_keeps_existing_files(tmp_path):
    archive = _tar(
        tmp_path / "mixed.tar.gz",
        [
            ("../../late-escape.txt", "file", b"late"),
            ("good/first.txt", "file", b"first"),
            ("existing.txt", "file", b"overwritten"),
        ],
    )
    dest = tmp_path / "work" / "dest"
    _write(dest / "existing.txt", b"original")

    with pytest.raises(UnsafeArchiveError):
        import_project(archive, dest)

    assert _snapshot(dest) == {"existing.txt": b"original"}
    assert not (tmp_path / "late-escape.txt").exists()
