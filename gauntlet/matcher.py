"""Template applicability scoring (SPEC 3.2). Diverse selection: `select`.

    applicability = affordance_match * min(1, touchpoints / 3) * deps_ok * novelty

- affordance_match: 1.0 when the template's signals match the repository with a call/definition
  (direct), 0.8 when only an import matched (D19: weaker evidence), 0.6 when only the template's
  stdlib fallback module can be used, 0 when neither applies (no package to put it in).
- touchpoints: of the strongest direct affordance, at least 1 (its own module is a touchpoint even when
  nothing else imports it); a fallback module is wired into one touchpoint.
- deps_ok: 1 when every third-party module behind the matched import signals is importable in the
  repository's environment (no new dependencies); the stdlib fallback always has deps_ok = 1.
- novelty: 1 - 0.3 * (tasks already selected from the same template), floored at 0.

Both the direct and the fallback path are scored and the better one is reported.
"""
from __future__ import annotations

import sys

from gauntlet.models import Anchor, RepoProfile, TaskPlan, Template, TemplateScore

DIRECT_MATCH = 1.0
IMPORT_ONLY_MATCH = 0.8
FALLBACK_MATCH = 0.6
FALLBACK_TOUCHPOINTS = 1


def _novelty(selected_from_template: int) -> float:
    return max(0.0, round(1.0 - 0.3 * selected_from_template, 4))


def _missing_deps(template: Template, profile: RepoProfile) -> list[str]:
    """Modules behind this template's import signals that the repo imports but its environment lacks."""
    signalled = {sig.split(".")[0] for sig in template.signals.imports} & set(profile.imported_modules)
    available = set(profile.available_modules) | set(profile.packages) | set(sys.stdlib_module_names)
    return sorted(signalled - available)


def explain(template: Template, profile: RepoProfile, selected_from_template: int = 0) -> TemplateScore:
    novelty = _novelty(selected_from_template)
    affordances = [a for a in profile.affordances if a.template_id == template.id]
    candidates: list[TemplateScore] = []
    if affordances:
        best = affordances[0]  # analyzer orders by strength, density, then touchpoints
        touch = max(1, best.touchpoints)  # the anchor's own touchpoints, so score and anchor agree
        match = DIRECT_MATCH if best.strength >= 2 else IMPORT_ONLY_MATCH
        missing = _missing_deps(template, profile)
        deps_ok = 0 if missing else 1
        candidates.append(TemplateScore(
            template_id=template.id, mode="direct", affordance_match=match, touchpoints=touch, deps_ok=deps_ok,
            novelty=novelty, score=round(match * min(1.0, touch / 3) * deps_ok * novelty, 4),
            anchor=f"{best.file}:{best.symbol}", missing_deps=missing))
    if profile.packages:
        candidates.append(TemplateScore(
            template_id=template.id, mode="fallback", affordance_match=FALLBACK_MATCH,
            touchpoints=FALLBACK_TOUCHPOINTS, deps_ok=1, novelty=novelty,
            score=round(FALLBACK_MATCH * min(1.0, FALLBACK_TOUCHPOINTS / 3) * novelty, 4),
            anchor=f"new module in {profile.packages[0]}"))
    if not candidates:
        return TemplateScore(template_id=template.id, mode="none", affordance_match=0.0, touchpoints=0,
                             deps_ok=1, novelty=novelty, score=0.0)
    return max(candidates, key=lambda c: (c.score, c.mode == "direct"))


def score(template: Template, profile: RepoProfile, selected_from_template: int = 0) -> float:
    return explain(template, profile, selected_from_template).score


# --------------------------------------------------------------------------------------------
# Diverse selection (SPEC 3.2): round-robin by template, then variants
# --------------------------------------------------------------------------------------------

def _rng(seed: int, *parts: object):
    import hashlib
    import random

    digest = hashlib.sha256(":".join(str(p) for p in (seed, *parts)).encode()).hexdigest()
    return random.Random(int(digest[:16], 16))


def plan_seed(seed: int, template_id: str, variant_id: str) -> int:
    return _rng(seed, template_id, variant_id).randrange(1, 2**31)


def _anchors(template: Template, profile: RepoProfile) -> list[tuple[str, str, int]]:
    """Distinct (file, symbol, touchpoints) anchors for a template, strongest first; one per file."""
    seen, out = set(), []
    for a in profile.affordances:
        if a.template_id == template.id and a.file not in seen:
            seen.add(a.file)
            out.append((a.file, a.symbol, a.touchpoints))
    return out


LEVELS = (0, 1, 2, 3)  # TouchLadder (D52): feature only, + config flag, + interface exposure, + round-trip/errors


def touchpoint_ladder(seed: int, count: int) -> list[int]:
    """Touchpoint levels for `count` plans: every level appears once per block of four, in a seeded order."""
    out: list[int] = []
    block = 0
    while len(out) < count:
        order = list(LEVELS)
        _rng(seed, "ladder", block).shuffle(order)
        out += order
        block += 1
    return out[:count]


def missing_requirements(template: Template, variant_id: str, profile: RepoProfile) -> list[str]:
    """Third-party modules a variant needs that the repository's environment lacks."""
    needed = template.contract.variant_requires.get(variant_id, []) if template.contract else []
    available = set(profile.available_modules) | set(profile.packages)
    return [m for m in needed if m not in available]


def select(profile: RepoProfile, catalogue, n: int, seed: int, eligible: set[str] | None = None,
           ) -> tuple[list[TaskPlan], list[str]]:
    """Pick up to n task plans: each round takes one new variant from every applicable template, templates
    ordered by applicability (with novelty), variants in a seeded order. Returns (plans, notes); the notes
    say which templates were left out and why (no silent caps)."""
    notes: list[str] = []
    templates = []
    for t in catalogue.templates:
        if eligible is not None and t.id not in eligible:
            notes.append(f"{t.id}: no probe library, not generated")
            continue
        s = explain(t, profile)
        if s.score <= 0:
            notes.append(f"{t.id}: not applicable ({s.mode})")
            continue
        order = [v.id for v in t.variants]
        _rng(seed, t.id, "variants").shuffle(order)
        for v in list(order):
            missing = missing_requirements(t, v, profile)
            if missing:
                order.remove(v)
                notes.append(f"{t.id} variant {v}: needs {', '.join(missing)}, not installed in the repository")
        if order:
            templates.append((t, order))
    plans: list[TaskPlan] = []
    counts: dict[str, int] = {}
    for round_index in range(max((len(o) for _, o in templates), default=0)):
        ranked = sorted(((explain(t, profile, counts.get(t.id, 0)), t, o) for t, o in templates
                         if round_index < len(o)), key=lambda x: (-x[0].score, x[1].id))
        for s, t, order in ranked:
            if len(plans) >= n:
                break
            variant = order[round_index]
            anchors = _anchors(t, profile)
            fallback = s.mode != "direct" or not anchors
            if fallback:
                file, symbol, touch = (f"{profile.packages[0]}/<new module>", "<module>", 1)
            else:
                file, symbol, touch = anchors[round_index % len(anchors)]
            plans.append(TaskPlan(template_id=t.id, variant_id=variant, anchor=Anchor(file=file, symbol=symbol),
                                  touchpoint_level=0, seed=plan_seed(seed, t.id, variant), score=s.score,
                                  fallback=fallback))
            counts[t.id] = counts.get(t.id, 0) + 1
    ladder = touchpoint_ladder(seed, len(plans))
    plans = [plan.model_copy(update={"touchpoint_level": level}) for plan, level in zip(plans, ladder)]
    total = sum(len(o) for _, o in templates)
    if n > total:
        notes.append(f"asked for {n} tasks but only {total} template variants are applicable")
    return plans, notes
