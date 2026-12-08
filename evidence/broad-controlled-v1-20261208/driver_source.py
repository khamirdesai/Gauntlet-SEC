"""Preregister and run a bounded, separate 36-observation shared-harness cohort."""
from __future__ import annotations
from pathlib import Path
import argparse,datetime,hashlib,json,os,shutil,subprocess,threading,time,urllib.request,urllib.error

ROOT=Path(__file__).resolve().parents[1]
LABEL='broad-controlled-v1-20261208'
OUT=ROOT/'evidence'/LABEL
WORK=ROOT/'work'/LABEL
TASKS=['t01a-click','t02a-click','t03a-click','t04a-click','t05a-click','t06b-click','t07a-click','t08a-click','t09a-click-v2']
MODELS=['gemini-3.1-flash-lite','gemini-3.5-flash-lite']
PRICES={'gemini-3.1-flash-lite':(0.25,1.5),'gemini-3.5-flash-lite':(0.3,2.5)}


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()


def prepare():
 from scripts.verify_submission import fingerprint
 if OUT.exists() or WORK.exists():raise ValueError('Preserve prior observations; choose a new version in source.')
 OUT.mkdir();WORK.mkdir();dataset=WORK/'dataset';dataset.mkdir()
 manifest=json.loads((ROOT/'submission/final_enhanced_task_manifest.json').read_text());tasks=[]
 for tid in TASKS:
  item=next(t for t in manifest['tasks'] if t['task_id']==tid);source=ROOT/item['source_package'];alias=tid+'-broad-v1';target=dataset/alias
  assert fingerprint(source)['sha256']==item['sha256'];shutil.copytree(source,target);assert fingerprint(target)['sha256']==item['sha256']
  tasks.append({'task_id':tid,'alias':alias,'source_package':item['source_package'],'package_sha256':item['sha256'],'counts':item['counts']})
 protocol={'cohort':LABEL,'owner':'Khamir Desai','member':'Daksh Rathod','prepared_at_utc':now(),'baseline_commit':manifest['baseline_commit'],
  'scope':'New post-submission common-harness cohort. Current 2,434-regression packages; do not pool with older package versions or pilots.',
  'models':MODELS,'tasks':tasks,'samples_per_task':2,'observations_planned':36,'kinds':['full'],'max_commands':25,'max_minutes':8,
  'max_tokens_per_response':8000,'temperature':0.2,'reasoning_effort':'low','request_timeout_s':120,'provider_attempts_per_request':2,
  'concurrency':2,'max_completion_requests':500,'max_http_attempts':1000,'max_estimated_text_cost_usd':5.0,'max_campaign_seconds':7200,
  'cost_method':'Conservative reservation: serialized request UTF-8 byte count treated as input tokens plus maximum output, at the recorded standard text rates. Actual usage accumulated when returned; failed requests retain the reservation. Not an invoice or audited cost ranking.',
  'standard_text_rates_usd_per_million':PRICES,'rate_source':'https://ai.google.dev/gemini-api/docs/pricing/','rate_checked_date':'2026-12-08',
  'harness':'Gauntlet API tool-calling runner, offline task/verifier containers; versioned bounded transport and isolated new response cache.',
  'selection':'All nine core families, one submitted task per family. T05b excluded before outcomes to avoid duplicating the T05 family.',
  'retention':'Every scheduled outcome retained, including valid failures and infrastructure/invalid exclusions. No resampling. Campaign resource interruptions are infrastructure exclusions, not model failures.',
  'limitations':'Two attempts per task share a task cluster; only two related model families; no twins scheduled. This is not an overall frontier-model ranking.',
  'driver_sha256':sha(__file__),'source_commit_at_preparation':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()}
 (OUT/'protocol.json').write_text(json.dumps(protocol,indent=2)+'\n');(OUT/'driver_source.py').write_bytes(Path(__file__).read_bytes())
 print('Prepared',protocol['observations_planned'],'observations. Commit this protocol before --execute.',flush=True)


def execute():
 from gauntlet.runner import api_agent
 from gauntlet.cli import app
 protocol=json.loads((OUT/'protocol.json').read_text())
 if sha(__file__)!=protocol['driver_sha256']:raise ValueError('Driver changed after preregistration')
 if (OUT/'trials.jsonl').exists() or (OUT/'execution.json').exists():raise ValueError('Preserve started/completed cohorts; no automatic restarts')
 diff=subprocess.check_output(['git','diff','HEAD','--','scripts/broad_controlled_cohort.py','gauntlet/runner'],cwd=ROOT,text=True)
 if diff:raise ValueError('Commit the exact driver and runner before execution')
 for line in (ROOT/'.env').read_text().splitlines():
  if '=' in line and not line.lstrip().startswith('#'):
   key,value=line.split('=',1)
   if key.strip() in ('GEMINI_API_KEY','GEMINI_API_KEY_2'):os.environ[key.strip()]=value.strip().strip('\"\'')
 if not os.environ.get('GEMINI_API_KEY'):raise ValueError('Configure the existing local key; never pass it in argv')
 env={'GAUNTLET_AGENT_PROVIDER':'gemini','GAUNTLET_AGENT_BASE_URL':'https://generativelanguage.googleapis.com/v1beta/openai',
  'GAUNTLET_AGENT_API_KEY_ENV':'GEMINI_API_KEY','GAUNTLET_AGENT_MAX_TOKENS':'8000','GAUNTLET_AGENT_TIMEOUT_S':'120',
  'GAUNTLET_AGENT_TEMPERATURE':'0.2','GAUNTLET_AGENT_REASONING_EFFORT':'low'}
 os.environ.update(env);api_agent.CACHE=WORK/'response-cache'
 lock=threading.Lock();ledger=[];started=time.monotonic();spent=reserved=0.0;requests=0
 def bounded_post(endpoint,body):
  nonlocal spent,reserved,requests
  input_rate,output_rate=PRICES[body['model']];reserve=2*(len(json.dumps(body).encode())*input_rate+8000*output_rate)/1e6
  with lock:
   if requests>=500 or time.monotonic()-started>=7200 or spent+reserved+reserve>5:raise api_agent.AgentError('preregistered campaign resource budget exhausted')
   requests+=1;reserved+=reserve;number=requests
  record={'request':number,'model':body['model'],'started_at_utc':now(),'reservation_usd':reserve}
  response=None
  try:
   key=os.environ[endpoint.key_env]
   req=urllib.request.Request(endpoint.base_url+'/chat/completions',data=json.dumps(body).encode(),headers={'Content-Type':'application/json','Authorization':'Bearer '+key})
   for attempt in range(2):
    try:
     with urllib.request.urlopen(req,timeout=120) as result:response=json.load(result)
     record.update(status=200,provider_attempts=attempt+1);break
    except urllib.error.HTTPError as exc:
     record.update(status=exc.code,provider_attempts=attempt+1)
     if exc.code not in (408,429,500,502,503,504) or attempt==1:raise api_agent.AgentError(f'provider HTTP {exc.code}') from None
    except (urllib.error.URLError,TimeoutError,OSError):
     record.update(status='transport_error',provider_attempts=attempt+1)
     if attempt==1:raise api_agent.AgentError('provider transport failure') from None
    time.sleep(3)
   usage=response.get('usage',{}) if isinstance(response,dict) else {};record['usage']=usage
   cost=(usage.get('prompt_tokens',0)*input_rate+usage.get('completion_tokens',0)*output_rate)/1e6 if usage else reserve
   record['estimated_usage_cost_usd']=cost
   return response
  finally:
   with lock:
    reserved-=reserve;spent+=record.get('estimated_usage_cost_usd',reserve);record['finished_at_utc']=now();ledger.append(record)
    (OUT/'provider-usage.json').write_text(json.dumps(sorted(ledger,key=lambda x:x['request']),indent=2)+'\n')
 execution={'started_at_utc':now(),'protocol_sha256':sha(OUT/'protocol.json'),'execution_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),'status':'running'}
 (OUT/'execution.json').write_text(json.dumps(execution,indent=2)+'\n');original=api_agent._post;api_agent._post=bounded_post
 try:
  app(args=['run','--tasks',str(WORK/'dataset'),'--backend','api','--models',','.join(MODELS),'--samples','2','--kinds','full','--max-commands','25','--max-minutes','8','--concurrency','2','--out-trials',str(OUT/'trials.jsonl'),'--run-label',LABEL],standalone_mode=False)
  execution['status']='finished_attempts'
 except BaseException as exc:
  execution.update(status='driver_error',error_type=type(exc).__name__);raise
 finally:
  api_agent._post=original;execution.update(finished_at_utc=now(),elapsed_seconds=round(time.monotonic()-started,3),provider_requests=requests,estimated_usage_cost_usd=spent)
  (OUT/'execution.json').write_text(json.dumps(execution,indent=2)+'\n')
 print(json.dumps(execution),flush=True)

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--execute',action='store_true');args=p.parse_args();execute() if args.execute else prepare()
