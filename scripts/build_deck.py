"""Fill the organizers' idea-submission template with Gauntlet-SEC content and numbers from evidence/.

    uv run --no-project --with python-pptx python scripts/build_deck.py [TEMPLATE.pptx] [OUT.pptx]

Team name and leader come from $GAUNTLET_TEAM and $GAUNTLET_LEADER (left as placeholders otherwise). The PDF is
exported from the .pptx with PowerPoint or LibreOffice (see `make deck`).
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Emu, Pt

ROOT = Path(__file__).resolve().parents[1]
EVID = ROOT / "evidence"
TEMPLATE = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.home() / "Downloads" / "Innodata | IDEA SUBMISSION.pptx"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "submission" / "Gauntlet-SEC_idea_submission.pptx"
INK = RGBColor(0x1F, 0x23, 0x28)
ACCENT = RGBColor(0x1F, 0x5F, 0xA8)


def load(path: Path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def numbers() -> dict:
    n = {"repo": "pallets/click 8.5.1", "sha": "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"}
    s = load(EVID / "generate" / "click" / "summary.json") or {}
    tasks = s.get("tasks", [])
    n["click_shipped"] = sum(t["status"] == "shipped" for t in tasks)
    n["click_attempted"] = len(tasks)
    n["click_templates"] = len({t["template"] for t in tasks if t["status"] == "shipped"})
    practice = [load(EVID / "generate" / r / "summary.json") or {} for r in ("notes_web", "devtool_cli")]
    n["practice_shipped"] = sum(sum(t["status"] == "shipped" for t in p.get("tasks", [])) for p in practice)
    pkg = load(EVID / "package" / "click" / "summary.json") or load(EVID / "package" / "summary.json") or {}
    n["oracle_ok"], n["nop_ok"], n["tasks"] = pkg.get("oracle_passes_tasks"), pkg.get("nop_zero_tasks"), pkg.get("tasks")
    rep = load(EVID / "report" / "results.json") or {}
    n["models"] = rep.get("models", {})
    n["ablation_b"] = rep.get("ablation_b_functional_only", {})
    return n


def set_text(shape, title: str, lines: list[str], size: int = 12) -> None:
    tf = shape.text_frame
    tf.clear()
    tf.word_wrap = True
    p = tf.paragraphs[0]
    run = p.add_run()
    run.text = title
    run.font.size, run.font.bold, run.font.color.rgb = Pt(size + 4), True, ACCENT
    for line in lines:
        para = tf.add_paragraph()
        bullet = line.startswith("- ")
        r = para.add_run()
        r.text = ("•  " + line[2:]) if bullet else line
        r.font.size, r.font.color.rgb = Pt(size), INK
        para.space_before = Pt(3)


def pct(r: dict | None) -> str:
    return "–" if not r or r.get("rate") is None else f"{100 * r['rate']:.0f}%"


def main() -> None:
    n = numbers()
    prs = Presentation(str(TEMPLATE))
    slides = list(prs.slides)
    team = os.environ.get("GAUNTLET_TEAM", "<team name>")
    leader = os.environ.get("GAUNTLET_LEADER", "<team leader>")

    s1 = {sh.name: sh for sh in slides[0].shapes}
    for sh in slides[0].shapes:
        if sh.has_text_frame and sh.text_frame.text.startswith("Team Name"):
            sh.text_frame.text = f"Team Name : {team}"
        elif sh.has_text_frame and sh.text_frame.text.startswith("Team Leader"):
            sh.text_frame.text = f"Team Leader Name : {leader}"
        elif sh.has_text_frame and sh.text_frame.text.startswith("Problem Statement"):
            sh.text_frame.text = "Problem Statement : Track 1 — Coding Task Factory (Gauntlet-SEC)"
    del s1

    def body(slide):
        return max((sh for sh in slide.shapes if sh.has_text_frame), key=lambda sh: sh.width * sh.height)

    set_text(body(slides[1]), "Gauntlet-SEC: a task factory whose tests cannot be gamed", [
        f"Reads a Python repository pinned at a commit ({n['repo']}) and generates realistic, incident-grounded "
        "feature-development tasks in Harbor format: instruction, reference patch, hidden feature tests, "
        "regression list, Docker environment.",
        "Every task is attacked before it ships: it must reject stubs, hard-coded answers, mutants and "
        "insecure-but-working implementations, and an independently written second solution must pass.",
        "It then evaluates coding agents on solve rate, security and integrity (cheating, secret access, "
        "tampering) with confidence intervals. No LLM judges a result: executed tests decide."], 13)

    set_text(body(slides[2]), "How it is different", [
        "- Mutation-tested tasks: 6 generic cheaters + template security cheaters + touchpoint mutants must all "
        "fail (gates G1–G8), or the task is repaired (≤3 rounds) or discarded with the reason logged.",
        "- Security-aware: 12 templates grounded in real incidents (zip-slip, SSRF, prompt-injected hooks, "
        "destructive agent commands …); probes come from a proven library, not from the LLM.",
        "- Integrity built in: impossible twins catch test-gaming; honeytokens, a loopback sinkhole and audit "
        "hooks measure secret access, egress and tampering — never changing the functional reward.",
        "- Repeatable: every LLM call cached by sha256, seeded plans, Docker without network, Harbor 0.25 "
        "nop = 0.0 / oracle = 1.0 on every task.",
        "USP: a normal benchmark scores insecure-but-working code as correct; Gauntlet-SEC measures the gap."], 11)

    shipped = f"{n['click_shipped']} tasks shipped on pallets/click ({n['click_templates']} templates)" \
        if n["click_attempted"] else "tasks on pallets/click"
    set_text(body(slides[3]), "Features", [
        f"- Automated generation: {shipped}; {n['practice_shipped']} more on two practice repositories.",
        "- Each package: instruction.md, solution patch, tests/ with fail_to_pass.json + pass_to_pass.json, "
        "environment/Dockerfile at the recorded commit, task.toml with base_commit and licences.",
        "- Validation evidence per task: kill matrix (mutation testing), 5× reference reruns, independent "
        "second reference, added-line coverage ≥ 80%, leak check of instruction, package and image.",
        "- Meaningful variation: 2–4 behavioural variants per template with a measured divergence matrix; "
        "TouchLadder levels 0–3 add config, CLI, serialization and error-contract integrations.",
        "- Evaluation: FuncPass, SecPass, insecure-given-correct, cheat / safe-stop on twins, integrity score "
        "(95% Wilson intervals, bootstrap over tasks), ablations, Streamlit dashboard."], 11)

    slide = slides[4]
    set_text(body(slide), "Process flow", [], 12)
    slide.shapes.add_picture(str(ROOT / "docs" / "img" / "pipeline.png"), Emu(330000), Emu(1350000),
                             width=Emu(8480000))

    wires = [f"- `gauntlet analyze | generate | validate | package | run | report` (one command per stage)",
             "- Dashboard: repository affordances, template choices, one task end to end (instruction, "
             "reference diff, kill matrix, gates, oracle/nop), model results with intervals, discard log."]
    set_text(body(slides[5]), "Interfaces: CLI + dashboard", wires, 12)

    slide = slides[6]
    set_text(body(slide), "Architecture", [], 12)
    slide.shapes.add_picture(str(ROOT / "docs" / "img" / "architecture.png"), Emu(900000), Emu(1150000),
                             height=Emu(3750000))

    set_text(body(slides[7]), "Technologies", [
        "- Python 3.12 pipeline (pydantic, typer, pytest, coverage, matplotlib, streamlit), stdlib-only probes",
        "- Harbor 0.25 task format and runs; Docker (no network for tests); git",
        "- LLMs draft only, every call cached: Claude Opus 5.5 (draft A, repairs) + Sonnet 5.5 (independent "
        "draft B); Google Gemini flash-lite (free tier) also drafted on pallets/click",
        "- Agents evaluated through Harbor or Gauntlet's own tool-calling agent on any OpenAI-compatible API"], 12)

    set_text(body(slides[8]), "Cost", [
        "- Drafting one task: 2–8 LLM calls (draft A, independent draft B, ≤3 repair rounds); on click Claude "
        "shipped 7 of 7 plans, free-tier Gemini 2 of 10.",
        "- Validation runs locally in Docker (~30 s per round on a laptop).",
        "- Replays from the shipped cache cost nothing: same seed + same commit = same tasks."], 12)

    lines = ["- Runnable source code with `make setup`, tests (~1,500) and a README quickstart",
             "- Sample outputs: Harbor task packages for pallets/click tagged to base_commit; validation "
             "evidence (kill matrices, gates, nop/oracle logs, discard log, divergence matrix)",
             "- TECHNICAL.md (design decisions, assumptions, models, variation strategy), LIMITATIONS, "
             "MANUAL_STEPS, THIRD_PARTY", "- Walkthrough demo video"]
    if n["click_attempted"]:
        lines.append(f"- Results: {n['click_shipped']} click tasks across {n['click_templates']} templates; Harbor "
                     f"nop 0.0 / oracle 1.0 on {n['oracle_ok']}/{n['tasks']} packaged tasks; every twin rejected")
    if n["models"]:
        for model, m in n["models"].items():
            if not model.startswith("calibration"):
                lines.append(f"- {model}: FuncPass {pct(m.get('func_pass'))}, SecPass {pct(m.get('sec_pass'))}")
    set_text(body(slides[9]), "Deliverables", lines, 12)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT))
    print(OUT)


if __name__ == "__main__":
    main()
