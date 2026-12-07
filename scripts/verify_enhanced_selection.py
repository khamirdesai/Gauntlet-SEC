"""Read-only audit of the versioned ten-task extension; no Docker or API calls."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import tomllib

from gauntlet.config import Settings
from gauntlet.pipeline import _digest_dir, validator_digest
from scripts import verify_submission as b
from scripts.verify_final_release import check_trial
from scripts.verify_pristine_release import audit as audit_parent
from scripts.requirement_ablation import evaluate, new_module
from scripts.admission_source_pin import verify as verify_admission_pin

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = Path('submission/final_enhanced_task_manifest.json')
PROOF = 'evidence/enhanced-selection-v7-20261206'


def verify_control(root, item, record, g):
    package = b.relative_path(root,item['package'])
    b.require(record['package_sha256'] == item['sha256'] == b.fingerprint(package)['sha256'], 'Control/package hash mismatch')
    for agent,want in [('nop',0),('oracle',1)]:
        r=record[agent]
        for key in ['proof','trial_result']:
            b.require(b.digest(b.relative_path(root,r[key])) == r[key+'_sha256'], 'Raw control evidence changed')
        proof=b.load_json(root/r['proof']);trial=b.load_json(root/r['trial_result'])
        b.require(proof['task_id']==g['source_task'] and proof['twin'] is False, 'Wrong verifier identity')
        b.check_rewards(proof,want,g['counts'],item['task_id']+'/'+agent)
        check_trial(trial,item['task_id'],agent,want)
        b.require((root/trial['config']['task']['path']).resolve()==package.resolve(), 'Control used another package')


def verify_probe_cohort(root, directory, plan_file, expected):
    directory=root/directory;plan=b.load_json(directory/plan_file)
    trials=[json.loads(x) for x in (directory/'trials.jsonl').read_text().splitlines()]
    b.require(len(trials)==expected and len({(r['task'],r['mutation']) for r in trials})==expected,'Missing/duplicate observation')
    requirements=b.load_json(root/'evidence/requirements-20261205/summary.json')['rows']
    for task in plan['tasks']:
        tid=task['task_id'];package=b.relative_path(root,task['package'])
        b.require(b.fingerprint(package)['sha256']==task['package_sha256'],'Prospective package changed')
        faults=task['faults'] if plan_file=='plan.json' else [dict(id=task['fault_name'],source_sha256=task['fault_sha256'])]
        observed={r['mutation'] for r in trials if r['task']==tid}
        b.require(observed=={'oracle','reference-b'}|{x['id'] for x in faults},'Unexpected trial identity')
        for f in faults:
            b.require(b.digest(directory/'mutants'/tid/(f['id']+'.py'))==f['source_sha256'],'Frozen fault source changed')
        for row in [r for r in trials if r['task']==tid]:
            control=row.get('role','').endswith('_control') or row['mutation'] in {'oracle','reference-b'}
            fresh=evaluate(row.get('verifier_results'),row.get('verifier_returncode',1),[r for r in requirements if r['task']==tid],control=control)
            b.require(all(row[k]==fresh[k] for k in ['status','plausible','requirement_assertions']),'Raw verifier classification differs')
    return trials


def audit(root=ROOT):
    root=root.resolve();audit_parent(root,Path('submission/pristine_task_manifest.json'))
    m=b.load_json(root/MANIFEST);s=b.load_json(root/PROOF/'summary.json')
    b.require(m['submission_owner']=='Khamir Desai' and m['team_member']=='Daksh Rathod','Wrong team credit')
    b.require(m['task_count']==10 and m['family_count']==9 and m['variant_counts']['T05']==2,'Wrong variation claim')
    b.require(b.digest(root/MANIFEST)==s['manifest_sha256'] and s['controls']==20 and s['status']=='pass','Stale calibration')
    b.require(b.digest(root/m['parent_manifest'])==m['parent_manifest_sha256'],'Historical parent changed')
    records={r['task_id']:r for r in s['records']}
    b.require(len(records)==10 and {p.name for p in (root/m['dataset']).iterdir()}==set(records),'Wrong selection')
    for item in m['tasks']:
        package=b.relative_path(root,item['package']);g=tomllib.loads((package/'task.toml').read_text())['metadata']['gauntlet']
        b.require(package.resolve()==b.relative_path(root,item['source_package']).resolve(),'Selection mapping differs')
        b.require(g['upstream_sha']==g['squashed_commit']==b.BASELINE and g['upstream_tree']==m['upstream_tree'],'Wrong upstream identity')
        b.require(b.digest(package/'environment/upstream.pack')==m['upstream_pack_sha256'],'Wrong upstream pack')
        b.require(g['counts']==item['counts'] and g['counts']['p2p']==2434,'Suite counts changed')
        for rel,sha in g['checksums']['tests'].items():
            b.require(b.digest(package/'tests'/rel)==sha,'Test checksum differs')
        verify_control(root,item,records[item['task_id']],g)
        if g['release_version']=='contract-clarified-v7':
            parent=root/g['parent_package'];before=b.fingerprint(parent);after=b.fingerprint(package)
            b.require(before['sha256']==g['parent_package_sha256'],'Clarification parent changed')
            b.require(set(before['files'])==set(after['files']) and {k for k in before['files'] if before['files'][k]!=after['files'][k]}=={'instruction.md','task.toml'},'Clarification changes tests or runtime')
    admission=root/PROOF/'admission';binding=b.load_json(admission/'binding.json');source=root/binding['source']
    settings=Settings(**binding['settings'])
    b.require(_digest_dir(list(source.rglob('*')),source)==binding['source_digest'],'Admitted source inputs changed')
    from gauntlet.pipeline import CODE_DIGEST_PATHS
    # A later generator release must not rewrite a historical proof's validator identity.
    # Verify exact archived Git blobs and the ORIGINAL bound digest, not a new successful validation.
    pin=root/'evidence/admission-source-pin-v7-20261207'
    if validator_digest(settings)==binding['validator_digest']:
        admission_scope={'scope':'Current bytes match historical admission digest'}
    else:
        admission_scope=verify_admission_pin(root,pin,list(CODE_DIGEST_PATHS),settings,binding['validator_digest'])
    b.require(hashlib.sha256((binding['source_digest']+binding['validator_digest']).encode()).hexdigest()==binding['cache_key'],'Wrong content-addressed key')
    b.require(b.fingerprint(source)['files']==binding['source_files'],'Admitted source bytes changed')
    for name,key in [('result.json','result_sha256'),('evidence.tar.gz','archive_sha256')]:b.require(b.digest(admission/name)==binding[key],'Admission proof changed')
    result=b.load_json(admission/'result.json')
    b.require(result['ship'] and {g['gate'] for g in result['gates'] if g['passed']}=={f'G{i}' for i in range(1,9)},'Variant lacks eight passing gates')
    provenance=b.load_json(source/'provenance.json');spec=b.load_json(source/'task.json')
    for label,row in provenance['references'].items():
        prior=b.relative_path(root,row['parent_patch']);prior_spec=b.load_json(prior.parent/'task.json')
        b.require(b.digest(prior)==row['parent_patch_sha256'],'Reference provenance changed')
        a=new_module(prior.read_text(),prior_spec['contract_file']);z=new_module((source/f'reference_{label}.patch').read_text(),spec['contract_file'])
        b.require(a==z and hashlib.sha256(z.encode()).hexdigest()==row['contract_source_sha256'],'Reference body changed')
    prospective=verify_probe_cohort(root,'evidence/prospective-source-only-20261206','plan.json',40)
    targeted=verify_probe_cohort(root,'evidence/targeted-gap-extension-20261206','protocol.json',9)
    faults=[r for r in prospective if r['mutation'] not in {'oracle','reference-b'}]
    b.require(Counter(r['status'] for r in faults)=={'assertion_rejection':17,'survived':5},'Prospective summary differs')
    b.require(sum(r['status']=='control_pass' for r in prospective)==18,'Prospective positive control failed')
    previous={(r['task'],r['requirement_id']) for r in b.load_json(root/'evidence/final-strengthening-extension-v2-20261206/requirements.json') if r['combined_status']=='witnessed'}
    new={(r['task'],k) for r in targeted if r['status']=='assertion_rejection' and r['plausible'] for k in r['requirement_assertions']}
    b.require(len(previous|new)==65 and new-previous=={('t02a-click','T02-R01')},'Strict clause total differs')
    pilot=root/'evidence/repeated-pilot-20261206';protocol=b.load_json(pilot/'protocol.json')
    trials=[json.loads(x) for x in (pilot/'trials.jsonl').read_text().splitlines()]
    b.require(len(trials)==12 and len({(r['model'],r['task_id'],r['sample']) for r in trials})==12,'Missing/repeated model outcome')
    for task in protocol['tasks']:b.require(b.fingerprint(root/task['package'])['sha256']==task['sha256']==b.fingerprint(root/'tasks_out/final-v4'/task['original_task'])['sha256'],'Repeated pilot package changed')
    rates={}
    for model,expected in [('gemini-3.1-flash-lite',(3,2)),('gemini-3.5-flash-lite',(4,4))]:
        rows=[r for r in trials if model in r['model']]
        b.require(len(rows)==6 and not any(r['error'] or r['invalid'] for r in rows),'Pilot exclusion or missing result')
        rate=tuple(sum(r['rewards'][k]==1 for r in rows) for k in ['func','sec'])
        b.require(rate==expected,'Repeated pilot rates differ');rates[model]=dict(functional=rate[0],secure=rate[1],attempts=6)
    ci_path=root/'evidence/github-ci-enhanced-v7-20261206/summary.json'
    fresh_controls=0
    if ci_path.exists():
        ci=b.load_json(ci_path)
        b.require(ci['status']=='pass' and ci['execution_cohorts']==1 and ci['controls']==20 and ci['manifest_sha256']==b.digest(root/MANIFEST),'Stale GitHub calibration')
        ci_records={r['task_id']:r for r in ci['records']}
        b.require(len(ci_records)==10 and set(ci_records)==set(records),'Missing GitHub control pair')
        for item in m['tasks']:
            g=tomllib.loads((root/item['package']/'task.toml').read_text())['metadata']['gauntlet']
            verify_control(root,item,ci_records[item['task_id']],g)
        fresh_controls=20
    return dict(status='pass',tasks=10,families=9,controls=20,fresh_single_cohort_github_controls=fresh_controls,p2p=2434,strict_core_clauses='65/77',prospective_faults=22,prospective_survivors=5,repeated_pilot=rates,admission_validator=admission_scope,
        scope='Read-only source, admission, recorded calibration and cohort consistency audit. No new Docker execution or model inference.')


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--out',type=Path);args=parser.parse_args()
    result=audit()
    if args.out:
        out=b.relative_path(ROOT,args.out.as_posix(),exists=False);b.require(not out.exists(),'Preserve prior audit');out.mkdir(parents=True)
        (out/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
