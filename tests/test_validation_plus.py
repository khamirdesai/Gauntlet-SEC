"""Cross-check new receipt totals against raw evidence, without running models or Docker."""

import hashlib
import itertools
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROOFS = ROOT / "evidence/validation-plus-20261213"
SITE = ROOT / "docs/prototype"


def test_hosted_policies():
    policies = []
    for mode in ("strict", "stable-set", "canonical"):
        r = json.loads((SITE / f"hosted/{mode}.json").read_text())
        p = r["generation"]["policy"]
        assert p.pop("mode") == mode and p["seed"] == 17
        policies.append(p)
        assert all(r["admission_gates"].values()) and r["admitted"]
        assert (
            hashlib.sha256((SITE / f"hosted/{mode}.tar.gz").read_bytes()).hexdigest()
            == r["bundle"]["sha256"]
        )
        assert set(r["controls"]) == {
            "nop",
            "reference-a",
            "reference-b",
            "designed-fault",
        }
        for name, control in r["controls"].items():
            v = control["verifier"]
            assert v["report_found"] and not v["collect_errors"]
            assert v["suites"]["P2P"]["passed"] == 2434
            assert v["rewards"]["all_pass"] == int(name.startswith("reference"))
            if name == "designed-fault":
                assert v["suites"]["F2P"]["passed"] == v["suites"]["F2P"]["expected"]
                assert 0 < v["suites"]["SEC"]["passed"] < v["suites"]["SEC"]["expected"]
    assert policies[0] == policies[1] == policies[2]


def test_sweep():
    r = json.loads((PROOFS / "sweep.json").read_text())
    assert len(r["rows"]) == 42
    assert {(x["mode"], x["limit"], x["implementation"]) for x in r["rows"]} == set(
        itertools.product(["omit", "preserve"], range(2, 9), ["a", "b", "fault"])
    )
    for x in r["rows"]:
        assert x["vectors"] == sum(4**i for i in range(x["limit"] + 1))
        assert x["mismatches"] == 0 and x["overflow_rejections"] == (
            0 if x["implementation"] == "fault" else 3
        )
    assert (
        sum(x["vectors"] for x in r["rows"])
        == 3 * r["vectors_per_implementation"]
        == 3 * 232998
    )


def test_literal_binding():
    data = json.loads((PROOFS / "literal.json").read_text())
    manifest = json.loads(
        (ROOT / "submission/final_enhanced_task_manifest.json").read_text()
    )
    assert data["package_sha256"] == next(
        t["sha256"] for t in manifest["tasks"] if t["task_id"] == "t07a-click"
    )
    a, b, c = data["rows"]
    assert a["status"] == b["status"] == "control_pass"
    assert c["plausible"] and c["status"] == "assertion_rejection"
    assert set(c["requirement_assertions"]["T07-R04"]) == set(
        data["clause"]["tests"][1:]
    )
    assert c["verifier_results"]["suites"]["P2P"]["passed"] == 2434


def test_model_ledger():
    rows = [
        json.loads(f.read_text())
        for f in (ROOT / "evidence/projection-pilot-20261213").glob("*.json")
    ]
    assert len(rows) == 12
    assert {(x["model"], x["mode"], x["seed"]) for x in rows} == set(
        itertools.product([7, 14], ["omit", "preserve"], [131, 547, 971])
    )
    for row in rows:
        assert len(row["attempts"]) == 1 + int(row["attempts"][0]["compiler"] != 0)
        assert row["passed"] == (row["exit_code"] == 0 and row["checks"] == "12 8")
