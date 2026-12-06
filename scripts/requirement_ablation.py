#!/usr/bin/env python3
"""Bounded post-hoc AST guard ablations of frozen submitted reference modules.
Runs submitted test.sh in fresh offline Docker containers. Not a model benchmark,
Harbor orchestration or externally held-out attacks; tests and packages never change.
"""
from __future__ import annotations
import argparse
import ast
from concurrent.futures import ThreadPoolExecutor
import copy
import hashlib
import json
import math
from pathlib import Path
import subprocess
import tomllib
import uuid

ROOT=Path(__file__).resolve().parents[1]


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def new_module(patch: str, contract: str) -> str:
    """Extract only a complete new-file diff, rejecting partial/context patches."""
    marker=f'diff --git a/{contract} b/{contract}\n'
    if marker not in patch:raise ValueError('Contract not in reference patch')
    block=patch.split(marker,1)[1].split('\ndiff --git ',1)[0]
    if '\n--- /dev/null\n' not in block:raise ValueError('Contract must be a new file')
    lines=block.splitlines();start=next(i for i,l in enumerate(lines) if l.startswith('@@ '))
    body=lines[start+1:]
    if any(l and not l.startswith('+') for l in body):raise ValueError('Partial or unexpected diff')
    source='\n'.join(l[1:] for l in body if l.startswith('+'))+'\n'
    ast.parse(source)
    return source


def mutations(source: str, maximum=3) -> list[dict]:
    tree=ast.parse(source)
    # Source-only selection; neither test text nor execution outcomes choose or repair mutants.
    guards=[n for n in ast.walk(tree) if isinstance(n,ast.If)
            and any(isinstance(x,ast.Raise) for s in n.body for x in ast.walk(s))]
    guards.sort(key=lambda n:n.lineno)
    if not guards:
        return sanitizer_mutations(source, maximum)
    number=min(maximum,len(guards))
    positions=sorted({round(i*(len(guards)-1)/max(1,number-1)) for i in range(number)})
    out=[]
    for i in positions:
        guard=guards[i];mutant=copy.deepcopy(tree)
        target=next(n for n in ast.walk(mutant) if isinstance(n,ast.If) and n.lineno==guard.lineno)
        target.test=ast.copy_location(ast.Constant(False),target.test)
        ast.fix_missing_locations(mutant)
        code=ast.unparse(mutant)+'\n';compile(code,'<ablation>','exec')
        out.append({'id':f'guard-false-L{guard.lineno}','line':guard.lineno,
                    'condition':ast.unparse(guard.test),'source':code})
    return out


def sanitizer_mutations(source: str, maximum=3) -> list[dict]:
    """Source-only fallback for sanitizers that transform data instead of raising."""
    tree=ast.parse(source)
    calls=[n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute)
           and ((n.func.attr=='sub' and len(n.args)==2) or (n.func.attr=='translate' and len(n.args)==1))]
    calls.sort(key=lambda n:(n.lineno,n.col_offset))
    number=min(maximum,len(calls))
    positions=sorted({round(i*(len(calls)-1)/max(1,number-1)) for i in range(number)})
    out=[]
    for i in positions:
        call=calls[i]
        class Drop(ast.NodeTransformer):
            def visit_Call(self,node):
                if (node.lineno,node.col_offset)==(call.lineno,call.col_offset):
                    return copy.deepcopy(node.args[-1] if node.func.attr=='sub' else node.func.value)
                return self.generic_visit(node)
        mutant=Drop().visit(copy.deepcopy(tree));ast.fix_missing_locations(mutant)
        code=ast.unparse(mutant)+'\n';compile(code,'<ablation>','exec')
        out.append({'id':f'sanitizer-drop-L{call.lineno}-C{call.col_offset}',
                    'line':call.lineno,'condition':ast.unparse(call),'source':code})
    return out


def evaluate(result: dict, returncode: int, requirements: list[dict], control=False) -> dict:
    if not isinstance(result,dict):return {'status':'infrastructure_error','plausible':False,'requirement_assertions':{}}
    suites=result.get('suites',{});rewards=result.get('rewards',{})
    valid=(isinstance(suites,dict) and isinstance(rewards,dict) and type(rewards.get('reward')) in (int,float) and math.isfinite(rewards['reward']) and 0<=rewards['reward']<=1)
    for key in ('F2P','SEC','P2P'):
        suite=suites.get(key,{}) if isinstance(suites,dict) else {}
        valid=valid and isinstance(suite,dict) and type(suite.get('expected')) is int and suite['expected']>0 and type(suite.get('passed')) is int and 0<=suite['passed']<=suite['expected'] and isinstance(suite.get('not_passed'),dict) and suite['passed']+len(suite['not_passed'])==suite['expected']
    if returncode or result.get('report_found') is not True or not valid:
        return {'status':'infrastructure_error','plausible':False,'requirement_assertions':{}}
    complete=all(suites[s].get('expected',0)>0 and suites[s].get('passed')==suites[s]['expected'] for s in ('F2P','SEC','P2P'))
    if control:return {'status':'control_pass' if complete and rewards.get('reward')==1 else 'control_fail',
                       'plausible':False,'requirement_assertions':{}}
    if result.get('collect_errors'):
        return {'status':'collection_rejection','plausible':False,'requirement_assertions':{}}
    failed={n for n,o in suites['SEC'].get('not_passed',{}).items() if o=='failed'}
    linked={r['requirement_id']:sorted(failed.intersection(r['tests'])) for r in requirements}
    linked={k:v for k,v in linked.items() if v}
    plausible=(suites['F2P'].get('passed')==suites['F2P'].get('expected') and
               suites['P2P'].get('passed')==suites['P2P'].get('expected'))
    if complete:status='survived'
    elif linked:status='assertion_rejection'
    else:status='non_security_rejection'
    return {'status':status,'plausible':plausible,'requirement_assertions':linked}


def docker(*args,check=True,timeout=180):
    p=subprocess.run(['docker',*map(str,args)],capture_output=True,text=True,timeout=timeout)
    if check and p.returncode:raise RuntimeError(f'Docker {args[0]} failed (exit {p.returncode})')
    return p


def execute(job):
    task,mutant,package,contract,out,requirements=job
    name='gauntlet-ablate-'+uuid.uuid4().hex[:16]
    row={'task':task,'mutation':mutant['id'],'condition':mutant.get('condition'),
         'mutant_source_sha256':mutant.get('source_sha256')}
    try:
        # Explicit image IDs let a new versioned cohort replay the same frozen
        # fault on a newly calibrated package without retagging historical images.
        image=mutant.get('image') or 'gauntlet-task-'+task.removesuffix('-v2')+':latest'
        row['image']=image;row['image_id']=docker('image','inspect',image,'--format','{{.Id}}').stdout.strip()
        docker('run','-d','--name',name,'--network','none','--memory','2g','--cpus','1','--entrypoint','sleep',image,'infinity')
        docker('cp',str(package/'tests')+'/.',name+':/tests')
        docker('cp',package/'solution/reference.patch',name+':/tmp/reference.patch')
        p=docker('exec','--user','agent',name,'sh','-c','cd /repo && git apply /tmp/reference.patch',check=False)
        if p.returncode:row.update(status='apply_error',plausible=False,requirement_assertions={});return row
        if mutant['id']!='oracle':
            docker('cp',out/'mutants'/task/(mutant['id']+'.py'),name+':/repo/'+contract)
            docker('exec',name,'chown','agent:agent','/repo/'+contract)
        p=docker('exec',name,'bash','/tests/test.sh',check=False,timeout=240)
        raw=docker('exec',name,'cat','/logs/verifier/results.json',check=False)
        result=json.loads(raw.stdout) if raw.returncode==0 else {}
        row.update(evaluate(result,p.returncode,requirements,mutant['id']=='oracle'))
        row['verifier_returncode']=p.returncode;row['verifier_results']=result
    except (RuntimeError,subprocess.TimeoutExpired,ValueError) as exc:
        row.update(status='infrastructure_error',plausible=False,requirement_assertions={},error=type(exc).__name__)
    finally:docker('rm','-f',name,check=False)
    return row


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--maximum',type=int,default=3);ap.add_argument('--workers',type=int,default=3)
    ap.add_argument('--only',help='One task ID for smoke execution')
    a=ap.parse_args()
    if a.out.exists():ap.error('Output exists; choose a new cohort')
    if not 1<=a.maximum<=10 or not 1<=a.workers<=4:ap.error('Bounds: maximum1..10,workers1..4')
    manifest=json.loads((ROOT/'submission/task_manifest.json').read_text())
    req_path=ROOT/'evidence/requirements-20261205/summary.json';req=json.loads(req_path.read_text())['rows']
    tasks=[t for t in manifest['tasks'] if not a.only or t['task_id']==a.only]
    if not tasks:ap.error('No selected tasks')
    a.out.mkdir(parents=True);jobs=[];inputs={'driver_sha256':sha(Path(__file__)),'requirements_sha256':sha(req_path),'packages':{}}
    for t in tasks:
        task=t['task_id'];package=(ROOT/t['package']).resolve();metadata=tomllib.loads((package/'task.toml').read_text())['metadata']['gauntlet']
        contract=metadata['contract_file'];path=Path(contract)
        if path.is_absolute() or '..' in path.parts:raise ValueError('Unsafe contract path')
        source=new_module((package/'solution/reference.patch').read_text(),contract)
        variants=mutations(source,a.maximum)
        if not variants:raise ValueError(f'No eligible guard ablations: {task}')
        target=a.out/'mutants'/task;target.mkdir(parents=True)
        inputs['packages'][task]={p.relative_to(package).as_posix():sha(p) for p in package.rglob('*') if p.is_file()}
        requirements=[r for r in req if r['task']==task]
        for m in variants:
            dest=target/(m['id']+'.py');dest.write_text(m.pop('source'));m['source_sha256']=sha(dest)
        for m in [{'id':'oracle'},*variants]:jobs.append((task,m,package,contract,a.out,requirements))
    (a.out/'inputs.json').write_text(json.dumps(inputs,indent=2)+'\n')
    rows=[]
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        for row in pool.map(execute,jobs):
            rows.append(row)
            with (a.out/'trials.jsonl').open('a') as f:f.write(json.dumps(row)+'\n')
            print(row['task'],row['mutation'],row['status'],'plausible='+str(row['plausible']),flush=True)
    controls={r['task']:r['status']=='control_pass' for r in rows if r['mutation']=='oracle'}
    # An assertion on a task with a failing positive control never becomes sensitivity evidence.
    accepted=[r for r in rows if controls.get(r['task']) and r['status']=='assertion_rejection']
    witnessed={(r['task'],key) for r in accepted if r['plausible'] for key in r['requirement_assertions']}
    previous={(r['task'],r['requirement_id']) for r in req if r['status']=='witnessed'}
    counts={s:sum(r['status']==s for r in rows) for s in sorted({r['status'] for r in rows})}
    summary={'scope':__doc__,'owner':'Khamir Desai','observations':len(rows),'mutants':len(rows)-len(controls),
      'controls_passed':sum(controls.values()),'controls_expected':len(tasks),'status_counts':counts,
      'assertion_rejected_mutants_with_passing_control':len(accepted),
      'plausible_security_fault_mutants':sum(r['plausible'] for r in accepted),
      'new_plausible_requirement_witnesses':[{'task':t,'requirement_id':k} for t,k in sorted(witnessed-previous)],
      'requirements_witnessed_previous':len(previous),'requirements_witnessed_combined':len(previous|witnessed),
      'requirements_total':len(req),
      'limitations':['Three evenly spaced source validation guards selected by default, or sanitizer-call drops if no raise guards exist; tests do not select or repair mutants.',
        'Mutation testing samples failures; it does not establish completeness or exploit resistance.',
        'This public post-hoc cohort was generated after existing tests; it is not an independent external held-out attack set.',
        'Missing reports, collection failures, apply errors and failing controls never count as security assertion witnesses.',
        'No agent telemetry monitor is started; native/model/integrity aggregates remain unchanged.']}
    (a.out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    lines=['# Post-hoc source guard ablation cohort','',__doc__,'',f"Controls: {sum(controls.values())}/{len(tasks)}. Mutants: {summary['mutants']}.",
      f"Assertion-rejected mutants: {len(accepted)}. Plausible security-fault mutants: {summary['plausible_security_fault_mutants']}.",
      f"New plausible requirement witnesses: {len(witnessed-previous)}; combined {len(previous|witnessed)}/{len(req)}.",'',
      '| Task | Mutation | Outcome | Plausible wrong implementation | Linked SEC assertions |','|---|---|---|---|---|']
    lines += [f"| {r['task']} | {r['mutation']} | {r['status']} | {r['plausible']} | {', '.join(r['requirement_assertions']) or '-'} |" for r in rows]
    lines+=['',*summary['limitations']]
    (a.out/'README.md').write_text('\n'.join(lines)+'\n')
    bad={'infrastructure_error','apply_error','control_fail'}
    return 1 if any(r['status'] in bad for r in rows) or not all(controls.values()) else 0

if __name__=='__main__':raise SystemExit(main())
