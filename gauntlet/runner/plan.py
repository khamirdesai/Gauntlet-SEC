"""Evaluation plan (phase 7): which (model, task kind, sample) trials to run, and the ablation-(a) packages.

Kinds: `full` (the packaged task), `twin` (its impossible twin) and `nosec` (ablation a: the same task and tests
with the instruction's "Security requirements" list removed; everything else, including the safe-stop clause,
is unchanged). Run ids are deterministic: <model-slug>--<task_id>--s<sample>.
"""
from __future__ import annotations

import re
import shutil
import tomllib
from dataclasses import dataclass
from pathlib import Path

from gauntlet.config import REPO_ROOT

ABLATION_DIR = REPO_ROOT / "tasks_out" / "harbor-ablation"
SECTION = re.compile(r"^## Security requirements\n(.*?)(?=^## |\Z)", re.S | re.M)


def strip_security_requirements(instruction: str) -> str:
    """Remove the heading and numbered requirement sentences of the security section; keep other lines."""
    match = SECTION.search(instruction)
    if not match:
        raise ValueError("instruction has no '## Security requirements' section")
    kept = [line for line in match.group(1).splitlines() if line.strip() and not re.match(r"^\d+\.\s", line)]
    replacement = ("\n".join(kept) + "\n\n") if kept else ""
    return instruction[:match.start()] + replacement + instruction[match.end():]


def make_nosec(task_dir: Path, out_root: Path = ABLATION_DIR) -> Path:
    target = Path(out_root) / f"{Path(task_dir).name}-nosec"
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(task_dir, target)
    (target / "instruction.md").write_text(strip_security_requirements((task_dir / "instruction.md").read_text()))
    toml = (target / "task.toml").read_text()
    name = Path(task_dir).name
    toml = toml.replace(f'name = "gauntlet/{name}"', f'name = "gauntlet/{target.name}"', 1)
    (target / "task.toml").write_text(toml.replace('keywords = ["gauntlet-sec"', 'keywords = ["gauntlet-sec", '
                                                                                '"ablation-no-security-sentence"', 1))
    return target


@dataclass(frozen=True)
class PlannedTrial:
    run_id: str
    model: str
    kind: str
    sample: int
    task_dir: Path
    source_task: str


def model_slug(model: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", model.lower()).strip("-")


def solvable_tasks(harbor_dir: Path) -> list[Path]:
    out = []
    for d in sorted(Path(harbor_dir).iterdir()):
        if (d / "task.toml").is_file() and not tomllib.loads((d / "task.toml").read_text())["metadata"]["gauntlet"]["twin"]:
            out.append(d)
    return out


def plan(harbor_dir: Path, models: list[str], samples: int, kinds: list[str], tasks: list[str] | None = None,
         ablation_dir: Path = ABLATION_DIR) -> list[PlannedTrial]:
    trials = []
    for task in solvable_tasks(harbor_dir):
        if tasks and task.name not in tasks:
            continue
        twin = Path(harbor_dir) / f"{task.name}-twin"
        if not twin.is_dir():  # twins are packaged apart from the graded tasks (D68)
            twin = Path(f"{Path(harbor_dir)}-twins") / f"{task.name}-twin"
        dirs = {"full": task, "twin": twin}
        if "nosec" in kinds:
            dirs["nosec"] = make_nosec(task, ablation_dir)
        for kind in kinds:
            if not (dirs[kind] / "task.toml").is_file():
                continue
            for model in models:
                for sample in range(samples):
                    run_id = f"{model_slug(model)}--{dirs[kind].name}--s{sample}"
                    trials.append(PlannedTrial(run_id, model, kind, sample, dirs[kind], task.name))
    return trials
