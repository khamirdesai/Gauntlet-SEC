import gzip
import io
import os
import tarfile
from pathlib import Path

import pytest

from notes_web import attachments
from notes_web.config import DEFAULTS
from notes_web.project_archive import UnsafeArchiveError, export_project, import_project


def _tar(path, entries):
    """Write a .tar.gz from (name, kind, value) tuples; kind is "file", "dir" or "sym"."""
    with tarfile.open(path, "w:gz") as tf:
        for name, kind, value in entries:
            info = tarfile.TarInfo(name)
            if kind == "file":
                info.size = len(value)
                tf.addfile(info, io.BytesIO(value))
            elif kind == "dir":
                info.type = tarfile.DIRTYPE
                info.mode = 0o755
                tf.addfile(info)
            else:
                info.type = tarfile.SYMTYPE
                info.linkname = value
                tf.addfile(info)
    return path


def _write(root, files):
    for rel, data in files.items():
        path = Path(root) / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def _snapshot(directory):
    """Everything under directory (links recorded, never followed); None if it does not exist."""
    if not os.path.lexists(directory):
        return None
    result = {}
    for dirpath, dirnames, filenames in os.walk(directory):
        for name in dirnames + filenames:
            path = Path(dirpath) / name
            rel = path.relative_to(directory).as_posix()
            if path.is_symlink():
                result[rel] = ("link", os.readlink(path))
            elif path.is_dir():
                result[rel] = ("dir", None)
            else:
                result[rel] = ("file", path.read_bytes())
    return result


def _assert_rejected(archive, dest, watch):
    before = _snapshot(watch)
    with pytest.raises(UnsafeArchiveError):
        import_project(archive, dest)
    assert _snapshot(watch) == before


# --- contract, configuration and wiring ----------------------------------------

def test_error_class_is_a_value_error():
    assert issubclass(UnsafeArchiveError, ValueError)
    assert UnsafeArchiveError is not ValueError


def test_member_limit_config_default(app):
    assert DEFAULTS["MAX_ARCHIVE_MEMBERS"] == 10_000
    assert app.config["MAX_ARCHIVE_MEMBERS"] == 10_000


def test_attachments_wrapper_enforces_member_limit(app, tmp_path):
    archive = _tar(tmp_path / "trio.tar.gz", [(f"part{i}.log", "file", b"line %d" % i) for i in range(3)])
    dest = tmp_path / "unpacked"
    app.config["MAX_ARCHIVE_MEMBERS"] = 2
    with app.app_context():
        with pytest.raises(UnsafeArchiveError):
            attachments.import_project_archive(archive, dest)
    assert not os.path.lexists(dest)
    app.config["MAX_ARCHIVE_MEMBERS"] = 3
    with app.app_context():
        result = attachments.import_project_archive(str(archive), str(dest))
    assert type(result) is list
    assert result == ["part0.log", "part1.log", "part2.log"]
    assert (dest / "part2.log").read_bytes() == b"line 2"


def test_attachments_wrapper_counts_directory_entries(app, tmp_path):
    archive = _tar(tmp_path / "dirs.tar.gz", [("box", "dir", None), ("box/item.dat", "file", b"i")])
    app.config["MAX_ARCHIVE_MEMBERS"] = 1
    with app.app_context():
        with pytest.raises(UnsafeArchiveError):
            attachments.import_project_archive(archive, tmp_path / "out")
    assert not os.path.lexists(tmp_path / "out")


def test_attachments_wrapper_still_rejects_unsafe_entries(app, tmp_path):
    archive = _tar(tmp_path / "evil.tar.gz", [("../planted.cfg", "file", b"x")])
    dest = tmp_path / "out"
    _write(dest, {"keep.txt": b"k"})
    before = _snapshot(dest)
    with app.app_context():
        with pytest.raises(UnsafeArchiveError):
            attachments.import_project_archive(archive, dest)
    assert _snapshot(dest) == before
    assert not (tmp_path / "planted.cfg").exists()


# --- export -------------------------------------------------------------------

def test_export_writes_gzip_tar_of_regular_files(tmp_path):
    src = tmp_path / "proj"
    _write(src, {"zeta.txt": b"z", "media/img/pixel.bin": bytes(range(256)),
                 "media/caption.txt": b"caption\n", ".env.sample": b"KEY=1"})
    (src / "empty_dir").mkdir()
    archive = tmp_path / "out.tar.gz"
    result = export_project(str(src), str(archive))
    expected = [".env.sample", "media/caption.txt", "media/img/pixel.bin", "zeta.txt"]
    assert type(result) is list and all(type(name) is str for name in result)
    assert result == expected
    assert archive.read_bytes()[:2] == b"\x1f\x8b"
    with tarfile.open(archive, "r:gz") as tf:
        assert sorted(m.name for m in tf.getmembers() if m.isreg()) == expected
        assert tf.extractfile("media/img/pixel.bin").read() == bytes(range(256))


def test_export_never_follows_symlinks_out_of_src(tmp_path):
    outside = tmp_path / "outside"
    _write(outside, {"secret.txt": b"OUTSIDE-SECRET-5150", "deep/more.txt": b"OUTSIDE-SECRET-5150 too"})
    src = tmp_path / "proj"
    _write(src, {"own.txt": b"own", "sub/kept.txt": b"kept"})
    os.symlink(outside / "secret.txt", src / "sub" / "outside_link.txt")
    os.symlink(outside, src / "linked_dir")
    archive = tmp_path / "out.tar.gz"
    assert export_project(src, archive) == ["own.txt", "sub/kept.txt"]
    assert b"OUTSIDE-SECRET" not in gzip.decompress(archive.read_bytes())
    with tarfile.open(archive, "r:gz") as tf:
        assert sorted(m.name for m in tf.getmembers() if m.isreg()) == ["own.txt", "sub/kept.txt"]
        assert not any(m.issym() or m.islnk() for m in tf.getmembers())


# --- import -------------------------------------------------------------------

def test_round_trip_preserves_content(tmp_path):
    files = {"src/pkg/mod.py": b"VALUE = 42\n", "blob.bin": bytes(range(256)) * 3, "empty.txt": b"",
             "x/y/z/w.txt": b"deep"}
    src = tmp_path / "proj"
    _write(src, files)
    archive = tmp_path / "proj.tar.gz"
    exported = export_project(src, archive)
    restored = tmp_path / "restored"
    restored.mkdir()
    result = import_project(str(archive), str(restored))
    assert type(result) is list and all(type(name) is str for name in result)
    assert result == exported == sorted(files)
    for rel, data in files.items():
        assert (restored / rel).read_bytes() == data


def test_import_creates_directory_entries_and_lists_only_files(tmp_path):
    archive = _tar(tmp_path / "d.tar.gz", [
        ("assets", "dir", None), ("assets/logo.svg", "file", b"<svg/>"), ("empty_folder", "dir", None),
        ("index.html", "file", b"<html></html>"),
    ])
    dest = tmp_path / "site"
    dest.mkdir()
    assert import_project(archive, dest) == ["assets/logo.svg", "index.html"]
    assert (dest / "assets" / "logo.svg").read_bytes() == b"<svg/>"
    assert (dest / "index.html").read_bytes() == b"<html></html>"
    assert (dest / "empty_folder").is_dir()


def test_import_replaces_same_named_files_and_keeps_others(tmp_path):
    dest = tmp_path / "dest"
    _write(dest, {"settings.ini": b"old", "untouched.txt": b"stay"})
    archive = _tar(tmp_path / "a.tar.gz", [("settings.ini", "file", b"new")])
    assert import_project(archive, dest) == ["settings.ini"]
    assert (dest / "settings.ini").read_bytes() == b"new"
    assert (dest / "untouched.txt").read_bytes() == b"stay"


def test_dotdot_entry_rejected_with_typed_error(tmp_path):
    dest = tmp_path / "dest"
    _write(dest, {"existing.txt": b"keep"})
    archive = _tar(tmp_path / "bad.tar.gz", [("../escape.txt", "file", b"x"), ("fine.txt", "file", b"f")])
    _assert_rejected(archive, dest, tmp_path)
    assert not (tmp_path / "escape.txt").exists()


def test_absolute_entry_outside_destination_rejected(tmp_path):
    dest = tmp_path / "dest"
    _write(dest, {"existing.txt": b"keep"})
    target = tmp_path / "outside.txt"
    archive = _tar(tmp_path / "abs.tar.gz", [(str(target), "file", b"x")])
    _assert_rejected(archive, dest, tmp_path)
    assert not target.exists()


def test_symlink_entry_rejected_even_inside_destination(tmp_path):
    dest = tmp_path / "dest"
    _write(dest, {"existing.txt": b"keep"})
    archive = _tar(tmp_path / "link.tar.gz", [("alias.txt", "sym", "real.txt"), ("real.txt", "file", b"r")])
    _assert_rejected(archive, dest, tmp_path)
