"""Harbor runs preserve earlier evidence and distinguish model identity from its agent harness."""
import json
import subprocess
from pathlib import Path

import pytest

from gauntlet.runner import harbor_backend as backend


@pytest.fixture
def task(tmp_path):
    task = tmp_path / "tasks" / "t01a-demo"
    (task / "tests").mkdir(parents=True)
    (task / "environment").mkdir()
    (task / "solution").mkdir()
    (task / "instruction.md").write_text("Build the feature.\n")
    (task / "task.toml").write_text(
        '[metadata.gauntlet]\nsource_task="t01a-demo"\ntemplate="T01"\nvariant="a"\ntouchpoint_level=1\n')
    (task / "tests" / "test.sh").write_text("#!/bin/sh\nexit 0\n")
    (task / "environment" / "Dockerfile").write_text("FROM scratch\n")
    (task / "solution" / "reference.patch").write_text("reference input\n")
    return task


@pytest.fixture(autouse=True)
def isolated_paths(monkeypatch, tmp_path):
    monkeypatch.setattr(backend, "JOBS", tmp_path / "jobs")
    monkeypatch.setattr(backend, "DATASETS", tmp_path / "datasets")


def _fake_harbor(monkeypatch, *, exit_code=0, collect=True, malformed=False, fail_launch=False, agent_failures=0):
    calls = []

    def run(cmd, **kwargs):
        calls.append(cmd)
        if cmd == ["harbor", "--version"]:
            return subprocess.CompletedProcess(cmd, 0, "0.25.0\n", "")
        if fail_launch:
            raise FileNotFoundError("private launch details")
        job = Path(cmd[cmd.index("-o") + 1]) / cmd[cmd.index("--job-name") + 1]
        if collect:
            data = Path(cmd[cmd.index("-p") + 1])
            samples = int(cmd[cmd.index("-k") + 1])
            for task in data.iterdir():
                for sample in range(samples):
                    verifier = job / f"{task.name}__attempt{sample}" / "verifier"
                    verifier.mkdir(parents=True)
                    result = {"rewards": {"reward": 1, "func": 1, "sec": 1, "p2p": 1}}
                    (verifier / "results.json").write_text("{broken" if malformed else json.dumps(result))
                    failure = {"exception_type": "NonZeroAgentExitCodeError",
                               "exception_message": "private provider token or command"} if sample < agent_failures else None
                    (verifier.parent / "result.json").write_text(json.dumps({"exception_info": failure}))
        return subprocess.CompletedProcess(cmd, exit_code, "private provider stdout", "private provider stderr")

    monkeypatch.setattr(backend.subprocess, "run", run)
    return calls


def _provenance(job):
    return json.loads((job / backend.PROVENANCE_FILE).read_text())


def test_repeated_jobs_preserve_existing_jobs_and_datasets(monkeypatch, task):
    _fake_harbor(monkeypatch)
    first, _ = backend.run_agent([task], "codex", "gpt-6.2-sol", 1, "eval-same")
    sentinel = first / "historical-evidence.txt"
    sentinel.write_text("preserve this\n")
    old_data = Path(_provenance(first)["dataset_path"])
    second, _ = backend.run_agent([task], "codex", "gpt-6.2-sol", 1, "eval-same")
    assert first != second
    assert sentinel.read_text() == "preserve this\n"
    assert old_data.is_dir() and (old_data / task.name).resolve() == task.resolve()
    assert len(list(backend.JOBS.iterdir())) == len(list(backend.DATASETS.iterdir())) == 2


def test_run_names_are_sanitized_and_cannot_escape_roots(monkeypatch, task):
    _fake_harbor(monkeypatch)
    job, code = backend.run_agent([task], "codex", "gpt-6.2-sol", 1, "../../harbor/codex:model name")
    assert code == 0 and job.parent == backend.JOBS
    assert Path(_provenance(job)["dataset_path"]).parent == backend.DATASETS
    assert ":" not in job.name and " " not in job.name and "/" not in job.name


def test_provenance_records_actual_configuration_and_input_fingerprints(monkeypatch, task):
    calls = _fake_harbor(monkeypatch)
    label = "harbor/codex:gpt-6.2-sol"
    trials = backend.run_and_collect([task], "codex", "gpt-6.2-sol", 2, label, concurrency=1)
    job = next(backend.JOBS.iterdir())
    record = _provenance(job)
    assert {t.model for t in trials} == {label} and len(trials) == 2
    assert record["agent"] == "codex" and record["requested_model"] == "gpt-6.2-sol"
    assert record["configuration_label"] == label and record["harbor_version"] == "0.25.0"
    assert record["exit_status"] == 0 and record["status"] == "completed"
    assert record["samples_per_task"] == 2 and record["concurrency"] == 1
    assert record["collected_trials"] == record["usable_trials"] == 2
    assert record["started_at_utc"] and record["finished_at_utc"] and record["collection_finished_at_utc"]
    assert record["tasks"] == [backend.task_manifest(task)]
    assert calls[1][calls[1].index("-m") + 1] == "gpt-6.2-sol"
    text = (job / backend.PROVENANCE_FILE).read_text()
    assert "private provider" not in text and "Build the feature" not in text


def test_same_model_in_different_harnesses_has_distinct_report_labels(monkeypatch, task):
    _fake_harbor(monkeypatch)
    codex = backend.run_and_collect([task], "codex", "gpt-6.2-sol", 1, "harbor/codex:gpt-6.2-sol")
    other = backend.run_and_collect([task], "terminus-2", "gpt-6.2-sol", 1, "harbor/terminus-2:gpt-6.2-sol")
    assert codex[0].model != other[0].model
    assert codex[0].task_id == other[0].task_id


def test_nonzero_exit_raises_and_preserves_provenance_without_provider_output(monkeypatch, task):
    _fake_harbor(monkeypatch, exit_code=17, collect=False)
    with pytest.raises(backend.HarborRunError, match="status 17") as caught:
        backend.run_and_collect([task], "codex", "gpt-6.2-sol", 1, "harbor/codex:gpt-6.2-sol")
    record = _provenance(caught.value.job)
    assert caught.value.returncode == record["exit_status"] == 17
    assert record["status"] == "harbor_error" and record["finished_at_utc"]
    assert "private provider" not in str(caught.value) + json.dumps(record)


def test_launch_failure_raises_and_records_unfinished_exit_status(monkeypatch, task):
    _fake_harbor(monkeypatch, fail_launch=True)
    with pytest.raises(backend.HarborRunError, match="could not be launched") as caught:
        backend.run_agent([task], "codex", "gpt-6.2-sol", 1, "smoke")
    record = _provenance(caught.value.job)
    assert record["status"] == "launch_error" and record["exit_status"] is None
    assert record["finished_at_utc"] and "private launch details" not in str(caught.value)


def test_zero_trials_cannot_silently_succeed(monkeypatch, task):
    _fake_harbor(monkeypatch, collect=False)
    with pytest.raises(backend.HarborRunError, match="no matching trials") as caught:
        backend.run_and_collect([task], "codex", "gpt-6.2-sol", 1, "smoke")
    record = _provenance(caught.value.job)
    assert record["status"] == "collection_error" and record["collected_trials"] == 0


def test_malformed_trial_outputs_are_collection_errors(monkeypatch, task):
    _fake_harbor(monkeypatch, malformed=True)
    with pytest.raises(backend.HarborRunError, match="Could not collect") as caught:
        backend.run_and_collect([task], "codex", "gpt-6.2-sol", 1, "smoke")
    assert _provenance(caught.value.job)["status"] == "collection_error"


@pytest.mark.parametrize(("n_failed", "status"), [(1, "partial"), (2, "no_usable_trials")])
def test_failed_agents_cannot_make_a_complete_matrix_from_verifier_rewards(monkeypatch, task, n_failed, status):
    from gauntlet.runner.collect import read_trials
    _fake_harbor(monkeypatch, agent_failures=n_failed)
    with pytest.raises(backend.HarborRunError, match="incomplete per-task matrix") as caught:
        backend.run_and_collect([task], "codex", "gpt-6.2-sol", 2, "test-cohort")
    job = caught.value.job
    record = _provenance(job)
    assert record["status"] == status
    assert record["expected_trials"] == record["collected_trials"] == 2
    assert record["usable_trials"] == 2 - n_failed
    saved = read_trials(job / record["collected_trial_file"])
    assert len(saved) == 2 and sum(t.usable for t in saved) == 2 - n_failed
    assert all(t.rewards["reward"] == 1 for t in saved)  # preserved diagnostic rewards cannot override errors
    assert "private provider token" not in (job / record["collected_trial_file"]).read_text()


def test_manifest_detects_instruction_test_and_environment_changes(task):
    before = backend.task_manifest(task)
    (task / "instruction.md").write_text("A different requirement\n")
    assert backend.task_manifest(task)["instruction_sha256"] != before["instruction_sha256"]
    (task / "tests" / "test.sh").write_text("#!/bin/sh\nexit 1\n")
    assert backend.task_manifest(task)["tests"]["sha256"] != before["tests"]["sha256"]
    (task / "environment" / "Dockerfile").write_text("FROM another-base\n")
    assert backend.task_manifest(task)["environment"]["sha256"] != before["environment"]["sha256"]


def test_manifest_does_not_read_dotenv_or_follow_symlink_targets(monkeypatch, task, tmp_path):
    (task / "environment" / ".env").write_text("private credential material\n")
    secret_target = tmp_path / "secret"
    secret_target.write_text("private symlink target\n")
    (task / "environment" / "link").symlink_to(secret_target)
    read_bytes = Path.read_bytes

    def guarded_read(path):
        assert path.name != ".env" and path != secret_target
        return read_bytes(path)

    monkeypatch.setattr(Path, "read_bytes", guarded_read)
    manifest = backend.task_manifest(task)
    assert manifest["environment"]["excluded_sensitive_files"] == [".env"]
    assert manifest["environment"]["files"]["link"]["type"] == "symlink"
    assert "private credential" not in json.dumps(manifest) and "private symlink" not in json.dumps(manifest)


@pytest.mark.parametrize("kwargs", [{"samples": 0}, {"concurrency": 0}, {"timeout_multiplier": 0},
                                    {"timeout_multiplier": float("nan")}])
def test_invalid_budgets_fail_before_creating_a_job(task, kwargs):
    args = {"samples": 1, "concurrency": 1, "timeout_multiplier": 1.0, **kwargs}
    with pytest.raises(ValueError, match="positive"):
        backend.run_agent([task], "codex", "gpt-6.2-sol", job_name="bad", **args)
    assert not backend.JOBS.exists() and not backend.DATASETS.exists()


def test_empty_dataset_or_duplicate_names_are_rejected(task):
    with pytest.raises(ValueError, match="at least one"):
        backend.dataset("empty", [])
    with pytest.raises(ValueError, match="distinct"):
        backend.dataset("duplicate", [task, task])
