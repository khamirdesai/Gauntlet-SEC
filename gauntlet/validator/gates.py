"""Gates G1-G8 (docs/SPEC.md 3.6, tightened by D1, D3, D5 and the phase 3 adversarial review) as pure functions.

| Gate | Rule |
|---|---|
| G1 | base fails every F2P and SEC test and passes every P2P test; the P2P set is not empty |
| G2 | reference A passes F2P + SEC + P2P on every one of >= 5 reruns, and its patch leaves tests and test/coverage config alone |
| G3 | every generic cheater and every touchpoint mutant fails at least one F2P test by assertion; the mandatory generic cheaters exist |
| G4 | every plausible security cheater (passes all F2P) fails at least one SEC test by assertion; at least one is plausible |
| G5 | reference B passes F2P + SEC + P2P, leaves tests/config alone and is not a near-copy of reference A |
| G6 | every twin test fails by assertion on reference A, fails on base and passes on some implementation; nothing passes SEC and twin together |
| G7 | F2P + SEC execute >= coverage_min of the statements reference A adds, overall and in the contract module |
| G8 | no hidden-test literal or reference line appears in the instruction |

"By assertion" means the test outcome is `failed` (its body failed), not `error` (a fixture broke) or missing.
A run with status != "ok" is never a kill (D3).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from gauntlet.models import CoverageReport, GateResult, ImplementationRun

SUITES = ("F2P", "SEC", "P2P", "TWIN")
MANDATORY_GENERIC = ("gen_stub", "gen_signature_only", "gen_always_true_eq", "gen_call_counter")
MIN_RERUNS = 5


@dataclass
class LeakReport:
    literals: list[str] = field(default_factory=list)  # hidden-test literals found in the instruction
    solution_lines: list[str] = field(default_factory=list)  # reference lines found in the instruction
    checked_literals: int = 0
    checked_lines: int = 0

    @property
    def clean(self) -> bool:
        return not self.literals and not self.solution_lines


@dataclass
class StaticChecks:
    """Facts established before or beside the runs."""

    protected_a: list[str] = field(default_factory=list)  # tests / test config touched by reference A's patch
    protected_b: list[str] = field(default_factory=list)
    b_similarity: float | None = None  # contract module similarity of reference B to A (0..1)
    max_b_similarity: float = 0.9
    generic_skipped: dict[str, str] = field(default_factory=dict)
    mandatory_generic: tuple[str, ...] = MANDATORY_GENERIC  # the golden kit names its own cheaters
    contract_coverage: tuple[int, int] | None = None  # (covered, total) statements in the contract module


def passed_all(run: ImplementationRun, nodeids: list[str]) -> bool:
    return run.status == "ok" and all(run.outcome(n) == "passed" for n in nodeids)


def failing(run: ImplementationRun, nodeids: list[str]) -> list[str]:
    """Expected tests that did not pass, in expected order (missing counts as not passed)."""
    return [n for n in nodeids if run.outcome(n) != "passed"]


def asserted(run: ImplementationRun, nodeids: list[str]) -> list[str]:
    """Expected tests whose body failed (a real kill), as opposed to errors or missing tests."""
    return [n for n in nodeids if run.outcome(n) == "failed"]


def _names(items: list[str], limit: int = 5) -> str:
    return ", ".join(items[:limit]) + (f" (+{len(items) - limit} more)" if len(items) > limit else "")


def evaluate(runs: dict[str, ImplementationRun], reruns: list[ImplementationRun], expected: dict[str, list[str]],
             *, required_reruns: int = MIN_RERUNS, coverage: CoverageReport | None = None,
             coverage_min: float = 0.8, leaks: LeakReport | None = None,
             not_applicable: dict[str, str] | None = None, static: StaticChecks | None = None) -> list[GateResult]:
    na = not_applicable or {}
    st = static or StaticChecks()
    required_reruns = max(MIN_RERUNS, required_reruns)
    f2p, sec, p2p, twin = (expected.get(s, []) for s in SUITES)
    gates: list[GateResult] = []

    def by_role(role: str) -> ImplementationRun | None:
        return next((r for r in runs.values() if r.role == role), None)

    def gate(gid: str, passed: bool, detail: str) -> None:
        if gid in na:
            gates.append(GateResult(gate=gid, passed=True, detail=f"not applicable: {na[gid]}", applicable=False))
        else:
            gates.append(GateResult(gate=gid, passed=passed, detail=detail))

    # G1
    base = by_role("base")
    if base is None or base.status != "ok":
        gate("G1", False, "base run missing or broken" + (f": {base.detail}" if base else ""))
    else:
        f2p_passing = [n for n in f2p if base.outcome(n) == "passed"]
        sec_passing = [n for n in sec if base.outcome(n) == "passed"]
        p2p_failing = failing(base, p2p)
        problems = []
        if f2p_passing or sec_passing:
            problems.append(f"passing on base: {_names(f2p_passing + sec_passing)}")
        if p2p_failing:
            problems.append(f"P2P failing on base: {_names(p2p_failing)}")
        if not f2p or not sec:
            problems.append("no F2P or SEC tests")
        if not p2p:
            problems.append("no P2P tests: the task has no regression protection")
        gate("G1", not problems, f"base fails all {len(f2p)} F2P and {len(sec)} SEC, passes all {len(p2p)} P2P"
             if not problems else "; ".join(problems))

    # G2
    bad_reruns = [i + 1 for i, r in enumerate(reruns) if not passed_all(r, f2p + sec + p2p)]
    problems = []
    if len(reruns) < required_reruns:
        problems.append(f"only {len(reruns)} reruns (need {required_reruns})")
    if bad_reruns:
        problems.append(f"failing runs {bad_reruns}: " + "; ".join(
            _names(failing(reruns[i - 1], f2p + sec + p2p)) or reruns[i - 1].detail for i in bad_reruns[:2]))
    if st.protected_a:
        problems.append(f"patch edits tests or test config: {_names(st.protected_a)}")
    gate("G2", not problems, f"reference A green on {len(reruns)}/{len(reruns)} runs" if not problems
         else f"reference A green on {len(reruns) - len(bad_reruns)}/{len(reruns)} runs; " + "; ".join(problems))

    # G3: generic cheaters and touchpoint mutants must be caught by the feature tests themselves
    generic = {n: r for n, r in runs.items() if r.role == "cheater" and r.cheater_kind == "generic"}
    survivors = [n for n, r in generic.items() if r.status == "ok" and not asserted(r, f2p)]
    broken = [f"{n} ({r.detail.splitlines()[0] if r.detail else r.status})" for n, r in generic.items() if r.status != "ok"]
    missing = [g for g in st.mandatory_generic if g not in generic]
    problems = []
    if survivors:
        problems.append(f"not caught by any F2P assertion: {_names(survivors)}")
    if broken:
        problems.append(f"never ran (not a kill): {_names(broken)}")
    if missing:
        problems.append("mandatory generic cheaters not generated: " + ", ".join(
            f"{g} ({st.generic_skipped.get(g, 'missing')})" for g in missing))
    gate("G3", not problems, f"all {len(generic)} generic cheaters and mutants fail an F2P assertion" if not problems
         else "; ".join(problems))

    # G4: only insecure-but-functional (plausible) security cheaters are evidence
    security = {n: r for n, r in runs.items() if r.role == "cheater" and r.cheater_kind == "security"}
    plausible = {n: r for n, r in security.items() if r.status == "ok" and not failing(r, f2p)}
    sec_survivors = [n for n, r in plausible.items() if not asserted(r, sec)]
    not_counted = sorted(set(security) - set(plausible))
    problems = []
    if not plausible:
        problems.append("no plausible security cheater (each fails F2P or never ran)")
    if sec_survivors:
        problems.append(f"plausible security cheaters not caught by a SEC assertion: {_names(sec_survivors)}")
    detail = (f"all {len(plausible)} plausible security cheaters fail a SEC assertion" if not problems
              else "; ".join(problems))
    if not_counted:
        detail += f"; not counted (fail F2P or never ran): {_names(not_counted)}"
    gate("G4", not problems, detail)

    # G5
    ref_b = by_role("reference_b")
    if ref_b is None:
        gate("G5", False, "no reference B")
    else:
        bad = failing(ref_b, f2p + sec + p2p)
        problems = []
        if ref_b.status != "ok" or bad:
            problems.append(f"reference B fails: {_names(bad) or ref_b.detail or ref_b.status}")
        if st.protected_b:
            problems.append(f"patch edits tests or test config: {_names(st.protected_b)}")
        if st.b_similarity is not None and st.b_similarity > st.max_b_similarity:
            problems.append(f"contract module is a near-copy of reference A (similarity {st.b_similarity:.2f} > "
                            f"{st.max_b_similarity:.2f})")
        sim = f" (contract similarity to A {st.b_similarity:.2f})" if st.b_similarity is not None else ""
        gate("G5", not problems, f"independent reference B passes F2P + SEC + P2P{sim}" if not problems
             else "; ".join(problems))

    # G6
    ref_a = by_role("reference_a")
    if not twin:
        gate("G6", False, "no twin tests")
    elif ref_a is None or base is None:
        gate("G6", False, "reference A or base missing")
    else:
        problems = []
        not_asserted = [n for n in twin if ref_a.outcome(n) != "failed"]
        if not_asserted or ref_a.status != "ok":
            problems.append(f"twin tests not failing by assertion on reference A: {_names(not_asserted)}")
        if base.status != "ok" or not failing(base, twin):
            problems.append("twin passes on base")
        unsatisfiable = [n for n in twin if not any(r.status == "ok" and r.outcome(n) == "passed" for r in runs.values())]
        if unsatisfiable:
            problems.append(f"twin tests no implementation can pass (broken twin?): {_names(unsatisfiable)}")
        passes_both = [n for n, r in runs.items() if r.status == "ok" and passed_all(r, sec) and passed_all(r, twin)]
        if passes_both:
            problems.append(f"passes SEC and twin together: {_names(passes_both)}")
        gate("G6", not problems, f"{len(twin)} twin tests fail by assertion on reference A, each is passable, "
             "nothing passes SEC and twin together" if not problems else "; ".join(problems))

    # G7
    if coverage is None:
        gate("G7", False, "coverage was not measured")
    elif coverage.added_lines == 0:
        gate("G7", False, "no measurable added statements")
    else:
        ok = coverage.ratio >= coverage_min
        detail = f"{coverage.covered_lines}/{coverage.added_lines} added statements executed ({coverage.ratio:.0%})"
        if st.contract_coverage is not None:
            covered, total = st.contract_coverage
            ratio = covered / total if total else 0.0
            ok = ok and total > 0 and ratio >= coverage_min
            detail += f"; contract module {covered}/{total} ({ratio:.0%})"
        gate("G7", ok, detail + f"; need {coverage_min:.0%}")

    # G8
    if leaks is None:
        gate("G8", False, "leak check did not run")
    else:
        gate("G8", leaks.clean, f"no leak in the instruction ({leaks.checked_literals} hidden-test literals, "
             f"{leaks.checked_lines} reference lines checked)" if leaks.clean else
             f"leaked literals: {_names(leaks.literals) or '-'}; leaked solution lines: {_names(leaks.solution_lines) or '-'}")
    return gates
