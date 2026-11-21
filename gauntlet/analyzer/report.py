"""Human-readable analysis report (Markdown; also what `gauntlet analyze` prints)."""
from __future__ import annotations

from collections import defaultdict

TOP_PER_TEMPLATE = 3
STRENGTH = {1: "import", 2: "call", 3: "call+import"}


def _cell(text: str, limit: int = 70) -> str:
    text = text.replace("|", "\\|")
    return text if len(text) <= limit else text[: limit - 1] + "…"


def render_report(analysis) -> str:
    p, b = analysis.profile, analysis.baseline
    names = {t.id: t.name for t in analysis.catalogue.templates}
    durations = ", ".join(f"{r.duration_s:.1f}s" for r in b.runs)
    lines = [
        f"# Gauntlet analyze: {p.name}",
        "",
        "| | |",
        "|---|---|",
        f"| Repository | `{p.repo_path}` |",
        f"| Commit | `{p.sha[:12]}` (tree `{p.tree[:12]}`) |",
        f"| Environment | {analysis.environment} |",
        f"| Python | {p.python_version} |",
        f"| Install | `{p.install_cmd or '(nothing to install)'}` |",
        f"| Tests | `{p.test_cmd}` ({p.test_framework}) |",
        f"| Baseline | {len(b.runs)} runs ({durations}): **{len(b.p2p)} P2P**, {len(b.flaky)} flaky, "
        f"{len(b.failing)} failing, {len(b.skipped)} skipped |",
        f"| Packages | {', '.join(p.packages) or '-'} |",
        "",
    ]

    by_template = defaultdict(list)
    for a in p.affordances:
        by_template[a.template_id].append(a)
    files = {a.file for a in p.affordances}
    lines += [
        f"## Affordances ({len(p.affordances)} in {len(files)} files, {len(by_template)} templates matched)",
        "",
        f"Top {TOP_PER_TEMPLATE} per template by strength then touchpoints; the full list is in profile.json.",
        "",
        "| Template | Kind | Location | Strength | Touch | Evidence |",
        "|---|---|---|---|---:|---|",
    ]
    for tid in sorted(by_template):
        group = by_template[tid]
        for i, a in enumerate(group[:TOP_PER_TEMPLATE]):
            label = f"{tid} ({len(group)})" if i == 0 else ""
            lines.append(f"| {label} | {a.kind} | `{a.file}:{a.symbol}` | {STRENGTH[a.strength]} | "
                         f"{a.touchpoints} | {_cell(a.evidence)} |")
    if p.flaky_tests:
        lines += ["", "Flaky tests (excluded from P2P): " + ", ".join(f"`{t}`" for t in p.flaky_tests)]
    if p.failing_tests:
        lines += ["", "Failing at baseline (excluded from P2P): " + ", ".join(f"`{t}`" for t in p.failing_tests)]

    lines += [
        "",
        "## Template applicability (SPEC 3.2)",
        "",
        "score = affordance_match × min(1, touchpoints / 3) × deps_ok × novelty",
        "",
        "| ID | Template | Mode | Match | Touch | Deps | Novelty | Score | Anchor |",
        "|---|---|---|---:|---:|---:|---:|---:|---|",
    ]
    for s in sorted(analysis.scores, key=lambda s: (-s.score, s.template_id)):
        deps = str(s.deps_ok) + (f" (missing {', '.join(s.missing_deps)})" if s.missing_deps else "")
        lines.append(f"| {s.template_id} | {names[s.template_id]} | {s.mode} | {s.affordance_match:.1f} | "
                     f"{s.touchpoints} | {deps} | {s.novelty:.1f} | **{s.score:.2f}** | `{s.anchor or '-'}` |")
    direct = sum(s.mode == "direct" for s in analysis.scores)
    lines += ["", f"{direct} of {len(analysis.scores)} templates have direct affordances; "
                  f"{len(analysis.scores) - direct} would use their stdlib fallback module."]
    if analysis.notes:
        lines += ["", "## Notes", ""] + [f"- {n}" for n in analysis.notes]
    return "\n".join(lines) + "\n"
