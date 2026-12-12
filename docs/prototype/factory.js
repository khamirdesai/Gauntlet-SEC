'use strict';
let runnerConfig=null,runnerReady=false,factoryBusy=false,factoryPoll=0,selectedFactoryJob=null,factoryJobOrigin='recorded',exampleCatalog=null,runnerLastChecked=0,runnerChecking=false,factoryResumeId=null;
function factoryText(id,value){if($(id).textContent!==value)$(id).textContent=value;}
const stageNames={generate:'Generate task',package:'Build package',nop:'Missing-feature baseline','reference-a':'Reference A','reference-b':'Reference B / separate algorithm','designed-fault':'Designed security fault',admission:'Prototype admission'};
function factoryBusyState(value){factoryBusy=value;$('portable-new').disabled=value;$('factory-run').disabled=value||!runnerReady;$('factory-mode').disabled=value;$('factory-seed').disabled=value;for(const button of document.querySelectorAll('#factory-examples button'))button.disabled=value;}
async function runnerSettings(){
 if(runnerConfig)return runnerConfig;
 const response=await fetch('runner.json?v=1',{cache:'no-store'});if(!response.ok)throw Error('Runner configuration unavailable');const data=await response.json();const base=new URL(data.api_base);
 if(base.protocol!=='https:'||!base.hostname.endsWith('.trycloudflare.com')||base.username||base.password||base.search||base.hash)throw Error('Unsupported runner endpoint');
 runnerConfig={...data,api_base:base.origin};return runnerConfig;
}
async function runnerFetch(path,options={}){
 const config=await runnerSettings();const controller=new AbortController();const timer=setTimeout(()=>controller.abort(),20000);
 try{const response=await fetch(config.api_base+path,{...options,signal:controller.signal,cache:'no-store'});if(!response.ok){let detail='';try{detail=(await response.json()).error||'';}catch{}throw Error(`HTTP ${response.status}${detail?': '+detail:''}`);}return response;}
 finally{clearTimeout(timer);}
}
async function refreshRunner(force=false){
 if(force===true)runnerConfig=null;
 if(runnerChecking)return;runnerChecking=true;runnerLastChecked=Date.now();
 $('runner-status').textContent='Checking live CPU runner…';
 try{const response=await runnerFetch('/health');const health=await response.json();runnerReady=health.service==='gauntlet-live-runner'&&health.docker_ready===true;
 $('runner-status').textContent=runnerReady?'Live CPU runner available':'Runner reachable / Docker unavailable';$('runner-status').dataset.state=runnerReady?'online':'offline';$('runner-detail').textContent=`Owner-hosted PC / temporary HTTPS tunnel. One active job${health.limits?`; ${health.limits.max_hourly} new jobs/hour, ${health.limits.max_daily}/day`:'. Bounded public compute'}. Recorded receipts can be reused.`;}
 catch(error){runnerReady=false;$('runner-status').textContent='Live CPU runner unavailable';$('runner-status').dataset.state='offline';$('runner-detail').textContent='Build a package below or open a recorded example. Only fresh container checks need the live runner.';}
 runnerChecking=false;factoryBusyState(factoryBusy);if(!factoryBusy)$('factory-request-status').textContent=runnerReady?'Ready to queue a new task. Identical completed inputs reuse their timestamped receipt.':'Browser export is available without a running server.';
}
function renderFactoryJob(job){
 window.dispatchEvent(new Event("gauntlet:receipt"));
 selectedFactoryJob=job;factoryResumeId=job.id;$('factory-resume').hidden=true;$('factory-seed').value=job.seed;$('factory-mode').value=job.mode;const terminal=!['queued','running'].includes(job.status);factoryBusyState(!terminal);
 const rawTime=job.finished_at_utc||job.started_at_utc||job.created_at_utc;const date=new Date(rawTime);const time=Number.isNaN(date.getTime())?'Timestamp unavailable':new Intl.DateTimeFormat('en-GB',{day:'numeric',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false,timeZone:'UTC'}).format(date)+' UTC';
 factoryText('factory-scope',(factoryJobOrigin==='new-run'?'Requested fresh execution':!terminal?'Existing run / no new job submitted':'Recorded run receipt')+' / '+time);
 const titles={queued:'Queued for the CPU runner.',running:'Fresh container checks in progress.',completed:'Package admitted by prototype gates.',rejected:'Candidate rejected.',infrastructure_error:'Execution could not complete.',interrupted:'Execution was interrupted.'};
 factoryText('factory-title',titles[job.status]||'Inspecting run state.');$('factory-verdict').dataset.state=job.status;
 const spec=job.result?.generation.policy;const gates=Object.values(job.result?.admission_gates||{});
 factoryText('factory-detail',job.error||(spec?`${gates.filter(Boolean).length}/${gates.length} prototype admission conditions satisfied. Seed ${job.seed}; ${job.mode} policy; integers ${spec.min_value} to ${spec.max_value}; ${spec.min_items}–${spec.max_items} items after duplicate handling. Four real control receipts below.`:`Seed ${job.seed}; ${job.mode} duplicate/order policy. No admission is claimed until every prototype gate finishes.`));
 $('factory-progress').open=!terminal;
 $('factory-events').replaceChildren();
 const events=job.events||[];
 for(const[key,label]of Object.entries(stageNames)){
  const last=events.filter(event=>event.stage===key).at(-1),row=node('div',undefined,'factory-stage');row.dataset.state=last?.status||'pending';
  const status=!last?'Not started':last.status==='running'?'Running':last.status==='failed'?'Rejected':key==='admission'?'Admitted':['nop','reference-a','reference-b','designed-fault'].includes(key)?'Recorded':'Done';
  row.append(node('strong',label),node('span',status),node('small',last?.message||''));$('factory-events').append(row);
 }
 $('factory-controls').replaceChildren();
 if(job.result){
  for(const[key,control]of Object.entries(job.result.controls||{})){
   const card=node('article');card.dataset.expected=['nop','designed-fault'].includes(key)?'reject':'accept';card.append(node('h3',stageNames[key]||key),node('p',key==='nop'?'Expected: reject the missing feature.':key==='designed-fault'?'Expected: reject a feature-passing security fault.':'Expected: pass every required suite.','control-purpose'));
   for(const[suite,label]of[['F2P','Feature'],['SEC','Security'],['P2P','Regression']]){const metric=control.suites[suite];const line=node('div');line.append(node('span',label),node('strong',`${metric.passed}/${metric.expected}`));card.append(line);}
   const gate={nop:'baseline_rejects_missing_feature','reference-a':'reference_a_passes','reference-b':'separate_algorithm_reference_b_passes','designed-fault':'feature_passing_security_fault_rejected'}[key];const satisfied=job.result.admission_gates?.[gate];const meaning=key==='nop'?'Missing feature correctly rejected.':key==='designed-fault'?'Fault rejected despite passing feature checks.':'Reference satisfies its acceptance checks.';card.append(node('small',`Recorded reward: ${control.reward}`),node('p',satisfied?meaning:'Control did not satisfy its expected condition.','control-meaning'));$('factory-controls').append(card);
  }
  $('factory-policy').hidden=false;$('factory-policy-content').textContent=JSON.stringify({policy:job.result.generation.policy,baseline_commit:job.result.generation.baseline_commit,package_sha256:job.result.generation.canonical_package_sha256,admission_gates:job.result.admission_gates,code_commit:job.result.code_commit},null,2);
 }else $('factory-policy').hidden=true;
 $('factory-report').disabled=!terminal||!job.result;$('factory-bundle').disabled=job.status!=='completed'||!job.result?.admitted;$('factory-share').disabled=false;
 factoryText('factory-request-status',terminal?'Receipt retained. Choose a different policy or seed for a new candidate.':'The job continues on the runner if you inspect another workspace section.');
}
async function pollFactory(id,token){
 let failures=0;
 while(token===factoryPoll){
  try{const response=await runnerFetch('/v1/jobs/'+id);const job=await response.json();if(token!==factoryPoll)return;renderFactoryJob(job);failures=0;if(!['queued','running'].includes(job.status))return;}
  catch(error){if(token!==factoryPoll)return;failures++;$('factory-request-status').textContent='Progress temporarily unavailable. The runner may still be working. '+error.message;if(failures>=3){factoryResumeId=id;$('factory-resume').hidden=false;factoryBusyState(false);$('factory-detail').textContent='Progress could not be retrieved. Use Resume progress to reconnect to this same job. No completion is claimed.';return;}}
  await new Promise(resolve=>setTimeout(resolve,1600));
 }
}
$('factory-form').onsubmit=async event=>{
 event.preventDefault();if(factoryBusy||!runnerReady)return;
 const seed=Number($('factory-seed').value),mode=$('factory-mode').value;if(!Number.isInteger(seed)||seed<0||seed>999||!['strict','stable-set','canonical'].includes(mode)){$('factory-request-status').textContent='Use an integer seed from 0 to 999 and a supported policy.';return;}
 factoryBusyState(true);$('factory-download-status').textContent='';$('factory-request-status').textContent='Submitting bounded task policy…';const token=++factoryPoll;
 try{const response=await runnerFetch('/v1/jobs',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({seed,mode})});const data=await response.json();factoryJobOrigin=data.reused?'recorded-reused':'new-run';renderFactoryJob(data.job);const link=new URL(location.href);link.search='';link.searchParams.set('job',data.job.id);link.hash='factory';history.replaceState(null,'',link);
  if(data.reused)$('factory-request-status').textContent='Existing receipt reused. Its original execution timestamp is shown; no new execution is claimed.';
  if(['queued','running'].includes(data.job.status))pollFactory(data.job.id,token);
 }catch(error){factoryBusyState(false);$('factory-request-status').textContent='Could not queue a run. '+error.message;}
};
async function factoryAsset(name){
 if(!selectedFactoryJob)throw Error('Select a run first');
 if(factoryJobOrigin==='example'){
  const example=exampleCatalog.examples.find(x=>x.id===selectedFactoryJob.id);if(!example)throw Error('Example unavailable');const response=await fetch(example.base+name);if(!response.ok)throw Error(`HTTP ${response.status}`);return response;
 }
 return runnerFetch('/v1/jobs/'+selectedFactoryJob.id+'/'+name);
}
$('factory-report').onclick=async()=>{
 try{const response=await factoryAsset('report.json');const report=await response.json();download(JSON.stringify(report,null,2),'gauntlet-live-run-receipt.json','application/json');$('factory-download-status').textContent='Full run receipt downloaded.';}
 catch(error){$('factory-download-status').textContent='Receipt unavailable: '+error.message;}
};
$('factory-bundle').onclick=async()=>{
 if(!selectedFactoryJob?.result?.admitted)return;$('factory-bundle').disabled=true;$('factory-download-status').textContent='Fetching and hashing the admitted package…';
 try{const response=await factoryAsset('package.tar.gz');const bytes=await response.arrayBuffer();const expected=selectedFactoryJob.result.bundle.sha256;if(await digestBytes(bytes)!==expected)throw Error('Archive SHA-256 mismatch');download(bytes,'gauntlet-'+selectedFactoryJob.id+'.tar.gz','application/gzip');$('factory-download-status').textContent='Verified archive downloaded. SHA-256 '+expected;}
 catch(error){$('factory-download-status').textContent='Package download rejected: '+error.message;}
 finally{$('factory-bundle').disabled=false;}
};
$('factory-share').onclick=async()=>{
 if(!selectedFactoryJob)return;const url=new URL(location.href);url.search='';url.searchParams.set(factoryJobOrigin==='example'?'example':'job',selectedFactoryJob.id);url.hash='factory';
 try{await navigator.clipboard.writeText(url.href);$('factory-download-status').textContent='Run link copied.';}catch{$('factory-download-status').textContent=url.href;}
};
async function showFactoryExample(example){
 if(factoryBusy)return;factoryPoll++;factoryJobOrigin='example';$('factory-download-status').textContent='';
 try{const response=await fetch(example.base+'job.json');if(!response.ok)throw Error(`HTTP ${response.status}`);const job=await response.json();renderFactoryJob(job);$('factory-request-status').textContent='Recorded calibration receipt. Opening this example did not execute a new job.';}
 catch(error){$('factory-request-status').textContent='Example unavailable: '+error.message;}
}
async function loadFactoryExamples(){
 try{const response=await fetch('live-examples/index.json?v=1');if(!response.ok)throw Error('No retained examples available');exampleCatalog=await response.json();$('factory-examples').replaceChildren();for(const example of exampleCatalog.examples){const button=node('button',`${example.mode} / seed ${example.seed}`);button.onclick=()=>showFactoryExample(example);$('factory-examples').append(button); }factoryBusyState(factoryBusy);
 const requested=new URLSearchParams(location.search).get('example');if(requested){const item=exampleCatalog.examples.find(x=>x.id===requested);if(item)showFactoryExample(item);}
 }catch{$('factory-examples').textContent='Retained examples are not available in this version. Use the package inspector or local setup.';}
}
$('runner-refresh').onclick=()=>refreshRunner(true);
$('factory-resume').onclick=()=>{if(!factoryResumeId)return;runnerConfig=null;$('factory-resume').hidden=true;factoryBusyState(true);$('factory-request-status').textContent='Reconnecting to the same job; no new generation requested.';pollFactory(factoryResumeId,++factoryPoll);};
window.addEventListener('gauntlet:view',event=>{if(event.detail==='factory'&&Date.now()-runnerLastChecked>30000)refreshRunner();});
loadFactoryExamples();
if(document.body.dataset.view==='factory')refreshRunner();
const requestedFactoryJob=new URLSearchParams(location.search).get('job');if(requestedFactoryJob&&/^[0-9a-f]{32}$/.test(requestedFactoryJob)){factoryResumeId=requestedFactoryJob;factoryJobOrigin='recorded';pollFactory(requestedFactoryJob,++factoryPoll);}
