"""Post-hoc targeted witnesses for three currently unwitnessed contract clauses.

These hypotheses use knowledge of the task/test design. They are separate from
the prospective source-only cohort and are never described as held-out faults.
"""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import shutil
import sys

from scripts.requirement_ablation import execute,evaluate

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'evidence/targeted-gap-extension-20261206'


def freeze():
    if OUT.exists():raise ValueError('Preserve existing cohort')
    OUT.mkdir()
    parent=ROOT/'evidence/prospective-source-only-20261206'
    tasks={t['task_id']:t for t in json.loads((parent/'plan.json').read_text())['tasks']}
    substitutions={
      't02a-click':('numeric-multiplication-interpreter','T02-R01',
        '            if not _is_name(name):',
        '''            factors = name.split("*")
            if len(factors) == 2 and all(x.isascii() and x.isdecimal() for x in factors):
                if literal:
                    parts.append((False, "".join(literal)))
                    literal = []
                parts.append((False, str(int(factors[0]) * int(factors[1]))))
                i = end + 1
                continue

            if not _is_name(name):'''),
      't03a-click':('ftp-treated-as-http','T03-R08',
        'if scheme not in ("http", "https"):', 'if scheme not in ("http", "https", "ftp"):'),
      't04a-click':('follow-only-internal-export-links','T04-R09',
        'mode = os.lstat(full).st_mode',
        '''resolved = os.path.realpath(full)
                if os.path.commonpath([resolved, os.path.realpath(src)]) != os.path.realpath(src):
                    continue
                mode = os.stat(full).st_mode''')}
    plans=[]
    for tid,(name,clause,old,new) in substitutions.items():
        directory=OUT/'mutants'/tid;directory.mkdir(parents=True)
        source=(parent/'mutants'/tid/'reference-b.py').read_text()
        assert source.count(old)==1
        changed=source.replace(old,new,1)
        if tid=='t04a-click':changed=changed.replace('tarfile.open(archive_path, "w:gz")','tarfile.open(archive_path, "w:gz", dereference=True)',1)
        compile(changed,name,'exec')
        (directory/(name+'.py')).write_text(changed)
        shutil.copy2(parent/'mutants'/tid/'reference-b.py',directory/'reference-b.py')
        plans.append({**tasks[tid],'fault_name':name,'target_clause':clause,
                      'fault_sha256':hashlib.sha256(changed.encode()).hexdigest()})
    (OUT/'protocol.json').write_text(json.dumps(dict(scope=__doc__,tasks=plans),indent=2)+'\n')
    (OUT/'driver_source.py').write_bytes(Path(__file__).read_bytes())


def run():
    if (OUT/'trials.jsonl').exists():raise ValueError('Never overwrite outcomes')
    protocol=json.loads((OUT/'protocol.json').read_text())
    req=json.loads((ROOT/'evidence/requirements-20261205/summary.json').read_text())['rows']
    jobs=[]
    for row in protocol['tasks']:
        tid=row['task_id']
        for name,role in [('oracle','reference_a_control'),('reference-b','reference_b_control'),(row['fault_name'],'targeted_fault')]:
            jobs.append((tid,dict(id=name,condition=role,image=row['image']),ROOT/row['package'],row['contract'],OUT,[r for r in req if r['task']==tid]))
    def one(job):
        r=execute(job);r['role']=job[1]['condition']
        if r['role']=='reference_b_control' and r.get('verifier_results'):r.update(evaluate(r['verifier_results'],r['verifier_returncode'],job[-1],control=True))
        return r
    rows=[]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for r in pool.map(one,jobs):
            rows.append(r)
            with (OUT/'trials.jsonl').open('a') as f:f.write(json.dumps(r)+'\n')
            print(r['task'],r['mutation'],r['status'],r['plausible'],flush=True)
    controls={x['task_id']:all(any(r['task']==x['task_id'] and r['role']==role and r['status']=='control_pass' for r in rows) for role in ('reference_a_control','reference_b_control')) for x in protocol['tasks']}
    strict=[r for r in rows if r['role']=='targeted_fault' and controls[r['task']] and r['status']=='assertion_rejection' and r['plausible']]
    before={(r['task'],r['requirement_id']) for r in json.loads((ROOT/'evidence/final-strengthening-extension-v2-20261206/requirements.json').read_text()) if r['combined_status']=='witnessed'}
    witnessed={(r['task'],k) for r in strict for k in r['requirement_assertions']}
    summary=dict(scope=__doc__,observations=len(rows),task_controls=controls,strict_faults=len(strict),
        new_clause_pairs=sorted(witnessed-before),previous_witnessed=len(before),combined_witnessed=len(before|witnessed),total_clauses=77,
        remaining=77-len(before|witnessed),counts={s:sum(r['status']==s for r in rows) for s in sorted({r['status'] for r in rows})})
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    (OUT/'README.md').write_text('# Targeted clause gap extension\n\n'+__doc__+'\n\n'+json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':
    run() if '--run' in sys.argv else freeze()
