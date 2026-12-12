from pathlib import Path
import json
import pytest
from live_runner.generator import policy,reference_a,reference_b,reference_fault,expected,build


def instance(source):
 env={};exec(compile(source,'<trusted-generated-reference>','exec'),env);return env['IntListType']()

@pytest.mark.parametrize('mode',['strict','stable-set','canonical'])
def test_separate_algorithms_agree_with_policy_across_seeded_rules(mode):
 import click
 for seed in range(50):
  p=policy(seed,mode);a,b=instance(reference_a(p)),instance(reference_b(p));lo=p['min_value'];n=p['min_items'];m=p['max_items']
  for size in range(n,m+1):
   values=list(reversed(range(lo,lo+size)));value=', '.join(map(str,values));want=expected(values,p)
   assert a.convert(value,None,None)==b.convert(value,None,None)==want
  for value in ['7*7','١','+1','1e1','1\n','0'*257,None,42]:
   with pytest.raises(click.BadParameter):a.convert(value,None,None)
   with pytest.raises(click.BadParameter):b.convert(value,None,None)
  vals=list(range(lo,lo+n));duplicate=vals+vals
  if mode=='strict':
   with pytest.raises(click.BadParameter):a.convert(','.join(map(str,duplicate)),None,None)
  else:assert a.convert(','.join(map(str,duplicate)),None,None)==expected(duplicate,p)


def test_fault_preserves_plain_inputs_but_admits_plus_sign():
 for mode in ['strict','stable-set','canonical']:
  for seed in range(20):
   p=policy(seed,mode);fault=instance(reference_fault(p));a=instance(reference_a(p));base=list(range(p['min_value'],p['min_value']+p['min_items']))
   assert fault.convert(','.join(map(str,base)),None,None)==a.convert(','.join(map(str,base)),None,None)
   value=',' .join(['+'+str(max(0,p['min_value']))]+list(map(str,base[1:])))
   import click
   with pytest.raises(click.BadParameter):a.convert(value,None,None)
   assert isinstance(fault.convert(value,None,None),tuple)

@pytest.mark.parametrize('seed,mode',[(True,'strict'),(-1,'strict'),(1000,'strict'),(1,'arbitrary'),('1','strict')])
def test_generation_rejects_unbounded_inputs(seed,mode):
 with pytest.raises(ValueError):policy(seed,mode)


def test_generated_package_has_real_components_and_full_regression_list(tmp_path):
 import tomllib
 result=build(tmp_path/'task',17,'canonical','live-test-fixture')
 config=tomllib.loads((tmp_path/'task/task.toml').read_text())
 assert result['counts']['p2p']==2434
 assert config['metadata']['gauntlet']['template']=='LIVE-INT-LIST-v1'
 assert config['metadata']['base_commit']==result['baseline_commit']
 for path in ['instruction.md','task.toml','environment/Dockerfile','solution/solve.sh','solution/reference.patch','tests/test.sh']:assert(tmp_path/'task'/path).is_file()
 for path in (tmp_path/'task/tests/hidden').rglob('*.py'):compile(path.read_text(),str(path),'exec')
 assert len(json.loads((tmp_path/'task/tests/pass_to_pass.json').read_text()))==2434


def test_control_evidence_bound_to_generated_manifest():
 from live_runner.jobs import validate_proof
 from copy import deepcopy
 report=json.loads(next(Path("docs/prototype/live-examples").glob("*/report.json")).read_text())
 for control in report["controls"].values():
  proof=control["verifier"]
  manifest={"task_id":report["generation"]["task_id"],
            "expected":{k.upper():range(n) for k,n in report["generation"]["counts"].items()}}
  validate_proof(proof,manifest)
  for event in ({"task_id":"different"}, {"collect_errors":["failed"]}, {"twin":True}, {"report_found":False}):
   with pytest.raises(RuntimeError):validate_proof({**proof,**event},manifest)
  for key,bad in (("passed",True),("passed",-1),("expected",0),("passed",9999)):
   changed=deepcopy(proof)
   changed["suites"]["SEC"][key]=bad
   with pytest.raises(RuntimeError):validate_proof(changed,manifest)


def test_recorded_grid_matches_every_distinct_policy_and_source():
 import hashlib
 data=json.loads(Path("docs/prototype/data/policy-grid-v1.json").read_text())
 assert hashlib.sha256(Path("live_runner/generator.py").read_bytes()).hexdigest()==data["generator_sha256"]
 def signature(p):
  return tuple(sorted((k,v) for k,v in p.items() if k!="seed"))
 wanted={signature(policy(seed,m)) for seed in range(1000) for m in ["strict","stable-set","canonical"]}
 assert {signature(row["policy"]) for row in data["rows"]}==wanted
 assert len(data["rows"])==len(wanted)==243
 for row in data["rows"]:
  obs=row["observations"]
  assert all(not obs[name]["F2P"]["failures"] for name in ("a","b","fault"))
  assert all(not obs[name]["SEC"]["failures"] for name in ("a","b"))
  assert obs["fault"]["SEC"]["failures"]
