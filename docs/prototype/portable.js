'use strict';
(() => {
  const encoder = new TextEncoder();
  const modes = ['strict', 'stable-set', 'canonical'];
  const names = ['Strict', 'Stable set', 'Canonical'];
  const source = {file:'portable-v1.json',sha256:'08b848e6247ba383156f21905494cd74f2dc1343b0ce7137f0280828f5301042'};
  const loaded = new Map();
  async function read(resource) {
    if (loaded.has(resource.file)) return loaded.get(resource.file);
    const response = await fetch('data/'+resource.file);
    if (!response.ok) throw Error('Could not load package components. Please retry.');
    const bytes = await response.arrayBuffer();
    if (await digestBytes(bytes) !== resource.sha256) throw Error('Component checksum failed. Reload the workbench.');
    const data = resource === source ? JSON.parse(new TextDecoder().decode(bytes)) :
      await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).json();
    loaded.set(resource.file, data);
    return data;
  }

  // USTAR regular files only. Paths and permissions come from the pinned generator.
  function header(name, size, executable) {
    if (!/^[ -~]+$/.test(name) || name.length > 100 || name.startsWith('/') || name.split('/').includes('..'))
      throw Error('Unexpected archive path');
    const h = new Uint8Array(512);
    const field = (start, value) => h.set(encoder.encode(value), start);
    const octal = (n, width) => n.toString(8).padStart(width-1,'0')+'\0';
    field(0,name);
    field(100,octal(executable ? 0o755 : 0o644,8));
    field(108,octal(0,8)); field(116,octal(0,8));
    field(124,octal(size,12)); field(136,octal(0,12));
    field(148,'        '); field(156,'0'); field(257,'ustar\0'); field(263,'00');
    field(148,octal(h.reduce((a,b)=>a+b,0),7)+' ');
    return h;
  }
  async function build(spec, seed, mode) {
    const id = 'gs-'+mode+'-'+seed;
    const [base, parts] = await Promise.all([read(spec.base),read(spec.parts)]);
    const variant = parts.variants[mode+'/'+spec.seeds[seed][0]];
    const files = new Map();
    for (const [path, raw] of Object.entries(base.common))
      files.set(path, Uint8Array.from(atob(raw), char=>char.charCodeAt(0)));
    const render = path => parts.pool[variant[path]].replaceAll('@@TASK@@',id).replaceAll('@@SEED@@',String(seed));
    for (const path of Object.keys(variant)) if (path !== 'task.toml') files.set(path,encoder.encode(render(path)));
    let toml = render('task.toml');
    for (const path of ['test.sh','gauntlet/manifest.json'])
      toml = toml.replace('@@'+path+'@@',await digestBytes(files.get('tests/'+path)));
    if (toml.includes('@@')) throw Error('Incomplete task metadata');
    files.set('task.toml',encoder.encode(toml));
    const chunks = [];
    if (files.size !== Object.keys(base.modes).length) throw Error('Incomplete archive');
    for (const path of Object.keys(base.modes).sort()) {
      const bytes = files.get(path);
      chunks.push(header(id+'/'+path,bytes.length,base.modes[path]),bytes,new Uint8Array((512-bytes.length%512)%512));
    }
    chunks.push(new Uint8Array(1024));
    return new Response(new Blob(chunks).stream().pipeThrough(new CompressionStream('gzip'))).arrayBuffer();
  }

  let spec, busy = false;
  const seedInput = $('factory-seed'), rule = $('factory-mode'), button = $('portable-build');
  const preview = $('portable-preview'), result = document.querySelector('.factory-results');
  const note = $('portable-status');
  const check=$('run-browser'), table=$('check-output'), info=$('check-info');
  let last;
  $('check-export').onclick=()=>{if(last)download(JSON.stringify(last,null,2),last.task+'-browser.json','application/json');};
  function clearCheck(){
    table.hidden=true;
    last=null;
    info.textContent='Run both references and a designed fault in your browser. Requires a Python runtime download. Full regressions run in Harbor.';
  }
  function execute(archive,click,name) {
    return new Promise((resolve,reject)=>{
      const worker=new Worker('task-check.js?v=1');
      const stop=()=>{clearTimeout(timer);worker.terminate();};
      const timer=setTimeout(()=>{stop();reject(Error('Python download timed out'));},90000);
      worker.onmessage=({data})=>{stop();if(data.error)reject(Error(data.error));else resolve(data.report);};
      worker.onerror=()=>{stop();reject(Error('Python worker unavailable'));};
      worker.postMessage({archive:new Uint8Array(archive),click,name},[archive]);
    });
  }
  check.onclick=async()=>{
    if(!spec || busy || factoryBusy || !seedInput.reportValidity())return;
    const seed=seedInput.valueAsNumber,mode=rule.value;
    if(!spec.seeds[seed]||!modes.includes(mode))return;
    clearCheck();busy=true;factoryBusyState(true);button.disabled=check.disabled=true;
    $('portable-rows').inert=true;
    info.textContent='Verifying the archive and loading Python…';
    try{
      const bytes=await build(spec,seed,mode);
      const sha=await digestBytes(bytes);
      const src=await fetch('data/click-browser-v1.json');
      const click=await src.arrayBuffer();
      if(!src.ok || await digestBytes(click)!=='52e00c81a853eed931f7337da3b023b068982b7c7023c902a5f1a0aa91d1da57')throw Error('Click source verification failed');
      info.textContent='Starting Python and running the packaged tests on three implementations…';
      const r=await execute(bytes,new TextDecoder().decode(click),'gs-'+mode+'-'+seed);
      r.archive_sha256=sha;
      const rows=$('check-rows');rows.replaceChildren();
      for(const row of r.results){
        const tr=document.createElement('tr');tr.append(node('th',row.implementation));
        for(const k of ['F2P','SEC']){
          const suite=row[k],cell=node('td',suite.passed+'/'+suite.expected);
          cell.className=suite.passed===suite.expected?'ok':'miss';
          tr.append(cell);
        }
        rows.append(tr);
      }
      const names=r.results[2].SEC.checks.filter(x=>x.outcome==='failed').map(x=>x.test.replace(/^test_/,'').replaceAll('_',' '));
      $('check-verdict').textContent=names.length?'Security checks rejecting the fault — '+names.join(', '):'No security check rejected this fault.';
      last=r;table.hidden=false;
      info.textContent='Browser run · '+mode+' · seed '+seed+' · Python '+r.python+'. Feature and security functions only. No regression or Harbor result claimed.';
    }catch(error){info.textContent='Browser check incomplete. Retry or download the package for Harbor. '+error.message;}
    finally{busy=false;factoryBusyState(false);button.disabled=check.disabled=false;$('portable-rows').inert=false;}
  };
  function update() {
    if (!spec || busy) return;
    const seed = seedInput.valueAsNumber;
    const ok = Number.isInteger(seed) && seed >= 0 && seed <= 999 && modes.includes(rule.value);
    clearCheck();button.disabled = check.disabled = !ok;
    $('portable-policy').hidden = !ok;
    note.textContent = ok ? '' : 'Choose a whole number between 0 and 999.';
    if (!ok) return;
    const [,min,max,lo,hi] = spec.seeds[seed];
    $('portable-title').textContent = 'Return '+min+' to '+max+' integers between '+lo+' and '+hi+'.';
    $('portable-size').textContent = (max-min+13)+' feature tests · 13 security checks · 2,434 regressions';
    const values = Array.from({length: Math.max(3,min)},(_,i)=>lo+i).reverse();
    $('portable-example').textContent = [...values,values[0]].join(', ');
    const outcomes = ['Reject duplicate', '('+values.join(', ')+')', '('+values.slice().reverse().join(', ')+')'];
    const rows = $('portable-rows');
    rows.replaceChildren();
    modes.forEach((mode,i)=>{
      const row = document.createElement('button');
      row.type = 'button';
      row.setAttribute('aria-pressed',String(rule.value===mode));
      const title = document.createElement('span'), value = document.createElement('strong');
      title.textContent = names[i]; value.textContent = outcomes[i];
      row.append(title,value);
      row.onclick = () => {rule.value=mode; update(); rows.children[i].focus({preventScroll:true});};
      rows.append(row);
    });
    $('portable-command').textContent = 'tar -xzf gs-'+rule.value+'-'+seed+'.tar.gz\nharbor run -p gs-'+rule.value+'-'+seed+' -a oracle';
  }
  function showPreview() {
    if (factoryBusy) return;
    preview.hidden=false;
    result.hidden=true;
    $('portable-back').hidden = !selectedFactoryJob;
    update();
  }
  function showResults() {preview.hidden=true; result.hidden=false;}
  window.addEventListener('gauntlet:receipt',showResults);
  $('portable-back').onclick=showResults;
  $('portable-new').onclick=showPreview;
  seedInput.addEventListener('input',showPreview);
  rule.addEventListener('change',showPreview);
  button.onclick = async () => {
    if (busy || !seedInput.reportValidity()) return;
    if (!spec) return init();
    const seed = seedInput.valueAsNumber, mode = rule.value;
    if (!spec.seeds[seed] || !modes.includes(mode)) return;
    busy=true;
    button.disabled=true;
    factoryBusyState(true);
    $('portable-rows').inert=true;
    note.textContent='Verifying components and assembling the package…';
    try {
      const bytes = await build(spec,seed,mode);
      const sha = await digestBytes(bytes);
      const name = 'gs-'+mode+'-'+seed+'.tar.gz';
      download(bytes,name,'application/gzip');
      note.textContent = name+' · SHA-256 '+sha;
      $('portable-help').open=true;
    } catch(e) {
      note.textContent = 'Export stopped. '+e.message;
    } finally {
      busy=false;
      $('portable-rows').inert=false;
      factoryBusyState(false);
      button.disabled=false;
    }
  };
  async function init(){
    try {spec = await read(source);button.textContent='Build & download package';update();}
    catch(e){note.textContent=e.message;button.textContent='Retry builder';button.disabled=false;}
  }
  if (selectedFactoryJob) showResults();
  init();
})();
