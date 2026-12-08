// UI/reconnection assertions. All synthetic API traffic below is mocked, never benchmark evidence.
const assert=require('node:assert/strict'),{chromium}=require('playwright'),fs=require('fs');
const base=process.env.BASE_URL||'http://localhost:8770/prototype/';
(async()=>{const b=await chromium.launch({headless:true,executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'});try{
 const p=await b.newPage({viewport:{width:1440,height:1050},reducedMotion:'reduce'});const errors=[];p.on('pageerror',e=>errors.push(e.message));await p.goto(base+'#results');await p.waitForSelector('#results-body .model-detail');const background=await p.evaluate(()=>getComputedStyle(document.body).backgroundColor);
 assert.equal(await p.locator('#results-csv').isVisible(),false);assert.equal(await p.locator('[data-family="Claude"]').isVisible(),false);
 await p.focus('#result-filters>summary');await p.keyboard.press('Enter');await p.click('[data-family="Claude"]');assert.equal(await p.locator('#results-body .model-detail').count(),2);assert.equal(await p.locator('#result-filters').evaluate(e=>e.open),false);assert.match(await p.textContent('#filter-label'),/Claude/);
 await p.click('#result-actions>summary');await p.keyboard.press('Escape');assert.equal(await p.locator('#result-actions').evaluate(e=>e.open),false);assert.equal(await p.evaluate(()=>document.activeElement===document.querySelector('#result-actions>summary')),true);
 await p.click('#result-filters>summary');await p.click('#workspace-title');assert.equal(await p.locator('#result-filters').evaluate(e=>e.open),false);
 await p.click('#tab-factory');assert.equal(await p.evaluate(()=>getComputedStyle(document.body).backgroundColor),background);await p.click('#tab-guide');assert.equal(await p.evaluate(()=>getComputedStyle(document.body).backgroundColor),background);
 await p.focus('#tab-guide');await p.keyboard.press('ArrowUp');assert.equal(await p.locator('#tab-proof').getAttribute('aria-selected'),'true');
 await p.focus('#skip-workspace');await p.keyboard.press('Enter');assert.equal(await p.evaluate(()=>document.activeElement.id),'workspace');assert.equal(await p.evaluate(()=>document.body.dataset.view),'proof');
 // Same fixed data and visible data-quality warning survive the visual redesign.
 await p.click('#tab-results');await p.selectOption('#cohort','broad');assert.match(await p.textContent('#cohort-quality'),/6\/36/);assert.match(await p.textContent('#cohort-quality'),/30 infrastructure/);
 for(const width of[320,390,768,1440]){await p.setViewportSize({width,height:900});for(const view of['overview','results','factory','lab','tasks','proof','guide']){await p.click('#tab-'+view);assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false,`${view} width ${width}`);}}
 await p.setViewportSize({width:390,height:844});await p.click('#tab-results');await p.click('#result-filters>summary');const bounds=await p.locator('#result-filters .popover-content').boundingBox();assert.ok(bounds.x>=0&&bounds.x+bounds.width<=390);await p.keyboard.press('Escape');
 await p.evaluate(()=>document.documentElement.style.fontSize='200%');assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);await p.evaluate(()=>document.documentElement.style.fontSize='');
 // Simulate a lost tunnel, then a published endpoint change. Resume must GET the same job, not POST a new one.
 const q=await b.newPage();const id='b'.repeat(32);const fixture=JSON.parse(fs.readFileSync('docs/prototype/live-examples/536c3561f4c743339e3e27f0f4c22df5/job.json'));let configurations=0,posts=0,failures=0,resumed=0;
 await q.route('**/runner.json*',route=>{configurations++;return route.fulfill({contentType:'application/json',body:JSON.stringify({api_base:`https://${configurations===1?'old':'recovered'}-gauntlet-test.trycloudflare.com`})});});
 await q.route('https://*.trycloudflare.com/**',route=>{const u=new URL(route.request().url());let data;
  if(u.pathname==='/health')data={service:'gauntlet-live-runner',docker_ready:true};
  else if(route.request().method()==='POST'){posts++;data={job:{...fixture,id,status:'queued',events:[],result:null,finished_at_utc:null},reused:false};}
  else if(u.hostname.startsWith('old-')){failures++;return route.fulfill({status:503,contentType:'application/json',body:'{"error":"mocked lost connection"}'});}
  else{resumed++;data={...fixture,id};}
  return route.fulfill({contentType:'application/json',body:JSON.stringify(data)});
 });
 await q.goto(base+'#factory');await q.waitForFunction(()=>!document.querySelector('#factory-run').disabled);await q.fill('#factory-seed','101');await q.selectOption('#factory-mode','canonical');await q.click('#factory-run');await q.locator('#factory-resume').waitFor({state:'visible',timeout:15000});assert.equal(posts,1);assert.ok(failures>=3);assert.match(q.url(),new RegExp('job='+id));await q.click('#factory-resume');await q.waitForFunction(()=>document.querySelector('#factory-title').textContent==='Package admitted by prototype gates.');assert.equal(posts,1);assert.ok(resumed>=1&&configurations>=2);assert.equal(await q.locator('#factory-resume').isVisible(),false);await q.close();
 assert.deepEqual(errors,[]);console.log('PASS: shared light surfaces, secondary-action disclosures, keyboard/Escape/outside close, filter feedback, skip link and vertical tabs, cohort integrity, 320–1440 layouts, 200% base font, and mocked changed-endpoint recovery with one POST and the same job ID. Mocked traffic is not fresh Harbor execution.');
 }finally{await b.close();}})().catch(e=>{console.error(e);process.exit(1)});
