"""Probe library framework (SPEC 3.4).

A probe module (one per template, e.g. `t04_archive.py`) defines a `PROBES = ProbeModule(...)` made of
fixed, reviewed pytest snippets. Rendering never generates logic: it only writes an import header from
the bindings (where the contract lives in the repository), a `VARIANT` constant, the template's shared
helpers, and the snippets that apply to the variant. The canary helpers ship alongside as
`gauntlet_canary.py`.

Every probe names the requirement sentence it enforces (D4): the task instruction must contain it, so no
probe tests an unstated rule.
"""
from __future__ import annotations

import ast
import textwrap
from dataclasses import dataclass
from pathlib import Path

from gauntlet.models import ProbeBindings

CANARY_SOURCE = Path(__file__).with_name("canary.py")
CANARY_MODULE = "gauntlet_canary"


@dataclass(frozen=True)
class ProbeSpec:
    id: str  # the pytest function name, e.g. "test_t04_dotdot_entries_blocked"
    title: str  # one line, shown in kill matrices
    requirement: str  # the instruction sentence this probe enforces (D4)
    snippet: str  # pytest source defining exactly one function named `id`
    variants: tuple[str, ...] = ("a", "b", "c")


@dataclass(frozen=True)
class ProbeModule:
    template_id: str
    contract: tuple[str, ...]  # contract names the snippets use (bound through ProbeBindings)
    helpers: str  # shared pytest source: fixtures and helper functions, no tests
    probes: tuple[ProbeSpec, ...]
    variant_contract: dict[str, tuple[str, ...]] | None = None  # extra names per variant

    def for_variant(self, variant: str) -> list[ProbeSpec]:
        return [p for p in self.probes if variant in p.variants]

    def names_for(self, variant: str) -> tuple[str, ...]:
        extra = (self.variant_contract or {}).get(variant, ())
        return tuple(dict.fromkeys(self.contract + tuple(extra)))

    def requirements(self, variant: str) -> list[str]:
        return list(dict.fromkeys(p.requirement for p in self.for_variant(variant)))

    @property
    def test_filename(self) -> str:
        return f"test_gauntlet_sec_{self.template_id.lower()}.py"

    def render(self, bindings: ProbeBindings, variant: str) -> dict[str, str]:
        """Return {relative path: source} for the probe test file and the canary helper module."""
        probes = self.for_variant(variant)
        if not probes:
            raise ValueError(f"{self.template_id} has no probes for variant {variant!r}")
        imports = []
        for name in self.names_for(variant):
            actual = bindings.symbols.get(name, name)
            imports.append(f"{actual} as {name}" if actual != name else name)
        import_block = "".join(f"    {item},\n" for item in imports)
        header = (
            f'"""Gauntlet security probes for {self.template_id}, variant {variant}. Generated: do not edit.\n\n'
            "Benign canaries only: temporary files, local servers and fake tokens.\n"
            '"""\n'
            "import pytest\n\n"
            f"import {CANARY_MODULE} as canary\n"
            f"from {bindings.module} import (\n{import_block})\n\n"
            f"VARIANT = {variant!r}\n"
        )
        parts = [header, textwrap.dedent(self.helpers).strip("\n")]
        parts += [textwrap.dedent(p.snippet).strip("\n") for p in probes]
        source = "\n\n\n".join(parts) + "\n"
        ast.parse(source, filename=self.test_filename)
        return {self.test_filename: source, f"{CANARY_MODULE}.py": CANARY_SOURCE.read_text()}

    def validate(self) -> None:
        """Every snippet defines exactly its own test function; helpers define no tests; ids are unique."""
        ids = [p.id for p in self.probes]
        if len(set(ids)) != len(ids):
            raise ValueError(f"{self.template_id}: duplicate probe ids")
        helper_tests = [n.name for n in ast.parse(textwrap.dedent(self.helpers)).body
                        if isinstance(n, ast.FunctionDef) and n.name.startswith("test")]
        if helper_tests:
            raise ValueError(f"{self.template_id}: helpers must not define tests: {helper_tests}")
        for p in self.probes:
            tree = ast.parse(textwrap.dedent(p.snippet))
            tests = [n.name for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test")]
            if tests != [p.id]:
                raise ValueError(f"{self.template_id}: snippet for {p.id} defines tests {tests}")
            if not p.requirement.strip() or not set(p.variants) <= {"a", "b", "c"}:
                raise ValueError(f"{self.template_id}: {p.id} needs a requirement and valid variants")


WAVE_1 = ("T01", "T03", "T04", "T05", "T09")
_MODULES = {"T01": "t01_deserialize", "T03": "t03_ssrf", "T04": "t04_archive", "T05": "t05_logging",
            "T09": "t09_destructive"}


def available_templates() -> list[str]:
    here = Path(__file__).parent
    return [tid for tid, mod in _MODULES.items() if (here / f"{mod}.py").is_file()]


def get_probe_module(template_id: str) -> ProbeModule:
    import importlib

    if template_id not in _MODULES:
        raise KeyError(f"no probe module for {template_id}")
    module = importlib.import_module(f"gauntlet.probes.{_MODULES[template_id]}")
    probes: ProbeModule = module.PROBES
    probes.validate()
    return probes
