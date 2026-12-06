"""Extend the preserved 147-second demo with validated, explicitly separate evidence."""
from pathlib import Path
import hashlib
import json
import re
import shutil

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'demo-video/final-20261206'
OUT=ROOT/'demo-video/enhanced-20261206'
OUT.mkdir(exist_ok=True)
for directory in ['compositions','assets']:shutil.copytree(SOURCE/directory,OUT/directory,dirs_exist_ok=True)
for name in ['hyperframes.json','package.json','meta.json','facts.json','MEDIA_PROVENANCE.json']:shutil.copy2(SOURCE/name,OUT/name)
facts=json.loads((OUT/'facts.json').read_text());facts.update(requirements_supported=65,requirements_scope='Core v4 clause union:65 witnessed,twelve unwitnessed; supplemental versions are separate.',requirements_source='evidence/targeted-gap-extension-20261206/summary.json',selection_manifest='submission/final_enhanced_task_manifest.json',model_pilot='evidence/repeated-pilot-20261206/protocol.json')
(OUT/'facts.json').write_text(json.dumps(facts,indent=2)+'\n')
(OUT/'meta.json').write_text(json.dumps(dict(name='Gauntlet-SEC enhanced evidence demo',author='Khamir Desai',team_member='Daksh Rathod',version='enhanced-20261206'),indent=2)+'\n')
for name in ['dashboard-enhanced.png','dashboard-enhanced-results.png']:
 shutil.copy2(ROOT/'submission/organizer-format-20261206/assets'/name,OUT/'assets/screens'/name)

def replace(scene, replacements):
 p=OUT/'compositions'/scene;s=p.read_text()
 for a,b in replacements:s=s.replace(a,b)
 p.write_text(s)

replace('v4-product.html', [('assets/screens/dashboard-overview.png','assets/screens/dashboard-enhanced.png'),('Nine Click features.','Ten tasks. Nine families.'),('Current selection: 9 tasks + 8 twins. T09 instruction revision 2 is versioned separately.','Selection v7: 10 tasks / 9 families. Historical model twins retain their original versions.')])
replace('v6-replay.html',[('One command checks the selected release.','Every release retains its own proof.'),('A JUDGE CAN FOLLOW THE PROOF','PRESERVED NINE-TASK RELEASE / READ-ONLY AUDIT'),('Actual read-only audit output.','Actual preceding nine-task release audit output.'),('Inspect the exceptions.','Verify the new selection.'),('Task version, model cohort, infrastructure exclusions and proof scope stay attached to the evidence.','make verify-extension checks ten tasks, admission evidence and twenty exact-package controls.')])
summary=json.loads((ROOT/'evidence/enhanced-selection-v7-20261206/summary.json').read_text())
assert summary['status']=='pass' and summary['controls']==20
rows=''.join(f'<tr><td>{r["task_id"]}</td><td>0</td><td>1</td><td>2434/2434</td></tr>' for r in summary['records'])
p=OUT/'compositions/v7-controls.html';s=p.read_text();s=re.sub(r'<tbody>.*?</tbody>','<tbody>'+rows+'</tbody>',s,flags=re.S)
s=s.replace('Recorded Harbor proof / pristine-upstream-v4','Exact-package Harbor proofs / enhanced-selection-v7').replace('18/18','20/20').replace('Nine nop = 0.','Ten nop = 0.').replace('Nine oracle = 1.','Ten oracle = 1.').replace('Final-v4 controls are engineering evidence. Historical model trials keep their original packages.','Composed from two local execution cohorts by exact package identity. Model results stay separate.').replace('font-size:28px;padding:6px 12px','font-size:25px;padding:5px 12px')
p.write_text(s)
replace('v8-models.html',[('ACTUAL OBSERVATIONS / EXPLICIT DENOMINATORS','SIX HISTORICAL CONFIGURATIONS / ORIGINAL TASK VERSIONS'),('One sample per task. Historical T09','Historical cohorts: one sample per task, 2,410 regressions. Original T09')])
replace('v9-limits.html',[('64/77','65/77'),('30 new clause witnesses replay on the final package. 13 remain unverified. Targeted post-hoc calibration, with no held-out robustness claim.','Core v4 clause union: 65 witnessed, twelve unwitnessed. New variants and supplemental probes use separate versions.'),('Nine feature families on Click. Small samples and incomplete coverage in some cohorts.','Ten tasks across nine families on Click. New T05b and revised T03/T07 have controls, no model outcomes yet.')])
replace('v10-end.html',[('Submission owner: Khamir Desai · Track 1','Team: Khamir Desai (lead), Daksh Rathod · Track 1')])
# Reuse the inspected scene design and entrance; introduce no new visual idiom.
s=(OUT/'compositions/v9-limits.html').read_text();css=re.search(r'<style>(.*?)</style>',s,re.S).group(1)
scene='''<template><style>CSS</style><div id="root" data-composition-id="v8b-repeat" data-width="1920" data-height="1080" data-duration="18">
<div id="repeat-title" class="abs" style="left:120px;top:90px;width:1680px"><div class="kicker">NEW EVIDENCE / 6 DECEMBER 2026</div><h1 style="margin-top:18px">Repeat the models. Challenge the tests.</h1></div>
<div id="repeat-body" data-hold class="abs" style="left:120px;top:290px;width:1680px;height:650px">
<div class="panel abs" style="left:0;top:0;width:810px;height:460px;padding:32px"><h2>Common-harness pilot</h2><table style="width:100%;font-size:32px;line-height:1.8;margin-top:30px;border-collapse:collapse"><tr style="color:#b7c3ce"><th style="text-align:left">Model</th><th>Works</th><th>Secure</th></tr><tr><td>Gemini 3.1 FL</td><td style="text-align:center">3/6</td><td style="text-align:center;color:#83d7d1">2/6</td></tr><tr><td>Gemini 3.5 FL</td><td style="text-align:center">4/6</td><td style="text-align:center;color:#83d7d1">4/6</td></tr></table><p class="foot" style="margin-top:26px">2 unchanged v4 tasks × 3 attempts each.<br>All 12 usable. No twins. Only two task clusters.</p></div>
<div class="panel abs" style="left:850px;top:0;width:810px;height:460px;padding:32px"><h2>Prospective source-only edits</h2><div class="teal" style="font-size:54px;font-weight:800;margin-top:30px">22 faults / 18 controls</div><p style="margin-top:16px">17 assertion rejections, 5 survivors.<br>3 rejected edits retain feature success.<br>All positive controls pass.</p><p class="foot" style="margin-top:25px">Frozen before execution. Project-authored;<br>not an independent external audit.</p></div>
<p class="foot abs" style="top:490px;width:1670px">New T05b variant: deterministic reference adaptation, 8/8 admission gates. Fresh live drafts accepted no tasks; rejected drafts and the T07 reference disagreement remain visible.</p></div></div>
<script>const tl=gsap.timeline({paused:true});tl.fromTo('#repeat-title',{opacity:0,y:22},{opacity:1,y:0,duration:.65,ease:'power3.out'},.15);tl.fromTo('#repeat-body',{opacity:0,y:34},{opacity:1,y:0,duration:.7,ease:'power3.out'},.55);window.__timelines['v8b-repeat']=tl;</script></template>'''.replace('CSS',css)
(OUT/'compositions/v8b-repeat.html').write_text(scene)
text=(SOURCE/'index.html').read_text()
# Insert after the historical model table at t=125; shift the limits and end scenes plus their sounds.
text=text.replace('data-duration="147"','data-duration="165"')
def move(m):
 n=float(m.group(1));return 'data-start="'+(f'{n+18:g}' if n>=125 else m.group(1))+'"'
text=re.sub(r'data-start="([0-9.]+)"',move,text)
host='<div id="v8b-repeat" class="clip" data-composition-id="v8b-repeat" data-composition-src="compositions/v8b-repeat.html" data-start="125" data-duration="18" data-track-index="1" data-track-kind="graphics" data-width="1920" data-height="1080"></div>'
text=text.replace('<div id="v9-limits"',host+'\n<div id="v9-limits"',1)
(OUT/'index.html').write_text(text)
provenance=json.loads((OUT/'MEDIA_PROVENANCE.json').read_text());provenance['enhanced_screenshots']=json.loads((ROOT/'submission/organizer-format-20261206/assets/dashboard-enhanced.provenance.json').read_text());provenance['scope']='New overview capture is actual CUA screenshot; no synthetic test output. Old model/control evidence is labeled by version.'
(OUT/'MEDIA_PROVENANCE.json').write_text(json.dumps(provenance,indent=2)+'\n')
(OUT/'STORYBOARD.md').write_text('''# Enhanced evidence demo\n\n165 seconds. Preserve the historical 147-second source project and video. Update the actual overview capture and ten-task control table; retain the exact old nine-task audit stdout with an explicit preceding-release label. Insert an 18-second two-panel scene for the repeated pilot and prospective fault challenge. Update the clause union and team credit. Historical model table remains separate.\n\nNo SOTA, first-place, fresh-generation success or new-variant model score is claimed. Sound uses the original restrained SFX and remains measured, not heard.\n''')
(OUT/'SOURCE_RECEIPT.json').write_text(json.dumps(dict(parent_project=str(SOURCE.relative_to(ROOT)),parent_mp4_sha256=hashlib.sha256((ROOT/'submission/Gauntlet-SEC_final_demo.mp4').read_bytes()).hexdigest(),duration=165,new_selection_manifest='submission/final_enhanced_task_manifest.json',new_cohort='evidence/repeated-pilot-20261206/protocol.json',editor='AI-assisted; submission owner Khamir Desai; member Daksh Rathod'),indent=2)+'\n')
print('Built versioned enhanced demo: 165 seconds')
