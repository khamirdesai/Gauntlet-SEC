// Requires Playwright and Chrome. BASE_URL may point to a local server or the public deployment.
const assert = require('node:assert/strict');
const {chromium} = require('playwright');
const fs = require('node:fs');
const base = process.env.BASE_URL || 'http://localhost:8768/prototype/';
(async () => {
  const chrome = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
  const browser = await chromium.launch({headless:true, ...(fs.existsSync(chrome) ? {executablePath:chrome} : {})});
  try {
    const home=await browser.newPage();await home.goto(base);await home.waitForFunction(()=>document.querySelector('#judge-decision').textContent==='Rejected');assert.equal(await home.evaluate(()=>document.body.dataset.view),'overview');assert.equal(home.workers().length,0);await home.close();
    const page = await browser.newPage({viewport:{width:1440,height:1100}});
    await page.context().grantPermissions(['clipboard-read','clipboard-write'],{origin:new URL(base).origin});
    const errors = []; page.on('pageerror', e => errors.push(e.message));
    await page.goto(base+'#lab');
    await page.waitForFunction(() => document.querySelector('#proof-task').options.length === 10);
    await page.waitForFunction(()=>document.querySelector('#engine-status').textContent==='Python engine ready',{}, {timeout:90000});
    await page.click('#start');
    await page.waitForFunction(()=>document.querySelector('#comparison').children.length===2);
    assert.equal(await page.locator('#comparison article').count(), 2);
    assert.match(await page.textContent('#comparison'), /Security 4\/4/);
    assert.match(await page.textContent('#comparison'), /Security 2\/4/);
    assert.match(await page.textContent('#summary'), /Contract satisfied/);
    const downloadEvent = page.waitForEvent('download'); await page.click('#export');
    const downloaded = await downloadEvent;
    const report = JSON.parse(fs.readFileSync(await downloaded.path(), 'utf8'));
    assert.equal(report.results.length,2); assert.equal(report.results[1].checks.filter(x=>!x.passed).length,2);
    assert.match(report.scope,/Not.*Python\/Harbor/); assert.equal(report.engine,'python'); assert.equal(report.reference_source.runtime,'Pyodide 0.27.7');
    await page.selectOption('#mode','fault');
    assert.equal(await page.locator('#export').isDisabled(),true);
    await page.selectOption('#fixture','expression'); await page.click('#render');
    await page.waitForFunction(()=>document.querySelector('#output').textContent==='49');
    assert.equal(await page.textContent('#output'),'49');
    await page.click('#copy-result'); assert.equal(await page.evaluate(()=>navigator.clipboard.readText()),'49');
    assert.equal(await page.textContent('#copy-status'),'Output copied.');
    await page.click('#tests'); await page.waitForFunction(()=>document.querySelector('#summary').textContent.includes('Security 2/4')); assert.match(await page.textContent('#summary'),/Security 2\/4/);
    await page.selectOption('#fixture','html'); await page.click('#render');
    await page.waitForFunction(()=>document.querySelector('#output').textContent.startsWith('<img'));
    assert.match(await page.textContent('#output'), /<img/); assert.equal(await page.locator('#output img').count(),0);
    await page.click('#reset');
    await page.fill('#template','{{user}}'); await page.click('#render');
    await page.waitForFunction(()=>document.querySelector('#output').textContent==='{user}');
    await page.click('#reset'); assert.equal(await page.inputValue('#mode'),'reference');
    assert.equal(await page.inputValue('#template'),'{user} signed in');
    await page.click('#tab-results'); await page.waitForSelector('#results-body .model-detail');
    assert.equal(await page.locator('#results-body .model-detail').count(),6);
    await page.selectOption('#cohort','historical'); assert.equal(await page.locator('#results-body .model-detail').count(),6);
    assert.equal(await page.locator('#result-sort').isDisabled(),true);
    await page.fill('#model-search','GPT-6.1'); assert.equal(await page.locator('#results-body .model-detail').count(),1);
    await page.click('#results-body .model-detail'); assert.equal(await page.locator('#result-dialog').isVisible(),true);
    assert.match(await page.textContent('#detail-content'),/Fourteen infrastructure exclusions/);await page.click('#close-result');
    await page.fill('#model-search','');await page.selectOption('#cohort','pilot');
    await page.click('#tab-tasks'); assert.equal(await page.locator('#task-list article').count(),10);
    await page.fill('#search','logging'); assert.equal(await page.locator('#task-list article').count(),2);
    await page.fill('#search','nothing-matches'); assert.match(await page.textContent('#task-list'),/No matching tasks/);
    await page.fill('#search','template'); await page.click('#task-list button');
    assert.equal(await page.inputValue('#proof-task'),'t02a-click');
    await page.click('#verify'); await page.waitForFunction(()=>document.querySelector('#artifact-status').textContent.startsWith('Verified'));
    assert.match(await page.textContent('#artifact-content'),/template/i);
    assert.equal(await page.locator('#download-artifact').isEnabled(),true);
    // All actual control records must be fetchable, byte-consistent and retain their original reward.
    for (const task of ['t01a-click','t02a-click','t03a-click','t04a-click','t05a-click','t06b-click','t07a-click','t08a-click','t09a-click-v2','t05b-click']) {
      await page.selectOption('#proof-task',task);
      for (const mode of ['nop','oracle']) {
        await page.selectOption('#artifact',mode+'-results.json'); await page.click('#verify');
        await page.waitForFunction(()=>document.querySelector('#artifact-status').textContent.startsWith('Verified'));
        const proof=JSON.parse(await page.textContent('#artifact-content'));
        assert.equal(proof.rewards.reward,mode==='nop'?0:1); assert.equal(proof.suites.P2P.passed,2434);
      }
    }
    await page.route('**/artifacts/**/instruction.md*', route => route.fulfill({body:'tampered bytes',contentType:'text/plain'}));
    await page.selectOption('#artifact','instruction.md'); await page.click('#verify');
    await page.waitForFunction(()=>document.querySelector('#artifact-status').textContent.startsWith('Verification failed'));
    assert.equal(await page.locator('#download-artifact').isDisabled(),true);
    assert.doesNotMatch(await page.textContent('#artifact-content'),/tampered bytes/);
    await page.unroute('**/artifacts/**/instruction.md*');
    await page.route('**/artifacts/**/instruction.md*', route => route.fulfill({status:503,body:'unavailable'}));
    await page.click('#verify'); await page.waitForFunction(()=>document.querySelector('#artifact-status').textContent.includes('HTTP 503'));
    assert.equal(await page.locator('#download-artifact').isDisabled(),true);
    await page.unroute('**/artifacts/**/instruction.md*');
    await page.route('**/artifacts/**/instruction.md*', async route => {await new Promise(resolve=>setTimeout(resolve,250));await route.continue();});
    await page.click('#verify'); await page.selectOption('#artifact','task.toml'); await page.waitForTimeout(400);
    assert.equal(await page.textContent('#artifact-status'),'Not verified yet.');
    assert.equal(await page.locator('#download-artifact').isDisabled(),true);
    await page.unroute('**/artifacts/**/instruction.md*');
    const offline = await browser.newPage();
    await offline.route('**/catalog.json*', route=>route.fulfill({status:503,body:'unavailable'}));
    await offline.goto(base+'#tasks');
    await offline.waitForFunction(()=>document.querySelector('#task-list').textContent.includes('Could not load'));
    assert.equal(await offline.locator('#verify').isDisabled(),true); await offline.close();
    await page.click('#tab-lab'); await page.locator('#tab-lab').focus(); await page.keyboard.press('ArrowRight');
    assert.equal(await page.locator('#tab-tasks').getAttribute('aria-selected'),'true');
    await page.goto(base+'#proof'); assert.equal(await page.locator('#proof').isVisible(),true);
    await page.screenshot({path:'work/prototype-review/v2-desktop.png'});
    for (const width of [320,390,768]) {
      await page.setViewportSize({width,height:900}); await page.click('#tab-lab'); await page.click('#compare');
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
      for(const section of ['overview','results','factory','tasks','proof','lab','guide']) {await page.click('#tab-'+section);assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);}
      if(width===390) await page.screenshot({path:'work/prototype-review/v2-mobile.png',fullPage:true});
    }
    await page.screenshot({path:'work/prototype-review/v2-tablet.png',fullPage:true});
    const failedRuntime=await browser.newPage();
    await failedRuntime.context().route('https://cdn.jsdelivr.net/pyodide/**',route=>route.fulfill({status:503,body:'unavailable'}));
    await failedRuntime.goto(base+'#lab');
    await failedRuntime.waitForFunction(()=>document.querySelector('#engine-status').textContent.includes('unavailable'));
    await failedRuntime.selectOption('#engine','javascript');await failedRuntime.click('#compare');
    await failedRuntime.waitForFunction(()=>document.querySelector('#comparison').children.length===2);
    assert.equal(await failedRuntime.textContent('#engine-status'),'JavaScript demo ready');
    await failedRuntime.close();
    const player = await browser.newPage();
    await player.goto(base+'video.html');
    await player.waitForFunction(()=>document.querySelector('video').readyState>=1);
    assert.equal(await player.locator('video').evaluate(v=>v.duration),95);
    await player.click('[data-time="34"]');
    await player.waitForFunction(()=>{const v=document.querySelector('video');return !v.seeking && v.currentTime>=34;});
    const position=await player.locator('video').evaluate(v=>v.currentTime);
    assert.ok(position>=34 && position<42);
    assert.match(await player.textContent('#playback-status'),/Compare outcomes/);
    await player.setViewportSize({width:390,height:844});
    assert.equal(await player.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
    await player.close();
    assert.deepEqual(errors,[]);
    console.log('PASS: comparisons, exact outcomes, export, stale-state reset, safe text, filters, 20 control records, byte tampering, HTTP failure, stale-fetch protection, unavailable catalog, keyboard tabs, deep links, clipboard, video metadata, chapter seeking and responsive layout.');
  } finally {await browser.close();}
})().catch(error => {console.error(error);process.exit(1);});
