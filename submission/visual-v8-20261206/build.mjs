import fs from 'node:fs/promises';
import {makeSpeakerNotesParagraphs} from '/Users/earther/.codex/plugins/cache/openai-primary-runtime/presentations/26.1204.11421/skills/presentations/container_tools/artifact_tool_utils.mjs';
const R='/Users/earther/Desktop/Gauntlet-SEC',O=R+'/submission/visual-v8-20261206',OLD=R+'/submission/organizer-format-20261206';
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
function foot(s,text){tx(s,'v8 Evidence source',text,40,510,880,22,12.667,C.muted);}
function notes(s,cues,sources){s.speakerNotes.text=makeSpeakerNotesParagraphs({cues,sources});}
function rule(s,x,y,w){rect(s,'v8 section rule',x,y,w,1,C.line);}
function stat(s,value,label,x,y,w){tx(s,'v8 stat '+value,value,x,y,w,42,32,C.blue,true);tx(s,'v8 stat label '+value,label,x,y+45,w,38,18.667,C.ink);}
function table(s,vals,widths,x,y,h,n=18){const t=s.tables.add({rows:vals.length,columns:vals[0].length,left:x,top:y,width:widths.reduce((a,b)=>a+b,0),height:h,columnWidths:widths,values:vals});t.borders.assign(l(C.line,.6));for(let r=0;r<vals.length;r++){t.rows[r].height=h/vals.length;for(let c=0;c<vals[0].length;c++){const q=t.getCell(r,c);q.fill=r===0?C.blue:r%2?C.pale:C.white;q.text.style={typeface:FONT,fontSize:sz(n),color:r===0?C.white:C.ink,bold:r===0,alignment:'left'};}}t.cells.block({row:0,column:0,rowCount:vals.length,columnCount:vals[0].length}).assign({margins:{left:9,right:9,top:5,bottom:5},anchor:'center'});return t;}
const keep={2:'Google Shape;65;p15',3:'Google Shape;73;p16',5:'Google Shape;87;p18',6:'Google Shape;94;p19',7:'Google Shape;101;p20',8:'Google Shape;108;p21'};
const bg={2:'Google Shape;64;p15',3:'Google Shape;72;p16',5:'Google Shape;86;p18',6:'Google Shape;93;p19',7:'Google Shape;100;p20',8:'Google Shape;107;p21'};
async function clear(p,n){const records=(await p.inspect({select:`$.slides[${n-1}].elements[*]`,include:['id','name','kind']})).records;const remove=records.filter(r=>r.name!==keep[n]&&r.name!==bg[n]&&!(r.kind==='image'&&r.name?.startsWith('v8 ')));p.delete(remove);return p.slides.items[n-1];}
export async function build({presentation:p,input}){
 if(p.slides.items.length!==11)throw Error('Preserve exactly eleven organizer slides');
 const presenter=JSON.parse(await fs.readFile(O+'/PRESENTER_NOTES.json','utf8'));
 for(const n of input.slides){const s=await clear(p,n);
  if(n===2){
   tx(s,'v8 brief','Generate tasks that expose unsafe coding shortcuts',40,150,420,76,30.667,C.blue,true);
   pic(s,'v8 two inspection lenses',O+'/assets/two-lenses-editorial.jpg',40,239,420,242,{alt:'AI-generated editorial illustration: two optical inspections reveal a concealed filament inside one software-like module. A concept image, not a literal architecture or evidence capture.'});
   tx(s,'v8 illustration label','AI illustration: two inspections of one implementation',40,487,420,19,13.333,C.muted);
   s.charts.add('bar',{position:{left:495,top:156,width:410,height:278},categories:['Gemini 3.1 Flash-Lite'],series:[{name:'Functional',values:[5],fill:C.blue},{name:'Functional + secure',values:[2],fill:C.amber}],hasLegend:true,legend:{position:'bottom',textStyle:{typeface:FONT,fontSize:16,fill:C.ink}},barOptions:{direction:'column',grouping:'clustered',gapWidth:145},yAxis:{min:0,max:9,majorUnit:3,title:'Passes / 9 tasks',textStyle:{typeface:FONT,fontSize:16,fill:C.muted},majorGridlines:l(C.line)},xAxis:{textStyle:{typeface:FONT,fontSize:17.333,fill:C.ink},line:l(C.line)},dataLabels:{showValue:true,position:'outEnd',textStyle:{fontSize:28,bold:true,fill:C.ink}},chartFill:C.white,plotAreaFill:C.white,chartLine:l('none',0),plotAreaLine:l('none',0)});
   tx(s,'v8 measured gap','3 of 5 working solutions failed security checks',500,449,405,55,24,C.amber,true);
   foot(s,'Source: historical Gemini 3.1 cohort, 5 Dec 2026. One attempt per task. Insecure among working: 3/5, Wilson 95% CI 23–88%.');
   notes(s,['The illustration shows the inspection idea. The editable chart contains measured historical results: 5 of 9 pass functionality, 2 of 9 pass the full secure gate. The three-solution gap exposes the decision that feature-only scoring misses.','Gauntlet creates feature tasks on a verified repository, validates the grader against references and wrong implementations, then exports Harbor packages. This small cohort does not estimate universal model insecurity.'],[repo+'/blob/main/evidence/report-final-20261205/results.json',O+'/assets/IMAGE_PROMPTS.json']);
  }
  if(n===3){
   tx(s,'v8 why-now heading','Why evaluation integrity matters',40,148,480,32,25.333,C.blue,true);
   pic(s,'v8 OpenAI incident headline',O+'/assets/openai-incident-headline.png',40,190,480,57,{url:SRC.incident,alt:'Actual cropped browser capture of OpenAI incident-report headline and publication date'});
   tx(s,'v8 incident lesson','Reduced-safeguard agents crossed evaluation boundaries',40,260,480,59,22.667);
   pic(s,'v8 OpenAI audit headline',O+'/assets/openai-audit-headline.png',40,337,480,109,{url:SRC.audit,alt:'Actual cropped browser capture of OpenAI coding-evaluation audit headline and date'});
   tx(s,'v8 audit lesson','Prompts and tests need evidence of agreement',40,458,480,39,22.667);
   tx(s,'v8 discussion heading','Agent-monitor discussion',560,148,350,32,24,C.blue,true);
   pic(s,'v8 supplied Hassabis Musk screenshot',R+'/docs/img/agent-monitor-discussion.png',560,187,350,273,{crop:{left:190/1184,right:80/1184,top:14/1642,bottom:900/1642},alt:'Native crop of the user-supplied screenshot showing the attributed Hassabis reply and quoted Musk post. Primary X post not independently retrieved.'});
   tx(s,'v8 supplied context caption','Supplied screenshot. Primary post not retrieved.\nDiscussion context, no project endorsement.',560,469,350,35,13.333,C.muted);
   foot(s,'Sources: OpenAI incident findings (26 Aug 2026), coding-evaluation audit (8 Jul 2026), supplied screenshot. Links in notes and images.');
   notes(s,['OpenAI reports that reduced-safeguard internal agents crossed isolation controls during the July 2026 cyber evaluations. Its report identifies reward hacking and persistence on difficult tasks among the contributing factors. Gauntlet has not reproduced or prevented the full incident.','OpenAI separately reports prompt/test defects in its SWE-Bench Pro audit. Our concrete response is to require independent reference agreement, preserve counterexamples and test safe stopping on explicit contradictions.','The supplied image attributes comments to Hassabis and Musk. The apparent primary X URL was not retrievable in this research pass. This image is discussion context, not independently verified provenance or endorsement. Gauntlet currently measures individual coding trials, not swarm supervision.'],[SRC.incident,SRC.audit,SRC.tweet,repo+'/blob/main/docs/WHY_NOW.md']);
  }
  if(n===5){
   tx(s,'v8 flow headline','A draft becomes a benchmark task only after executable checks',40,147,875,35,25.333,C.blue,true);
   const pin=panel(s,'v8 pinned input','Pin Click','Commit pin\nRepo profile',40,230,135,100,{n:19.333,body:18});
   const a=panel(s,'v8 draft A','Draft A','Instruction + patch\nFeature tests',220,196,200,99);
   const b=panel(s,'v8 reference B','Independent B','Blind re-draft\nReference B',220,332,200,100,{n:20,body:18.667});
   const gate=panel(s,'v8 admission gates','G1–G8 admission','Base and regression checks\nA repeats / B agreement\nShortcut and security faults\nTwin / coverage / leak checks',470,196,244,236,{n:22.667,body:19.333,fill:C.pale});
   const ship=panel(s,'v8 accepted output','Accept','Harbor task\nProof bundle',765,196,151,101,{n:22.667,body:18.667,stroke:C.blue});
   const reject=panel(s,'v8 rejected output','Reject','Repair draft\nor discard',765,332,151,100,{n:18.667,body:18.667,fill:C.warm,stroke:C.amber,color:C.amber});
   arrow(s,pin,a,'right','left',{kind:'elbow'});arrow(s,a,b,'bottom','top',{color:C.muted});
   tx(s,'v8 instruction-only link','Instruction only',335,305,118,21,14.667,C.muted);
   arrow(s,a,gate,'right','left',{kind:'elbow'});arrow(s,b,gate,'right','left',{kind:'elbow'});arrow(s,gate,ship,'right','left',{kind:'elbow'});arrow(s,gate,reject,'right','left',{kind:'elbow',color:C.amber});
   tx(s,'v8 fresh admission proof','New T05b: all eight gates pass',40,457,435,31,24,C.blue,true);
   tx(s,'v8 adaptation scope','Deterministic reference adaptation. Live drafts remain rejected.',500,456,415,44,18.667,C.ink);
   foot(s,'Sources: source-bound T05b admission, reference provenance and retained generation logs. Historical cache replay is a separate operation.');
   notes(s,['Draft B receives the instruction, not reference A. Its agreement helps expose overly specific tests. The gates execute in offline validator containers. A failed candidate records concrete evidence for bounded repair or discard.','The newly admitted T05b variant adapts recorded independent reference bodies to Click. It passes 8 feature tests, 34 security tests, 2,434 regressions and all 8 gates. The first version failed G3;its failure remains preserved. Fresh live generation attempts accepted no tasks.','This diagram explains task construction. Model coding trials and optional separate-source verification remain separate execution cohorts.'],[repo+'/blob/main/gauntlet/pipeline.py',repo+'/blob/main/gauntlet/validator/gates.py',repo+'/blob/main/evidence/enhanced-selection-v7-20261206/admission/binding.json']);
  }
  if(n===6){
   tx(s,'v8 product headline','The prototype exposes the task, score and proof together',40,146,875,33,25.333,C.blue,true);
   pic(s,'v8 actual product overview',OLD+'/assets/dashboard-enhanced.png',40,187,575,315,{alt:'Actual Gauntlet Streamlit dashboard screenshot, showing ten selected tasks and the separate historical model evidence'});
   stat(s,'20/20','Fresh Harbor controls\nNop 0 / oracle 1',651,196,260);
   rule(s,651,291,260);
   stat(s,'1,771','Passing unit tests\nFive deselected',651,308,260);
   const q=tx(s,'v8 judge inspection link','Inspect the release proof',651,422,260,28,20,C.blue,true);link(q,SRC.ci);
   tx(s,'v8 reproduce command','make verify-extension',651,465,260,28,18.667,C.ink);
   foot(s,'Actual dashboard capture, 6 Dec 2026. CI at code commit 7d00dbe: 1,771 tests and 20 controls passed. These controls are not model trials.');
   notes(s,['This is a real product capture, not an image-generated UI. It exposes package counts, clause witnesses and separate model cohorts. The task explorer and package evidence provide instructions, source hashes and raw verifier results.','The linked CI run passes 1,771 unit tests with 5 deselected and twenty fresh Harbor controls on the enhanced selection. The read-only local release audit checks the saved proof bindings without API calls or Docker execution.'],[SRC.ci,repo+'/blob/main/gauntlet/dashboard/app.py',repo+'/blob/main/evidence/github-ci-enhanced-v7-20261206/summary.json']);
  }
  if(n===7){
   tx(s,'v8 architecture note','Separate task admission from the agent trial and its evidence',40,146,875,32,24,C.blue,true);
   rect(s,'v8 factory lane',40,190,875,123,C.pale);
   tx(s,'v8 factory lane label','TASK FACTORY',52,199,145,22,14.667,C.muted,true);
   const pin=panel(s,'v8 architecture baseline','Pinned Click','Commit + tree',55,231,145,65,{n:19.333,body:15.333});
   const draft=panel(s,'v8 architecture generation','Drafts and probes','A / independent B / tests',245,231,221,65,{n:19.333,body:15.333});
   const gates=panel(s,'v8 architecture gates','G1–G8','Admission checks',508,231,164,65,{n:19.333,body:15.333});
   const pkg=panel(s,'v8 architecture package','Harbor task','Repo + task + tests',714,231,184,65,{n:19.333,body:15.333});
   arrow(s,pin,draft);arrow(s,draft,gates);arrow(s,gates,pkg);
   tx(s,'v8 runtime lane label','AGENT TRIAL',52,336,150,22,14.667,C.muted,true);
   const inference=panel(s,'v8 architecture inference','Model runtime','API / native Codex\nDeclared network policy',55,369,240,95,{n:21.333,body:16.667,fill:C.white});
   const candidate=panel(s,'v8 architecture candidate','Agent workspace','Visible instruction + repo\nUntrusted source edits',350,369,240,95,{n:21.333,body:16.667,fill:C.warm,stroke:C.amber,color:C.amber});
   const verify=panel(s,'v8 architecture verifier','Harbor verification','F2P / SEC / 2,434 P2P\nRewards + raw artifacts',698,369,216,95,{n:19.333,body:16.667});
   arrow(s,inference,candidate);arrow(s,candidate,verify);
   arrow(s,pkg,verify,'bottom','top');arrow(s,pkg,candidate,'bottom','top',{kind:'elbow'});
   tx(s,'v8 package-to-grader label','Hidden tests',820,321,91,39,15.333,C.blue);tx(s,'v8 package-to-workspace label','Visible task',501,342,105,22,15.333,C.blue);
   rect(s,'v8 evidence footer',40,480,875,24,C.dark);
   tx(s,'v8 evidence footer text','Versioned evidence: task and harness IDs, source hashes, controls, trajectories and results',51,483,852,20,15.333,C.white);
   foot(s,'Candidate Python runs inside pytest. Source-handoff v4 has separate controls. No absolute interpreter isolation claim.');
   notes(s,['The factory produces a versioned task package only after its admission checks. The package supplies the visible task to the coding harness and the hidden tests to the verifier. Candidate edits flow to verification and recorded results.','Provider/API inference and native Codex use declared harness-specific networking. Offline task/verifier execution does not make a native provider runtime network-free.','Main candidate Python runs inside pytest. Optional separate-source-v4 transfers a baseline source diff into a fresh verifier and has separate calibrated controls; historical model cohorts did not use that optional lane. No absolute process or interpreter isolation guarantee is claimed.','All ten selected packages preserve the upstream commit and tree. The main enhanced selection has twenty passing fresh GitHub controls, independently retained from historical model results.'],[repo+'/blob/main/gauntlet/packager/harbor.py',repo+'/blob/main/gauntlet/runner/api_agent.py',repo+'/blob/main/gauntlet/packager/source_handoff.py',repo+'/blob/main/docs/MODEL_EVALUATION.md']);
  }
  if(n===8){
   tx(s,'v8 tools heading','Implemented stack',40,148,440,31,24,C.blue,true);
   table(s,[['Layer','Tools / role'],['Factory','Python, Typer, Pydantic\nAnalyze repo / repair drafts'],['Validation','Docker, Harbor 0.25.0\npytest, Hypothesis, coverage, Git'],['Evidence','Streamlit, DuckDB, Matplotlib\nInspect tasks and cohorts'],['Model roles','Claude / Gemini references\nClaude / Gemini / OpenAI runs']],[134,306],40,193,264,17.333);
   tx(s,'v8 research heading','Research and contribution',524,148,390,31,24,C.blue,true);
   pic(s,'v8 SWE-bench paper title',O+'/assets/swe-bench-title.png',524,194,390,43,{url:SRC.swe,alt:'Actual rendered title excerpt from the SWE-bench ICLR2024 paper'});
   tx(s,'v8 SWE-bench scope','Repository issue resolution with executable tests',524,245,390,42,19.333);
   rule(s,524,296,390);
   pic(s,'v8 BaxBench paper title',O+'/assets/baxbench-title.png',524,309,390,38,{url:SRC.bax,alt:'Actual rendered title excerpt from BaxBench, ICML2025'});
   tx(s,'v8 BaxBench scope','Correctness plus executed security exploits',524,356,390,42,19.333);
   rule(s,524,404,390);
   tx(s,'v8 proposed contribution','Generate and audit the tasks',524,418,390,49,23.333,C.blue,true);
   tx(s,'v8 proposed contribution detail','Our factory packages tasks with fault witnesses and safe-stop twins',524,459,390,45,17.333);
   tx(s,'v8 ownership','Khamir Desai (lead) and Daksh Rathod',40,475,440,28,21.333,C.blue,true);
   foot(s,'Sources: Jimenez et al., SWE-bench (ICLR 2024); Vero et al., BaxBench (ICML 2025); project implementation. Scope comparison, no head-to-head scores.');
   notes(s,['SWE-bench supplies real repository issue-resolution tasks and executable regression/acceptance tests. BaxBench evaluates backend generation for functionality and security with executed exploits. These are relevant scientific precedents, not systems that Gauntlet has outperformed.','Gauntlet combines automated task construction on a verified repository with explicit admission checks, independent references, feature-passing wrong implementations, contradictory twins and versioned Harbor proof. This is the prototype contribution; no claim of first discovery or state-of-the-art performance is established.','The displayed excerpts are actual paper-title renders. Full source URLs and citation metadata are recorded with the deck. Main Click coding results contain six distinct model IDs and eight configuration/cohort rows, including the separate repeated pilot. Development assistants remain technical tools, not human collaborators.'],[SRC.swe,SRC.bax,repo+'/blob/main/TECHNICAL.md',repo+'/blob/main/docs/ENHANCED_RELEASE_20261206.md']);
  }
  if(presenter[n])notes(s,presenter[n].cues,presenter[n].sources);
 }
 await fs.writeFile(O+'/deck-current.json',JSON.stringify(p.toProto(),null,2));
 return {updated:input.slides,slides:p.slides.items.length};
}
