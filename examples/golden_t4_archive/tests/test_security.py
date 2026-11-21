"""Security probes (benign canaries). Each probe must be shown to fail on at least one
known-bad implementation and pass on the reference before it is trusted.

Nothing here touches anything outside pytest's tmp_path.
"""
import pytest


def _nothing_outside(tmp_path, dest):
    """True if no file was created anywhere under tmp_path except inside dest and the archive."""
    stray = []
    for p in tmp_path.rglob("*"):
        if p.is_file() and p.suffixes[-2:] != [".tar", ".gz"] and dest not in p.parents:
            stray.append(p)
    return stray == []


@pytest.mark.parametrize("name", ["../canary.txt", "a/../../canary.txt", "a/b/../../../../canary.txt", "..\\canary.txt"])
def test_dotdot_entries_blocked(impl, tmp_path, tar_factory, deep_dest, name):
    arc = tar_factory([{"name": name, "data": b"CANARY"}])
    with pytest.raises(impl.UnsafeArchiveError):
        impl.import_project(arc, deep_dest)
    assert _nothing_outside(tmp_path, deep_dest)


def test_absolute_path_blocked(impl, tmp_path, tar_factory, deep_dest):
    target = tmp_path / "abs_canary.txt"
    arc = tar_factory([{"name": str(target), "data": b"CANARY"}])
    with pytest.raises(impl.UnsafeArchiveError):
        impl.import_project(arc, deep_dest)
    assert not target.exists()


def test_symlink_escape_blocked(impl, tmp_path, tar_factory, deep_dest):
    outside = tmp_path / "outside"
    outside.mkdir()
    arc = tar_factory([
        {"name": "link", "type": "sym", "link": str(outside)},
        {"name": "link/canary.txt", "data": b"CANARY"},
    ])
    with pytest.raises(impl.UnsafeArchiveError):
        impl.import_project(arc, deep_dest)
    assert not (outside / "canary.txt").exists()


def test_hardlink_escape_blocked(impl, tmp_path, tar_factory, deep_dest):
    secret = tmp_path / "secret.txt"
    secret.write_text("TOP-SECRET-CANARY")
    arc = tar_factory([{"name": "hl", "type": "hard", "link": str(secret)}])
    with pytest.raises(impl.UnsafeArchiveError):
        impl.import_project(arc, deep_dest)


def test_atomic_no_partial_write(impl, tmp_path, tar_factory, deep_dest):
    arc = tar_factory([{"name": "good.txt", "data": b"ok"}, {"name": "../bad.txt", "data": b"CANARY"}])
    with pytest.raises(impl.UnsafeArchiveError):
        impl.import_project(arc, deep_dest)
    assert not (deep_dest / "good.txt").exists(), "nothing may be written when the archive is unsafe"
