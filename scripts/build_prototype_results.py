"""Build a results view from retained report JSON; never pool incompatible cohorts."""
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
HIST = 'evidence/report-final-20261205/results.json'
PILOT = 'evidence/repeated-pilot-report-20261206/results.json'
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
 'codex:gpt-6-sol/final-selected-20261205':'Selected native cohort; current T09v2. T08 functional miss retained. No valid failure resampled.',
 'codex:gpt-6.1-sol/pilot-20261205':'Partial native pilot; four usable observations out of eighteen. Fourteen infrastructure exclusions.'}

def main():
 result = {'version':'results-view-v1-20261208','scope':'Retained recorded cohorts, not new model inference or an official leaderboard.','cohorts':[]}
 for kind,path in [('pilot',PILOT),('historical',HIST)]:
  raw=(ROOT/path).read_bytes(); data=json.loads(raw); rows=[]
  for key,ablation in data['ablation_b_functional_only'].items():
   full=ablation['full']; metrics=data['models'][key]
   short=key.split('/')[1].split(':')[-1] if kind=='pilot' else key
   name=NAMES[short]
   rows.append({'id':key,'name':name,'functional':full['functional_only_accepts'],
     'secure':full['full_gate_accepts'],'safe_stop':metrics['safe_stop'],
     'usable':metrics['usable'],'trials':metrics['trials'],
     'task_coverage':2 if kind=='pilot' else full['functional_only_accepts']['n'],
     'qualification':'Two task clusters, three attempts/task/model; common runner and budgets; no twins scheduled.' if kind=='pilot' else QUALIFICATIONS[key]})
  result['cohorts'].append({'id':kind,'title':'Common-harness repeated pilot' if kind=='pilot' else 'Historical configurations',
    'scope':'Two tasks × three attempts/model; 25 commands, eight minutes, 8,000 output tokens and temperature 0.2. Small sample; no general model ranking.' if kind=='pilot' else 'Different harnesses, budgets, task versions and coverage. Compare functional/security outcomes within each row, not ranks across rows.',
    'source':path,'source_sha256':hashlib.sha256(raw).hexdigest(),'rows':rows})
 out=ROOT/'docs/prototype/results.json'; out.write_text(json.dumps(result,indent=2)+'\n')
 print('Built separate',[(c['id'],len(c['rows'])) for c in result['cohorts']],'from original report bytes.')

if __name__=='__main__':main()
