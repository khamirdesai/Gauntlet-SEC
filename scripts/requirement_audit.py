#!/usr/bin/env python3
"""Requirement-to-test traceability from recorded task runs, not a new evaluation."""
from pathlib import Path
import argparse
import hashlib
import json
import tomllib
from gauntlet.probes.base import get_probe_module
ROOT=Path(__file__).resolve().parents[1]


def assess(expected, runs, expected_f2p):
    def outcomes(r):return {v['nodeid']:v['outcome'] for v in r['results']}
    def feature_green(r):
        tests=[t for t in r['results'] if t['suite']=='F2P']
        return bool(expected_f2p) and len(set(expected_f2p))==len(expected_f2p) and len(tests)==len(expected_f2p) and \
            {t['nodeid'] for t in tests}==set(expected_f2p) and all(t['outcome']=='passed' for t in tests)
    references=[r for r in runs if r['role'] in ('reference_a','reference_b')]
    green=len(set(expected))==len(expected) and len(references)==2 and {r['role'] for r in references}=={'reference_a','reference_b'} and all(r['status']=='ok' and feature_green(r) and all(outcomes(r).get(n)=='passed' for n in expected) for r in references)
    witnesses=[]
    for r in runs:
        if r.get('cheater_kind')!='security' or r['status']!='ok':continue
        if not feature_green(r):continue
        killed=[n for n in expected if outcomes(r).get(n)=='failed']
        if killed:witnesses.append({'implementation':r['implementation'],'assertions':killed})
    return {'reference_a_and_b_pass':bool(expected) and green,'witnesses':witnesses,
            'status':'witnessed' if expected and green and witnesses else 'unverified'}


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--out',type=Path,required=True);a=ap.parse_args()
    if a.out.exists():ap.error('Output exists; choose a new evidence directory')
    tasks=json.loads((ROOT/'submission/task_manifest.json').read_text())['tasks'];rows=[];inputs={}
    for task in tasks:
        package=ROOT/task['package'];g=tomllib.loads((package/'task.toml').read_text())['metadata']['gauntlet']
        path=ROOT/'evidence'/g['source_task']/'kill_matrix.json';matrix=json.loads(path.read_text())
        inputs[str(path.relative_to(ROOT))]=hashlib.sha256(path.read_bytes()).hexdigest()
        probes=get_probe_module(g['template']);groups={}
        for probe in probes.for_variant(g['variant']):groups.setdefault(probe.requirement_for(g['variant']),[]).append(probe.id)
        for i,(requirement,names) in enumerate(groups.items(),1):
            nodes=[n for n in matrix['expected']['SEC'] if n.split('::')[-1].split('[')[0] in names]
            result=assess(nodes,matrix['runs'],matrix['expected']['F2P'])
            rows.append({'task':task['task_id'],'requirement_id':g['template']+f'-R{i:02d}',
                'requirement':requirement,'tests':nodes,'evidence':str(path.relative_to(ROOT)),
                'prompt_contains_sentence':' '.join(requirement.split()) in ' '.join((package/'instruction.md').read_text().split()),**result})
    a.out.mkdir(parents=True)
    summary={'scope':'Traceability and sensitivity audit of existing recorded runs; no new execution, no held-out ablation.',
      'owner':'Khamir Desai','requirements':len(rows),'witnessed':sum(r['status']=='witnessed' for r in rows),
      'unverified':sum(r['status']=='unverified' for r in rows),'source_sha256':inputs,'rows':rows}
    (a.out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    lines=['# Security requirement traceability','',summary['scope'],'',f"Witnessed: {summary['witnessed']}/{len(rows)}. Unverified: {summary['unverified']}.",'',
      'A witness is a wrong security implementation that passes all recorded feature tests and fails a linked security assertion. Both independent references must pass every linked test. Errors and missing tests never count as witnesses.',
      '', 'T09v2 links the historical execution of unchanged tests and reference code; its new prompt has separate nop/oracle proof. These published wrong implementations were available during repairs and are not held-out attacks.', '',
      '| Task | Requirement | Tests | Plausible wrong implementations | Status |','|---|---|---:|---|---|']
    for r in rows:
        witnesses=', '.join(w['implementation'] for w in r['witnesses']) or 'None recorded'
        lines.append(f"| {r['task']} | {r['requirement_id']}: {r['requirement'].replace('|','/')} | {len(r['tests'])} | {witnesses} | {r['status']} |")
    (a.out/'README.md').write_text('\n'.join(lines)+'\n')
    print(f"{summary['witnessed']}/{len(rows)} requirements witnessed; {summary['unverified']} unverified")
if __name__=='__main__':main()
