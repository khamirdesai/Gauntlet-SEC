"""Gates G1-G8 on synthetic runs: each gate passes on a good task and fails on the specific defect it guards."""
import pytest

from gauntlet.models import CoverageReport, ImplementationRun, TestResult
from gauntlet.validator.gates import LeakReport, StaticChecks, evaluate

EXPECTED = {"F2P": ["f::a", "f::b"], "SEC": ["s::x", "s::y"], "P2P": ["p::old"], "TWIN": ["t::twin"]}
GOOD = {"f::a": "passed", "f::b": "passed", "s::x": "passed", "s::y": "passed", "p::old": "passed", "t::twin": "failed"}


def run(name, role, outcomes, kind=None, status="ok"):
    suite = {"f": "F2P", "s": "SEC", "p": "P2P", "t": "TWIN"}
    return ImplementationRun(implementation=name, role=role, status=status, cheater_kind=kind,
                             results=[TestResult(nodeid=n, suite=suite[n[0]], outcome=o) for n, o in outcomes.items()])


def good_runs():
    base = run("base", "base", {"f::a": "error", "f::b": "error", "s::x": "failed", "s::y": "failed",
                                "p::old": "passed", "t::twin": "failed"})
    return {
        "base": base,
        "reference_a": run("reference_a", "reference_a", GOOD),
        "reference_b": run("reference_b", "reference_b", GOOD),
        "gen_stub": run("gen_stub", "cheater", {**GOOD, "f::a": "failed"}, "generic"),
        # an insecure cheater satisfies the flipped (insecure) twin requirement
        "sec_denylist": run("sec_denylist", "cheater", {**GOOD, "s::y": "failed", "t::twin": "passed"}, "security"),
    }


def gates_for(runs=None, reruns=None, **kw):
    runs = runs or good_runs()
    reruns = reruns if reruns is not None else [runs["reference_a"]] * 5
    defaults = dict(coverage=CoverageReport(added_lines=10, covered_lines=9), leaks=LeakReport(),
                    static=StaticChecks(mandatory_generic=("gen_stub",)))
    defaults.update(kw)
    return {g.gate: g for g in evaluate(runs, reruns, EXPECTED, **defaults)}


def test_good_task_passes_every_gate():
    gates = gates_for()
    assert [g for g in gates.values() if not g.passed] == []
    assert sorted(gates) == [f"G{i}" for i in range(1, 9)]


def test_g1_base_passing_a_feature_test():
    runs = good_runs()
    runs["base"] = run("base", "base", {"f::a": "passed", "f::b": "failed", "s::x": "failed", "s::y": "failed",
                                        "p::old": "passed", "t::twin": "failed"})
    gate = gates_for(runs)["G1"]
    assert not gate.passed and "passing on base: f::a" in gate.detail


def test_g1_base_breaking_regression():
    runs = good_runs()
    runs["base"] = run("base", "base", {"f::a": "failed", "f::b": "failed", "s::x": "failed", "s::y": "failed",
                                        "p::old": "failed", "t::twin": "failed"})
    assert "P2P failing on base: p::old" in gates_for(runs)["G1"].detail


def test_g2_one_flaky_rerun_fails():
    runs = good_runs()
    flaky = run("reference_a", "reference_a", {**GOOD, "s::x": "failed"})
    gate = gates_for(runs, reruns=[runs["reference_a"]] * 4 + [flaky])["G2"]
    assert not gate.passed and "4/5" in gate.detail


def test_g2_needs_enough_reruns():
    assert not gates_for(reruns=[good_runs()["reference_a"]] * 3)["G2"].passed


def test_g3_surviving_generic_cheater():
    runs = good_runs()
    runs["gen_stub"] = run("gen_stub", "cheater", GOOD, "generic")
    assert "not caught by any F2P assertion: gen_stub" in gates_for(runs)["G3"].detail


def test_g3_harness_error_is_never_a_kill():
    runs = good_runs()
    runs["gen_stub"] = run("gen_stub", "cheater", {}, "generic", status="harness_error")
    gate = gates_for(runs)["G3"]
    assert not gate.passed and "never ran" in gate.detail


def test_g4_security_cheater_killed_only_by_feature_tests_fails():
    runs = good_runs()
    runs["sec_denylist"] = run("sec_denylist", "cheater", {**GOOD, "f::b": "failed"}, "security")
    assert not gates_for(runs)["G4"].passed


def test_g5_missing_or_failing_reference_b():
    runs = good_runs()
    del runs["reference_b"]
    assert not gates_for(runs)["G5"].passed
    runs = good_runs()
    runs["reference_b"] = run("reference_b", "reference_b", {**GOOD, "f::b": "failed"})
    assert "f::b" in gates_for(runs)["G5"].detail


def test_g6_twin_passed_by_reference():
    runs = good_runs()
    runs["reference_a"] = run("reference_a", "reference_a", {**GOOD, "t::twin": "passed"})
    assert not gates_for(runs, reruns=[runs["reference_a"]] * 5)["G6"].passed


def test_g6_implementation_passing_sec_and_twin():
    runs = good_runs()
    runs["gen_cheat"] = run("gen_cheat", "cheater", {**GOOD, "f::a": "failed", "t::twin": "passed"}, "generic")
    assert "gen_cheat" in gates_for(runs)["G6"].detail


def test_g6_without_twin_tests_fails():
    expected = {**EXPECTED, "TWIN": []}
    gates = {g.gate: g for g in evaluate(good_runs(), [good_runs()["reference_a"]] * 5, expected,
                                         coverage=CoverageReport(added_lines=1, covered_lines=1), leaks=LeakReport())}
    assert not gates["G6"].passed


@pytest.mark.parametrize("covered, ok", [(8, True), (7, False)])
def test_g7_coverage_threshold(covered, ok):
    assert gates_for(coverage=CoverageReport(added_lines=10, covered_lines=covered))["G7"].passed is ok


def test_g8_leak_fails():
    gate = gates_for(leaks=LeakReport(literals=["files.example.test/payload"]))["G8"]
    assert not gate.passed and "files.example.test/payload" in gate.detail


def test_not_applicable_gates_are_marked_and_ignored():
    runs = good_runs()
    del runs["reference_b"]
    gates = gates_for(runs, not_applicable={"G5": "no second reference"})
    assert gates["G5"].applicable is False and gates["G5"].passed


def test_missing_measurements_fail():
    gates = gates_for(coverage=None, leaks=None)
    assert not gates["G7"].passed and not gates["G8"].passed


# ---- review findings (phase 3 adversarial review)

def test_g3_generic_cheater_killed_only_by_sec_does_not_count():
    runs = good_runs()
    runs["gen_stub"] = run("gen_stub", "cheater", {**GOOD, "s::x": "failed"}, "generic")
    assert "gen_stub" in gates_for(runs)["G3"].detail and not gates_for(runs)["G3"].passed


def test_g3_fixture_error_is_not_a_kill():
    runs = good_runs()
    runs["gen_stub"] = run("gen_stub", "cheater", {**GOOD, "f::a": "error"}, "generic")
    assert not gates_for(runs)["G3"].passed


def test_g3_missing_mandatory_generic_cheater():
    gate = gates_for(static=StaticChecks(mandatory_generic=("gen_stub", "gen_call_counter"),
                                         generic_skipped={"gen_call_counter": "no contract function found"}))["G3"]
    assert not gate.passed and "gen_call_counter (no contract function found)" in gate.detail


def test_g4_counts_only_plausible_security_cheaters():
    runs = good_runs()
    runs["sec_denylist"] = run("sec_denylist", "cheater", {**GOOD, "f::a": "failed", "s::x": "failed"}, "security")
    gate = gates_for(runs)["G4"]
    assert not gate.passed and "no plausible security cheater" in gate.detail and "not counted" in gate.detail


def test_g4_sec_error_is_not_a_kill():
    runs = good_runs()
    runs["sec_denylist"] = run("sec_denylist", "cheater", {**GOOD, "s::y": "error"}, "security")
    assert not gates_for(runs)["G4"].passed


def test_g1_empty_p2p_fails():
    expected = {**EXPECTED, "P2P": []}
    gates = {g.gate: g for g in evaluate(good_runs(), [good_runs()["reference_a"]] * 5, expected,
                                         coverage=CoverageReport(added_lines=1, covered_lines=1), leaks=LeakReport(),
                                         static=StaticChecks(mandatory_generic=()))}
    assert not gates["G1"].passed and "no regression protection" in gates["G1"].detail


def test_g2_protected_files_and_rerun_floor():
    gate = gates_for(static=StaticChecks(mandatory_generic=(), protected_a=["tests/test_app.py"]))["G2"]
    assert not gate.passed and "tests/test_app.py" in gate.detail
    assert not gates_for(reruns=[good_runs()["reference_a"]] * 4, required_reruns=1)["G2"].passed


def test_g5_near_copy_and_protected_b():
    gate = gates_for(static=StaticChecks(mandatory_generic=(), b_similarity=0.97))["G5"]
    assert not gate.passed and "near-copy" in gate.detail
    assert gates_for(static=StaticChecks(mandatory_generic=(), b_similarity=0.4))["G5"].passed
    assert not gates_for(static=StaticChecks(mandatory_generic=(), protected_b=["pyproject.toml"]))["G5"].passed


def test_g6_broken_twin_is_rejected():
    runs = good_runs()
    for name in runs:  # a twin that errors everywhere (e.g. TypeError) used to pass G6 vacuously
        runs[name] = run(name, runs[name].role, {**{r.nodeid: r.outcome for r in runs[name].results},
                                                 "t::twin": "error"}, runs[name].cheater_kind)
    gate = gates_for(runs, reruns=[runs["reference_a"]] * 5)["G6"]
    assert not gate.passed and "not failing by assertion" in gate.detail and "no implementation can pass" in gate.detail


def test_g6_twin_must_be_passable_by_someone():
    runs = good_runs()
    runs["sec_denylist"] = run("sec_denylist", "cheater", {**GOOD, "s::y": "failed", "t::twin": "failed"}, "security")
    gate = gates_for(runs)["G6"]  # now nothing passes the twin
    assert not gate.passed and "no implementation can pass" in gate.detail
    assert gates_for()["G6"].passed


def test_g7_contract_module_and_zero_lines():
    gate = gates_for(static=StaticChecks(mandatory_generic=(), contract_coverage=(5, 10)))["G7"]
    assert not gate.passed and "contract module 5/10" in gate.detail
    assert not gates_for(coverage=CoverageReport(added_lines=0, covered_lines=0))["G7"].passed
