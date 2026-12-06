"""Freeze the enhanced selection and copy existing raw proofs; no inference."""
import hashlib
import json
from pathlib import Path
import shutil
import tomllib

from gauntlet.config import Settings
from gauntlet.pipeline import _digest_dir, validator_digest
from scripts import verify_submission as base
from scripts.verify_final_release import check_trial

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'evidence/enhanced-selection-v7-20261206'
MANIFEST = ROOT / 'submission/final_enhanced_task_manifest.json'


def export_controls(root, manifest, destination):
    """Bind each copied control to its exact package and preserve raw JSON."""
    records = []
    for item in manifest['tasks']:
        tid = item['task_id']
        package = base.relative_path(root, item['package'])
        base.require(base.fingerprint(package)['sha256'] == item['sha256'], 'Package fingerprint changed')
        g = tomllib.loads((package/'task.toml').read_text())['metadata']['gauntlet']
        jobs = root / item['control_job_source']
        record = dict(task_id=tid, package=item['package'], package_sha256=item['sha256'])
        for agent, want in [('nop', 0), ('oracle', 1)]:
            matches = [p for p in (jobs/agent).glob('*/*/verifier/results.json')
                       if base.load_json(p.parent.parent/'result.json')['task_name'] in {tid, 'gauntlet/'+tid}]
            base.require(len(matches) == 1, tid+'/'+agent+': require exactly one control')
            proof_path = matches[0]; trial_path = proof_path.parent.parent/'result.json'
            proof = base.load_json(proof_path); trial = base.load_json(trial_path)
            base.require(proof['task_id'] == g['source_task'] and proof['twin'] is False, 'Wrong verifier identity')
            base.check_rewards(proof, want, g['counts'], tid+'/'+agent)
            check_trial(trial, tid, agent, want)
            base.require((root/trial['config']['task']['path']).resolve() == package.resolve(), 'Control used another package')
            folder = destination/agent/tid; folder.mkdir(parents=True)
            record[agent] = {}
            for key, name, source in [('proof','results.json',proof_path), ('trial_result','trial-result.json',trial_path)]:
                target = folder/name; shutil.copy2(source,target)
                record[agent][key] = str(target.relative_to(root))
                record[agent][key+'_sha256'] = base.digest(target)
        records.append(record)
    return records


def main():
    base.require(not OUT.exists() and not MANIFEST.exists(), 'Preserve previous selection/proofs')
    parent = json.loads((ROOT/'submission/enhanced_task_manifest.json').read_text())
    data = ROOT/'tasks_out/selection-v7'; data.mkdir()
    rows = []
    for old in parent['tasks']:
        row = old.copy(); tid = row['task_id']; changed = tid in {'t03a-click','t07a-click'}
        canonical = ROOT/'tasks_out/contract-clarified-v7'/tid if changed else ROOT/row['source_package']
        link = data/tid; link.symlink_to(Path('..')/canonical.parent.name/canonical.name)
        row.update(package=str(link.relative_to(ROOT)),source_package=str(canonical.relative_to(ROOT)),
                   sha256=base.fingerprint(canonical)['sha256'],
                   release_version=tomllib.loads((canonical/'task.toml').read_text())['metadata']['gauntlet']['release_version'],
                   control_job_source='work/'+('contract-clarified-v7-matrix-20261206' if changed else 'enhanced-selection-v6-matrix-20261206'))
        rows.append(row)
    parent.update(selection_version='enhanced-selection-v7',dataset=str(data.relative_to(ROOT)),tasks=rows,
        family_count=9,variant_counts={'T01':1,'T02':1,'T03':1,'T04':1,'T05':2,'T06':1,'T07':1,'T08':1,'T09':1},
        parent_manifest_sha256=base.digest(ROOT/parent['parent_manifest']),
        calibration_status='20 actual controls composed from two cohorts; exact package paths/hashes checked',
        scope='Ten tasks across nine families. Seven unchanged v4 packages, two contract-clarified v7 revisions and one newly admitted deterministic T05b variant. Historical model cohorts remain separate.')
    MANIFEST.write_text(json.dumps(parent,indent=2)+'\n'); OUT.mkdir()
    records = export_controls(ROOT,parent,OUT)
    summary = dict(status='pass',selection_version=parent['selection_version'],tasks=10,controls=20,p2p=2434,
        manifest_sha256=base.digest(MANIFEST),records=records,
        scope='Actual Harbor nop/oracle proofs from two fresh local cohorts, composed by exact package identity. No model benchmark; not a single 20-control execution cohort.')
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    # Bind the admitted source to the original content-addressed validator cache.
    source = ROOT/'tasks_out/calibrated-variant-sources-v2/t05b-click'
    settings = Settings(evidence_dir=ROOT/'evidence/calibrated-variant-b-v2-20261206',work_dir=ROOT/'work/calibrated-variant-b-v2-20261206',cache_dir=ROOT/'work/calibrated-variant-b-v2-20261206/cache/llm')
    source_digest = _digest_dir(list(source.rglob('*')),source); validator = validator_digest(settings)
    key = hashlib.sha256((source_digest+validator).encode()).hexdigest()
    cache = settings.cache_dir.parent/'validations/click'/key
    dest = OUT/'admission'; dest.mkdir()
    for name in ['result.json','evidence.tar.gz']: shutil.copy2(cache/name,dest/name)
    (dest/'binding.json').write_text(json.dumps(dict(source=str(source.relative_to(ROOT)),source_digest=source_digest,
        validator_digest=validator,cache_key=key,source_files=base.fingerprint(source)['files'],
        result_sha256=base.digest(dest/'result.json'),archive_sha256=base.digest(dest/'evidence.tar.gz'),
        settings=dict(coverage_min=settings.coverage_min,reference_reruns=settings.reference_reruns,test_timeout_s=settings.test_timeout_s,base_image=settings.base_image)),indent=2)+'\n')
    # Provider caches contain request bodies and responses, never authorization headers.
    for name in ['fresh-generation-extension-20261206','fresh-generation-repair-extension-20261206','fresh-variation-overlay-20261206','fresh-strong-drafter-extension-20261206']:
        source = ROOT/'work'/name/'cache'; target = ROOT/'evidence'/name/'recorded-cache'
        if source.is_dir(): shutil.copytree(source,target)
    (OUT/'README.md').write_text('# Enhanced selection v7\n\n'+summary['scope']+'\n\nRun `make verify-extension` for a read-only audit. The old nine-task release remains independently verifiable with `make verify-release`.\n')
    print('Exported 10 packages, 20 exact-package control proofs and source-bound admission evidence')


if __name__ == '__main__': main()
