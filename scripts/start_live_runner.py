"""Start/reuse the owner-hosted CPU runner and a temporary HTTPS tunnel. No paid hosting is provisioned."""
from pathlib import Path
import argparse,json,os,re,shutil,subprocess,time,urllib.request
ROOT=Path(__file__).resolve().parents[1]


def read_json(url,timeout=5):
 with urllib.request.urlopen(url,timeout=timeout) as response:return json.load(response)


def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--max-hourly',type=int,default=6);parser.add_argument('--keep-awake-seconds',type=int,default=0);args=parser.parse_args()
 if not 1<=args.max_hourly<=12 or not 0<=args.keep_awake_seconds<=43200:parser.error('Use hourly 1–12 and keep-awake 0–43200 seconds')
 work=ROOT/'work/live-runner-v1';work.mkdir(exist_ok=True);python=ROOT/'.venv/bin/python'
 if not python.exists():raise SystemExit('Run make install first.')
 process_info={}
 try:
  health=read_json('http://127.0.0.1:8781/health')
  if health.get('service')!='gauntlet-live-runner':raise SystemExit('Port 8781 belongs to a different service; refusing to expose it.')
 except Exception:
  log=(work/f'server-{int(time.time())}.log').open('ab');proc=subprocess.Popen([str(python),'-m','live_runner.server','--port','8781','--max-hourly',str(args.max_hourly)],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,start_new_session=True);process_info['server_pid']=proc.pid
  for _ in range(20):
   try:
    health=read_json('http://127.0.0.1:8781/health')
    if health.get('service')!='gauntlet-live-runner':raise SystemExit('Unexpected service on port 8781; refusing to expose it.')
    break
   except Exception:time.sleep(.5)
  else:raise SystemExit('Runner did not start; inspect its local log.')
 config_path=ROOT/'docs/prototype/runner.json';base=None
 if config_path.exists():
  try:
   candidate=json.loads(config_path.read_text())['api_base'];remote=read_json(candidate+'/health',10)
   if remote.get('service')=='gauntlet-live-runner':base=candidate
  except Exception:pass
 if not base:
  binary=shutil.which('cloudflared')
  if not binary:raise SystemExit('Install cloudflared first; for example brew install cloudflared.')
  path=work/f'tunnel-{int(time.time())}.log';log=path.open('ab');proc=subprocess.Popen([binary,'tunnel','--config','/dev/null','--no-autoupdate','--protocol','http2','--url','http://127.0.0.1:8781'],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,start_new_session=True);process_info['tunnel_pid']=proc.pid
  for _ in range(45):
   urls=re.findall(r'https://[a-z0-9-]+\.trycloudflare\.com',path.read_text(errors='replace'))
   if urls:
    try:
     if read_json(urls[0]+'/health',5).get('service')=='gauntlet-live-runner':base=urls[0];break
    except Exception:pass
   time.sleep(1)
  if not base:raise SystemExit('Tunnel did not become available; inspect its local log.')
 config={'version':'live-procedural-runner-v1-20261208','api_base':base,'hosting':'Owner-hosted CPU through a temporary HTTPS tunnel. Requires the owner PC, Docker and tunnel to remain online. No uptime guarantee.','scope':'Procedural generation and fresh Harbor controls, not model inference or original submitted admission.'}
 config_path.write_text(json.dumps(config,indent=2)+'\n')
 if args.keep_awake_seconds and shutil.which('caffeinate'):
  proc=subprocess.Popen(['caffeinate','-i','-t',str(args.keep_awake_seconds)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True);process_info['caffeinate_pid']=proc.pid
 (work/'processes.json').write_text(json.dumps(process_info,indent=2)+'\n')
 print('Runner:',base);print('Docker ready:',health.get('docker_ready'));print('If runner.json changed, commit and publish it to update the stable GitHub Pages frontend.')

if __name__=='__main__':main()
