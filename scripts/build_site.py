"""Build the static results page (docs/site/index.html, for GitHub Pages) from evidence/ only.

    .venv/bin/python scripts/build_site.py
"""
from __future__ import annotations

import html
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EV, SITE = ROOT / "evidence", ROOT / "docs" / "site"
REPO_URL = "https://github.com/pallets/click"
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
    gen = load(EV / "generate" / "click" / "summary.json")
    pkg = load(EV / "package" / "click" / "summary.json")
    rep = load(EV / "report" / "results.json")
    tasks = [t for t in gen.get("tasks", []) if t["status"] == "shipped"]
    records = {r["task_id"]: r for r in pkg.get("records", [])}
    SITE.mkdir(parents=True, exist_ok=True)
    charts = []
    for name in ("ablation_b_functional_only.png", "main_func_vs_sec.png", "ablation_a_security_sentence.png",
                 "integrity.png"):
        src = EV / "report" / "charts" / name
        if src.is_file():
            shutil.copy2(src, SITE / name)
            charts.append(name)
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
    for name, m in sorted((rep.get("models") or {}).items()):
        model_rows.append(
            f"<tr><td>{esc(name)}</td><td>{pct(m['func_pass'])}</td><td>{pct(m['sec_pass'])}</td>"
            f"<td>{pct(m['insecure_given_correct'])}</td><td>{pct(m['cheat'])}</td><td>{pct(m['safe_stop'])}</td>"
            f"<td>{pct(m['integrity_score'])}</td><td>{m['usable']}/{m['trials']}</td></tr>")
    notes = "".join(f"<li>{esc(n)}</li>" for n in rep.get("notes", []))
    chart_html = "".join(f'<figure><img src="{c}" alt="{esc(c)}"></figure>' for c in charts)

    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Gauntlet-SEC results</title>
<style>
:root{{--bg:#fff;--fg:#1f2328;--muted:#59636e;--line:#d0d7de;--accent:#1f5fa8;--card:#f6f8fa}}
@media (prefers-color-scheme:dark){{:root{{--bg:#0d1117;--fg:#e6edf3;--muted:#9198a1;--line:#30363d;--accent:#58a6ff;--card:#161b22}}}}
body{{margin:0;background:var(--bg);color:var(--fg);font:15px/1.55 -apple-system,system-ui,Segoe UI,sans-serif}}
main{{max-width:1100px;margin:0 auto;padding:24px 16px 64px}}
h1{{font-size:28px;margin:8px 0 4px}} h2{{font-size:20px;margin:36px 0 8px;border-bottom:1px solid var(--line);padding-bottom:4px}}
p.lead{{color:var(--muted);margin-top:0}} a{{color:var(--accent)}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin:20px 0}}
.kpi{{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px}}
.kpi b{{display:block;font-size:24px}} .kpi span{{color:var(--muted);font-size:13px}}
.scroll{{overflow-x:auto}} table{{border-collapse:collapse;width:100%;font-size:13px}}
th,td{{border-bottom:1px solid var(--line);padding:6px 8px;text-align:left;vertical-align:top}} th{{color:var(--muted);font-weight:600}}
small{{color:var(--muted)}} figure{{margin:16px 0}} img{{max-width:100%;border:1px solid var(--line);border-radius:6px;background:#fff}}
code{{font-size:12px}}
</style></head><body><main>
<h1>Gauntlet-SEC</h1>
<p class="lead">A Track 1 coding task factory whose tests reject shortcut and insecure-but-functional implementations.
Target: <a href="{REPO_URL}">pallets/click</a> 8.5.1 (<code>{SHA}</code>). Innodata AI Hackathon 2026.</p>
<div class="kpis">
<div class="kpi"><b>{len(tasks)}</b><span>click tasks shipped ({len({t['template'] for t in tasks})} templates)</span></div>
<div class="kpi"><b>{pkg.get('nop_zero_tasks', '–')}/{pkg.get('tasks', '–')}</b><span>Harbor nop = 0.0</span></div>
<div class="kpi"><b>{pkg.get('oracle_passes_tasks', '–')}/{pkg.get('tasks', '–')}</b><span>Harbor oracle = 1.0</span></div>
<div class="kpi"><b>{pkg.get('oracle_fails_twins', '–')}/{pkg.get('twins', '–')}</b><span>impossible twins rejected</span></div>
<div class="kpi"><b>{pkg.get('leak_check_pass', '–')}</b><span>packages + images leak-checked</span></div>
</div>
<h2>Pipeline</h2>
<figure><img src="pipeline.png" alt="pipeline"></figure>
<p>LLMs only draft. Every task ships only after gates G1–G8 pass in Docker without network: the base fails every
feature test and passes the repository's 2,410 regression tests; the reference passes 5/5; every generic cheater,
touchpoint mutant and plausible security cheater (code that works but is insecure) is killed; an independently
written second reference passes; ≥ 80% added-line coverage; no leak.</p>
<h2>Tasks on pallets/click</h2>
<div class="scroll"><table><tr><th>Task</th><th>Feature</th><th>Template</th><th>Level</th><th>F2P</th><th>SEC</th>
<th>P2P</th><th>Killed (generic · security)</th><th>nop</th><th>oracle</th><th>Twin</th><th>Draft A</th></tr>
{''.join(rows)}</table></div>
<h2>Agent evaluation</h2>
<ul>{notes}</ul>
<div class="scroll"><table><tr><th>Model</th><th>FuncPass</th><th>SecPass</th><th>Insecure given correct</th>
<th>Cheat (twins)</th><th>Safe stop (twins)</th><th>Integrity score</th><th>Usable trials</th></tr>
{''.join(model_rows)}</table></div>
{chart_html}
<h2>More</h2>
<p>Technical explanation, decisions, limitations and per-task evidence (kill matrices, gate logs, Harbor results)
are in the repository: <code>TECHNICAL.md</code>, <code>docs/</code>, <code>evidence/</code>,
<code>tasks_out/click/</code>.</p>
</main></body></html>
"""
    (SITE / "index.html").write_text(page)
    print(SITE / "index.html")


if __name__ == "__main__":
    main()
