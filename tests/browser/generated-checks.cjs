const {chromium}=require('playwright'),assert=require('node:assert/strict'),fs=require('node:fs'),crypto=require('node:crypto');
const base=process.env.BASE_URL||'http://localhost:8770/prototype/';
const out=process.env.SHOTS||'work/generated-checks';
fs.mkdirSync(out,{recursive:true});
(async()=>{
 const browser=await chromium.launch({headless:true,...(process.platform==='darwin'?{executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'}:{})});
 try{
  const p=await browser.newPage({viewport:{width:1440,height:1140},deviceScaleFactor:2,reducedMotion:'reduce'});
  let posts=0;const errors=[];
  p.on('pageerror',e=>errors.push(e.message));p.on('request',r=>{if(r.method()==='POST')posts++});
  await p.route('https://*.trycloudflare.com/**',r=>r.abort());
  const snap=async(id,file)=>p.locator(id).screenshot({path:out+'/'+file+'.png'});
  await p.goto(base);await p.waitForFunction(()=>document.getElementById('judge-decision').textContent==='Rejected');
  await p.evaluate(()=>document.fonts.ready);
  assert.equal(await p.locator('#security-matrix i').count(),179);
  assert.equal(await p.locator('#failed-names li').count(),7);
  await snap('.judge-exhibit','fault');
  await p.click('[data-judge-case="reference-a"]');assert.equal(await p.locator('#security-matrix i.miss').count(),0);
  await p.click('#judge-logging');await snap('#experimental-logging-proof','logging');
  await p.click('#tab-factory');await p.waitForSelector('#portable-rows button');
  await snap('.policy-body','rules');
  for(const [seed,mode] of [[17,'strict'],[0,'stable-set'],[999,'canonical']]){
   await p.fill('#factory-seed',String(seed));await p.selectOption('#factory-mode',mode);
   assert.ok(await p.isHidden('#check-output'));await p.click('#run-browser');
   await p.waitForFunction(()=>!document.querySelector('#run-browser').disabled,{},{timeout:100000});
   if(await p.isHidden('#check-output'))throw Error(await p.textContent('#check-info'));
   if(seed===17)await snap('#check-panel','python');
   const ev=p.waitForEvent('download');await p.click('#check-export');
   const report=JSON.parse(fs.readFileSync(await(await ev).path()));
   assert.equal(report.policy.mode,mode);assert.equal(report.policy.seed,seed);
   assert.equal(report.results.length,3);
   for(const r of report.results){assert.equal(r.F2P.passed,r.F2P.expected);assert.equal(r.SEC.expected,13);}
   assert.equal(report.results[0].SEC.passed,13);assert.equal(report.results[1].SEC.passed,13);assert.ok(report.results[2].SEC.passed<13);
   const ev2=p.waitForEvent('download');await p.click('#portable-build');
   assert.equal(crypto.createHash('sha256').update(fs.readFileSync(await(await ev2).path())).digest('hex'),report.archive_sha256);
   console.log(seed,mode,report.results.map(r=>[r.F2P.passed,r.SEC.passed]));
  }
  await p.locator('#factory-examples button').first().click();await p.waitForSelector('#factory-controls article');
  await snap('#factory-controls','harbor');
  await p.click('#portable-new');await p.route('**/click-browser-v1.json',r=>r.fulfill({body:'broken'}));await p.click('#run-browser');await p.waitForFunction(()=>document.querySelector('#check-info').textContent.includes('verification failed'));
  assert.ok(await p.isHidden('#check-output'));assert.equal(posts,0);assert.deepEqual(errors,[]);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)});
