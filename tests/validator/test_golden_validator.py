"""Phase 3 exit criterion, part 1: the golden task through the validator reproduces its matrix."""
import json

import pytest

from gauntlet.config import REPO_ROOT, Settings
from gauntlet.validator.backends import GoldenBackend
from gauntlet.validator.core import validate

GOLDEN = REPO_ROOT / "examples" / "golden_t4_archive"
pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    out = tmp_path_factory.mktemp("evidence")
    backend = GoldenBackend(GOLDEN, tmp_path_factory.mktemp("work"))
    return validate(backend, out_root=out, settings=Settings.from_env({}), progress=lambda m: None)


def kit_rows():
    lines = (GOLDEN / "evidence" / "kill_matrix.md").read_text().splitlines()
    return [line for line in lines if line.startswith("|")]


def test_matrix_rows_identical_to_kit_evidence(result):
    ours = [line for line in (result.evidence_dir / "kill_matrix.md").read_text().splitlines() if line.startswith("|")]
    assert ours[:len(kit_rows())] == kit_rows()


def test_golden_ships_with_applicable_gates(result):
    gates = {g.gate: g for g in result.matrix.gates}
    assert result.ship
    assert all(gates[g].passed and gates[g].applicable for g in ("G1", "G2", "G3", "G4", "G6", "G7"))
    assert not gates["G5"].applicable and not gates["G8"].applicable


def test_reference_reruns_and_coverage(result):
    assert result.matrix.reference_reruns == [True] * 5
    assert result.coverage.ratio >= 0.8


def test_evidence_bundle_written(result):
    out = result.evidence_dir
    for name in ("kill_matrix.json", "kill_matrix.md", "gates.json", "coverage.json", "reruns.json", "leaks.json"):
        assert (out / name).is_file(), name
    data = json.loads((out / "kill_matrix.json").read_text())
    assert data["ship"] is True and len(data["runs"]) == 11
    assert sorted(p.name for p in (out / "junit").glob("base-1-*.xml")) == ["base-1-junit-tests.xml",
                                                                            "base-1-junit-twin.xml"]
