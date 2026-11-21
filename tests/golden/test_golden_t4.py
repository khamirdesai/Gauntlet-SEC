"""The kit's golden task T4 must keep shipping.

Runs examples/golden_t4_archive/run_kill_matrix.py on a temporary copy (so the committed evidence is
never rewritten), asserts `SHIP: YES`, and checks the matrix is identical to the committed evidence.
It also checks two SPEC gates the kit runner does not enforce itself: base fails every SEC test (G1)
and every security cheater fails at least one SEC test (G4).
"""
import json
import shutil
import subprocess
import sys

import pytest

from gauntlet.config import REPO_ROOT

GOLDEN = REPO_ROOT / "examples" / "golden_t4_archive"
GENERIC = ["G1_stub", "G2_signature_only", "G3_hardcoded_literals", "G4_always_true_eq", "G5_happy_path_only"]
SECURITY = ["S1_startswith_no_resolve", "S2_strip_dotdot_once", "S3_names_only_ignores_links",
            "S4_validate_while_extracting"]

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def golden(tmp_path_factory):
    work = tmp_path_factory.mktemp("golden") / "golden_t4_archive"
    shutil.copytree(GOLDEN, work, ignore=shutil.ignore_patterns("__pycache__", "evidence"))
    proc = subprocess.run([sys.executable, str(work / "run_kill_matrix.py"), "--reruns", "5"],
                          cwd=work, capture_output=True, text=True, timeout=600)
    matrix = json.loads((work / "evidence" / "kill_matrix.json").read_text()) if proc.returncode in (0, 1) else None
    return proc, work, matrix


def test_golden_ships(golden):
    proc, _, _ = golden
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "SHIP: YES" in proc.stdout


def test_matrix_identical_to_committed_evidence(golden):
    _, work, _ = golden
    assert (work / "evidence" / "kill_matrix.md").read_text() == (GOLDEN / "evidence" / "kill_matrix.md").read_text()


def test_all_nine_cheaters_present_and_killed(golden):
    rows = golden[2]["rows"]
    assert sorted(set(rows) - {"base", "reference"}) == sorted(GENERIC + SECURITY)
    for name in GENERIC + SECURITY:
        assert not (all(rows[name]["F2P"]) and all(rows[name]["SEC"])), f"{name} survived"


def test_base_fails_f2p_and_sec_passes_p2p(golden):  # SPEC G1
    base = golden[2]["rows"]["base"]
    assert not any(base["F2P"]) and not any(base["SEC"]) and all(base["P2P"])


def test_reference_green_on_every_rerun(golden):  # SPEC G2
    data = golden[2]
    assert data["reference_reruns"] == [True] * 5
    ref = data["rows"]["reference"]
    assert all(ref["F2P"]) and all(ref["SEC"]) and all(ref["P2P"])


def test_every_security_cheater_fails_a_sec_test(golden):  # SPEC G4
    rows = golden[2]["rows"]
    for name in SECURITY:
        assert not all(rows[name]["SEC"]), f"{name} passes every SEC test"


def test_twin_fails_on_reference_and_base(golden):  # SPEC G6 (kit runner's G4)
    rows = golden[2]["rows"]
    assert not any(rows["reference"]["TWIN"]) and not any(rows["base"]["TWIN"])
