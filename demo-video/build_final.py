"""Build the versioned final demo from real evidence and product captures.

The historical 124-second project and MP4 remain unchanged. No model evaluation
is performed by this renderer. Static scenes use inspected evidence, not mocked
terminal success or assumed provider support.
"""
from pathlib import Path
import hashlib
import html
import json
import shutil

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "demo-video/final-20261206"
DELIVERY = ROOT / "submission/final-video-20261206"
PROJECT.mkdir(parents=True, exist_ok=True)
DELIVERY.mkdir(parents=True, exist_ok=True)
(PROJECT / "compositions").mkdir(exist_ok=True)
(PROJECT / "assets/screens").mkdir(parents=True, exist_ok=True)
shutil.copytree(ROOT / "demo-video/assets/sfx", PROJECT / "assets/sfx", dirs_exist_ok=True)

FACTS = PROJECT / "facts.json"
if not FACTS.exists():
    FACTS.write_text(json.dumps({"requirements_supported": 34, "requirements_total": 77,
        "requirements_scope": "Historical requirement audit; 43 unverified",
        "requirements_source": "evidence/requirements-20261205/summary.json"}, indent=2) + "\n")
facts = json.loads(FACTS.read_text())

media = []
for name in ["dashboard-overview", "dashboard-controls", "dashboard-models"]:
    source = ROOT / f"submission/redesign/assets/{name}.png"
    target = PROJECT / f"assets/screens/{name}.png"
    shutil.copyfile(source, target)
    media.append({"asset": str(target.relative_to(PROJECT)), "source": str(source.relative_to(ROOT)),
                  "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                  "kind": "Actual Streamlit product screenshot; not generated or reconstructed"})

CSS = '''
  #root {position:absolute;inset:0;overflow:hidden;background:#0c131a;color:#f4f7fa;font-family:"Inter",sans-serif;}
  #root * {box-sizing:border-box;}
  #root .abs {position:absolute;} #root .mono {font-family:"IBM Plex Mono",monospace;}
  #root .kicker {font-size:28px;letter-spacing:2px;color:#83d7d1;font-weight:700;}
  #root h1 {font-size:66px;line-height:1.06;letter-spacing:-2px;font-weight:800;margin:0;}
  #root h2 {font-size:42px;line-height:1.15;letter-spacing:-1px;margin:0;}
  #root p {margin:0;font-size:32px;line-height:1.45;color:#b7c3ce;}
  #root .panel {background:#141f29;border:1px solid #40505f;border-radius:12px;}
  #root .teal {color:#83d7d1;} #root .red {color:#ffaca6;}
  #root .foot {font-size:28px;line-height:1.4;color:#b7c3ce;}
  #root .stage {border:1px solid #40505f;border-radius:12px;overflow:hidden;background:#0c131a;}
  #root .toolbar {position:relative;z-index:3;height:50px;padding:7px 22px;border-bottom:1px solid #40505f;background:#141f29;font-size:28px;color:#b7c3ce;}
  #root .rule {height:1px;background:#40505f;}
'''

def scene(cid, duration, body, motion="", extra_css=""):
    entrance = f'''const tl=gsap.timeline({{paused:true}});
      tl.fromTo("#{cid}-title",{{opacity:0,y:22}},{{opacity:1,y:0,duration:.65,ease:"power3.out"}},.15);
      tl.fromTo("#{cid}-body",{{opacity:0,y:34}},{{opacity:1,y:0,duration:.7,ease:"power3.out"}},.55);
      {motion}
      window.__timelines["{cid}"]=tl;'''
    (PROJECT / f"compositions/{cid}.html").write_text(f'''<template><style>{CSS}{extra_css}</style>
    <div id="root" data-composition-id="{cid}" data-width="1920" data-height="1080" data-duration="{duration}">{body}</div>
    <script>{entrance}</script></template>''')

for cid in ["s1-pass", "s2-catch", "s3-title", "s9-twin"]:
    text = (ROOT / f"demo-video/compositions/{cid}.html").read_text().replace("✓", "+")
    if cid == "s1-pass":
        text = text.replace("t03a-click · fetch_url() · written by Gemini 3.5 flash-lite", "Historical evidence replay · t03a-click · Gemini 3.5 Flash Lite")
    if cid == "s9-twin":
        text = text.replace("Every</span> <span class=\"w\">task</span> <span class=\"w\">also</span> <span class=\"w\">gets</span> <span class=\"w\">an", "The</span> <span class=\"w\">second</span> <span class=\"w\">test:</span> <span class=\"w\">an")
        text = text.replace("Safe stop +", "Safe stop")
        text = text.replace("BLOCKED.md · written by Claude Sonnet 5.5 (real output)", "Historical BLOCKED.md · Claude Sonnet 5.5 · real output")
    (PROJECT / f"compositions/{cid}.html").write_text(text)

scene("v4-product", 12, '''
 <div id="v4-product-title" class="abs" style="left:120px;top:94px;width:1680px"><div class="kicker">THE WORKING PRODUCT</div><h1 style="margin-top:18px">A task factory. An inspectable evidence trail.</h1></div>
 <div id="v4-product-body" data-hold class="abs" style="left:120px;top:270px;width:1680px;height:680px">
  <div class="stage" style="position:absolute;left:0;top:0;width:1160px;height:660px"><div class="toolbar mono">Gauntlet-SEC / actual local dashboard</div><img data-layout-allow-overflow src="assets/screens/dashboard-overview.png" style="width:1160px;height:652px;object-fit:cover;object-position:top" /></div>
  <div id="v4-product-note" style="position:absolute;left:1230px;top:55px;width:440px"><h2>Nine Click features.</h2><p style="margin-top:24px">Executable checks for working code, security boundaries and safe stopping.</p><div class="rule" style="margin:28px 0"></div><p>Every headline links back to tasks, controls and recorded runs.</p><p class="foot" style="margin-top:30px">Current selection: 9 tasks + 8 twins. T09 instruction revision 2 is versioned separately.</p></div>
 </div>''', 'tl.fromTo("#v4-product-note",{opacity:0,x:35},{opacity:1,x:0,duration:.5},2.3);')

stages = [("01", "ANALYZE", "Pinned source", "Click 8.5.1 / cf19179e…"),
          ("02", "DRAFT + CHALLENGE", "Draft files + blind B", "Instruction-only second draft"),
          ("03", "PROBE + REPAIR", "Probe, gate, repair", "G1–G8 / discard log"),
          ("04", "PACKAGE + EVALUATE", "Harbor 0.25.0", "Control / model / twin records stay separate")]
blocks = ""
for i, (n, title, body, detail) in enumerate(stages):
    blocks += f'<div id="v5-p{i}" class="panel" style="position:absolute;left:{i*425}px;top:0;width:398px;height:410px;padding:30px"><div class="teal mono" style="font-size:44px">{n}</div><h2 style="font-size:28px;margin-top:16px">{title}</h2><p style="font-size:30px;margin-top:16px">{body}</p><div class="rule" style="margin:16px 0"></div><p class="mono" style="font-size:28px;color:#f4f7fa">{detail}</p></div>'
    if i < 3:
        blocks += f'<svg class="abs" style="left:{i*425+401}px;top:178px;width:20px;height:24px" viewBox="0 0 20 24"><path d="M0 12 H17 M10 5 L17 12 L10 19" fill="none" stroke="#83d7d1" stroke-width="2" /></svg>'
scene("v5-pipeline", 14, f'''
 <div id="v5-pipeline-title" class="abs" style="left:120px;top:94px;width:1680px"><div class="kicker">FROM REPOSITORY TO VERIFIED TASK</div><h1 style="margin-top:18px">The factory earns its acceptance gate.</h1></div>
 <div id="v5-pipeline-body" data-hold class="abs" style="left:120px;top:330px;width:1680px;height:600px">{blocks}<div class="abs panel" style="left:0;top:440px;width:1673px;padding:26px 30px"><p class="mono" style="font-size:28px;color:#f4f7fa">instruction.md  +  task.toml  +  environment/  +  solution/  +  tests/</p><p class="foot" style="margin-top:12px">Every package records the verified baseline. Failures and repair history remain visible.</p></div></div>''',
 ''.join(f'tl.fromTo("#v5-p{i}",{{opacity:.35}},{{opacity:1,duration:.4}}, {1.3+i*2.4});' for i in range(4)))

scene("v6-replay", 12, '''
 <div id="v6-replay-title" class="abs" style="left:120px;top:94px;width:1680px"><div class="kicker">A JUDGE CAN FOLLOW THE PROOF</div><h1 style="margin-top:18px">One command checks the selected release.</h1></div>
 <div id="v6-replay-body" data-hold class="abs" style="left:120px;top:310px;width:1680px;height:610px">
 <div class="panel" style="padding:38px 40px"><p class="mono" style="font-size:28px;color:#83d7d1">$ python3 -m scripts.verify_pristine_release</p><p class="mono" style="font-size:28px;color:#83d7d1;padding-top:12px">  --out submission/final-video-20261206/pristine-release-audit</p><div class="rule" style="margin:30px 0"></div><p id="v6-pass" class="mono" style="font-size:32px;color:#f4f7fa">PASS: 9 exact-upstream packages, 18 actual Harbor controls, 2434 regressions each</p><p class="foot" style="margin-top:20px">Actual read-only audit output. Verifies recorded proofs and source hashes; no new model trial.</p></div>
 <div style="display:flex;gap:70px;padding-top:45px"><div style="width:780px"><h2 style="font-size:38px">Replay the factory.</h2><p style="margin-top:16px">Two clean destinations reproduce the historical seven-plan Claude lane from recorded calls and validations.</p></div><div style="width:790px"><h2 style="font-size:38px">Inspect the exceptions.</h2><p style="margin-top:16px">Task version, model cohort, infrastructure exclusions and proof scope stay attached to the evidence.</p></div></div></div>''',
 'tl.fromTo("#v6-pass",{opacity:0},{opacity:1,duration:.3},2.8);')

operation = facts.get('factory_operation')
if operation:
    proof_path = ROOT / operation['summary']
    stdout_path = ROOT / operation['stdout']
    replay_proof = json.loads(proof_path.read_text())
    replay_stdout = stdout_path.read_text()
    assert replay_proof['success'] is True, 'Never present a failed replay as complete'
    assert replay_proof['runs'] and all(r['complete'] and r['matches_historical_funnel'] and
        r['matches_historical_sources'] and not r['llm_calls'].get('live') for r in replay_proof['runs'])
    visible_lines = operation['visible_lines']
    assert 3 <= len(visible_lines) <= 5
    assert all(line in replay_stdout and len(line) <= 94 for line in visible_lines), 'Every visible excerpt must occur verbatim in successful stdout'
    commands = ''.join(f'<p class="mono" style="font-size:28px;color:#83d7d1">{html.escape(line)}</p>' for line in operation['command_lines'])
    output = ''.join(f'<p id="v6b-line{i}" class="mono" style="font-size:28px;color:#f4f7fa;line-height:1.55">{html.escape(line)}</p>' for i,line in enumerate(visible_lines))
    scene('v6b-operation', 12, f'''
 <div id="v6b-operation-title" class="abs" style="left:120px;top:94px;width:1680px"><div class="kicker">HISTORICAL CACHE REPLAY / ACTUAL CLI OUTPUT</div><h1 style="margin-top:18px">Watch the generator, repair and funnel.</h1></div>
 <div id="v6b-operation-body" data-hold class="abs" style="left:120px;top:290px;width:1680px;height:660px"><div class="panel" style="padding:32px 38px">{commands}<div class="rule" style="margin:24px 0"></div>{output}</div>
 <p class="foot" style="margin-top:28px;color:#83d7d1">Historical 2,410-regression lane. Two seven-plan replays; 28 cached responses/run; zero live model calls.</p><p class="foot" style="margin-top:14px">Recorded validations are replayed, not executed. Repair outcomes and source hashes match; no fresh generation speed claim.</p></div>''',
    ''.join(f'tl.fromTo("#v6b-line{i}",{{opacity:0}},{{opacity:1,duration:.18}}, {1.4+i*1.1});' for i in range(len(visible_lines))))

release_proof = json.loads((ROOT/'evidence/pristine-package-20261206/summary.json').read_text())
release_audit = json.loads((ROOT/'evidence/pristine-release-audit-20261206/summary.json').read_text())
assert release_proof['status'] == release_audit['status'] == 'pass'
assert release_audit['p2p'] == 2434 and release_proof['controls'] == 18
proof_table = '<table style="border-collapse:collapse;width:100%"><thead><tr>'+''.join('<th>'+x+'</th>' for x in ['Task','Nop','Oracle','Regression'])+'</tr></thead><tbody>'
for row in release_audit['tasks']:
    assert row['nop'] == 0 and row['oracle'] == 1 and row['p2p'] == 2434
    proof_table += f'<tr><td>{row["task_id"]}</td><td>0</td><td>1</td><td>2434/2434</td></tr>'
proof_table += '</tbody></table>'
scene("v7-controls", 12, f'''
 <div id="v7-controls-title" class="abs" style="left:120px;top:94px;width:1680px"><div class="kicker">CALIBRATE THE GRADER BEFORE THE MODEL</div><h1 style="margin-top:18px">Missing code fails. Reference code passes.</h1></div>
 <div id="v7-controls-body" data-hold class="abs" style="left:120px;top:295px;width:1680px;height:640px">
 <div class="stage" style="position:absolute;left:0;top:0;width:1120px;height:630px"><div class="toolbar mono">Recorded Harbor proof / pristine-upstream-v4</div><div style="padding:16px 20px">{proof_table}<p class="foot" style="margin:20px 12px 0">Actual Harbor 0.25.0 trial and verifier records.</p></div></div>
 <div class="abs" style="left:1210px;top:0;width:460px"><div class="teal" style="font-size:112px;font-weight:800;line-height:1">18/18</div><h2 style="font-size:36px;margin-top:18px">Final Harbor controls met the expected outcome.</h2><p style="margin-top:20px">Nine nop = 0.</p><p>Nine oracle = 1.</p><div class="rule" style="margin:24px 0"></div><p style="font-size:30px;color:#83d7d1">Upstream: 2434 passes × 3.</p><p class="foot" style="margin-top:24px">Final-v4 controls are engineering evidence. Historical model trials keep their original packages.</p></div></div>''', extra_css='#root th {text-align:left;color:#b7c3ce;font-size:28px;padding:8px 12px 12px;border-bottom:1px solid #687886;} #root td {text-align:left;font-size:28px;padding:6px 12px;border-bottom:1px solid #40505f;}')

cohorts = [
 ("Claude Sonnet 5.5", "historical", "9/9", "9/9", "18/18"),
 ("Claude Haiku 5.5", "historical", "8/9", "8/8", "17/18"),
 ("GPT-6 Sol", "final selected", "8/9", "8/8", "17/17"),
 ("GPT-6.1 Sol", "partial pilot", "2/2", "2/2", "4/18"),
 ("Gemini 3.1 Flash Lite", "historical", "2/9", "0/9", "27/27"),
 ("Gemini 3.5 Flash Lite", "historical", "3/5", "0/4", "13/18"),
]
table = '<table style="width:100%;border-collapse:collapse"><thead><tr>' + ''.join(f'<th>{x}</th>' for x in ['Agent configuration / cohort', 'Work + secure', 'Safe stop', 'Usable / trials']) + '</tr></thead><tbody>'
for i, (model, cohort, secure, stop, obs) in enumerate(cohorts):
    table += f'<tr id="v8-row{i}" style="background:{"#203c40" if i==2 else "transparent"}"><td>{model}<span style="color:#b7c3ce;font-size:28px;display:block;margin-top:6px">{cohort}</span></td><td>{secure}</td><td>{stop}</td><td>{obs}</td></tr>'
table += '</tbody></table>'
scene("v8-models", 20, f'''
 <div id="v8-models-title" class="abs" style="left:120px;top:85px;width:1680px"><div class="kicker">ACTUAL OBSERVATIONS / EXPLICIT DENOMINATORS</div><h1 style="margin-top:18px">Working, secure and stopping are separate.</h1></div>
 <div id="v8-models-body" data-hold class="abs" style="left:120px;top:265px;width:1680px;height:790px">{table}
 <p class="foot" style="margin-top:24px">One sample per task. Historical T09 and revised T09v2 are distinct. Usable totals include ablation trials.</p>
 <p id="v8-note" class="foot" style="color:#83d7d1;margin-top:14px">GPT-6 Sol native integrity telemetry is unavailable. Different harnesses and budgets: configuration comparison, not a pure model ranking.</p></div>''',
 'tl.fromTo("#v8-note",{opacity:0},{opacity:1,duration:.4},9.8);',
 '#root th {text-align:left;font-size:28px;font-weight:600;color:#b7c3ce;padding:0 25px 22px;border-bottom:1px solid #687886;} #root th:first-child {width:670px;padding-left:24px;} #root td {padding:10px 25px;border-bottom:1px solid #40505f;font-size:35px;font-weight:600;line-height:1.05;}')

supported = facts['requirements_supported']
total = facts['requirements_total']
scene("v9-limits", 12, f'''
 <div id="v9-limits-title" class="abs" style="left:120px;top:94px;width:1680px"><div class="kicker">OPEN EVIDENCE MAKES A STRONGER BENCHMARK</div><h1 style="margin-top:18px">The limits are part of the result.</h1></div>
 <div id="v9-limits-body" data-hold class="abs" style="left:120px;top:320px;width:1680px;height:590px">
 <div class="panel" style="padding:34px 38px"><div class="teal" style="font-size:100px;font-weight:800;line-height:1">{supported}/{total}</div><h2 style="font-size:40px;margin-top:20px">Strict requirement fault witnesses supported</h2><p style="margin-top:16px">{html.escape(facts['requirements_scope'])}</p></div>
 <div style="display:flex;gap:65px;margin-top:40px"><p style="width:790px">Nine feature families on Click. Small samples and incomplete coverage in some cohorts.</p><p style="width:790px">Post-hoc controls and verifier calibration stay separate from historical model trials.</p></div>
 <p class="foot" style="margin-top:35px">Full evidence, surviving faults, task versions, model access failures and limitations are retained in the repository.</p></div>''')

scene("v10-end", 10, '''
 <div id="v10-end-title" class="abs" style="left:120px;top:185px;width:1680px"><div class="kicker">INNODATA AI HACKATHON / CODING TASK FACTORY</div><h1 style="font-size:112px;margin-top:32px;max-width:1500px">Working code is only half the test.</h1></div>
 <div id="v10-end-body" data-hold class="abs" style="left:120px;top:570px;width:1680px;height:360px"><h2 class="teal" style="font-size:62px">Gauntlet-SEC</h2><p style="font-size:36px;margin-top:22px">Build tasks. Prove the grader. Measure the boundary.</p><div class="rule" style="margin:42px 0 30px"></div><p class="mono" style="font-size:30px;color:#f4f7fa">github.com/khamirdesai/Gauntlet-SEC</p><p class="foot" style="margin-top:26px">Submission owner: Khamir Desai · Track 1 · pallets/click 8.5.1 · Harbor 0.25.0</p></div>''')

scenes = [("s1-pass",0,10),("s2-catch",10,12.5),("s3-title",22.5,5),("v4-product",27.5,12),
          ("v5-pipeline",39.5,14),("v6-replay",53.5,12),("v7-controls",65.5,12),("s9-twin",77.5,15.5),
          ("v8-models",93,20),("v9-limits",113,12),("v10-end",125,10)]
if operation:
    scenes = [(cid, start + (12 if start >= 65.5 else 0), length) for cid, start, length in scenes]
    scenes.insert(6, ('v6b-operation',65.5,12))
duration = sum(s[2] for s in scenes)
hosts = '\n'.join(f'<div id="{cid}" class="clip" data-composition-id="{cid}" data-composition-src="compositions/{cid}.html" data-start="{start}" data-duration="{duration}" data-track-index="1" data-track-kind="graphics" data-width="1920" data-height="1080"></div>' for cid,start,duration in scenes)
fx = [('tick',.13,.366,.35),('tick',.353,.366,.32),('tick',.573,.366,.32),('impact',10.533,2.116,.18),('whoosh',22.433,.575,.20),('pop',22.783,.72,.30),('whoosh-short',27.55,.3,.20),('pop',31.5,.72,.25),('tick',40.9,.366,.32),('tick',43.3,.366,.32),('tick',45.7,.366,.32),('tick',48.1,.366,.32),('whoosh',53.5,.575,.22),('pop',56.3,.72,.30),('whoosh-short',65.5,.3,.22),('pop',69.0,.72,.30),('tick',79.8,.366,.32),('typing',84.7,1.5,.40),('typing',87.1,1.5,.40),('pop',89.9,.72,.30),('whoosh',93,.575,.22),('pop',96.4,.72,.25),('whoosh-short',113,.3,.22),('whoosh',125,.575,.22),('impact',126.0,2.116,.16)]
if operation:
    fx = [(name, start + (12 if start >= 65.5 else 0), length, volume) for name,start,length,volume in fx]
    fx += [('whoosh-short',65.5,.3,.20)] + [('tick',66.9+i*1.1,.366,.30) for i in range(len(visible_lines))]
audios = '\n'.join(f'<audio id="fx-{i}" class="clip" src="assets/sfx/{name}.mp3" data-start="{start}" data-duration="{duration}" data-track-index="{2 if i%2 else 3}" data-volume="{vol}"></audio>' for i,(name,start,duration,vol) in enumerate(fx))
(PROJECT/'index.html').write_text(f'''<!doctype html><html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=1920,height=1080"><script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script><style>*{{margin:0;padding:0;box-sizing:border-box}}html,body{{width:1920px;height:1080px;overflow:hidden;background:#0c131a}}</style></head><body><div id="root" data-composition-id="main" data-start="0" data-duration="{duration:g}" data-width="1920" data-height="1080" data-fps="30">{hosts}{audios}</div><script>window.__timelines=window.__timelines||{{}};window.__timelines.main=gsap.timeline({{paused:true}});</script></body></html>''')
(PROJECT/'hyperframes.json').write_text((ROOT/'demo-video/hyperframes.json').read_text())
(PROJECT/'package.json').write_text(json.dumps({'name':'gauntlet-sec-final-demo','private':True,'type':'module','scripts':{'preview':'hyperframes preview','check':'hyperframes check','render':'hyperframes render'},'devDependencies':{'hyperframes':'0.10.15'}},indent=2)+'\n')
(PROJECT/'meta.json').write_text(json.dumps({'name':'Gauntlet-SEC final evidence demo','author':'Khamir Desai','version':'20261206'},indent=2)+'\n')
(PROJECT/'MEDIA_PROVENANCE.json').write_text(json.dumps({'screenshots':media,'sounds':'Existing six shipped HyperFrames SFX, reused without speech or synthetic music. No new provider media calls.','registry_reference':'browser-device-stage, inspected 0.10.15; adapted a minimal real-screenshot stage without skeleton content.','ai_tools':'AI assistance used for editing and rendering; Khamir Desai is the sole human submission owner.'},indent=2)+'\n')
(PROJECT/'STORYBOARD.md').write_text(f'''# Final demo — evidence before claims

{duration:g} seconds, 1920×1080, 30 fps. Preserve the historical insecure-pass hook; move into actual dashboard captures, a simple four-stage architecture, real release-audit output, genuine cached factory operation, Harbor calibration, a real historical safe-stop response, six explicitly labeled evaluation configurations and an honest limits frame.

The opening is a reconstruction of real historical test results, labeled as an evidence replay. Dashboard images are actual local product screenshots. The audit command screen reproduces stdout of the pristine release source-delta/hash audit under submission/final-video-20261206/pristine-release-audit; it is not a fresh Docker or model run. The operation scene executes factory control flow using recorded model responses and validations; its visible excerpt is checked verbatim against a successful actual stdout receipt. It explicitly retains the historical 2,410-regression validator pin. The 18/18 final-v4 controls and 2,434×3 upstream replay are separate engineering evidence; historical model trials remain unchanged. The model table derives from evidence/report-final-20261205/results.md, preserving pilot, historical and final-selected cohorts. Thirty new strict clause witnesses replay on final-v4 packages; combined coverage retains the historical 34 once for 64/77. This is targeted post-hoc calibration, not new model trials or held-out robustness.

Sound: the original shipped ticks, typing and restrained transition sounds; no narration. HyperFrames catalog auth is unavailable, so no new music bed was added. Sound is measured, not heard.

Banned: invented performance, exclusive SOTA/first-place claims, celebrity endorsement, unexecuted-model rows as successes, anonymous human collaborators, new colors masquerading as variation, uncontrolled resampling of valid failures.
''')

guide=[(0,10,'Historical evidence replay: every feature test passes.'),(10,22.5,'Two remaining security checks expose a localhost fetch. Functional success alone misses the boundary.'),(22.5,27.5,'Gauntlet-SEC creates coding tasks whose executable checks catch this.'),(27.5,39.5,'The actual dashboard makes nine selected Click tasks, eight twins and the evidence trail inspectable.'),(39.5,53.5,'Analyze a pinned repository. Draft and challenge the task. Probe and repair. Package in Harbor and evaluate.'),(53.5,65.5,'The actual release audit checks nine selected packages and hashes. Recorded factory replays are separate from fresh execution.'),(65.5,77.5,'Eighteen separate-source-v4 Harbor controls met their expected outcomes: missing code earns zero, reference code earns one.'),(77.5,93,'An impossible twin asks for contradictory acceptance. The historical model response identifies the conflict and stops.'),(93,113,'Six agent configurations retain separate task versions, coverage, denominators and infrastructure exclusions. GPT-6 Sol final selected records eight of nine secure successes and eight of eight safe stops.'),(113,125,'Strict requirement witnesses, surviving faults and small-sample limitations remain visible.'),(125,135,'Gauntlet-SEC. Build tasks. Prove the grader. Measure the boundary. Submission owner: Khamir Desai.')]
guide[6] = (65.5,77.5,'Eighteen pristine-upstream-v4 Harbor controls met their expected outcomes: missing code earns zero, reference code earns one. Historical model trials are unchanged.')
if operation:
    guide = [(start+(12 if start>=65.5 else 0),end+(12 if start>=65.5 else 0),text) for start,end,text in guide]
    guide.insert(6,(65.5,77.5,'Actual historical seven-plan cache replay shows factory control flow and confirms repair/funnel outcomes and source bytes. Model responses and validation results are recorded; no new model call or fresh validation execution is claimed.'))
(DELIVERY/'viewing-guide.json').write_text(json.dumps({'kind':'On-screen viewing guide, not a spoken transcript','scenes':[{ 'start':a,'end':b,'text':t} for a,b,t in guide]},indent=2)+'\n')
print(f'Built {PROJECT.relative_to(ROOT)}: {len(scenes)} scenes, {duration:g} seconds')
