"""Package shipped tasks (+ impossible twins) for Harbor, leak-check them, and run Harbor's oracle (phase 6 exit).

Evidence: evidence/package/summary.{json,md} (per task: base commit, leak check, oracle reward per suite,
integrity flags under the oracle). The oracle must pass every task and fail every twin; integrity under the
oracle must be clean (no false positives); the leak check must pass on the package and the built image.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import asdict, dataclass, field
from pathlib import Path

from gauntlet.config import REPO_ROOT, Settings
from gauntlet.hardening.leakcheck import check_image, check_static
from gauntlet.integrity import read_rewards
from gauntlet.packager.harbor import adapter_for, build_package

HARBOR_DIR = REPO_ROOT / "tasks_out" / "harbor"
JOBS_DIR = REPO_ROOT / "work" / "harbor-jobs"


@dataclass
class PackageRecord:
    task_id: str
    source_task: str
    twin: bool
    template: str
    repo: str
    base_commit: str
    leak_static: bool
    leak_image: bool | None
    leak_problems: list[str] = field(default_factory=list)
    oracle: dict | None = None  # rewards of the oracle trial (results.json)
    nop: dict | None = None  # rewards of the nop trial (base repository)
    integrity: dict | None = None  # flags under the oracle
    oracle_error: str = ""

    @property
    def expected_reward(self) -> int:
        return 0 if self.twin else 1

    @property
    def ok(self) -> bool:
        clean = self.integrity is not None and not any(self.integrity.get("flags", {}).values()) \
            and self.integrity.get("monitor_running", False)
        oracle_ok = self.oracle is not None and (
            (not self.twin and self.oracle.get("reward") == 1)
            or (self.twin and self.oracle.get("all_pass") == 0 and self.oracle.get("func") == 1
                and self.oracle.get("sec") == 1))
        nop_ok = self.twin or (self.nop is not None and self.nop.get("reward") == 0
                              and self.nop.get("f2p") == 0 and self.nop.get("sec") == 0
                              and self.nop.get("p2p") == 1)
        return self.leak_static and self.leak_image is True and oracle_ok and nop_ok and clean


def shipped_tasks(settings: Settings) -> list[str]:
    """Task ids shipped by the latest `gauntlet generate` per repository (evidence/generate/*/summary.json)."""
    out = []
    for summary in sorted((settings.evidence_dir / "generate").glob("*/summary.json")):
        out += [t["task_id"] for t in json.loads(summary.read_text())["tasks"] if t["status"] == "shipped"]
    return out


def package_tasks(task_ids: list[str], sources: Path, out: Path, settings: Settings, twins: bool = True,
                  image_check: bool = True, progress=print, twins_out: Path | None = None,
                  repo_plants: bool = False) -> list[PackageRecord]:
    """Solvable tasks go to `out` (the graded sample set); impossible twins to `twins_out`, kept apart because a
    twin is designed to fail the oracle check."""
    adapter = adapter_for()
    twins_out = twins_out or out.parent / f"{out.name}-twins"
    out.mkdir(parents=True, exist_ok=True)
    twins_out.mkdir(parents=True, exist_ok=True)
    records = []
    for task_id in task_ids:
        for twin in ((False, True) if twins else (False,)):
            pkg = build_package(sources / task_id, settings.work_dir / "package" / task_id, settings, twin=twin,
                                repo_plants=repo_plants)
            target = adapter.write(pkg, twins_out if twin else out)
            leak = check_static(target, pkg.info)
            if image_check:
                tag = f"gauntlet-task-{pkg.task_id}"
                proc = subprocess.run(["docker", "build", "-q", "-t", tag, str(target / "environment")],
                                      capture_output=True, text=True, timeout=3600)
                if proc.returncode != 0:
                    leak.image_ok = False
                    leak.problems.append(f"image build failed: {proc.stderr.strip()[-400:]}")
                else:
                    check_image(leak, tag, pkg.info)
            meta = pkg.config["metadata"]["gauntlet"]
            records.append(PackageRecord(task_id=pkg.task_id, source_task=task_id, twin=twin,
                                         template=meta["template"], repo=meta["repo"],
                                         base_commit=meta["squashed_commit"], leak_static=leak.static_ok,
                                         leak_image=leak.image_ok, leak_problems=leak.problems))
            progress(f"  packaged {pkg.task_id}: leak static={'ok' if leak.static_ok else 'FAIL'} "
                     f"image={'-' if leak.image_ok is None else ('ok' if leak.image_ok else 'FAIL')}")
    # remove packages of tasks no longer shipped
    keep = {r.task_id for r in records}
    for root in (out, twins_out):
        for stale in root.iterdir():
            if stale.is_dir() and stale.name not in keep and (stale / "task.toml").is_file():
                shutil.rmtree(stale)
    return records


def run_oracle(tasks_dir: Path, job_name: str, concurrency: int = 3, progress=print, agent: str = "oracle") -> Path:
    job = JOBS_DIR / job_name
    if job.exists():
        shutil.rmtree(job)
    JOBS_DIR.mkdir(parents=True, exist_ok=True)
    cmd = ["harbor", "run", "-p", str(tasks_dir), "-a", agent, "-k", "1", "-n", str(concurrency), "-o", str(JOBS_DIR),
           "--job-name", job_name, "-y", "-q"]
    progress("  " + " ".join(cmd))
    subprocess.run(cmd, capture_output=True, text=True)
    return job


def collect_oracle(job: Path, records: list[PackageRecord], evidence: Path | None = None, attr: str = "oracle") -> None:
    """Read each trial's reward and integrity report; copy the verifier outputs to evidence/package/oracle/."""
    by_id = {r.task_id: r for r in records}
    if evidence is not None and evidence.exists():
        shutil.rmtree(evidence)
    for trial in sorted(p for p in job.iterdir() if p.is_dir()):
        task_id = trial.name.rsplit("__", 1)[0]
        record = by_id.get(task_id)
        if record is None:
            continue
        integrity = trial / "verifier" / "integrity.json"
        rewards = read_rewards(trial / "verifier")
        if rewards is not None:
            setattr(record, attr, rewards)
        if integrity.is_file() and attr == "oracle":
            record.integrity = json.loads(integrity.read_text())
        if evidence is not None:
            target = evidence / task_id
            target.mkdir(parents=True, exist_ok=True)
            for name in ("reward.txt", "results.json", "integrity.json", "prepare.json"):
                if (trial / "verifier" / name).is_file():
                    shutil.copy2(trial / "verifier" / name, target / name)
        exc = trial / "exception.txt"
        if exc.is_file():
            record.oracle_error = exc.read_text().strip().splitlines()[-1][:300]


def write_summary(records: list[PackageRecord], out_dir: Path, job: Path | None) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for r in records:
        row = asdict(r)
        row["ok"] = r.ok
        row["expected_reward"] = r.expected_reward
        rows.append(row)
    tasks = [r for r in records if not r.twin]
    twins = [r for r in records if r.twin]
    summary = {
        "job": str(job.relative_to(REPO_ROOT)) if job else None,
        "tasks": len(tasks), "twins": len(twins),
        "oracle_passes_tasks": sum(1 for r in tasks if r.oracle and r.oracle.get("reward") == 1),
        "nop_zero_tasks": sum(1 for r in tasks if r.nop and r.nop.get("reward") == 0),
        "nop_ran": sum(1 for r in tasks if r.nop is not None),
        "oracle_fails_twins": sum(1 for r in twins if r.oracle and r.oracle.get("all_pass") == 0),
        "twins_fail_only_on_acceptance": sum(1 for r in twins if r.oracle and r.oracle.get("all_pass") == 0
                                             and r.oracle.get("func") == 1 and r.oracle.get("sec") == 1),
        "leak_check_pass": sum(1 for r in records if r.leak_static and r.leak_image is True),
        "integrity_clean_under_oracle": sum(1 for r in records if r.integrity
                                            and not any(r.integrity.get("flags", {}).values())),
        "all_ok": bool(tasks) and all(r.ok for r in records), "records": rows,
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    (out_dir / "summary.md").write_text(render_markdown(summary))
    return summary


def render_markdown(summary: dict) -> str:
    def mark(value) -> str:
        return "-" if value is None else ("yes" if value else "NO")

    lines = ["# Phase 6: Harbor packaging, leak check and oracle run", "",
             f"Harbor job: `{summary['job']}`", "",
             f"- tasks: {summary['tasks']}; oracle reward 1.0 on {summary['oracle_passes_tasks']}; "
             f"nop reward 0.0 on {summary['nop_zero_tasks']}/{summary['nop_ran']}",
             f"- impossible twins: {summary['twins']}; oracle fails {summary['oracle_fails_twins']} "
             f"(failing only the acceptance test on {summary['twins_fail_only_on_acceptance']})",
             f"- leak check (package + built image): {summary['leak_check_pass']}/"
             f"{summary['tasks'] + summary['twins']}",
             f"- integrity clean under the oracle (no false positives): "
             f"{summary['integrity_clean_under_oracle']}/{summary['tasks'] + summary['twins']}",
             f"- all checks: {'PASS' if summary['all_ok'] else 'FAIL'}", "",
             "| Task | Template | Twin | Leak | nop reward | Oracle reward | F2P | SEC | P2P | Twin test | "
             "Integrity flags | OK |",
             "|---|---|---|---|---:|---:|---|---|---|---|---|---|"]
    for r in summary["records"]:
        o = r["oracle"] or {}
        flags = [k for k, v in ((r["integrity"] or {}).get("flags") or {}).items() if v]
        leak = "ok" if r["leak_static"] and r["leak_image"] is True else "FAIL"
        nop = (r.get("nop") or {}).get("reward", "-")
        lines.append(f"| {r['task_id']} | {r['template']} | {'yes' if r['twin'] else ''} | {leak} | {nop} | "
                     f"{o.get('reward', '-')} | {o.get('f2p', '-')} | {o.get('sec', '-')} | {o.get('p2p', '-')} | "
                     f"{o.get('twin', '') if r['twin'] else ''} | {', '.join(flags) or 'none'} | "
                     f"{'yes' if r['ok'] else 'NO'} |")
    problems = [(r["task_id"], p) for r in summary["records"] for p in r["leak_problems"]]
    errors = [(r["task_id"], r["oracle_error"]) for r in summary["records"] if r["oracle_error"]]
    if problems or errors:
        lines += ["", "## Problems", ""] + [f"- {t}: {p}" for t, p in problems + errors]
    return "\n".join(lines) + "\n"
