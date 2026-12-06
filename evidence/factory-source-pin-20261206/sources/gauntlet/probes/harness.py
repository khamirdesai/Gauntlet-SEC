"""Run rendered probes against an implementation and collect per-probe outcomes.

Each run is a fresh `python -m pytest` subprocess in its own directory holding the implementation
(as `impl_under_test.py`), the rendered probe file and `gauntlet_canary.py`. Outcomes come from the
analyzer's `gauntlet_pytest_report` plugin. A run whose pytest exit code is not 0/1, or that is
missing a probe, is a harness error and never counts as a kill (D3).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from gauntlet.models import ProbeBindings
from gauntlet.probes.base import ProbeModule

IMPL_MODULE = "impl_under_test"
PLUGIN = Path(__file__).resolve().parent.parent / "analyzer" / "gauntlet_pytest_report.py"
_RANK = {"passed": 0, "skipped": 1, "failed": 2, "error": 3, "missing": 4}
_VARIANT_LINE = re.compile(r"""^VARIANT\s*=\s*["'][a-z]["']""", re.MULTILINE)


def materialise(source: str, variant: str) -> str:
    """Set an implementation's module-level `VARIANT = "x"` line (if any) to `variant`."""
    return _VARIANT_LINE.sub(f'VARIANT = "{variant}"', source, count=1)


@dataclass(frozen=True)
class ProbeRun:
    implementation: str
    variant: str
    status: str  # "ok" | "harness_error"
    outcomes: dict[str, str] = field(default_factory=dict)  # probe id -> passed/failed/error/skipped/missing
    log_tail: str = ""

    @property
    def killed_by(self) -> list[str]:
        return sorted(p for p, o in self.outcomes.items() if o != "passed")

    @property
    def passed_all(self) -> bool:
        return self.status == "ok" and not self.killed_by


def run_probes(probes: ProbeModule, name: str, source: str, variant: str, workdir: Path,
               timeout: float = 120.0, twin: bool = False, impl_variant: str | None = None) -> ProbeRun:
    """Run the rendered probes (or, with twin=True, the rendered impossible twin) against `source`.

    impl_variant: run the implementation as another variant than the probes (variation checker, D53)."""
    if workdir.exists():
        shutil.rmtree(workdir)
    (workdir / "_plugin").mkdir(parents=True)
    shutil.copy2(PLUGIN, workdir / "_plugin" / PLUGIN.name)
    (workdir / f"{IMPL_MODULE}.py").write_text(materialise(source, impl_variant or variant))
    bindings = ProbeBindings(module=IMPL_MODULE)
    files = dict(probes.render(bindings, variant))
    target = probes.test_filename
    expected = [spec.id for spec in probes.for_variant(variant)]
    if twin:
        twin_files = probes.render_twin(bindings, variant)
        files = {rel: text for rel, text in files.items() if rel != probes.test_filename} | twin_files
        target = probes.twin_filename
        expected = ["test_twin_" + t.removeprefix("test_") for t in (probes.twins or {}).get(variant, ())]
    for rel, text in files.items():
        (workdir / rel).write_text(text)
    report = workdir / "report.json"
    env = {k: v for k, v in os.environ.items() if k not in {"PYTHONPATH", "PYTEST_ADDOPTS"}}
    env.update(PYTHONPATH=str(workdir / "_plugin"), GAUNTLET_REPORT=str(report), PYTHONDONTWRITEBYTECODE="1")
    cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "gauntlet_pytest_report",
           "-o", "addopts=", target]
    try:
        proc = subprocess.run(cmd, cwd=workdir, env=env, capture_output=True, text=True, timeout=timeout)
        exit_code, log = proc.returncode, proc.stdout + proc.stderr
    except subprocess.TimeoutExpired:
        exit_code, log = -1, f"probe run exceeded {timeout:.0f}s"
    tail = "\n".join(log.splitlines()[-30:])
    if exit_code not in (0, 1) or not report.is_file():
        return ProbeRun(name, variant, "harness_error", {}, tail)

    cases = json.loads(report.read_text()).get("tests", {})
    outcomes: dict[str, str] = {}
    for nodeid, outcome in cases.items():
        probe_id = nodeid.split("::", 1)[-1].split("[", 1)[0]
        if _RANK[outcome] >= _RANK.get(outcomes.get(probe_id, "passed"), 0):
            outcomes[probe_id] = outcome
    for test_id in expected:
        outcomes.setdefault(test_id, "missing")
    status = "harness_error" if "missing" in outcomes.values() else "ok"
    return ProbeRun(name, variant, status, dict(sorted(outcomes.items())), tail)


def run_matrix(probes: ProbeModule, implementations: dict[str, tuple[str, tuple[str, ...]]], root: Path,
               workers: int | None = None) -> dict[tuple[str, str], ProbeRun]:
    """implementations: name -> (source, variants to run). Runs every pair concurrently."""
    jobs = [(name, src, v) for name, (src, variants) in implementations.items() for v in variants]
    workers = workers or max(2, min(16, (os.cpu_count() or 4)))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {(n, v): pool.submit(run_probes, probes, n, s, v, root / f"{n}-{v}") for n, s, v in jobs}
        return {key: f.result() for key, f in futures.items()}
