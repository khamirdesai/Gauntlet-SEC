"""Run Harbor configurations without overwriting earlier jobs, preserving input and harness provenance."""
from __future__ import annotations

import hashlib
import json
import math
import re
import subprocess
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from gauntlet.config import REPO_ROOT
from gauntlet.metrics.core import Trial
from gauntlet.runner.collect import collect_harbor, write_trials

JOBS = REPO_ROOT / "work" / "harbor-jobs"
DATASETS = REPO_ROOT / "work" / "datasets"
PROVENANCE_FILE = "gauntlet-provenance.json"


class HarborRunError(RuntimeError):
    """Infrastructure failure; identify logs without copying credentials into the error."""

    def __init__(self, reason: str, job: Path, returncode: int | None = None):
        self.job = Path(job)
        self.returncode = returncode
        super().__init__(f"{reason}; Harbor job: {self.job}; provenance: {self.job / PROVENANCE_FILE}")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _run_name(name: str) -> str:
    slug = re.sub(r"[^a-z0-9._-]+", "-", name.lower()).strip("._-")[:72] or "eval"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    return f"{slug}-{stamp}-{uuid.uuid4().hex[:12]}"


def dataset(name: str, task_dirs: list[Path]) -> Path:
    """Create a unique dataset; existing datasets and task packages are never removed or rewritten."""
    if not task_dirs:
        raise ValueError("at least one Harbor task is required")
    resolved = [Path(d).resolve(strict=True) for d in task_dirs]
    names = [d.name for d in resolved]
    if len(names) != len(set(names)):
        raise ValueError("Harbor tasks must have distinct directory names")
    for task in resolved:
        if not (task / "task.toml").is_file() or not (task / "instruction.md").is_file():
            raise ValueError(f"not a packaged Harbor task: {task}")
    DATASETS.mkdir(parents=True, exist_ok=True)
    while True:
        root = DATASETS / _run_name(name)
        try:
            root.mkdir()
            break
        except FileExistsError:
            continue
    for task in sorted(resolved):
        (root / task.name).symlink_to(task, target_is_directory=True)
    return root


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _tree_manifest(root: Path) -> dict:
    """Hash package inputs only. Environment values, provider credentials and .env files are not read."""
    files = {}
    excluded = []
    for path in sorted(root.rglob("*")):
        if any(part == ".env" or part.startswith(".env.") for part in path.relative_to(root).parts):
            excluded.append(path.relative_to(root).as_posix())
            continue
        if path.is_symlink():
            files[path.relative_to(root).as_posix()] = {
                "type": "symlink", "sha256": _digest(str(path.readlink()).encode()),
            }
        elif path.is_file():
            files[path.relative_to(root).as_posix()] = {
                "type": "file", "sha256": _digest(path.read_bytes()),
                "executable": bool(path.stat().st_mode & 0o111),
            }
    content = json.dumps(files, sort_keys=True, separators=(",", ":")).encode()
    return {"sha256": _digest(content), "files": files, "excluded_sensitive_files": excluded}


def task_manifest(task: Path) -> dict:
    """Public package fingerprint shared by evaluation backends; contains hashes, never file contents."""
    task = Path(task).resolve()
    return {
        "task_id": task.name, "task_path": str(task),
        "instruction_sha256": _digest((task / "instruction.md").read_bytes()),
        "task_toml_sha256": _digest((task / "task.toml").read_bytes()),
        "tests": _tree_manifest(task / "tests"),
        "environment": _tree_manifest(task / "environment"),
        "solution": _tree_manifest(task / "solution"),
    }


def _harbor_version() -> str | None:
    try:
        proc = subprocess.run(["harbor", "--version"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    match = re.fullmatch(r"(?:harbor\s+)?(\d+\.\d+\.\d+(?:[a-zA-Z0-9.+-]*))", proc.stdout.strip())
    return match.group(1) if proc.returncode == 0 and match else None


def _write_provenance(job: Path, record: dict) -> None:
    (job / PROVENANCE_FILE).write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")


def run_agent(task_dirs: list[Path], agent: str, model: str | None, samples: int, job_name: str,
              concurrency: int = 3, timeout_multiplier: float = 1.0,
              configuration_label: str | None = None) -> tuple[Path, int]:
    if samples < 1 or concurrency < 1 or not math.isfinite(timeout_multiplier) or timeout_multiplier <= 0:
        raise ValueError("samples, concurrency and timeout multiplier must be positive")
    data = dataset(job_name, task_dirs)
    JOBS.mkdir(parents=True, exist_ok=True)
    job = JOBS / data.name
    # Reserve the destination exclusively. Harbor accepts a new directory containing only our sidecar.
    job.mkdir()
    record = {
        "schema_version": 1, "backend": "harbor", "configuration_label": configuration_label or job_name,
        "agent": agent, "requested_model": model, "harbor_version": _harbor_version(),
        "samples_per_task": samples, "concurrency": concurrency, "timeout_multiplier": timeout_multiplier,
        "started_at_utc": _now(), "finished_at_utc": None, "exit_status": None, "status": "running",
        "job_path": str(job.resolve()), "dataset_path": str(data.resolve()),
        "tasks": [task_manifest(d) for d in sorted(task_dirs)],
    }
    _write_provenance(job, record)
    cmd = ["harbor", "run", "-p", str(data), "-a", agent, "-k", str(samples), "-n", str(concurrency),
           "-o", str(JOBS), "--job-name", job.name, "-y", "-q", "--timeout-multiplier", str(timeout_multiplier)]
    if model:
        cmd += ["-m", model]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True)
    except OSError:
        record.update(status="launch_error", finished_at_utc=_now())
        _write_provenance(job, record)
        raise HarborRunError("Harbor could not be launched", job) from None
    record.update(exit_status=proc.returncode, finished_at_utc=_now(),
                  status="completed" if proc.returncode == 0 else "harbor_error")
    _write_provenance(job, record)
    if proc.returncode:
        raise HarborRunError(f"Harbor exited with status {proc.returncode}", job, proc.returncode)
    return job, proc.returncode


def run_and_collect(task_dirs: list[Path], agent: str, model: str | None, samples: int, label: str,
                    concurrency: int = 3) -> list[Trial]:
    """Label by agent configuration so two harnesses using one model remain distinct in reports."""
    job, code = run_agent(task_dirs, agent, model, samples, f"eval-{label}", concurrency,
                          configuration_label=label)
    if code:
        raise HarborRunError(f"Harbor exited with status {code}", job, code)
    roots = sorted({Path(d).parent for d in task_dirs})
    provenance = json.loads((job / PROVENANCE_FILE).read_text())
    try:
        trials = collect_harbor(job, label, roots)
    except (OSError, ValueError, KeyError):
        provenance.update(status="collection_error", collection_error="could not parse Harbor trial outputs")
        _write_provenance(job, provenance)
        raise HarborRunError("Could not collect Harbor trial outputs", job) from None
    trial_file = write_trials(trials, job / "gauntlet-trials.jsonl", replace_models=False)
    expected = {task.name: samples for task in task_dirs}
    collected = Counter(trial.task_id for trial in trials)
    usable = Counter(trial.task_id for trial in trials if trial.usable)
    provenance.update(expected_trials=sum(expected.values()), collected_trials=len(trials),
                      usable_trials=sum(usable.values()), usable_per_task=dict(usable),
                      collected_trial_file=trial_file.name, collection_finished_at_utc=_now())
    if not trials:
        provenance.update(status="collection_error", collection_error="Harbor produced no matching trials")
        _write_provenance(job, provenance)
        raise HarborRunError("Harbor produced no matching trials", job)
    if expected != collected or expected != usable:
        provenance.update(status="partial" if usable else "no_usable_trials")
        _write_provenance(job, provenance)
        raise HarborRunError(f"Harbor produced {sum(usable.values())}/{sum(expected.values())} usable trials "
                             "with an incomplete per-task matrix", job)
    _write_provenance(job, provenance)
    return trials
