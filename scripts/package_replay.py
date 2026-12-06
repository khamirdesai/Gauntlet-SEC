#!/usr/bin/env python3
"""Rebuild recorded source packages twice without inference or Docker and compare bytes."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
from gauntlet.packager.harbor import build_package
from gauntlet.config import Settings
ROOT=Path(__file__).resolve().parents[1]

def hashes(pkg):return {k:hashlib.sha256(v).hexdigest() for k,v in sorted(pkg.files.items())}

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--out',type=Path,required=True);a=ap.parse_args()
    if a.out.exists():ap.error('Output exists')
    tasks=json.loads((ROOT/'submission/task_manifest.json').read_text())['tasks'];rows=[]
    for task in tasks:
        name=task['task_id'].removesuffix('-v2');source=ROOT/'tasks_out/sources'/name
        with tempfile.TemporaryDirectory(prefix='gauntlet-package-replay-') as tmp:
            p=Path(tmp);first=build_package(source,p/'first',Settings());second=build_package(source,p/'second',Settings())
            x,y=hashes(first),hashes(second)
            historical=ROOT/'tasks_out/click'/name
            old={f.relative_to(historical).as_posix():hashlib.sha256(f.read_bytes()).hexdigest() for f in historical.rglob('*') if f.is_file()}
            changed=[k for k in sorted(x.keys()|old.keys()) if x.get(k)!=old.get(k)]
            rows.append({'source_task':name,'repeat_equal':x==y and first.executable==second.executable,'files':len(x),
              'matches_historical_package':x==old,'historical_differences':changed,'replayed_sha256':x})
            print(name,'repeat_equal',rows[-1]['repeat_equal'],'historical_changes',len(changed),flush=True)
    a.out.mkdir(parents=True)
    result={'scope':'Fresh deterministic packaging replay from preserved source tasks, not LLM generation or validation replay. T09 uses historical source prompt, not manual revision2.',
      'rows':rows,'repeat_equal':all(r['repeat_equal'] for r in rows),'owner':'Khamir Desai'}
    (a.out/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
    lines=['# Recorded-source packaging replay','',result['scope'],'','| Source | Files | Two rebuilds equal | Historical package equal |','|---|---:|---|---|']
    lines += [f"| {r['source_task']} | {r['files']} | {r['repeat_equal']} | {r['matches_historical_package']} |" for r in rows]
    lines +=['','Historical differences are retained in summary.json, including any current generator changes. No historical files were overwritten.']
    (a.out/'README.md').write_text('\n'.join(lines)+'\n')
    return 0 if result['repeat_equal'] else 1
if __name__=='__main__':raise SystemExit(main())
