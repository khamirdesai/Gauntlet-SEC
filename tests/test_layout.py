"""The repository layout matches CLAUDE.md "Repository layout to create"."""
import importlib

import pytest

from gauntlet.config import REPO_ROOT

PACKAGES = ["analyzer", "templates", "drafter", "probes", "cheaters", "validator", "hardening",
            "integrity", "packager", "runner", "metrics", "dashboard"]


@pytest.mark.parametrize("name", PACKAGES)
def test_subpackage_exists(name):
    assert (REPO_ROOT / "gauntlet" / name / "__init__.py").is_file()


@pytest.mark.parametrize("module", ["gauntlet.cli", "gauntlet.config", "gauntlet.models", "gauntlet.matcher",
                                    "gauntlet.templates.loader", "gauntlet.packager.harbor"])
def test_module_imports(module):
    importlib.import_module(module)


@pytest.mark.parametrize("path", ["gauntlet/dashboard/app.py", "sandbox_repos", "tasks_out", "evidence", "tests",
                                  "Dockerfile.base", "Makefile", "MANUAL_STEPS.md", "THIRD_PARTY.md",
                                  "docs/LIMITATIONS.md", "docs/DECISIONS.md"])
def test_top_level_paths_exist(path):
    assert (REPO_ROOT / path).exists()
