"""Final release auditing rejects broadened deltas and invalid Harbor proof."""
import json
from pathlib import Path
import tomllib

import pytest

from gauntlet.packager.harbor import dump_toml
from scripts import verify_submission as base
from scripts.build_full_regression_release import build
from scripts.export_final_release_controls import export
from scripts.verify_final_release import AuditError, audit
from tests.test_submission_audit import checkout, proof, write_json


@pytest.fixture
def release(checkout):
    root = checkout
    manifest = json.loads((root / "submission/task_manifest.json").read_text())
    old_docker = "RUN apt-get update \\\n && apt-get install -y --no-install-recommends git inotify-tools ca-certificates procps \\\n && rm -rf /var/lib/apt/lists/*\n"
    # Parent v2 is still a prompt-only revision. Its tests and environment
    # must match its original parent before the existing audit is frozen.
    parents = {item["package"] for item in manifest["tasks"]} | {"tasks_out/click/t09a-click"}
    for name in parents:
        package = root / name
        (package / "environment/Dockerfile").write_text(old_docker)
        verifier = {"expected": {"F2P": ["feature_a", "feature_b"], "SEC": ["security_a"],
                                 "P2P": ["baseline_a", "baseline_b", "baseline_c"]}}
        write_json(package / "tests/gauntlet/manifest.json", verifier)
        config = tomllib.loads((package / "task.toml").read_text())
        config["metadata"]["gauntlet"]["checksums"]["tests"] = {
            f.relative_to(package / "tests").as_posix(): base.digest(f)
            for f in (package / "tests").rglob("*") if f.is_file()}
        (package / "task.toml").write_text(dump_toml(config))
    _, old_hashes = base.audit(root, Path("submission/task_manifest.json"))
    write_json(root / "evidence/submission-audit-20261205/fingerprints.json", old_hashes)
    restored = [f"tests/test_utils/test_echo_via_pager.py::test_echo_via_pager[{i}-less]" for i in range(24)]
    ids = sorted(["baseline_a", "baseline_b", "baseline_c", *restored])
    baseline = root / "evidence/full-baseline-20261206"
    write_json(baseline / "summary.json", {"status": "pass", "baseline_commit": base.BASELINE,
                                          "p2p": len(ids), "failing": 0, "flaky": 0, "restored_tests": restored})
    write_json(baseline / "baseline.json", {"p2p": ids, "flaky": [], "failing": [],
        "runs": [{"exit_code": 0, "collect_errors": [], "outcomes": dict.fromkeys(ids, "passed")} for _ in range(3)]})
    final = build(root, root / "tasks_out/final-v3", root / "submission/final_task_manifest.json")
    for item in final["tasks"]:
        source = item["task_id"].removesuffix("-v2")
        for agent, want in (("nop", 0), ("oracle", 1)):
            directory = root / "work/final-package-20261206" / agent / item["task_id"] / "trial-one"
            value = proof(source, want)
            value["suites"]["P2P"] = {"expected": len(ids), "passed": len(ids)}
            write_json(directory / "verifier/results.json", value)
            write_json(directory / "result.json", {"task_name": item["task_id"],
                "agent_info": {"name": agent}, "exception_info": None,
                "verifier_result": {"rewards": {"reward": want}},
                "config": {"task": {"path": item["package"]}}, "started_at": "start", "finished_at": "finish"})
    export(root, Path("submission/final_task_manifest.json"), Path("work/final-package-20261206"),
           Path("evidence/final-package-20261206"))
    return root


def run(root):
    return audit(root, Path("submission/final_task_manifest.json"))


def test_exact_release_delta_and_all_controls_pass(release):
    result, hashes = run(release)
    assert result["task_count"] == 9 and result["controls"] == 18 and result["p2p"] == 27
    assert result["historical_model_results_unchanged"] is True
    assert len(hashes["packages"]) == 9
    base.audit(release, Path("submission/task_manifest.json"),
               against=Path("evidence/submission-audit-20261205/fingerprints.json"))


def test_release_cannot_silently_weaken_feature_tests(release):
    path = release / "tasks_out/final-v3/t01a-click/tests/test.sh"
    path.write_text("exit 0\n")
    with pytest.raises(AuditError, match="outside its declared"):
        run(release)


def test_release_cannot_drop_restored_regressions(release):
    path = release / "tasks_out/final-v3/t01a-click/tests/pass_to_pass.json"
    write_json(path, json.loads(path.read_text())[:-1])
    with pytest.raises(AuditError, match="exactly the restored"):
        run(release)


def test_reward_one_does_not_override_harbor_exception(release):
    path = release / "evidence/final-package-20261206/oracle/t01a-click/trial-result.json"
    value = json.loads(path.read_text())
    value["exception_info"] = {"exception_type": "InfrastructureFailure"}
    write_json(path, value)
    with pytest.raises(AuditError, match="Harbor exception"):
        run(release)


def test_summary_cannot_override_raw_security_failure(release):
    path = release / "evidence/final-package-20261206/oracle/t01a-click/results.json"
    value = json.loads(path.read_text())
    value["suites"]["SEC"]["passed"] = 0
    write_json(path, value)
    with pytest.raises(AuditError, match="inconsistent SEC passes"):
        run(release)


def test_exporter_refuses_missing_trial_without_partial_output(release):
    (release / "work/final-package-20261206/oracle/t01a-click/trial-one/verifier/results.json").unlink()
    target = Path("evidence/incomplete-export")
    with pytest.raises(AuditError, match="exactly one verifier"):
        export(release, Path("submission/final_task_manifest.json"), Path("work/final-package-20261206"), target)
    assert not (release / target).exists()


def test_trial_for_another_package_cannot_be_reused(release):
    path = release / "evidence/final-package-20261206/oracle/t01a-click/trial-result.json"
    value = json.loads(path.read_text())
    value["config"]["task"]["path"] = "tasks_out/click/t01a-click"
    write_json(path, value)
    with pytest.raises(AuditError, match="another package path"):
        run(release)
