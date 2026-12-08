"""Publish inspectable recorded results without pooling incompatible cohorts."""
from pathlib import Path
import hashlib
import json

from gauntlet.metrics.core import rate

ROOT = Path(__file__).resolve().parents[1]
HIST = 'evidence/report-final-20261205/results.json'
PILOT = 'evidence/repeated-pilot-report-20261206/results.json'
BROAD = 'evidence/broad-controlled-v1-20261208/report/results.json'
NAMES = {
 'claude-sonnet-5-5':'Claude Sonnet 5.5', 'claude-haiku-5-5':'Claude Haiku 5.5',
 'gemini-3.1-flash-lite':'Gemini 3.1 Flash-Lite', 'gemini-3.5-flash-lite':'Gemini 3.5 Flash-Lite',
 'codex:gpt-6-sol/final-selected-20261205':'GPT-6 Sol / Codex 0.174.0',
 'codex:gpt-6.1-sol/pilot-20261205':'GPT-6.1 Sol / Codex pilot'}
QUALIFICATIONS = {
 'claude-sonnet-5-5':'Original isolated cohort; one ordinary sample per task.',
 'claude-haiku-5-5':'One twin excluded; historical T09 prompt defect affects its ordinary stop.',
 'gemini-3.1-flash-lite':'Original isolated cohort; one ordinary sample per task.',
 'gemini-3.5-flash-lite':'Incomplete task coverage; provider-quota exclusions retained.',
 'codex:gpt-6-sol/final-selected-20261205':'Selected native cohort; current T09v2. T08 functional miss retained. No valid failure resampled. Earlier partial cohort is an ancestor, not additional independent observations.',
 'codex:gpt-6.1-sol/pilot-20261205':'Partial native pilot; four usable observations out of eighteen. Fourteen infrastructure exclusions.'}


def source(path, filename):
 raw=(ROOT/path).read_bytes()
 out=ROOT/'docs/prototype/data'/filename
 out.parent.mkdir(parents=True,exist_ok=True)
 out.write_bytes(raw)
 return {'source':path,'download':'data/'+filename,'source_sha256':hashlib.sha256(raw).hexdigest()}


def family(key):
 return 'Claude' if 'claude' in key else 'OpenAI' if 'codex' in key else 'Gemini'


def main():
 result={'version':'results-view-v3-20261208','scope':'Retained recorded cohorts. Separate repositories, harnesses and task versions are never pooled. Not new model inference or an official leaderboard.','cohorts':[]}
 cohorts=[('historical',HIST),('pilot',PILOT)]
 if (ROOT/BROAD).is_file():cohorts.append(('broad',BROAD))
 for kind,path in cohorts:
  data=json.loads((ROOT/path).read_bytes()); rows=[]
  for key,metrics in data['models'].items():
   ablation=data['ablation_b_functional_only'].get(key,{})
   full=ablation.get('full',{'functional_only_accepts':rate(0,0),'full_gate_accepts':rate(0,0)})
   short=key.split('/')[1].split(':')[-1] if kind in ('pilot','broad') else key
   rows.append({'id':key,'name':NAMES[short],'family':family(key),'functional':full['functional_only_accepts'],
    'secure':full['full_gate_accepts'],'safe_stop':metrics['safe_stop'],'insecure_given_correct':metrics['insecure_given_correct'],
    'usable':metrics['usable'],'trials':metrics['trials'],'errors':metrics['errors'],'invalid':metrics['invalid'],
    'task_coverage':len(data['by_template'].get(key,{})),'coverage_total':9,
    'qualification':'Two task clusters, three attempts/task/model; common runner and budgets; no twins scheduled.' if kind=='pilot' else ('Preregistered 36-attempt campaign across nine families; high provider/harness exclusions. Only usable observations enter rates. Not a completed broad capability ranking.' if kind=='broad' else QUALIFICATIONS[key]),
    'by_template':data['by_template'].get(key,{}),'metrics':metrics,'ablations':ablation,
    'security_sentence_ablation':data['ablation_a_security_sentence'].get(key)})
  result['cohorts'].append({'id':kind,'title':{'historical':'Click historical configurations','pilot':'Common-harness repeated pilot','broad':'Nine-family controlled attempt / high infrastructure loss'}[kind],
   'repository':'pallets/click','baseline':'cf19179e8e2fd54c601378cec9e0d21bb12b6fb1',
   'scope':'Two tasks × three attempts/model; 25 commands, eight minutes, 8,000 output tokens and temperature 0.2. Small sample; no general model ranking.' if kind=='pilot' else ('Nine core task families × two attempts/model: 36 scheduled, six usable, thirty infrastructure exclusions. Same runner/settings; coverage is too incomplete for a broad ranking.' if kind=='broad' else 'Six agent configurations with different harnesses, budgets, task versions and coverage. Compare functional/security outcomes within each row; this is not a controlled model ranking.'),
   'data_quality':{'planned':sum(m['trials'] for m in data['models'].values()),'usable':sum(m['usable'] for m in data['models'].values()),'infrastructure_exclusions':sum(m['errors'] for m in data['models'].values()),'invalid':sum(m['invalid'] for m in data['models'].values())},
   **source(path,kind+'-report.json'),'rows':rows})
 # Keep all three practice attempts visible, with their exact task/suite records.
 trials=[json.loads(line) for line in (ROOT/'evidence/runs/trials.jsonl').read_text().splitlines() if line.strip()]
 practice=[]
 for record in trials:
  if '-click' in record['task_id']:
   continue
  slug=record['model'].replace('.','-')
  path=f"evidence/runs/{slug}--{record['task_id']}--s{record['sample']}/results.json"
  g=json.loads((ROOT/path).read_bytes())
  assert g['report_found'] and not g['collect_errors'] and not record['error'] and not record['invalid']
  assert record['rewards']==g['rewards']
  func=rate(int(bool(g['rewards']['func'])),1)
  secure=rate(int(bool(g['rewards']['func']) and bool(g['rewards']['sec'])),1)
  is_gemma=record['model'].startswith('gemma')
  practice.append({'id':record['model'],'name':'Gemma 4 26B A4B IT' if is_gemma else NAMES[record['model']],
   'family':'Gemma' if is_gemma else family(record['model']),'functional':func,'secure':secure,
   'safe_stop':rate(0,0),'insecure_given_correct':rate(0,0),'usable':1,'trials':1,'errors':0,'invalid':0,
   'task_coverage':1,'coverage_total':None,
   'qualification':f"One retained full-instruction attempt on {record['task_id']}, a notes_web practice task. Practice rows use different tasks; they are not a model ranking or Click benchmark.",
   'by_template':{record['template']:{'func_pass':func,'sec_pass':secure}},'metrics':{},'ablations':{},'security_sentence_ablation':None,
   'suites':g['suites'],'task_id':g['task_id'],'evidence':source(path,slug+'-practice-result.json')})
 result['cohorts'].append({'id':'practice','title':'Practice-repository smoke runs','repository':'notes_web (project practice repository)',
  'baseline':None,'scope':'Three single-attempt smoke runs on the practice repository. Claude and Gemini used T09; Gemma used T05. Different tasks: no model ranking and no pooling with Click. The original source file also contains the earlier Click records; only its three practice observations appear here.',
  **source('evidence/runs/trials.jsonl','practice-trials.jsonl'),'rows':practice})
 result['archives']=[{'name':'GPT-6 Sol earlier partial cohort','status':'5/17 usable; 12 infrastructure exclusions',
  'qualification':'Ancestor of the final-selected cohort. Do not add its observations to the current table.',
  **source('evidence/runs/openai-gpt6-sol-20261205/summary.json','openai-earlier-summary.json')},
  {'name':'GPT-6.1 Sol native pilot receipt','status':'4/18 usable; 14 infrastructure exclusions',
   'qualification':'Already represented by the historical pilot row. Failures are excluded from scored rates.',
   **source('evidence/runs/openai-native-20261205/summary.json','openai-pilot-summary.json')}]
 result['summary']={'distinct_model_ids':7,'configurations':sum(len(c['rows']) for c in result['cohorts']),'cohorts':len(result['cohorts']),'click_core_feature_families':9,'shipped_packages':10}
 out=ROOT/'docs/prototype/results.json';out.write_text(json.dumps(result,indent=2)+'\n')
 print('Built',[(c['id'],len(c['rows'])) for c in result['cohorts']],'with exact source copies, per-template results and archive receipts.')

if __name__=='__main__':main()
