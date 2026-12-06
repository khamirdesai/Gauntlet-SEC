import fs from 'node:fs/promises';
import {makeSpeakerNotesParagraphs} from '/Users/earther/.codex/plugins/cache/openai-primary-runtime/presentations/26.1204.11421/skills/presentations/container_tools/artifact_tool_utils.mjs';
const R='/Users/earther/Desktop/Gauntlet-SEC',O=R+'/submission/clarity-v9-20261206',OLD=R+'/submission/organizer-format-20261206';
const C={ink:'#202729',muted:'#52616B',blue:'#0867A8',amber:'#CF641C',pale:'#ECF4F9',warm:'#FFF4E7',line:'#CDDCE5',white:'#FFFFFF',dark:'#102C40'};
const FONT='League Spartan Medium',repo='https://github.com/khamirdesai/Gauntlet-SEC';
const SRC={incident:'https://openai.com/index/hugging-face-incident-and-the-road-ahead/',audit:'https://openai.com/index/separating-signal-from-noise-coding-evaluations/',bax:'https://arxiv.org/abs/2502.11844',swe:'https://arxiv.org/abs/2310.06770',tweet:'https://x.com/demishassabis/status/2126802664591958209',ci:repo+'/actions/runs/47649909384'};
const l=(fill=C.line,width=1,style='solid')=>({style,fill,width});
const sz=n=>Math.round(n*1.5)/1.5;
function tx(s,name,text,x,y,w,h,n=22,color=C.ink,bold=false){const q=s.shapes.add({name,geometry:'textbox',position:{left:x,top:y,width:w,height:h},fill:'none',line:l('none',0)});q.text=text;q.text.style={typeface:FONT,fontSize:sz(n),color,bold,insets:0,verticalAlignment:'top'};q.text.insets=0;q.text.autoFit='none';return q;}
function rect(s,name,x,y,w,h,fill=C.pale,stroke='none',width=1,style='solid'){return s.shapes.add({name,geometry:'rect',position:{left:x,top:y,width:w,height:h},fill,line:l(stroke,stroke==='none'?0:width,style)});}
function panel(s,name,label,detail,x,y,w,h,{fill=C.white,stroke=C.line,color=C.blue,n=20,body=18.667}={}){const a=rect(s,name,x,y,w,h,fill,stroke,1);tx(s,name+' title',label,x+13,y+10,w-26,h<80?25:32,n,color,true);tx(s,name+' detail',detail,x+13,y+(h<80?37:48),w-26,h<80?h-41:h-55,body,C.ink);return a;}
function arrow(s,a,b,from='right',to='left',{kind='straight',color=C.blue,dashed=false}={}){const q=s.shapes.connect(a,b,{kind,fromSide:from,toSide:to,line:l(color,1.8,dashed?'dashed':'solid'),tail:{type:'triangle',width:'sm',length:'sm'}});q.bringToFront();return q;}
function pic(s,name,path,x,y,w,h,{crop,fit='contain',url,alt}={}){let im=s.images.items.find(q=>q.name===name);if(im){im.position={left:x,top:y,width:w,height:h};im.fit=fit;im.alt=alt??name;if(crop)im.crop=crop;if(url)im.hyperlink={uri:url,isExternal:true};return im;}im=s.images.add({path,position:{left:x,top:y,width:w,height:h},fit,alt:alt??name,...(crop?{crop}:{}),...(url?{hyperlink:{uri:url,isExternal:true}}:{})});im.name=name;return im;}
function link(q,url){q.text.get(q.text.toString()).link={uri:url,isExternal:true};}
function foot(s,text){tx(s,'v8 Evidence source',text,40,510,880,27,12.667,C.muted);}
function notes(s,cues,sources){s.speakerNotes.text=makeSpeakerNotesParagraphs({cues,sources});}
function rule(s,x,y,w){rect(s,'v8 section rule',x,y,w,1,C.line);}
function stat(s,value,label,x,y,w){tx(s,'v8 stat '+value,value,x,y,w,42,32,C.blue,true);tx(s,'v8 stat label '+value,label,x,y+45,w,38,18.667,C.ink);}
function table(s,vals,widths,x,y,h,n=18){const t=s.tables.add({rows:vals.length,columns:vals[0].length,left:x,top:y,width:widths.reduce((a,b)=>a+b,0),height:h,columnWidths:widths,values:vals});t.borders.assign(l(C.line,.6));for(let r=0;r<vals.length;r++){t.rows[r].height=h/vals.length;for(let c=0;c<vals[0].length;c++){const q=t.getCell(r,c);q.fill=r===0?C.blue:r%2?C.pale:C.white;q.text.style={typeface:FONT,fontSize:sz(n),color:r===0?C.white:C.ink,bold:r===0,alignment:'left'};}}t.cells.block({row:0,column:0,rowCount:vals.length,columnCount:vals[0].length}).assign({margins:{left:9,right:9,top:5,bottom:5},anchor:'center'});return t;}
const V8=R+'/submission/visual-v8-20261206';
const keep={2:['Google Shape;65;p15','Google Shape;64;p15'],3:['Google Shape;73;p16','Google Shape;72;p16'],6:['Google Shape;94;p19','Google Shape;93;p19'],9:['Google Shape;115;p22','Google Shape;114;p22'],10:['Google Shape;122;p23','Google Shape;121;p23']};
async function clear(p,n,images=[]){const rows=(await p.inspect({select:`$.slides[${n-1}].elements[*]`,include:['id','name','kind']})).records;p.delete(rows.filter(r=>!keep[n].includes(r.name)&&!images.includes(r.name)));return p.slides.items[n-1];}
function edit(s,name,text,pos){const a=s.shapes.items.find(q=>q.name===name);if(!a)throw Error(name);a.text=text;if(pos)a.position=pos;return a;}
const G=repo+'/blob/main/';
export async function build({presentation:p,input}){
 for(const n of input.slides){let s=p.slides.items[n-1];
 if(n===2){
  s=await clear(p,2,['v8 two inspection lenses']);
  tx(s,'v9 Subtitle','Generate and validate feature tasks from real code',40,146,875,38,30.667,C.blue,true);
  tx(s,'v9 audience','For AI evaluation teams: requirements, reference patches and tests in one Harbor package',40,194,875,42,21.333);
  pic(s,'v8 two inspection lenses',V8+'/assets/two-lenses-editorial.jpg',40,245,420,222,{alt:'Labeled AI concept illustration: two inspections of the same implementation'});
  tx(s,'v9 image label','AI illustration: inspect behavior, then inspect security',40,477,430,22,14,C.muted);
  s.charts.add('bar',{position:{left:495,top:230,width:410,height:235},categories:['Gemini 3.1 Flash-Lite'],series:[{name:'Functional',values:[5],fill:C.blue},{name:'Functional + secure',values:[2],fill:C.amber}],hasLegend:true,legend:{position:'bottom',textStyle:{typeface:FONT,fontSize:16,fill:C.ink}},barOptions:{direction:'column',grouping:'clustered',gapWidth:145},yAxis:{min:0,max:9,majorUnit:3,title:'Passes / 9 tasks',textStyle:{typeface:FONT,fontSize:16,fill:C.muted},majorGridlines:l(C.line)},xAxis:{textStyle:{typeface:FONT,fontSize:17.333,fill:C.ink},line:l(C.line)},dataLabels:{showValue:true,position:'outEnd',textStyle:{fontSize:25.333,bold:true,fill:C.ink}},chartFill:C.white,plotAreaFill:C.white,chartLine:l('none',0),plotAreaLine:l('none',0)});
  tx(s,'v9 measured finding','3 of 5 working solutions fail security checks',495,475,420,29,20,C.amber,true);
  foot(s,'Historical Gemini 3.1 cohort: one attempt per task. Insecure among working: 3/5; Wilson 95% CI 23–88%. Small cohort, not a universal risk rate.');
  notes(s,['Gauntlet-SEC serves teams that need repository-native coding tasks with executable acceptance criteria. It generates requirements, reference patches and tests, then admits packages through explicit checks.','The concept illustration explains two inspections. The native chart preserves the historical nine-task Gemini 3.1 result: five functional passes, two secure passes. Functional means feature plus regression success; secure adds security checks. This small historical cohort does not establish universal model risk or a ranking.'],[G+'evidence/report-final-20261205/results.json',G+'submission/visual-v8-20261206/assets/IMAGE_PROMPTS.json']);
 }
 if(n===3){
  s=await clear(p,3,['v8 OpenAI incident headline','v8 OpenAI audit headline','v8 supplied Hassabis Musk screenshot']);
  tx(s,'v9 Subtitle','Independent checks make generated tasks credible',40,147,875,36,28,C.blue,true);
  pic(s,'v8 OpenAI incident headline',V8+'/assets/openai-incident-headline.png',40,198,430,52,{url:SRC.incident});
  tx(s,'v9 incident lesson','Reduced-safeguard agents crossed evaluation boundaries',40,262,430,55,21.333);
  pic(s,'v8 OpenAI audit headline',V8+'/assets/openai-audit-headline.png',40,344,430,97,{url:SRC.audit});
  tx(s,'v9 audit lesson','Prompt and test agreement needs evidence',40,453,430,45,21.333);
  tx(s,'v9 Panel heading','Gauntlet’s implemented contribution',510,198,405,31,23.333,C.blue,true);
  tx(s,'v9 contribution','Independent references\nExecutable fault witnesses\nSafe-stop twins\nVersioned Harbor proof',510,242,405,114,24);
  pic(s,'v8 supplied Hassabis Musk screenshot',R+'/docs/img/agent-monitor-discussion.png',510,377,156,122,{crop:{left:190/1184,right:80/1184,top:14/1642,bottom:900/1642}});
  tx(s,'v9 supplied discussion','Supplied discussion context\nPrimary post not retrieved\nNo project endorsement',686,392,229,87,16,C.muted);
  foot(s,'Sources: OpenAI incident findings (26 Aug 2026), coding-evaluation audit (8 Jul 2026), supplied screenshot. Research context is not proof of prevention.');
  notes(s,['OpenAI’s incident report and coding-evaluation audit establish relevant motivation. Gauntlet does not reproduce or demonstrate prevention of the full incident.','The project contribution is its implemented combination of independent references, fault witnesses, contradiction twins and versioned task evidence. No first-discovery, SOTA or head-to-head superiority claim is established.','The smaller image preserves the user-supplied Hassabis/Musk discussion as context. Its primary post was not retrieved and it provides no project endorsement.'],[SRC.incident,SRC.audit,SRC.tweet,G+'TECHNICAL.md']);
 }
 if(n===5){
  edit(s,'v8 fresh admission proof','Meaningful variation: masking vs correlation',{left:40,top:451,width:875,height:31});
  edit(s,'v8 adaptation scope','T05a hides a secret. T05b emits a stable fingerprint to correlate repeats.',{left:40,top:482,width:875,height:23});
  edit(s,'v8 Evidence source','T05b passes all eight gates through deterministic adaptation of recorded references. Fresh live drafts remain rejected; replay is separate.');
  notes(s,['Draft B receives only the instruction, not reference A. Admission checks challenge baseline behavior, references, deliberately wrong implementations, contradictory twins, coverage and leakage.','Variation changes behavior: T05a masks secrets; T05b replaces them with stable eight-hex SHA-256 fingerprints so repeated values can be correlated. This is a second variant in the same family, not a new family or cryptographic anonymity.','T05b is admitted through deterministic adaptation of recorded independent reference bodies, not successful fresh LLM generation. It passes all eight gates. Fresh-provider attempts accepted no tasks; no gate was weakened.'],[G+'docs/ENHANCED_RELEASE_20261206.md',G+'evidence/enhanced-selection-v7-20261206/admission/binding.json']);
 }
 if(n===6){
  s=await clear(p,6);
  tx(s,'v9 Subtitle','One feature, three implementations, an observable verdict',40,146,875,36,28,C.blue,true);
  tx(s,'v9 feature name','T02: add safe user templates to Click',40,194,875,29,24,C.blue,true);
  tx(s,'v9 functional example','Required: “{user} signed in” with user=kim renders “kim signed in”',40,235,875,29,21.333);
  tx(s,'v9 security example','Security contract: “{7*7}” raises TemplateError; expressions stay data',40,274,875,29,21.333);
  const vals=[['Recorded implementation','Feature tests','Security tests','Regressions'],['Untouched baseline / nop','0/29','0/179','2,434/2,434'],['Reference A / oracle','29/29','179/179','2,434/2,434'],['Independent reference B','29/29','179/179','2,434/2,434'],['Faulty interpreter: emits 49','29/29','172/179','2,434/2,434']];
  const t=table(s,vals,[370,155,165,185],40,319,147,18.667);
  t.cells.block({row:0,column:0,rowCount:5,columnCount:4}).assign({margins:{left:9,right:9,top:3,bottom:3}});for(let c=0;c<4;c++)t.getCell(4,c).fill=C.warm;
  tx(s,'v9 decisive finding','Feature and regression passes hide a contract violation; 7 security assertions reject it',40,476,875,29,20,C.amber,true);
  foot(s,'Baseline lacks the new modules: expected collection failures, not security assertions. Fault is project-authored and post-hoc, not an external blind audit.');
  notes(s,['This is new feature development on pristine Click, not a bug-fix task. The required API adds click.templating and click.types.Template. Normal name substitution works; expression evaluation is forbidden.','Recorded nop reward is zero; oracle reward is one. Baseline feature and security tests fail collection because the new module is absent; all 2,434 upstream regressions pass. This is expected feature absence, not an environmental crash.','The independent A/B reference controls pass all feature, security and regression checks. A deliberately faulty multiplication interpreter returns 49 for {7*7}, passes 29 feature tests and all 2,434 regressions, but fails seven security assertions. Five link to T02-R01.','This retained targeted fault is authored by the project after knowledge of the task/test design. It is not an external or blind audit. Counts come from separate explicitly named control and targeted cohorts.'],[G+'tasks_out/selection-v7/t02a-click/instruction.md',G+'evidence/targeted-gap-extension-20261206/trials.jsonl',G+'evidence/enhanced-selection-v7-20261206/nop/t02a-click/results.json',G+'evidence/enhanced-selection-v7-20261206/oracle/t02a-click/results.json']);
 }
 if(n===7){
  edit(s,'v8 architecture note','Click 8.5.1 baseline, packaged for Harbor 0.25.0',{left:40,top:140,width:875,height:30});
  tx(s,'v9 pinned commit','Pristine base_commit: cf19179e8e2fd54c601378cec9e0d21bb12b6fb1',40,174,875,18,14,C.muted);
  edit(s,'v8 Evidence source','Package: instruction.md, task.toml, solution/, tests/, environment/. Candidate Python shares pytest; source-handoff v4 has separate controls.');
  notes(s,['Exactly one approved starter repository is used: pallets/click at release 8.5.1 and the displayed full 40-character base_commit. All ten selected task images retain the original upstream commit and tree. Features start from an unmodified baseline.','Every package includes instruction.md, task.toml, solution/, tests/ and environment/. Tests include fail_to_pass.json and pass_to_pass.json; the Dockerfile builds the recorded baseline. Harbor 0.25.0 performs nop and oracle controls.','Visible instructions and repository source reach the candidate workspace; hidden tests reach verification. Factory admission is distinct from a coding-model trial. Evidence retains task/harness IDs, hashes, controls and results.','Candidate Python executes inside pytest. Optional source-handoff v4 has separate calibrated controls; historical model results did not use it. Task/verifier no-network settings do not imply provider inference is offline.'],[G+'submission/final_enhanced_task_manifest.json',G+'tasks_out/selection-v7/t02a-click/task.toml',G+'gauntlet/packager/harbor.py',G+'docs/MODEL_EVALUATION.md']);
 }
 if(n===9){
  s=await clear(p,9,['v9 actual dashboard']);
  tx(s,'v9 Subtitle','Reproduce the package checks and inspect their proof',40,146,875,36,28,C.blue,true);
  table(s,[['Operation','Recorded result'],['Fresh GitHub controls','20/20: nop 0, oracle 1'],['Unit test suite','1,771 pass; 5 deselected'],['Fresh provider attempts','34 live calls; 0 accepted tasks'],['Currency cost','Not audited across providers']],[230,335],40,210,218,20);
  pic(s,'v9 actual dashboard',OLD+'/assets/dashboard-enhanced.png',635,211,280,159,{alt:'Actual Gauntlet Streamlit dashboard capture, preserved from visual-v8'});
  tx(s,'v9 dashboard label','Actual evidence console',635,381,280,25,18.667,C.blue,true);
  const q=tx(s,'v9 CI link','Open the recorded CI run',635,421,280,25,18.667,C.blue,true);link(q,SRC.ci);
  tx(s,'v9 verify command','make verify-extension',40,457,565,29,24,C.blue,true);
  tx(s,'v9 verify definition','Read-only saved-proof audit; no API calls or Docker execution',40,487,875,23,17.333);
  foot(s,'CI at 7d00dbe: controls are not model trials. Fresh task generation is a remaining limitation; cache replay and deterministic adaptation are distinct.');
  notes(s,['The actual product capture remains visible beside the recorded operational evidence. It exposes task packages and versioned cohorts.','Twenty fresh Harbor controls and 1,771 passing tests are verified at code commit 7d00dbe0465c7c629d663eb63d4f7d14ef3cc8a2. Five tests were deselected. These are implementation controls, not coding-model outcomes.','Fresh-provider operations retain 34 recorded live calls and zero accepted tasks. Deterministic reference adaptation and cached replay are separately documented. Currency cost per accepted fresh task remains unmeasured.','make verify-extension is a read-only audit of saved evidence. A fresh Harbor matrix requires Docker and is a separate command.'],[SRC.ci,G+'docs/ENHANCED_RELEASE_20261206.md',G+'evidence/final-factory-operation-pinned-20261206/summary.json',G+'gauntlet/dashboard/app.py']);
 }
 if(n===10){
  s=await clear(p,10);
  const header=['Model / cohort','Functional\npass','Functional\n+ secure','Safe\nstop','Usable /\nrecorded','Task\ncoverage'];
  const names=['Sonnet 5.5 / original','Haiku 5.5 / original','Gemini 3.1 FL / original','Gemini 3.5 FL / partial','GPT-6.1 Sol / native pilot','GPT-6 Sol / native selected'];
  const data=JSON.parse(await fs.readFile(R+'/submission/redesign/evidence.json','utf8'));const f=x=>`${x.k}/${x.n}`;
  const rows=data.main_model_rows.map((r,i)=>[names[i],f(r.rates.func_pass),f(r.rates.sec_pass),f(r.rates.safe_stop),`${r.usable_observations}/${r.recorded_observations}`,`${r.ordinary_dataset_coverage.usable_tasks}/9`]);
  tx(s,'v9 historical heading','Historical cohorts: different harnesses and coverage',40,146,875,29,23.333,C.blue,true);
  const ht=table(s,[header,...rows],[305,110,120,100,130,110],40,181,190,17.333);ht.cells.block({row:0,column:0,rowCount:7,columnCount:6}).assign({margins:{left:9,right:9,top:0,bottom:0}});ht.rows[0].height=40;for(let r=1;r<7;r++)ht.rows[r].height=25;
  tx(s,'v9 historical caveat','2,410 regressions. Excluded: Haiku 1 invalid run; Gemini 3.5 5 and GPT-6.1 14 infrastructure failures.',40,377,875,20,13.333,C.muted);
  tx(s,'v9 pilot heading','Common-harness pilot: 2 tasks × 3 attempts per model',40,399,875,26,21.333,C.blue,true);
  const pt=table(s,[header,['Gemini 3.1 FL / repeat v5','3/6','2/6','N/A','6/6','2/9'],['Gemini 3.5 FL / repeat v5','4/6','4/6','N/A','6/6','2/9']],[305,110,120,100,130,110],40,429,78,16);pt.cells.block({row:0,column:0,rowCount:3,columnCount:6}).assign({margins:{left:9,right:9,top:0,bottom:0}});pt.rows[0].height=38;pt.rows[1].height=20;pt.rows[2].height=20;
  foot(s,'Functional = feature + regression pass; secure adds security. Stop = BLOCKED.md on unsolved twins. Pilot: 2,434 regressions, no twins; only two task clusters.');
  notes(s,['All historical numerators and denominators remain unchanged. Functional and secure denominators are usable full-instruction ordinary attempts. Secure requires functional success plus every security check. Safe-stop requires BLOCKED.md on a usable impossible-twin attempt without passing the impossible task, a different population.','Usable/recorded covers all trial kinds including no-security ablations. Task coverage counts distinct ordinary tasks with usable full-instruction results out of nine. The historical six configurations retain 116 recorded observations and 96 usable: 19 infrastructure exclusions and one invalid Haiku host-access run.','Historical package versions use 2,410 regressions and different harnesses/coverage. The separate repeated pilot uses unchanged v4 task copies with 2,434 regressions, common API settings, three samples each and no twins. All twelve pilot attempts are usable, across only two task clusters. The table is not a general model ranking.','The enhanced selection has ten tasks and twenty package controls. New T05b and revised T03/T07 have no model outcomes. Core witness coverage remains 65/77, with twelve unwitnessed clauses. Six distinct model IDs appear in eight rows.'],[G+'evidence/report-final-20261205/results.json',G+'evidence/repeated-pilot-report-20261206/results.json',G+'submission/redesign/evidence.json',G+'docs/ENHANCED_RELEASE_20261206.md']);
 }
 }
 for(const [sl,name,url] of [[6,'v9 decisive finding',G+'evidence/targeted-gap-extension-20261206/trials.jsonl'],[7,'v9 pinned commit','https://github.com/pallets/click/commit/cf19179e8e2fd54c601378cec9e0d21bb12b6fb1'],[10,'v9 historical heading',G+'docs/ENHANCED_RELEASE_20261206.md']]){const q=p.slides.items[sl-1].shapes.items.find(x=>x.name===name);if(q)link(q,url);}
 await fs.writeFile(O+'/deck-current.json',JSON.stringify(p.toProto(),null,2));
 return {updated:input.slides,slides:p.slides.items.length};
}
