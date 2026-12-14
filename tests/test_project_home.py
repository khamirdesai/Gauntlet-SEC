import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"


def test_project_data():
    actual = subprocess.check_output(
        [sys.executable, "-m", "scripts.project_examples"], cwd=ROOT
    )
    assert json.loads(actual) == json.loads((DOCS / "examples.json").read_bytes())
    report = json.loads((DOCS / "prototype/hosted/strict.json").read_bytes())
    assert json.loads(actual)["policy"] == report["generation"]["policy"]
    v = report["controls"]["designed-fault"]["verifier"]
    assert round(100 * v["rewards"]["reward"], 2) == 96.55
    assert [v["suites"][k]["passed"] for k in ("F2P", "SEC", "P2P")] == [16, 12, 2434]
    assert list(v["suites"]["SEC"]["not_passed"])[0].endswith("test_plus_sign")
    assert (
        hashlib.sha256(
            (DOCS / "prototype/hosted/strict.tar.gz").read_bytes()
        ).hexdigest()
        == report["bundle"]["sha256"]
    )
