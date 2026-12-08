const assert=require('node:assert/strict');const{chromium}=require('playwright');const fs=require('node:fs');
const base=process.env.BASE_URL||'http://localhost:8770/prototype/';
(async()=>{const b=await chromium.launch({headless:true,executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'});try{
 const p=await b.newPage({viewport:{width:1440,height:1100}});const errors=[];p.on('pageerror',e=>errors.push(e.message));
 await p.goto(base+'#results');await p.waitForSelector('#results-body .model-detail');assert.equal(await p.locator('#result-table-panel').isVisible(),true);assert.equal(await p.locator('#result-chart-panel').isVisible(),false);
 await p.click('#view-chart');const lines=await p.locator('#benchmark-chart line').count();await p.check('#show-intervals');assert.ok(await p.locator('#benchmark-chart line').count()>lines);assert.equal(await p.locator('#interval-scope').isVisible(),true);
 await p.selectOption('#cohort','pilot');assert.equal(await p.locator('#benchmark-chart circle').count(),2);assert.ok(await p.locator('#benchmark-chart line').count()>11);
 await p.click('#result-actions>summary');await p.click('#benchmark-method');assert.match(await p.textContent('#detail-content'),/Infrastructure/);await p.click('#close-result');
 await p.click('#view-matrix');assert.equal(await p.locator('#result-matrix-panel').isVisible(),true);assert.equal(await p.locator('#result-chart-panel').isVisible(),false);
 await p.click('#tab-tasks');await p.waitForFunction(()=>document.querySelectorAll('#task-list article').length===10);
 const ids=['t01a-click','t02a-click','t03a-click','t04a-click','t05a-click','t06b-click','t07a-click','t08a-click','t09a-click-v2','t05b-click'];
 for(const id of ids){
  await p.evaluate(id=>openPackage(id),id);await p.waitForFunction(()=>document.querySelector('#package-file-status').textContent.startsWith('Verified original bytes'));
  assert.equal(await p.locator('#package-files button').count(),8);await p.click('#package-files button[data-path="environment/Dockerfile"]');await p.waitForFunction(()=>document.querySelector('#package-file-status').textContent.startsWith('Verified original bytes'));assert.match(await p.textContent('#package-file-content'),/FROM/);
  await p.click('#verify-package');await p.waitForFunction(()=>document.querySelector('#package-bundle-status').textContent.startsWith('Verified complete archive:'));assert.equal(await p.locator('#download-package').isEnabled(),true);
  if(id==='t02a-click'){
   const event=p.waitForEvent('download');await p.click('#download-package');fs.copyFileSync(await(await event).path(),'work/prototype-review/verified-t02.tar.gz');
   const manifestEvent=p.waitForEvent('download');await p.click('#download-package-manifest');const m=JSON.parse(fs.readFileSync(await(await manifestEvent).path(),'utf8'));assert.equal(m.baseline_commit,'cf19179e8e2fd54c601378cec9e0d21bb12b6fb1');assert.ok(m.files.some(f=>f.path==='environment/upstream.pack'));
   await p.screenshot({path:'work/prototype-review/package-desktop.png'});await p.setViewportSize({width:390,height:844});assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);await p.screenshot({path:'work/prototype-review/package-mobile.png'});await p.setViewportSize({width:1440,height:1100});
  }
  await p.click('#close-package');
 }
 await p.evaluate(()=>openPackage('t02a-click'));await p.click('#package-controls');await p.waitForFunction(()=>document.querySelector('#artifact-status').textContent.startsWith('Verified'));assert.equal(await p.inputValue('#proof-task'),'t02a-click');assert.match(await p.textContent('#artifact-content'),/2434/);await p.evaluate(()=>openPackage('t02a-click'));await p.waitForFunction(()=>document.querySelector('#package-file-status').textContent.startsWith('Verified original bytes'));
 await p.route('**/bundles/t02a-click.tar.gz',route=>route.fulfill({body:'tampered archive',contentType:'application/gzip'}));await p.click('#verify-package');await p.waitForFunction(()=>document.querySelector('#package-bundle-status').textContent.startsWith('Bundle verification failed'));assert.equal(await p.locator('#download-package').isDisabled(),true);await p.unroute('**/bundles/t02a-click.tar.gz');
 await p.route('**/package-files/**/environment/Dockerfile.txt',route=>route.fulfill({status:503,body:'unavailable'}));await p.click('#package-files button[data-path="environment/Dockerfile"]');await p.waitForFunction(()=>document.querySelector('#package-file-status').textContent.includes('HTTP 503'));assert.equal(await p.textContent('#package-file-content'),'');await p.unroute('**/package-files/**/environment/Dockerfile.txt');await p.click('#close-package');
 assert.deepEqual(errors,[]);console.log('PASS: result presentation tabs, descriptive intervals, methodology, all ten complete bundle hashes, eight previews/task, baseline-bearing manifests, verified archive download, mobile modal layout, corrupted-bundle rejection, failed component fetch and no page exceptions.');
}finally{await b.close();}})().catch(e=>{console.error(e);process.exit(1);});
