'use strict';
let judgeData=null,judgeLoading=null,judgeCase='fault',judgePolicy='full',judgeReviewStep=-1;
const judgeSteps=[
 {title:'Inspect the security distinction',detail:'Compare the retained T02 references and designed fault. The policy toggle illustrates scoring; it does not execute code.'},
 {title:'Try the task factory',detail:'Select a rule and download a complete task in your browser. The optional live runner tests a candidate with four Harbor controls.'},
 {title:'Verify what the factory ships',detail:'Inspect the T02 instruction, environment and tests. Verify the archive bytes before downloading the complete Harbor package.'}
];
function renderJudgeCase(){
 if(!judgeData)return;
 const record=judgeData.cases.find(item=>item.id===judgeCase),f=record.suites.F2P,s=record.suites.SEC,p=record.suites.P2P;
 const functional=f.passed===f.expected&&p.passed===p.expected,secure=s.passed===s.expected,failures=s.expected-s.passed;
 $('judge-case-heading').textContent=record.id==='fault'?'Would the fault pass?':record.label+' passes all checks.';
 $('judge-feature-count').textContent=`${f.passed}/${f.expected}`;$('judge-feature-state').textContent='All feature assertions pass';
 $('judge-security-count').textContent=`${s.passed}/${s.expected}`;$('judge-security-state').textContent=secure?'All security assertions pass':`${failures} security assertions fail`;
 const matrix=$('security-matrix'),list=$('failed-names');
 matrix.replaceChildren();list.replaceChildren();
 for(let i=0;i<s.expected;i++){
   const cell=document.createElement('i');
   if(i>=s.passed)cell.className='miss';
   matrix.append(cell);
 }
 $('failed-nodes').hidden=secure;
 $('failed-nodes').open=false;
 $('failed-nodes').querySelector('summary').textContent='Inspect '+failures+' failed security checks';
 for(const key of Object.keys(s.not_passed)){
   const li=document.createElement('li');li.textContent=key.split('::').pop().replace(/^test_t02_/,'').replaceAll('_',' ');list.append(li);
 }
 $('judge-security-gate').dataset.state=secure?'pass':'fail';
 $('judge-regression-count').textContent=`Upstream regressions: ${p.passed.toLocaleString('en-US')}/${p.expected.toLocaleString('en-US')} pass.`;
 const accepted=functional&&(judgePolicy==='functional'||secure),counterfactual=judgePolicy==='functional'&&!secure;
 $('judge-case-verdict').dataset.state=counterfactual?'warning':accepted?'pass':'fail';
 $('judge-decision').textContent=counterfactual?'Would accept the fault':accepted?'Accepted':'Rejected';
 $('judge-case-explanation').textContent=counterfactual?`Feature and regression gates pass. This policy would accept the implementation despite ${failures} failed security assertions.`:secure?'The reference satisfies feature, security and regression gates. This is a recorded reference control.':`${failures} security assertions reject this fault, even though all feature and regression checks pass.`;
 for(const button of document.querySelectorAll('[data-judge-case]'))button.setAttribute('aria-pressed',String(button.dataset.judgeCase===judgeCase));
 for(const button of document.querySelectorAll('[data-judge-policy]'))button.setAttribute('aria-pressed',String(button.dataset.judgePolicy===judgePolicy));
}
async function loadJudgeData(){
 if(judgeData)return judgeData;
 if(judgeLoading)return judgeLoading;
 judgeLoading=(async()=>{
  $('judge-retry').hidden=true;
  try{
   const response=await fetch('data/judge-case.json?v=1');if(!response.ok)throw Error(`HTTP ${response.status}`);const data=await response.json();
   if(data.task_id!=='t02a-click'||data.cases?.length!==3||data.corpus?.tasks!==10||!/^[a-f0-9]{64}$/.test(data.case_source?.sha256)||data.case_source.url!=='data/judge-t02-trials.jsonl')throw Error('Invalid case metadata');
   for(const id of['fault','reference-a','reference-b']){const row=data.cases.find(c=>c.id===id);if(!row)throw Error('Missing calibration control');for(const suite of['F2P','SEC','P2P']){const count=row.suites[suite];if(!Number.isInteger(count.passed)||!Number.isInteger(count.expected)||count.expected<1||count.passed<0||count.passed>count.expected)throw Error('Invalid verifier counts');}}
   judgeData=data;$('judge-case-status').textContent='';
   for(const button of document.querySelectorAll('[data-judge-case],[data-judge-policy]'))button.disabled=false;
   $('judge-verify-source').disabled=false;$('judge-corpus').replaceChildren();
   for(const[value,label,path]of[[data.corpus.tasks,'containerized tasks',data.corpus.manifest.source],[data.corpus.families,'feature families',data.corpus.manifest.source],[data.corpus.regressions.toLocaleString('en-US'),'upstream regressions per task',data.corpus.manifest.source],[`${data.corpus.controls}/${data.corpus.controls_expected}`,'recorded release controls',data.corpus.control_source.source]]){
    const link=node('a');link.href=repo+path;link.append(node('strong',String(value)),node('span',label));$('judge-corpus').append(link);
   }
   renderJudgeCase();return data;
  }catch(error){$('judge-corpus').replaceChildren();const fallback=node('a','Open the original task manifest');fallback.href=repo+'submission/final_enhanced_task_manifest.json';$('judge-corpus').append(fallback);$('judge-decision').textContent='Case records unavailable';$('judge-case-explanation').textContent='Use the original trial records below or retry loading. No result is inferred from a failed fetch.';$('judge-case-status').textContent=error.message;$('judge-retry').hidden=false;throw error;}
  finally{judgeLoading=null;}
 })();
 return judgeLoading;
}
for(const button of document.querySelectorAll('[data-judge-case]'))button.onclick=()=>{judgeCase=button.dataset.judgeCase;renderJudgeCase();};
for(const button of document.querySelectorAll('[data-judge-policy]'))button.onclick=()=>{judgePolicy=button.dataset.judgePolicy;renderJudgeCase();};
$('judge-retry').onclick=()=>loadJudgeData().catch(()=>{});
$('judge-verify-source').onclick=async()=>{
 if(!judgeData)return;$('judge-verify-source').disabled=true;$('judge-case-status').textContent='Fetching and hashing the retained source…';
 try{const response=await fetch(judgeData.case_source.url);if(!response.ok)throw Error(`HTTP ${response.status}`);const bytes=await response.arrayBuffer();if(await digestBytes(bytes)!==judgeData.case_source.sha256)throw Error('Source SHA-256 mismatch');$('judge-case-status').textContent='Verified source bytes match the published digest. This is byte consistency, not an independent attestation.';}
 catch(error){$('judge-case-status').textContent='Source verification failed: '+error.message;}
 finally{$('judge-verify-source').disabled=false;}
};
async function inspectJudgeCase(){tab('overview');try{await loadJudgeData();judgeCase='fault';judgePolicy='full';renderJudgeCase();$('judge-case-heading').scrollIntoView({block:'center'});$('judge-implementations-first')?.focus();}catch{}}
function openJudgeFactory(){tab('factory');$('factory-mode').focus({preventScroll:true});scrollTo(0,0);}
function exitJudgeReview(){judgeReviewStep=-1;$('judge-review-bar').hidden=true;const url=new URL(location.href);url.searchParams.delete('review');history.replaceState(null,'',url);}
function goJudgeReview(index){
 if(index<0||index>=judgeSteps.length){exitJudgeReview();tab('overview');scrollTo(0,0);return;}
 for(const dialog of document.querySelectorAll('dialog[open]'))dialog.close();
 judgeReviewStep=index;const step=judgeSteps[index];$('judge-review-bar').hidden=false;$('judge-review-position').textContent=`Review step ${index+1} of ${judgeSteps.length}`;$('judge-review-title').textContent=step.title;$('judge-review-detail').textContent=step.detail;$('judge-review-prev').disabled=index===0;$('judge-review-next').textContent=index===judgeSteps.length-1?'Return to overview':'Next review step';
 if(index===0){tab('overview');loadJudgeData().catch(()=>{});}else if(index===1)tab('factory');else{tab('tasks');openPackage('t02a-click');}
 const url=new URL(location.href);url.searchParams.set('review',String(index+1));history.replaceState(null,'',url);scrollTo(0,0);
}
$('judge-start-review').onclick=()=>goJudgeReview(0);
$('judge-review-prev').onclick=()=>goJudgeReview(judgeReviewStep-1);$('judge-review-next').onclick=()=>goJudgeReview(judgeReviewStep+1);$('judge-review-exit').onclick=exitJudgeReview;
$('judge-open-factory').onclick=openJudgeFactory;$('judge-try-candidate').onclick=openJudgeFactory;$('judge-inspect-case').onclick=inspectJudgeCase;
$('judge-open-package').onclick=()=>{tab('tasks');openPackage('t02a-click');};$('judge-open-results').onclick=()=>{tab('results');scrollTo(0,0);};
for(const button of document.querySelectorAll('[data-judge-route]'))button.onclick=()=>{const route=button.dataset.judgeRoute;if(route==='case')inspectJudgeCase();else if(route==='factory')openJudgeFactory();else{tab(route);scrollTo(0,0);}};
window.addEventListener('gauntlet:view',event=>{if(event.detail==='overview')loadJudgeData().catch(()=>{});});
if(document.body.dataset.view==='overview')loadJudgeData().catch(()=>{});
const requestedJudgeStep=new URLSearchParams(location.search).get('review');if(/^[123]$/.test(requestedJudgeStep||''))goJudgeReview(Number(requestedJudgeStep)-1);

$('judge-logging').onclick=()=>{
 tab('proof');
 const panel=$('experimental-logging-proof');
 panel.focus({preventScroll:true});
 panel.scrollIntoView({block:'start'});
};
