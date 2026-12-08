'use strict';
let evaluationPlan = null;
const modelDefaults = {openai:'gpt-6-sol',gemini:'gemini-3.1-flash-lite',compatible:'your-tool-calling-model-id',claude:'claude-sonnet-5-5'};
function invalidatePlan() {
  evaluationPlan=null;$('plan-copy').disabled=true;$('plan-download').disabled=true;
  $('evaluation-plan').hidden=true;$('plan-status').textContent='Settings changed. Generate a new plan to update the commands.';
}
$('run-provider').onchange=()=>{
  const provider=$('run-provider').value;
  $('endpoint-field').hidden=provider!=='compatible';$('run-endpoint').required=provider==='compatible';
  $('run-model').value=modelDefaults[provider];invalidatePlan();
};
for(const id of ['run-model','run-endpoint','run-task','run-samples','run-label'])$(id).addEventListener('input',invalidatePlan);
function shellQuote(value) {return "'"+String(value).replaceAll("'","'\\''")+"'";}
$('evaluation-form').onsubmit=event=>{
  event.preventDefault();invalidatePlan();
  const provider=$('run-provider').value,model=$('run-model').value.trim(),label=$('run-label').value.trim(),samples=Number($('run-samples').value),task=$('run-task').value;
  if(!/^[A-Za-z0-9_.:/-]{1,120}$/.test(model)||model.startsWith('-')){$('plan-status').textContent='Use a model ID containing letters, numbers, dots, underscores, slashes, colons or hyphens; it must not start with a hyphen.';return;}
  if(!/^[A-Za-z0-9_-]{1,64}$/.test(label)||!Number.isInteger(samples)||samples<1||samples>10){$('plan-status').textContent='Use a cohort label with letters, numbers, underscores or hyphens and 1–10 attempts.';return;}
  let endpoint;
  if(provider==='compatible') {
    try {endpoint=new URL($('run-endpoint').value);if(!['http:','https:'].includes(endpoint.protocol)||endpoint.username||endpoint.password||endpoint.search||endpoint.hash)throw Error('invalid');}
    catch {$('plan-status').textContent='Enter an HTTP(S) base URL without credentials, a query or a fragment.';return;}
  }
  const out=`evidence/user-${label}/trials.jsonl`;
  const lines=['#!/usr/bin/env sh','set -eu','# Run inside a cloned Gauntlet-SEC checkout. Review TECHNICAL.md first.','make setup','make click',''];
  if(provider!=='claude') {
    lines.push(`export GAUNTLET_AGENT_PROVIDER=${shellQuote(provider)}`);
    if(endpoint)lines.push(`export GAUNTLET_AGENT_BASE_URL=${shellQuote(endpoint.href.replace(/\/$/,''))}`);
    lines.push(`# Configure ${provider==='gemini'?'GEMINI_API_KEY':'OPENAI_API_KEY'} locally; never put it in a public file.`,`# The API model must support Chat Completions tool calling. Availability is account-dependent.`);
  }else lines.push('# Install and authenticate Claude Code locally for the Harbor claude-code agent.');
  const args=['.venv/bin/gauntlet run','--tasks tasks_out/selection-v7',`--backend ${provider==='claude'?'harbor':'api'}`,provider==='claude'?'--agent claude-code':'',`--models ${shellQuote(model)}`,'--kinds full',`--samples ${samples}`,task==='all'?'':`--task ${shellQuote(task)}`,provider==='claude'?'':'--max-commands 25',provider==='claude'?'':'--max-minutes 8','--concurrency 1',`--run-label ${shellQuote(label)}`,`--out-trials ${shellQuote(out)}`,'--dry-run'].filter(Boolean);
  lines.push('', '# Plan only: this command does not execute model inference.',args.join(' \\\n  '),'','# To execute, deliberately remove --dry-run after reviewing the plan.','# Use a NEW cohort label for another run; preserve previous observations.','# After actual trials, generate a separate report:',`# .venv/bin/gauntlet report --trials ${shellQuote(out)} --out ${shellQuote(`evidence/user-${label}/report`)}`);
  evaluationPlan=lines.join('\n')+'\n';$('evaluation-plan').textContent=evaluationPlan;$('evaluation-plan').hidden=false;
  $('plan-copy').disabled=false;$('plan-download').disabled=false;
  $('plan-status').textContent=`Dry-run plan ready: ${samples} attempt${samples===1?'':'s'} per selected package. Review the commands locally. No model has run in this website.`;
};
$('plan-download').onclick=()=>{if(evaluationPlan)download(evaluationPlan,'gauntlet-evaluation-plan.sh','text/x-shellscript');};
$('plan-copy').onclick=async()=>{
  if(!evaluationPlan)return;
  try {await navigator.clipboard.writeText(evaluationPlan);$('plan-status').textContent='Plan copied. It remains a local dry run until you deliberately remove --dry-run.';}
  catch {$('plan-status').textContent='Clipboard unavailable. Download the plan or select its text to copy.';}
};
for(const button of document.querySelectorAll('[data-jump]'))button.onclick=()=>{tab(button.dataset.jump);$('workspace-title').scrollIntoView({block:'start'});};
for(const button of document.querySelectorAll('[data-copy]'))button.onclick=async()=>{
  try {await navigator.clipboard.writeText($(button.dataset.copy).textContent);$('guide-status').textContent='Commands copied.';}
  catch {$('guide-status').textContent='Clipboard unavailable. Select the command text to copy manually.';}
};
