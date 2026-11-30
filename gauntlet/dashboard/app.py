"""Gauntlet-SEC dashboard. Run: streamlit run gauntlet/dashboard/app.py (or `make dashboard`).

Reads only files the pipeline already wrote (evidence/, tasks_out/); it computes nothing that decides a result.
"""
from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE, TASKS = ROOT / "evidence", ROOT / "tasks_out"

st.set_page_config(page_title="Gauntlet-SEC", layout="wide")


def load_json(path: Path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def read(path: Path) -> str:
    try:
        return path.read_text()
    except OSError:
        return ""


def generate_summaries() -> dict[str, dict]:
    return {p.parent.name: load_json(p) for p in sorted((EVIDENCE / "generate").glob("*/summary.json"))}


st.sidebar.title("Gauntlet-SEC")
st.sidebar.caption("Incident-grounded feature tasks whose tests reject shortcut and insecure-but-functional code.")
page = st.sidebar.radio("View", ["Overview", "Repository analysis", "Task explorer", "Packaging and oracle",
                                 "Model results", "Variation", "Discard log"])
summaries = generate_summaries()

if page == "Overview":
    st.title("Pipeline overview")
    st.markdown("**analyze → match → draft (A and B) → probes → cheaters → validate (G1–G8) → repair → harden → "
                "package (Harbor) → evaluate**. Pass/fail is always decided by executed tests; LLMs only draft.")
    cols = st.columns(4)
    shipped = sum(sum(t["status"] == "shipped" for t in s["tasks"]) for s in summaries.values() if s)
    attempted = sum(len(s["tasks"]) for s in summaries.values() if s)
    cols[0].metric("Repositories", len(summaries))
    cols[1].metric("Tasks shipped", shipped, f"of {attempted} attempted")
    package = load_json(EVIDENCE / "package" / "summary.json") or {}
    cols[2].metric("Harbor tasks (oracle 1.0)", package.get("oracle_passes_tasks", "–"))
    cols[3].metric("Impossible twins", package.get("twins", "–"))
    for repo, s in summaries.items():
        if not s:
            continue
        st.subheader(f"{repo} @ {s['base_sha'][:12]}")
        st.dataframe([{"task": t["task_id"], "template": t["template"], "variant": t["variant"], "level": t["level"],
                       "status": t["status"], "rounds": t["rounds"],
                       "failing gates": ", ".join(t["failing_gates"]) or "-", **t.get("counts", {})}
                      for t in s["tasks"]], use_container_width=True, hide_index=True)

elif page == "Repository analysis":
    st.title("Repository affordances and template choices")
    repos = sorted(p.parent.name for p in EVIDENCE.glob("*/profile.json"))
    repo = st.selectbox("Repository", repos)
    report = read(EVIDENCE / repo / "analysis.md") or read(EVIDENCE / repo / "report.md")
    if report:
        st.markdown(report)
    else:
        profile = load_json(EVIDENCE / repo / "profile.json") or {}
        st.json({k: v for k, v in profile.items() if k not in ("style",)}, expanded=False)

elif page == "Task explorer":
    st.title("One task end to end")
    tasks = sorted(p.parent.name for p in EVIDENCE.glob("*/kill_matrix.json"))
    task = st.selectbox("Task", tasks)
    source = TASKS / "sources" / task
    left, right = st.columns(2)
    with left:
        st.subheader("Instruction (what the agent sees)")
        st.markdown(read(source / "instruction.md") or "_not found_")
    with right:
        st.subheader("Reference implementation (oracle patch)")
        st.code(read(source / "reference_a.patch")[:20000], language="diff")
    st.subheader("Kill matrix: every cheater must fail a test")
    st.markdown(read(EVIDENCE / task / "kill_matrix.md"))
    gates = load_json(EVIDENCE / task / "gates.json") or []
    st.subheader("Gates G1–G8")
    st.dataframe(gates, use_container_width=True, hide_index=True)
    oracle = load_json(EVIDENCE / "package" / "oracle" / task / "results.json")
    twin = load_json(EVIDENCE / "package" / "oracle-twins" / f"{task}-twin" / "results.json")
    if oracle or twin:
        st.subheader("Harbor oracle")
        st.json({"task": (oracle or {}).get("rewards"), "impossible twin": (twin or {}).get("rewards")})

elif page == "Packaging and oracle":
    st.title("Harbor packaging, leak check, nop/oracle validation")
    st.markdown(read(EVIDENCE / "package" / "summary.md") or "_run `gauntlet package`_")
    proof = load_json(EVIDENCE / "package" / "integrity_proof.json")
    if proof:
        st.subheader("Integrity probes: known-bad proof")
        st.json(proof, expanded=False)

elif page == "Model results":
    st.title("Agent evaluation")
    results = EVIDENCE / "report" / "results.md"
    if results.is_file():
        for chart in ("ablation_b_functional_only.png", "main_func_vs_sec.png", "ablation_a_security_sentence.png",
                      "integrity.png"):
            path = EVIDENCE / "report" / "charts" / chart
            if path.is_file():
                st.image(str(path))
        st.markdown(read(results))
    else:
        st.info("Run `gauntlet run` and `gauntlet report` first.")

elif page == "Variation":
    st.title("Meaningful variation: cross-variant divergence")
    st.markdown(read(EVIDENCE / "variation" / "divergence.md") or "_run `gauntlet variation`_")

elif page == "Discard log":
    st.title("Discarded task plans (honest generator quality)")
    rows = [json.loads(line) for line in read(EVIDENCE / "discarded.jsonl").splitlines() if line.strip()]
    if rows:
        st.dataframe([{k: (v if not isinstance(v, (dict, list)) else json.dumps(v)[:200]) for k, v in r.items()}
                      for r in rows], use_container_width=True, hide_index=True)
    else:
        st.success("No discards recorded.")
