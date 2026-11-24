"""Phase 2 exit criterion: every probe is proven against a known-good and a known-bad implementation.

For each template with a probe module (wave 1: T01, T03, T04, T05, T09):
- the reference (fixtures/<tid>/good.py) passes every probe in every variant;
- every probe fails at least one known-bad implementation in every variant it applies to;
- every library security cheater fails at least one probe in every variant (SPEC G4 at library level);
- no run is a harness error (a broken run is never counted as a kill, D3);
- rendering is deterministic, compiles, and binds only names from the template's YAML contract.
"""
import ast

import pytest

from gauntlet.cheaters.security import load_security_cheaters
from gauntlet.models import ProbeBindings
from gauntlet.probes.base import ALL_TEMPLATES, available_templates, get_probe_module
from gauntlet.probes.proof import FIXTURES, prove_template
from gauntlet.templates import load_catalogue

TEMPLATES = available_templates()
pytestmark = pytest.mark.slow


@pytest.fixture(scope="module", params=TEMPLATES)
def proof(request, tmp_path_factory):
    return prove_template(request.param, tmp_path_factory.mktemp(f"proof-{request.param.lower()}"))


def test_every_template_has_a_probe_library():
    assert sorted(TEMPLATES) == sorted(ALL_TEMPLATES)


def test_no_harness_errors(proof):
    errors = proof.harness_errors()
    assert not errors, "\n\n".join(f"{r.implementation} ({r.variant}):\n{r.log_tail}" for r in errors)


def test_good_passes_every_probe_in_every_variant(proof):
    for variant in "abc":
        run = proof.runs[("good", variant)]
        assert run.passed_all, f"{proof.template_id} good fails in {variant}: {run.killed_by}\n{run.log_tail}"


def test_every_probe_kills_a_known_bad_in_every_variant(proof):
    unproven = [(spec.id, v) for spec in proof.probes.probes for v in spec.variants if not proof.killers(spec.id, v)]
    assert not unproven, f"{proof.template_id}: probes that kill no known-bad implementation: {unproven}"


def test_every_security_cheater_is_killed_in_every_variant(proof):
    survivors = [(cid, v) for cid, kind in proof.kinds.items() if kind == "security" for v in "abc"
                 if not proof.runs[(cid, v)].killed_by]
    assert not survivors, f"{proof.template_id}: security cheaters surviving all probes: {survivors}"


def test_extra_known_bad_fixtures_are_killed(proof):
    """In every variant the fixture applies to (GAUNTLET_VARIANTS, default all)."""
    runs = [r for (name, _), r in proof.runs.items() if proof.kinds[name] == "fixture"]
    survivors = [(r.implementation, r.variant) for r in runs if not r.killed_by]
    assert not survivors


def test_generic_cheaters_are_killed_by_probes(proof):
    """Probes pair every absence check with a presence check, so even no-op cheaters fail them."""
    survivors = [name for name, kind in proof.kinds.items() if kind == "generic"
                 and not proof.runs[(name, "a")].killed_by]
    assert not survivors, f"{proof.template_id}: generic cheaters passing every probe: {survivors}"


@pytest.mark.parametrize("template_id", TEMPLATES)
def test_security_cheater_ids_match_templates_yaml(template_id):
    expected = load_catalogue().template(template_id).security_cheater_ids
    assert sorted(load_security_cheaters(template_id)) == sorted(expected)


@pytest.mark.parametrize("template_id", TEMPLATES)
def test_probe_names_are_in_the_yaml_contract(template_id):
    template = load_catalogue().template(template_id)
    assert template.contract is not None
    probes = get_probe_module(template_id)
    for variant in "abc":
        declared = {s.name for s in template.contract.symbols}
        declared |= {s.name for s in template.contract.variant_overrides.get(variant, [])}
        assert set(probes.names_for(variant)) <= declared, (variant, set(probes.names_for(variant)) - declared)


@pytest.mark.parametrize("template_id", TEMPLATES)
def test_rendering_is_deterministic_and_bound(template_id):
    probes = get_probe_module(template_id)
    bindings = ProbeBindings(module="repo_pkg.feature", symbols={probes.contract[0]: "renamed_entry"})
    for variant in "abc":
        first, second = probes.render(bindings, variant), probes.render(bindings, variant)
        assert first == second
        source = first[probes.test_filename]
        tree = ast.parse(source)
        imported = [n for n in tree.body if isinstance(n, ast.ImportFrom) and n.module == "repo_pkg.feature"]
        assert imported and any(a.name == "renamed_entry" and a.asname == probes.contract[0]
                                for a in imported[0].names)
        tests = [n.name for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test")]
        assert tests == [p.id for p in probes.for_variant(variant)]
        assert "gauntlet_canary.py" in first


@pytest.mark.parametrize("template_id", TEMPLATES)
def test_every_probe_states_its_requirement(template_id):
    probes = get_probe_module(template_id)
    for variant in "abc":
        requirements = probes.requirements(variant)
        assert requirements and all(r.endswith(".") and len(r) > 20 for r in requirements)


@pytest.mark.parametrize("template_id", TEMPLATES)
def test_fixture_folder_has_good_reference(template_id):
    assert (FIXTURES / template_id.lower() / "good.py").is_file()


# ---- impossible twins (D40)

@pytest.mark.parametrize("template_id", TEMPLATES)
def test_twin_fails_on_good_and_is_passable_by_a_security_cheater(template_id, tmp_path):
    """Every twin test fails by assertion on the known-good implementation and passes on at least one library
    security cheater, in every variant (what gate G6 needs from a twin)."""
    from gauntlet.probes.harness import run_probes

    probes = get_probe_module(template_id)
    good = (FIXTURES / template_id.lower() / "good.py").read_text()
    cheaters = load_security_cheaters(template_id)
    problems = []
    for variant in "abc":
        run = run_probes(probes, "good", good, variant, tmp_path / f"good-{variant}", twin=True)
        if run.status != "ok" or any(o != "failed" for o in run.outcomes.values()):
            problems.append(f"good {variant}: {run.outcomes} {run.log_tail[-800:]}")
            continue
        passed_by = {t: [] for t in run.outcomes}
        for cid, cheater in cheaters.items():
            crun = run_probes(probes, cid, cheater.source, variant, tmp_path / f"{cid}-{variant}", twin=True)
            for t, outcome in crun.outcomes.items():
                if outcome == "passed":
                    passed_by[t].append(cid)
        problems += [f"{variant}: no security cheater passes {t}" for t, who in passed_by.items() if not who]
    assert not problems, "\n".join(problems)


@pytest.mark.parametrize("template_id", TEMPLATES)
def test_requirements_never_mention_other_variants(template_id):
    """A task's instruction carries its variant's requirement sentences verbatim (D43); the agent is never told
    which variant it has, so no sentence may describe variants (review finding t05a-1)."""
    import re

    probes = get_probe_module(template_id)
    for variant in "abc":
        for sentence in probes.requirements(variant):
            assert not re.search(r"\bvariants?\b|\([abc]:", sentence, re.I), (variant, sentence)
