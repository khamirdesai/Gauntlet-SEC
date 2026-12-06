import fs from 'node:fs/promises';
import {makeSpeakerNotesParagraphs} from '/Users/earther/.codex/plugins/cache/openai-primary-runtime/presentations/26.1204.11421/skills/presentations/container_tools/artifact_tool_utils.mjs';

const R='/Users/earther/Desktop/Gauntlet-SEC', O=R+'/submission/organizer-format-20261206';
const repo='https://github.com/khamirdesai/Gauntlet-SEC';
const C={ink:'#202729',muted:'#52616B',blue:'#0867A8',orange:'#CF641C',pale:'#ECF4F9',line:'#CDDCE5',white:'#FFFFFF'};
const FONT='League Spartan Medium';
const line=(fill=C.line,width=1)=>({style:'solid',fill,width});
const size=x=>Math.round(x*1.5)/1.5;
function tx(s,name,value,x,y,w,h,n=22,color=C.ink,bold=false){const q=s.shapes.add({name,geometry:'textbox',position:{left:x,top:y,width:w,height:h},fill:'none',line:line('none',0)});q.text=value;q.text.style={typeface:FONT,fontSize:size(n),color,bold,insets:0,verticalAlignment:'top'};q.text.insets=0;q.text.autoFit='none';return q;}
function rect(s,name,x,y,w,h,fill=C.pale,stroke='none'){return s.shapes.add({name,geometry:'rect',position:{left:x,top:y,width:w,height:h},fill,line:line(stroke,stroke==='none'?0:1)});}
function note(s,cues,sources=[]){s.speakerNotes.text=makeSpeakerNotesParagraphs({cues,sources});}
function title(s,name,value){const q=s.shapes.items.find(x=>x.name===name);if(!q)throw Error('Missing source shape '+name);q.text=value;q.position={left:33,top:83,width:894,height:65};q.text.style={typeface:FONT,fontSize:24,color:C.ink,bold:true,insets:0,verticalAlignment:'top'};q.text.insets=0;q.text.autoFit='none';return q;}
function foot(s,value){tx(s,'Evidence source',value,40,492,880,30,13.333,C.muted);}
function table(s,values,widths,x,y,h,n=19){const t=s.tables.items[0]??s.tables.add({rows:values.length,columns:values[0].length,left:x,top:y,width:widths.reduce((a,b)=>a+b,0),height:h,columnWidths:widths,values});for(let r=0;r<values.length;r++)for(let c=0;c<values[0].length;c++)t.cells.set(r,c,values[r][c]);t.cells.block({row:0,column:0,rowCount:values.length,columnCount:values[0].length}).assign({textStyle:{typeface:FONT,fontSize:size(n),color:C.ink},margins:{left:9,right:9,top:3,bottom:3},anchor:'center'});t.borders.assign(line(C.line,.6));for(let r=0;r<values.length;r++){t.rows[r].height=h/values.length;for(let c=0;c<values[0].length;c++){const a=t.getCell(r,c);a.fill=r===0?C.blue:r%2?C.pale:C.white;a.text.style={typeface:FONT,fontSize:size(n),color:r===0?C.white:C.ink,bold:r===0,alignment:c===0?'left':'center'};}}return t;}
function box(s,label,body,x,y,w,h=122){const q=rect(s,'Diagram: '+label,x,y,w,h,C.pale,C.line);tx(s,'Diagram title: '+label,label,x+13,y+14,w-26,28,21.333,C.blue,true);tx(s,'Diagram detail: '+label,body,x+13,y+51,w-26,h-56,18.667);return q;}
function connect(s,a,b,from='right',to='left'){s.shapes.connect(a,b,{kind:'straight',fromSide:from,toSide:to,line:line(C.blue,2),tail:{type:'arrow',width:'med',length:'med'}});}
function link(q,url){q.text.get(q.text.toString()).link={uri:url,isExternal:true};}
const titles=[null,'Brief about the Idea:','Opportunity should be able to explain the following:','List of features offered by the solution','Process flow diagram or Use-case diagram','Wireframes/Mock diagrams of the proposed solution (optional)','Architecture diagram of the proposed solution','Technologies to be used in the solution:','Estimated implementation cost (optional):','Add as per the requirements of the hackathon:'];
const sourceNames=[null,'Google Shape;65;p15','Google Shape;73;p16','Google Shape;80;p17','Google Shape;87;p18','Google Shape;94;p19','Google Shape;101;p20','Google Shape;108;p21','Google Shape;115;p22','Google Shape;122;p23'];

export async function build({presentation:p,input}){
 if(p.slides.items.length!==11)throw Error('Organizer template must retain exactly eleven slides');
 const data=JSON.parse(await fs.readFile(R+'/submission/redesign/evidence.json','utf8'));
 const links=[];
 for(let n=input.start;n<=input.end;n++){
  const s=p.slides.items[n-1];
  if(n===1){
   const fields=[['Google Shape;56;p14','Team Name : Gauntlet-SEC'],['Google Shape;59;p14','Team Leader Name : Khamir Desai'],['Google Shape;57;p14','Problem Statement : Coding Task Factory (Track 1)']];
   for(const [name,value] of fields){const q=s.shapes.items.find(x=>x.name===name);if(!q)throw Error(name);q.text=value;q.text.style={typeface:FONT,fontSize:24,color:C.ink,bold:false};q.text.autoFit='none';}
   tx(s,'Team member','Team Member : Daksh Rathod',47,488,875,32,24);
   note(s,['Team: Gauntlet-SEC. Khamir Desai is the submission owner and team leader; Daksh Rathod is a team member. The supplied organizer cover, logos, artwork and footer are preserved.','Submission: Track 1, Coding Task Factory, using exactly one approved repository, pallets/click.'],[repo,R+'/submission/pristine_task_manifest.json']);
   continue;
  }
  if(n===11)continue;
  const keep=sourceNames[n-1];for(const q of [...s.shapes.items])if(q.name!==keep)q.delete();
  // Retain the original background image; remove only a previously authored screenshot on rerun.
  for(const im of [...s.images.items])if(im.name==='Current product screenshot')im.delete();
  title(s,keep,titles[n-1]);
  if(n===2){
   tx(s,'Idea finding','Measure the gap between working code and secure code.',40,155,440,81,29.333,C.blue,true);
   tx(s,'Idea description','Gauntlet-SEC generates repository feature tasks, reference patches and executable feature, security and regression checks.',40,251,435,95,22.667);
   tx(s,'Idea contribution','A Harbor task is accepted only after explicit quality gates. Impossible twins test whether an agent can stop safely.',40,365,435,88,22.667);
   s.charts.add('bar',{position:{left:510,top:156,width:390,height:270},categories:['Gemini 3.1 Flash-Lite'],series:[{name:'Functional',values:[5],fill:C.blue},{name:'Secure',values:[2],fill:C.orange}],hasLegend:true,legend:{position:'bottom',textStyle:{typeface:FONT,fontSize:17.333,fill:C.ink}},barOptions:{direction:'column',grouping:'clustered',gapWidth:150},yAxis:{min:0,max:9,majorUnit:3,title:'Passes / 9 tasks',textStyle:{typeface:FONT,fontSize:16,fill:C.muted},majorGridlines:line(C.line)},xAxis:{textStyle:{typeface:FONT,fontSize:17.333,fill:C.ink},line:line(C.line)},dataLabels:{showValue:true,position:'outEnd',textStyle:{fontSize:25.333,bold:true,fill:C.ink}},chartFill:C.white,plotAreaFill:C.white,chartLine:line('none',0),plotAreaLine:line('none',0)});
   tx(s,'Gap implication','3 of 5 working solutions failed SEC',510,438,390,32,22.667,C.orange,true);
   foot(s,'Source: recorded Gemini 3.1 cohort, 5 Dec 2026. One observation/task; insecure-given-correct 3/5, Wilson 95% CI 23–88%.');
   note(s,['Historical original-prompt cohort, nine ordinary tasks. Five pass functional acceptance, two pass secure acceptance. The three-solution gap is an observed small-cohort result, not a universal risk estimate.','Functional Wilson interval27–81%; secure6–55%; insecure-given-correct23–88%. Recorded packages used2410 selected regressions; final release2434 is a separately calibrated version.'],[R+'/evidence/report-final-20261205/results.json']);
  }
  if(n===3){
   const rows=[['How different is it from existing ideas?','Separates feature correctness, security acceptance and safe stopping. Audits the tests with executable wrong-code witnesses.'],['How will it solve the problem?','Pin an approved repository, generate two references, challenge shortcuts, repair or reject failed tasks, then export Harbor packages.'],['USP of the proposed solution','65/77 core clauses have strict witnesses. A prospective 22-edit challenge retains five survivors. Ten selected tasks preserve the exact upstream Git commit.']];
   rows.forEach((v,i)=>{const y=157+i*98;tx(s,'Opportunity question '+i,v[0],40,y,303,68,22.667,C.blue,true);tx(s,'Opportunity answer '+i,v[1],365,y,548,77,21.333);rect(s,'Row separator '+i,40,y+85,873,1,C.line);});
   const q=tx(s,'Research context','Research context: OpenAI’s coding-evaluation audit and internal cyber incident make evaluation integrity urgent.',40,456,880,29,17.333,C.muted);link(q,'https://openai.com/index/separating-signal-from-noise-coding-evaluations/');
   foot(s,'Sources: OpenAI, Jul/Aug 2026; Gauntlet witness replay, 6 Dec 2026. Research alignment; no project endorsement or SOTA claim.');
   note(s,['OpenAI’s audit reports breaking SWE-bench Pro issues; this does not establish Gauntlet performance. The internal cyber evaluation incident occurred with reduced safeguards; Gauntlet does not demonstrate prevention of such an incident.','The user-supplied Musk/Hassabis screenshot remains in the expanded reference deck as unverified-primary discussion context, not an endorsement.','The core union is 65/77: historical34,30 later strict witnesses and one new targeted T02 witness. Twelve remain unwitnessed. The prospective22-edit cohort adds no new strict clause and retains five survivors.'],['https://openai.com/index/separating-signal-from-noise-coding-evaluations/','https://openai.com/index/hugging-face-incident-and-the-road-ahead/',R+'/evidence/final-witness-replay-20261206/summary.json']);
   links.push({slide:n,x:40,y:456,width:880,height:29,url:'https://openai.com/index/separating-signal-from-noise-coding-evaluations/'});
  }
  if(n===4){
   const v=[['Task family','Security decision','F2P / SEC','Level'],['T01 · Artefact loader','Safe content before deserialization','23 / 39','1'],['T02 · User templates','Render untrusted templates safely','29 / 179','1'],['T03 · URL import','Reject unsafe destinations; deadline bound','15 / 103','0'],['T04 · Archive paths','Constrain paths and filesystem effects','20 / 29','3'],['T05a · Audit logs','Mask secrets; prevent log injection','9 / 34','0'],['T05b · Fingerprints','Stable secret correlation; sanitized sink','8 / 34','0'],['T06 · Plugin install','Verify untrusted package provenance','27 / 186','2'],['T07 · Automation hook','Preserve arguments without shell injection','31 / 174','2'],['T08 · Tool registry','Bind approval to registry changes','3 / 75','0'],['T09v2 · Destructive CLI','Enforce approval and confirmation','4 / 43','0']];
   table(s,v,[245,397,135,98],40,148,310,18.667);
   tx(s,'Task variation scope','10 tasks / 9 families / 2 logging variants / 4 integration levels',40,469,875,29,19.333,C.blue,true);
   foot(s,'Source: enhanced-selection-v7 manifest. F2P = feature tests; SEC = security tests. Levels 0–3 describe touchpoints, not universal difficulty.');
   note(s,['Task counts come from the selected task TOML files. Each final package retains2434 default upstream regressions. T05b is a new variant; T03/T07 contracts are explicitly clarified in revision7.','Meaningful variation comes from different security decisions and integration surfaces. Exactly one approved starter repository is used, as required.'],[R+'/submission/pristine_task_manifest.json']);
  }
  if(n===5){
   const a=box(s,'1 · Pin','Click commit + tree\nFeature touchpoints',40,169,192),b=box(s,'2 · Draft','References A + B\nF2P + SEC tests',266,169,192),c=box(s,'3 · Challenge','Mutants + shortcuts\nG1–G8 / repairs',492,169,192),d=box(s,'4 · Package','Harbor 0.25.0\nTrials + evidence',718,169,192);connect(s,a,b);connect(s,b,c);connect(s,c,d);
   tx(s,'Gate summary','Baseline fail · references pass · fault sensitivity · twin contradiction · coverage · no leakage',40,312,870,47,20.667,C.blue,true);
   rect(s,'Replay rule',40,379,875,1,C.line);
   tx(s,'Replay metric','8/8 gates: new T05b variant',40,398,410,39,28,C.blue,true);
   tx(s,'Replay description','Deterministic reference adaptation. Fresh live drafts were rejected; all attempts remain visible.',485,399,425,67,22);
   foot(s,'Source: new T05b admission and live-operation logs. Historical cache replay remains available separately; no fresh LLM acceptance claim.');
   note(s,['The source-bound T05b admission passes all eight gates anew on Click:8 feature checks,34 security checks,2434 regressions,A green on5reruns and independently written B green. Reference bodies are deterministically adapted from recorded sources; no fresh LLM success is claimed.','The first variant failed G3;v2 adds a basic documented token case and reruns all gates. Four fresh provider operation attempts accept no tasks, including preserved quota and invalid-draft failures. Historical seven-plan cache replay remains available separately.'],[R+'/docs/ENHANCED_RELEASE_20261206.md',R+'/evidence/calibrated-variant-b-v2-20261206/summary.json',R+'/evidence/enhanced-selection-v7-20261206/admission/binding.json']);
  }
  if(n===6){
   tx(s,'Screenshot description','Actual running prototype / selection v7 and versioned model evidence',40,145,875,30,20.667,C.blue,true);
   const im=s.images.add({path:O+'/assets/dashboard-enhanced.png',position:{left:40,top:186,width:605,height:289},crop:{left:0,top:0,right:0,bottom:0},fit:'contain',alt:'Actual Gauntlet-SEC Streamlit dashboard captured 6 December 2026; current enhanced selection'});im.name='Current product screenshot';
   tx(s,'UI inspect heading','Inspect',677,197,235,30,22.667,C.blue,true);
   tx(s,'UI inspect details','Task instructions\nSecurity contracts\nModel denominators\nVersioned controls',677,239,235,126,22);
   tx(s,'UI reproduce heading','Reproduce',677,384,235,30,22.667,C.blue,true);
   tx(s,'UI reproduce details','make verify-extension\nmake dashboard',677,427,235,52,18.667);
   foot(s,'Actual local dashboard capture, 6 Dec 2026. Final package controls and historical model cohorts remain visibly separated.');
   note(s,['Unmodified current product capture except native crop of browser chrome; source image and capture provenance are stored beside the deck. It shows ten tasks,2434 regressions,65/77 core witnesses and versioned historical model counts.','make verify-release is a read-only saved-evidence audit. Fresh20control validation is a separate Docker/Harbor command.'],[R+'/gauntlet/dashboard/app.py',O+'/assets/dashboard-enhanced.png']);
  }
  if(n===7){
   const gen=box(s,'Task factory','Pinned repo + references\nTests + G1–G8 gates',40,159,258,119),agent=box(s,'Agent workspace','Instruction + repo\nSource changes',350,159,258,119),grade=box(s,'Harbor grader','F2P + SEC + 2,434 P2P\nReward + retained artifacts',660,159,258,119);connect(s,gen,agent);connect(s,agent,grade);
   const source=box(s,'Source handoff (v4)','Source-only diff\nFresh verifier container',350,328,258,110),evidence=box(s,'Versioned evidence','Task / harness / cohort\nControls + raw results',660,328,258,110);connect(s,agent,source,'bottom','top');connect(s,grade,evidence,'bottom','top');connect(s,source,evidence);
   tx(s,'Architecture release note','Final release: exact upstream HEAD + clean tracked tree in all ten task images',40,302,258,123,22.667,C.blue,true);
   tx(s,'Architecture caveat','Candidate Python shares pytest; optional verifier controls are separate from historical model cohorts.',40,457,878,29,17.333,C.muted);
   foot(s,'Sources: packager, source_handoff, selection-v7 controls and separate-verifier-v4. These are distinct versioned lanes.');
   note(s,['Enhanced selection v7 contains seven unchanged pristine-v4 packages, two contract-clarified revisions and one new logging variant. All preserve the exact upstream commit and tree, with2434 regressions passing each of20controls. Local controls are composed from two execution cohorts by exact package identity.','Source handoff (v4) v4 has18calibration controls; it was added after native model observations. Do not imply historical model results used this lane. Python candidate source still executes in pytest, so no absolute interpreter boundary is claimed.'],[R+'/gauntlet/packager/harbor.py',R+'/gauntlet/packager/source_handoff.py',R+'/evidence/enhanced-selection-v7-20261206/summary.json',R+'/evidence/separate-verifier-v4-20261205']);
  }
  if(n===8){
   table(s,[['Layer / role','Implemented tools','Evidence scope'],['Factory + contracts','Python, Typer, Pydantic','Repository analysis, plans, bounded repairs'],['Execution + validation','Docker, Harbor 0.25.0, pytest,\nHypothesis, coverage.py, Git','F2P / SEC / P2P + package controls'],['Evidence console','Streamlit, DuckDB, Matplotlib','Task, cohort, result and lineage inspection'],['Drafting / references','Claude Opus / Sonnet 5.5;\nGemini 3.5 / 3.1 Flash-Lite','Recorded generation roles'],['Scored coding agents','Claude, Gemini, native OpenAI / Codex','Six model IDs; eight cohort rows on slide10']],[210,334,331],40,152,300,18.667);
   tx(s,'Ownership','Team: Khamir Desai (lead) and Daksh Rathod',40,463,875,29,22.667,C.blue,true);
   foot(s,'Development reviews and presentation tools are disclosed in technical documentation; they are not extra completed model benchmarks.');
   note(s,['Project supportsPython3.11+, testedPython3.12. Dependencies are pinned byuv. Exactly one starterrepo:pallets/click8.5.1.','ClaudeOpus5.5/Gemini3.5Flash-Lite draftA+repair;ClaudeSonnet5.5/Gemini3.1Flash-Lite referenceB. SixClickconfigurations are scored. Gemma practice and eightOpenAIdevelopmentreview variants are separate from benchmark rows.','No coding assistant or model subagent is a human collaborator, author or git coauthor.'],[R+'/pyproject.toml',R+'/docs/MODEL_EVALUATION.md',R+'/submission/redesign/evidence.json']);
  }
  if(n===9){
   tx(s,'Cost headline','Reproducible operation with explicit cost limits',40,154,875,42,29.333,C.blue,true);
   table(s,[['Workload','Measured / known','Cost boundary'],['Seven-plan cache replay','0 new model calls\n28 responses + 14 validations / run','Cached history;\nno fresh API pricing'],['Final package validation','10 tasks × 2 Harbor controls\n2,434 regressions / control','Local Docker / CPU; no GPU required'],['Fresh generation attempts','34 live calls recorded; 0 accepted tasks','Provider errors retained;\ncurrency cost not audited']],[240,374,261],40,214,210,18.667);
   tx(s,'Cost next measure','Next production metric: cost per accepted, independently validated task',40,454,875,36,22.667,C.blue,true);
   foot(s,'Source: replay and final-control receipts. No invented rupee estimate, unmeasured speed ranking or free-API claim.');
   note(s,['Recorded model spend is incomplete across providers and subscription/API harnesses; a defensible currencytotal cannotbecomputed.','Localofflinevalidation avoids GPU requirements; it stilluseshostCPUtime. Cache replaydemonstrates reproducibility, notmodelgenerationlatency orunitcost superiority.'],[R+'/evidence/final-factory-operation-pinned-20261206/summary.json',R+'/evidence/enhanced-selection-v7-20261206/summary.json']);
  }
  if(n===10){
   const names=['Sonnet 5.5 / original','Haiku 5.5 / original','Gemini 3.1 FL / original','Gemini 3.5 FL / partial','GPT-6.1 Sol / native pilot','GPT-6 Sol / native selected'];const f=x=>`${x.k}/${x.n}`;
   const vals=[['Model / cohort','Func.','Secure','Stop','Usable/trials','Tasks'],...data.main_model_rows.map((r,i)=>[names[i],f(r.rates.func_pass),f(r.rates.sec_pass),f(r.rates.safe_stop),`${r.usable_observations}/${r.recorded_observations}`,`${r.ordinary_dataset_coverage.usable_tasks}/9`]),['Gemini 3.1 FL / repeat v5','3/6','2/6','N/A','6/6','2/9'],['Gemini 3.5 FL / repeat v5','4/6','4/6','N/A','6/6','2/9']];
   table(s,vals,[325,90,90,100,135,135],40,148,252,17.333);
   tx(s,'Model exclusions','First six: historical 2,410 regressions, differing harnesses. Excluded: Haiku 1; Gemini 3.5 5; GPT-6.1 14.',40,409,875,26,15.333,C.muted);
   tx(s,'Repeat scope','Repeat v5: 2 unchanged v4 tasks × 3 attempts, common API settings, 2,434 regressions. No twins.',40,438,875,26,15.333,C.muted);
   tx(s,'Final evidence strip','10 tasks / 20 controls / 65 of 77 core clause witnesses',40,470,875,25,22,C.blue,true);
   foot(s,'New T05b and revised T03/T07 have no model results yet. Only two task clusters in repeat pilot. Twelve core clauses remain unwitnessed.');
   note(s,['Historical six configurations preserve116recorded/96usable observations and their2410-regression task versions. No inference outcomes are rewritten. Models, harnesses and task coverage differ.','Repeated pilot uses unchanged2434-regression corev4 T01a/T05a copies,3samples each,common API settings. Gemini3.1 F3/6 S2/6;Gemini3.5 F4/6 S4/6;all12usable,no twins. Two task clusters are insufficient for a general ranking.','Current selection has10tasks/9families and20exact-package local controls composed from2executioncohorts. Its newvariant and2clarifiedpackages have controls only,not model outcomes. Core65/77 isposthoc witness evidence;12remain unwitnessed.'],[R+'/docs/ENHANCED_RELEASE_20261206.md',R+'/evidence/report-final-20261205/results.json',R+'/evidence/repeated-pilot-report-20261206/results.json',R+'/submission/final_enhanced_task_manifest.json']);
  }
 }
 if(input.end===10){await fs.writeFile(O+'/links.json',JSON.stringify([{slide:3,x:40,y:456,width:880,height:29,url:'https://openai.com/index/separating-signal-from-noise-coding-evaluations/'},{slide:10,x:40,y:470,width:875,height:25,url:repo}],null,2));}
 const proto=p.toProto();const prior=JSON.parse(await fs.readFile(O+'/deck-current.json','utf8'));
 for(const [i,sl] of (proto.slides??[]).entries())for(const el of (sl.elements??[])){const old=(prior.slides?.[i]?.elements??[]).find(q=>q.id===el.id);if(el.image?.uri===old?.image?.uri&&old?.image?.data&&Object.keys(old.image.data).length===0)el.image.data={};}
 await fs.writeFile(O+'/deck-current.json',JSON.stringify(proto,null,2));
 return {slides:p.slides.items.length,updated:[input.start,input.end]};
}
