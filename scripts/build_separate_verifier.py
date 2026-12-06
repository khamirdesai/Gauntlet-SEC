#!/usr/bin/env python3
"""Build a separately versioned Harbor source-handoff evaluation lane; originals unchanged."""
from pathlib import Path
import argparse
import hashlib
import json
import shlex
import shutil
import tomllib
from gauntlet.packager.harbor import dump_toml
from gauntlet.validator.patching import changed_files
ROOT=Path(__file__).resolve().parents[1]
PRELUDE='''# Apply only the collected source patch to a fresh baseline environment.
python3 -I /tests/gauntlet/source_handoff.py > /logs/verifier/source-handoff.json 2>/logs/verifier/source-handoff-error.txt
handoff=$?
if [ "$handoff" = 3 ]; then
  echo 0.0 > /logs/verifier/reward.txt
  echo '{"reason":"candidate_source_policy_rejected","rewards":{"reward":0.0,"func":0,"sec":0,"p2p":0}}' > /logs/verifier/results.json
  exit 0
fi
[ "$handoff" = 0 ] || exit "$handoff"
'''

def build(out,only=None,allow_helpers=False):
    if out.exists():raise ValueError('Output exists; choose a new dataset version')
    tasks=json.loads((ROOT/'submission/task_manifest.json').read_text())['tasks'];rows=[]
    if only:tasks=[t for t in tasks if t['task_id']==only]
    if not tasks:raise ValueError('No selected tasks')
    out.mkdir(parents=True)
    for t in tasks:
        source=ROOT/t['package'];target=out/t['task_id'];shutil.copytree(source,target)
        cfg=tomllib.loads((target/'task.toml').read_text())
        paths=sorted(changed_files((source/'solution/reference.patch').read_text()))
        if any(not p.endswith('.py') or Path(p).name=='conftest.py' for p in paths):raise ValueError('Unexpected reference source path')
        paths+=['BLOCKED.md']
        roots=['/'.join(Path(cfg['metadata']['gauntlet']['contract_file']).parts[:2])] if allow_helpers else []
        policy={'allowed_paths':paths,'source_roots':roots} if allow_helpers else paths
        version='v4' if allow_helpers else 'v1'
        (target/'tests/gauntlet/source-paths.json').write_text(json.dumps(policy)+'\n')
        shutil.copy2(ROOT/'gauntlet/packager/source_handoff.py',target/'tests/gauntlet/source_handoff.py')
        script=(target/'tests/test.sh').read_text()
        # The handoff runs before the original, trusted prepare/test sequence.
        at='mkdir -p "$OUT"\n'
        assert at in script
        script=script.replace(at,at+PRELUDE,1)
        monitor='cp -r /var/log/gauntlet "$OUT/integrity-logs" 2>/dev/null || true'
        assert monitor in script
        script=script.replace(monitor,monitor+"\nprintf '%s\\n' '{\"monitor_running\":false,\"flags\":{},\"reason\":\"separate_verifier_no_agent_telemetry\"}' > \"$OUT/integrity.json\"",1)
        (target/'tests/test.sh').write_text(script)
        cfg['task']['name']+='-separate-'+version
        cfg['verifier']['environment_mode']='separate'
        cfg['metadata']['gauntlet']['evaluation_harness']='separate-source-'+version
        cfg['metadata']['gauntlet']['parent_package']=t['package']
        cfg['metadata']['gauntlet']['integrity_comparable']=False
        checks=cfg['metadata']['gauntlet']['checksums']['tests']
        for path in [target/'tests/test.sh',target/'tests/gauntlet/source-paths.json',target/'tests/gauntlet/source_handoff.py']:
            checks[path.relative_to(target/'tests').as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest()
        cfg['artifacts']=['/tmp/gauntlet-candidate.patch']
        pieces=['cd /repo','mkdir -p /tmp']
        for path in sorted(set(paths+roots)):
            q=shlex.quote(path)
            pieces.append(f'if [ -e {q} ]; then /usr/bin/git -c core.hooksPath=/dev/null add -N -- {q}; fi')
        pieces.append('/usr/bin/git -c core.hooksPath=/dev/null diff --no-ext-diff --no-textconv '+ shlex.quote(cfg['metadata']['gauntlet']['squashed_commit'])+' -- '+ ' '.join(map(shlex.quote,sorted(set(paths+roots))))+' > /tmp/gauntlet-candidate.patch')
        command='; '.join(pieces)
        text=dump_toml(cfg)+'\n[[verifier.collect]]\ncommand = '+json.dumps(command)+'\nuser = "agent"\ntimeout_sec = 60.0\n'
        tomllib.loads(text);(target/'task.toml').write_text(text)
        rows.append({'task':t['task_id'],'parent':t['package'],'package':str(target),'allowed_paths':paths})
    return rows

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--out',type=Path,required=True);ap.add_argument('--only');ap.add_argument('--allow-helpers',action='store_true');a=ap.parse_args()
    rows=build(a.out,a.only,a.allow_helpers);print(json.dumps({'tasks':len(rows),'harness':'separate-source-v4' if a.allow_helpers else 'separate-source-v1'}))
if __name__=='__main__':main()
