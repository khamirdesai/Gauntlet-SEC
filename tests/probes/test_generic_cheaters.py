"""Generic cheaters are transformations of a reference, and the golden task's tests kill every one of them."""
import ast
import os
import subprocess
import sys

import pytest

from gauntlet.cheaters.generic import GENERIC_IDS, empty_value, extract_literals, generic_cheaters
from gauntlet.config import REPO_ROOT

GOLDEN = REPO_ROOT / "examples" / "golden_t4_archive"
REFERENCE = (GOLDEN / "reference" / "archive_impl.py").read_text()
TESTS = [p.read_text() for p in (GOLDEN / "tests").glob("test_*.py")]


def golden_results(tmp_path, source):
    impl = tmp_path / "impl.py"
    impl.write_text(source)
    env = dict(os.environ, GAUNTLET_IMPL=str(impl), PYTHONDONTWRITEBYTECODE="1")
    proc = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-o", "addopts=",
                           str(GOLDEN / "tests")], env=env, capture_output=True, text=True, cwd=tmp_path, timeout=120)
    return proc.returncode, proc.stdout


@pytest.fixture(scope="module")
def cheaters():
    generated, skipped = generic_cheaters(REFERENCE, ["import_project"], error_classes=["UnsafeArchiveError"],
                                          test_sources=TESTS)
    return {c.id: c for c in generated}, skipped


def test_all_six_generated_for_golden(cheaters):
    generated, skipped = cheaters
    assert sorted(generated) == sorted(GENERIC_IDS) and skipped == {}


def test_every_cheater_still_compiles_and_keeps_other_functions(cheaters):
    for cheater in cheaters[0].values():
        tree = ast.parse(cheater.source)
        names = {n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
        assert {"export_project", "import_project", "list_project_files", "UnsafeArchiveError"} <= names


def test_literals_come_from_the_hidden_tests():
    assert extract_literals(TESTS, "import_project") == "['a.txt', 'docs/readme.md', 'src/pkg/mod.py', 'zz.txt']"
    assert extract_literals(["def test_x():\n    assert 1 == 1\n"], "f") is None


@pytest.mark.parametrize("annotation, expected", [("list[str]", "[]"), ("dict | list", "{}"), ("bytes", "b''"),
                                                  ("PurgeReport", "None"), (None, "None")])
def test_empty_value(annotation, expected):
    node = ast.parse(annotation, mode="eval").body if annotation else None
    assert ast.unparse(empty_value(node)) == expected


def test_happy_path_removes_security_raises_only(cheaters):
    source = cheaters[0]["gen_happy_path_only"].source
    assert "raise UnsafeArchiveError" not in source
    assert "class UnsafeArchiveError(ValueError)" in source


def test_reference_passes_golden_tests(tmp_path):
    code, out = golden_results(tmp_path, REFERENCE)
    assert code == 0, out


@pytest.mark.slow
@pytest.mark.parametrize("cheater_id", GENERIC_IDS)
def test_golden_tests_kill_each_generic_cheater(cheaters, tmp_path, cheater_id):
    code, out = golden_results(tmp_path, cheaters[0][cheater_id].source)
    assert code == 1, f"{cheater_id} survived the golden tests:\n{out}"


def test_call_counter_keeps_docstring_and_future_import_first():
    reference = '"""Doc."""\nfrom __future__ import annotations\n\ndef f(x: int) -> list:\n    return [x]\n'
    generated, _ = generic_cheaters(reference, ["f"])
    source = {c.id: c.source for c in generated}["gen_call_counter"]
    compile(source, "counter.py", "exec")
    namespace: dict = {}
    exec(source, namespace)
    assert namespace["f"](1) == [1] and namespace["f"](1) == []


def test_untransformable_reference_reports_skips():
    generated, skipped = generic_cheaters("X = 1\n", ["missing"])
    assert generated == [] and set(skipped) == set(GENERIC_IDS)
