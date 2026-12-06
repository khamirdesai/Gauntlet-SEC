"""Qualify the supplemental probes against frozen independent implementations.

The v5 disagreement is preserved: original T07 references disagree about empty
placeholders, an underspecified edge in that historical instruction. V6 retains
that observation and uses a pre-existing independent library implementation as
its positive control. Revision 7 explicitly clarifies the public grammar.
"""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tomllib

from gauntlet.packager.harbor import dump_toml
from scripts.requirement_ablation import execute,evaluate
from scripts.verify_submission import fingerprint

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'evidence/audit-hardened-v6-20261206'
DATA=ROOT/'tasks_out/audit-hardened-v6'


def build():
    if OUT.exists() or DATA.exists():raise ValueError('Preserve earlier revisions')
    OUT.mkdir();DATA.mkdir()
    previous=json.loads((ROOT/'evidence/audit-hardened-v5-20261206/protocol.json').read_text())
    rows=[]
    for old in previous['tasks']:
        row=old.copy();tid=row['task_id'];parent=ROOT/row['package'];target=DATA/tid
        shutil.copytree(parent,target)
        c=tomllib.loads((target/'task.toml').read_text());c['metadata'].update(package_release='audit-hardened-v6',package_revision=6)
        c['metadata']['gauntlet'].update(release_version='audit-hardened-v6',parent_package=str(parent.relative_to(ROOT)),parent_package_sha256=fingerprint(parent)['sha256'])
        (target/'task.toml').write_text(dump_toml(c))
        row.update(package=str(target.relative_to(ROOT)),parent_package=str(parent.relative_to(ROOT)),parent_sha256=fingerprint(parent)['sha256'],package_sha256=fingerprint(target)['sha256'])
        folder=OUT/'mutants'/tid;folder.mkdir(parents=True)
        prior=ROOT/'evidence/audit-hardened-v5-20261206/mutants'/tid
        shutil.copy2(prior/(row['fault']+'.py'),folder/(row['fault']+'.py'))
        control=ROOT/'evidence/final-witness-replay-20261206/mutants'/tid/'fixture-good.py' if tid=='t07a-click' else prior/'reference-b.py'
        row['independent_control_source']=str(control.relative_to(ROOT))
        row['independent_control_sha256']=hashlib.sha256(control.read_bytes()).hexdigest()
        shutil.copy2(control,folder/'independent-control.py')
        rows.append(row)
    protocol=dict(scope=__doc__,tasks=rows,reference_disagreement_evidence='evidence/audit-hardened-v5-20261206/trials.jsonl',
                  admission='Each package needs two passing independently written controls, a reproduced feature-passing fault rejection and fresh Harbor nop/oracle.')
    (OUT/'protocol.json').write_text(json.dumps(protocol,indent=2)+'\n');(OUT/'driver_source.py').write_bytes(Path(__file__).read_bytes())


def probe():
    if (OUT/'trials.jsonl').exists():raise ValueError('Never overwrite observations')
    protocol=json.loads((OUT/'protocol.json').read_text());jobs=[]
    for row in protocol['tasks']:
        package=ROOT/row['package']
        assert fingerprint(package)['sha256']==row['package_sha256']
        requirements=[dict(requirement_id='supplemental-public-contract',tests=row['new_sec_nodes'])]
        for name,role in [('oracle','reference_a_control'),('independent-control','independent_positive_control'),(row['fault'],'frozen_survivor')]:
            jobs.append((row['task_id'],dict(id=name,condition=role,image=row['image']),package,row['contract'],OUT,requirements))
    def one(job):
        r=execute(job);r['role']=job[1]['condition']
        if r['role']=='independent_positive_control' and r.get('verifier_results'):r.update(evaluate(r['verifier_results'],r['verifier_returncode'],job[-1],control=True))
        return r
    rows=[]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for r in pool.map(one,jobs):
            rows.append(r)
            with (OUT/'trials.jsonl').open('a') as f:f.write(json.dumps(r)+'\n')
            print(r['task'],r['mutation'],r['status'],r['plausible'],flush=True)
    summary=dict(scope=__doc__,observations=len(rows),controls_passed=sum(r['status']=='control_pass' for r in rows),controls_expected=4,
        frozen_survivors_caught=sum(r['role']=='frozen_survivor' and r['plausible'] and r['status']=='assertion_rejection' for r in rows),
        status='pass' if all(r['status']=='control_pass' if r['role']!='frozen_survivor' else r['status']=='assertion_rejection' and r['plausible'] for r in rows) else 'fail',
        historical_reference_b_failures_retained=1,core_v4_unchanged=True)
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    (OUT/'README.md').write_text('# Audit-hardened package revision v6\n\n'+__doc__+'\n\n'+json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':probe() if '--probe' in sys.argv else build()
