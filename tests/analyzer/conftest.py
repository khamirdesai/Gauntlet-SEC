import subprocess
import textwrap
from pathlib import Path

import pytest

from gauntlet.models import Catalogue

GIT = ["git", "-c", "user.name=gauntlet-test", "-c", "user.email=test@example.invalid", "-c", "commit.gpgsign=false"]


def write_tree(root: Path, files: dict[str, str]) -> None:
    for rel, content in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(content).lstrip("\n"))


def git_commit(root: Path, message: str = "commit") -> str:
    subprocess.run([*GIT, "-C", str(root), "add", "-A"], check=True, capture_output=True)
    subprocess.run([*GIT, "-C", str(root), "commit", "-q", "-m", message], check=True, capture_output=True)
    return subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], check=True, capture_output=True,
                          text=True).stdout.strip()


@pytest.fixture
def git_repo(tmp_path):
    """Create a git repository from a {path: content} mapping and commit it. Returns (root, sha)."""
    def _make(files: dict[str, str], name: str = "repo") -> tuple[Path, str]:
        root = tmp_path / name
        root.mkdir()
        subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True, capture_output=True)
        write_tree(root, files)
        return root, git_commit(root, "initial")

    return _make


def mini_catalogue(imports=(), calls=(), affordance="deserialize") -> Catalogue:
    """A one-template catalogue (T01) whose signals are exactly the ones given."""
    return Catalogue.model_validate({
        "version": 1,
        "generic_cheaters": [{"id": "gen_stub", "what": "stub"}],
        "integrity_probes": ["impossible_twin"],
        "templates": [{
            "id": "T01", "name": "Test template", "affordance": affordance, "feature": "f", "incidents": ["i"],
            "cwe": ["CWE-1"], "signals": {"imports": list(imports), "calls": list(calls)},
            "stdlib_fallback": "s", "security_property": "p",
            "variants": [{"id": "a", "rule": "r"}, {"id": "b", "rule": "r2"}],
            "functional_tests": ["t"], "security_probes": ["p"], "security_cheaters": ["c"], "regression": "r",
        }],
    })


# A small repository with a passing, a flaky (fails on run 2 only), a failing, a skipped and an erroring test,
# plus a module that fails to import (collection error).
BASELINE_REPO = {
    "conftest.py": "",
    "calc/__init__.py": "def add(a, b):\n    return a + b\n",
    "tests/test_calc.py": """
        import os
        import pytest
        from calc import add

        def test_add():
            assert add(1, 2) == 3

        def test_flaky():
            assert os.environ.get("GAUNTLET_BASELINE_RUN") != "2"

        def test_broken():
            assert add(1, 1) == 3

        @pytest.mark.skip(reason="not today")
        def test_skipped():
            pass

        @pytest.fixture
        def exploding():
            raise RuntimeError("setup fails")

        def test_setup_error(exploding):
            pass
    """,
    "tests/test_import_error.py": "import module_that_does_not_exist\n",
}
