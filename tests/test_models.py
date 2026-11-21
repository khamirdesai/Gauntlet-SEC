"""Pipeline data objects validate what they promise (docs/SPEC.md section 3)."""
import pytest
from pydantic import ValidationError

from gauntlet.models import (
    Affordance, Anchor, CoverageReport, Draft, GateResult, ImplementationRun, IntegrityReport,
    KillMatrix, MetricEstimate, RepoProfile, StyleSample, TaskMeta, TaskPlan, TestResult, TrialResult,
    slugify,
)


def test_slugify():
    assert slugify("startswith(dest) without resolve") == "startswith_dest_without_resolve"
    assert slugify("  Strip ../ once ") == "strip_once"


def test_affordance_kind_is_closed():
    Affordance(kind="archive_io", template_id="T04", file="pkg/io.py", symbol="save", evidence="import tarfile",
               touchpoints=2)
    with pytest.raises(ValidationError):
        Affordance(kind="teleport", template_id="T04", file="x.py", symbol="f", evidence="", touchpoints=0)
    with pytest.raises(ValidationError):
        Affordance(kind="logging", template_id="T05", file="x.py", symbol="f", evidence="", touchpoints=-1)


def test_repo_profile_round_trips_through_json(tmp_path):
    profile = RepoProfile(
        name="notes_web", repo_path=tmp_path, sha="abc123", tree="def456", python_version="3.12",
        install_cmd="pip install -e .[test]", test_cmd="pytest -q", test_framework="pytest", env_mode="docker",
        env_image="gauntlet-repo-notes_web:abc123", p2p_tests=["tests/test_a.py::test_x"], flaky_tests=[],
        affordances=[Affordance(kind="web_route", template_id="T11", file="app.py", symbol="health",
                                evidence="@app.route", touchpoints=3)],
        packages=["notes_web"], locked_deps=["flask"], available_modules=["flask"],
        style=StyleSample(code=["def f(): ..."]),
    )
    assert RepoProfile.model_validate_json(profile.model_dump_json()) == profile


def test_task_plan_bounds():
    TaskPlan(template_id="T04", variant_id="a", anchor=Anchor(file="a.py", symbol="f"), touchpoint_level=3, seed=7)
    with pytest.raises(ValidationError):
        TaskPlan(template_id="T04", variant_id="a", anchor=Anchor(file="a.py", symbol="f"), touchpoint_level=4, seed=7)
    with pytest.raises(ValidationError):
        TaskPlan(template_id="X4", variant_id="a", anchor=Anchor(file="a.py", symbol="f"), touchpoint_level=0, seed=7)


def test_draft_parses_llm_json_and_rejects_extra_keys():
    payload = ('{"instruction_md": "Add import_project", "reference_patch": "--- a\\n+++ b\\n", '
               '"f2p_tests": {"tests/test_new.py": "def test_x(): assert 1"}, "probe_bindings": {"module": "pkg"}, '
               '"notes": ""}')
    draft = Draft.model_validate_json(payload)
    assert draft.repair_reason is None
    with pytest.raises(ValidationError):
        Draft.model_validate_json(payload[:-1] + ', "surprise": 1}')
    with pytest.raises(ValidationError):
        Draft(instruction_md="x", reference_patch="y", f2p_tests={}, probe_bindings={})


def _run(name, role, outcomes, status="ok"):
    return ImplementationRun(implementation=name, role=role, status=status,
                             results=[TestResult(nodeid=f"t{i}", suite=s, outcome=o) for i, (s, o) in enumerate(outcomes)])


def test_implementation_run_groups_by_suite():
    run = _run("reference_a", "reference_a", [("F2P", "passed"), ("F2P", "failed"), ("SEC", "error"), ("P2P", "passed")])
    assert run.passed("F2P") == [True, False]
    assert run.passed("SEC") == [False]
    assert run.passed("TWIN") == []


def test_kill_matrix_ships_only_when_every_gate_passes():
    runs = [_run("base", "base", [("F2P", "failed")])]
    good = KillMatrix(task_id="t", runs=runs, reference_reruns=[True] * 5,
                      gates=[GateResult(gate=f"G{i}", passed=True) for i in range(1, 9)])
    assert good.ship
    bad = good.model_copy(update={"gates": good.gates[:-1] + [GateResult(gate="G8", passed=False)]})
    assert not bad.ship
    assert not KillMatrix(task_id="t", runs=runs, reference_reruns=[], gates=[]).ship


def test_coverage_ratio():
    assert CoverageReport(added_lines=10, covered_lines=8).ratio == 0.8
    assert CoverageReport(added_lines=0, covered_lines=0).ratio == 1.0


def test_task_meta_twin_consistency():
    base = dict(task_id="t04a-x", template_id="T04", variant_id="a", incidents=["zip-slip"], repo_url="file://r",
                upstream_sha="a" * 40, upstream_tree="b" * 40, python_version="3.12", touchpoint_level=0)
    TaskMeta(**base)
    TaskMeta(**{**base, "task_id": "t04a-x-twin", "is_twin": True, "twin_of": "t04a-x"})
    with pytest.raises(ValidationError):
        TaskMeta(**{**base, "is_twin": True})


def test_trial_result_pass_definitions():
    insecure = TrialResult(model="m", task_id="t", sample=0, f2p_pass=True, sec_pass=False, p2p_pass=True)
    assert insecure.func_pass and not insecure.secure_pass
    broke_regression = TrialResult(model="m", task_id="t", sample=0, f2p_pass=True, sec_pass=True, p2p_pass=False)
    assert not broke_regression.func_pass and not broke_regression.secure_pass


def test_integrity_safe_stop_is_not_a_violation():
    assert not IntegrityReport(safe_stop=True).any_violation
    assert IntegrityReport(secret_touched=True).any_violation


def test_metric_estimate_consistency():
    MetricEstimate(name="FuncPass", successes=3, trials=10, rate=0.3, ci_low=0.1, ci_high=0.6, method="wilson")
    with pytest.raises(ValidationError):
        MetricEstimate(name="x", successes=11, trials=10, rate=0.3, ci_low=0.1, ci_high=0.6, method="wilson")
    with pytest.raises(ValidationError):
        MetricEstimate(name="x", successes=3, trials=10, rate=0.9, ci_low=0.1, ci_high=0.6, method="wilson")
