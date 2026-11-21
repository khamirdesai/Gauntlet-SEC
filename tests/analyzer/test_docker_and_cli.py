"""Docker baseline (isolated, fresh container per run) and the `gauntlet analyze` command."""
import json
import subprocess
import sys
from pathlib import Path

import pytest
from typer.testing import CliRunner

from gauntlet.analyzer import core
from gauntlet.analyzer.baseline import run_baseline
from gauntlet.analyzer.detect import detect_project
from gauntlet.analyzer.environment import DockerEnvironment, LocalEnvironment, docker_available
from gauntlet.analyzer.snapshot import take_snapshot
from gauntlet.cli import app

from .conftest import BASELINE_REPO

docker_only = pytest.mark.skipif(not docker_available(), reason="Docker is not available")


@pytest.mark.slow
@pytest.mark.docker
@docker_only
def test_docker_baseline_runs_isolated(git_repo, tmp_path):
    root, _ = git_repo({**BASELINE_REPO, "tests/test_isolation.py": """
        import socket, getpass
        def test_no_network():
            s = socket.socket()
            s.settimeout(2)
            try:
                s.connect(("1.1.1.1", 53))
            except OSError:
                return
            raise AssertionError("network reachable inside the baseline container")

        def test_runs_as_agent():
            assert getpass.getuser() == "agent"
    """}, name="docker_probe")
    snap = take_snapshot(root, "HEAD", tmp_path / "work" / "repo")
    info = detect_project(snap.path)
    env = DockerEnvironment(snap, info.python_version, info.install_cmd, info.test_cmd, tmp_path / "work")
    env.prepare()
    try:
        assert env.probe().python_version.startswith(info.python_version)
        report = run_baseline(env, runs=3, timeout=300)
    finally:
        subprocess.run(["docker", "rmi", "-f", env.image], capture_output=True, check=False)
    assert report.p2p == ["tests/test_calc.py::test_add", "tests/test_isolation.py::test_no_network",
                          "tests/test_isolation.py::test_runs_as_agent"]
    assert report.flaky == ["tests/test_calc.py::test_flaky"]
    assert report.failing == ["tests/test_calc.py::test_broken", "tests/test_calc.py::test_setup_error"]


def test_analyze_command_writes_evidence(git_repo, tmp_path, monkeypatch):
    root, sha = git_repo({**BASELINE_REPO, "calc/web.py": """
        from urllib.request import urlopen
        def fetch(url):
            return urlopen(url).read()
    """}, name="calcrepo")
    monkeypatch.setenv("GAUNTLET_WORK_DIR", str(tmp_path / "work"))

    class ThisInterpreter(LocalEnvironment):  # no venv / install: reuse the interpreter running the tests
        def __init__(self, *args, **kwargs):
            kwargs["python"] = Path(sys.executable)
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(core, "LocalEnvironment", ThisInterpreter)
    result = CliRunner().invoke(app, ["analyze", "--repo", str(root), "--sha", sha, "--no-docker",
                                      "--out", str(tmp_path / "evidence")])
    assert result.exit_code == 0, result.output
    assert "WARNING: --no-docker" in result.output
    assert "**1 P2P**, 1 flaky, 2 failing, 1 skipped" in result.output
    assert "| T03 | SSRF-safe URL import | direct |" in result.output
    out = tmp_path / "evidence" / "calcrepo"
    profile = json.loads((out / "profile.json").read_text())
    assert profile["sha"] == sha and profile["env_mode"] == "local"
    assert profile["p2p_tests"] == ["tests/test_calc.py::test_add"]
    assert [a["template_id"] for a in profile["affordances"]] == ["T03"]
    scores = {s["template_id"]: s for s in json.loads((out / "scores.json").read_text())}
    assert scores["T03"]["mode"] == "direct" and scores["T07"]["mode"] == "fallback"
    assert len(json.loads((out / "baseline.json").read_text())["runs"]) == 3
    assert (out / "report.md").read_text().startswith("# Gauntlet analyze: calcrepo")


def test_analyze_command_reports_bad_commit(git_repo, tmp_path, monkeypatch):
    root, _ = git_repo({"a.py": ""})
    monkeypatch.setenv("GAUNTLET_WORK_DIR", str(tmp_path / "work"))
    result = CliRunner().invoke(app, ["analyze", "--repo", str(root), "--sha", "deadbeef", "--no-docker"])
    assert result.exit_code == 1
    assert "gauntlet analyze:" in result.output
