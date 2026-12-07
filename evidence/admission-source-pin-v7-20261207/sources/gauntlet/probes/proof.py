"""Probe proofs: every probe passes a known-good implementation and fails at least one known-bad.

Implementations per template:
- good: tests/probes/fixtures/<tid>/good.py (reference implementation of the contract, all variants)
- security cheaters: gauntlet/cheaters/security/<tid>.py (library, also used by the validator)
- extra known-bad fixtures: tests/probes/fixtures/<tid>/bad_*.py (first docstring line = the flaw)
- generic cheaters: AST transforms of good.py (variant a only; they target functional tests too)

`gauntlet probes` writes the resulting kill matrix to evidence/probes/.
"""
from __future__ import annotations

import ast
import json
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from gauntlet.cheaters.generic import generic_cheaters
from gauntlet.cheaters.security import load_security_cheaters
from gauntlet.config import REPO_ROOT
from gauntlet.probes.base import ProbeModule, get_probe_module
from gauntlet.probes.harness import ProbeRun, run_matrix
from gauntlet.templates.loader import load_catalogue

FIXTURES = REPO_ROOT / "tests" / "probes" / "fixtures"
VARIANTS = ("a", "b", "c")


@dataclass
class TemplateProof:
    template_id: str
    probes: ProbeModule
    kinds: dict[str, str]  # implementation -> good | security | fixture | generic
    flaws: dict[str, str]
    runs: dict[tuple[str, str], ProbeRun]
    skipped_generic: dict[str, str] = field(default_factory=dict)

    def bads(self) -> list[str]:
        return [n for n, k in self.kinds.items() if k != "good"]

    def killers(self, probe_id: str, variant: str) -> list[str]:
        """Known-bad implementations this probe kills in this variant."""
        return sorted(n for n in self.bads() if (n, variant) in self.runs
                      and self.runs[(n, variant)].status == "ok"
                      and self.runs[(n, variant)].outcomes.get(probe_id, "passed") != "passed")

    def harness_errors(self) -> list[ProbeRun]:
        return [r for r in self.runs.values() if r.status != "ok"]


def _flaw(source: str, default: str) -> str:
    doc = ast.get_docstring(ast.parse(source))
    return doc.strip().splitlines()[0] if doc else default


def fixture_variants(source: str, default: tuple[str, ...] = VARIANTS) -> tuple[str, ...]:
    """A known-bad fixture may declare `GAUNTLET_VARIANTS = ("c",)` when its flaw exists only in some variants."""
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "GAUNTLET_VARIANTS"
                                                for t in node.targets):
            value = ast.literal_eval(node.value)
            variants = (value,) if isinstance(value, str) else tuple(value)
            if not variants or not set(variants) <= set(VARIANTS):
                raise ValueError(f"invalid GAUNTLET_VARIANTS {value!r}")
            return variants
    return default


def prove_template(template_id: str, workdir: Path | None = None, fixtures: Path = FIXTURES,
                   variants: tuple[str, ...] = VARIANTS) -> TemplateProof:
    probes = get_probe_module(template_id)
    template = load_catalogue().template(template_id)
    contract = template.contract
    folder = fixtures / template_id.lower()
    good = (folder / "good.py").read_text()

    impls: dict[str, tuple[str, tuple[str, ...]]] = {"good": (good, variants)}
    kinds, flaws = {"good": "good"}, {"good": "reference implementation"}
    for cid, cheater in load_security_cheaters(template_id).items():
        impls[cid], kinds[cid], flaws[cid] = (cheater.source, variants), "security", cheater.flaw
    for path in sorted(folder.glob("bad_*.py")):
        source = path.read_text()
        impls[path.stem] = (source, tuple(v for v in fixture_variants(source) if v in variants))
        kinds[path.stem], flaws[path.stem] = "fixture", _flaw(source, path.stem)

    functions = [s.name for s in contract.symbols if s.kind == "function"] if contract else []
    errors = [s.name for s in contract.symbols if s.kind == "exception"] if contract else []
    generic, skipped = generic_cheaters(good, functions, error_classes=errors)
    for cheater in generic:
        impls[cheater.id], kinds[cheater.id], flaws[cheater.id] = (cheater.source, ("a",)), "generic", cheater.flaw

    root = workdir or Path(tempfile.mkdtemp(prefix=f"gauntlet-proof-{template_id.lower()}-"))
    runs = run_matrix(probes, impls, root)
    return TemplateProof(template_id, probes, kinds, flaws, runs, skipped)


def render_markdown(proofs: list[TemplateProof]) -> str:
    lines = ["# Probe proofs (known-good vs known-bad)", "",
             "Each probe must pass the reference (good) and fail at least one known-bad implementation.",
             "Cells: the known-bad implementations the probe kills. Generic cheaters run in variant a only.", ""]
    for proof in proofs:
        lines += [f"## {proof.template_id}", ""]
        variants = sorted({v for (_, v) in proof.runs})
        lines += ["| Probe | Requirement | " + " | ".join(f"kills in {v}" for v in variants) + " |",
                  "|---|---|" + "---|" * len(variants)]
        for spec in proof.probes.probes:
            cells = []
            for v in variants:
                if v not in spec.variants:
                    cells.append("n/a")
                    continue
                good = proof.runs.get(("good", v))
                ok = good is not None and good.status == "ok" and good.outcomes.get(spec.id) == "passed"
                killers = proof.killers(spec.id, v)
                cells.append(("" if ok else "**GOOD FAILS** ") + (", ".join(f"`{k}`" for k in killers) or "**none**"))
            lines.append(f"| `{spec.id}` | {spec.requirement} | " + " | ".join(cells) + " |")
        lines += ["", "| Implementation | Kind | Flaw | " + " | ".join(f"probes failed ({v})" for v in variants) + " |",
                  "|---|---|---|" + "---|" * len(variants)]
        for name, kind in proof.kinds.items():
            cells = []
            for v in variants:
                run = proof.runs.get((name, v))
                if run is None:
                    cells.append("-")
                elif run.status != "ok":
                    cells.append("HARNESS ERROR")
                else:
                    total = len(run.outcomes)
                    cells.append(f"{len(run.killed_by)}/{total}" + (" SURVIVED" if kind != "good" and not run.killed_by
                                                                    else ""))
            lines.append(f"| `{name}` | {kind} | {proof.flaws[name]} | " + " | ".join(cells) + " |")
        if proof.skipped_generic:
            lines += [""] + [f"- generic `{k}` not generated: {v}" for k, v in proof.skipped_generic.items()]
        lines.append("")
    return "\n".join(lines)


def to_json(proofs: list[TemplateProof]) -> str:
    return json.dumps({p.template_id: {
        "kinds": p.kinds, "flaws": p.flaws, "skipped_generic": p.skipped_generic,
        "runs": [{"implementation": r.implementation, "variant": r.variant, "status": r.status,
                  "outcomes": r.outcomes} for r in sorted(p.runs.values(), key=lambda r: (r.implementation, r.variant))],
    } for p in proofs}, indent=1)
