"""Pytest plugin that records the exact outcome of every test node id.

Loaded with `-p gauntlet_pytest_report` inside the repository's own environment and writes JSON to the
path in $GAUNTLET_REPORT. Standalone on purpose: it must not import Gauntlet.

Outcome per node id is the worst phase: error (setup/teardown failed) > failed > skipped > passed.
Tests are listed in execution order (validators report the first failing test).
"""
import json
import os
import signal

import pytest

_RANK = {"passed": 0, "skipped": 1, "failed": 2, "error": 3}
_results = {}
_collect_errors = []
_messages = {}  # node id -> tail of the failure report (for repair prompts), failures and errors only


_TIMEOUT = float(os.environ.get("GAUNTLET_TEST_TIMEOUT") or 0)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_call(item):
    """Optional per-test timeout ($GAUNTLET_TEST_TIMEOUT seconds): a test that hangs on an implementation fails
    (like pytest-timeout) instead of stalling the whole run until the container timeout. pytest.fail raises a
    BaseException, so a test's own `except Exception` cannot swallow it."""
    if not _TIMEOUT or not hasattr(signal, "SIGALRM"):
        yield
        return

    def _expire(signum, frame):
        pytest.fail(f"test exceeded the {_TIMEOUT:g}s per-test timeout", pytrace=False)

    previous = signal.signal(signal.SIGALRM, _expire)
    signal.setitimer(signal.ITIMER_REAL, _TIMEOUT)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


def _record(nodeid, outcome):
    previous = _results.get(nodeid)
    if previous is None or _RANK[outcome] > _RANK[previous]:
        _results[nodeid] = outcome


def _message(report):
    if report.failed and report.nodeid not in _messages:
        try:
            text = report.longreprtext
        except Exception:  # noqa: BLE001 - a report without text is still an outcome
            text = str(report.longrepr)
        _messages[report.nodeid] = text[-1200:]


def pytest_runtest_logreport(report):
    _message(report)
    if report.when == "call":
        if report.passed:
            _record(report.nodeid, "passed")
        elif report.skipped:
            _record(report.nodeid, "skipped")  # includes xfail
        else:
            _record(report.nodeid, "failed")
    elif report.failed:
        _record(report.nodeid, "error")
    elif report.skipped and report.when == "setup":
        _record(report.nodeid, "skipped")


def pytest_collectreport(report):
    if report.failed:
        _collect_errors.append(f"{report.nodeid}: {str(report.longrepr)[-1500:]}")


def pytest_sessionfinish(session, exitstatus):
    path = os.environ.get("GAUNTLET_REPORT")
    if not path:
        return
    payload = {"exitstatus": int(exitstatus), "tests": dict(_results),  # execution order
               "collect_errors": _collect_errors, "messages": dict(_messages)}
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=1)
