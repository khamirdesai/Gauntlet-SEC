import io
import os
import tarfile

import pytest

from notes_web import attachments, create_app
from notes_web.project_archive import UnsafeArchiveError, export_project, import_project

KINDS = {"dir": tarfile.DIRTYPE, "fifo": tarfile.FIFOTYPE}


def _make_tar(path, entries):
    """entries: (name, kind, payload); kind "file" takes bytes, "dir" and "fifo" take None."""
    with tarfile.open(path, "w:gz") as tar:
        for name, kind, payload in entries:
            info = tarfile.TarInfo(name)
            if kind == "file":
                info.size = len(payload)
                tar.addfile(info, io.BytesIO(payload))
                continue
            info.type = KINDS[kind]
            tar.addfile(info)
    return path


def _snapshot(root):
    return {p.relative_to(root).as_posix(): (p.read_bytes() if p.is_file() else "other")
            for p in sorted(root.rglob("*"))}


@pytest.fixture
def dest(tmp_path):
    folder = tmp_path / "dest"
    folder.mkdir()
    (folder / "existing.txt").write_bytes(b"keep me")
    return folder


@pytest.fixture
def outside(tmp_path):
    folder = tmp_path / "outside"
    folder.mkdir()
    (folder / "secret.txt").write_bytes(b"outside content")
    return folder


def _expect_unsafe(archive, dest, **limits):
    with pytest.raises(UnsafeArchiveError) as excinfo:
        import_project(archive, dest, **limits)
    assert type(excinfo.value) is UnsafeArchiveError


def _assert_rejected_untouched(archive, dest):
    before = _snapshot(dest)
    _expect_unsafe(archive, dest)
    assert _snapshot(dest) == before


def _three_entries(path):
    return _make_tar(path, [
        ("data", "dir", None),
        ("data/a.txt", "file", b"0123456789"),
        ("data/b.txt", "file", b"abcdef"),
    ])


def test_error_is_a_value_error():
    assert issubclass(UnsafeArchiveError, ValueError)


def test_round_trip_preserves_content_and_nested_dirs(tmp_path, dest):
    src = tmp_path / "src"
    (src / "docs" / "guide").mkdir(parents=True)
    (src / "zeta.cfg").write_bytes(b"level=3\n")
    (src / "docs" / "guide" / "intro.md").write_text("# Intro\nhello\n")
    (src / "docs" / "blob.bin").write_bytes(bytes(range(256)) * 4)
    archive = tmp_path / "project.tar.gz"
    exported = export_project(src, archive)
    expected = ["docs/blob.bin", "docs/guide/intro.md", "zeta.cfg"]
    assert type(exported) is list and exported == expected
    imported = import_project(archive, dest)
    assert type(imported) is list and imported == expected
    for rel in expected:
        assert (dest / rel).read_bytes() == (src / rel).read_bytes()
    assert (dest / "existing.txt").read_bytes() == b"keep me"
    fresh = tmp_path / "fresh" / "copy"
    assert import_project(str(archive), str(fresh)) == expected
    assert (fresh / "docs" / "guide" / "intro.md").read_text() == "# Intro\nhello\n"


def test_export_writes_gzip_tar_of_regular_files(tmp_path):
    src = tmp_path / "src"
    (src / "b").mkdir(parents=True)
    (src / "b" / "two.txt").write_bytes(b"2")
    (src / "one.txt").write_bytes(b"1")
    archive = tmp_path / "out.tgz"
    assert export_project(str(src), str(archive)) == ["b/two.txt", "one.txt"]
    with open(archive, "rb") as fh:
        assert fh.read(2) == b"\x1f\x8b"
    with tarfile.open(archive, "r:gz") as tar:
        members = tar.getmembers()
        assert sorted(m.name for m in members if m.isfile()) == ["b/two.txt", "one.txt"]
        assert all(m.isfile() or m.isdir() for m in members)
        assert tar.extractfile("b/two.txt").read() == b"2"


def test_export_never_follows_symlinks(tmp_path, outside):
    (outside / "sub").mkdir()
    (outside / "sub" / "deep.txt").write_bytes(b"nor this")
    src = tmp_path / "src"
    src.mkdir()
    (src / "real.txt").write_bytes(b"real")
    os.symlink(outside / "secret.txt", src / "leak.txt")
    os.symlink(outside / "sub", src / "leakdir")
    os.symlink(src / "real.txt", src / "alias.txt")
    archive = tmp_path / "out.tar.gz"
    assert export_project(src, archive) == ["real.txt"]
    with tarfile.open(archive, "r:gz") as tar:
        assert [m.name for m in tar.getmembers() if not m.isdir()] == ["real.txt"]
        assert tar.extractfile("real.txt").read() == b"real"


def test_import_rejects_parent_directory_entry(tmp_path, dest):
    archive = _make_tar(tmp_path / "up.tar.gz", [("../escaped.txt", "file", b"pwned")])
    _assert_rejected_untouched(archive, dest)
    assert not (tmp_path / "escaped.txt").exists()


def test_import_rejects_absolute_entry(tmp_path, dest, outside):
    archive = _make_tar(tmp_path / "abs.tar.gz", [(str(outside / "abs.txt"), "file", b"x")])
    _assert_rejected_untouched(archive, dest)
    assert not (outside / "abs.txt").exists()
    assert (outside / "secret.txt").read_bytes() == b"outside content"


def test_import_rejects_special_file(tmp_path, dest):
    archive = _make_tar(tmp_path / "fifo.tar.gz", [("pipe", "fifo", None)])
    _assert_rejected_untouched(archive, dest)
    assert not os.path.lexists(dest / "pipe")


def test_max_files_counts_directory_entries(tmp_path, dest):
    archive = _three_entries(tmp_path / "three.tar.gz")
    _expect_unsafe(archive, dest, max_files=2)
    ok = tmp_path / "ok"
    assert import_project(archive, ok, max_files=3) == ["data/a.txt", "data/b.txt"]
    assert (ok / "data" / "b.txt").read_bytes() == b"abcdef"


def test_max_total_bytes_uses_declared_sizes(tmp_path, dest):
    archive = _three_entries(tmp_path / "three.tar.gz")
    _expect_unsafe(archive, dest, max_total_bytes=15)
    ok = tmp_path / "ok"
    assert import_project(archive, ok, max_total_bytes=16) == ["data/a.txt", "data/b.txt"]
    assert (ok / "data" / "a.txt").read_bytes() == b"0123456789"


def test_default_file_limit_is_1000(tmp_path, dest):
    entries = [(f"f{i:04d}.txt", "file", b"") for i in range(1001)]
    too_many = _make_tar(tmp_path / "many.tar.gz", entries)
    _expect_unsafe(too_many, dest)
    at_limit = _make_tar(tmp_path / "limit.tar.gz", entries[:1000])
    written = import_project(at_limit, tmp_path / "ok")
    assert type(written) is list and len(written) == 1000
    assert written[0] == "f0000.txt" and written[-1] == "f0999.txt"


def test_config_defaults_and_override(tmp_path, app):
    assert app.config["ARCHIVE_MAX_FILES"] == 1000
    assert app.config["ARCHIVE_MAX_TOTAL_BYTES"] == 50_000_000
    other = create_app({"DATA_DIR": str(tmp_path / "other"), "ARCHIVE_MAX_FILES": 7,
                        "ARCHIVE_MAX_TOTAL_BYTES": 99})
    assert (other.config["ARCHIVE_MAX_FILES"], other.config["ARCHIVE_MAX_TOTAL_BYTES"]) == (7, 99)


def test_import_project_archive_applies_configured_limits(tmp_path, app):
    archive = _three_entries(tmp_path / "three.tar.gz")
    app.config["ARCHIVE_MAX_FILES"] = 2
    with app.app_context():
        with pytest.raises(UnsafeArchiveError):
            attachments.import_project_archive(archive, tmp_path / "r1")
    app.config["ARCHIVE_MAX_FILES"] = 3
    app.config["ARCHIVE_MAX_TOTAL_BYTES"] = 15
    with app.app_context():
        with pytest.raises(UnsafeArchiveError):
            attachments.import_project_archive(archive, tmp_path / "r2")
        app.config["ARCHIVE_MAX_TOTAL_BYTES"] = 16
        written = attachments.import_project_archive(archive, tmp_path / "ok")
    assert type(written) is list and written == ["data/a.txt", "data/b.txt"]
    assert (tmp_path / "ok" / "data" / "a.txt").read_bytes() == b"0123456789"
