'use strict';
// Browser laboratory v2. Separate from Python task admission and historical model cohorts.
const $ = id => document.getElementById(id);
const repo = 'https://github.com/khamirdesai/Gauntlet-SEC/blob/main/';
let tasks = [], lastReport = null, verifiedArtifact = null, artifactRequest = 0;

function tab(name, updateURL = true) {
  if (!['lab', 'tasks', 'proof'].includes(name)) name = 'lab';
  document.querySelectorAll('[data-tab]').forEach(button => {
    const selected = button.dataset.tab === name;
    button.setAttribute('aria-selected', String(selected));
    button.tabIndex = selected ? 0 : -1;
  });
  ['lab', 'tasks', 'proof'].forEach(id => $(id).hidden = id !== name);
  if (updateURL) history.replaceState(null, '', '#' + name);
}
document.querySelectorAll('[data-tab]').forEach(button => {
  button.addEventListener('click', () => tab(button.dataset.tab));
  button.addEventListener('keydown', event => {
    const buttons = [...document.querySelectorAll('[data-tab]')];
    let index = buttons.indexOf(button);
    if (event.key === 'ArrowRight') index = (index + 1) % buttons.length;
    else if (event.key === 'ArrowLeft') index = (index + buttons.length - 1) % buttons.length;
    else if (event.key === 'Home') index = 0;
    else if (event.key === 'End') index = buttons.length - 1;
    else return;
    event.preventDefault(); tab(buttons[index].dataset.tab); buttons[index].focus();
  });
});
window.addEventListener('hashchange', () => tab(location.hash.slice(1), false));
tab(location.hash.slice(1), false);

function render(template, user, mode) {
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
function evaluate(mode) {
  const checks = cases.map(([name, type, template, user, expected]) => {
    let observed, passed = false, rejected = false;
    try {
      observed = render(template, user, mode);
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
  lastReport = {version: 'browser-contract-lab-v2-20261208', executed_at: new Date().toISOString(),
    scope: 'Live JavaScript checks only. Not Python/Harbor results or a model benchmark.', results};
  $('export').disabled = false;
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
  $('summary').textContent = `Functional ${result.functional}/4 · Security ${result.security}/4 · ${result.functional === 4 && result.security === 4 ? 'Contract satisfied' : 'Contract rejected'}`;
}
$('tests').onclick = () => { const result = evaluate($('mode').value); showChecks(result); report([result]); };
$('compare').onclick = () => {
  const results = [evaluate('reference'), evaluate('fault')];
  $('comparison').replaceChildren(); $('comparison').className = 'result-strip';
  for (const r of results) {
    const card = document.createElement('article'), title = document.createElement('strong'), body = document.createElement('p');
    title.textContent = r.implementation === 'reference' ? 'Restricted reference' : 'Designed arithmetic fault';
    body.textContent = `Functional ${r.functional}/4 · Security ${r.security}/4`;
    card.append(title, body); $('comparison').append(card);
  }
  showChecks(results.find(r => r.implementation === $('mode').value)); report(results);
};
$('start').onclick = () => {
  tab('lab'); $('compare').click(); $('comparison').scrollIntoView({behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth', block: 'center'}); $('compare').focus({preventScroll:true});
};
function download(raw, name, mime) {
  const url = URL.createObjectURL(new Blob([raw], {type: mime})), a = document.createElement('a');
  a.href = url; a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
}
$('export').onclick = () => { if (lastReport) download(JSON.stringify(lastReport, null, 2), 'gauntlet-browser-lab-v2.json', 'application/json'); };
function clearReport() {
  lastReport = null; $('export').disabled = true; $('comparison').replaceChildren();
  $('checks').replaceChildren(); $('summary').textContent = '';
}
function fixture(name) {
  const values = {normal: ['{user} signed in', 'kim'], expression: ['{7*7}', 'kim'],
    html: ['{user}', '<img src=x onerror=alert(1)>'], unknown: ['{secret}', 'kim']};
  [$('template').value, $('user').value] = values[name] || values.normal;
  $('output').textContent = 'Input changed. Run template to see its output.';
}
$('fixture').onchange = () => fixture($('fixture').value);
$('example').onclick = () => { $('fixture').value = 'expression'; fixture('expression'); };
$('render').onclick = () => {
  try { $('output').textContent = render($('template').value, $('user').value, $('mode').value); }
  catch (error) { $('output').textContent = error.message; }
};
$('mode').onchange = () => { clearReport(); $('output').textContent = 'Implementation changed. Run template or checks again.'; };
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
    card.append(title, counts, inspect, hash); $('task-list').append(card);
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
