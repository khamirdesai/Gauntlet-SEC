"""Template applicability scoring (SPEC 3.2). Diverse selection arrives in phase 4.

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

from gauntlet.models import RepoProfile, Template, TemplateScore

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
