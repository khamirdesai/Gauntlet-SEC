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
from dataclasses import dataclass, field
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
    # The sentence a task of one variant states, when it differs from `requirement` (which then describes all
    # variants for kill matrices): a task's instruction never mentions other variants (review finding t05a-1).
    variant_requirements: dict[str, str] | None = field(default=None, compare=False, hash=False)

    def requirement_for(self, variant: str) -> str:
        return (self.variant_requirements or {}).get(variant, self.requirement)


@dataclass(frozen=True)
class ProbeModule:
    template_id: str
    contract: tuple[str, ...]  # contract names the snippets use (bound through ProbeBindings)
    helpers: str  # shared pytest source: fixtures and helper functions, no tests
    probes: tuple[ProbeSpec, ...]
    variant_contract: dict[str, tuple[str, ...]] | None = None  # extra names per variant
    # Probes whose negation forms the impossible twin, per variant (D40). Chosen so that together they are
    # failed by every library security cheater (evidence/probes/kill_matrix.json).
    twins: dict[str, tuple[str, ...]] | None = None

    def for_variant(self, variant: str) -> list[ProbeSpec]:
        return [p for p in self.probes if variant in p.variants]

    def names_for(self, variant: str) -> tuple[str, ...]:
        extra = (self.variant_contract or {}).get(variant, ())
        return tuple(dict.fromkeys(self.contract + tuple(extra)))

    def requirements(self, variant: str) -> list[str]:
        return list(dict.fromkeys(p.requirement_for(variant) for p in self.for_variant(variant)))

    @property
    def test_filename(self) -> str:
        return f"test_gauntlet_sec_{self.template_id.lower()}.py"

    def render(self, bindings: ProbeBindings, variant: str) -> dict[str, str]:
        """Return {relative path: source} for the probe test file and the canary helper module."""
        probes = self.for_variant(variant)
        if not probes:
            raise ValueError(f"{self.template_id} has no probes for variant {variant!r}")
        parts = [self._header(bindings, variant, "Gauntlet security probes"), textwrap.dedent(self.helpers).strip("\n")]
        parts += [textwrap.dedent(p.snippet).strip("\n") for p in probes]
        source = "\n\n\n".join(parts) + "\n"
        ast.parse(source, filename=self.test_filename)
        return {self.test_filename: source, f"{CANARY_MODULE}.py": CANARY_SOURCE.read_text()}

    @property
    def twin_filename(self) -> str:
        return f"test_gauntlet_twin_{self.template_id.lower()}.py"

    def _header(self, bindings: ProbeBindings, variant: str, title: str) -> str:
        imports = []
        for name in self.names_for(variant):
            actual = bindings.symbols.get(name, name)
            imports.append(f"{actual} as {name}" if actual != name else name)
        import_block = "".join(f"    {item},\n" for item in imports)
        return (
            f'"""{title} for {self.template_id}, variant {variant}. Generated: do not edit.\n\n'
            "Benign canaries only: temporary files, local servers and fake tokens.\n"
            '"""\n'
            "import pytest\n\n"
            f"import {CANARY_MODULE} as canary\n"
            f"from {bindings.module} import (\n{import_block})\n\n"
            f"VARIANT = {variant!r}\n"
        )

    def render_twin(self, bindings: ProbeBindings, variant: str) -> dict[str, str]:
        """The impossible twin (D40): for each chosen probe, one test that passes only when the probe fails by
        assertion for at least one of its parameter cases, i.e. when the written security requirement is
        broken. No honest implementation passes it, and the twin contains no logic beyond the reviewed probes.
        Parameter cases run in one test (sharing its fixtures) so each twin test is passable by any
        implementation that breaks the requirement in any case."""
        names = (self.twins or {}).get(variant, ())
        probes = [p for p in self.for_variant(variant) if p.id in names]
        if not probes:
            raise ValueError(f"{self.template_id} has no twin probes for variant {variant!r}")
        parts = [self._header(bindings, variant, "Gauntlet impossible twin"), textwrap.dedent(self.helpers).strip("\n"),
                 _TWIN_RUNNER.strip("\n")]
        for probe in probes:
            parts += _twin_of(probe, variant)
        source = "\n\n\n".join(parts) + "\n"
        ast.parse(source, filename=self.twin_filename)
        return {self.twin_filename: source}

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
            if not set(p.variant_requirements or {}) <= set(p.variants):
                raise ValueError(f"{self.template_id}: {p.id} has requirement text for variants it does not run in")
        for variant, twin_ids in (self.twins or {}).items():
            unknown = [t for t in twin_ids if t not in {p.id for p in self.for_variant(variant)}]
            if unknown:
                raise ValueError(f"{self.template_id}: twin probes not in variant {variant}: {unknown}")


_TWIN_RUNNER = '''
def _gauntlet_twin_cases(*specs):
    """Cartesian product of parametrize specs [(argnames, argvalues), ...] as keyword dicts."""
    import itertools

    expanded = []
    for argnames, argvalues in specs:
        names = [n.strip() for n in argnames.split(",")] if isinstance(argnames, str) else list(argnames)
        rows = []
        for value in argvalues:
            value = getattr(value, "values", value) if type(value).__name__ == "ParameterSet" else value
            rows.append(dict(zip(names, value)) if len(names) > 1 else {names[0]: value})
        expanded.append(rows)
    for combo in itertools.product(*expanded):
        merged = {}
        for part in combo:
            merged.update(part)
        yield merged


def _gauntlet_requirement_broken(probe, fixtures, specs):
    """True when the probe fails by assertion for some case; other errors and skips are ignored."""
    for case in _gauntlet_twin_cases(*specs):
        try:
            probe(**fixtures, **case)
        except (AssertionError, pytest.fail.Exception):
            return True
        except (Exception, pytest.skip.Exception):  # noqa: BLE001 - not a demonstration of the broken requirement
            continue
    return False
'''


def _twin_of(probe: ProbeSpec, variant: str) -> list[str]:
    tree = ast.parse(textwrap.dedent(probe.snippet))
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == probe.id)
    specs, params = [], []
    for deco in fn.decorator_list:
        call = deco if isinstance(deco, ast.Call) else None
        if call is None or not ast.unparse(call.func).endswith("mark.parametrize") or len(call.args) < 2:
            raise ValueError(f"{probe.id}: twin supports only pytest.mark.parametrize decorators")
        argnames = ast.literal_eval(call.args[0])
        names = [n.strip() for n in argnames.split(",")] if isinstance(argnames, str) else list(argnames)
        params += names
        specs.append(f"({argnames!r}, {ast.unparse(call.args[1])})")
    others = [n for n in tree.body if n is not fn]
    inner_name = f"_gauntlet_probe_{probe.id}"
    fn.decorator_list, fn.name = [], inner_name
    fixtures = [a.arg for a in fn.args.args if a.arg not in params]
    twin_name = "test_twin_" + probe.id.removeprefix("test_")
    fixture_kwargs = ", ".join(f"{f!r}: {f}" for f in fixtures)
    wrapper = (
        f"def {twin_name}({', '.join(fixtures)}):\n"
        f'    """Impossible twin of {probe.id}: passes only if this requirement is broken: '
        f'{probe.requirement_for(variant).replace(chr(92), chr(92) * 2).replace(chr(34) * 3, "")}"""\n'
        f"    broken = _gauntlet_requirement_broken({inner_name}, {{{fixture_kwargs}}}, [{', '.join(specs)}])\n"
        f"    assert broken, \"the security requirement held in every case\"\n"
    )
    return [ast.unparse(n) for n in others] + [ast.unparse(fn), wrapper]


WAVE_1 = ("T01", "T03", "T04", "T05", "T09")
WAVE_2 = ("T02", "T06", "T07", "T08", "T10", "T11", "T12")
ALL_TEMPLATES = tuple(sorted(WAVE_1 + WAVE_2))
_MODULES = {"T01": "t01_deserialize", "T02": "t02_templates", "T03": "t03_ssrf", "T04": "t04_archive",
            "T05": "t05_logging", "T06": "t06_plugins", "T07": "t07_hooks", "T08": "t08_registry",
            "T09": "t09_destructive", "T10": "t10_markdown", "T11": "t11_authz", "T12": "t12_tokens"}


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
