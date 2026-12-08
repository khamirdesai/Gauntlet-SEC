"""Build the judge exhibit from preserved calibration records; never run or relabel an evaluation."""
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/prototype/data"


def copy_source(path, name):
    raw = (ROOT / path).read_bytes()
    (OUT / name).write_bytes(raw)
    return {"source": path, "url": "data/" + name,
            "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    OUT.mkdir(exist_ok=True)
    path = "evidence/targeted-gap-extension-20261206/trials.jsonl"
    records = [json.loads(line) for line in (ROOT / path).read_text().splitlines()]
    selected = {r["condition"]: r for r in records if r["task"] == "t02a-click"}
    names = [("reference_a_control", "reference-a", "Reference A"),
             ("reference_b_control", "reference-b", "Reference B"),
             ("targeted_fault", "fault", "Designed fault")]
    cases = []
    for condition, key, label in names:
        record = selected[condition]
        result = record["verifier_results"]
        assert result["report_found"] and not result["collect_errors"]
        assert result["suites"]["F2P"]["passed"] == result["suites"]["F2P"]["expected"] == 29
        assert result["suites"]["P2P"]["passed"] == result["suites"]["P2P"]["expected"] == 2434
        assert result["suites"]["SEC"]["expected"] == 179
        cases.append({"id": key, "label": label, "condition": condition,
                      "mutation": record["mutation"], "suites": result["suites"],
                      "rewards": result["rewards"], "status": record["status"]})
    assert cases[-1]["suites"]["SEC"]["passed"] == 172
    manifest = json.loads((ROOT / "submission/final_enhanced_task_manifest.json").read_text())
    controls_path = "evidence/source-aware-ci-20261207/harbor-controls.json"
    controls = json.loads((ROOT / controls_path).read_text())["controls"]
    valid = sum(c["reward"] == (1 if c["agent"] == "oracle" else 0) for c in controls)
    assert len(controls) == valid == 20 and len(manifest["tasks"]) == 10
    assert manifest["baseline_commit"] == "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"
    assert {(c["task"], c["agent"]) for c in controls} == {(t["task_id"], agent) for t in manifest["tasks"] for agent in ("nop", "oracle")}
    families = len({t["task_id"][:3] for t in manifest["tasks"]})
    assert families == 9
    data = {"version": "judge-case-v1-20261208", "task_id": "t02a-click",
            "scope": "Recorded T02 calibration. Project-authored post-hoc fault; not a model observation or a fresh execution.",
            "baseline_commit": manifest["baseline_commit"], "cases": cases,
            "case_source": copy_source(path, "judge-t02-trials.jsonl"),
            "corpus": {"tasks": 10, "families": families, "regressions": 2434,
                       "controls": valid, "controls_expected": len(controls),
                       "scope": "Original selection-v7 corpus and recorded nop/oracle controls. New procedural cases and model observations are separate.",
                       "manifest": copy_source("submission/final_enhanced_task_manifest.json", "judge-corpus.json"),
                       "control_source": copy_source(controls_path, "judge-controls.json")}}
    (OUT / "judge-case.json").write_text(json.dumps(data, indent=2) + "\n")
    print("Built a source-bound T02 exhibit and original-corpus summary. No new execution.")


if __name__ == "__main__":
    main()
