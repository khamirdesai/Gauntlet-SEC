// Browser wiring uses explicit mocks; retained receipts and optional real-run checks are separate.
const assert=require('node:assert/strict');const{chromium}=require('playwright');const fs=require('fs');const crypto=require('crypto');
const base=process.env.BASE_URL||'http://localhost:8770/prototype/';
(async()=>{const b=await chromium.launch({headless:true,executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'});try{
 const p=await b.newPage({viewport:{width:1440,height:1100}});await p.context().grantPermissions(['clipboard-read','clipboard-write'],{origin:new URL(base).origin});const errors=[];p.on('pageerror',e=>errors.push(e.message));
 let posts=0;p.on('request',r=>{if(r.method()==='POST')posts++;});
 await p.goto(base+'#factory');await p.waitForSelector('#factory-examples button');await p.locator('#factory-examples button').first().click();
 await p.waitForFunction(()=>document.querySelector('#factory-title').textContent==='Package admitted by prototype gates.');assert.equal(posts,0);assert.equal(await p.locator('#factory-controls article').count(),4);assert.match(await p.textContent('#factory-controls'),/2434\/2434/);assert.match(await p.textContent('#factory-controls'),/Fault rejected despite passing feature/);
 const reportEvent=p.waitForEvent('download');await p.click('#factory-report');const report=JSON.parse(fs.readFileSync(await(await reportEvent).path(),'utf8'));assert.equal(report.admitted,true);assert.equal(Object.keys(report.controls).length,4);assert.match(report.scope,/not LLM drafting/);
 const bundleEvent=p.waitForEvent('download');await p.click('#factory-bundle');const bytes=fs.readFileSync(await(await bundleEvent).path());assert.equal(crypto.createHash('sha256').update(bytes).digest('hex'),report.bundle.sha256);
 await p.click('#factory-share');const shared=await p.evaluate(()=>navigator.clipboard.readText());assert.match(shared,/example=/);const linked=await b.newPage();await linked.goto(shared);await linked.waitForFunction(()=>document.querySelector('#factory-title').textContent==='Package admitted by prototype gates.');await linked.close();
 await p.evaluate(()=>scrollTo(0,0));await p.screenshot({path:'work/worldclass-20261208/factory-desktop.png'});await p.setViewportSize({width:390,height:844});assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);await p.locator('#factory-controls').scrollIntoViewIfNeeded();await p.screenshot({path:'work/worldclass-20261208/factory-mobile.png'});
 // An unavailable runner must not disable timestamped static examples.
 const offline=await b.newPage();await offline.route('https://*.trycloudflare.com/**',route=>route.abort());await offline.goto(base+'#factory');await offline.waitForFunction(()=>document.querySelector('#runner-status').textContent==='Live CPU runner unavailable');assert.equal(await offline.locator('#factory-run').isDisabled(),true);await offline.locator('#factory-examples button').first().click();await offline.waitForFunction(()=>document.querySelector('#factory-title').textContent==='Package admitted by prototype gates.');await offline.close();
 // Synthetic lifecycle tests only the presentation of actual state transitions.
 const mock=await b.newPage();const id='a'.repeat(32);let polls=0;const recorded=JSON.parse(fs.readFileSync('docs/prototype/live-examples/'+new URL(shared).searchParams.get('example')+'/job.json','utf8'));let submitted;
 await mock.route('https://*.trycloudflare.com/**',async route=>{const url=new URL(route.request().url());let data;
  if(url.pathname==='/health')data={service:'gauntlet-live-runner',docker_ready:true};
  else if(route.request().method()==='POST'){submitted=route.request().postDataJSON();data={job:{...recorded,id,status:'queued',events:[],result:null,finished_at_utc:null},reused:false};}
  else{polls++;data=polls<2?{...recorded,id,status:'running',events:recorded.events.slice(0,2),result:null,finished_at_utc:null}:{...recorded,id};}
  await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(data)});
 });
 await mock.goto(base+'#factory');await mock.waitForFunction(()=>!document.querySelector('#factory-run').disabled);await mock.fill('#factory-seed','88');await mock.selectOption('#factory-mode','canonical');await mock.click('#factory-run');await mock.waitForFunction(()=>document.querySelector('#factory-title').textContent==='Package admitted by prototype gates.');assert.deepEqual(submitted,{seed:88,mode:'canonical'});assert.ok(polls>=2);assert.match(await mock.textContent('#factory-scope'),/Requested fresh execution/);await mock.close();
 assert.deepEqual(errors,[]);console.log('PASS: static calibrated examples without POSTs, four real retained control records, report/archive hashes, share restoration, mobile layout, unavailable-runner fallback, and explicitly mocked queue/poll lifecycle. No mock is counted as fresh execution.');
 }finally{await b.close();}})().catch(e=>{console.error(e);process.exit(1);});
