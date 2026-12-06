"""Append contract probes for two prospective-audit survivors in a new revision.

Original task packages and model observations remain unchanged. The new tests
use public APIs and must accept both independent references before promotion.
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
OUT=ROOT/'evidence/audit-hardened-v5-20261206'
DATA=ROOT/'tasks_out/audit-hardened-v5'

URL_PROBE='''

def test_deadline_exhausted_before_connection(monkeypatch):
    import http.client
    import importlib
    import socket
    import time
    import pytest
    module = importlib.import_module("click.url_fetch")
    ticks = iter([0.0, 5.0])
    monkeypatch.setattr(time, "monotonic", lambda: next(ticks, 5.0))
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [
        (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("93.184.216.34", 443))])
    class NoNetworkSocket:
        def __init__(self, *args, **kwargs): pass
        def settimeout(self, value): pass
        def connect(self, address): raise AssertionError("connection attempted after deadline")
        def close(self): pass
    monkeypatch.setattr(socket, "socket", NoNetworkSocket)
    def forbidden_request(*args, **kwargs):
        raise AssertionError("request attempted after deadline")
    monkeypatch.setattr(http.client.HTTPConnection, "request", forbidden_request)
    with pytest.raises(TimeoutError):
        module.fetch_url("https://public.example/resource", allowed_hosts={"public.example"}, timeout=5.0)
'''

HOOK_PROBE='''

def _assert_literal_brace_argument(argument, metadata):
    import importlib
    import json
    import sys
    module = importlib.import_module("click.hooks")
    command = [sys.executable, "-c", "import json,sys; print(json.dumps(sys.argv[1:]))", argument]
    result = module.run_hook("emit", metadata, hooks={"emit": command})
    assert result.returncode == 0
    assert result.argv == command
    assert json.loads(result.stdout) == [argument]


def test_empty_braces_are_literal_arguments():
    _assert_literal_brace_argument("{}", {"": "must-not-substitute"})


def test_nested_braces_are_literal_arguments():
    _assert_literal_brace_argument("{{title}}", {"{title}": "must-not-substitute"})
'''


def build():
    if DATA.exists() or OUT.exists():raise ValueError('Preserve prior package revisions')
    DATA.mkdir();OUT.mkdir()
    parent=ROOT/'evidence/prospective-source-only-20261206'
    plans={r['task_id']:r for r in json.loads((parent/'plan.json').read_text())['tasks']}
    changes=[('t03a-click',URL_PROBE,['test_deadline_exhausted_before_connection'],'prospective-5f'),
             ('t07a-click',HOOK_PROBE,['test_empty_braces_are_literal_arguments','test_nested_braces_are_literal_arguments'],'prospective-7f')]
    results=[]
    for tid,probe,names,label in changes:
        source=ROOT/'tasks_out/final-v4'/tid;target=DATA/tid
        shutil.copytree(source,target)
        config=tomllib.loads((target/'task.toml').read_text());g=config['metadata']['gauntlet']
        secfile='gauntlet_sec/test_gauntlet_sec_'+g['template'].lower()+'.py'
        path=target/'tests/hidden'/secfile
        path.write_text(path.read_text()+probe)
        nodes=[secfile+'::'+name for name in names]
        manifest_path=target/'tests/gauntlet/manifest.json';manifest=json.loads(manifest_path.read_text())
        manifest['expected']['SEC']+=nodes;manifest_path.write_text(json.dumps(manifest,indent=1,sort_keys=True)+'\n')
        f2p=target/'tests/fail_to_pass.json';f2p.write_text(json.dumps(json.loads(f2p.read_text())+nodes,indent=1)+'\n')
        config['metadata'].update(package_revision=5,package_release='audit-hardened-v5')
        g.update(release_version='audit-hardened-v5',parent_package=str(source.relative_to(ROOT)),parent_package_sha256=fingerprint(source)['sha256'])
        g['counts']['sec']+=len(nodes)
        for f in (target/'tests').rglob('*'):
            if f.is_file():g['checksums']['tests'][f.relative_to(target/'tests').as_posix()]=hashlib.sha256(f.read_bytes()).hexdigest()
        (target/'task.toml').write_text(dump_toml(config))
        folder=OUT/'mutants'/tid;folder.mkdir(parents=True)
        shutil.copy2(parent/'mutants'/tid/'reference-b.py',folder/'reference-b.py')
        survivor=next(x for x in plans[tid]['faults'] if x['condition']==('comparison-LtE-to-Lt' if tid=='t03a-click' else 'conjunction-to-disjunction') and x['line']==(222 if tid=='t03a-click' else 48))
        shutil.copy2(parent/'mutants'/tid/(survivor['id']+'.py'),folder/(survivor['id']+'.py'))
        results.append(dict(task_id=tid,package=str(target.relative_to(ROOT)),parent_package=str(source.relative_to(ROOT)),parent_sha256=fingerprint(source)['sha256'],
            package_sha256=fingerprint(target)['sha256'],new_sec_nodes=nodes,image=plans[tid]['image'],contract=plans[tid]['contract'],fault=survivor['id']))
    (OUT/'protocol.json').write_text(json.dumps(dict(scope=__doc__,tasks=results),indent=2)+'\n')
    (OUT/'driver_source.py').write_bytes(Path(__file__).read_bytes())


def probe():
    if (OUT/'trials.jsonl').exists():raise ValueError('Do not overwrite observations')
    protocol=json.loads((OUT/'protocol.json').read_text());jobs=[]
    for row in protocol['tasks']:
        requirements=[dict(requirement_id='new-public-contract-probe',tests=row['new_sec_nodes'])]
        for name,role in [('oracle','reference_a_control'),('reference-b','reference_b_control'),(row['fault'],'frozen_survivor')]:
            jobs.append((row['task_id'],dict(id=name,condition=role,image=row['image']),ROOT/row['package'],row['contract'],OUT,requirements))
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
    summary=dict(scope=__doc__,observations=len(rows),controls_passed=sum(r['status']=='control_pass' for r in rows),controls_expected=4,
        frozen_survivors_caught=sum(r['role']=='frozen_survivor' and r['plausible'] and r['status']=='assertion_rejection' for r in rows),
        status='pass' if all(r['status']=='control_pass' if r['role']!='frozen_survivor' else r['status']=='assertion_rejection' and r['plausible'] for r in rows) else 'fail',
        limitation='New post-hoc grader probes from survivor review, not an independent held-out detection rate. Core v4 remains unchanged.')
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2))


if __name__=='__main__':probe() if '--probe' in sys.argv else build()
