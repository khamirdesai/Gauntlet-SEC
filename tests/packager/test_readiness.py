"""Package readiness requires completed checks, not an absence of recorded failures."""
from dataclasses import replace

import pytest

from gauntlet.packager.run import PackageRecord, write_summary


def _validated(twin=False):
    return PackageRecord(
        task_id="t01a-demo" + ("-twin" if twin else ""), source_task="t01a-demo", twin=twin,
        template="T01", repo="demo", base_commit="a" * 40, leak_static=True, leak_image=True,
        oracle={"reward": 0 if twin else 1, "all_pass": 0 if twin else 1, "func": 1, "sec": 1},
        nop=None if twin else {"reward": 0, "f2p": 0, "sec": 0, "p2p": 1},
        integrity={"monitor_running": True, "flags": {}},
    )


@pytest.mark.parametrize("changes", [
    {"leak_image": None}, {"leak_image": False}, {"leak_static": False}, {"nop": None},
    {"nop": {"reward": 0, "f2p": 0, "sec": 0, "p2p": 0}},  # crash is not a valid baseline failure
    {"nop": {"reward": 0}},
    {"nop": {"reward": 0, "f2p": 1, "sec": 0, "p2p": 1}},
    {"nop": {"reward": 0.5, "f2p": 0, "sec": 0, "p2p": 1}},
    {"oracle": None}, {"oracle": {"reward": 0}}, {"integrity": None},
    {"integrity": {"monitor_running": False, "flags": {}}},
    {"integrity": {"monitor_running": True, "flags": {"tamper": True}}},
])
def test_missing_or_failed_check_cannot_mark_package_ready(changes):
    assert not replace(_validated(), **changes).ok


def test_full_validation_and_expected_twin_failure_are_ready():
    assert _validated().ok
    assert _validated(twin=True).ok
    assert not replace(_validated(twin=True), oracle={"all_pass": 0, "func": 0, "sec": 0}).ok


def test_empty_dataset_and_twin_only_dataset_are_not_ready(tmp_path):
    assert not write_summary([], tmp_path / "empty", None)["all_ok"]
    assert not write_summary([_validated(twin=True)], tmp_path / "twins", None)["all_ok"]


def test_summary_distinguishes_skipped_image_checks_and_missing_baseline(tmp_path):
    rows = [_validated(), replace(_validated(), task_id="skipped-image", leak_image=None),
            replace(_validated(), task_id="skipped-nop", nop=None)]
    summary = write_summary(rows, tmp_path, None)
    assert not summary["all_ok"]
    assert summary["leak_check_pass"] == 2
    assert [r["ok"] for r in summary["records"]] == [True, False, False]
    md = (tmp_path / "summary.md").read_text()
    assert "all checks: FAIL" in md
    assert "| skipped-image | T01 |  | FAIL |" in md
