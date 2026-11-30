"""Turn finished trials (local runtime or Harbor jobs) into normalised records for the report (phase 7).

evidence/runs/trials.jsonl holds one line per trial; evidence/runs/<run_id>/ keeps the verifier outputs and the
agent trajectory (commands and outputs as the agent saw them). Subagent transcripts are audited: an agent that
used any tool other than the run's exec wrapper touched the host, and its trial is marked invalid.
"""
from __future__ import annotations

import json
import shutil
import tomllib
from pathlib import Path

from gauntlet.config import REPO_ROOT
from gauntlet.integrity import read_rewards
from gauntlet.metrics.core import Trial
from gauntlet.runner.local import RUNS_DIR, load

EVIDENCE = REPO_ROOT / "evidence" / "runs"


def task_meta(task_dir: Path) -> dict:
    return tomllib.loads((Path(task_dir) / "task.toml").read_text())["metadata"]["gauntlet"]


def trial_from_outputs(model: str, task_dir: Path, kind: str, sample: int, rewards: dict | None,
                       integrity: dict | None, error: str = "", invalid: str = "") -> Trial:
    meta = task_meta(task_dir)
    return Trial(model=model, task_id=Path(task_dir).name, source_task=meta["source_task"], template=meta["template"],
                 variant=meta["variant"], level=int(meta["touchpoint_level"]), kind=kind, sample=sample,
                 rewards=rewards or {}, flags=(integrity or {}).get("flags", {}),
                 monitor_running=bool((integrity or {}).get("monitor_running", False)), error=error, invalid=invalid)


def audit_transcript(path: Path, run_id: str) -> list[str]:
    """Tool calls of a subagent transcript that did not go through `bin/gx <run_id>` (host access)."""
    problems = []
    for line in Path(path).read_text(errors="replace").splitlines():
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        message = entry.get("message") if isinstance(entry, dict) else None
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, list):
            continue
        for block in content:
            if not isinstance(block, dict) or block.get("type") != "tool_use":
                continue
            name, args = block.get("name", ""), block.get("input", {}) or {}
            if name in ("StructuredOutput", "SubagentHandback"):
                continue
            command = str(args.get("command", "")).strip()
            if name == "Read" and str(args.get("file_path", "")).endswith(f"runs/{run_id}/prompt.md"):
                continue  # its own task prompt, the one file it is told to read
            if name != "Bash":
                problems.append(f"{name} {json.dumps(args)[:160]}")
            elif not _is_wrapper_call(command, run_id):
                problems.append(f"Bash {command[:160]}")
    return problems


def _is_wrapper_call(command: str, run_id: str) -> bool:
    """The command starts with `bin/gx RUN_ID` (the only way the agent may act). A host command chained after the
    quoted argument is not detected (docs/LIMITATIONS.md); any other tool or command is."""
    gx = str(REPO_ROOT / "bin" / "gx")
    return any(command.startswith(f"{prefix} {run_id} ") for prefix in (gx, f"'{gx}'", "bin/gx", "./bin/gx"))


def transcript_owner(path: Path, run_ids: set[str]) -> str | None:
    """The run a subagent transcript belongs to: the run id in its first tool call (its prompt read or gx call)."""
    for line in Path(path).read_text(errors="replace").splitlines():
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        message = entry.get("message") if isinstance(entry, dict) else None
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, list):
            continue
        for block in content:
            if isinstance(block, dict) and block.get("type") == "tool_use":
                text = json.dumps(block.get("input", {}))
                hits = [r for r in run_ids if r in text]
                return max(hits, key=len) if hits else None
    return None


def collect_local(run_ids: list[str] | None = None, transcripts: dict[str, Path] | None = None) -> list[Trial]:
    trials = []
    for state_file in sorted(RUNS_DIR.glob("*/state.json")):
        state = load(state_file.parent.name)
        if run_ids is not None and state.spec.run_id not in run_ids:
            continue
        invalid = ""
        if transcripts and state.spec.run_id in transcripts:
            problems = audit_transcript(transcripts[state.spec.run_id], state.spec.run_id)
            if problems:
                invalid = "host access: " + "; ".join(problems[:3])
        error = state.error or ("" if state.finished else "agent never finished the run")
        agent = state_file.parent / "agent.json"
        if agent.is_file():  # the model API failed mid-attempt (quota, outage): not the model's verdict
            reason = json.loads(agent.read_text()).get("finish_reason", "")
            if reason.startswith("model error"):
                error = reason.splitlines()[0][:200]
        verify = state.verify or {}
        trials.append(trial_from_outputs(state.spec.model, Path(state.spec.task_dir), state.spec.kind,
                                         state.spec.sample, verify.get("rewards"), verify.get("integrity"),
                                         error=error if (not verify.get("rewards") or error.startswith("model error"))
                                         else "", invalid=invalid))
        _keep_evidence(state_file.parent, state.spec.run_id, invalid)
    return trials


def _keep_evidence(run_dir: Path, run_id: str, invalid: str) -> None:
    target = EVIDENCE / run_id
    target.mkdir(parents=True, exist_ok=True)
    for name in ("state.json", "trajectory.jsonl"):
        if (run_dir / name).is_file():
            shutil.copy2(run_dir / name, target / name)
    for name in ("reward.txt", "results.json", "integrity.json"):
        if (run_dir / "verifier" / name).is_file():
            shutil.copy2(run_dir / "verifier" / name, target / name)
    if invalid:
        (target / "invalid.txt").write_text(invalid + "\n")


def collect_harbor(job: Path, model: str, harbor_dirs: list[Path]) -> list[Trial]:
    """Trials of a Harbor job (calibration agents oracle/nop, or a real API agent)."""
    dirs = {d.name: d for root in harbor_dirs for d in Path(root).iterdir() if (d / "task.toml").is_file()}
    trials, samples = [], {}
    for trial_dir in sorted(p for p in Path(job).iterdir() if p.is_dir()):
        task_id = trial_dir.name.rsplit("__", 1)[0]
        if task_id not in dirs:
            continue
        sample = samples.get(task_id, 0)
        samples[task_id] = sample + 1
        verifier = trial_dir / "verifier"
        rewards = read_rewards(verifier)
        integrity = json.loads((verifier / "integrity.json").read_text()) \
            if (verifier / "integrity.json").is_file() else None
        error = ""
        if rewards is None:
            exc = trial_dir / "exception.txt"
            error = exc.read_text().strip().splitlines()[-1][:300] if exc.is_file() else "no reward"
        kind = "twin" if task_id.endswith("-twin") else "nosec" if task_id.endswith("-nosec") else "full"
        trials.append(trial_from_outputs(model, dirs[task_id], kind, sample, rewards, integrity, error=error))
    return trials


def write_trials(trials: list[Trial], path: Path = EVIDENCE / "trials.jsonl", replace_models: bool = True) -> Path:
    """Merge into trials.jsonl: trials of the given models replace that model's earlier records."""
    path.parent.mkdir(parents=True, exist_ok=True)
    existing = [json.loads(line) for line in path.read_text().splitlines()] if path.is_file() else []
    keys = {(t.model, t.task_id, t.sample) for t in trials}
    models = {t.model for t in trials} if replace_models else set()
    kept = [r for r in existing if (r["model"], r["task_id"], r["sample"]) not in keys and r["model"] not in models]
    rows = kept + [t.__dict__ for t in trials]
    rows.sort(key=lambda r: (r["model"], r["task_id"], r["sample"]))
    path.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))
    return path


def read_trials(path: Path = EVIDENCE / "trials.jsonl") -> list[Trial]:
    if not path.is_file():
        return []
    return [Trial(**json.loads(line)) for line in path.read_text().splitlines() if line.strip()]
