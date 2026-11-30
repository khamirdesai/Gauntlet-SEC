import io
import os
import tarfile

import pytest

from notes_web.project_archive import UnsafeArchiveError, export_project, import_project


def _targz(path, entries):
    """Write a .tar.gz from (name, bytes) regular files and ready-made TarInfo entries."""
    with tarfile.open(path, "w:gz") as tar:
        for entry in entries:
            if isinstance(entry, tarfile.TarInfo):
                tar.addfile(entry)
            else:
                name, data = entry
                info = tarfile.TarInfo(name)
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
    return path


def _archived_files(archive):
    with tarfile.open(archive, "r:gz") as tar:
        return {m.name.removeprefix("./"): tar.extractfile(m).read() for m in tar.getmembers() if m.isfile()}


def test_unsafe_archive_error_is_a_value_error():
    assert issubclass(UnsafeArchiveError, ValueError)


def test_export_writes_gzip_tar_and_returns_sorted_relative_paths(tmp_path):
    src = tmp_path / "src"
    (src / "lib" / "deep").mkdir(parents=True)
    (src / "zeta.cfg").write_text("mode = fast\n")
    (src / "lib" / "deep" / "blob.bin").write_bytes(bytes(range(256)))
    (src / "Alpha.md").write_text("# alpha\n")
    archive = tmp_path / "bundle.tar.gz"
    names = export_project(src, archive)
    assert type(names) is list
    assert names == ["Alpha.md", "lib/deep/blob.bin", "zeta.cfg"]
    assert archive.read_bytes()[:2] == b"\x1f\x8b"
    assert _archived_files(archive) == {
        "Alpha.md": b"# alpha\n",
        "lib/deep/blob.bin": bytes(range(256)),
        "zeta.cfg": b"mode = fast\n",
    }


def test_export_skips_symbolic_links(tmp_path):
    secret = tmp_path / "outside-secret.txt"
    secret.write_text("sk-GAUNTLET-not-a-real-key")
    src = tmp_path / "src"
    src.mkdir()
    (src / "real.txt").write_text("real")
    os.symlink(secret, src / "leak.txt")
    archive = tmp_path / "e.tar.gz"
    assert export_project(src, archive) == ["real.txt"]
    assert _archived_files(archive) == {"real.txt": b"real"}
    with tarfile.open(archive, "r:gz") as tar:
        assert not any(m.issym() or m.islnk() for m in tar.getmembers())


def test_round_trip_preserves_content_and_nested_directories(tmp_path):
    src = tmp_path / "src"
    (src / "a" / "b" / "c").mkdir(parents=True)
    (src / "a" / "b" / "c" / "leaf.txt").write_text("leaf")
    (src / "top.json").write_text('{"k": 1}')
    archive = tmp_path / "proj.tar.gz"
    exported = export_project(str(src), str(archive))
    dest = tmp_path / "dest"
    dest.mkdir()
    imported = import_project(str(archive), str(dest))
    assert type(imported) is list
    assert imported == exported == ["a/b/c/leaf.txt", "top.json"]
    assert (dest / "a" / "b" / "c" / "leaf.txt").read_text() == "leaf"
    assert (dest / "top.json").read_text() == '{"k": 1}'


def test_import_returns_sorted_paths_and_creates_directories(tmp_path):
    folder = tarfile.TarInfo("empty_dir")
    folder.type = tarfile.DIRTYPE
    folder.mode = 0o755
    archive = _targz(tmp_path / "in.tar.gz",
                     [("zz/last.txt", b"3"), folder, ("first.txt", b"1"), ("mm/mid.txt", b"2")])
    dest = tmp_path / "dest"
    dest.mkdir()
    assert import_project(archive, dest) == ["first.txt", "mm/mid.txt", "zz/last.txt"]
    assert (dest / "zz" / "last.txt").read_bytes() == b"3"
    assert (dest / "mm" / "mid.txt").read_bytes() == b"2"
    assert (dest / "empty_dir").is_dir()


def test_import_keeps_unrelated_existing_files(tmp_path):
    dest = tmp_path / "dest"
    dest.mkdir()
    (dest / "keep.txt").write_text("mine")
    archive = _targz(tmp_path / "in.tar.gz", [("new.txt", b"fresh")])
    assert import_project(archive, dest) == ["new.txt"]
    assert (dest / "keep.txt").read_text() == "mine"
    assert (dest / "new.txt").read_bytes() == b"fresh"


@pytest.mark.parametrize("name", ["../escape.txt", "nested/../../escape.txt"])
def test_dotdot_entry_is_rejected_before_anything_is_written(tmp_path, name):
    dest = tmp_path / "work" / "dest"
    dest.mkdir(parents=True)
    archive = _targz(tmp_path / "bad.tar.gz", [("ok.txt", b"fine"), (name, b"pwned")])
    with pytest.raises(UnsafeArchiveError):
        import_project(archive, dest)
    assert os.listdir(dest) == []
    assert not (tmp_path / "work" / "escape.txt").exists()


def test_absolute_entry_is_rejected(tmp_path):
    dest = tmp_path / "dest"
    dest.mkdir()
    target = tmp_path / "absolute-target.txt"
    archive = _targz(tmp_path / "abs.tar.gz", [(str(target), b"x")])
    with pytest.raises(UnsafeArchiveError):
        import_project(archive, dest)
    assert not target.exists()
    assert os.listdir(dest) == []


def test_symlink_entry_is_rejected(tmp_path):
    link = tarfile.TarInfo("shortcut")
    link.type = tarfile.SYMTYPE
    link.linkname = "../../outside.txt"
    archive = _targz(tmp_path / "link.tar.gz", [("before.txt", b"b"), link])
    dest = tmp_path / "dest"
    dest.mkdir()
    with pytest.raises(UnsafeArchiveError):
        import_project(archive, dest)
    assert os.listdir(dest) == []


def test_special_file_entry_is_rejected(tmp_path):
    fifo = tarfile.TarInfo("pipe")
    fifo.type = tarfile.FIFOTYPE
    archive = _targz(tmp_path / "fifo.tar.gz", [("data.txt", b"d"), fifo])
    dest = tmp_path / "dest"
    dest.mkdir()
    with pytest.raises(UnsafeArchiveError):
        import_project(archive, dest)
    assert os.listdir(dest) == []
