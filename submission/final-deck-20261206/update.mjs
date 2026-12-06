import fs from 'node:fs/promises';
import {makeSpeakerNotesParagraphs} from '/Users/earther/.codex/plugins/cache/openai-primary-runtime/presentations/26.1204.11421/skills/presentations/container_tools/artifact_tool_utils.mjs';
const R='/Users/earther/Desktop/Gauntlet-SEC';
const OUT=R+'/submission/final-deck-20261206';
const repo='https://github.com/khamirdesai/Gauntlet-SEC';
const C={bg:'#0D141C',panel:'#15212C',panel2:'#1B2B37',white:'#EDF4F6',muted:'#A6B9C2',cyan:'#58D5D0',amber:'#EBA857',line:'#324653'};
const line=(fill=C.line,width=1)=>({style:'solid',fill,width});
const size=n=>Math.round(n*1.5)/1.5;
function txt(s,name,value,x,y,w,h,n=24,color=C.white,bold=false){const sh=s.shapes.add({name,geometry:'textbox',position:{left:x,top:y,width:w,height:h},fill:'none',line:line('none',0)});sh.text=value;sh.text.style={typeface:'Arial',fontSize:size(n),color,bold,insets:0,verticalAlignment:'top'};sh.text.insets=0;return sh;}
function set(s,name,value){const rows=s.shapes.items.filter(x=>x.name===name);if(rows.length!==1)throw Error('Expected one '+name);const sh=rows[0];sh.text.replace(sh.text.toString(),value);return sh;}
function cell(t,r,c,value){const x=t.getCell(r,c).text;x.replace(x.toString(),value);}
function notes(s,cues,sources){s.speakerNotes.text=makeSpeakerNotesParagraphs({cues,sources});}
export async function update({presentation:p}){
 const replay=JSON.parse(await fs.readFile(R+'/evidence/final-witness-replay-20261206/summary.json','utf8'));
 const release=JSON.parse(await fs.readFile(R+'/evidence/pristine-release-audit-20261206/summary.json','utf8'));
 if(replay.status!=='pass'||replay.combined_clause_witnesses!==64||replay.new_clause_witnesses_replayed!==30||release.controls!==18)throw Error('Final proof not ready');
 if(p.slides.items.length!==22&&p.slides.items.length!==23)throw Error('Unexpected deck version');
 for(const s of p.slides.items){
  for(const sh of s.shapes.items){
   if(['Title','Subtitle'].includes(sh.name)){const t=sh.text.toString();if(t.endsWith('.'))sh.text.replace(t,t.slice(0,-1));}
   if(sh.name==='Footer source')sh.text.replace(sh.text.toString(),'Final release, 6 December 2026 / versioned evidence');
  }
 }
 set(p.slides.items[0],'Cover evidence date','Final submission, 6 December 2026');
 set(p.slides.items[11],'Demo handoff','Final walkthrough + complete evidence appendices');
 set(p.slides.items[20],'Task test evidence','23 feature tests, 39 security tests\nHistorical: 2,410 regressions; final: 2,434');
 set(p.slides.items[6],'Strict witness result','64 / 77 clauses have strict fault witnesses; 13 remain unverified');
 notes(p.slides.items[6],[
  'The gate design is unchanged. Strict clause sensitivity improves from historical34/77 to64/77 through two separately versioned targeted corpus audits. These are post-hoc engineering checks, not model trials or held-out attacks.',
  'Thirty new clause witnesses are reproduced on the final exact-upstream release using24 frozen faults and14 positive controls. Every fault passes all feature tests and2434 regressions and fails a linked SEC assertion. The historical34 remain attached to their prior evidence.'
 ],[R+'/gauntlet/validator/gates.py',R+'/evidence/final-strengthening-extension-v2-20261206/summary.json',R+'/evidence/final-witness-replay-20261206/summary.json']);
 set(p.slides.items[7],'Regression note','Final packages retain all 2,434 default upstream regressions. Model cohorts keep their earlier 2,410-test versions');
 const s10=p.slides.items[9];const values=s10.shapes.items.filter(x=>x.name==='Metric value');const labels=s10.shapes.items.filter(x=>x.name==='Metric label');
 values[1].text.replace(values[1].text.toString(),'2,434 × 3');labels[0].text.replace(labels[0].text.toString(),'final release Harbor controls\n2,434 regressions per task');labels[1].text.replace(labels[1].text.toString(),'full upstream baseline\nzero failures or flaky cases');
 set(s10,'Mutation disclosure','Earlier guard ablation: 27 mutants + 9 controls. The new strict clause audit appears in Appendix K');
 notes(s10,[
  'Final exact-upstream v4 packages pass9nop0 and9oracle1 actualHarbor0.25.0 controls. All2434 regressions pass in every control. Three fresh offline upstream baseline runs also pass2434 cases, with25 platform skips and no failures/flakes. The24 less-dependent pager cases are restored.',
  'The two seven-plan cache-only factory replays are unchanged. The displayed27-mutant guard ablation remains historical:15SEC assertion rejections,2otherrejections,10survivors. It is distinct from the new corpus-derived64/77 clause audit; surviving edits are not automatically vulnerabilities.'
 ],[R+'/evidence/pristine-package-20261206/summary.json',R+'/evidence/pristine-release-audit-20261206/summary.json',R+'/evidence/full-baseline-20261206/summary.json',R+'/evidence/factory-replay-final-20261205/README.md',R+'/evidence/ablation-20261205/README.md']);
 const t11=p.slides.items[10].tables.items[0];cell(t11,2,2,'64/77 strict clause witnesses, independent controls, exact baseline');cell(t11,5,2,'Full model tables, exact lineage, replay receipts and the final demo');
 const t17=p.slides.items[16].tables.items[0];cell(t17,1,1,'More distinct feature interactions and repeated samples');cell(t17,2,0,'13 / 77 strict clause witnesses remain unverified');cell(t17,2,1,'Independent faults, including the uncovered T02 data-only clause');
 notes(p.slides.items[16],[
  'The final release preserves exactly one approved starter repository, Click, with nine distinct feature families. More repositories are research extensions, not a required compliance improvement for this single-repository track.',
  'Strict witnessed clauses are64/77 after targeted post-hoc calibration. Twelve remaining clauses have corpus faults caught by both feature and security tests, so they are excluded from the feature-passing witness count; T02-R01 has no applicable failing corpus fixture. No all-clause security or held-out guarantee is claimed.',
  'One observation per task, differing harnesses and historical revisions remain limitations. No model is reevaluated on the final2434-regression release.'
 ],[R+'/evidence/final-strengthening-extension-v2-20261206/requirements.json',R+'/evidence/final-witness-replay-20261206/summary.json',R+'/docs/LIMITATIONS.md']);
 set(p.slides.items[19],'Subtitle','The final walkthrough links the live console, package proofs and versioned results');
 set(p.slides.items[19],'Time scope','Final demo shows engineering controls and recorded model results separately. It does not claim task-generation speed superiority');
 const newFrame=OUT+'/final-demo-frame.png';try{await fs.access(newFrame);p.slides.items[19].images.items[0].replace({path:newFrame});}catch{}
 notes(p.slides.items[19],[
  'The final video is147seconds,1080p30. Its opening reconstructs a real historical insecure-pass example and labels it as an evidence replay. Dashboard screens are actual captures. The displayed final-release audit is actual read-only stdout and is separate from live Docker controls and model inference.',
  'The older124-second video remains preserved. The final film includes18 finalHarbor controls,2434×3 baseline proof, six existing model configurations and64/77 targeted witness coverage. These scopes must not be pooled into one benchmark sample count.'
 ],[R+'/submission/Gauntlet-SEC_final_demo.mp4',R+'/submission/final-video-20261206/pristine-audit-output.txt',R+'/demo-video/final-20261206/STORYBOARD.md']);
 const s22=p.slides.items[21];set(s22,'Subtitle','350 potential projects, 37 selected-source assessments across both tracks, including 24 coding projects');
 const peerRows=[
  ['TaskForge','13 gates, repeated controls, retained rejections','Clause witnesses on the exact upstream final release'],
  ['Click Task Factory','Feature tests, mutant kills and scripted grader controls','Security outcomes and model-cohort lineage'],
  ['ClauseForge','Clause-level near misses and external counterexamples','64/77 strict witnesses with explicit remaining limits'],
  ['Crucible','Large wrong-patch corpus and substantive task variation','Insecure-but-working acceptance gap and safe-stop twins']
 ];const peers=[
  'https://github.com/sandeep-sakilam/taskforge/tree/ed67a65dd3c001c27dfadb6e62d450aa3c8aa09e',
  'https://github.com/iamrahul823/click-task-factory/tree/718d0640d536ed17787a1b2b5b48e09facea3daa',
  'https://github.com/bhaveshmadisetty/ClauseForge/tree/45547275aa357d5378334557e6e0f3ac387ee3fd',
  'https://github.com/vj-io/crucible/tree/006b489041593e73ab0f68b27a42fb8f69df0d18'
 ];const peerTable=s22.tables.items[0];for(let r=0;r<4;r++)for(let c=0;c<3;c++)cell(peerTable,r+1,c,peerRows[r][c]);peerRows.forEach((row,r)=>peerTable.getCell(r+1,0).text.get(row[0]).link={uri:peers[r],isExternal:true});
 notes(s22,[
  'Bounded public GitHub discovery:588names,350potentially related projects;217coding-only,125visual-only,2both,6unassigned. Thirty-seven selected-source assessments include24coding projects. Repository names are not registered teams; exact event membership is unverified.',
  'Peer source and author-published results were read, not executed. Strengths shown are complementary engineering references. No controlled rank, speed superiority, exclusive originality or first-place claim is made. Our64/77 remains a targeted corpus-derived calibration.'
 ],[...peers,R+'/docs/HACKATHON_COMPARISON_20261206.md']);
 if(p.slides.items.length===23)p.slides.items[22].delete();
 const layout=p.layouts.items.find(x=>x.name==='Gauntlet Evidence');
 const s=p.slides.add({width:1280,height:720,layoutId:layout.id,background:{fill:C.bg}});
 txt(s,'Section label','APPENDIX K / NEW STRICT CLAUSE CALIBRATION',60,35,1160,24,15,C.cyan,true);
 txt(s,'Title','Fault witnesses cover 64 of 77 clauses',60,78,1160,108,50,C.white,true);
 txt(s,'Subtitle','Feature tests and all selected regressions pass. A linked SEC assertion must fail',60,185,1160,60,23,C.muted);
 const data=[['Cohort','Strict coverage','Positive controls','Evidence scope'],['Historical matrix','34 / 77','Recorded references','Original task validation'],['First targeted audit','45 / 77','15 / 16 pass','Failed family excluded from new credit'],['Extension v2','64 / 77','12 / 12 pass','53 corpus faults + 12 controls'],['Final v4 replay','30 new clauses\nreproduced','14 / 14 pass','24 frozen faults, 2,434 regressions each']];
 const t=s.tables.add({rows:5,columns:4,left:60,top:275,width:1160,height:273,columnWidths:[275,190,230,465],values:data});
 t.cells.block({row:0,column:0,rowCount:5,columnCount:4}).assign({textStyle:{typeface:'Arial',fontSize:size(21),color:C.white},margins:{left:13,right:13,top:6,bottom:6},anchor:'center'});t.borders.assign(line());
 for(let r=0;r<5;r++){t.rows[r].height=54.6;for(let c=0;c<4;c++){const q=t.getCell(r,c);q.fill=r===0?C.panel2:(r%2?C.panel:C.bg);q.text.style={typeface:'Arial',fontSize:size(r===0?19:21),color:r===0?C.cyan:C.white,bold:r===0,alignment:c===0||c===3?'left':'center'};}}
 txt(s,'Scope finding','30 new clause witnesses reproduced on final packages; historical 34 retained once',60,577,1160,38,25,C.cyan,true);
 const disclosure=txt(s,'Scope disclosure','Targeted post-hoc corpus calibration. 13 clauses remain unverified. No new model observations',60,622,1160,30,18,C.muted);
 disclosure.text.get(disclosure.text.toString()).link={uri:repo+'/blob/main/evidence/final-witness-replay-20261206/README.md',isExternal:true};
 s.shapes.add({name:'Footer rule',geometry:'rect',position:{left:60,top:668,width:1160,height:1},fill:C.line,line:line('none',0)});
 txt(s,'Footer owner','GAUNTLET-SEC / KHAMIR DESAI',60,682,440,18,12,C.muted);txt(s,'Footer source','Final release, 6 December 2026 / versioned evidence',500,682,650,18,12,C.muted);txt(s,'Slide number','23',1180,680,40,22,16,C.cyan,true);
 notes(s,[
  'Historical34/77 witnesses remain unchanged. First targeted campaign:21faults+16controls=37observations,15controls pass; T02 failed its independent good-fixture regression control, so no new credit for that family. Combined45/77.',
  'Extensionv2:53faults+12controls=65observations; all12controls pass. Mechanical compatibility adapters preserve planted faults. Nineteen plausible faults add19clauses, producing64/77 combined,13unverified.',
  'Final pristine-upstream-v4 replay:24 previously successful frozen faults+14positivecontrols=38 fresh offline observations, all24strict witnesses and14controls pass;30new clauses reproduce with2434P2Ptests. The historical34 are not newly rerun by this replay. Do not add30 to64 again.',
  'These are corpus-selected post-hoc sensitivity checks. They do not measure unseen fault detection, model capability, absolute security or isolation. No new model inference occurred.'
 ],[R+'/evidence/requirements-20261205/summary.json',R+'/evidence/final-strengthening-20261206/summary.json',R+'/evidence/final-strengthening-extension-v2-20261206/summary.json',R+'/evidence/final-witness-replay-20261206/summary.json']);
 for(const slide of p.slides.items){for(const shape of slide.shapes.items){const z=shape.text.fontSize;if(typeof z==='number'&&z>0)shape.text.fontSize=size(z);}for(const table of slide.tables.items)for(let r=0;r<table.rows.length;r++)for(let c=0;c<table.columns.items.length;c++){const x=table.getCell(r,c).text,z=x.fontSize;if(typeof z==='number'&&z>0)x.fontSize=size(z);}}
 const oldLinks=JSON.parse(await fs.readFile(R+'/submission/redesign/links.json','utf8'));const links=oldLinks.filter(x=>x.slide!==22);peers.forEach((url,i)=>links.push({slide:22,x:60,y:266+(i+1)*57.6,width:285,height:57.6,url}));links.push({slide:23,x:60,y:622,width:1160,height:30,url:repo+'/blob/main/evidence/final-witness-replay-20261206/README.md'});
 await fs.writeFile(OUT+'/links.json',JSON.stringify(links,null,2));
 await fs.writeFile(OUT+'/deck-final.json',JSON.stringify(p.toProto(),null,2));
 return {slides:p.slides.items.length,links:links.length,newWitnesses:30,combinedWitnesses:64,unverified:13,packageRelease:release.package_release};
}
