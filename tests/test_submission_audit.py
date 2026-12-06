"""Submission audits must reject drift and missing or mismatched evidence."""
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil

import pytest

_SPEC = importlib.util.spec_from_file_location("verify_submission", Path(__file__).parents[1] / "scripts/verify_submission.py")
audit_tool = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(audit_tool)


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


def proof(source, expected):
    rewards = {"reward": float(expected), "all_pass": expected, "blocked": 0, "f2p": expected,
               "func": expected, "sec": expected, "p2p": 1}
    return {"task_id": source, "twin": False, "report_found": True, "rewards": rewards,
            "suites": {suite: {"expected": count, "passed": count if expected or suite == "P2P" else 0}
                       for suite, count in (("F2P", 2), ("SEC", 1), ("P2P", 3))}}


@pytest.fixture
def checkout(tmp_path):
    manifest = {"submission_owner": "Khamir Desai", "baseline_commit": audit_tool.BASELINE,
                "dataset": "tasks_out/submission", "task_count": 9, "tasks": []}
    records = []
    for i in range(1, 10):
        source = f"t{i:02d}a-click"
        old = tmp_path / "tasks_out/click" / source
        for name in audit_tool.REQUIRED:
            path = old / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("fixture\n")
        write_json(old / "tests/fail_to_pass.json", ["feature_a", "feature_b", "security_a"])
        write_json(old / "tests/pass_to_pass.json", ["baseline_a", "baseline_b", "baseline_c"])
        checksums = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (old / "tests").iterdir()}
        toml = f'''schema_version = "1.4"
[task]
name = "gauntlet/{source}"
[metadata]
base_commit = "{audit_tool.BASELINE}"
repo_url = "https://github.com/pallets/click"
repo_license = "BSD-3-Clause"
task_license = "BSD-3-Clause"
starts_from_unmodified_commit = true
[metadata.gauntlet]
task_id = "{source}"
source_task = "{source}"
upstream_sha = "{audit_tool.BASELINE}"
squashed_commit = "{'a' * 40}"
twin = false
template = "T{i:02d}"
[metadata.gauntlet.counts]
f2p = 2
sec = 1
p2p = 3
[metadata.gauntlet.checksums.tests]
''' + "\n".join(f'{json.dumps(k)} = {json.dumps(v)}' for k, v in checksums.items()) + '''
[environment]
network_mode = "no-network"
[agent]
user = "agent"
'''
        (old / "task.toml").write_text(toml)
        task_id, package, validation = source, f"tasks_out/click/{source}", "evidence/package/click/summary.md"
        nop, oracle = proof(source, 0), proof(source, 1)
        if i == 9:
            task_id, package, validation = source + "-v2", f"tasks_out/revisions/{source}-v2", "evidence/package/t09-revision/summary.md"
            current = tmp_path / package
            shutil.copytree(old, current)
            (current / "instruction.md").write_text("clarified fixture\n")
            parent_hash = audit_tool.digest(old / "instruction.md")
            current_hash = audit_tool.digest(current / "instruction.md")
            toml = toml.replace(f'name = "gauntlet/{source}"', f'name = "gauntlet/{task_id}"')
            toml = toml.replace('[metadata]\n', f'''[metadata]
instruction_revision = "2"
revises_task = "gauntlet/{source}"
parent_instruction_sha256 = "{parent_hash}"
instruction_sha256 = "{current_hash}"
''')
            (current / "task.toml").write_text(toml)
            directory = tmp_path / "evidence/package/t09-revision"
            write_json(directory / "summary.json", {"revision": task_id, "parent_package": f"tasks_out/click/{source}",
                       "package": package, "baseline_commit": audit_tool.BASELINE,
                       "instruction_sha256": {"parent": parent_hash, "revision": current_hash},
                       "validation": {"nop": {"reward": nop["rewards"], "exception": None},
                                      "oracle": {"reward": oracle["rewards"], "exception": None}}})
            write_json(directory / "nop/results.json", nop)
            write_json(directory / "oracle/results.json", oracle)
        else:
            records.append({"task_id": source, "twin": False, "ok": True, "base_commit": "a" * 40,
                            "nop": nop["rewards"], "oracle": oracle["rewards"]})
            for kind, value in (("nop", nop), ("oracle", oracle)):
                write_json(tmp_path / f"evidence/package/click/{kind}/{source}/results.json", value)
        write_json(tmp_path / f"evidence/{source}/gates.json", [{"gate": f"G{j}", "passed": True} for j in range(1, 9)])
        (tmp_path / validation).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / validation).write_text("Recorded proof\n")
        selected = tmp_path / "tasks_out/submission" / task_id
        selected.parent.mkdir(parents=True, exist_ok=True)
        selected.symlink_to(tmp_path / package, target_is_directory=True)
        manifest["tasks"].append({"task_id": task_id, "path": f"tasks_out/submission/{task_id}",
                                  "package": package, "validation": validation})
    write_json(tmp_path / "evidence/package/click/summary.json", {"records": records})
    write_json(tmp_path / "evidence/variation/divergence.json", {"library": {f"T{i:02d}": {} for i in range(1, 10)}})
    (tmp_path / "evidence/variation/divergence.md").write_text("Recorded library divergence\n")
    write_json(tmp_path / "submission/task_manifest.json", manifest)
    return tmp_path


def run(root, **kwargs):
    return audit_tool.audit(root, Path("submission/task_manifest.json"), **kwargs)


def test_current_mapping_hashes_and_revision_are_reviewable(checkout):
    result, fingerprints = run(checkout)
    assert result["task_count"] == 9 and result["fresh_execution"] is False
    assert result["tasks"][-1]["instruction_revision"] == "2"
    assert result["tasks"][-1]["source_task"] == "t09a-click"
    assert len(fingerprints["packages"]) == 9
    output = json.dumps((result, fingerprints))
    assert str(checkout) not in output and '"work/' not in output
    text = audit_tool.markdown(result, checkout, checkout / "evidence/audit")
    assert "no fresh execution" in text and "../../tasks_out/revisions/t09a-click-v2" in text


def test_broken_selection_mapping_is_rejected(checkout):
    path = checkout / "tasks_out/submission/t01a-click"
    path.unlink()
    path.symlink_to(checkout / "tasks_out/click/t02a-click", target_is_directory=True)
    with pytest.raises(audit_tool.AuditError, match="mapping differs"):
        run(checkout)


def test_missing_verifier_proof_is_rejected(checkout):
    (checkout / "evidence/package/click/nop/t01a-click/results.json").unlink()
    with pytest.raises(audit_tool.AuditError, match="Missing path"):
        run(checkout)


def test_evidence_symlink_cannot_read_private_target(checkout):
    private = checkout / ".env"
    private.write_text("PRIVATE_TEST_VALUE")
    target = checkout / "evidence/package/click/nop/t01a-click/results.json"
    target.unlink()
    target.symlink_to(private)
    with pytest.raises(audit_tool.AuditError, match="Private path target refused"):
        run(checkout)


def test_tampered_packaged_test_is_rejected(checkout):
    (checkout / "tasks_out/click/t01a-click/tests/test.sh").write_text("exit 0\n")
    with pytest.raises(audit_tool.AuditError, match="checksum differs"):
        run(checkout)


def test_summary_cannot_override_failed_raw_verifier(checkout):
    path = checkout / "evidence/package/click/oracle/t01a-click/results.json"
    value = json.loads(path.read_text())
    value["rewards"]["reward"] = 0
    write_json(path, value)
    with pytest.raises(audit_tool.AuditError, match="expected reward 1"):
        run(checkout)


def test_wrong_baseline_is_rejected(checkout):
    path = checkout / "tasks_out/click/t01a-click/task.toml"
    path.write_text(path.read_text().replace(audit_tool.BASELINE, "b" * 40))
    with pytest.raises(audit_tool.AuditError, match="baseline mismatch"):
        run(checkout)


def test_stale_instruction_revision_proof_is_rejected(checkout):
    (checkout / "tasks_out/revisions/t09a-click-v2/instruction.md").write_text("another revision\n")
    with pytest.raises(audit_tool.AuditError, match="instruction checksum differs"):
        run(checkout)


def test_revision_cannot_silently_change_reference(checkout):
    (checkout / "tasks_out/revisions/t09a-click-v2/solution/reference.patch").write_text("changed\n")
    with pytest.raises(audit_tool.AuditError, match="revised solution differs"):
        run(checkout)


def test_against_previous_fingerprints_detects_unprotected_file_drift(checkout):
    _, fingerprint = run(checkout)
    write_json(checkout / "evidence/previous-fingerprints.json", fingerprint)
    assert run(checkout, against=Path("evidence/previous-fingerprints.json"))[0]["against_prior_fingerprints"]
    (checkout / "tasks_out/click/t01a-click/instruction.md").write_text("different unversioned instructions\n")
    with pytest.raises(audit_tool.AuditError, match="fingerprint differs"):
        run(checkout, against=Path("evidence/previous-fingerprints.json"))


def test_sensitive_file_is_rejected_before_reading(checkout, monkeypatch):
    (checkout / "tasks_out/click/t01a-click/.env").write_text("DO_NOT_READ_TEST_SECRET")
    original = Path.read_bytes
    def guard(path):
        assert path.name != ".env", "Audit read a secret file"
        return original(path)
    monkeypatch.setattr(Path, "read_bytes", guard)
    with pytest.raises(audit_tool.AuditError, match="Sensitive/unexpected package path"):
        run(checkout)


def test_missing_gate_and_extra_dataset_entry_fail_closed(checkout):
    path = checkout / "evidence/t01a-click/gates.json"
    write_json(path, [{"gate": "G1", "passed": True}])
    with pytest.raises(audit_tool.AuditError, match="gate proof missing"):
        run(checkout)
    (checkout / "tasks_out/submission/unlisted").mkdir()
    with pytest.raises(audit_tool.AuditError, match="Dataset entries differ"):
        run(checkout)


def test_cli_preserves_existing_audit_outputs(checkout, monkeypatch, capsys):
    monkeypatch.setattr(audit_tool, "__file__", str(checkout / "scripts/verify_submission.py"))
    assert audit_tool.main(["--out", "evidence/audit"]) == 0
    before = (checkout / "evidence/audit/summary.json").read_bytes()
    assert audit_tool.main(["--out", "evidence/audit"]) == 1
    assert (checkout / "evidence/audit/summary.json").read_bytes() == before
    assert "already exists" in capsys.readouterr().err
