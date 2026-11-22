"""Run the repository's suite N times and derive the P2P set, flaky and failing tests.

A run counts only if pytest finished and the reporting plugin wrote its results. pytest exit codes 0
(all passed), 1 (some failed) and 5 (nothing collected) are results; anything else (interrupted,
internal or usage error, timeout) is a harness error and stops the analysis loudly (D3).
"""
from __future__ import annotations

from gauntlet.analyzer.environment import RawRun
from gauntlet.analyzer.errors import AnalyzerError
from gauntlet.models import BaselineReport, BaselineRun

RESULT_EXIT_CODES = {0, 1, 5}


def to_baseline_run(raw: RawRun) -> BaselineRun:
    if raw.report is None or raw.exit_code not in RESULT_EXIT_CODES:
        raise AnalyzerError(f"baseline run {raw.index} did not complete (pytest exit code {raw.exit_code}); "
                            f"output tail:\n{raw.log_tail}")
    return BaselineRun(index=raw.index, exit_code=raw.exit_code, duration_s=round(raw.duration_s, 2),
                       outcomes=dict(sorted(raw.report.get("tests", {}).items())),
                       collect_errors=raw.report.get("collect_errors", []))


def summarise(runs: list[BaselineRun]) -> BaselineReport:
    node_ids = sorted({nid for run in runs for nid in run.outcomes})
    p2p, flaky, failing, skipped = [], [], [], []
    for nid in node_ids:
        outcomes = [run.outcomes.get(nid, "missing") for run in runs]
        if len(set(outcomes)) > 1:
            flaky.append(nid)
        elif outcomes[0] == "passed":
            p2p.append(nid)
        elif outcomes[0] in ("failed", "error"):
            failing.append(nid)
        elif outcomes[0] == "skipped":
            skipped.append(nid)
    return BaselineReport(runs=runs, p2p=p2p, flaky=flaky, failing=failing, skipped=skipped)


def run_baseline(env, runs: int, timeout: float) -> BaselineReport:
    return summarise([to_baseline_run(env.run_tests(i, timeout)) for i in range(1, runs + 1)])
