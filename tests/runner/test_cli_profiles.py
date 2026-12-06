"""CLI provider routing, preflight, cohort identity, and failure reporting without model or Docker calls."""
from pathlib import Path
import json
from dataclasses import replace

import pytest

from typer.testing import CliRunner

from gauntlet.cli import app
from gauntlet.metrics.core import Trial
from gauntlet.runner import api_agent, collect, harbor_backend, local, plan


def _endpoint():
    return api_agent.Endpoint("https://api.openai.com/v1", "GAUNTLET_FAKE_OPENAI_KEY", provider="openai")


def test_missing_openai_key_fails_before_creating_trials(tmp_path, monkeypatch):
    monkeypatch.setattr(api_agent.Endpoint, "from_env", _endpoint)
    monkeypatch.delenv("GAUNTLET_FAKE_OPENAI_KEY", raising=False)
    monkeypatch.setattr(local, "create", lambda *_: (_ for _ in ()).throw(AssertionError("created a trial")))
    result = CliRunner().invoke(app, ["run", "--backend", "api", "--tasks", str(tmp_path), "--models", "m"])
    assert result.exit_code == 2 and "GAUNTLET_FAKE_OPENAI_KEY" in result.output


def test_openai_dry_run_needs_no_key_and_does_not_create_trials(tmp_path, monkeypatch):
    task = tmp_path / "t01a-example"
    task.mkdir()
    monkeypatch.setattr(api_agent.Endpoint, "from_env", _endpoint)
    monkeypatch.delenv("GAUNTLET_FAKE_OPENAI_KEY", raising=False)
    monkeypatch.setattr(plan, "plan", lambda *args: [plan.PlannedTrial("r", "api/openai:m", "full", 0, task, task.name)])
    monkeypatch.setattr(local, "create", lambda *_: (_ for _ in ()).throw(AssertionError("created a trial")))
    result = CliRunner().invoke(app, ["run", "--backend", "api", "--tasks", str(tmp_path), "--models", "m",
                                    "--kinds", "full", "--dry-run"])
    assert result.exit_code == 0, result.output
    assert "api/openai:m" in result.output and "https://api.openai.com/v1" in result.output


def test_api_routes_requested_model_separately_from_cohort_label(tmp_path, monkeypatch):
    task = tmp_path / "t01a-example"
    task.mkdir()
    (task / "instruction.md").write_text("Implement this feature.")
    monkeypatch.setattr(local, "RUNS_DIR", tmp_path / "runs")
    monkeypatch.setattr(api_agent.Endpoint, "from_env", _endpoint)
    monkeypatch.setenv("GAUNTLET_FAKE_OPENAI_KEY", "not-a-real-key")
    labels = []
    def make_plan(tasks, models, samples, kinds, only):
        labels.extend(models)
        return [plan.PlannedTrial("r", models[0], "full", 0, task, task.name)]
    monkeypatch.setattr(plan, "plan", make_plan)
    monkeypatch.setattr(harbor_backend, "task_manifest", lambda _: {"instruction_sha256": "hash"})
    calls = []
    monkeypatch.setattr(api_agent, "run_trial", lambda run_id, model, instruction, endpoint:
                        (calls.append((model, endpoint.provider)), {"finish_reason": "finish"})[1])
    monkeypatch.setattr(collect, "collect_local", lambda **kwargs: [
        Trial(labels[0], task.name, task.name, "T01", "a", 0, "full", 0, {"reward": 1})])
    out = tmp_path / "cohort" / "trials.jsonl"
    result = CliRunner().invoke(app, ["run", "--backend", "api", "--tasks", str(tmp_path), "--models", "m",
                                    "--kinds", "full", "--samples", "1", "--run-label", "cohort1",
                                    "--out-trials", str(out)])
    assert result.exit_code == 0, result.output
    assert calls == [("m", "openai")]
    assert collect.read_trials(out)[0].model == "api/openai:m/cohort1"
    assert (tmp_path / "runs/r/gauntlet-provenance.json").is_file()


def test_native_requires_explicit_staged_runtime(tmp_path):
    result = CliRunner().invoke(app, ["run", "--backend", "cli", "--agent", "codex", "--tasks", str(tmp_path),
                                    "--models", "m", "--kinds", "full"])
    assert result.exit_code == 2 and "--native-network" in result.output


def test_harbor_failure_is_not_printed_as_success(tmp_path, monkeypatch):
    monkeypatch.setattr(plan, "plan", lambda *args: [plan.PlannedTrial("r", "m", "full", 0, tmp_path, "t")])
    def fail(*args, **kwargs):
        raise harbor_backend.HarborRunError("failed", Path("job1"), 1)
    monkeypatch.setattr(harbor_backend, "run_and_collect", fail)
    result = CliRunner().invoke(app, ["run", "--backend", "harbor", "--tasks", str(tmp_path), "--models", "m",
                                    "--kinds", "full"])
    assert result.exit_code == 2 and "Harbor job:" in result.output
    assert "usable trials recorded" not in result.output


def test_native_harbor_cannot_overwrite_existing_observation(tmp_path, monkeypatch):
    task = tmp_path / "t01a-example"
    task.mkdir()
    monkeypatch.setattr(plan, "plan", lambda *args: [plan.PlannedTrial("r", "m", "full", 0, task, task.name)])
    monkeypatch.setattr(harbor_backend, "run_and_collect", lambda *args: (_ for _ in ()).throw(
        AssertionError("launched despite existing observation")))
    out = tmp_path / "trials.jsonl"
    collect.write_trials([Trial("harbor/codex:m", task.name, task.name, "T01", "a", 0, "full", 0,
                                {"reward": 1})], out)
    before = out.read_bytes()
    result = CliRunner().invoke(app, ["run", "--backend", "harbor", "--agent", "codex", "--tasks", str(tmp_path),
                                    "--models", "m", "--kinds", "full", "--samples", "1", "--out-trials", str(out)])
    assert result.exit_code == 2 and "preserve earlier evidence" in result.output
    assert out.read_bytes() == before


@pytest.mark.parametrize("change", ["budget", "endpoint", "task", "missing-provenance"])
def test_api_reuse_conflicts_preserve_prior_state_and_provenance(tmp_path, monkeypatch, change):
    monkeypatch.setattr(local, "RUNS_DIR", tmp_path / "runs")
    spec = local.TrialSpec("existing", str(tmp_path / "task"), "api/openai:m/cohort", "full", 0)
    provenance = {"provider": "openai", "base_url": "https://api.openai.com/v1",
                  "task": {"instruction_sha256": "original"}}
    with api_agent.prepare_trials([(spec, provenance)], tmp_path / "evidence"):
        pass
    state = local.load(spec.run_id)
    state.finished = True
    state.verify = {"rewards": {"reward": 1}}
    local._save(state)
    state_path = local.RUNS_DIR / spec.run_id / "state.json"
    provenance_path = state_path.with_name("gauntlet-provenance.json")
    expected_state = state_path.read_bytes()
    expected_provenance = provenance_path.read_bytes()
    incoming = json.loads(json.dumps(provenance))
    if change == "budget":
        spec = replace(spec, max_commands=spec.max_commands + 1)
    elif change == "endpoint":
        incoming["base_url"] = "https://another.test/v1"
    elif change == "task":
        incoming["task"]["instruction_sha256"] = "changed"
    else:
        provenance_path.unlink()
    with pytest.raises(api_agent.AgentError, match="new --run-label"):
        with api_agent.prepare_trials([(spec, incoming)], tmp_path / "evidence"):
            pytest.fail("conflicting result was accepted")
    assert state_path.read_bytes() == expected_state
    if change == "missing-provenance":
        assert not provenance_path.exists()
    else:
        assert provenance_path.read_bytes() == expected_provenance


def test_api_batch_checks_every_trial_before_creating_any(tmp_path, monkeypatch):
    monkeypatch.setattr(local, "RUNS_DIR", tmp_path / "runs")
    old = local.TrialSpec("old", str(tmp_path), "m", "full", 0)
    provenance = {"task": {"instruction_sha256": "original"}}
    with api_agent.prepare_trials([(old, provenance)], tmp_path / "evidence"):
        pass
    fresh = replace(old, run_id="fresh", sample=1)
    with pytest.raises(api_agent.AgentError, match="configuration changed"):
        with api_agent.prepare_trials([(fresh, provenance), (replace(old, max_commands=2), provenance)],
                                      tmp_path / "evidence"):
            pytest.fail("batch conflict was accepted")
    assert not (local.RUNS_DIR / "fresh").exists()
    # Failed preflight must release all observation locks.
    with api_agent.prepare_trials([(old, provenance)], tmp_path / "evidence"):
        pass


@pytest.mark.parametrize("started", ["command", "conversation"])
def test_api_rejects_unfinished_started_observation(tmp_path, monkeypatch, started):
    monkeypatch.setattr(local, "RUNS_DIR", tmp_path / "runs")
    spec = local.TrialSpec("interrupted", str(tmp_path), "m", "full", 0)
    provenance = {"task": {"instruction_sha256": "original"}}
    with api_agent.prepare_trials([(spec, provenance)], tmp_path / "evidence"):
        pass
    if started == "command":
        state = local.load(spec.run_id)
        state.commands = 1
        state.container = "existing-mutated-container"
        local._save(state)
    else:
        (local.RUNS_DIR / spec.run_id / "conversation.jsonl").write_text('{"step": 1}\n')
    state_before = (local.RUNS_DIR / spec.run_id / "state.json").read_bytes()
    with pytest.raises(api_agent.AgentError, match="started but did not finish"):
        with api_agent.prepare_trials([(spec, provenance)], tmp_path / "evidence"):
            pytest.fail("conversation restarted against partially consumed observation")
    assert (local.RUNS_DIR / spec.run_id / "state.json").read_bytes() == state_before


def test_cli_reuse_conflict_returns_two_without_starting_or_rewriting(tmp_path, monkeypatch):
    monkeypatch.setattr(local, "RUNS_DIR", tmp_path / "runs")
    monkeypatch.setattr(collect, "EVIDENCE", tmp_path / "evidence")
    monkeypatch.setattr(api_agent.Endpoint, "from_env", _endpoint)
    monkeypatch.setenv("GAUNTLET_FAKE_OPENAI_KEY", "not-a-real-key")
    task = tmp_path / "task"
    task.mkdir()
    (task / "instruction.md").write_text("feature")
    monkeypatch.setattr(plan, "plan", lambda *args: [plan.PlannedTrial("r", "api/openai:m/cohort", "full", 0,
                                                                    task, task.name)])
    monkeypatch.setattr(harbor_backend, "task_manifest", lambda _: {"instruction_sha256": "original"})
    monkeypatch.setattr(api_agent, "run_trial", lambda *args: {"skipped": "test"})
    monkeypatch.setattr(collect, "collect_local", lambda **kwargs: [])
    args = ["run", "--backend", "api", "--tasks", str(tmp_path), "--models", "m", "--kinds", "full",
            "--samples", "1", "--run-label", "cohort", "--out-trials", str(tmp_path / "trials.jsonl")]
    assert CliRunner().invoke(app, args).exit_code == 0
    before = {p.name: p.read_bytes() for p in (local.RUNS_DIR / "r").iterdir()}
    monkeypatch.setattr(api_agent, "run_trial", lambda *args: pytest.fail("conflicting trial started"))
    result = CliRunner().invoke(app, [*args, "--max-commands", "17"])
    assert result.exit_code == 2 and "new --run-label" in result.output
    assert {p.name: p.read_bytes() for p in (local.RUNS_DIR / "r").iterdir()} == before
