// Recorded result discovery, honest cohort boundaries, exports and local-run planning.
const assert=require('node:assert/strict');
const {chromium}=require('playwright');
const fs=require('node:fs');
const base=process.env.BASE_URL||'http://localhost:8770/prototype/';
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'});
 try{
  const p=await browser.newPage({viewport:{width:1440,height:1050}});
  await p.context().grantPermissions(['clipboard-read','clipboard-write'],{origin:new URL(base).origin});
  const errors=[];p.on('pageerror',e=>errors.push(e.message));
  const open=async id=>{if(!await p.locator('#'+id).evaluate(el=>el.open))await p.click('#'+id+'>summary');};
  await p.goto(base+'#results');await p.waitForSelector('#results-body .model-detail');
  assert.equal(await p.inputValue('#cohort'),'historical');
  assert.equal(await p.locator('#results-body .model-detail').count(),6);assert.match(await p.textContent('#results-body'),/Claude Sonnet/);
  assert.match(await p.textContent('#result-overview'),/7recorded model IDs13agent configurations4separate evaluation cohorts/);
  assert.equal(p.workers().length,0);
  await open('result-filters');await p.click('[data-family="Claude"]');assert.equal(await p.locator('#results-body .model-detail').count(),2);
  await p.locator('#results-body .compare-config').nth(0).check();await p.locator('#results-body .compare-config').nth(1).check();await p.click('#compare-models');
  assert.match(await p.textContent('#detail-content'),/Claude Haiku/);assert.match(await p.textContent('#detail-content'),/Claude Sonnet/);await p.click('#close-result');
  await open('result-filters');await p.click('[data-family="OpenAI"]');await open('result-actions');await p.click('#share-results');const shared=await p.evaluate(()=>navigator.clipboard.readText());assert.match(shared,/cohort=historical/);assert.match(shared,/family=OpenAI/);const sharePage=await browser.newPage();await sharePage.goto(shared);await sharePage.waitForSelector('#results-body .model-detail');assert.equal(await sharePage.locator('#results-body .model-detail').count(),2);assert.match(await sharePage.textContent('#results-body'),/GPT-6/);await sharePage.close();assert.equal(await p.locator('#results-body .model-detail').count(),2);
  await p.locator('#results-body .model-detail').filter({hasText:'GPT-6.1'}).click();
  assert.match(await p.textContent('#detail-content'),/Fourteen infrastructure exclusions/);assert.match(await p.textContent('#detail-content'),/Infrastructure errors: 14/);await p.click('#close-result');
  await open('result-filters');await p.click('[data-family="Gemma"]');assert.equal(await p.inputValue('#cohort'),'practice');
  assert.match(await p.textContent('#cohort-scope'),/different tasks/);assert.match(await p.textContent('#results-body'),/1 practice task/);
  await p.click('#results-body .model-detail');assert.match(await p.textContent('#detail-content'),/F2P: 9\/11/);assert.match(await p.textContent('#detail-content'),/SEC: 29\/34/);assert.match(await p.textContent('#detail-content'),/P2P: 38\/38/);await p.click('#close-result');
  await open('source-details');await p.click('#verify-results-source');await p.waitForFunction(()=>document.querySelector('#result-verification').textContent.startsWith('Verified:'));
  const csvEvent=p.waitForEvent('download');await open('result-actions');await p.click('#results-csv');const csv=fs.readFileSync(await(await csvEvent).path(),'utf8');assert.match(csv,/Gemma 4 26B/);assert.match(csv,/notes_web/);assert.equal(csv.trim().split('\r\n').length,2);
  await p.route('**/data/historical-report.json',route=>route.fulfill({body:'{}',contentType:'application/json'}));
  await p.selectOption('#cohort','historical');await open('source-details');await p.click('#verify-results-source');await p.waitForFunction(()=>document.querySelector('#result-verification').textContent.startsWith('Verification failed:'));await p.unroute('**/data/historical-report.json');
  await p.route('**/data/historical-report.json',route=>route.fulfill({status:503,body:'unavailable'}));await open('source-details');await p.click('#verify-results-source');await p.waitForFunction(()=>document.querySelector('#result-verification').textContent.includes('HTTP 503'));await p.unroute('**/data/historical-report.json');
  await p.selectOption('#cohort','broad');assert.match(await p.textContent('#cohort-quality'),/6\/36 usable/);assert.match(await p.textContent('#cohort-quality'),/30 infrastructure/);assert.equal(await p.locator('#results-body .model-detail').count(),2);
  await open('result-filters');await p.click('[data-family="all"]');assert.equal(await p.locator('#task-matrix tbody tr').count(),6);
  await p.click('#view-matrix');await p.selectOption('#matrix-metric','func_pass');assert.match(await p.textContent('#task-matrix caption'),/functional full-instruction/);
  await p.click('#view-table');await p.fill('#model-search','none-matches-this');assert.equal(await p.locator('#results-body .model-detail').count(),0);assert.equal(await p.locator('#results-csv').isDisabled(),true);assert.equal(await p.locator('#chart-download').isDisabled(),true);
  await open('result-filters');await p.click('[data-family="all"]');
  await p.click('#tab-guide');await p.click('[data-jump="results"]');await p.goBack();await p.waitForFunction(()=>document.body.dataset.view==='guide');assert.equal(await p.locator('#guide').isVisible(),true);
  await p.locator('#evaluation-form button[type=submit]').click();assert.match(await p.textContent('#evaluation-plan'),/--backend api/);assert.match(await p.textContent('#evaluation-plan'),/--dry-run/);
  assert.match(await p.textContent('#evaluation-plan'),/evidence\/user-my-evaluation-20261208/);
  const scriptEvent=p.waitForEvent('download');await p.click('#plan-download');fs.copyFileSync(await(await scriptEvent).path(),'work/prototype-review/generated-plan.sh');
  await p.click('#plan-copy');assert.match(await p.evaluate(()=>navigator.clipboard.readText()),/--dry-run/);
  await p.selectOption('#run-provider','compatible');assert.equal(await p.locator('#plan-download').isDisabled(),true);
  await p.fill('#run-endpoint','https://user:pass@example.com/v1');await p.locator('#evaluation-form button[type=submit]').click();assert.match(await p.textContent('#plan-status'),/without credentials/);
  await p.fill('#run-endpoint','http://127.0.0.1:8000/v1');await p.fill('#run-model','my-model');await p.locator('#evaluation-form button[type=submit]').click();assert.match(await p.textContent('#evaluation-plan'),/GAUNTLET_AGENT_PROVIDER='compatible'/);
  await p.selectOption('#run-provider','claude');await p.locator('#evaluation-form button[type=submit]').click();assert.match(await p.textContent('#evaluation-plan'),/--agent claude-code/);
  await p.fill('#run-model','bad;echo-unsafe');await p.locator('#evaluation-form button[type=submit]').click();assert.equal(await p.locator('#plan-download').isDisabled(),true);assert.match(await p.textContent('#plan-status'),/Use a model ID/);
  for(const width of[320,390,768]){await p.setViewportSize({width,height:900});for(const section of['guide','results','factory','tasks','proof','lab']){await p.click('#tab-'+section);assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false,`${section} overflow at ${width}`);}}
  await p.setViewportSize({width:390,height:900});await p.click('#tab-results');await p.click('#view-table');await p.locator('#mobile-results .compare-config').nth(0).check();await p.locator('#mobile-results .compare-config').nth(1).check();await p.click('#compare-models');assert.equal(await p.locator('#result-dialog').isVisible(),true);await p.click('#close-result');await p.locator('#mobile-results .compare-config').nth(0).uncheck();await p.locator('#mobile-results .compare-config').nth(1).uncheck();
  await p.setViewportSize({width:1440,height:1050});await p.click('#tab-results');await p.screenshot({path:'work/prototype-review/v5-results.png'});
  await p.click('#view-matrix');await p.locator('#task-matrix').scrollIntoViewIfNeeded();await p.screenshot({path:'work/prototype-review/v5-matrix.png'});
  await p.click('#tab-guide');await p.evaluate(()=>scrollTo(0,0));await p.screenshot({path:'work/prototype-review/v5-guide.png'});
  const broken=await browser.newPage();await broken.route('**/results.json*',route=>route.fulfill({status:503,body:'unavailable'}));await broken.goto(base+'#results');await broken.waitForFunction(()=>document.querySelector('#cohort-scope').textContent.includes('HTTP 503'));assert.equal(await broken.locator('#results-download').isDisabled(),true);assert.equal(await broken.locator('#verify-results-source').isDisabled(),true);await broken.close();
  assert.deepEqual(errors,[]);
  console.log('PASS: all thirteen configurations, family shortcuts, exact Gemma practice suites, separate cohorts, two-configuration comparison, infrastructure exclusions, task-family matrix, CSV export, original-source hashing/tamper rejection, local dry-run plans, clipboard/download, credential URL rejection, shell injection rejection, stale-plan reset, mobile layout and no page exceptions.');
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exit(1);});
