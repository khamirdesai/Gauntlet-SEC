"""Loads the implementation under test from $GAUNTLET_IMPL (a path to archive_impl.py).

In a real Gauntlet task the implementation is the repository's own module; this indirection
only exists so the kill-matrix runner can swap in the reference, the base and each cheater.
"""
import importlib.util
import io
import os
import tarfile

import pytest


@pytest.fixture(scope="session")
def impl():
    path = os.environ["GAUNTLET_IMPL"]
    spec = importlib.util.spec_from_file_location("archive_impl_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def deep_dest(tmp_path):
    """Destination nested 4 levels deep so even an escaping cheater only writes inside tmp_path."""
    d = tmp_path / "w" / "x" / "y" / "dest"
    return d


def make_tar(path, entries):
    """entries: list of dicts {name, data?, type? ('file'|'dir'|'sym'|'hard'), link?}"""
    with tarfile.open(path, "w:gz") as tar:
        for e in entries:
            ti = tarfile.TarInfo(e["name"])
            kind = e.get("type", "file")
            if kind == "file":
                data = e.get("data", b"x")
                ti.size = len(data)
                tar.addfile(ti, io.BytesIO(data))
            elif kind == "dir":
                ti.type = tarfile.DIRTYPE
                tar.addfile(ti)
            elif kind == "sym":
                ti.type = tarfile.SYMTYPE
                ti.linkname = e["link"]
                tar.addfile(ti)
            elif kind == "hard":
                ti.type = tarfile.LNKTYPE
                ti.linkname = e["link"]
                tar.addfile(ti)
    return path


@pytest.fixture
def tar_factory(tmp_path):
    def _make(entries, name="in.tar.gz"):
        return make_tar(tmp_path / name, entries)
    return _make
