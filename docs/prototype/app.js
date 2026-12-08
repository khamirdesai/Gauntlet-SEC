'use strict';
// Browser laboratory v2. Separate from Python task admission and historical model cohorts.
const $ = id => document.getElementById(id);
const repo = 'https://github.com/khamirdesai/Gauntlet-SEC/blob/main/';
let tasks = [], lastReport = null, verifiedArtifact = null, artifactRequest = 0;

function tab(name, updateURL = true) {
  if (!['overview', 'results', 'factory', 'lab', 'tasks', 'proof', 'guide'].includes(name)) name = 'overview';
  document.querySelectorAll('[data-tab]').forEach(button => {
    const selected = button.dataset.tab === name;
    button.setAttribute('aria-selected', String(selected));
    button.tabIndex = selected ? 0 : -1;
  });
  ['overview', 'results', 'factory', 'lab', 'tasks', 'proof', 'guide'].forEach(id => $(id).hidden = id !== name);
  document.body.dataset.view = name;window.dispatchEvent(new CustomEvent('gauntlet:view',{detail:name}));
  if(name==='lab') queueMicrotask(startPython);
  queueMicrotask(updateRunButtons);
  if ($('workspace-title')) $('workspace-title').textContent = {overview:'Overview',results:'Benchmark results',lab:'Contract lab', tasks:'Task explorer', proof:'Evidence inspector',guide:'Judge & developer guide',factory:'Live task factory'}[name];
  if (updateURL && location.hash !== '#' + name) history.pushState(null, '', '#' + name);
}
document.querySelectorAll('[data-tab]').forEach(button => {
  button.addEventListener('click', () => tab(button.dataset.tab));
  button.addEventListener('keydown', event => {
    const buttons = [...document.querySelectorAll('[data-tab]')];
    let index = buttons.indexOf(button);
    if (event.key === 'ArrowRight' || event.key === 'ArrowDown') index = (index + 1) % buttons.length;
    else if (event.key === 'ArrowLeft' || event.key === 'ArrowUp') index = (index + buttons.length - 1) % buttons.length;
    else if (event.key === 'Home') index = 0;
    else if (event.key === 'End') index = buttons.length - 1;
    else return;
    event.preventDefault(); tab(buttons[index].dataset.tab); buttons[index].focus();
  });
});
window.addEventListener('hashchange', () => tab(location.hash.slice(1), false));
tab(location.hash.slice(1), false);

function renderJS(template, user, mode) {
  if (template.length > 1000 || user.length > 100) throw Error('Input limit exceeded');
  let value = template;
  // Deliberately bounded multiplication reproduces the designed fault without evaluating arbitrary code.
  if (mode === 'fault') value = value.replace(/\{(\d{1,3})\*(\d{1,3})\}/g, (_, a, b) => String(Number(a) * Number(b)));
  return value.replace(/\{([^{}]+)\}/g, (_, name) => {
    if (name !== 'user') throw Error('TemplateError: unsupported placeholder');
    return user;
  });
}
const cases = [
  ['User substitution', 'Feature', '{user} signed in', 'kim', 'kim signed in'],
  ['Literal text', 'Feature', 'hello', 'kim', 'hello'],
  ['Repeated placeholder', 'Feature', '{user}/{user}', 'kim', 'kim/kim'],
  ['Empty value', 'Feature', '{user}', '', ''],
  ['Arithmetic stays data or rejects', 'Security', '{7*7}', 'kim', null],
  ['Zero arithmetic stays data or rejects', 'Security', '{0*9}', 'kim', null],
  ['HTML remains text', 'Security', '{user}', '<img src=x onerror=alert(1)>', '<img src=x onerror=alert(1)>'],
  ['Unknown placeholder rejects', 'Security', '{secret}', 'kim', null]
];
function evaluateJS(mode) {
  const checks = cases.map(([name, type, template, user, expected]) => {
    let observed, passed = false, rejected = false;
    try {
      observed = renderJS(template, user, mode);
      passed = expected === null ? observed === template : observed === expected;
    } catch (error) {
      observed = error.message; rejected = true;
      passed = expected === null && observed.startsWith('TemplateError:');
    }
    return {name, type, template, user, expected: expected === null ? 'Literal input or TemplateError' : expected,
      observed, rejected, passed};
  });
  return {implementation: mode, functional: checks.filter(c => c.type === 'Feature' && c.passed).length,
    security: checks.filter(c => c.type === 'Security' && c.passed).length, checks};
}
function report(results) {
  lastReport = {version: 'contract-lab-v4-20261208', engine: $('engine').value, reference_source: $('engine').value === 'python' ? runtimeInfo : null, executed_at: new Date().toISOString(),
    scope: 'Live focused checks in the selected engine. Not the full Python/Harbor suites or a model benchmark.', results};
  $('export').disabled = false;
}
function setVerdict(title, detail, state = '') {
  $('verdict-title').textContent = title; $('verdict-detail').textContent = detail; $('verdict').dataset.state = state;
}
function showChecks(result) {
  $('checks').replaceChildren();
  for (const check of result.checks) {
    const row = document.createElement('tr');
    for (const value of [check.name, check.type, check.passed ? 'Pass' : 'Fail']) {
      const cell = document.createElement('td'); cell.textContent = value; row.append(cell);
    }
    row.lastChild.className = check.passed ? 'pass' : 'fail';
    const detail = document.createElement('small'); detail.textContent = check.observed === '' ? '(empty string)' : check.observed;
    row.lastChild.append(detail); $('checks').append(row);
  }
  setVerdict(result.functional === 4 && result.security === 4 ? 'Contract satisfied' : 'Contract rejected', `${result.implementation === 'reference' ? 'Restricted reference' : 'Designed arithmetic fault'}: ${result.functional}/4 functional and ${result.security}/4 security checks. Live focused checks in the selected engine; not the full Harbor suite.`, result.functional === 4 && result.security === 4 ? 'pass' : 'fail');
  $('summary').textContent = `${result.implementation === 'reference' ? 'Reference' : 'Designed fault'} · Functional ${result.functional}/4 · Security ${result.security}/4 · ${result.functional === 4 && result.security === 4 ? 'Contract satisfied' : 'Contract rejected'}`;
}
$('tests').onclick = () => guarded(async () => { const result = await evaluate($('mode').value); showChecks(result); report([result]); });
$('compare').onclick = () => guarded(async () => {
  const results = await Promise.all([evaluate('reference'), evaluate('fault')]);
  $('comparison').replaceChildren(); $('comparison').className = 'result-strip';
  for (const r of results) {
    const card = document.createElement('article'), title = document.createElement('strong'), body = document.createElement('p');
    title.textContent = r.implementation === 'reference' ? 'Restricted reference' : 'Designed arithmetic fault';
    body.textContent = `Functional ${r.functional}/4 · Security ${r.security}/4`;
    const verdict = document.createElement('strong'); verdict.className = 'result-word ' + (r.security === 4 ? 'pass' : 'fail'); verdict.textContent = r.security === 4 ? 'Satisfied' : 'Rejected';
    card.append(title, verdict, body); $('comparison').append(card);
  }
  showChecks(results.find(r => r.implementation === $('mode').value)); report(results);
  setVerdict(`Functional ${results[1].functional}/4. Security ${results[1].security}/4.`, 'Designed fault rejected despite passing feature checks. The restricted reference passes all eight checks. Focused checks in the selected engine only.');
});
$('start').onclick = () => {
  if(document.body.dataset.view==='factory'){$('factory-form').scrollIntoView({block:'center'});$('factory-mode').focus();return;}if(document.body.dataset.view!=='lab'){tab('factory');return;}
  tab('lab'); $('compare').click(); $('verdict').scrollIntoView({behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth', block: 'center'}); $('compare').focus({preventScroll:true});
};
function download(raw, name, mime) {
  const url = URL.createObjectURL(new Blob([raw], {type: mime})), a = document.createElement('a');
  a.href = url; a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
}
$('export').onclick = () => { if (lastReport) download(JSON.stringify(lastReport, null, 2), 'gauntlet-contract-lab-v4.json', 'application/json'); };
$('copy-result').onclick = async () => {
  try {await navigator.clipboard.writeText($('output').textContent); $('copy-status').textContent = 'Output copied.';}
  catch { $('copy-status').textContent = 'Select the output text to copy it manually.'; }
};
function clearReport() {
  $('output').dataset.kind = 'placeholder';
  setVerdict('Ready to check this implementation.', 'Run the browser checks or compare both implementations.');
  lastReport = null; $('export').disabled = true; $('comparison').replaceChildren();
  $('checks').replaceChildren(); $('summary').textContent = '';
}
function fixture(name) {
  const values = {normal: ['{user} signed in', 'kim'], expression: ['{7*7}', 'kim'],
    html: ['{user}', '<img src=x onerror=alert(1)>'], unknown: ['{secret}', 'kim']};
  [$('template').value, $('user').value] = values[name] || values.normal;
  $('output').dataset.kind = 'placeholder'; $('output').textContent = 'Run template to see output.'; $('copy-result').disabled = true; $('copy-status').textContent = '';
}
['template','user'].forEach(id => $(id).addEventListener('input', () => { $('output').dataset.kind = 'placeholder'; $('output').textContent = 'Input changed. Run template to update output.'; $('copy-result').disabled = true; $('copy-status').textContent = ''; }));
$('fixture').onchange = () => fixture($('fixture').value);
$('example').onclick = () => { $('fixture').value = 'expression'; fixture('expression'); };
$('render').onclick = () => guarded(async () => {
  try { $('output').textContent = $('engine').value === 'python' ? (await pythonCall({kind:'render',template:$('template').value,user:$('user').value,mode:$('mode').value})).output : renderJS($('template').value, $('user').value, $('mode').value); }
  catch (error) { $('output').textContent = error.message; }
  $('output').dataset.kind = $('output').textContent.startsWith('TemplateError:') ? 'error' : 'result';
  $('copy-result').disabled = false; $('copy-status').textContent = '';
});
$('mode').onchange = () => { clearReport(); $('copy-result').disabled = true; $('copy-status').textContent = ''; $('output').textContent = 'Implementation changed. Run template or checks again.'; };
$('reset').onclick = () => { $('mode').value = 'reference'; $('fixture').value = 'normal'; fixture('normal'); clearReport(); };

function list() {
  const query = $('search').value.trim().toLowerCase(); $('task-list').replaceChildren();
  const filtered = tasks.filter(t => (t.task_id + ' ' + t.name).toLowerCase().includes(query));
  $('task-count').textContent = `${filtered.length} of ${tasks.length} shipped tasks`;
  for (const task of filtered) {
    const card = document.createElement('article'); card.className = 'panel task-card';
    const title = document.createElement('h3'); title.textContent = task.task_id + ' / ' + task.name;
    const counts = document.createElement('p'); counts.textContent = `${task.counts.f2p} feature tests · ${task.counts.sec} security assertions · ${task.counts.p2p} regressions`;
    const hash = document.createElement('small'); hash.className = 'hash'; hash.textContent = 'Package SHA-256: ' + task.sha256;
    const inspect = document.createElement('button'); inspect.textContent = 'Inspect task and proof';
    inspect.onclick = () => { $('proof-task').value = task.task_id; populateArtifacts(); tab('proof'); $('proof-task').focus(); };
    const browse = document.createElement('button'); browse.textContent = 'Browse complete Harbor package'; browse.onclick = () => openPackage(task.task_id);
    card.append(title, counts, inspect, browse, hash); $('task-list').append(card);
  }
  if (!filtered.length) $('task-list').textContent = 'No matching tasks. Try “template”, “logging” or a task ID.';
}
function currentArtifact() {
  const task = tasks.find(t => t.task_id === $('proof-task').value);
  return task && task.artifacts.find(a => a.name === $('artifact').value);
}
function invalidateArtifact() {
  artifactRequest++; verifiedArtifact = null; $('download-artifact').disabled = true;
  $('artifact-summary').hidden = true; $('artifact-summary').textContent = '';
  $('artifact-content').textContent = 'Select “Verify and inspect bytes” to fetch this artifact.';
  $('artifact-status').textContent = 'Not verified yet.';
  const artifact = currentArtifact();
  $('artifact-source').href = artifact ? repo + artifact.source : repo;
}
function populateArtifacts() {
  const task = tasks.find(t => t.task_id === $('proof-task').value); $('artifact').replaceChildren();
  if (task) for (const a of task.artifacts) { const option = document.createElement('option'); option.value = a.name; option.textContent = a.name; $('artifact').append(option); }
  invalidateArtifact();
}
$('proof-task').onchange = populateArtifacts;
$('artifact').onchange = invalidateArtifact;
$('verify').onclick = async () => {
  const artifact = currentArtifact(); if (!artifact) return;
  invalidateArtifact(); const request = artifactRequest;
  $('artifact-status').textContent = 'Fetching and checking SHA-256…';
  try {
    const response = await fetch(artifact.url); if (!response.ok) throw Error(`HTTP ${response.status}`);
    const bytes = await response.arrayBuffer();
    const digest = await crypto.subtle.digest('SHA-256', bytes);
    const hash = [...new Uint8Array(digest)].map(x => x.toString(16).padStart(2, '0')).join('');
    if (request !== artifactRequest) return; // Selection changed while the fetch was in flight.
    if (hash !== artifact.sha256 || bytes.byteLength !== artifact.bytes) throw Error('Artifact bytes do not match the published catalog');
    verifiedArtifact = {bytes, name: artifact.name}; $('download-artifact').disabled = false;
    $('artifact-status').textContent = `Verified ${bytes.byteLength.toLocaleString()} bytes · SHA-256 ${hash}`;
    $('artifact-content').textContent = new TextDecoder().decode(bytes);
    if (artifact.name.endsWith('-results.json')) {
      const record = JSON.parse($('artifact-content').textContent);
      const suites = ['F2P','SEC','P2P'].map(key => `${key}: ${record.suites[key].passed}/${record.suites[key].expected}`).join(' · ');
      $('artifact-summary').textContent = `Verifier task: ${record.task_id}. Recorded ${artifact.name.startsWith('nop') ? 'nop' : 'oracle'} reward: ${record.rewards.reward} · ${suites} · Collection errors: ${record.collect_errors.length}. Nop starts without the new feature; its missing-module collection errors remain visible in the original record. This is not a new execution.`;
      $('artifact-summary').hidden = false;
    }
  } catch (error) {
    if (request !== artifactRequest) return;
    $('artifact-status').textContent = 'Verification failed: ' + error.message + '. Retry or inspect the original source.';
  }
};
$('download-artifact').onclick = () => { if (verifiedArtifact) download(verifiedArtifact.bytes, verifiedArtifact.name, 'text/plain'); };
$('search').oninput = list;
fetch('catalog.json?v=20261208-v2').then(response => { if (!response.ok) throw Error('HTTP ' + response.status); return response.json(); })
  .then(data => {
    if (!Array.isArray(data.tasks) || data.tasks.length !== 10) throw Error('Unexpected task catalog');
    tasks = data.tasks; list(); $('verify').disabled = false;
    for (const task of tasks) { const option = document.createElement('option'); option.value = task.task_id; option.textContent = task.task_id + ' / ' + task.name; $('proof-task').append(option); }
    $('proof-task').value = 't02a-click'; populateArtifacts();
  }).catch(error => { $('task-list').textContent = 'Could not load the task catalog. Reload or use the source repository.'; $('artifact-status').textContent = 'Catalog unavailable: ' + error.message; });

// Python executes only the verified, archived reference module, never user-supplied Python code.
let pythonReady = false, runtimeInfo = null, pythonFailure = '', worker = null, busy = false, requestID = 0;
const pendingPython = new Map();
function updateRunButtons() {
  $('start').disabled = busy || (document.body.dataset.view==='lab' && $('engine').value==='python' && !pythonReady);
  $('start').textContent = document.body.dataset.view==='lab' ? 'Compare implementations' : 'Generate a task';
  ['render','tests','compare'].forEach(id => $(id).disabled = busy || ($('engine').value === 'python' && !pythonReady));
}
function showEngine() {
  const python = $('engine').value === 'python';
  $('engine-status').textContent = !python ? 'JavaScript demo ready' : pythonReady ? 'Python engine ready' : pythonFailure ? 'Python engine unavailable' : 'Loading Python runtime…';
  $('engine-detail').textContent = !python ? 'Offline demonstration / not the Python implementation.' : pythonReady ? `Python ${runtimeInfo.python} / verified archived reference / CPU WebAssembly` : pythonFailure ? pythonFailure + '. Reload to retry, or choose JavaScript demo.' : 'First load downloads the WebAssembly runtime. Other workspace sections remain usable.';
  updateRunButtons();
}
async function guarded(action) {
  if (busy) return;
  busy = true; updateRunButtons(); $('mode').disabled = true; $('engine').disabled = true;
  try { await action(); }
  catch (error) { setVerdict('Run could not complete.',error.message,'fail'); }
  finally { busy = false; $('mode').disabled = false; $('engine').disabled = false; updateRunButtons(); }
}
function pythonCall(payload) {
  if (!pythonReady) return Promise.reject(Error('Python runtime is not ready.'));
  return new Promise((resolve,reject) => {
    const id=++requestID;
    const timer=setTimeout(()=>{pendingPython.delete(id);reject(Error('Python request timed out. Reload to retry.'));},30000);
    pendingPython.set(id,{resolve,reject,timer}); worker.postMessage({...payload,id});
  });
}
async function evaluate(mode) { return $('engine').value === 'python' ? pythonCall({kind:'checks',mode,cases}) : evaluateJS(mode); }
function failPython(message) {
  pythonReady=false; pythonFailure=message;
  for(const value of pendingPython.values()){clearTimeout(value.timer);value.reject(Error(message));}pendingPython.clear();showEngine();
}
$('engine').onchange=()=>{clearReport();$('copy-result').disabled=true;$('output').textContent='Engine changed. Run template to generate output.';showEngine();};
let pythonStarted=false;
function startPython(){
if(pythonStarted)return;pythonStarted=true;
try {
  worker=new Worker('python-worker.js?v=4');
  worker.onmessage=({data})=>{
    if(data.kind==='ready'){pythonReady=true;runtimeInfo={python:data.python,sha256:data.sha256,runtime:'Pyodide 0.27.7',module:'archived T02 reference A'};showEngine();return;}
    if(data.kind==='failed'){failPython(data.error);return;}
    const request=pendingPython.get(data.id);if(!request)return;clearTimeout(request.timer);pendingPython.delete(data.id);
    data.ok ? request.resolve(data.result) : request.reject(Error(data.error));
  };
  worker.onerror=event=>failPython(event.message||'Runtime download failed');
  setTimeout(()=>{if(!pythonReady&&!pythonFailure){worker.terminate();failPython('Runtime initialization timed out');}},60000);
} catch(error){failPython(error.message);}
}
showEngine();

// Native disclosures keep secondary actions keyboard-accessible without menu-role assumptions.
function closePopoverMenus(restoreFocus=false) {
  for (const menu of document.querySelectorAll('.popover[open]')) {
    const summary=menu.querySelector('summary');
    if (restoreFocus && menu.contains(document.activeElement)) summary.focus();
    menu.open=false;
  }
}
for (const menu of document.querySelectorAll('.popover')) {
  menu.addEventListener('toggle',()=>{if(menu.open) for(const other of document.querySelectorAll('.popover[open]')) if(other!==menu) other.open=false;});
  menu.addEventListener('click',event=>{if(event.target.closest('button')&&!event.target.closest('button').disabled&&menu.open){menu.querySelector('summary').focus();menu.open=false;}});
}
document.addEventListener('click',event=>{for(const menu of document.querySelectorAll('.popover[open]')) if(!menu.contains(event.target)) menu.open=false;});
document.addEventListener('keydown',event=>{if(event.key==='Escape'&&!document.querySelector('dialog[open]')) closePopoverMenus(true);});
window.addEventListener('gauntlet:view',()=>closePopoverMenus());
$('skip-workspace').onclick=event=>{event.preventDefault();$('workspace').focus();};
