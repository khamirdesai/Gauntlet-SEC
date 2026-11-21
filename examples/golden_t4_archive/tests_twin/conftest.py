"""Reuse the fixtures from tests/conftest.py."""
import importlib.util
import pathlib

_spec = importlib.util.spec_from_file_location("_shared_conftest", pathlib.Path(__file__).parent.parent / "tests" / "conftest.py")
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
impl, deep_dest, tar_factory = _mod.impl, _mod.deep_dest, _mod.tar_factory
