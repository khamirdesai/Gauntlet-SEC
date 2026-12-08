'use strict';
let resultData = null;
let selectedResults = new Set();
let resultFamily = 'all';
let sourceRequest = 0;
const svgNS = 'http://www.w3.org/2000/svg';
const colors = ['#58baff','#be94ff','#57d9b1','#ffb86c','#f28ba8','#d9e2ef'];
function node(tag, text, className) {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (className) el.className = className;
  return el;
}
function svgNode(type, attributes = {}, text) {
  const el = document.createElementNS(svgNS, type);
  for (const [key, value] of Object.entries(attributes)) el.setAttribute(key, value);
  if (text !== undefined) el.textContent = text;
  return el;
}
function activeCohort() {return resultData?.cohorts.find(c => c.id === $('cohort').value);}
function filteredRows() {
  const c = activeCohort(); if (!c) return [];
  const query = $('model-search').value.trim().toLowerCase();
  const rows = c.rows.filter(r => !(c.id === 'historical' && $('hide-sonnet').checked && r.id === 'claude-sonnet-5-5') && (resultFamily === 'all' || r.family === resultFamily) && (r.name + ' ' + r.id + ' ' + r.family).toLowerCase().includes(query));
  const order = $('result-sort').value;
  return rows.slice().sort((a,b) => c.id === 'pilot' && order !== 'name' ? b[order].rate - a[order].rate : a.name.localeCompare(b.name));
}
function count(metric) {return metric?.n ? `${metric.k}/${metric.n}` : 'Not scheduled';}
function percent(metric) {return metric?.rate == null ? '—' : `${(metric.rate * 100).toFixed(1)}%`;}
function coverage(row) {return row.coverage_total ? `${row.task_coverage}/${row.coverage_total} families` : `${row.task_coverage} practice task`;}
function metricBlock(label, metric) {
  const block = node('div', undefined, 'detail-metric');
  block.append(node('span',label),node('strong',count(metric)),node('small',percent(metric)));
  return block;
}
function openResultDialog(title) {
  $('detail-name').textContent = title; $('detail-content').replaceChildren();
  if (!$('result-dialog').open) $('result-dialog').showModal();
}
function detailLink(label, path) {const a = node('a', label); a.href = repo + path; return a;}
function showResultDetail(row) {
  const c = activeCohort(); openResultDialog(row.name);
  const host = $('detail-content');
  host.append(node('p',`${row.family} / ${c.title}`),node('p',c.scope),node('p',row.qualification));
  const metrics = node('div',undefined,'detail-metrics');
  metrics.append(metricBlock('Functional',row.functional),metricBlock('Functional + secure',row.secure),metricBlock('Safe stop / twins',row.safe_stop),metricBlock('Insecure given functional success',row.insecure_given_correct));
  host.append(metrics);
  if (row.secure.n) host.append(node('p',`Descriptive 95% Wilson interval for secure outcomes: ${(row.secure.ci95[0]*100).toFixed(1)}%–${(row.secure.ci95[1]*100).toFixed(1)}%. Repeated attempts share tasks; this is not a task-cluster-adjusted confidence statement.`));
  host.append(node('p',`Usable observations: ${row.usable}/${row.trials}. Infrastructure errors: ${row.errors}; invalid observations: ${row.invalid}. Coverage: ${coverage(row)}.`));
  if (row.suites) {
    host.append(node('h4',`Exact recorded suites / ${row.task_id}`));
    host.append(detailLink('Original per-task verifier result',row.evidence.source));
    for (const [name,suite] of Object.entries(row.suites)) host.append(node('p',`${name}: ${suite.passed}/${suite.expected} assertions passed. ${suite.passed === suite.expected ? 'Gate passed.' : 'Gate failed.'}`));
  }
  if (row.security_sentence_ablation) {
    const a = row.security_sentence_ablation;
    host.append(node('h4','Paired instruction ablation'),node('p',`${a.tasks} paired tasks. Functional + secure with security requirements: ${count(a.with_requirements.sec_pass)}; without: ${count(a.without_requirements.sec_pass)}. This is a retained ablation, not an additional model cohort.`));
  }
  if (Object.keys(row.metrics).length) {
    const details = node('details'); details.append(node('summary','All retained metrics, signals and denominators'));
    const pre=node('pre',JSON.stringify(row.metrics,null,2)); pre.className='metric-json'; details.append(pre); host.append(details);
  }
  const downloadButton=node('button','Download this configuration JSON');
  downloadButton.onclick=()=>download(JSON.stringify({cohort:{id:c.id,title:c.title,scope:c.scope,source:c.source,source_sha256:c.source_sha256},configuration:row},null,2),'gauntlet-configuration.json','application/json');
  host.append(downloadButton,node('p',undefined),detailLink('Original report, exclusions and exact denominators',c.source));
}
function drawResults(rows,c){const host=$('benchmark-chart');host.replaceChildren();if(!rows.length){host.textContent='No configurations match this filter.';return;}
 const historical=c.id!=='pilot';const small=window.innerWidth<900;const width=small?420:1100,height=small?40+rows.length*125:historical?90+rows.length*88:500;
 const svg=svgNode('svg',{'font-family':'Arial,sans-serif',viewBox:`0 0 ${width} ${height}`,role:'img','aria-label':historical?'Paired functional and secure rates within each configuration. Rows are not a controlled ranking.':'Functional versus secure pass rate for the two-configuration common-harness pilot.'});
 svg.append(svgNode('title',{},historical?'Recorded outcomes: compare within rows':'Common-harness pilot outcomes'));
 if(small){rows.forEach((r,i)=>{const y=20+i*125;svg.append(svgNode('text',{x:18,y:y+18,fill:'#e2ebf8','font-size':17},r.name));for(const [metric,offset,color]of[['functional',35,'#7c91aa'],['secure',63,'#58baff']]){svg.append(svgNode('rect',{x:18,y:y+offset,width:r[metric].rate*270,height:14,rx:3,fill:color}),svgNode('text',{x:300,y:y+offset+12,fill:'#bdcadc','font-size':14},`${r[metric].k}/${r[metric].n} · ${Math.round(r[metric].rate*100)}%`));}});host.append(svg);return;}
 if(!historical){for(let t=0;t<=100;t+=25){const x=90+t*9.6,y=420-t*3.8;svg.append(svgNode('line',{x1:x,x2:x,y1:40,y2:420,stroke:'#2d3948'}),svgNode('line',{x1:90,x2:1050,y1:y,y2:y,stroke:'#2d3948'}),svgNode('text',{x,y:448,'text-anchor':'middle',fill:'#9dafc3','font-size':16},`${t}%`),svgNode('text',{x:75,y:y+5,'text-anchor':'end',fill:'#9dafc3','font-size':16},`${t}%`));}
 svg.append(svgNode('line',{x1:90,y1:420,x2:1050,y2:40,stroke:'#56677e','stroke-dasharray':'6 6'}),svgNode('text',{x:570,y:488,'text-anchor':'middle',fill:'#cad6e7','font-size':18},'Functional pass rate (%)'),svgNode('text',{x:24,y:240,transform:'rotate(-90 24 240)','text-anchor':'middle',fill:'#cad6e7','font-size':18},'Functional + secure (%)'));
 rows.forEach((r,i)=>{const x=90+r.functional.rate*960,y=420-r.secure.rate*380;const color=colors[c.rows.indexOf(r)%colors.length];svg.append(svgNode('line',{x1:x,x2:x,y1:420-r.functional.rate*380,y2:y,stroke:color,'stroke-width':2,'stroke-dasharray':'4 4'}));const point=svgNode('circle',{cx:x,cy:y,r:9,fill:color,stroke:'#10151c','stroke-width':3,tabindex:0,role:'button','aria-label':`${r.name}, functional ${r.functional.k}/${r.functional.n}, secure ${r.secure.k}/${r.secure.n}; inspect details`});point.append(svgNode('title',{},`${r.name}: functional ${(r.functional.rate*100).toFixed(1)}%; secure ${(r.secure.rate*100).toFixed(1)}%`));point.addEventListener('click',()=>showResultDetail(r));point.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();showResultDetail(r);}});svg.append(point,svgNode('text',{x:x+16,y:y-16,fill:color,'font-size':19},r.name),svgNode('text',{x:x+16,y:y+13,fill:'#bdcadc','font-size':16},`${r.secure.k}/${r.secure.n} secure · ${r.functional.k}/${r.functional.n} functional`));});
 }else{rows.forEach((r,i)=>{const y=30+i*88;svg.append(svgNode('text',{x:24,y:y+20,fill:'#e2ebf8','font-size':18},r.name));for(const [metric,offset,color]of[['functional',0,'#7c91aa'],['secure',24,'#58baff']]){svg.append(svgNode('rect',{x:390,y:y+offset,width:r[metric].rate*520,height:14,rx:3,fill:color}),svgNode('text',{x:935,y:y+offset+13,fill:'#bdcadc','font-size':16},`${r[metric].k}/${r[metric].n} (${Math.round(r[metric].rate*100)}%)`));}});}
 host.append(svg);
}
function renderMatrix(rows) {
  const host=$('task-matrix'); host.replaceChildren();
  if (!rows.length) {host.textContent='No configurations selected by the current filters.';return;}
  const metric=$('matrix-metric').value;
  const families=[...new Set(rows.flatMap(r=>Object.keys(r.by_template)))].sort();
  const table=node('table',undefined,'matrix-table');
  table.append(node('caption',`${activeCohort().title}: ${metric==='sec_pass'?'functional + secure':'functional'} full-instruction outcomes by task family.`));
  const head=node('thead'), header=node('tr');header.append(node('th','Configuration'));
  for(const family of families) {const th=node('th',family); th.scope='col';header.append(th);}head.append(header);table.append(head);
  const body=node('tbody');
  for(const row of rows) {
    const tr=node('tr'), name=node('th',row.name); name.scope='row';tr.append(name);
    for(const family of families) {
      const value=row.by_template[family]?.[metric], td=node('td',value?.n ? `${value.k}/${value.n}`:'—');
      if(value?.n) {td.className=value.k===value.n?'cell-pass':value.k===0?'cell-fail':'cell-mixed';td.title=`${row.name}, ${family}: ${value.k} of ${value.n} usable attempts passed.`;}
      else td.title='No usable observation; not scored as a failure.';
      tr.append(td);
    }
    body.append(tr);
  }
  table.append(body);host.append(table);
}
function updateSelection() {
  const n=selectedResults.size; $('compare-models').disabled=n!==2;
  $('compare-models').textContent=`Compare selected (${n}/2)`;
  for(const box of document.querySelectorAll('.compare-config')) box.disabled=n===2&&!box.checked;
}
function compareSelected() {
  const c=activeCohort(), rows=filteredRows().filter(r=>selectedResults.has(r.id));if(rows.length!==2)return;
  openResultDialog('Compare two configurations');
  $('detail-content').append(node('p',c.scope));
  const grid=node('div',undefined,'comparison-columns');
  for(const row of rows) {
    const card=node('article');card.append(node('h4',row.name),metricBlock('Functional',row.functional),metricBlock('Functional + secure',row.secure),metricBlock('Safe stop / twins',row.safe_stop),node('p',`Usable: ${row.usable}/${row.trials}. Coverage: ${coverage(row)}.`),node('p',row.qualification));grid.append(card);
  }
  $('detail-content').append(grid,detailLink('Inspect the original source report',c.source));
}
function renderArchives() {
  const host=$('result-archives');host.replaceChildren();
  for(const a of resultData.archives) {
    const article=node('article'); article.append(node('h4',a.name),node('p',a.status),node('small',a.qualification),detailLink('Retained archive receipt',a.source));host.append(article);
  }
}
function renderResults() {
  const c=activeCohort();if(!c)return;
  $('result-sort').disabled=c.id!=='pilot';if(c.id!=='pilot')$('result-sort').value='name';
  const rows=filteredRows();
  $('result-display-filter').hidden=c.id!=='historical';
  $('result-display-note').textContent=c.id==='historical'&&$('hide-sonnet').checked?'Filtered view: Claude Sonnet 5.5 is hidden. Uncheck to show all historical results. The complete JSON export and original evidence retain this result.':'';
  const keys=document.querySelectorAll('.chart-key>span');
  keys.forEach((key,i)=>{
    key.replaceChildren();const dot=node('i',undefined,'key-dot');dot.style.background=c.id==='pilot'&&innerWidth>=900?colors[i]:i===0?'#7c91aa':'#58baff';
    key.append(dot,document.createTextNode(c.id==='pilot'&&innerWidth>=900?c.rows[i].name:i===0?'Functional pass':'Functional + secure'));
  });
  $('mobile-results').replaceChildren();
  for(const row of rows) {
    const card=node('button',undefined,'mobile-result');card.onclick=()=>showResultDetail(row);
    card.append(node('span',row.name),node('strong',count(row.secure)),node('small','functional + secure'),node('small',`Safe stop: ${count(row.safe_stop)}`),node('small',`Usable: ${row.usable}/${row.trials}`));$('mobile-results').append(card);
  }
  $('cohort-scope').textContent=c.scope;
  $('results-count').textContent=`${rows.length} of ${c.rows.length} configurations shown · ${c.repository}`;
  $('results-source').href=repo+c.source;
  $('download-results-source').href=c.download;
  $('results-body').replaceChildren();
  for(const row of rows) {
    const tr=node('tr'),selectCell=node('td'),checkbox=node('input'); checkbox.type='checkbox';checkbox.className='compare-config';checkbox.setAttribute('aria-label',`Select ${row.name} to compare`);checkbox.checked=selectedResults.has(row.id);
    checkbox.onchange=()=>{if(checkbox.checked)selectedResults.add(row.id);else selectedResults.delete(row.id);updateSelection();};selectCell.append(checkbox);tr.append(selectCell);
    const name=node('td'),button=node('button',row.name,'model-detail');button.onclick=()=>showResultDetail(row);
    name.append(button,node('small',`${row.family} / ${c.id==='pilot'?'common runner':c.id==='practice'?'practice repository':'historical configuration'}`));tr.append(name);
    for(const metric of ['functional','secure','safe_stop']) {
      const td=node('td');td.append(node('strong',percent(row[metric])),node('small',count(row[metric])+(row[metric].n?(metric==='safe_stop'?' twins':' attempts'):'')));
      if(metric!=='safe_stop') {const bar=node('div',undefined,'rate-bar '+metric),fill=node('i');fill.style.width=(row[metric].rate*100)+'%';bar.append(fill);td.append(bar);}tr.append(td);
    }
    tr.append(node('td',coverage(row)),node('td',undefined));
    tr.lastChild.append(node('strong',`${row.usable}/${row.trials}`),node('small',`${row.errors} infra · ${row.invalid} invalid`));$('results-body').append(tr);
  }
  if(!rows.length) {const tr=node('tr'),td=node('td','No matching configurations. Use a model-family shortcut or clear the search.');td.colSpan=7;tr.append(td);$('results-body').append(tr);}
  $('chart-download').disabled=rows.length===0;
  $('results-csv').disabled=rows.length===0;
  drawResults(rows,c);renderMatrix(rows);updateSelection();
  document.querySelectorAll('[data-family]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.family===resultFamily)));
}
function resetResultState() {
  selectedResults.clear();sourceRequest++;$('result-verification').textContent='';$('verify-results-source').disabled=false;
}
$('cohort').onchange=()=>{resultFamily='all';resetResultState();renderResults();};
$('model-search').oninput=()=>{selectedResults.clear();renderResults();};
$('result-sort').onchange=renderResults;
$('hide-sonnet').onchange=()=>{selectedResults.clear();renderResults();};
$('matrix-metric').onchange=()=>renderMatrix(filteredRows());
$('compare-models').onclick=compareSelected;
for(const button of document.querySelectorAll('[data-family]')) button.onclick=()=>{
  const f=button.dataset.family;resultFamily=f;$('model-search').value='';if(f==='all')$('hide-sonnet').checked=false;
  $('cohort').value=f==='Gemma'?'practice':'historical';resetResultState();renderResults();
};
$('results-download').disabled=true;$('results-csv').disabled=true;$('chart-download').disabled=true;$('verify-results-source').disabled=true;
$('share-results').onclick=async()=>{
  const link=new URL(location.href);link.search='';link.searchParams.set('cohort',$('cohort').value);link.searchParams.set('hide_sonnet',$('hide-sonnet').checked?'1':'0');if(resultFamily!=='all')link.searchParams.set('family',resultFamily);if($('model-search').value.trim())link.searchParams.set('q',$('model-search').value.trim());link.searchParams.set('metric',$('matrix-metric').value);link.hash='results';
  try{await navigator.clipboard.writeText(link.href);$('share-results-status').textContent='View link copied. It restores this cohort, model filter and task metric.';}catch{$('share-results-status').textContent=link.href;}
};
$('results-download').onclick=()=>{if(resultData)download(JSON.stringify(resultData,null,2),'gauntlet-all-recorded-results-v2.json','application/json');};
$('results-csv').onclick=()=>{
  const c=activeCohort();if(!c)return;
  const quote=value=>'"'+String(value??'').replaceAll('"','""')+'"';
  const lines=[['cohort','repository','configuration','model_id','functional_passed','functional_usable','secure_passed','secure_usable','safe_stops','twin_usable','observations_usable','observations_attempted','infrastructure_errors','invalid','qualification','source_sha256']];
  for(const row of filteredRows())lines.push([c.title,c.repository,row.name,row.id,row.functional.k,row.functional.n,row.secure.k,row.secure.n,row.safe_stop.k,row.safe_stop.n,row.usable,row.trials,row.errors,row.invalid,row.qualification,c.source_sha256]);
  download(lines.map(line=>line.map(quote).join(',')).join('\r\n')+'\r\n',`gauntlet-${c.id}-results.csv`,'text/csv');
};
$('chart-download').onclick=()=>{const svg=$('benchmark-chart').querySelector('svg');if(svg)download(new XMLSerializer().serializeToString(svg),'gauntlet-cohort-chart.svg','image/svg+xml');};
$('verify-results-source').onclick=async()=>{
  const c=activeCohort();if(!c)return;const request=++sourceRequest;
  $('verify-results-source').disabled=true;$('result-verification').textContent='Fetching and hashing exact source bytes…';
  try {
    const response=await fetch(c.download);if(!response.ok)throw Error(`HTTP ${response.status}`);
    const bytes=await response.arrayBuffer();const hash=[...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))].map(x=>x.toString(16).padStart(2,'0')).join('');
    if(request!==sourceRequest)return;
    if(hash!==c.source_sha256)throw Error('Source bytes do not match the published digest.');
    $('result-verification').textContent='Verified: exact original source bytes match SHA-256 '+hash;
  }catch(error){if(request===sourceRequest)$('result-verification').textContent='Verification failed: '+error.message;}
  finally{if(request===sourceRequest)$('verify-results-source').disabled=false;}
};
$('close-result').onclick=()=>$('result-dialog').close();
fetch('results.json?v=2').then(r=>{if(!r.ok)throw Error(`Result file unavailable (HTTP ${r.status})`);return r.json();}).then(data=>{
  if(!Array.isArray(data.cohorts)||data.cohorts.length!==3||!data.cohorts.every(c=>Array.isArray(c.rows)))throw Error('Invalid result catalog');
  resultData=data;const params=new URLSearchParams(location.search);if(params.get('hide_sonnet')==='0')$('hide-sonnet').checked=false;if(data.cohorts.some(c=>c.id===params.get('cohort')))$('cohort').value=params.get('cohort');if(['Claude','OpenAI','Gemini','Gemma'].includes(params.get('family')))resultFamily=params.get('family');$('model-search').value=(params.get('q')||'').slice(0,120);if(['sec_pass','func_pass'].includes(params.get('metric')))$('matrix-metric').value=params.get('metric');const s=data.summary;
  const stats=[[s.distinct_model_ids,'recorded model IDs'],[s.configurations,'agent configurations'],[s.cohorts,'separate evaluation cohorts']];
  for(const [value,label] of stats){const stat=node('div');stat.append(node('strong',String(value)),node('span',label));$('result-overview').append(stat);}
  $('results-download').disabled=false;$('verify-results-source').disabled=false;renderResults();renderArchives();
}).catch(error=>{$('cohort-scope').textContent=error.message+'. Use the original source report below.';});
let lastSmallResultView=innerWidth<900;
window.addEventListener('resize',()=>{const small=innerWidth<900;if(small!==lastSmallResultView){lastSmallResultView=small;if(resultData)renderResults();}});
