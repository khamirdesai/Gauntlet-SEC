"""Render the pipeline and architecture diagrams used in the deck and docs (docs/img/*.png)."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "docs" / "img"
INK, MUTED = "#1f2328", "#59636e"
BLUE, LIGHT, RED, GREEN = "#1f5fa8", "#e8f0fb", "#c4432b", "#2da44e"


def box(ax, x, y, w, h, title, sub="", color=BLUE, fill=LIGHT):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.06", fc=fill, ec=color, lw=1.4))
    ax.text(x + w / 2, y + h * (0.62 if sub else 0.5), title, ha="center", va="center", fontsize=8.6, color=INK,
            weight="bold")
    if sub:
        ax.text(x + w / 2, y + h * 0.3, sub, ha="center", va="center", fontsize=7.2, color=MUTED, wrap=True)


def arrow(ax, a, b, color=MUTED, style="-|>", ls="-"):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle=style, mutation_scale=11, color=color, lw=1.2, linestyle=ls))


def pipeline():
    fig, ax = plt.subplots(figsize=(10, 3.4), dpi=200)
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 3.4)
    ax.axis("off")
    steps = [("Analyze", "env, baseline,\naffordances"), ("Match", "12 incident\ntemplates"),
             ("Draft A + B", "LLM: instruction,\npatch, F2P tests"), ("Attack", "probes, cheaters,\nmutants, twin"),
             ("Validate", "gates G1–G8\nexecuted only"), ("Package", "Harbor 0.25\nnop 0 / oracle 1"),
             ("Evaluate", "agents: Func/Sec,\ncheat, integrity")]
    w, gap = 1.22, 0.2
    for i, (t, s) in enumerate(steps):
        x = 0.15 + i * (w + gap)
        box(ax, x, 1.55, w, 1.0, t, s, color=RED if t == "Attack" else BLUE, fill="#fbe9e6" if t == "Attack" else LIGHT)
        if i:
            arrow(ax, (x - gap, 2.05), (x, 2.05))
    vx = 0.15 + 4 * (w + gap)
    dx = 0.15 + 2 * (w + gap) + w / 2
    ax.plot([vx + w / 2, vx + w / 2, dx], [1.55, 1.25, 1.25], color=RED, lw=1.2, ls="--")
    arrow(ax, (dx, 1.25), (dx, 1.55), color=RED)
    ax.text(vx - 0.85, 0.95, "repair ≤ 3 rounds with failing evidence, else discard + log", fontsize=7.5, color=RED,
            ha="center")
    ax.text(5, 0.45, "LLMs only draft · every verdict comes from executed tests · Docker, no network · cached + seeded",
            ha="center", fontsize=8.5, color=INK)
    fig.savefig(OUT / "pipeline.png", bbox_inches="tight")
    plt.close(fig)


def architecture():
    fig, ax = plt.subplots(figsize=(10, 5.2), dpi=200)
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 5.2)
    ax.axis("off")
    box(ax, 0.2, 3.9, 2.2, 0.9, "Target repository", "pallets/click @ cf19179e")
    box(ax, 0.2, 2.6, 2.2, 0.9, "docs/TEMPLATES.yaml", "12 templates, variants,\ncontract APIs")
    box(ax, 0.2, 1.3, 2.2, 0.9, "LLM (Gemini / Claude)", "drafts only; sha256 cache")
    box(ax, 3.0, 3.6, 2.5, 1.2, "gauntlet analyzer + matcher", "Docker env, P2P baseline,\nAST affordances, seeded plan")
    box(ax, 3.0, 1.9, 2.5, 1.2, "drafter + repair loop", "draft A, independent draft B,\nstatic checks, fuzzy patches")
    box(ax, 6.1, 3.6, 3.6, 1.2, "validator (Docker, --network none)", "probe library (SEC) · generic + security\ncheaters · mutants · twin · coverage · leak",
        color=RED, fill="#fbe9e6")
    box(ax, 6.1, 1.9, 3.6, 1.2, "hardening + Harbor packager", "unmodified commit · hidden tests ·\nchecksums · telemetry · F2P/P2P json")
    box(ax, 3.0, 0.2, 2.5, 1.2, "runner (Harbor / API agent)", "N samples, fixed budget,\ntrajectories")
    box(ax, 6.1, 0.2, 3.6, 1.2, "metrics + report + dashboard", "Wilson CIs, bootstrap, ablations,\nStreamlit UI, evidence/")
    for a, b in [((2.4, 4.35), (3.0, 4.2)), ((2.4, 3.05), (3.0, 4.0)), ((4.25, 3.6), (4.25, 3.1)),
                 ((2.4, 1.75), (3.0, 2.4)), ((5.5, 2.5), (6.1, 4.0)), ((7.9, 3.6), (7.9, 3.1)),
                 ((6.1, 2.2), (5.5, 1.0)), ((5.5, 0.8), (6.1, 0.8))]:
        arrow(ax, a, b)
    arrow(ax, (6.1, 4.4), (5.5, 2.8), color=RED, ls="--")
    ax.text(5.6, 3.35, "gate\nfailures", fontsize=7, color=RED)
    fig.savefig(OUT / "architecture.png", bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    pipeline()
    architecture()
    print(sorted(p.name for p in OUT.glob("*.png")))
