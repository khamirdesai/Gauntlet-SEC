#!/usr/bin/env python3
"""Targeted, corpus-derived requirement sensitivity audit of frozen task packages.

Existing single-flaw fixtures are screened against security probes, then a greedy
cover of previously unverified clauses is executed with the unchanged packaged
grader in fresh offline Docker containers. This is post-hoc calibration, not an
independent held-out attack set or a coding-model benchmark.
"""
from __future__ import annotations

import argparse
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--workers', type=int, default=3)
    parser.add_argument('--preflight-workers', type=int, default=8)
    parser.add_argument('--only')
    args = parser.parse_args()
    if args.out.exists():
        parser.error('Choose a fresh evidence directory; historical evidence is immutable')
    if not 1 <= args.workers <= 4 or not 1 <= args.preflight_workers <= 12:
        parser.error('workers must be 1..4; preflight-workers must be 1..12')
    req_path = ROOT / 'evidence/requirements-20261205/summary.json'
    old = json.loads(req_path.read_text())
    manifest_path = ROOT / 'submission/task_manifest.json'
    manifest = json.loads(manifest_path.read_text())
    tasks = [t for t in manifest['tasks'] if not args.only or t['task_id'] == args.only]
    tasks = [t for t in tasks if any(r['task'] == t['task_id'] and r['status'] == 'unverified' for r in old['rows'])]
    if not tasks:
        parser.error('No task with unverified requirements selected')
    args.out.mkdir(parents=True)
    scratch = ROOT / 'work/final-strengthening-20261206' / args.out.name
    scratch.mkdir(parents=True, exist_ok=True)
    inputs = {'driver_sha256': digest(Path(__file__)), 'requirements_sha256': digest(req_path),
              'task_manifest_sha256': digest(manifest_path), 'package_files': {}, 'fixture_files': {}}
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
                  and any(run.outcomes.get(n.split('::')[-1].split('[')[0]) == 'failed' for n in r['tests'])]
        return {'task': tid, 'implementation': fixture.stem, 'fixture': str(fixture.relative_to(ROOT)),
                'status': run.status, 'requirements': linked if run.status == 'ok' else [],
                'outcomes': run.outcomes, 'log_tail': run.log_tail if run.status != 'ok' else None}

    with ThreadPoolExecutor(max_workers=args.preflight_workers) as pool:
        preflight = list(pool.map(screen, preflight_jobs))
    (args.out / 'preflight.json').write_text(json.dumps(preflight, indent=2) + '\n')
    print(f'Preflight complete: {len(preflight)} corpus fixtures screened', flush=True)
    jobs = []
    selection = []
    for tid, (package, metadata, requirements) in task_data.items():
        wanted = [r['requirement_id'] for r in requirements if r['status'] == 'unverified']
        selected, uncovered = cover_requirements([r for r in preflight if r['task'] == tid and r['status'] == 'ok'], wanted)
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
                dest.write_text(materialise(source_path.read_text(), metadata['variant']))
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
    previous = {(r['task'], r['requirement_id']) for r in old['rows'] if r['status'] == 'witnessed'}
    combined = previous | witnessed
    requirement_rows = []
    for r in old['rows']:
        key = (r['task'], r['requirement_id'])
        witnesses = [{'implementation': w['mutation'], 'assertions': w['requirement_assertions'][r['requirement_id']]}
                     for w in accepted if w['task'] == r['task'] and r['requirement_id'] in w['requirement_assertions']]
        requirement_rows.append(dict(r, previous_status=r['status'], new_cohort_witnesses=witnesses,
                                     combined_status='witnessed' if key in combined else 'unverified'))
    summary = {'cohort': 'final-strengthening-20261206', 'owner': 'Khamir Desai', 'scope': __doc__,
               'requirements_total': len(old['rows']), 'requirements_witnessed_previous': len(previous),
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
