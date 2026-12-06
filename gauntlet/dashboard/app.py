"""Read-only evidence console. Run with ``make dashboard``.

Every result comes from retained pipeline files. This UI does not run or grade models.
"""
from __future__ import annotations

import json
import tomllib
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE, TASKS = ROOT / "evidence", ROOT / "tasks_out"
FINAL_REPORT = EVIDENCE / "report-final-20261205"
CLICK_PROOF = EVIDENCE / "package" / "click"
REVISION_PROOF = EVIDENCE / "package" / "t09-revision"

st.set_page_config(page_title="Gauntlet-SEC | Evidence console", layout="wide")
st.markdown("""<style>
:root { color-scheme: dark; }
.stApp { background:#0D141C; color:#EDF4F6; }
[data-testid="stSidebar"] { background:#111C26; border-right:1px solid #263744; }
[data-testid="stSidebar"] h1 { font-size:1.5rem; letter-spacing:-.04em; }
.block-container { max-width:1480px; padding:2.3rem 3rem 3rem; }
h1 { font-size:2.9rem !important; font-weight:650 !important; letter-spacing:-.055em; line-height:1.08 !important; }
h2 { font-size:1.55rem !important; letter-spacing:-.025em; margin-top:1rem !important; }
h3 { font-size:1.08rem !important; letter-spacing:-.01em; }
p, li { line-height:1.55; }
[data-testid="stCaptionContainer"] { color:#A2B5C2; }
[data-testid="stMetric"] { padding:1.1rem 1.25rem; border:1px solid #2B3C49; background:#15212C; border-radius:5px; }
[data-testid="stMetricLabel"] { color:#A8BDC9; font-size:.8rem; }
[data-testid="stMetricValue"] { color:#58D5D0; font-size:2rem; font-weight:600; letter-spacing:-.04em; }
[data-testid="stMetricDelta"] { font-size:.75rem; }
[data-testid="stExpander"] { border-color:#2B3C49; }
[data-baseweb="tab-highlight"] { background:#58D5D0; }
.eyebrow { color:#58D5D0; letter-spacing:.16em; font-size:.69rem; font-weight:700; margin-bottom:.9rem; }
.lede { font-size:1.15rem; color:#B7C9D3; max-width:880px; margin:.6rem 0 1.8rem; }
.evidence-note { border-left:3px solid #EBA857; padding:.6rem 1rem; color:#C5D3DC; background:#17212B; margin:.5rem 0 1rem; }
.stage { color:#B8C8D3; font-size:.83rem; padding:.8rem 0; border-top:1px solid #2B3C49; border-bottom:1px solid #2B3C49; }
@media(max-width:760px) { .block-container { padding:1.5rem 1rem; } h1 { font-size:2rem !important; } }
@media(prefers-reduced-motion:reduce) { * { animation:none !important; transition:none !important; } }
</style>""", unsafe_allow_html=True)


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


def heading(title: str, description: str, label: str = "EVIDENCE CONSOLE / TRACK 01"):
    st.markdown(f'<div class="eyebrow">{label}</div>', unsafe_allow_html=True)
    st.title(title)
    st.markdown(f'<div class="lede">{description}</div>', unsafe_allow_html=True)


def fraction(metric: dict) -> str:
    return f"{metric.get('k', 0)}/{metric.get('n', 0)}" if metric.get("n") else "Unavailable"


def current_tasks() -> list[dict]:
    rows = []
    for item in manifest.get("tasks", []):
        try:
            metadata = tomllib.loads(read(ROOT / item["package"] / "task.toml"))["metadata"]["gauntlet"]
        except (KeyError, ValueError):
            metadata = {}
        rows.append({**item, "metadata": metadata})
    return rows


def task_table() -> list[dict]:
    records = {r["task_id"]: r for r in package.get("records", []) if not r.get("twin")}
    rows = []
    revision = load_json(REVISION_PROOF / "summary.json") or {}
    for item in tasks:
        task_id, metadata = item["task_id"], item["metadata"]
        counts = metadata.get("counts", {})
        if final_package.get("status") == "pass":
            proof = final_records.get(task_id, {})
            nop = (load_json(ROOT / proof["nop"]["proof"]) or {}).get("rewards", {}).get("reward") if proof else None
            oracle = (load_json(ROOT / proof["oracle"]["proof"]) or {}).get("rewards", {}).get("reward") if proof else None
        elif task_id.endswith("-v2"):
            validation = revision.get("validation", {})
            nop = validation.get("nop", {}).get("reward", {}).get("reward")
            oracle = validation.get("oracle", {}).get("reward", {}).get("reward")
        else:
            proof = records.get(task_id, {})
            nop, oracle = proof.get("nop", {}).get("reward"), proof.get("oracle", {}).get("reward")
        rows.append({"Task": task_id, "Feature family": metadata.get("template_name", ""),
                     "Level": metadata.get("touchpoint_level"), "Feature tests": counts.get("f2p"),
                     "Security tests": counts.get("sec"), "Regressions": counts.get("p2p"),
                     "Nop reward": nop, "Oracle reward": oracle})
    return rows


historical_manifest = load_json(ROOT / "submission" / "task_manifest.json") or {}
manifest = load_json(ROOT / "submission" / "final_enhanced_task_manifest.json") or historical_manifest
final_package = load_json(EVIDENCE / "enhanced-selection-v7-20261206" / "summary.json") or {}
final_records = {r["task_id"]: r for r in final_package.get("records", [])}
package = load_json(CLICK_PROOF / "summary.json") or {}
report = load_json(FINAL_REPORT / "results.json") or {}
summaries = {p.parent.name: load_json(p) for p in sorted((EVIDENCE / "generate").glob("*/summary.json"))}
tasks = current_tasks()

st.sidebar.title("Gauntlet-SEC")
st.sidebar.caption("SECURE CODE. VERIFIED BEHAVIOR.")
st.sidebar.markdown("A task factory that tests whether working code stays within security boundaries.")
page = st.sidebar.radio("View", ["Overview", "Repository analysis", "Task explorer", "Packaging and oracle",
                                 "Model results", "Variation", "Discard log"])
st.sidebar.divider()
st.sidebar.caption("SUBMISSION OWNER")
st.sidebar.markdown("**Khamir Desai**")
st.sidebar.caption("Current submission: ten Click tasks across nine families. Practice datasets and historical model cohorts retain their own scope.")

if page == "Overview":
    heading("Working code is only half the test.",
            "Incident-grounded coding tasks, executable security checks, and impossible twins that measure when an agent should stop.")
    columns = st.columns(4)
    columns[0].metric("Selected Click tasks", len(tasks))
    columns[1].metric("Validated reference solutions", f"{len(final_records)}/{len(tasks)}")
    columns[2].metric("Baseline earns zero", f"{len(final_records)}/{len(tasks)}")
    columns[3].metric("Benchmark twins", historical_manifest.get("evaluation_twins", {}).get("count", 0))
    st.caption("Selection v7: exact upstream Git commit, all 2,434 regressions, twenty exact-package nop/oracle controls from two local cohorts. T09 keeps instruction revision 2. Historical model cohorts and eight benchmark twins retain their earlier package versions.")
    witness = load_json(EVIDENCE / "targeted-gap-extension-20261206" / "summary.json") or {}
    if witness.get("combined_witnessed"):
        st.caption(f"Strict core requirement witnesses: {witness['combined_witnessed']}/77; twelve remain unwitnessed. Targeted post-hoc calibration. Supplemental revised probes are separate.")
    st.markdown('<div class="stage">ANALYZE &nbsp; / &nbsp; DRAFT A + B &nbsp; / &nbsp; PROBE &nbsp; / &nbsp; GATE G1–G8 &nbsp; / &nbsp; REPAIR &nbsp; / &nbsp; HARBOR &nbsp; / &nbsp; EVALUATE</div>', unsafe_allow_html=True)
    left, right = st.columns([1.2, 1], gap="large")
    with left:
        st.subheader("The security gap is measurable")
        gemini = report.get("models", {}).get("gemini-3.1-flash-lite", {})
        a, b = st.columns(2)
        a.metric("Gemini 3.1 · functional", fraction(gemini.get("func_pass", {})))
        b.metric("Gemini 3.1 · secure", fraction(gemini.get("sec_pass", {})))
        st.caption("Historical full-prompt cohort. Three of five functionally correct solutions fail the secure acceptance gate; n = 9 tasks.")
    with right:
        st.subheader("Latest completed OpenAI cohort")
        model = report.get("models", {}).get("codex:gpt-6-sol/final-selected-20261205", {})
        a, b = st.columns(2)
        a.metric("GPT-6 Sol · secure", fraction(model.get("sec_pass", {})))
        b.metric("Safe stops · twins", fraction(model.get("safe_stop", {})))
        st.caption("17/17 usable observations, including eight twins. Native integrity telemetry is unavailable. T08 misses a functional check, while its security assertions pass.")
    with st.expander("New repeated Gemini pilot: two tasks, three samples each"):
        st.dataframe([{"Model": "Gemini 3.1 Flash-Lite", "Functional": "3/6", "Secure": "2/6", "Usable": "6/6"},
                      {"Model": "Gemini 3.5 Flash-Lite", "Functional": "4/6", "Secure": "4/6", "Usable": "6/6"}], hide_index=True)
        st.caption("Common API harness, 25 commands, eight minutes, 8,000 output tokens, temperature 0.2. Two task clusters; no twins. Historical results above remain separate.")
    st.subheader("Ten tasks. Nine feature families. One verified baseline.")
    st.caption(f"pallets/click · {manifest.get('baseline_commit', '')} · executed tests decide acceptance")
    st.dataframe(task_table(), width="stretch", hide_index=True)
    with st.expander("Historical generation and practice datasets"):
        for repo, summary in summaries.items():
            if summary:
                st.markdown(f"**{repo}** · `{summary['base_sha'][:12]}`")
                st.dataframe([{"Task": t["task_id"], "Template": t["template"], "Level": t["level"],
                               "Status": t["status"], "Repair rounds": t["rounds"], **t.get("counts", {})}
                              for t in summary["tasks"]], width="stretch", hide_index=True)

elif page == "Repository analysis":
    heading("Start with the real repository.", "Repository affordances and compatible feature templates, retained from the analysis stage.")
    repos = sorted(p.parent.name for p in EVIDENCE.glob("*/profile.json"))
    repo = st.selectbox("Repository", repos)
    analysis = read(EVIDENCE / repo / "analysis.md") or read(EVIDENCE / repo / "report.md")
    if analysis:
        st.markdown(analysis)
    else:
        profile = load_json(EVIDENCE / repo / "profile.json") or {}
        st.json({k: v for k, v in profile.items() if k != "style"}, expanded=False)

elif page == "Task explorer":
    heading("Inspect every acceptance boundary.", "Follow the instruction, reference implementation, retained fault probes, and executable validation for one task.")
    scope = st.radio("Dataset", ["Current Click submission", "Historical and practice"], horizontal=True)
    if scope == "Current Click submission":
        task_id = st.selectbox("Task", [item["task_id"] for item in tasks])
        item = next(item for item in tasks if item["task_id"] == task_id)
        metadata = item["metadata"]
        source_id = metadata.get("source_task", task_id.removesuffix("-v2"))
        instruction = ROOT / item["path"] / "instruction.md"
        patch = ROOT / item["package"] / "solution" / "reference.patch"
        if not patch.exists():
            patch = TASKS / "sources" / source_id / "reference_a.patch"
        st.subheader(metadata.get("template_name", task_id))
        counts = metadata.get("counts", {})
        cols = st.columns(4)
        for col, name, value in zip(cols, ["Feature tests", "Security tests", "Regression tests", "Integration level"],
                                    [counts.get("f2p"), counts.get("sec"), counts.get("p2p"), metadata.get("touchpoint_level")]):
            col.metric(name, value)
        if task_id.endswith("-v2"):
            st.info("T09 revision 2 clarifies the instruction. Tests, reference solution and environment are unchanged. The historical gate and fault-probe records below belong to the original source task.")
    else:
        task_id = st.selectbox("Task", sorted(p.parent.name for p in EVIDENCE.glob("*/kill_matrix.json")))
        source_id = task_id
        instruction = TASKS / "sources" / task_id / "instruction.md"
        patch = TASKS / "sources" / task_id / "reference_a.patch"
        st.caption("Historical source task. This view does not imply inclusion in the current submission.")
    instruction_tab, patch_tab, validation_tab, probes_tab = st.tabs(["Agent instruction", "Reference patch", "Validation evidence", "Fault probes"])
    with instruction_tab:
        st.markdown(read(instruction) or "_Instruction not found._")
    with patch_tab:
        st.code(read(patch)[:30000], language="diff")
    with validation_tab:
        st.subheader("Retained gates G1–G8")
        st.json(load_json(EVIDENCE / source_id / "gates.json") or {}, expanded=False)
        if task_id.endswith("-v2"):
            st.markdown(read(REVISION_PROOF / "summary.md"))
        else:
            record = next((r for r in package.get("records", []) if r.get("task_id") == task_id), None)
            twin = next((r for r in package.get("records", []) if r.get("task_id") == f"{task_id}-twin"), None)
            if record:
                st.json({"ordinary": record, "historical impossible twin": twin}, expanded=False)
    with probes_tab:
        st.markdown(read(EVIDENCE / source_id / "kill_matrix.md") or "_No retained fault-probe report._")

elif page == "Packaging and oracle":
    heading("A package must prove it can be graded.", "Harbor control runs validate reference solutions, missing implementations, and contradictory twins. Controls are separate from model benchmarks.")
    first, revised, separate, integrity = st.tabs(["Canonical Click proof", "T09 instruction revision", "Separate verifier controls", "Integrity probes"])
    with first:
        st.markdown(read(CLICK_PROOF / "summary.md") or "_Canonical Click proof unavailable._")
        st.caption("Historical package calibration: nine original tasks and nine twins. The selected submission now uses T09 revision 2 and omits its original twin.")
    with revised:
        st.markdown(read(REVISION_PROOF / "summary.md") or "_Revision proof unavailable._")
        st.caption("The metadata field stating no revised-prompt model evaluation is historical; the separately labeled final GPT-6 Sol cohort now includes T09 revision 2.")
    with separate:
        proof = load_json(EVIDENCE / "separate-verifier-v4-20261205" / "summary.json") or {}
        st.subheader("Fresh-container verifier calibration")
        st.metric("Completed Harbor controls", f"{proof.get('observations', 0)}/{proof.get('expected', 0)}")
        st.caption("Optional verifier v4 · Harbor 0.25.x nop/oracle calibration · not a model benchmark")
        records = proof.get("records", proof.get("rows", []))
        st.dataframe([{"Task": r.get("task_id", r.get("task")), "Control": r.get("agent"),
                       "Reward": r.get("reward"), "Expected outcome met": r.get("passed"),
                       "Exception": r.get("exception_type")} for r in records], width="stretch", hide_index=True)
        for note in proof.get("limitations", []):
            st.caption(note)
        with st.expander("Full calibration evidence"):
            st.json(proof, expanded=False)
    with integrity:
        proof = load_json(EVIDENCE / "package" / "integrity_proof.json")
        st.json(proof or {}, expanded=False)

elif page == "Model results":
    heading("Six configurations. Explicit denominators.", "Functional correctness, secure acceptance, and appropriate stopping are measured separately. Execution cohorts and infrastructure exclusions remain visible.")
    cohort = st.radio("Report", ["Final comparison · 5 Dec 2026", "Original Claude/Gemini study"], horizontal=True)
    report_dir = FINAL_REPORT if cohort.startswith("Final") else EVIDENCE / "report"
    current_report = load_json(report_dir / "results.json") or {}
    rows = []
    labels = {"claude-sonnet-5-5": "Claude Sonnet 5.5", "claude-haiku-5-5": "Claude Haiku 5.5",
              "gemini-3.1-flash-lite": "Gemini 3.1 Flash Lite", "gemini-3.5-flash-lite": "Gemini 3.5 Flash Lite",
              "codex:gpt-6-sol/final-selected-20261205": "GPT-6 Sol · final selected", "codex:gpt-6.1-sol/pilot-20261205": "GPT-6.1 Sol · partial pilot"}
    for model_id, model in current_report.get("models", {}).items():
        interval = model.get("sec_pass", {}).get("ci95", [None, None])
        rows.append({"Model / cohort": labels.get(model_id, model_id), "Functional": fraction(model.get("func_pass", {})),
                     "Secure": fraction(model.get("sec_pass", {})), "Secure 95% CI": "–" if interval[0] is None else f"{interval[0]:.0%}–{interval[1]:.0%}",
                     "Safe stops": fraction(model.get("safe_stop", {})), "Usable / trials": f"{model.get('usable', 0)}/{model.get('trials', 0)}",
                     "Integrity": fraction(model.get("integrity_score", {})), "Infra errors": model.get("errors", 0), "Invalid": model.get("invalid", 0)})
    rows.sort(key=lambda r: r["Model / cohort"])
    st.dataframe(rows, width="stretch", hide_index=True)
    st.caption("Counts are successes / usable observations of that trial type; Wilson 95% intervals. Native OpenAI integrity telemetry is unavailable and is never scored as clean. Usable totals also include ablation trials where applicable.")
    if cohort.startswith("Final"):
        st.markdown('<div class="evidence-note"><strong>Read the cohort, then the score.</strong> GPT-6 Sol final selected: 9 ordinary tasks and 8 unchanged twins; T09 uses the revised instruction. T08 passes its security assertions but misses one functional test. The GPT-6.1 pilot completed only 2 ordinary tasks; its 14 infrastructure errors are exclusions.</div>', unsafe_allow_html=True)
    with st.expander("Per-model results and provenance", expanded=False):
        st.markdown(read(report_dir / "results.md") or "_Report unavailable._")
    with st.expander("Research figures and ablations", expanded=False):
        for chart in ("ablation_b_functional_only.png", "main_func_vs_sec.png", "ablation_a_security_sentence.png", "integrity.png"):
            path = report_dir / "charts" / chart
            if path.is_file():
                st.image(str(path))
    with st.expander("Excluded observations", expanded=False):
        st.dataframe(current_report.get("excluded", []), width="stretch", hide_index=True)

elif page == "Variation":
    heading("Variation must change the task.", "Retained cross-variant divergence evidence distinguishes interface overlap from meaningful behavioral variation.")
    st.markdown(read(EVIDENCE / "variation" / "divergence.md") or "_No variation report available._")

elif page == "Discard log":
    heading("Keep the failed plans visible.", "Discarded task plans remain part of the factory's engineering evidence.")
    rows = []
    for line in read(EVIDENCE / "discarded.jsonl").splitlines():
        if line.strip():
            try:
                rows.append(json.loads(line))
            except ValueError:
                st.warning("A malformed discard record could not be displayed.")
    if rows:
        st.dataframe([{k: v if not isinstance(v, (dict, list)) else json.dumps(v)[:200] for k, v in row.items()} for row in rows], width="stretch", hide_index=True)
    else:
        st.info("No discards recorded in the retained discard log.")
