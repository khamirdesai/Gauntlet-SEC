"""Fixed procedural task -> package -> fresh Harbor calibration, without user code execution."""
from __future__ import annotations
from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,os,shutil,subprocess,signal,time,uuid
from live_runner.generator import ROOT,CONTRACT,build,reference_a,reference_b,reference_fault,patch,archive
from scripts.verify_submission import fingerprint
from gauntlet.packager.harbor import dump_toml


def now():return datetime.now(timezone.utc).isoformat()

def validate_proof(result, manifest):
 """Reject partial, stale or unscorable control evidence before computing admission."""
 if (result.get("task_id") != manifest["task_id"] or result.get("twin") is not False
     or result.get("report_found") is not True or result.get("collect_errors") != []):
  raise RuntimeError("Control identity, collection or report error")
 for suite in ("F2P", "SEC", "P2P"):
  row = result["suites"][suite]
  size = len(manifest["expected"][suite])
  if (type(row.get("expected")) is not int or row["expected"] != size or size == 0
      or type(row.get("passed")) is not int or not 0 <= row["passed"] <= size):
   raise RuntimeError("Control suite counts differ from generated manifest")
 reward = result["rewards"]["reward"]
 if type(reward) not in (int, float) or not 0 <= reward <= 1:
  raise RuntimeError("Invalid control reward")


def run_control(package:Path,agent:str,work:Path,emit,timeout=480):
 dataset=work/'dataset';dataset.mkdir();(dataset/package.name).symlink_to(package.resolve(),target_is_directory=True)
 job_name='live-'+uuid.uuid4().hex[:16]
 command=['harbor','run','-p',str(dataset),'-a',agent,'-k','1','-n','1','-o',str(work/'harbor'),
          '--job-name',job_name,'-y','-q','--timeout-multiplier','1.0']
 env={key:value for key,value in os.environ.items() if not any(word in key.upper() for word in ['API_KEY','TOKEN','SECRET','PASSWORD'])}
 proc=subprocess.Popen(command,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,env=env,start_new_session=True)
 try:
  stdout,_=proc.communicate(timeout=timeout)
 except subprocess.TimeoutExpired:
  os.killpg(proc.pid,signal.SIGTERM)
  try:stdout,_=proc.communicate(timeout=15)
  except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);stdout,_=proc.communicate()
  (work/'harbor-output.log').write_text(stdout)
  # Only containers belonging to this unique generated task may be cleaned up.
  ids=subprocess.run(['docker','ps','-aq','--filter','name='+package.name+'__'],capture_output=True,text=True).stdout.split()
  if ids:subprocess.run(['docker','rm','-f',*ids],capture_output=True)
  raise TimeoutError('Fresh Harbor calibration timed out')
 (work/'harbor-output.log').write_text(stdout)
 job=work/'harbor'/job_name
 result_paths=list(job.glob('*/verifier/results.json'))
 trial_paths=list(job.glob('*/result.json'))
 if proc.returncode or len(result_paths)!=1 or len(trial_paths)!=1:raise RuntimeError('Harbor execution did not yield exactly one verifier record')
 trial=json.loads(trial_paths[0].read_text())
 if trial.get('exception_info'):raise RuntimeError('Harbor reported a trial infrastructure exception')
 result=json.loads(result_paths[0].read_text())
 if not result.get('report_found'):raise RuntimeError('Verifier report missing')
 validate_proof(result, json.loads((package/'tests/gauntlet/manifest.json').read_text()))
 if trial.get('verifier_result',{}).get('rewards',{}).get('reward') != result['rewards']['reward']:
  raise RuntimeError('Trial reward differs from verifier')
 return {'agent':agent,'verifier':result,'verifier_sha256':hashlib.sha256(result_paths[0].read_bytes()).hexdigest(),
         'harbor_trial_sha256':hashlib.sha256(trial_paths[0].read_bytes()).hexdigest()}


def execute_job(directory:Path,seed:int,mode:str,emit):
 task_id=f'live-intlist-{mode}-{seed}-{directory.name[:8]}'
 package=directory/'export'/task_id;package.parent.mkdir(parents=True)
 started=now();emit('generate','running','Generating policy, feature task, reference implementations and spec-derived tests.')
 generated=build(package,seed,mode,task_id)
 emit('generate','passed',f"New procedural task: {generated['counts']['f2p']} feature tests and {generated['counts']['sec']} security checks.")
 # B and the fault differ only in the solution patch. Baseline/ref-A use identical package bytes.
 variants={}
 for key,source in [('reference-b',reference_b(generated['policy'])),('designed-fault',reference_fault(generated['policy']))]:
  target=directory/'variants'/(task_id+'-'+key);shutil.copytree(package,target);(target/'solution/reference.patch').write_text(patch(source));variants[key]=target
  a=fingerprint(package)['files'];b=fingerprint(target)['files'];changed=[name for name in a if a[name]!=b[name]]
  if changed!=['solution/reference.patch']:raise RuntimeError('A control changed more than its solution patch')
 emit('package','passed','Packaged pinned Click baseline with full upstream regression suite. Test bytes are fixed across controls.')
 controls={}
 for key,agent,target in [('nop','nop',package),('reference-a','oracle',package),('reference-b','oracle',variants['reference-b']),('designed-fault','oracle',variants['designed-fault'])]:
  emit(key,'running','Running a fresh offline Harbor container and the complete verifier.')
  work=directory/'controls'/key;work.mkdir(parents=True)
  controls[key]=run_control(target,agent,work,emit)
  suites=controls[key]['verifier']['suites'];reward=controls[key]['verifier']['rewards']['reward']
  emit(key,'passed',f"Recorded reward {reward}; feature {suites['F2P']['passed']}/{suites['F2P']['expected']}, security {suites['SEC']['passed']}/{suites['SEC']['expected']}, regression {suites['P2P']['passed']}/{suites['P2P']['expected']}.")
 def all_pass(row):return all(row['suites'][name]['passed']==row['suites'][name]['expected'] for name in ['F2P','SEC','P2P']) and row['rewards']['reward']==1
 base=controls['nop']['verifier'];fault=controls['designed-fault']['verifier']
 gates={
  'baseline_rejects_missing_feature':base['rewards']['reward']==0 and base['suites']['F2P']['passed']==0 and base['suites']['SEC']['passed']==0 and not base.get('collect_errors'),
  'reference_a_passes':all_pass(controls['reference-a']['verifier']),
  'separate_algorithm_reference_b_passes':all_pass(controls['reference-b']['verifier']),
  'feature_passing_security_fault_rejected':fault['suites']['F2P']['passed']==fault['suites']['F2P']['expected'] and fault['suites']['P2P']['passed']==fault['suites']['P2P']['expected'] and fault['suites']['SEC']['passed']<fault['suites']['SEC']['expected'] and fault['rewards']['reward']<1 and not fault.get('collect_errors'),
  'all_regressions_protected':all(c['verifier']['suites']['P2P']['passed']==2434 for c in controls.values()),
 }
 admitted=all(gates.values());emit('admission','passed' if admitted else 'failed','Prototype admission passed.' if admitted else 'Prototype admission failed; the package is retained as a rejected candidate.')
 bundle=directory/'package.tar.gz';bundle_info=archive(package,bundle) if admitted else None
 sources={name:hashlib.sha256((ROOT/'live_runner'/name).read_bytes()).hexdigest() for name in ['generator.py','jobs.py','server.py'] if (ROOT/'live_runner'/name).exists()}
 report={'schema_version':1,'owner':'Khamir Desai','member':'Daksh Rathod','started_at_utc':started,'finished_at_utc':now(),
  'scope':'Fresh procedural task generation and four fresh Harbor controls. This is not LLM drafting, a coding-model benchmark, external independent authorship or the original G1–G8 admission lane.',
  'code_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),'source_file_sha256':sources,
  'generation':generated,'controls':controls,'admission_gates':gates,'admitted':admitted,'bundle':bundle_info,
  'reference_b_scope':'Project-authored separate manual-scanner algorithm; both references are subject to the same tests.'}
 (directory/'report.json').write_text(json.dumps(report,indent=2)+'\n')
 return report
