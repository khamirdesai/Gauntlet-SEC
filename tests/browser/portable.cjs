// Real browser assembly with the optional container server deliberately unavailable.
const {chromium}=require('playwright'),assert=require('node:assert/strict'),fs=require('node:fs'),crypto=require('node:crypto');
const base=process.env.BASE_URL||'http://localhost:8770/prototype/';
const root=process.env.GAUNTLET_TEST_OUT||'work/portable-20261212';
fs.mkdirSync(root,{recursive:true});
(async()=>{
 const b=await chromium.launch({headless:true,...(process.env.CHROME_BIN||process.platform==='darwin'?{executablePath:process.env.CHROME_BIN||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'}:{})});
 try{
  const p=await b.newPage({viewport:{width:1440,height:1000}}),errors=[];
  let posts=0;
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(r.method()==='POST')posts++});
  await p.route('https://*.trycloudflare.com/**',r=>r.abort());
  await p.goto(base+'#factory');
  await p.waitForSelector('#portable-rows button');
  await p.evaluate(()=>document.fonts.ready);
  for(const width of [1440,390,320,768]){
   await p.setViewportSize({width,height:980});
   assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false,'overflow '+width);
   if(width!==1440)await p.locator('#portable-preview').scrollIntoViewIfNeeded();
   await p.screenshot({path:root+'/factory-'+width+'.png'});
  }
  await p.fill('#factory-seed','1000');
  assert.ok(await p.isDisabled('#portable-build'));
  for(const [seed,mode] of [[17,'strict'],[0,'stable-set'],[999,'canonical'],[88,'canonical']]){
   await p.fill('#factory-seed',String(seed));
   await p.locator('#portable-rows button').nth(['strict','stable-set','canonical'].indexOf(mode)).click();
   assert.equal(await p.inputValue('#factory-mode'),mode);
   const event=p.waitForEvent('download',{timeout:20000});
   await p.click('#portable-build');
   const dl=await event;
   assert.equal(dl.suggestedFilename(),'gs-'+mode+'-'+seed+'.tar.gz');
   await dl.saveAs(root+'/'+dl.suggestedFilename());
   const hash=crypto.createHash('sha256').update(fs.readFileSync(await dl.path())).digest('hex');
   assert.ok((await p.textContent('#portable-status')).includes(hash));
   console.log(dl.suggestedFilename(),hash);
  }
  await p.locator('#factory-examples button').first().click();
  await p.waitForSelector('#factory-controls article');
  await p.click('#portable-new');
  await p.click('#portable-back');
  assert.ok(await p.isVisible('#factory-controls'));
  await p.goto(base+'#proof');await p.waitForSelector('#experimental-logging-proof');
  assert.match(await p.textContent('#experimental-logging-proof'),/11\/34/);
  await p.locator('#experimental-logging-proof').screenshot({path:root+'/logging.png'});
  await p.route('**/portable-v1-parts-*.bin',r=>r.fulfill({body:'damaged'}));
  await p.goto(base+'#factory');await p.reload();await p.waitForSelector('#portable-rows button');
  await p.click('#portable-build');
  await p.waitForFunction(()=>document.querySelector('#portable-status').textContent.includes('checksum failed'));
  assert.equal(posts,0);assert.deepEqual(errors,[]);
  console.log('PASS browser export, checksums, input bounds, responsive layouts, recorded results and corrupt component rejection. Zero server jobs.');
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exit(1)});
