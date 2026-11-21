"""Baseline runs: P2P / flaky / failing / skipped classification and harness-error handling."""
import sys
from pathlib import Path

import pytest

from gauntlet.analyzer.baseline import run_baseline, summarise, to_baseline_run
from gauntlet.analyzer.detect import detect_project
from gauntlet.analyzer.environment import LocalEnvironment, RawRun
from gauntlet.analyzer.errors import AnalyzerError
from gauntlet.analyzer.snapshot import take_snapshot
from gauntlet.models import BaselineRun

from .conftest import BASELINE_REPO


def _run(index, outcomes, exit_code=1):
    return BaselineRun(index=index, exit_code=exit_code, duration_s=0.1, outcomes=outcomes)


def test_summarise_classifies_every_node():
    runs = [
        _run(1, {"t::ok": "passed", "t::flaky": "passed", "t::bad": "failed", "t::err": "error", "t::skip": "skipped"}),
        _run(2, {"t::ok": "passed", "t::flaky": "failed", "t::bad": "failed", "t::err": "error", "t::skip": "skipped"}),
        _run(3, {"t::ok": "passed", "t::flaky": "passed", "t::bad": "failed", "t::err": "error", "t::skip": "skipped",
                 "t::new": "passed"}),
    ]
    report = summarise(runs)
    assert report.p2p == ["t::ok"]
    assert report.flaky == ["t::flaky", "t::new"]  # missing from some runs counts as flaky
    assert report.failing == ["t::bad", "t::err"]
    assert report.skipped == ["t::skip"]


@pytest.mark.parametrize("raw", [
    RawRun(index=1, exit_code=4, report={"tests": {}}, log_tail="usage error", duration_s=0.1),
    RawRun(index=2, exit_code=2, report={"tests": {}}, log_tail="interrupted", duration_s=0.1),
    RawRun(index=3, exit_code=-1, report=None, log_tail="killed", duration_s=0.1),
    RawRun(index=1, exit_code=0, report=None, log_tail="plugin never loaded", duration_s=0.1),
])
def test_harness_errors_stop_the_analysis(raw):
    with pytest.raises(AnalyzerError, match=f"baseline run {raw.index} did not complete"):
        to_baseline_run(raw)


def test_no_tests_collected_is_a_result_not_an_error():
    run = to_baseline_run(RawRun(index=1, exit_code=5, report={"tests": {}}, log_tail="", duration_s=0.0))
    assert run.outcomes == {}


def test_local_environment_end_to_end(git_repo, tmp_path):
    """Real pytest runs through the reporting plugin, using this interpreter (no venv, no network)."""
    root, _ = git_repo(BASELINE_REPO)
    snap = take_snapshot(root, "HEAD", tmp_path / "work" / "repo")
    info = detect_project(snap.path)
    env = LocalEnvironment(snap, info.python_version, info.install_cmd, info.test_cmd, tmp_path / "work",
                           python=Path(sys.executable))
    env.prepare()
    assert env.probe().python_version.startswith(f"{sys.version_info.major}.{sys.version_info.minor}")
    report = run_baseline(env, runs=3, timeout=120)
    assert report.p2p == ["tests/test_calc.py::test_add"]
    assert report.flaky == ["tests/test_calc.py::test_flaky"]
    assert report.failing == ["tests/test_calc.py::test_broken", "tests/test_calc.py::test_setup_error"]
    assert report.skipped == ["tests/test_calc.py::test_skipped"]
    assert all(r.collect_errors and "test_import_error" in r.collect_errors[0] for r in report.runs)
    assert [r.exit_code for r in report.runs] == [1, 1, 1]
