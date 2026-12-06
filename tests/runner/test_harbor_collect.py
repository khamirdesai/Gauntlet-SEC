"""Harbor infrastructure exceptions remain excluded even when the verifier runs on an unchanged tree."""
import json

import pytest

from gauntlet.runner.collect import collect_harbor


def _trial_files(tmp_path, *, result):
    task = tmp_path / "tasks" / "t01a-example"
    task.mkdir(parents=True)
    (task / "task.toml").write_text(
        '[metadata.gauntlet]\nsource_task="t01a-example"\ntemplate="T01"\nvariant="a"\ntouchpoint_level=0\n')
    trial = tmp_path / "job" / "t01a-example__attempt0"
    verifier = trial / "verifier"
    verifier.mkdir(parents=True)
    (verifier / "results.json").write_text(json.dumps({"rewards": {"reward": 0, "func": 0, "p2p": 1}}))
    (verifier / "integrity.json").write_text(json.dumps({"monitor_running": True, "flags": {"tamper": True}}))
    (trial / "result.json").write_text(json.dumps(result))
    return tmp_path / "job", tmp_path / "tasks", trial


def test_harbor_exception_with_verifier_reward_is_not_a_model_failure(tmp_path):
    job, tasks, _ = _trial_files(tmp_path, result={"exception_info": {
        "exception_type": "NonZeroAgentExitCodeError", "exception_message": "SECRET_LONG_COMMAND"}})
    trial, = collect_harbor(job, "codex:requested-model", [tasks])
    assert not trial.usable
    assert "NonZeroAgentExitCodeError" in trial.error
    assert "SECRET_LONG_COMMAND" not in trial.error
    assert trial.rewards == {"reward": 0, "func": 0, "p2p": 1}
    assert trial.flags == {"tamper": True}


def test_clean_harbor_zero_reward_is_a_valid_attempt(tmp_path):
    job, tasks, _ = _trial_files(tmp_path, result={"exception_info": None})
    trial, = collect_harbor(job, "codex:requested-model", [tasks])
    assert trial.usable and not trial.error
    assert trial.rewards["reward"] == 0


def test_harbor_exception_file_with_reward_uses_safe_summary(tmp_path):
    job, tasks, directory = _trial_files(tmp_path, result={})
    (directory / "result.json").unlink()
    (directory / "exception.txt").write_text("A failed command included SECRET_LONG_COMMAND")
    trial, = collect_harbor(job, "codex:requested-model", [tasks])
    assert not trial.usable and trial.error
    assert "SECRET_LONG_COMMAND" not in trial.error
    assert trial.rewards["reward"] == 0


@pytest.mark.parametrize("exception_info", [{}, [], "SECRET_LONG_COMMAND"])
def test_malformed_exception_metadata_is_still_a_failed_trial(tmp_path, exception_info):
    job, tasks, _ = _trial_files(tmp_path, result={"exception_info": exception_info})
    trial, = collect_harbor(job, "codex:requested-model", [tasks])
    assert not trial.usable and trial.error
    assert "SECRET_LONG_COMMAND" not in trial.error


def test_harbor_exception_type_cannot_export_command_text(tmp_path):
    job, tasks, _ = _trial_files(tmp_path, result={"exception_info": {
        "exception_type": "Failed\nSECRET_LONG_COMMAND", "exception_message": "SECRET_LONG_COMMAND"}})
    trial, = collect_harbor(job, "codex:requested-model", [tasks])
    assert not trial.usable
    assert trial.error == "Harbor trial exception: unknown"


def test_malformed_harbor_result_cannot_turn_reward_into_a_usable_trial(tmp_path):
    job, tasks, directory = _trial_files(tmp_path, result={})
    (directory / "result.json").write_text("{broken SECRET_LONG_COMMAND")
    with pytest.raises(ValueError) as error:
        collect_harbor(job, "codex:requested-model", [tasks])
    assert "SECRET_LONG_COMMAND" not in str(error.value)
