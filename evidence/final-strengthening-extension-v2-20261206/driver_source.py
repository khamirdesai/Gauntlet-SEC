#!/usr/bin/env python3
"""Targeted, corpus-derived requirement sensitivity audit of frozen task packages.

Existing single-flaw fixtures are screened against security probes, then a greedy
cover of previously unverified clauses is executed with the unchanged packaged
grader in fresh offline Docker containers. This is post-hoc calibration, not an
independent held-out attack set or a coding-model benchmark.
"""
from __future__ import annotations

import argparse
import ast
import copy
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import tomllib

from gauntlet.probes.base import get_probe_module
from gauntlet.probes.harness import materialise, run_probes
from gauntlet.probes.proof import fixture_variants
from scripts.requirement_ablation import evaluate, execute

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cover_requirements(candidates, required):
    """Deterministic greedy cover; an uncovered clause remains explicitly unknown."""
    remaining = set(required)
    choices = []
    candidates = sorted(candidates, key=lambda r: r['implementation'])
    while remaining:
        if not candidates:
            break
        best = max(candidates, key=lambda r: len(set(r['requirements']) & remaining))
        hit = set(best['requirements']) & remaining
        if not hit:
            break
        choices.append(dict(best, newly_targeted=sorted(hit)))
        remaining -= hit
        candidates.remove(best)
    return choices, sorted(remaining)


def eligible_witness(row, controls_pass):
    return (controls_pass and row.get('role') == 'known_bad_fixture'
            and row.get('status') == 'assertion_rejection'
            and row.get('plausible') is True and bool(row.get('requirement_assertions')))


def adapt_fixture(source, template, fixture_root):
    """Mechanical Click compatibility only; never repair the planted fault.

    T02 defers its html dependency to call time for Click's light-import rule.
    Older T06 fixtures predate the nominal reinstall contract. Restore the good
    fixture's staging helper and use it *after* each candidate's own checks;
    retain every candidate's verification, extraction and refusal logic.
    """
    tree = ast.parse(source)
    if template == 'T02':
        imports = [n for n in tree.body if isinstance(n, ast.Import)
                   and len(n.names) == 1 and n.names[0].name == 'html']
        tree.body = [n for n in tree.body if n not in imports]
        for function in ast.walk(tree):
            if isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef)):
                offset = int(bool(function.body) and isinstance(function.body[0], ast.Expr)
                             and isinstance(function.body[0].value, ast.Constant)
                             and isinstance(function.body[0].value.value, str))
                function.body[offset:offset] = copy.deepcopy(imports)
    elif template == 'T06':
        good = ast.parse((fixture_root / 'good.py').read_text())
        names = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
        if '_install_dir' not in names:
            tree.body += [copy.deepcopy(n) for n in good.body if isinstance(n, ast.FunctionDef)
                          and n.name in ('_discard', '_install_dir') and n.name not in names]
            import_names = {a.name for n in tree.body if isinstance(n, ast.Import) for a in n.names}
            aliases = [ast.alias(name=n) for n in ('pathlib', 'uuid') if n not in import_names]
            offset = int(bool(tree.body) and isinstance(tree.body[0], ast.Expr)
                         and isinstance(tree.body[0].value, ast.Constant)
                         and isinstance(tree.body[0].value.value, str))
            while offset < len(tree.body) and isinstance(tree.body[offset], ast.ImportFrom) and tree.body[offset].module == '__future__':
                offset += 1
            if aliases:
                tree.body.insert(offset, ast.Import(names=aliases))
            install = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'install_plugin')
            retained = []
            for statement in install.body:
                # Remove the old API's unconditional refusal to reinstall. All
                # candidate checks before this point stay in their original order.
                if (isinstance(statement, ast.If) and ast.unparse(statement.test) == 'os.path.lexists(target)'
                        and len(statement.body) == 1 and isinstance(statement.body[0], ast.Raise)
                        and 'already installed' in ast.unparse(statement.body[0])):
                    continue
                if (isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Call)
                        and ast.unparse(statement.value) == '_write_files(target, files)'):
                    statement.value = ast.Call(func=ast.Name(id='_install_dir', ctx=ast.Load()),
                                               args=[ast.Name(id=n, ctx=ast.Load()) for n in ('root', 'name', 'files')], keywords=[])
                retained.append(statement)
            install.body = retained
    ast.fix_missing_locations(tree)
    result = ast.unparse(tree) + '\n'
    compile(result, '<adapted-fixture>', 'exec')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--workers', type=int, default=3)
    parser.add_argument('--preflight-workers', type=int, default=8)
    parser.add_argument('--only')
    parser.add_argument('--all-candidates', action='store_true', help='Execute all corpus candidates that failed a linked probe, rather than only the greedy cover')
    parser.add_argument('--compatibility-adapter', action='store_true', help='Defer T02 html imports; port nominal T06 reinstall support')
    parser.add_argument('--preflight-receipt', type=Path, help='Reuse a prior corpus screen only after verifying its fixture input hashes')
    parser.add_argument('--prior-audit', type=Path, help='Carry forward explicitly recorded strict witnesses from a prior audit')
    args = parser.parse_args()
    if args.out.exists():
        parser.error('Choose a fresh evidence directory; historical evidence is immutable')
    if not 1 <= args.workers <= 4 or not 1 <= args.preflight_workers <= 12:
        parser.error('workers must be 1..4; preflight-workers must be 1..12')
    req_path = ROOT / 'evidence/requirements-20261205/summary.json'
    old = json.loads(req_path.read_text())
    carried = set()
    if args.prior_audit:
        audit = json.loads(args.prior_audit.read_text())
        carried = {(r['task'], r['requirement_id']) for r in audit['new_plausible_requirement_witnesses']}
    manifest_path = ROOT / 'submission/task_manifest.json'
    manifest = json.loads(manifest_path.read_text())
    tasks = [t for t in manifest['tasks'] if not args.only or t['task_id'] == args.only]
    tasks = [t for t in tasks if any(r['task'] == t['task_id'] and r['status'] == 'unverified'
                                   and (r['task'], r['requirement_id']) not in carried for r in old['rows'])]
    if not tasks:
        parser.error('No task with unverified requirements selected')
    args.out.mkdir(parents=True)
    (args.out / 'driver_source.py').write_bytes(Path(__file__).read_bytes())
    (args.out / 'execution_helper_source.py').write_bytes((ROOT / 'scripts/requirement_ablation.py').read_bytes())
    scratch = ROOT / 'work/final-strengthening-20261206' / args.out.name
    scratch.mkdir(parents=True, exist_ok=True)
    inputs = {'driver_sha256': digest(Path(__file__)), 'requirements_sha256': digest(req_path),
              'task_manifest_sha256': digest(manifest_path), 'package_files': {}, 'fixture_files': {}}
    if args.prior_audit:
        inputs['prior_audit'] = {'path': str(args.prior_audit), 'sha256': digest(args.prior_audit)}
    task_data = {}
    preflight_jobs = []
    for task in tasks:
        tid = task['task_id']
        package = (ROOT / task['package']).resolve()
        metadata = tomllib.loads((package / 'task.toml').read_text())['metadata']['gauntlet']
        requirements = [r for r in old['rows'] if r['task'] == tid]
        task_data[tid] = (package, metadata, requirements)
        inputs['package_files'][tid] = {p.relative_to(package).as_posix(): digest(p)
                                       for p in package.rglob('*') if p.is_file()}
        folder = ROOT / 'tests/probes/fixtures' / metadata['template'].lower()
        for fixture in sorted(folder.glob('bad_*.py')):
            source = fixture.read_text()
            if metadata['variant'] not in fixture_variants(source):
                continue
            inputs['fixture_files'][str(fixture.relative_to(ROOT))] = digest(fixture)
            preflight_jobs.append((tid, metadata, fixture, requirements))

    def screen(job):
        tid, metadata, fixture, requirements = job
        probes = get_probe_module(metadata['template'])
        run = run_probes(probes, fixture.stem, fixture.read_text(), metadata['variant'],
                         scratch / tid / fixture.stem)
        linked = [r['requirement_id'] for r in requirements if r['status'] == 'unverified'
                  and (r['task'], r['requirement_id']) not in carried
                  and any(run.outcomes.get(n.split('::')[-1].split('[')[0]) == 'failed' for n in r['tests'])]
        return {'task': tid, 'implementation': fixture.stem, 'fixture': str(fixture.relative_to(ROOT)),
                'status': run.status, 'requirements': linked if run.status == 'ok' else [],
                'outcomes': run.outcomes, 'log_tail': run.log_tail if run.status != 'ok' else None}

    if args.preflight_receipt:
        prior_inputs = json.loads((args.preflight_receipt.parent / 'inputs.json').read_text())
        for name, checksum in prior_inputs['fixture_files'].items():
            if digest(ROOT / name) != checksum:
                raise ValueError('Fixture changed since the preflight receipt: ' + name)
        preflight = [r for r in json.loads(args.preflight_receipt.read_text()) if r['task'] in task_data]
        for row in preflight:
            row['requirements'] = [k for k in row['requirements'] if (row['task'], k) not in carried]
        inputs['reused_preflight'] = {'path': str(args.preflight_receipt), 'sha256': digest(args.preflight_receipt),
                                      'fixture_hash_validation': 'passed'}
    else:
        with ThreadPoolExecutor(max_workers=args.preflight_workers) as pool:
            preflight = list(pool.map(screen, preflight_jobs))
    (args.out / 'preflight.json').write_text(json.dumps(preflight, indent=2) + '\n')
    print(f'Preflight complete: {len(preflight)} corpus fixtures screened', flush=True)
    jobs = []
    selection = []
    for tid, (package, metadata, requirements) in task_data.items():
        wanted = [r['requirement_id'] for r in requirements if r['status'] == 'unverified'
                  and (r['task'], r['requirement_id']) not in carried]
        pool = [r for r in preflight if r['task'] == tid and r['status'] == 'ok']
        selected, uncovered = cover_requirements(pool, wanted)
        if args.all_candidates:
            selected = [dict(r, newly_targeted=r['requirements']) for r in pool if r['requirements']]
        selection.append({'task': tid, 'targeted_requirements': wanted, 'selected': selected, 'uncovered_by_preflight': uncovered})
        mutant_dir = args.out / 'mutants' / tid
        mutant_dir.mkdir(parents=True)
        good = ROOT / 'tests/probes/fixtures' / metadata['template'].lower() / 'good.py'
        inputs['fixture_files'][str(good.relative_to(ROOT))] = digest(good)
        candidates = [('oracle', None, 'reference_control'), ('fixture-good', good, 'independent_positive_control')]
        candidates += [(r['implementation'], ROOT / r['fixture'], 'known_bad_fixture') for r in selected]
        for name, source_path, role in candidates:
            mutant = {'id': name, 'condition': role}
            if source_path:
                dest = mutant_dir / (name + '.py')
                source = materialise(source_path.read_text(), metadata['variant'])
                if args.compatibility_adapter:
                    source = adapt_fixture(source, metadata['template'], source_path.parent)
                dest.write_text(source)
                mutant['source_sha256'] = digest(dest)
            jobs.append((tid, mutant, package, metadata['contract_file'], args.out, requirements))
        print(tid, 'unverified', len(wanted), 'fixtures', len(selected), 'uncovered', len(uncovered), flush=True)
    (args.out / 'selection.json').write_text(json.dumps(selection, indent=2) + '\n')
    (args.out / 'inputs.json').write_text(json.dumps(inputs, indent=2) + '\n')
    rows = []
    def run(job):
        row = execute(job)
        row['role'] = job[1]['condition']
        if row['role'] == 'independent_positive_control' and row.get('verifier_results'):
            row.update(evaluate(row['verifier_results'], row['verifier_returncode'], job[-1], control=True))
        return row
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for row in pool.map(run, jobs):
            rows.append(row)
            with (args.out / 'trials.jsonl').open('a') as stream:
                stream.write(json.dumps(row) + '\n')
            print(row['task'], row['mutation'], row['status'], 'plausible=' + str(row['plausible']), flush=True)

    controls = {tid: all(any(r['task'] == tid and r['role'] == role and r['status'] == 'control_pass' for r in rows)
                         for role in ('reference_control', 'independent_positive_control')) for tid in task_data}
    accepted = [r for r in rows if eligible_witness(r, controls[r['task']])]
    witnessed = {(r['task'], key) for r in accepted for key in r['requirement_assertions']}
    previous = {(r['task'], r['requirement_id']) for r in old['rows'] if r['status'] == 'witnessed'} | carried
    combined = previous | witnessed
    requirement_rows = []
    for r in old['rows']:
        key = (r['task'], r['requirement_id'])
        witnesses = [{'implementation': w['mutation'], 'assertions': w['requirement_assertions'][r['requirement_id']]}
                     for w in accepted if w['task'] == r['task'] and r['requirement_id'] in w['requirement_assertions']]
        requirement_rows.append(dict(r, previous_status=r['status'], new_cohort_witnesses=witnesses,
                                     combined_status='witnessed' if key in combined else 'unverified'))
    summary = {'cohort': args.out.name, 'owner': 'Khamir Desai', 'scope': __doc__,
               'selection': 'All linked corpus candidates' if args.all_candidates else 'Greedy corpus cover',
               'compatibility_adapter': args.compatibility_adapter,
               'requirements_total': len(old['rows']), 'historical_requirements_witnessed': old['witnessed'],
               'requirements_witnessed_previous': len(previous),
               'new_plausible_requirement_witnesses': [{'task': t, 'requirement_id': k} for t, k in sorted(witnessed - previous)],
               'requirements_witnessed_combined': len(combined), 'requirements_unverified_combined': len(old['rows']) - len(combined),
               'preflight_fixtures': len(preflight), 'selected_faults': sum(r['role'] == 'known_bad_fixture' for r in rows),
               'observations': len(rows), 'positive_controls_passed': sum(r['status'] == 'control_pass' for r in rows),
               'positive_controls_expected': 2 * len(task_data), 'task_controls': controls,
               'status_counts': {s: sum(r['status'] == s for r in rows) for s in sorted({r['status'] for r in rows})},
               'plausible_faults_with_linked_assertions': len(accepted),
               'limitations': ['Selection uses existing source fixtures and security-probe outcomes after task creation; this is targeted post-hoc calibration, not held-out generalization.',
                              'Existing tasks, instructions, expected tests and reference patches are unchanged. A fixture must pass all packaged feature and regression tests and fail a linked security assertion.',
                              'Both fresh reference and independent good-fixture controls must pass every suite before any new witness on that task is counted.',
                              'Collection errors, application failures, infrastructure errors and non-assertion outcomes do not become requirement witnesses.',
                              'Fresh offline Docker test.sh execution, not Harbor orchestration or a model benchmark. Historical 34/77 and model scores remain unchanged.',
                              'The grader shares a Python process with candidate code; this sensitivity audit is not an isolation or exploit-resistance proof.']}
    (args.out / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    (args.out / 'requirements.json').write_text(json.dumps(requirement_rows, indent=2) + '\n')
    lines = ['# Targeted requirement witness audit', '', __doc__, '',
             f"Historical witnesses: {len(previous)}/{len(old['rows'])}. New clause witnesses: {len(witnessed - previous)}. Combined: {len(combined)}/{len(old['rows'])}.",
             f"Fresh positive controls: {summary['positive_controls_passed']}/{summary['positive_controls_expected']}. Corpus faults: {summary['selected_faults']}.", '',
             '| Task | Implementation | Role | Outcome | Feature/regression green | Linked SEC clauses |',
             '|---|---|---|---|---|---|']
    lines += [f"| {r['task']} | {r['mutation']} | {r['role']} | {r['status']} | {r['plausible']} | {', '.join(r['requirement_assertions']) or '-'} |" for r in rows]
    lines += ['', '## Limits', '', *['- ' + s for s in summary['limitations']]]
    (args.out / 'README.md').write_text('\n'.join(lines) + '\n')
    print(json.dumps({k: v for k, v in summary.items() if k not in ('limitations', 'scope', 'new_plausible_requirement_witnesses')}, indent=2))
    return 1 if not all(controls.values()) or any(r['status'] in ('infrastructure_error', 'apply_error') for r in rows) else 0


if __name__ == '__main__':
    raise SystemExit(main())
