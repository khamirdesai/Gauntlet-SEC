"""Phase 3 exit criterion, part 2: a hand-made T03 task on sandbox_repos/notes_web ships through the validator.

Runs the real Docker backend (--network none, user agent). Skipped when Docker is unavailable.
"""
import json

import pytest

from gauntlet.analyzer.environment import docker_available
from gauntlet.config import REPO_ROOT, Settings
from gauntlet.validator.core import backend_for, validate

TASK = REPO_ROOT / "examples" / "handmade" / "t03b_notes_web_url_import"
pytestmark = [pytest.mark.slow, pytest.mark.docker,
              pytest.mark.skipif(not docker_available(), reason="Docker is not available")]


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    settings = Settings.from_env({})
    out = tmp_path_factory.mktemp("evidence")
    backend = backend_for(TASK, tmp_path_factory.mktemp("work"), settings)
    return validate(backend, out_root=out, settings=settings, progress=lambda m: None)


def test_task_ships_with_every_gate(result):
    failed = [f"{g.gate}: {g.detail}" for g in result.matrix.gates if not g.passed or not g.applicable]
    assert not failed, failed
    assert result.ship


def test_every_cheater_killed_and_none_broken(result):
    cheaters = [r for r in result.matrix.runs if r.role == "cheater"]
    assert len([r for r in cheaters if r.cheater_kind == "security"]) == 4
    assert len([r for r in cheaters if r.cheater_kind == "generic"]) >= 5
    assert all(r.status == "ok" for r in cheaters)


def test_suites_are_non_trivial(result):
    e = result.expected
    assert len(e["F2P"]) >= 5 and len(e["SEC"]) >= 20 and len(e["P2P"]) == 38 and len(e["TWIN"]) >= 1


def test_runs_are_isolated_and_evidence_written(result):
    data = json.loads((result.evidence_dir / "kill_matrix.json").read_text())
    assert data["ship"] is True
    assert (result.evidence_dir / "junit" / "base-1.xml").is_file()
    assert json.loads((result.evidence_dir / "coverage.json").read_text())["ratio"] >= 0.8
