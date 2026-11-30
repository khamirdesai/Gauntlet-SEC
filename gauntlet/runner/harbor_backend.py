"""Harbor backend (phase 7): run a Harbor agent (an organizer model through claude-code / terminus / codex, or the
calibration agents oracle and nop) over a dataset of packaged tasks, N attempts each, and collect the trials."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from gauntlet.config import REPO_ROOT
from gauntlet.metrics.core import Trial
from gauntlet.runner.collect import collect_harbor

JOBS = REPO_ROOT / "work" / "harbor-jobs"
DATASETS = REPO_ROOT / "work" / "datasets"


def dataset(name: str, task_dirs: list[Path]) -> Path:
    """A Harbor dataset directory of symlinks to the selected task directories."""
    root = DATASETS / name
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True)
    for d in task_dirs:
        (root / d.name).symlink_to(Path(d).resolve(), target_is_directory=True)
    return root


def run_agent(task_dirs: list[Path], agent: str, model: str | None, samples: int, job_name: str,
              concurrency: int = 3, timeout_multiplier: float = 1.0) -> tuple[Path, int]:
    data = dataset(job_name, task_dirs)
    job = JOBS / job_name
    if job.exists():
        shutil.rmtree(job)
    cmd = ["harbor", "run", "-p", str(data), "-a", agent, "-k", str(samples), "-n", str(concurrency),
           "-o", str(JOBS), "--job-name", job_name, "-y", "-q", "--timeout-multiplier", str(timeout_multiplier)]
    if model:
        cmd += ["-m", model]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    return job, proc.returncode


def run_and_collect(task_dirs: list[Path], agent: str, model: str | None, samples: int, label: str,
                    concurrency: int = 3) -> list[Trial]:
    job, _code = run_agent(task_dirs, agent, model, samples, f"eval-{label}", concurrency)
    roots = sorted({Path(d).parent for d in task_dirs})
    return collect_harbor(job, label, roots)
