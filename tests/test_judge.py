import json
from pathlib import Path

import pytest

from scripts.judge import clean_environment, inspect_control


def control(tmp_path):
    trial = tmp_path / "run" / "trial"
    verifier = trial / "verifier"
    verifier.mkdir(parents=True)
    (verifier / "reward.txt").write_text("1.0")
    (trial / "result.json").write_text(json.dumps({"exception_info": None}))
    proof = {"report_found": True, "collect_errors": [], "task_id": "t02a-click", "twin": False,
             "rewards": {"reward": 1}, "suites": {k: {"expected": n, "passed": n}
                 for k, n in (("F2P", 29), ("SEC", 179), ("P2P", 2434))}}
    (verifier / "results.json").write_text(json.dumps(proof))
    return tmp_path / "run", {"task_id": "t02a-click", "counts": {"f2p": 29, "sec": 179, "p2p": 2434}}, proof


def test_review_has_no_model_credentials_or_user_settings():
    assert clean_environment({"PATH": "/bin", "GEMINI_API_KEY": "secret", "GAUNTLET_SEED": "9",
                              "HF_ACCESS_TOKEN": "secret"}) == {"PATH": "/bin"}


def test_fresh_control_checks_actual_suite_counts_not_reward_alone(tmp_path):
    job, item, proof = control(tmp_path)
    assert inspect_control(job, item, "oracle")["suites"]["P2P"]["passed"] == 2434
    proof["suites"]["P2P"]["passed"] = 2433
    (job / "trial/verifier/results.json").write_text(json.dumps(proof))
    with pytest.raises(ValueError, match="P2P"):
        inspect_control(job, item, "oracle")


@pytest.mark.parametrize("change", ["exception", "missing-report", "collection", "identity", "duplicate"])
def test_invalid_or_infrastructure_control_never_gets_credit(tmp_path, change):
    job, item, proof = control(tmp_path)
    if change == "exception":
        (job / "trial/result.json").write_text(json.dumps({"exception_info": {"type": "Timeout"}}))
    elif change == "duplicate":
        p = job / "extra/verifier"
        p.mkdir(parents=True)
        (p / "reward.txt").write_text("1")
    else:
        proof[{"missing-report": "report_found", "collection": "collect_errors", "identity": "task_id"}[change]] = (
            False if change == "missing-report" else ["import failure"] if change == "collection" else "other-task")
        (job / "trial/verifier/results.json").write_text(json.dumps(proof))
    with pytest.raises(ValueError):
        inspect_control(job, item, "oracle")


def test_nop_only_accepts_the_exact_expected_missing_feature(tmp_path):
    job, item, proof = control(tmp_path)
    item["contract_module"] = "click.templates"
    (job / "trial/verifier/reward.txt").write_text("0")
    proof["rewards"]["reward"] = 0
    for key in ("F2P", "SEC"):
        proof["suites"][key]["passed"] = 0
    proof["collect_errors"] = ["trace\nModuleNotFoundError: No module named 'click.templates'"]
    path = job / "trial/verifier/results.json"
    path.write_text(json.dumps(proof))
    assert inspect_control(job, item, "nop")["baseline_missing_feature_errors"]
    proof["collect_errors"] = ["ModuleNotFoundError: No module named 'missing_dependency'"]
    path.write_text(json.dumps(proof))
    with pytest.raises(ValueError, match="Unexpected collection"):
        inspect_control(job, item, "nop")


def test_version_alias_uses_frozen_source_identity(tmp_path):
    job, item, proof = control(tmp_path)
    item.update(task_id="t02a-click-v2", source_task="t02a-click")
    assert inspect_control(job, item, "oracle")["task"] == "t02a-click-v2"
    proof["task_id"] = "unrelated-task"
    (job / "trial/verifier/results.json").write_text(json.dumps(proof))
    with pytest.raises(ValueError, match="Wrong task identity"):
        inspect_control(job, item, "oracle")
