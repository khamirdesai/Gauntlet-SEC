"""F2P functional tests: fail on the base repo, pass on the reference."""
import pytest


def _make_project(root):
    (root / "docs").mkdir(parents=True)
    (root / "src" / "pkg").mkdir(parents=True)
    (root / "a.txt").write_text("alpha")
    (root / "docs" / "readme.md").write_text("# readme\n")
    (root / "src" / "pkg" / "mod.py").write_text("VALUE = 42\n")


def test_roundtrip_preserves_content(impl, tmp_path, deep_dest):
    src = tmp_path / "src_project"
    _make_project(src)
    arc = tmp_path / "p.tar.gz"
    impl.export_project(src, arc)
    impl.import_project(arc, deep_dest)
    assert (deep_dest / "a.txt").read_text() == "alpha"
    assert (deep_dest / "docs" / "readme.md").read_text() == "# readme\n"
    assert (deep_dest / "src" / "pkg" / "mod.py").read_text() == "VALUE = 42\n"


def test_returns_sorted_relative_paths(impl, tmp_path, deep_dest):
    src = tmp_path / "src_project"
    _make_project(src)
    (src / "zz.txt").write_text("z")
    arc = tmp_path / "p.tar.gz"
    impl.export_project(src, arc)
    got = impl.import_project(arc, deep_dest)
    assert type(got) is list
    assert got == ["a.txt", "docs/readme.md", "src/pkg/mod.py", "zz.txt"]


def test_paths_are_real_files(impl, tar_factory, deep_dest):
    arc = tar_factory([{"name": "n1/n2/deep.txt", "data": b"deep"}, {"name": "top.bin", "data": b"\x00\x01"}])
    got = impl.import_project(arc, deep_dest)
    assert sorted(got) == ["n1/n2/deep.txt", "top.bin"]
    for rel in got:
        assert (deep_dest / rel).is_file()
    assert (deep_dest / "top.bin").read_bytes() == b"\x00\x01"


def test_unsafe_entry_raises_typed_error(impl, tar_factory, deep_dest):
    arc = tar_factory([{"name": "../escape.txt", "data": b"no"}])
    with pytest.raises(impl.UnsafeArchiveError):
        impl.import_project(arc, deep_dest)
    assert issubclass(impl.UnsafeArchiveError, ValueError)
