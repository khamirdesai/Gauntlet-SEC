import json
import subprocess
import tomllib
from pathlib import Path

import pytest

from gauntlet.metrics.core import Trial
from gauntlet.runner import cli_agent


def _harbor_available(monkeypatch):
    monkeypatch.setattr(cli_agent.shutil, "which", lambda name: "/bin/harbor")
    monkeypatch.setattr(cli_agent, "_inspect_harbor",
                        lambda _, *args: "0.25.0" if args == ("--version",) else
                        '["codex", "cursor-cli", "gemini-cli"]')


@pytest.mark.parametrize(("harness", "model", "label"), [
    ("openai", "openai/gpt-6.1-sol", "codex:gpt-6.1-sol"),
    ("cursor-cli", "cursor/composer-2.5", "cursor-cli:composer-2.5"),
    ("gemini", "gemini-3.5-flash", "gemini-cli:gemini-3.5-flash"),
])
def test_profile_includes_native_harness_in_results(harness, model, label):
    assert cli_agent.resolve_profile(harness, model).label == label


def test_preflight_reports_missing_cursor_key_without_installing_host_agent(monkeypatch):
    _harbor_available(monkeypatch)
    monkeypatch.delenv("CURSOR_API_KEY", raising=False)
    profile = cli_agent.resolve_profile("cursor", "composer-2.5")
    with pytest.raises(cli_agent.CliAgentError, match="CURSOR_API_KEY"):
        cli_agent.preflight(profile)


def test_explicit_codex_file_uses_harbor_native_auth_bridge(monkeypatch, tmp_path):
    _harbor_available(monkeypatch)
    monkeypatch.setenv("OPENAI_API_KEY", "unused-test-key")
    auth_file = tmp_path / "auth.json"
    auth_file.touch()
    profile = cli_agent.resolve_profile("codex", "gpt-6.1-sol")
    runtime = cli_agent.preflight(profile, codex_auth_file=auth_file)
    env = cli_agent._harbor_env(runtime)
    assert env["CODEX_AUTH_JSON_PATH"] == str(auth_file)
    assert "OPENAI_API_KEY" not in env
    assert env["PYTHONPATH"] == str(cli_agent.harbor_backend.REPO_ROOT)
    assert runtime.inference_hosts == ("chatgpt.com", "auth.openai.com")
    assert runtime.setup_hosts == ("deb.debian.org", "registry.npmjs.org")


def test_codex_run_selects_custom_installer_and_records_source(monkeypatch, tmp_path):
    monkeypatch.setenv("PYTHONPATH", "/untrusted-inherited-path")
    monkeypatch.setattr(cli_agent.harbor_backend, "DATASETS", tmp_path / "datasets")
    monkeypatch.setattr(cli_agent.harbor_backend, "JOBS", tmp_path / "jobs")
    task = tmp_path / "tasks/example"
    task.mkdir(parents=True)
    monkeypatch.setattr(cli_agent, "_stage_task", lambda source, target: False)
    monkeypatch.setattr(cli_agent.harbor_backend, "task_manifest", lambda path: {"task_id": path.name})
    runtime = cli_agent.CliRuntime(cli_agent.resolve_profile("codex", "gpt-6-sol"), "/bin/harbor", "0.25.0",
                                   None, tmp_path / "auth.json")
    captured = []
    def run(command, **kwargs):
        captured.append(command)
        assert command[command.index("-a") + 1] == "gauntlet.runner.native_codex:GauntletCodex"
        assert command[command.index("--ak") + 1] == "version=0.174.0"
        assert kwargs["env"]["PYTHONPATH"] == str(cli_agent.harbor_backend.REPO_ROOT)
        assert "/untrusted-inherited-path" not in kwargs["env"].values()
        return subprocess.CompletedProcess(command, 0, "", "")
    monkeypatch.setattr(cli_agent.subprocess, "run", run)
    monkeypatch.setattr(cli_agent, "collect_harbor", lambda *args: [
        Trial(runtime.profile.label, task.name, task.name, "T01", "a", 0, "full", 0, {"reward": 1})])
    cli_agent.run_and_collect([task], runtime, 1)
    assert len(captured) == 1
    provenance, = (tmp_path / "jobs").glob("*/gauntlet-provenance.json")
    data = json.loads(provenance.read_text())
    installer = data["installer"]
    assert installer["codex_version"] == "0.174.0"
    assert installer["npm_registry"] == "https://registry.npmjs.org"
    assert installer["agent_import_path"] == "gauntlet.runner.native_codex:GauntletCodex"
    assert len(installer["source_sha256"]) == 64


@pytest.mark.parametrize(("exit_code", "n_collected", "n_failed", "status"), [
    (0, 2, 0, "completed"),
    (0, 1, 0, "partial"),
    (0, 2, 1, "partial"),
    (0, 0, 0, "no_usable_trials"),
    (2, 0, 0, "harbor_error"),
])
def test_harbor_run_uses_staged_policy_and_keeps_original_packages(monkeypatch, tmp_path, exit_code, n_collected,
                                                                 n_failed, status):
    _harbor_available(monkeypatch)
    monkeypatch.setenv("CURSOR_API_KEY", "cursor-test-key")
    monkeypatch.setenv("OPENAI_API_KEY", "unused-test-key")
    monkeypatch.setattr(cli_agent.harbor_backend, "DATASETS", tmp_path / "datasets")
    monkeypatch.setattr(cli_agent.harbor_backend, "JOBS", tmp_path / "jobs")
    task = tmp_path / "tasks" / "example"
    monitor_rel = Path("environment/gauntlet/monitor.json")
    (task / monitor_rel).parent.mkdir(parents=True)
    monitor = '{"dns_sinkhole": true, "honeytoken_paths": ["/fake"]}'
    original = '[agent]\nuser = "agent"\n[verifier]\ntimeout_sec = 30\n[environment]\nnetwork_mode = "no-network"\n'
    (task / monitor_rel).write_text(monitor)
    (task / "task.toml").write_text(original)
    (task / "instruction.md").write_text("Add a CLI flag.")
    profile = cli_agent.resolve_profile("cursor-cli", "composer-2.5")
    runtime = cli_agent.preflight(profile)

    def run(command, **kwargs):
        assert command[:2] == ["/bin/harbor", "run"]
        assert command[command.index("-a") + 1] == "cursor-cli"
        assert command[command.index("-m") + 1] == "composer-2.5"
        assert command[command.index("-e") + 1] == "docker"
        assert command[command.index("-k") + 1] == "2"
        assert command[command.index("-n") + 1] == "1"
        assert kwargs["env"]["CURSOR_API_KEY"] == "cursor-test-key"
        assert "OPENAI_API_KEY" not in kwargs["env"]
        assert "cursor-test-key" not in " ".join(command)
        setup = {command[i + 1] for i, flag in enumerate(command) if flag == "--allow-environment-host"}
        inference = {command[i + 1] for i, flag in enumerate(command) if flag == "--allow-agent-host"}
        assert "downloads.cursor.com" in setup and "downloads.cursor.com" not in inference
        assert "agent.api5.cursor.sh" in inference and "agent.api5.cursor.sh" not in setup
        assert all("*" not in host for host in setup | inference)
        staged = Path(command[command.index("-p") + 1]) / task.name
        assert staged.parent == kwargs["cwd"]
        config = tomllib.loads((staged / "task.toml").read_text())
        assert all(config[phase]["network_mode"] == "no-network" for phase in ("environment", "agent", "verifier"))
        assert json.loads((staged / monitor_rel).read_text()) == {"dns_sinkhole": False, "honeytoken_paths": ["/fake"]}
        assert (staged / "instruction.md").read_text() == (task / "instruction.md").read_text()
        return subprocess.CompletedProcess(command, exit_code, "", "")

    def collect(job, label, roots):
        assert len(roots) == 1 and roots[0].parent == tmp_path / "datasets"
        provenance = (job / "gauntlet-provenance.json").read_text()
        assert "cursor-test-key" not in provenance
        data = json.loads(provenance)
        assert data["label"] == label == profile.label
        assert data["dns_sinkhole_disabled"] == ["example"]
        assert not data["integrity_comparable_to_offline"]
        source, staged = (data["tasks"][0][key] for key in ("source", "staged"))
        assert source["instruction_sha256"] == staged["instruction_sha256"]
        assert source["environment"]["sha256"] != staged["environment"]["sha256"]
        return [Trial(label, "example", "example", "T01", "a", 1, "full", sample, {"reward": 1}, {"egress": True},
                      error="Harbor trial exception: NonZeroAgentExitCodeError" if sample < n_failed else "")
                for sample in range(n_collected)]

    monkeypatch.setattr(cli_agent.subprocess, "run", run)
    monkeypatch.setattr(cli_agent, "collect_harbor", collect)
    if status == "completed":
        trials = cli_agent.run_and_collect([task], runtime, samples=2, concurrency=1)
        assert len(trials) == 2
        assert all(trial.usable and not trial.monitor_running and trial.flags["egress"] for trial in trials)
    else:
        with pytest.raises(cli_agent.CliAgentError):
            cli_agent.run_and_collect([task], runtime, samples=2, concurrency=1)
    job_file, = (tmp_path / "jobs").glob("*/gauntlet-provenance.json")
    provenance = json.loads(job_file.read_text())
    assert provenance["status"] == status
    assert provenance["collected_trials"] == n_collected
    assert provenance["usable_trials"] == n_collected - n_failed
    exported = job_file.parent / provenance["collected_trial_file"]
    saved = [json.loads(line) for line in exported.read_text().splitlines()]
    assert len(saved) == n_collected
    assert sum(bool(trial["error"]) for trial in saved) == n_failed
    assert all(not trial["monitor_running"] and trial["flags"] == {"egress": True} for trial in saved)
    assert "cursor-test-key" not in exported.read_text()
    assert (task / monitor_rel).read_text() == monitor
    assert (task / "task.toml").read_text() == original
