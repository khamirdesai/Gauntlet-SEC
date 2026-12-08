"""Public prototype API exposing a fixed, bounded procedural generator and Docker calibration.

No credentials, arbitrary code, repository URLs or shell commands are accepted. Keep the
loopback service behind an HTTPS tunnel. The owner-hosted runner is not an uptime guarantee.
"""
from __future__ import annotations
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from concurrent.futures import ThreadPoolExecutor
from collections import deque
import argparse,datetime,hashlib,json,re,subprocess,threading,time,uuid
from live_runner.generator import ROOT,policy
from live_runner.jobs import execute_job,now

ORIGINS={'https://khamirdesai.github.io','http://localhost:8770','http://127.0.0.1:8770'}
JOB_PATTERN=re.compile(r'^/v1/jobs/([a-f0-9]{32})(?:/(report\.json|package\.tar\.gz))?$')


class QueueFull(Exception):pass
class QuotaExceeded(Exception):pass


class Manager:
 def __init__(self,root,executor=execute_job,max_daily=12,max_hourly=4):
  self.root=Path(root);self.root.mkdir(parents=True,exist_ok=True);self.executor=executor;self.lock=threading.RLock();self.pool=ThreadPoolExecutor(max_workers=1,thread_name_prefix='gauntlet-live');self.jobs={};self.started=deque();self.max_daily=max_daily;self.max_hourly=max_hourly;self.health_cache=(0,False);self.revision=hashlib.sha256(b''.join((ROOT/'live_runner'/name).read_bytes() for name in ['generator.py','jobs.py'])).hexdigest()
  for file in self.root.glob('*/job.json'):
   try:
    job=json.loads(file.read_text())
    if job['status'] in ('queued','running'):
     job.update(status='interrupted',finished_at_utc=now(),error='Runner restarted before completion. No acceptance or model result is claimed.')
    self.jobs[job['id']]=job
   except (ValueError,KeyError,OSError):continue
 def write(self,job):
  folder=self.root/job['id'];folder.mkdir(exist_ok=True);temp=folder/'job.tmp';temp.write_text(json.dumps(job,indent=2)+'\n');temp.replace(folder/'job.json')
 def docker_ready(self):
  # One health probe at a time, including on a cold cache; public GETs cannot fan out Docker processes.
  with self.lock:
   if time.monotonic()-self.health_cache[0]<10:return self.health_cache[1]
   try:ready=subprocess.run(['docker','info','--format','{{.ServerVersion}}'],capture_output=True,timeout=5).returncode==0
   except (OSError,subprocess.TimeoutExpired):ready=False
   self.health_cache=(time.monotonic(),ready)
   return ready
 def submit(self,seed,mode):
  policy(seed,mode)
  with self.lock:
   # A completed fixed-policy receipt may be reused, always labeled and timestamped.
   same=[j for j in self.jobs.values() if j['seed']==seed and j['mode']==mode and j['status'] in ('queued','running','completed','rejected') and j.get('generation_revision')==self.revision]
   if same:return self.public(max(same,key=lambda j:j['created_at_utc'])),True
   if sum(j['status'] in ('queued','running') for j in self.jobs.values())>=2:raise QueueFull()
   clock=time.time()
   while self.started and clock-self.started[0]>86400:self.started.popleft()
   # Persisted accepted jobs also count after a process restart.
   dates=[datetime.datetime.fromisoformat(j['created_at_utc']).timestamp() for j in self.jobs.values()]
   if sum(clock-x<86400 for x in dates)>=self.max_daily or sum(clock-x<3600 for x in dates)>=self.max_hourly:raise QuotaExceeded()
   jid=uuid.uuid4().hex;job={'id':jid,'seed':seed,'mode':mode,'generation_revision':self.revision,'created_at_utc':now(),'started_at_utc':None,'finished_at_utc':None,'status':'queued','events':[],'result':None}
   self.jobs[jid]=job;self.started.append(clock);self.write(job);self.pool.submit(self.work,jid)
   return self.public(job),False
 def work(self,jid):
  with self.lock:job=self.jobs[jid];job.update(status='running',started_at_utc=now());self.write(job)
  def emit(stage,status,message):
   with self.lock:job['events'].append({'at_utc':now(),'stage':stage,'status':status,'message':message});self.write(job)
  try:
   report=self.executor(self.root/jid,job['seed'],job['mode'],emit)
   summary={'admitted':report['admitted'],'generation':report['generation'],'admission_gates':report['admission_gates'],'bundle':report['bundle'],'controls':{name:{'agent':r['agent'],'suites':r['verifier']['suites'],'reward':r['verifier']['rewards']['reward']} for name,r in report['controls'].items()},'scope':report['scope'],'code_commit':report['code_commit']}
   with self.lock:job.update(status='completed' if report['admitted'] else 'rejected',result=summary,finished_at_utc=now());self.write(job)
  except Exception as exc:
   with self.lock:job.update(status='infrastructure_error',finished_at_utc=now(),error=f'Fresh execution could not finish ({type(exc).__name__}). No acceptance or model result is claimed.');self.write(job)
 def public(self,job):return json.loads(json.dumps(job))
 def get(self,jid):
  with self.lock:return self.public(self.jobs[jid]) if jid in self.jobs else None
 def recent(self):
  with self.lock:return [self.public(j) for j in sorted(self.jobs.values(),key=lambda x:x['created_at_utc'],reverse=True)[:12]]
 def shutdown(self):self.pool.shutdown(wait=True,cancel_futures=False)


class Handler(BaseHTTPRequestHandler):
 manager:Manager
 server_version='GauntletPrototype/1'
 def log_message(self,*args):pass
 def send_api_headers(self,status,mime='application/json',length=None):
  self.send_response(status);self.send_header('Content-Type',mime);self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Vary','Origin')
  origin=self.headers.get('Origin')
  if origin in ORIGINS:self.send_header('Access-Control-Allow-Origin',origin)
  if length is not None:self.send_header('Content-Length',str(length))
 def json(self,status,data):
  raw=json.dumps(data,separators=(',',':')).encode();self.send_api_headers(status,length=len(raw));self.end_headers();self.wfile.write(raw)
 def do_OPTIONS(self):
  if self.headers.get('Origin') not in ORIGINS:return self.json(403,{'error':'Origin not allowed'})
  self.send_api_headers(204,length=0);self.send_header('Access-Control-Allow-Methods','GET, POST, OPTIONS');self.send_header('Access-Control-Allow-Headers','Content-Type');self.send_header('Access-Control-Max-Age','600');self.end_headers()
 def do_GET(self):
  if self.path=='/health':
   ready=self.manager.docker_ready()
   return self.json(200,{'schema_version':1,'service':'gauntlet-live-runner','docker_ready':ready,'capabilities':['procedural-int-list-v1','fresh-harbor-controls'],'hosting':'owner-hosted CPU; temporary HTTPS tunnel','uptime_guarantee':False,'limits':{'concurrent_jobs':1,'queued_plus_running':2,'max_hourly':self.manager.max_hourly,'max_daily':self.manager.max_daily}})
  if self.path=='/v1/jobs':return self.json(200,{'jobs':self.manager.recent()})
  match=JOB_PATTERN.fullmatch(self.path)
  if not match:return self.json(404,{'error':'Unknown API route'})
  jid,asset=match.groups();job=self.manager.get(jid)
  if not job:return self.json(404,{'error':'Unknown job'})
  if not asset:return self.json(200,job)
  if asset=='package.tar.gz' and (job['status']!='completed' or not job.get('result',{}).get('admitted')):return self.json(409,{'error':'Only an admitted completed package can be downloaded'})
  path=self.manager.root/jid/asset
  if not path.is_file():return self.json(404,{'error':'Artifact not available'})
  raw=path.read_bytes();self.send_api_headers(200,'application/gzip' if asset.endswith('gz') else 'application/json',len(raw));self.send_header('Content-Disposition',f'attachment; filename="gauntlet-{jid}-{asset}"');self.end_headers();self.wfile.write(raw)
 def do_POST(self):
  if self.path!='/v1/jobs':return self.json(404,{'error':'Unknown API route'})
  if self.headers.get('Origin') not in ORIGINS:return self.json(403,{'error':'Origin not allowed'})
  if self.headers.get('Transfer-Encoding'):return self.json(400,{'error':'Chunked requests are not supported'})
  if self.headers.get_content_type()!='application/json':return self.json(415,{'error':'Use application/json'})
  try:
   size=int(self.headers.get('Content-Length','0'))
   if not 1<=size<=1024:return self.json(413,{'error':'Request body must be 1–1024 bytes'})
   data=json.loads(self.rfile.read(size))
   if not isinstance(data,dict) or set(data)!={'seed','mode'}:raise ValueError('Only seed and mode are accepted')
   policy(data['seed'],data['mode'])
  except (ValueError,TypeError,KeyError):return self.json(400,{'error':'Use seed 0–999 and a supported policy; arbitrary code, commands and URLs are not accepted'})
  if not self.manager.docker_ready():return self.json(503,{'error':'Runner reachable but Docker is unavailable; use the retained examples or local setup'})
  try:job,reused=self.manager.submit(data['seed'],data['mode'])
  except QueueFull:return self.json(429,{'error':'The two-slot queue is full; inspect a completed example or retry later'})
  except QuotaExceeded:return self.json(429,{'error':'Prototype hourly/daily compute allowance reached; inspect a completed example or run locally'})
  return self.json(200 if reused else 202,{'job':job,'reused':reused,'scope':'A reused completed receipt is recorded evidence, not a fresh execution.' if reused else 'New queued procedural generation and fresh Harbor calibration.'})


def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--port',type=int,default=8781);p.add_argument('--jobs',type=Path,default=ROOT/'work/live-runner-v1/jobs');p.add_argument('--max-daily',type=int,default=12);p.add_argument('--max-hourly',type=int,default=4);a=p.parse_args()
 manager=Manager(a.jobs,max_daily=a.max_daily,max_hourly=a.max_hourly);Handler.manager=manager
 server=ThreadingHTTPServer(('127.0.0.1',a.port),Handler);server.daemon_threads=True
 print(f'Gauntlet fixed-policy runner listening on loopback port {a.port}',flush=True)
 try:server.serve_forever()
 finally:server.server_close();manager.shutdown()

if __name__=='__main__':main()
