"""Structural guard for the practice repos (docs/BUILD_PLAN.md "Practice repos").

Each repo must keep the affordances we planted for the analyzer (phase 1) and a real suite of 20+
tests for P2P protection. Running the suites themselves needs each repo's own environment:
`make test-sandbox`.
"""
import ast
from pathlib import Path

import pytest

from gauntlet.config import REPO_ROOT

SANDBOX = REPO_ROOT / "sandbox_repos"

# template -> modules whose import is the planted signal (subset of `signals.imports` in TEMPLATES.yaml)
PLANTED = {
    "notes_web": {
        "T02": {"jinja2"}, "T03": {"urllib"}, "T04": {"zipfile", "shutil"}, "T05": {"logging"},
        "T10": {"markdown"}, "T11": {"flask"}, "T12": {"secrets", "hashlib"},
    },
    "devtool_cli": {
        "T01": {"json"}, "T06": {"importlib"}, "T07": {"subprocess"}, "T08": {"tomllib"},
        "T09": {"sqlite3", "argparse"},
    },
}


def _imports(package_dir: Path) -> set[str]:
    found: set[str] = set()
    for path in package_dir.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(), filename=str(path))):
            if isinstance(node, ast.Import):
                found |= {alias.name.split(".")[0] for alias in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                found.add(node.module.split(".")[0])
    return found


def _test_functions(tests_dir: Path) -> list[str]:
    names = []
    for path in tests_dir.rglob("test_*.py"):
        tree = ast.parse(path.read_text(), filename=str(path))
        names += [n.name for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")]
    return names


@pytest.mark.parametrize("repo", sorted(PLANTED))
def test_repo_has_twenty_plus_tests(repo):
    assert len(_test_functions(SANDBOX / repo / "tests")) >= 20


@pytest.mark.parametrize("repo, template", [(r, t) for r, ts in sorted(PLANTED.items()) for t in sorted(ts)])
def test_planted_affordance_present(repo, template):
    imports = _imports(SANDBOX / repo / repo)
    missing = PLANTED[repo][template] - imports
    assert not missing, f"{repo} lost the {template} signal: missing imports {sorted(missing)}"


@pytest.mark.parametrize("repo", sorted(PLANTED))
def test_planted_signals_are_real_template_signals(repo):
    from gauntlet.templates import load_catalogue

    catalogue = load_catalogue()
    for template_id, modules in PLANTED[repo].items():
        declared = {m.split(".")[0] for m in catalogue.template(template_id).signals.imports}
        assert modules <= declared, f"{template_id}: {sorted(modules - declared)} not in TEMPLATES.yaml signals"


@pytest.mark.parametrize("repo", sorted(PLANTED))
def test_repo_is_installable_with_test_extra(repo):
    text = (SANDBOX / repo / "pyproject.toml").read_text()
    assert "[project.optional-dependencies]" in text and "test = [" in text
