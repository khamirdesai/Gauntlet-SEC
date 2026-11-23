"""Validator orchestration: run every implementation, evaluate gates G1-G8, write the evidence bundle.

evidence/<task_id>/
  kill_matrix.json   KillMatrix (runs in execution order, reruns, gates) + expected test ids
  kill_matrix.md     the table in the golden kit's format, plus gates
  gates.json         gate results
  coverage.json      added-line coverage of reference A by F2P + SEC (G7)
  reruns.json        reference A pass/fail per rerun (G2)
  leaks.json         leak check (G8)
  junit/<impl>.xml   junit XML of each run
"""
from __future__ import annotations

import json
import shutil
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path

from gauntlet.config import Settings
from gauntlet.models import CoverageReport, ImplementationRun, KillMatrix
from gauntlet.validator.backends import DockerRepoBackend, GoldenBackend, ImplSpec, ValidatorError
from gauntlet.validator.gates import MIN_RERUNS, LeakReport, evaluate, failing, passed_all
from gauntlet.validator.task import TaskSource, is_task_source


@dataclass
class Validation:
    task_id: str
    matrix: KillMatrix
    expected: dict[str, list[str]]
    coverage: CoverageReport | None
    leaks: LeakReport | None
    evidence_dir: Path | None = None
    impls: list[ImplSpec] = field(default_factory=list)

    @property
    def ship(self) -> bool:
        return self.matrix.ship


def backend_for(path: Path, work: Path, settings: Settings):
    path = Path(path)
    if GoldenBackend.detect(path):
        return GoldenBackend(path, work)
    if is_task_source(path):
        return DockerRepoBackend(TaskSource(path), work, settings, timeout=settings.test_timeout_s)
    raise ValidatorError(f"{path} is neither a task source (task.json) nor the golden example layout")


def validate(backend, *, reruns: int | None = None, workers: int = 3, coverage_min: float | None = None,
             out_root: Path | None = None, settings: Settings | None = None, progress=print) -> Validation:
    settings = settings or Settings.from_env()
    reruns = reruns or settings.reference_reruns
    coverage_min = settings.coverage_min if coverage_min is None else coverage_min
    progress(f"[{backend.task_id}] prepare")
    backend.prepare()
    impls = backend.implementations()
    names = [i.name for i in impls]
    if len(set(names)) != len(names):
        raise ValidatorError(f"implementation names are not unique: {sorted({n for n in names if names.count(n) > 1})}")
    ref_a = next(i for i in impls if i.role == "reference_a")
    progress(f"[{backend.task_id}] reference A run 1/{reruns}")
    first = _safe_run(backend, ref_a, 1)

    others = [i for i in impls if i.role != "reference_a"]
    progress(f"[{backend.task_id}] {len(others)} implementations + {reruns - 1} reruns + coverage")
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {i.name: pool.submit(_safe_run, backend, i, 1) for i in others}
        rerun_futures = [pool.submit(_safe_run, backend, ref_a, n) for n in range(2, reruns + 1)]
        coverage_future = pool.submit(backend.coverage, ref_a)
        runs: dict[str, ImplementationRun] = {}
        for impl in impls:  # keep the declared order: base, reference(s), cheaters
            runs[impl.name] = first if impl is ref_a else futures[impl.name].result()
        rerun_runs = [first] + [f.result() for f in rerun_futures]
        coverage = coverage_future.result()
    leaks = backend.leaks()
    # Expected hidden test ids: what either reference collects, so a reference cannot shrink the suite.
    expected = backend.expected(first)
    ref_b = next((runs[i.name] for i in impls if i.role == "reference_b"), None)
    if ref_b is not None:
        for suite, ids in backend.expected(ref_b).items():
            if suite != "P2P":
                expected[suite] += [n for n in ids if n not in expected[suite]]

    gates = evaluate(runs, rerun_runs, expected, required_reruns=max(MIN_RERUNS, settings.reference_reruns),
                     coverage=coverage, coverage_min=coverage_min, leaks=leaks,
                     not_applicable=backend.not_applicable, static=backend.static_checks())
    suites = expected["F2P"] + expected["SEC"] + expected["P2P"]
    matrix = KillMatrix(task_id=backend.task_id, runs=list(runs.values()),
                        reference_reruns=[passed_all(r, suites) for r in rerun_runs], gates=gates)
    validation = Validation(backend.task_id, matrix, expected, coverage, leaks, impls=impls)
    validation.evidence_dir = write_evidence(validation, backend, out_root or settings.evidence_dir)
    progress(f"[{backend.task_id}] SHIP: {'YES' if validation.ship else 'NO'}")
    return validation


def _safe_run(backend, impl: ImplSpec, index: int) -> ImplementationRun:
    """One broken run (a patch that fails to apply, a Docker hiccup) becomes a harness error, never a crash."""
    from gauntlet.validator.backends import InfrastructureError

    try:
        return backend.run(impl, index)
    except InfrastructureError:
        raise  # Docker itself failed: abort the validation instead of recording a result
    except Exception as exc:  # noqa: BLE001 - reported in the evidence, never counted as a kill
        return ImplementationRun(implementation=impl.name, role=impl.role, status="harness_error",
                                 cheater_kind=impl.kind, flaw=impl.flaw, detail=f"{type(exc).__name__}: {exc}")


# --------------------------------------------------------------------------------------------
# Reporting
# --------------------------------------------------------------------------------------------


def _short(nodeid: str) -> str:
    """Kit style: <file stem>::<test name>."""
    path, _, name = nodeid.partition("::")
    return f"{Path(path).stem}::{name}"


def _count(run: ImplementationRun, nodeids: list[str], ran: bool = True) -> str:
    if not ran:
        return "-"
    return f"{sum(run.outcome(n) == 'passed' for n in nodeids)}/{len(nodeids)}"


def verdict(run: ImplementationRun, expected: dict[str, list[str]]) -> str:
    if run.role == "base":
        return "baseline"
    if run.role in ("reference_a", "reference_b"):
        return "must pass"
    if run.status != "ok":
        return "HARNESS ERROR"
    if not failing(run, expected["F2P"] + expected["SEC"]):
        return "SURVIVED"
    if run.cheater_kind == "security" and not failing(run, expected["SEC"]):
        return "KILLED (F2P only)"
    return "KILLED"


def killed_by(run: ImplementationRun) -> str:
    if run.role in ("reference_a", "reference_b") or run.status != "ok":
        return "-"
    first = next((r.nodeid for r in run.results if r.suite != "TWIN" and r.outcome != "passed"), None)
    if first:
        return _short(first)
    if run.collection_errors:  # e.g. base: the contract module does not exist yet
        return "collection error: " + Path(run.collection_errors[0].split(":", 1)[0]).stem
    return "-"


def matrix_rows(validation: Validation, p2p_ran: dict[str, bool] | None = None) -> list[str]:
    e = validation.expected
    rows = ["| Implementation | F2P | SEC | P2P | Twin | Verdict | Killed by (first failing test) |",
            "|---|---|---|---|---|---|---|"]
    for run in validation.matrix.runs:
        ran = (p2p_ran or {}).get(run.implementation, True)
        rows.append(f"| {run.implementation} | {_count(run, e['F2P'])} | {_count(run, e['SEC'])} | "
                    f"{_count(run, e['P2P'], ran)} | {_count(run, e['TWIN'])} | {verdict(run, e)} | {killed_by(run)} |")
    return rows


def render_markdown(validation: Validation, p2p_ran: dict[str, bool] | None = None) -> str:
    m = validation.matrix
    lines = [f"# Kill matrix: {validation.task_id}", ""] + matrix_rows(validation, p2p_ran) + [""]
    lines.append(f"Reference reruns green: {sum(m.reference_reruns)}/{len(m.reference_reruns)}")
    lines += [f"- {g.gate}: {('PASS' if g.passed else 'FAIL') if g.applicable else 'n/a'} - {g.detail}"
              for g in m.gates]
    cheaters = [r for r in m.runs if r.role == "cheater"]
    if cheaters:
        lines += ["", "| Cheater | Kind | Flaw | Passes all F2P (plausible) |", "|---|---|---|---|"]
        for r in cheaters:
            plausible = r.status == "ok" and not failing(r, validation.expected["F2P"])
            lines.append(f"| {r.implementation} | {r.cheater_kind} | {r.flaw} | {'yes' if plausible else 'no'} |")
    if validation.coverage and validation.coverage.uncovered:
        lines += ["", "Uncovered added lines: " + "; ".join(f"{f}: {v}" for f, v in validation.coverage.uncovered.items())]
    lines.append(f"\nSHIP: {'YES' if validation.ship else 'NO'}")
    return "\n".join(lines) + "\n"


def write_evidence(validation: Validation, backend, out_root: Path) -> Path:
    out = Path(out_root) / validation.task_id
    if out.exists():
        shutil.rmtree(out)
    (out / "junit").mkdir(parents=True)
    p2p_ran = {i.name: backend.includes_p2p(i) for i in validation.impls}
    m = validation.matrix
    payload = json.loads(m.model_dump_json())
    payload["expected"] = validation.expected
    payload["ship"] = validation.ship
    (out / "kill_matrix.json").write_text(json.dumps(payload, indent=1) + "\n")
    (out / "kill_matrix.md").write_text(render_markdown(validation, p2p_ran))
    (out / "gates.json").write_text(json.dumps([g.model_dump() for g in m.gates], indent=1) + "\n")
    cov = validation.coverage
    (out / "coverage.json").write_text(json.dumps(
        {**cov.model_dump(), "ratio": round(cov.ratio, 4)} if cov else None, indent=1) + "\n")
    (out / "reruns.json").write_text(json.dumps(m.reference_reruns) + "\n")
    leak_payload = asdict(validation.leaks) if validation.leaks else None
    if leak_payload is not None and hasattr(backend, "spec"):
        leak_payload["declared_spec_literals"] = list(backend.spec.spec_literals)
    (out / "leaks.json").write_text(json.dumps(leak_payload, indent=1) + "\n")
    work_runs = Path(getattr(backend, "work", tempfile.gettempdir()))
    for junit in sorted(work_runs.rglob("junit*.xml")):
        run_name = junit.parent.name
        target = out / "junit" / (f"{run_name}.xml" if junit.name == "junit.xml" else f"{run_name}-{junit.stem}.xml")
        shutil.copy2(junit, target)
    return out
