"""Precommitted source-only fault selection against a frozen task release.

Selection never consumes test bodies, grader outcomes or repair feedback. This
is a prospective challenge cohort, not an independently authored external audit.
"""
from __future__ import annotations
import argparse
import ast
import copy
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess

from scripts.requirement_ablation import execute, evaluate, new_module
from scripts.verify_submission import fingerprint

ROOT = Path(__file__).resolve().parents[1]
SEED = "gauntlet-prospective-v1-20261206"


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def candidates(source, task, maximum=3):
    """Pure source-to-source function: no filesystem, tests, results or RNG IO."""
    tree = ast.parse(source)
    choices = []
    for node in ast.walk(tree):
        replacement = None
        operator = None
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            pairs = {ast.In: ast.NotIn, ast.NotIn: ast.In,
                     ast.Lt: ast.LtE, ast.Gt: ast.GtE,
                     ast.LtE: ast.Lt, ast.GtE: ast.Gt}
            kind = pairs.get(type(node.ops[0]))
            if kind:
                replacement = copy.deepcopy(node)
                replacement.ops = [kind()]
                operator = 'comparison-' + type(node.ops[0]).__name__ + '-to-' + kind.__name__
        elif isinstance(node, ast.BoolOp) and isinstance(node.op, ast.And):
            replacement = copy.deepcopy(node)
            replacement.op = ast.Or()
            operator = 'conjunction-to-disjunction'
        if replacement is None:
            continue
        location = (node.lineno, node.col_offset, type(node))

        class Replace(ast.NodeTransformer):
            def generic_visit(self, value):
                if (getattr(value, 'lineno', None), getattr(value, 'col_offset', None), type(value)) == location:
                    return copy.deepcopy(replacement)
                return super().generic_visit(value)

        changed = Replace().visit(copy.deepcopy(tree))
        ast.fix_missing_locations(changed)
        text = ast.unparse(changed) + '\n'
        compile(text, '<prospective-fault>', 'exec')
        identity = f'{task}/{operator}/{node.lineno}/{node.col_offset}'
        rank = hashlib.sha256((SEED + '/' + identity).encode()).hexdigest()
        choices.append(dict(id='prospective-' + rank[:14], rank=rank,
                            condition=operator, line=node.lineno, column=node.col_offset,
                            original_expression=ast.unparse(node), source=text))
    # Select across operator classes first; ties are ranked before any execution.
    selected = []
    used = set()
    hashes = set()
    for item in sorted(choices, key=lambda x: x['rank']):
        key = item['condition']
        code_hash = hashlib.sha256(item['source'].encode()).hexdigest()
        if key in used or code_hash in hashes:
            continue
        selected.append(item); used.add(key); hashes.add(code_hash)
        if len(selected) == maximum:
            break
    return selected


def freeze(out):
    if out.exists():
        raise ValueError('Preserve existing cohorts; choose a new output')
    out.mkdir(parents=True)
    manifest_path = ROOT / 'submission/pristine_task_manifest.json'
    manifest = json.loads(manifest_path.read_text())
    identities = {r['task_id']: r for r in json.loads((ROOT / 'evidence/final-witness-replay-20261206/baseline-identities.json').read_text())}
    rows = []
    for task in manifest['tasks']:
        tid = task['task_id']; package = ROOT / task['package']
        import tomllib
        config = tomllib.loads((package / 'task.toml').read_text())['metadata']['gauntlet']
        contract = config['contract_file']
        source = new_module((package / 'solution/reference.patch').read_text(), contract)
        folder = out / 'mutants' / tid; folder.mkdir(parents=True)
        (folder / 'reference-source.py').write_text(source)
        faults = candidates(source, tid)
        for item in faults:
            path = folder / (item['id'] + '.py')
            path.write_text(item.pop('source')); item['source_sha256'] = digest(path)
        source_id = tid.removesuffix('-v2')
        bpath = ROOT / 'tasks_out/sources' / source_id / 'reference_b.patch'
        b = new_module(bpath.read_text(), contract)
        (folder / 'reference-b.py').write_text(b)
        rows.append(dict(task_id=tid, package=task['package'], package_sha256=fingerprint(package)['sha256'],
                         contract=contract, image=identities[tid]['image_id'],
                         reference_source_sha256=digest(folder / 'reference-source.py'),
                         reference_b_sha256=digest(folder / 'reference-b.py'), faults=faults))
    (out / 'driver_source.py').write_bytes(Path(__file__).read_bytes())
    plan = dict(cohort='prospective-source-only-v1', seed=SEED, owner='Khamir Desai', team_member='Daksh Rathod',
                manifest_sha256=digest(manifest_path), driver_sha256=digest(Path(__file__)),
                protocol='Freeze all candidates before execution; run every candidate once; no repair or selection from outcomes.',
                scope=__doc__, tasks=rows)
    (out / 'plan.json').write_text(json.dumps(plan, indent=2) + '\n')
    print(json.dumps(dict(tasks=len(rows), faults=sum(len(r['faults']) for r in rows), plan_sha256=digest(out / 'plan.json'))))


def run(out):
    if (out / 'trials.jsonl').exists():
        raise ValueError('A cohort cannot be rerun or repaired after seeing outcomes')
    plan = json.loads((out / 'plan.json').read_text())
    if digest(Path(__file__)) != plan['driver_sha256']:
        raise ValueError('Driver changed after preregistration')
    requirements = json.loads((ROOT / 'evidence/requirements-20261205/summary.json').read_text())['rows']
    jobs = []
    for row in plan['tasks']:
        tid = row['task_id']; package = ROOT / row['package']
        if fingerprint(package)['sha256'] != row['package_sha256']:
            raise ValueError('Frozen package changed: ' + tid)
        subprocess.run(['docker', 'image', 'inspect', row['image']], check=True, capture_output=True)
        req = [r for r in requirements if r['task'] == tid]
        controls = [dict(id='oracle', condition='reference_a_control'),
                    dict(id='reference-b', condition='independent_reference_control', source_sha256=row['reference_b_sha256'])]
        for item in controls + row['faults']:
            m = {**item, 'image': row['image']}
            if m['id'] != 'oracle' and digest(out / 'mutants' / tid / (m['id'] + '.py')) != m['source_sha256']:
                raise ValueError('Frozen source changed')
            jobs.append((tid, m, package, row['contract'], out, req))
    def one(job):
        result = execute(job)
        result['role'] = job[1]['condition'] if job[1]['id'] in ('oracle','reference-b') else 'prospective_fault'
        if job[1]['id'] == 'reference-b' and result.get('verifier_results'):
            result.update(evaluate(result['verifier_results'], result['verifier_returncode'], job[-1], control=True))
        return result
    rows = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        for row in pool.map(one, jobs):
            rows.append(row)
            with (out / 'trials.jsonl').open('a') as f:
                f.write(json.dumps(row) + '\n')
            print(row['task'], row['mutation'], row['status'], 'feature_passing='+str(row['plausible']), flush=True)
    controls = {t['task_id']: all(any(r['task']==t['task_id'] and r['role']==role and r['status']=='control_pass' for r in rows)
                                for role in ('reference_a_control','independent_reference_control')) for t in plan['tasks']}
    faults = [r for r in rows if r['role']=='prospective_fault']
    strict = [r for r in faults if controls[r['task']] and r['plausible'] and r['status']=='assertion_rejection' and r['requirement_assertions']]
    summary = dict(cohort=plan['cohort'], owner=plan['owner'], plan_sha256=digest(out/'plan.json'),
                   observations=len(rows), faults=len(faults), controls_passed=sum(r['status']=='control_pass' for r in rows if r['role']!='prospective_fault'),
                   controls_expected=2*len(controls), task_controls=controls,
                   statuses={s:sum(r['status']==s for r in faults) for s in sorted({r['status'] for r in faults})},
                   strict_feature_passing_faults=len(strict), strict_clause_pairs=sorted({(r['task'],c) for r in strict for c in r['requirement_assertions']}),
                   scope='Prospective source-only mutations selected before grader execution; all outcomes retained. Not independent external fault authorship or model inference.',
                   limitations=['Previously seen project tests limit any claim of independent blinding.',
                                'Surviving edits may be equivalent or invalid fault hypotheses; they are not automatically vulnerabilities.',
                                'Feature failures, collection errors, infrastructure failures and failed-control families never receive strict security-witness credit.'])
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    text='# Prospective source-only challenge audit\n\n'+summary['scope']+'\n\n'+json.dumps(summary,indent=2)+'\n'
    (out/'README.md').write_text(text)
    print(json.dumps(summary,indent=2))


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['freeze','run']);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    (freeze if args.action=='freeze' else run)(args.out)
