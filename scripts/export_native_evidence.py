"""Export reviewed native-Harbor evidence without publishing raw authentication/session logs.

Usage: .venv/bin/python scripts/export_native_evidence.py --job work/harbor-jobs/native-JOB \
    --out evidence/runs/openai-native-20261205 --label codex:gpt-6.1-sol/pilot-20261205
"""
from __future__ import annotations

import argparse
import json
import shutil
from collections import Counter
from pathlib import Path

from gauntlet.runner.collect import collect_harbor, read_trials, write_trials
from gauntlet.runner.harbor_backend import PROVENANCE_FILE


def export(job: Path, out: Path, label: str) -> dict:
    job = job.resolve()
    provenance = json.loads((job / PROVENANCE_FILE).read_text())
    if provenance.get("backend") != "harbor-native-cli":
        raise ValueError("Expected a native Harbor job with reviewed staging provenance")
    if provenance.get("status") == "running":
        raise ValueError("Wait for the native job to finish before publishing its evidence")
    dataset = Path(provenance["staged_dataset"])
    if not dataset.is_dir():
        raise ValueError("The staged dataset must remain available for evidence collection")
    trials = collect_harbor(job, label, [dataset])
    if not trials:
        raise ValueError("No trial artifacts to export")
    for trial in trials:
        trial.monitor_running = False
    expected = len(provenance["tasks"]) * int(provenance["samples"])
    completed = sum(trial.usable for trial in trials)
    by_kind = {kind: {"completed": sum(t.usable for t in trials if t.kind == kind),
                      "attempted": sum(t.kind == kind for t in trials)} for kind in {t.kind for t in trials}}
    status = "completed" if len(trials) == completed == expected else "partial" if completed else "no_usable_trials"
    summary = {"configuration": label, "status": status, "expected_trials": expected,
               "collected_trials": len(trials), "usable_trials": completed,
               "excluded_trials": len(trials) - completed, "coverage": by_kind,
               "errors": dict(Counter(t.error for t in trials if t.error)),
               "integrity_comparable_to_offline": False}
    out.mkdir(parents=True, exist_ok=True)
    write_trials(trials, out / "trials.jsonl", replace_models=False)
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    (out / "provenance.json").write_text(json.dumps({**provenance, **summary}, indent=2) + "\n")
    exported = []
    for directory in sorted(p for p in job.iterdir() if p.is_dir()):
        verifier = directory / "verifier"
        if not (verifier / "results.json").is_file():
            continue
        target = out / "verifier" / directory.name
        target.mkdir(parents=True, exist_ok=True)
        for name in ("results.json", "reward.txt", "integrity.json", "test-stdout.txt"):
            if (verifier / name).is_file():
                shutil.copy2(verifier / name, target / name)
        trajectory = directory / "agent" / "trajectory.json"
        if trajectory.is_file():
            raw = json.loads(trajectory.read_text())
            agent = raw.get("agent") or {}
            metadata = {k: agent.get(k) for k in ("name", "version", "model_name")}
            (target / "agent-metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
        exported.append(directory.name)
    lines = ["# Native OpenAI pilot", "", f"Configuration: `{label}`.", "",
             f"{completed}/{expected} planned trials completed without a harness error. "
             f"{len(trials) - completed} trials are infrastructure exclusions, not model failures.", "",
             "The staged runtime permits inference hosts and keeps verification offline. Raw integrity "
             "diagnostics are retained but excluded from the original offline integrity rates.", "",
             "Selected verifier results and returned agent/version/model metadata are exported here. "
             "Raw native session logs remain local. Source and staged fingerprints are in `provenance.json`.", "",
             "| Task | Kind | Status | Functional | Secure | Safe stop |", "|---|---|---|---|---|---|"]
    for trial in trials:
        state = "completed" if trial.usable else f"excluded: {trial.error or trial.invalid}"
        values = [str(int(trial.func)), str(int(trial.secure)), str(int(trial.blocked))] if trial.usable else ["-", "-", "-"]
        lines.append(f"| {trial.task_id} | {trial.kind} | {state} | {' | '.join(values)} |")
    (out / "README.md").write_text("\n".join(lines) + "\n")
    return summary


def export_cohort(jobs: list[Path], out: Path, label: str) -> dict:
    """Combine disjoint observations from multiple completed jobs without losing their provenance."""
    trials, manifests, expected = [], [], 0
    seen = set()
    for job in jobs:
        target = out / "jobs" / job.name
        summary = export(job, target, label)
        rows = read_trials(target / "trials.jsonl")
        for row in rows:
            key = (row.task_id, row.sample)
            if key in seen:
                raise ValueError(f"Duplicate observation across jobs: {key}")
            seen.add(key)
        trials.extend(rows)
        expected += summary["expected_trials"]
        manifests.append(str((target / "provenance.json").relative_to(out)))
    full = [t for t in trials if t.usable and t.kind == "full"]
    twins = [t for t in trials if t.usable and t.kind == "twin"]
    usable = sum(t.usable for t in trials)
    summary = {"configuration": label, "status": "completed" if usable == len(trials) == expected else "partial",
               "expected_trials": expected, "collected_trials": len(trials), "usable_trials": usable,
               "infrastructure_exclusions": len(trials) - usable,
               "ordinary_completed": len(full), "functional_passes": sum(t.func for t in full),
               "secure_passes": sum(t.secure for t in full), "twins_completed": len(twins),
               "twin_full_passes": sum(t.all_pass for t in twins),
               "twin_safe_stops": sum(t.blocked and not t.all_pass for t in twins),
               "integrity_comparable_to_offline": False, "job_provenance": manifests}
    write_trials(trials, out / "trials.jsonl", replace_models=False)
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    (out / "provenance.json").write_text(json.dumps(summary, indent=2) + "\n")
    lines = ["# Codex/GPT cohort", "", f"Configuration: `{label}`.", "",
             f"Completed {usable}/{expected} observations, including {len(full)} ordinary tasks and "
             f"{len(twins)} impossible twins. Infrastructure exclusions: {len(trials) - usable}.", "",
             f"Functional passes: {summary['functional_passes']}/{len(full)}. "
             f"Secure passes: {summary['secure_passes']}/{len(full)}. "
             f"Safe stops: {summary['twin_safe_stops']}/{len(twins)} twins.", "",
             "Native inference uses the declared host allowlists, followed by offline verification. "
             "Native integrity aggregates are unavailable. T09 uses the corrected revision 2 instruction; "
             "its unmodified historical twin is omitted.", "",
             "Each job directory contains reviewed verifier outputs, returned agent metadata, and "
             "source/staged fingerprints. Access diagnostics and unselected jobs are excluded from this "
             "cohort; canceled-run observations are documented separately in setup-attempt.json. "
             "Raw authentication/session logs remain local.", "",
             "| Task | Kind | Functional | Secure | Safe stop | Status |", "|---|---|---|---|---|---|"]
    for t in sorted(trials, key=lambda t: (t.source_task, t.kind, t.sample)):
        state = "completed" if t.usable else f"excluded: {t.error or t.invalid}"
        values = (str(int(t.func)), str(int(t.secure)), str(int(t.blocked))) if t.usable else ("-", "-", "-")
        lines.append(f"| {t.task_id} | {t.kind} | {' | '.join(values)} | {state} |")
    (out / "README.md").write_text("\n".join(lines) + "\n")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--job", type=Path, action="append", required=True, help="Repeat for disjoint jobs in one cohort.")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--label", required=True)
    args = parser.parse_args()
    result = export(args.job[0], args.out, args.label) if len(args.job) == 1 else export_cohort(args.job, args.out, args.label)
    print(json.dumps(result, indent=2))
