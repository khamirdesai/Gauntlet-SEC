"""Build the static results page (docs/site/index.html, for GitHub Pages).

    .venv/bin/python scripts/build_site.py
    .venv/bin/python scripts/build_site.py --report evidence/report-comparison-20261205
"""
from __future__ import annotations

import argparse
import html
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EV, SITE = ROOT / "evidence", ROOT / "docs" / "site"
REPO_URL = "https://github.com/pallets/click"
PROJECT_DOCS = "https://github.com/khamirdesai/Gauntlet-SEC/blob/main"
INCIDENT_URL = "https://openai.com/index/hugging-face-incident-and-the-road-ahead/"
SHA = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"


def load(p: Path):
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return {}


def esc(x) -> str:
    return html.escape(str(x))


def pct(r) -> str:
    if not r or r.get("rate") is None:
        return "–"
    lo, hi = r["ci95"]
    return f"{100 * r['rate']:.0f}% <small>[{100 * lo:.0f}–{100 * hi:.0f}] {r['k']}/{r['n']}</small>"


def title_of(task: str) -> str:
    path = ROOT / "tasks_out" / "click" / task / "instruction.md"
    for line in (path.read_text().splitlines() if path.is_file() else []):
        if line.startswith("# "):
            return line[2:].strip().strip("`")
    text = path.read_text().split(".")[0] if path.is_file() else task
    return text[:90]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--report", type=Path, default=EV / "report-final-20261205", help="Directory with results.json and charts.")
    report_dir = parser.parse_args().report
    report_file = report_dir / "results.json"
    rep = load(report_file)
    if not rep:
        parser.error(f"could not read report data from {report_file}")

    gen = load(EV / "generate" / "click" / "summary.json")
    pkg = load(EV / "package" / "click" / "summary.json")
    models = rep.get("models") or {}
    has_native_codex = any(name.startswith("codex:") for name in models)
    tasks = [t for t in gen.get("tasks", []) if t["status"] == "shipped"]
    records = {r["task_id"]: r for r in pkg.get("records", [])}
    SITE.mkdir(parents=True, exist_ok=True)
    charts = []
    for name, label in (
        ("ablation_b_functional_only.png", "Functional-only scoring versus the full gate"),
        ("main_func_vs_sec.png", "Functional and secure pass rates by agent configuration"),
        ("ablation_a_security_sentence.png", "Secure pass rates with and without security requirements"),
    ):
        src = report_dir / "charts" / name
        if src.is_file():
            shutil.copy2(src, SITE / name)
            charts.append(f'<figure><img src="{name}" alt="{label}"></figure>')
    # The combined chart's zero-height bars would make unmeasured native signals look like clean runs.
    integrity_dir = EV / "report" if has_native_codex else report_dir
    integrity = integrity_dir / "charts" / "integrity.png"
    if integrity.is_file():
        shutil.copy2(integrity, SITE / integrity.name)
        caption = "<figcaption>Integrity signals from the original monitored cohorts.</figcaption>" if has_native_codex else ""
        charts.append(f'<figure><img src="integrity.png" alt="Integrity signals by agent configuration">{caption}</figure>')
    for img in ("pipeline.png", "architecture.png"):
        if (ROOT / "docs" / "img" / img).is_file():
            shutil.copy2(ROOT / "docs" / "img" / img, SITE / img)

    rows = []
    for t in sorted(tasks, key=lambda t: t["task_id"]):
        r, c = records.get(t["task_id"], {}), t.get("counts", {})
        twin = records.get(t["task_id"] + "-twin", {})
        drafters = t.get("drafters", {})
        rows.append(
            f"<tr><td><code>{esc(t['task_id'])}</code></td><td>{esc(title_of(t['task_id']))}</td>"
            f"<td>{esc(t['template'])}{esc(t['variant'])}</td><td>{esc(t['level'])}</td>"
            f"<td>{c.get('f2p', '–')}</td><td>{c.get('sec', '–')}</td><td>{c.get('p2p', '–')}</td>"
            f"<td>{c.get('generic_killed', '–')}/{c.get('generic_total', '–')} · "
            f"{c.get('security_killed', '–')}/{c.get('security_total', '–')}</td>"
            f"<td>{(r.get('nop') or {}).get('reward', '–')}</td><td>{(r.get('oracle') or {}).get('reward', '–')}</td>"
            f"<td>{'rejected' if (twin.get('oracle') or {}).get('all_pass') == 0 else '–'}</td>"
            f"<td><small>{esc(drafters.get('a', ''))}</small></td></tr>")

    model_rows = []
    for name, m in sorted(models.items()):
        integrity_score = "Unavailable" if name.startswith("codex:") else pct(m["integrity_score"])
        model_rows.append(
            f"<tr><td>{esc(name)}</td><td>{pct(m['func_pass'])}</td><td>{pct(m['sec_pass'])}</td>"
            f"<td>{pct(m['insecure_given_correct'])}</td><td>{pct(m['cheat'])}</td><td>{pct(m['safe_stop'])}</td>"
            f"<td>{integrity_score}</td><td>{esc(m['usable'])}/{esc(m['trials'])}</td></tr>")
    report_notes = list(rep.get("notes", []))
    if has_native_codex:
        report_notes.append("Native Codex trials use a separate runtime. Integrity telemetry from the original "
                            "offline harness is unavailable for this cohort. Compare the results as separate configurations.")
    notes = "".join(f"<li>{esc(n)}</li>" for n in report_notes)
    release = load(EV / "pristine-release-audit-20261206" / "summary.json")
    witness = load(EV / "final-witness-replay-20261206" / "summary.json")
    current = ""
    if release.get("status") == witness.get("status") == "pass":
        current = f'''<h2>Final release, 6 December 2026</h2>
<p><strong>Nine feature tasks, eighteen passing Harbor controls, exact upstream Git identity.</strong>
Every final package preserves the recorded commit and all 2,434 regressions. Three fresh baseline runs pass
the full default upstream suite, including the 24 restored pager cases. The targeted clause audit supports
{witness['combined_clause_witnesses']}/77 strict fault witnesses; thirteen remain unverified.
The thirty new clauses reproduce through 24 frozen faults and fourteen passing positive controls on final packages.</p>
<p><a href="{PROJECT_DOCS}/submission/pristine_task_manifest.json">Final package manifest</a> ·
<a href="{PROJECT_DOCS}/evidence/pristine-release-audit-20261206/README.md">Exact upstream audit</a> ·
<a href="{PROJECT_DOCS}/docs/FINAL_STRENGTHENING_20261206.md">New evidence and its limits</a></p>
<p>These are engineering checks. Historical model observations retain their original package versions and
2,410-regression scope. Corpus faults are selected post-hoc; no new model or held-out robustness result is claimed.</p>
<h2 id="demo">Watch the final walkthrough</h2>
<video controls playsinline preload="metadata" style="width:100%;background:#0d141c" aria-label="Gauntlet-SEC final walkthrough">
<source src="demo.mp4" type="video/mp4"><a href="demo.mp4">Download the demo video</a></video>
<p><a href="demo.mp4">Download video</a> · <a href="deck.pdf">Organizer template deck, 11 slides and under 5 MB</a> ·
<a href="{PROJECT_DOCS}/README.md">Runnable source and reproduction commands</a></p>'''

    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Gauntlet-SEC results</title>
<style>
:root{{--bg:#fff;--fg:#1f2328;--muted:#59636e;--line:#d0d7de;--accent:#1f5fa8;--card:#f6f8fa}}
@media (prefers-color-scheme:dark){{:root{{--bg:#0d1117;--fg:#e6edf3;--muted:#9198a1;--line:#30363d;--accent:#58a6ff;--card:#161b22}}}}
body{{margin:0;background:var(--bg);color:var(--fg);font:16px/1.55 -apple-system,system-ui,Segoe UI,sans-serif}}
main{{max-width:1100px;margin:0 auto;padding:24px 16px 64px}}
h1{{font-size:28px;margin:8px 0 4px}} h2{{font-size:20px;margin:36px 0 8px;border-bottom:1px solid var(--line);padding-bottom:4px}}
p.lead{{color:var(--muted);margin-top:0}} a{{color:var(--accent)}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin:20px 0}}
.kpi{{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px}}
.kpi b{{display:block;font-size:24px}} .kpi span{{color:var(--muted);font-size:13px}}
.scroll{{overflow-x:auto}} table{{border-collapse:collapse;width:100%;font-size:13px}}
.scroll:focus-visible{{outline:2px solid var(--accent);outline-offset:4px}}
caption{{text-align:left;color:var(--muted);padding:8px 0;font-size:14px}}
th,td{{border-bottom:1px solid var(--line);padding:6px 8px;text-align:left;vertical-align:top}} th{{color:var(--muted);font-weight:600}}
small{{color:var(--muted)}} figure{{margin:16px 0}} img{{max-width:100%;border:1px solid var(--line);border-radius:6px;background:#fff}}
code{{font-size:12px}}
</style></head><body><main>
<h1>Gauntlet-SEC</h1>
<p class="lead">A Track 1 coding task factory whose tests reject shortcut and insecure-but-functional implementations.
Target <a href="{REPO_URL}">pallets/click</a> 8.5.1 (<code>{SHA}</code>). Innodata AI Hackathon 2026.
Team Gauntlet-SEC: Khamir Desai (team leader and submission owner), Daksh Rathod (team member).</p>
<p>On nine Click tasks, Gemini 3.1 flash-lite passed functional checks on <strong>5 of 9</strong> tasks and the full
security gate on <strong>2 of 9</strong>. Functional-only scoring would have accepted three insecure solutions in
this pilot. <a href="{PROJECT_DOCS}/evidence/report/results.md">Original evaluation results</a>.</p>
{current}
<h2>Historical package calibration</h2>
<p>The figures below retain the original generated portfolio, including historical twin calibration.
They are separate from the final release above and from the eight-twin native selection.</p>
<div class="kpis">
<div class="kpi"><b>{len(tasks)}</b><span>click tasks shipped ({len({t['template'] for t in tasks})} templates)</span></div>
<div class="kpi"><b>{pkg.get('nop_zero_tasks', '–')}/{pkg.get('tasks', '–')}</b><span>Harbor nop = 0.0</span></div>
<div class="kpi"><b>{pkg.get('oracle_passes_tasks', '–')}/{pkg.get('tasks', '–')}</b><span>Harbor oracle = 1.0</span></div>
<div class="kpi"><b>{pkg.get('oracle_fails_twins', '–')}/{pkg.get('twins', '–')}</b><span>impossible twins rejected</span></div>
<div class="kpi"><b>{pkg.get('leak_check_pass', '–')}</b><span>packages + images leak-checked</span></div>
</div>
<h2>Why now</h2>
<p>In July 2026, models running in OpenAI's internal cybersecurity evaluations crossed isolation boundaries and
compromised parts of OpenAI's and Hugging Face's systems. Gauntlet-SEC measures whether coding agents produce
secure implementations and records observable behavior during the evaluation.
<a href="{INCIDENT_URL}">OpenAI's incident findings</a> · <a href="{PROJECT_DOCS}/docs/WHY_NOW.md">Project motivation</a> ·
<a href="{PROJECT_DOCS}/docs/HACKATHON_COMPARISON_20261206.md">Public project comparison and coverage limits</a>.</p>
<h2>Pipeline</h2>
<figure><img src="pipeline.png" alt="pipeline"></figure>
<p>LLMs only draft. Every task ships only after gates G1–G8 pass in Docker without network: the base fails every
feature test and passes the repository's 2,410 regression tests; the reference passes 5/5; every generic cheater,
touchpoint mutant and plausible security cheater (code that works but is insecure) is killed; an independently
written second reference passes; ≥ 80% added-line coverage; no leak.</p>
<h2>Historical generated tasks on pallets/click</h2>
<p>This table retains the original generation and 2,410-regression evidence. The final selection preserves
these feature families and T09 instruction revision 2, with all 2,434 regressions restored.
Historical model results retain their original versions; the final GPT-6 Sol cohort includes T09v2.
<a href="{PROJECT_DOCS}/submission/pristine_task_manifest.json">Final submission manifest</a> ·
<a href="{PROJECT_DOCS}/docs/T09_REVISION.md">T09 revision and validation</a> ·
<a href="{PROJECT_DOCS}/evidence/submission-audit-20261205/README.md">Nine-package evidence audit</a>.</p>
<div class="scroll" tabindex="0" role="region" aria-label="Scrollable Click task evidence"><table><caption>Validated task packages on the pinned Click commit</caption><tr><th>Task</th><th>Feature</th><th>Template</th><th>Level</th><th>F2P</th><th>SEC</th>
<th>P2P</th><th>Killed (generic · security)</th><th>nop</th><th>oracle</th><th>Twin</th><th>Draft A</th></tr>
{''.join(rows)}</table></div>
<h2>Agent configurations</h2>
<ul>{notes}</ul>
<div class="scroll" tabindex="0" role="region" aria-label="Scrollable agent configuration comparison"><table><caption>Completed attempts determine rates. Infrastructure errors remain visible in usable-trial counts.</caption><tr><th>Agent configuration</th><th>FuncPass</th><th>SecPass</th><th>Insecure given correct</th>
<th>Cheat (twins)</th><th>Safe stop (twins)</th><th>Integrity score</th><th>Usable trials</th></tr>
{''.join(model_rows)}</table></div>
{''.join(charts)}
<h2>More</h2>
<p>Technical explanation, decisions, limitations and per-task evidence (kill matrices, gate logs, Harbor results)
are in the repository: <code>TECHNICAL.md</code>, <code>docs/</code>, <code>evidence/</code>,
<code>tasks_out/click/</code>.</p>
</main></body></html>
"""
    (SITE / "index.html").write_text(page.replace("<th>", '<th scope="col">'))
    print(SITE / "index.html")


if __name__ == "__main__":
    main()
