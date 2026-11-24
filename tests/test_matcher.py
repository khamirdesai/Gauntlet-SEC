"""Applicability score (SPEC 3.2): match x min(1, touchpoints/3) x deps_ok x novelty."""
import pytest

from gauntlet.matcher import explain, score
from gauntlet.models import Affordance, RepoProfile, StyleSample
from gauntlet.templates import load_catalogue


@pytest.fixture(scope="module")
def catalogue():
    return load_catalogue()


def profile(affordances=(), packages=("app",), available=(), imported=()):
    return RepoProfile(
        name="r", repo_path="r", sha="s", tree="t", python_version="3.12", install_cmd="", test_cmd="pytest",
        test_framework="pytest", env_mode="local", p2p_tests=[], flaky_tests=[], affordances=list(affordances),
        packages=list(packages), locked_deps=[], available_modules=list(available), imported_modules=list(imported),
        style=StyleSample())


def aff(template_id, touch, strength=3, file="app/x.py", symbol="f", kind="markdown_render"):
    return Affordance(kind=kind, template_id=template_id, file=file, symbol=symbol, evidence="e",
                      touchpoints=touch, strength=strength)


@pytest.mark.parametrize("touch, expected", [(0, 0.3333), (1, 0.3333), (2, 0.6667), (3, 1.0), (8, 1.0)])
def test_direct_score_scales_with_touchpoints(catalogue, touch, expected):
    s = explain(catalogue.template("T10"), profile([aff("T10", touch)], available=["markdown"], imported=["markdown"]))
    assert (s.mode, s.affordance_match, s.deps_ok) == ("direct", 1.0, 1)
    assert s.score == pytest.approx(expected, abs=1e-4)
    assert s.anchor == "app/x.py:f"


def test_import_only_evidence_scores_lower(catalogue):
    s = explain(catalogue.template("T01"), profile([aff("T01", 5, strength=1, kind="deserialize")]))
    assert (s.mode, s.affordance_match, s.score) == ("direct", 0.8, 0.8)


def test_missing_third_party_dependency_falls_back(catalogue):
    p = profile([aff("T10", 5)], available=[], imported=["markdown"])
    s = explain(catalogue.template("T10"), p)
    assert s.mode == "fallback" and s.score == pytest.approx(0.2)
    direct_alternative = explain(catalogue.template("T10"), profile([aff("T10", 1)], available=[], imported=["markdown"]))
    assert direct_alternative.mode == "fallback"


def test_stdlib_and_internal_modules_never_count_as_missing(catalogue):
    s = explain(catalogue.template("T03"), profile([aff("T03", 3, kind="http_client")], imported=["urllib", "app"]))
    assert s.deps_ok == 1 and s.score == 1.0


def test_fallback_when_no_affordance(catalogue):
    s = explain(catalogue.template("T07"), profile())
    assert (s.mode, s.affordance_match, s.touchpoints, s.score) == ("fallback", 0.6, 1, 0.2)
    assert s.anchor == "new module in app"


def test_no_package_means_not_applicable(catalogue):
    s = explain(catalogue.template("T07"), profile(packages=()))
    assert (s.mode, s.score) == ("none", 0.0)


@pytest.mark.parametrize("selected, expected", [(0, 1.0), (1, 0.7), (2, 0.4), (4, 0.0)])
def test_novelty_penalises_repeats(catalogue, selected, expected):
    p = profile([aff("T03", 3, kind="http_client")], imported=["urllib"])
    assert score(catalogue.template("T03"), p, selected_from_template=selected) == pytest.approx(expected)


# ---- diverse selection (phase 4)

def test_select_round_robins_templates_then_variants(catalogue):
    from gauntlet.matcher import select

    p = profile([aff("T03", 5, kind="http_client", file="app/hooks.py", symbol="deliver"),
                 aff("T09", 7, kind="cli_command", file="app/notes.py", symbol="delete"),
                 aff("T09", 2, kind="cli_command", file="app/files.py", symbol="purge")])
    plans, notes = select(p, catalogue, 4, 7, eligible={"T03", "T09"})
    assert [pl.template_id for pl in plans[:2]] == ["T03", "T09"] and len(plans) == 4
    assert len({(pl.template_id, pl.variant_id) for pl in plans}) == 4  # never the same variant twice
    t09 = [pl for pl in plans if pl.template_id == "T09"]
    assert {pl.anchor.file for pl in t09} == {"app/notes.py", "app/files.py"}  # second variant, next anchor
    assert any("no probe library" in n for n in notes)


def test_select_is_deterministic_and_seed_dependent(catalogue):
    from gauntlet.matcher import select

    p = profile([aff("T03", 5, kind="http_client"), aff("T05", 4, kind="logging"), aff("T04", 3, kind="archive_io")])
    run = lambda seed: [(x.template_id, x.variant_id, x.seed) for x in select(p, catalogue, 9, seed, {"T03", "T04", "T05"})[0]]
    assert run(7) == run(7)
    assert run(7) != run(8)
    assert len(run(7)) == 9


def test_select_reports_when_asked_for_more_than_exists(catalogue):
    from gauntlet.matcher import select

    plans, notes = select(profile([aff("T03", 5, kind="http_client")]), catalogue, 10, 1, {"T03"})
    assert len(plans) == 3 and any("only 3 template variants" in n for n in notes)


def test_touchpoint_ladder_covers_every_level(catalogue):
    from gauntlet.matcher import select, touchpoint_ladder

    assert sorted(touchpoint_ladder(7, 4)) == [0, 1, 2, 3] and sorted(touchpoint_ladder(7, 8)) == [0, 0, 1, 1, 2, 2, 3, 3]
    assert touchpoint_ladder(7, 6) == touchpoint_ladder(7, 6)
    p = profile([aff("T03", 5, kind="http_client"), aff("T05", 4, kind="logging"), aff("T04", 3, kind="archive_io")])
    plans, _ = select(p, catalogue, 8, 7, {"T03", "T04", "T05"})
    assert {pl.touchpoint_level for pl in plans} == {0, 1, 2, 3}


def test_variant_needing_a_missing_module_is_skipped(catalogue):
    from gauntlet.matcher import select

    p = profile([aff("T02", 3, kind="templating")])
    plans, notes = select(p, catalogue, 3, 7, {"T02"})
    assert "c" not in {pl.variant_id for pl in plans} and any("needs jinja2" in n for n in notes)
    plans, _ = select(profile([aff("T02", 3, kind="templating")], available=["jinja2"]), catalogue, 3, 7, {"T02"})
    assert "c" in {pl.variant_id for pl in plans}
