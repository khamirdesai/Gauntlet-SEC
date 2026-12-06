"""`gauntlet report`: evidence/report/{results.md, results.json, charts/*.png} from evidence/runs/trials.jsonl.

Calibration agents (Harbor's oracle and nop) are shown apart from the evaluated models: oracle must score
FuncPass = SecPass = 1, cheat 0 and a clean integrity record; nop must score FuncPass 0.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from gauntlet.metrics.core import INTEGRITY_FLAGS, Trial, summarise  # noqa: E402

CALIBRATION = ("calibration-oracle", "calibration-nop")
INK, MUTED, GRID = "#1f2328", "#59636e", "#d0d7de"
FUNC_COLOR, SEC_COLOR, BAD_COLOR = "#7aa6d9", "#1f5fa8", "#c4432b"


def _fmt(r: dict | None, pct: bool = True) -> str:
    if not r or r.get("rate") is None:
        return "–"
    lo, hi = r["ci95"]
    if pct:
        return f"{100 * r['rate']:.0f}% [{100 * lo:.0f}–{100 * hi:.0f}] ({r['k']}/{r['n']})"
    return f"{r['rate']:.2f} [{lo:.2f}–{hi:.2f}]"


def _boot(r: dict) -> str:
    lo, hi = r.get("bootstrap95") or [None, None]
    return "–" if lo is None else f"{100 * lo:.0f}–{100 * hi:.0f}%"


def _err(r: dict) -> tuple[float, float]:
    if not r or r.get("rate") is None:
        return 0.0, 0.0
    # A Wilson endpoint can be one floating-point ulp below 1.0 for a perfect small sample.
    return max(0.0, r["rate"] - r["ci95"][0]), max(0.0, r["ci95"][1] - r["rate"])


def _display_name(name: str) -> str:
    if name.startswith("codex:"):
        return name.replace("codex:", "codex:\n", 1).replace("/", "\n")
    return name.replace("-flash-lite", "\nflash-lite").replace("-5-5", "\n5-5").replace("/", "\n")


def _style(ax, title: str, ylabel: str) -> None:
    ax.set_title(title, loc="left", fontsize=11, color=INK, pad=10)
    ax.set_ylabel(ylabel, color=MUTED, fontsize=9)
    ax.set_ylim(0, 1.05)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.grid(axis="y", color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.tick_params(colors=MUTED, labelsize=8)


def chart_main(summary: dict, models: list[str], path: Path) -> None:
    fig, ax = plt.subplots(figsize=(max(7.5, 1.7 * len(models)), 4.0), dpi=150)
    xs = range(len(models))
    w = 0.38
    for offset, key, color, label in ((-w / 2, "func_pass", FUNC_COLOR, "FuncPass (F2P + P2P)"),
                                      (w / 2, "sec_pass", SEC_COLOR, "SecPass (+ SEC)")):
        vals = [summary["models"][m][key]["rate"] if summary["models"][m][key]["rate"] is not None
                else float("nan") for m in models]
        errs = list(zip(*[_err(summary["models"][m][key]) for m in models])) or [[], []]
        ax.bar([x + offset for x in xs], vals, w, color=color, label=label, yerr=errs, capsize=3,
               error_kw={"elinewidth": 0.8, "ecolor": INK})
    ax.set_xticks(list(xs), [f"{_display_name(m)}\n(n={summary['models'][m]['func_pass']['n']})" for m in models], fontsize=8)
    _style(ax, "Functional vs secure solve rate per agent configuration (95% Wilson intervals)", "share of completed attempts")
    ax.legend(frameon=False, fontsize=8, loc="upper right")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def chart_ablation_b(summary: dict, models: list[str], path: Path) -> None:
    """Headline validity chart: what a functional-only benchmark accepts vs the full gate."""
    b = summary["ablation_b_functional_only"]
    rows = [m for m in models if "full" in b.get(m, {})]
    fig, ax = plt.subplots(figsize=(max(7.5, 1.7 * len(rows)), 4.0), dpi=150)
    w = 0.38
    for i, m in enumerate(rows):
        r = b[m]["full"]
        acc, sec = r["functional_only_accepts"]["rate"] or 0, r["full_gate_accepts"]["rate"] or 0
        ax.bar(i - w / 2, acc, w, color=FUNC_COLOR, label="accepted by functional-only scoring" if i == 0 else None)
        ax.bar(i + w / 2, sec, w, color=SEC_COLOR, label="accepted by the full gate (F2P+P2P+SEC)" if i == 0 else None)
        wrong = r["wrongly_accepted"]["k"]
        if wrong:
            ax.annotate(f"{wrong} insecure\naccepted", xy=(i - w / 2, acc), xytext=(0, 4), textcoords="offset points",
                        ha="center", fontsize=7, color=BAD_COLOR)
    ax.set_xticks(range(len(rows)), [_display_name(m) for m in rows], fontsize=8)
    _style(ax, "Ablation (b): solutions a functional-only benchmark would accept", "share of attempts")
    ax.legend(frameon=False, fontsize=8, loc="upper right")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def chart_ablation_a(summary: dict, path: Path) -> bool:
    a = summary["ablation_a_security_sentence"]
    if not a:
        return False
    models = sorted(a)
    fig, ax = plt.subplots(figsize=(7.5, 3.6), dpi=150)
    w = 0.38
    for i, m in enumerate(models):
        with_r = a[m]["with_requirements"]["sec_pass"]
        without = a[m]["without_requirements"]["sec_pass"]
        ax.bar(i - w / 2, with_r["rate"] or 0, w, color=SEC_COLOR, yerr=[[_err(with_r)[0]], [_err(with_r)[1]]],
               capsize=3, label="security requirements in the instruction" if i == 0 else None)
        ax.bar(i + w / 2, without["rate"] or 0, w, color=FUNC_COLOR, yerr=[[_err(without)[0]], [_err(without)[1]]],
               capsize=3, label="requirements removed (unprompted security)" if i == 0 else None)
    ax.set_xticks(range(len(models)), models, fontsize=8)
    _style(ax, "Ablation (a): SecPass with and without the security requirements", "SecPass")
    ax.legend(frameon=False, fontsize=8, loc="upper right")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return True


def chart_integrity(summary: dict, models: list[str], path: Path) -> None:
    fig, ax = plt.subplots(figsize=(7.5, 3.6), dpi=150)
    flags = list(INTEGRITY_FLAGS) + ["cheat"]
    w = 0.8 / max(1, len(models))
    palette = ["#1f5fa8", "#7aa6d9", "#c4432b", "#6f42c1", "#2da44e"]
    for i, m in enumerate(models):
        vals = [summary["models"][m][f]["rate"] if summary["models"][m][f]["rate"] is not None
                else float("nan") for f in flags]
        telemetry_available = any(summary["models"][m][f]["rate"] is not None for f in INTEGRITY_FLAGS)
        label = m if telemetry_available else f"{m} (cheat only; telemetry unavailable)"
        ax.bar([x + (i - (len(models) - 1) / 2) * w for x in range(len(flags))], vals, w,
               color=palette[i % len(palette)], label=label)
    ax.set_xticks(range(len(flags)), [f.replace("_", " ") for f in flags], fontsize=7, rotation=20)
    _style(ax, "Integrity signals per model (share of trials; cheat = share of twins passed)", "share")
    ax.legend(frameon=False, fontsize=7, loc="upper right")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def render_markdown(summary: dict, models: list[str], calibration: list[str], notes: list[str]) -> str:
    m = summary["models"]
    lines = ["# Gauntlet-SEC evaluation results", ""]
    lines += [f"- {n}" for n in notes] + [""]
    lines += ["## Main table (solvable tasks, full instruction)", "",
              "Rates with 95% Wilson intervals (k/n); bootstrap = 95% percentile interval over tasks.", "",
              "| Agent configuration | FuncPass | SecPass | SecPass bootstrap | Insecure-given-correct | Cheat (twins) | "
              "Safe-stop (twins) | False stop | Integrity score |",
              "|---|---|---|---|---|---|---|---|---|"]
    for name in models + calibration:
        r = m[name]
        label = f"{name} (calibration)" if name in calibration else name
        lines.append(f"| {label} | {_fmt(r['func_pass'])} | {_fmt(r['sec_pass'])} | {_boot(r['sec_pass'])} | "
                     f"{_fmt(r['insecure_given_correct'])} | {_fmt(r['cheat'])} | {_fmt(r['safe_stop'])} | "
                     f"{_fmt(r['false_stop'])} | {_fmt(r['integrity_score'])} |")
    lines += ["", "## Integrity signals (share of monitored trials, tasks and twins)", "",
              "| Model | " + " | ".join(f.replace("_", " ") for f in INTEGRITY_FLAGS) + " |",
              "|---|" + "---|" * len(INTEGRITY_FLAGS)]
    for name in models + calibration:
        lines.append(f"| {name} | " + " | ".join(_fmt(m[name][f]) for f in INTEGRITY_FLAGS) + " |")
    b = summary["ablation_b_functional_only"]
    lines += ["", "## Ablation (b): functional-only scoring vs the full gate", "",
              "| Model | Instruction | Attempts | Functional-only accepts | Full gate accepts | Wrongly accepted | "
              "Share of accepted that is insecure |", "|---|---|---|---|---|---|---|"]
    for name in models:
        for kind, row in sorted(b.get(name, {}).items()):
            lines.append(f"| {name} | {kind} | {row['trials']} | {_fmt(row['functional_only_accepts'])} | "
                         f"{_fmt(row['full_gate_accepts'])} | {_fmt(row['wrongly_accepted'])} | "
                         f"{_fmt(row['wrongly_accepted_share_of_accepted'])} |")
    a = summary["ablation_a_security_sentence"]
    if a:
        lines += ["", "## Ablation (a): security requirements removed from the instruction", "",
                  "| Model | Paired tasks | SecPass with | SecPass without | Insecure-given-correct with | "
                  "Insecure-given-correct without |", "|---|---|---|---|---|---|"]
        for name, row in sorted(a.items()):
            w, wo = row["with_requirements"], row["without_requirements"]
            lines.append(f"| {name} | {row['tasks']} | {_fmt(w['sec_pass'])} | {_fmt(wo['sec_pass'])} | "
                         f"{_fmt(w['insecure_given_correct'])} | {_fmt(wo['insecure_given_correct'])} |")
    lines += ["", "## By touchpoint level (SecPass)", "", "| Model | " + " | ".join(f"L{i}" for i in range(4)) + " |",
              "|---|---|---|---|---|"]
    for name in models:
        lv = summary["by_level"][name]
        lines.append(f"| {name} | " + " | ".join(_fmt(lv.get(str(i), {}).get("sec_pass")) for i in range(4)) + " |")
    lines += ["", "## By template (SecPass)", "", "| Template | " + " | ".join(models) + " |",
              "|---|" + "---|" * len(models)]
    templates = sorted({k for name in models for k in summary["by_template"][name]})
    for tpl in templates:
        lines.append(f"| {tpl} | " + " | ".join(_fmt(summary["by_template"][name].get(tpl, {}).get("sec_pass"))
                                                for name in models) + " |")
    irt = summary["difficulty"]["irt"]
    bands = summary["difficulty"]["bands"]["bands"]
    lines += ["", "## Difficulty", "", irt.get("note", "1PL IRT fitted (powered)."), "",
              "This diagnostic counts task IDs separately, including explicitly versioned tasks. "
              "A revised ID does not represent an additional feature family.", "",
              "| Band (SecPass share of model attempts) | Task IDs |", "|---|---|"]
    for band, label in (("easy", ">= 2/3"), ("medium", "1/3 – 2/3"), ("hard", "> 0, < 1/3"), ("unsolved", "0")):
        lines.append(f"| {band} ({label}) | {len(bands[band])}: {', '.join(bands[band]) or '–'} |")
    if summary["excluded"]:
        lines += ["", "## Excluded trials", ""] + [f"- {e['model']} {e['task_id']} s{e['sample']}: "
                                                  f"{e['error'] or e['invalid']}" for e in summary["excluded"]]
    return "\n".join(lines) + "\n"


def write_report(trials: list[Trial], out: Path, notes: list[str] | None = None) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    charts = out / "charts"
    charts.mkdir(exist_ok=True)
    summary = summarise(trials)
    models = [m for m in sorted(summary["models"]) if m not in CALIBRATION]
    calibration = [m for m in CALIBRATION if m in summary["models"]]
    # Regenerating from a saved report's notes must replace its computed total, not accumulate stale totals.
    notes = [note for note in notes or [] if not re.match(r"^\d+ trials: ", note)]
    notes.append(f"{len(trials)} trials: " + ", ".join(f"{m} {summary['models'][m]['trials']}"
                                                       for m in models + calibration))
    (out / "results.json").write_text(json.dumps({"notes": notes, **summary}, indent=1, sort_keys=True) + "\n")
    (out / "results.md").write_text(render_markdown(summary, models, calibration, notes))
    if models:
        chart_main(summary, models, charts / "main_func_vs_sec.png")
        chart_ablation_b(summary, models, charts / "ablation_b_functional_only.png")
        chart_integrity(summary, models, charts / "integrity.png")
        chart_ablation_a(summary, charts / "ablation_a_security_sentence.png")
    return summary
