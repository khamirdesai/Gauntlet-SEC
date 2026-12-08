// Explicit opt-in: this performs real owner-hosted Docker/Harbor work.
const assert=require('node:assert/strict');const{chromium}=require('playwright');const fs=require('fs');
if(process.env.RUN_LIVE_FACTORY!=='1')throw Error('Set RUN_LIVE_FACTORY=1 deliberately to run the real CPU workflow.');
const base=process.env.BASE_URL||'http://localhost:8770/prototype/';
(async()=>{const b=await chromium.launch({headless:true,executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'});try{
 const p=await b.newPage({viewport:{width:1440,height:1100}});await p.goto(base+'#factory');await p.waitForFunction(()=>document.querySelector('#factory-run').disabled===false,{}, {timeout:30000});
 await p.fill('#factory-seed','88');await p.selectOption('#factory-mode','canonical');const post=p.waitForResponse(r=>r.request().method()==='POST'&&new URL(r.url()).pathname==='/v1/jobs');await p.click('#factory-run');const response=await post;assert.ok([200,202].includes(response.status()));const queued=await response.json();
 await p.waitForFunction(()=>['Package admitted by prototype gates.','Candidate rejected.','Execution could not complete.'].includes(document.querySelector('#factory-title').textContent),{}, {timeout:600000});
 assert.equal(await p.textContent('#factory-title'),'Package admitted by prototype gates.');assert.equal(await p.locator('#factory-controls article').count(),4);
 const download=p.waitForEvent('download');await p.click('#factory-report');const receipt=JSON.parse(fs.readFileSync(await(await download).path(),'utf8'));assert.equal(receipt.admitted,true);assert.equal(receipt.generation.policy.seed,88);assert.equal(receipt.generation.policy.mode,'canonical');assert.ok(Object.values(receipt.admission_gates).every(Boolean));
 fs.writeFileSync('work/worldclass-20261208/browser-live-result.json',JSON.stringify({base,job_id:queued.job.id,reused:queued.reused,scope:queued.reused?'Existing receipt reused; no fresh execution claimed.':'Fresh task and four fresh Harbor controls requested from the browser.',receipt},null,2));
 await p.screenshot({path:'work/worldclass-20261208/browser-live-result.png'});console.log(`PASS: actual browser -> HTTPS API -> ${queued.reused?'reused retained receipt':'new procedural task and four fresh Harbor controls'} -> admitted package receipt (${queued.job.id}).`);
 }finally{await b.close();}})().catch(e=>{console.error(e);process.exit(1);});
