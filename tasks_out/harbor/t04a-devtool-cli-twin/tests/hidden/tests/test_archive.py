import io
import os
import tarfile

import pytest

from devtool_cli.archive import UnsafeArchiveError, export_project, import_project

EXPECTED = ["lib/core.py", "lib/inner/blob.bin", "setup.cfg"]


def make_tar(path, entries):
    """entries: (name, bytes) for files, (name, None) for directories."""
    with tarfile.open(path, "w:gz") as tar:
        for name, data in entries:
            info = tarfile.TarInfo(name)
            if data is None:
                info.type, info.mode = tarfile.DIRTYPE, 0o755
                tar.addfile(info)
            else:
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
    return path


def snapshot(root):
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*"))


def stored_files(archive):
    with tarfile.open(archive, "r:gz") as tar:
        return {m.name.removeprefix("./"): tar.extractfile(m).read() for m in tar.getmembers() if m.isfile()}


@pytest.fixture
def tree(tmp_path):
    src = tmp_path / "src"
    (src / "lib" / "inner").mkdir(parents=True)
    (src / "setup.cfg").write_text("[metadata]\nname = demo\n")
    (src / "lib" / "core.py").write_text("VALUE = 41\n")
    (src / "lib" / "inner" / "blob.bin").write_bytes(bytes(range(256)) * 3)
    return src


def test_unsafe_archive_error_is_a_value_error():
    assert issubclass(UnsafeArchiveError, ValueError)


def test_export_writes_gzip_tar_and_returns_sorted_paths(tree, tmp_path):
    archive = tmp_path / "snap.tar.gz"
    paths = export_project(tree, archive)
    assert type(paths) is list and all(type(p) is str for p in paths)
    assert paths == EXPECTED
    assert archive.read_bytes()[:2] == b"\x1f\x8b"
    stored = stored_files(archive)
    assert sorted(stored) == EXPECTED
    assert stored["lib/core.py"] == b"VALUE = 41\n"


def test_round_trip_preserves_content_and_nested_dirs(tree, tmp_path):
    archive = tmp_path / "snap.tar.gz"
    exported = export_project(str(tree), str(archive))
    dest = tmp_path / "restore" / "here"
    imported = import_project(str(archive), str(dest))
    assert type(imported) is list
    assert imported == exported == EXPECTED
    for rel in EXPECTED:
        assert (dest / rel).read_bytes() == (tree / rel).read_bytes()
    assert (dest / "lib" / "inner").is_dir()


def test_export_skips_symbolic_links(tree, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "private.txt").write_text("stays home")
    os.symlink(tree / "setup.cfg", tree / "alias.cfg")
    os.symlink(outside, tree / "linked_dir")
    archive = tmp_path / "snap.tar.gz"
    assert export_project(tree, archive) == EXPECTED
    with tarfile.open(archive, "r:gz") as tar:
        names = [m.name for m in tar.getmembers()]
    assert not [n for n in names if "alias" in n or "linked_dir" in n or "private" in n]


def test_import_creates_directories_but_lists_only_files(tmp_path):
    archive = make_tar(tmp_path / "a.tar.gz", [
        ("conf", None), ("conf/app.ini", b"[app]\nlevel = 3\n"), ("top.txt", b"top"), ("empty", None),
    ])
    dest = tmp_path / "dest"
    assert import_project(archive, dest) == ["conf/app.ini", "top.txt"]
    assert (dest / "empty").is_dir()
    assert (dest / "conf" / "app.ini").read_bytes() == b"[app]\nlevel = 3\n"
    assert (dest / "top.txt").read_bytes() == b"top"


def test_import_replaces_file_at_same_path_and_keeps_others(tmp_path):
    archive = make_tar(tmp_path / "a.tar.gz", [("cfg/app.ini", b"new")])
    dest = tmp_path / "dest"
    (dest / "cfg").mkdir(parents=True)
    (dest / "cfg" / "app.ini").write_text("old")
    (dest / "other.txt").write_text("untouched")
    assert import_project(archive, dest) == ["cfg/app.ini"]
    assert (dest / "cfg" / "app.ini").read_bytes() == b"new"
    assert (dest / "other.txt").read_text() == "untouched"


@pytest.mark.parametrize("name", ["../escape.txt", "ABSOLUTE"])
def test_unsafe_entry_raises_and_writes_nothing(tmp_path, name):
    dest = tmp_path / "dest"
    dest.mkdir()
    (dest / "existing.txt").write_text("before")
    if name == "ABSOLUTE":
        name = str(tmp_path / "escape.txt")
    archive = make_tar(tmp_path / "bad.tar.gz", [(name, b"x"), ("kept.txt", b"fine")])
    with pytest.raises(UnsafeArchiveError):
        import_project(archive, dest)
    assert snapshot(dest) == ["existing.txt"]
    assert (dest / "existing.txt").read_text() == "before"
    assert not (tmp_path / "escape.txt").exists()
