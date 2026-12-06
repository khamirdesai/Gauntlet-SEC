"""Variation checker (D53): variants of a template must be behaviourally different, not renamings.

Two levels:
- Library: the known-good implementation run as variant X against the probes of variant Y (X != Y) must fail at
  least one probe. This proves the variant rules themselves differ in what the security probes check.
- Tasks: when a repository ships tasks for two variants of one template, reference A's contract module of task X is
  put in place of task Y's (on top of Y's own wiring) and Y's F2P + SEC tests run in Docker; at least one must
  fail. If X passes all of them, the two tasks are not meaningfully different and the later one is dropped.

A run that cannot even collect Y's tests with X's module (Y imports a name X does not define) counts as
divergent: X does not implement Y's interface. Divergence is directional and a pair of variants is distinct when
at least one direction diverges: a variant that adds rules to another (b = a plus limits) is real variation even
though its reference passes the other's tests. A pair where neither direction fails any test is not variation.
"""
from __future__ import annotations

import json
import shutil
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path

from gauntlet.config import REPO_ROOT, Settings

VARIANTS = ("a", "b", "c")


# --------------------------------------------------------------------------------------------
# Library level
# --------------------------------------------------------------------------------------------

def library_divergence(template_id: str, workdir: Path | None = None) -> dict:
    """{X: {Y: {"failed": [probe ids], "total": n}}} for the template's known-good implementation."""
    from gauntlet.probes.base import get_probe_module
    from gauntlet.probes.harness import run_probes
    from gauntlet.probes.proof import FIXTURES

    probes = get_probe_module(template_id)
    good = (FIXTURES / template_id.lower() / "good.py").read_text()
    root = workdir or Path(tempfile.mkdtemp(prefix=f"gauntlet-variation-{template_id.lower()}-"))
    matrix: dict[str, dict[str, dict]] = {}
    for x in VARIANTS:
        matrix[x] = {}
        for y in VARIANTS:
            run = run_probes(probes, f"good-as-{x}", good, y, root / f"{x}-vs-{y}", impl_variant=x)
            matrix[x][y] = {"status": run.status, "failed": run.killed_by, "total": len(run.outcomes)}
    return matrix


# --------------------------------------------------------------------------------------------
# Task level
# --------------------------------------------------------------------------------------------

@dataclass
class CrossRun:
    template: str
    source: str  # task whose reference A contract module is used
    target: str  # task whose tests run
    status: str  # ok | interface | harness_error
    f2p_failed: int
    f2p_total: int
    sec_failed: int
    sec_total: int
    detail: str = ""

    @property
    def divergent(self) -> bool:
        return self.status == "interface" or (self.status == "ok" and self.f2p_failed + self.sec_failed > 0)


def contract_source(task, base: Path, work: Path) -> str:
    """Task's reference A contract module, as it is after applying reference_a.patch to the base tree."""
    from gauntlet.drafter.draft import apply_to_copy

    tree = apply_to_copy(base, task.patch("a") or "", work / f"xvar-src-{task.spec.task_id}")
    try:
        return (tree / task.spec.contract_file).read_text()
    finally:
        shutil.rmtree(tree, ignore_errors=True)


def cross_task(source_dir: Path, target_dir: Path, settings: Settings, work: Path) -> CrossRun:
    from gauntlet.validator.backends import DockerRepoBackend, ImplSpec
    from gauntlet.validator.task import TaskSource

    x, y = TaskSource(source_dir), TaskSource(target_dir)
    backend = DockerRepoBackend(y, work, settings, timeout=settings.test_timeout_s)
    backend.prepare()
    module = contract_source(x, backend.base, work)
    impl = ImplSpec(f"xvar_{x.spec.task_id}", "cheater", None, f"reference A of {x.spec.task_id}", module)
    run = backend.run(impl, 1)
    f2p = [r for r in run.results if r.suite == "F2P"]
    sec = [r for r in run.results if r.suite == "SEC"]
    status = run.status
    if status != "ok" and "failed to collect" in run.detail:
        status = "interface"
    return CrossRun(template=y.spec.template_id, source=x.spec.task_id, target=y.spec.task_id, status=status,
                    f2p_failed=sum(r.outcome != "passed" for r in f2p), f2p_total=len(f2p),
                    sec_failed=sum(r.outcome != "passed" for r in sec), sec_total=len(sec),
                    detail=run.detail[-400:])


# --------------------------------------------------------------------------------------------
# Evidence
# --------------------------------------------------------------------------------------------

def evidence_path(settings: Settings) -> Path:
    return Path(settings.evidence_dir) / "variation" / "divergence.json"


def load_evidence(settings: Settings) -> dict:
    path = evidence_path(settings)
    return json.loads(path.read_text()) if path.is_file() else {"library": {}, "tasks": {}, "dropped": {}}


def write_evidence(data: dict, settings: Settings) -> Path:
    path = evidence_path(settings)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")
    path.with_suffix(".md").write_text(render_markdown(data))
    return path


def record_tasks(data: dict, repo: str, runs: list[CrossRun], dropped: list[dict]) -> dict:
    data.setdefault("tasks", {})[repo] = [asdict(r) | {"divergent": r.divergent} for r in runs]
    data.setdefault("dropped", {})[repo] = dropped
    return data


def pairs_distinct(matrix: dict) -> bool:
    """Every unordered pair of variants diverges in at least one direction."""
    return all(matrix[x][y]["failed"] or matrix[y][x]["failed"]
               for i, x in enumerate(VARIANTS) for y in VARIANTS[i + 1:])


def render_markdown(data: dict) -> str:
    lines = ["# Variant divergence (D53)", "",
             "Variants must differ in behaviour. Library: the known-good implementation run as the row variant",
             "against the column variant's security probes; a cell lists how many probes fail (off-diagonal cells",
             "a pair of variants is distinct when at least one direction is > 0). Tasks: reference A's contract module",
             "of the row task inside the column task, run against the column task's F2P and SEC tests in Docker",
             "(`interface`: the tests cannot import it); a pair is kept when at least one direction diverges.", ""]
    library = data.get("library", {})
    if library:
        lines += ["## Library (known-good implementation, all templates)", "",
                  "| Template | a→b | a→c | b→a | b→c | c→a | c→b | diagonal (must be 0) | all distinct |",
                  "|---|---:|---:|---:|---:|---:|---:|---|---|"]
        for tid in sorted(library):
            m = library[tid]
            cells = [len(m[x][y]["failed"]) for x, y in (("a", "b"), ("a", "c"), ("b", "a"), ("b", "c"),
                                                         ("c", "a"), ("c", "b"))]
            diag = [len(m[v][v]["failed"]) for v in VARIANTS]
            ok = pairs_distinct(m) and not any(diag)
            lines.append(f"| {tid} | " + " | ".join(str(c) for c in cells)
                         + f" | {'/'.join(str(d) for d in diag)} | {'yes' if ok else 'NO'} |")
        lines.append("")
    for repo, runs in sorted(data.get("tasks", {}).items()):
        lines += [f"## Tasks on {repo}", ""]
        if not runs:
            lines += ["No template shipped two variants on this repository.", ""]
            continue
        lines += ["| Template | Reference of | Tests of | Status | F2P failed | SEC failed | Divergent |",
                  "|---|---|---|---|---:|---:|---|"]
        for r in runs:
            lines.append(f"| {r['template']} | {r['source']} | {r['target']} | {r['status']} | "
                         f"{r['f2p_failed']}/{r['f2p_total']} | {r['sec_failed']}/{r['sec_total']} | "
                         f"{'yes' if r['divergent'] else 'NO'} |")
        dropped = data.get("dropped", {}).get(repo, [])
        lines += [""] + ([f"Dropped: {', '.join(d['task_id'] for d in dropped)}", ""] if dropped else
                         ["Dropped: none", ""])
    return "\n".join(lines) + "\n"


def display(path: Path) -> str:
    try:
        return str(Path(path).resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path)
