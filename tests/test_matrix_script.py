import os
from pathlib import Path
import subprocess

SCRIPT=Path(__file__).resolve().parents[1]/'scripts/validate_matrix.sh'


def invoke(tmp_path, *, empty=False, exception=False, existing=False):
    tasks=tmp_path/'tasks';tasks.mkdir()
    if not empty:
        package=tasks/'ordinary';package.mkdir();(package/'task.toml').write_text('')
    out=tmp_path/'proof'
    if existing:out.mkdir();(out/'old-proof').write_text('preserve')
    binary=tmp_path/'bin';binary.mkdir()
    harbor=binary/'harbor'
    harbor.write_text('''#!/usr/bin/env python3
import sys,json,os
from pathlib import Path
a=sys.argv
out=Path(a[a.index('-o')+1])/a[a.index('--job-name')+1]/'trial'
(out/'verifier').mkdir(parents=True)
(out/'verifier/reward.txt').write_text('0.0' if a[a.index('-a')+1]=='nop' else '1.0')
(out/'result.json').write_text(json.dumps({'exception_info':{'type':'failed'} if os.getenv('FAKE_EXCEPTION') else None}))
''');harbor.chmod(0o755)
    env={**os.environ,'PATH':str(binary)+os.pathsep+os.environ['PATH'],'OUT':str(out)}
    if exception:env['FAKE_EXCEPTION']='1'
    p=subprocess.run(['sh',str(SCRIPT),str(tasks)],env=env,capture_output=True,text=True,cwd=tmp_path)
    return p,out


def test_valid_matrix(tmp_path):
    assert invoke(tmp_path)[0].returncode==0


def test_exception_with_correct_reward_is_failure(tmp_path):
    assert invoke(tmp_path,exception=True)[0].returncode!=0


def test_empty_is_not_pass(tmp_path):
    assert invoke(tmp_path,empty=True)[0].returncode!=0


def test_previous_proof_is_preserved(tmp_path):
    p,out=invoke(tmp_path,existing=True)
    assert p.returncode!=0
    assert (out/'old-proof').read_text()=='preserve'
