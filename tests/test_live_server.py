from pathlib import Path
import json,threading,time,urllib.request,urllib.error
import pytest
from http.server import ThreadingHTTPServer
from live_runner.server import Manager,Handler,QueueFull,QuotaExceeded


def fake_report(directory,seed,mode,emit):
 emit('generate','passed','Fixed test worker')
 report={'admitted':True,'generation':{'policy':{'seed':seed,'mode':mode}},'admission_gates':{'test':True},'bundle':{'sha256':'a'*64},'controls':{},'scope':'Test fixture only','code_commit':'test-fixture'}
 (directory/'report.json').write_text(json.dumps(report));(directory/'package.tar.gz').write_bytes(b'fixture')
 return report


def await_finished(manager,jid):
 for _ in range(200):
  job=manager.get(jid)
  if job['status'] not in ('queued','running'):return job
  time.sleep(.01)
 raise AssertionError('Test worker did not finish')


def test_queue_and_persisted_quota_cannot_be_bypassed_by_restart(tmp_path):
 gate=threading.Event()
 def blocked(*args):gate.wait(5);return fake_report(*args)
 m=Manager(tmp_path,executor=blocked,max_daily=2,max_hourly=2)
 try:
  one,_=m.submit(1,'strict');two,_=m.submit(2,'canonical')
  with pytest.raises(QueueFull):m.submit(3,'strict')
  gate.set();assert await_finished(m,one['id'])['status']=='completed';await_finished(m,two['id'])
  with pytest.raises(QuotaExceeded):m.submit(4,'canonical')
  same,reused=m.submit(1,'strict');assert reused and same['id']==one['id']
 finally:gate.set();m.shutdown()
 second=Manager(tmp_path,executor=fake_report,max_daily=2,max_hourly=2)
 try:
  with pytest.raises(QuotaExceeded):second.submit(4,'canonical')
 finally:second.shutdown()


def test_http_api_allows_only_bounded_fixed_inputs_and_specific_artifacts(tmp_path):
 m=Manager(tmp_path,executor=fake_report);m.docker_ready=lambda:True
 class TestHandler(Handler):manager=m
 server=ThreadingHTTPServer(('127.0.0.1',0),TestHandler);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();base=f'http://127.0.0.1:{server.server_port}'
 def request(path,data=None,origin='https://khamirdesai.github.io',mime='application/json'):
  headers={'Content-Type':mime}
  if origin:headers['Origin']=origin
  body=None if data is None else json.dumps(data).encode();req=urllib.request.Request(base+path,data=body,headers=headers)
  try:
   with urllib.request.urlopen(req,timeout=3) as response:return response.status,response.headers,response.read()
  except urllib.error.HTTPError as error:return error.code,error.headers,error.read()
 try:
  assert request('/.env')[0]==404;assert request('/../../.codex/auth.json')[0]==404
  assert request('/health')[0]==200
  assert request('/v1/jobs',{'seed':1,'mode':'strict'},origin='https://attacker.invalid')[0]==403
  assert request('/v1/jobs',{'seed':1,'mode':'strict'},origin=None)[0]==403
  for value in [{'seed':True,'mode':'strict'},{'seed':1000,'mode':'strict'},{'seed':1,'mode':'strict','command':'anything'},{'seed':1,'mode':'https://untrusted.invalid'}]:assert request('/v1/jobs',value)[0]==400
  assert request('/v1/jobs',{'seed':1,'mode':'strict'},mime='text/plain')[0]==415
  assert request('/v1/jobs',{'seed':1,'mode':'x'*1200})[0]==413
  code,headers,raw=request('/v1/jobs',{'seed':1,'mode':'strict'});assert code==202;assert headers['Access-Control-Allow-Origin']=='https://khamirdesai.github.io';job=json.loads(raw)['job'];await_finished(m,job['id'])
  assert request('/v1/jobs/'+job['id'])[0]==200;assert request('/v1/jobs/'+job['id']+'/report.json')[0]==200
  assert request('/v1/jobs/'+job['id']+'/package.tar.gz')[2]==b'fixture'
  assert request('/v1/jobs/'+job['id']+'/../../.env')[0]==404
  assert json.loads(request('/v1/jobs',{'seed':1,'mode':'strict'})[2])['reused'] is True
 finally:server.shutdown();server.server_close();m.shutdown();thread.join()
