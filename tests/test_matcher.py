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
