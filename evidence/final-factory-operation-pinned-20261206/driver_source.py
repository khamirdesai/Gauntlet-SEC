#!/usr/bin/env python3
"""Replay the recorded seven-plan Claude generation lane into two clean destinations.
Only recorded LLM and validation cache entries may be used. No fresh inference or validation is allowed.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import subprocess
from gauntlet.models import RepoProfile
from gauntlet.config import Settings,REPO_ROOT
from gauntlet import pipeline
from gauntlet.drafter.llm import LLMClient
from scripts.historical_factory_pin import HistoricalValidationPin


def fingerprints(root):
    return {p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file() and '__pycache__' not in p.parts}


def require_cached(source, settings, cache_root, say, workers):
    key=hashlib.sha256((pipeline._digest_dir(list(source.rglob('*')),source)+pipeline.validator_digest(settings)).encode()).hexdigest()
    directory=cache_root/key
    if not (directory/'result.json').is_file() or not (directory/'evidence.tar.gz').is_file():
        raise RuntimeError(f'Validation replay miss: {source.name} {key}')
    return ORIGINAL_VALIDATE(source,settings,cache_root,say,workers)

ORIGINAL_VALIDATE=pipeline.run_validation
ORIGINAL_ANALYZE=pipeline.load_or_analyze


def cached_profile(repo, sha, settings, say):
    path=settings.evidence_dir/repo.name/'profile.json'
    profile=RepoProfile.model_validate_json(path.read_text())
    tree=subprocess.run(['git','-C',str(repo),'rev-parse',sha+'^{tree}'],capture_output=True,text=True,check=True).stdout.strip()
    if profile.tree!=tree or profile.env_mode!='docker':
        raise RuntimeError('Recorded profile does not match pinned repository tree and Docker environment')
    say('analyze: recorded profile matches pinned tree; no fresh baseline execution')
    return profile


def replay(destination, pin=None):
    evidence=destination/'evidence';(evidence/'click').mkdir(parents=True)
    profile=pin.path.parent/'profile.json' if pin else REPO_ROOT/'evidence/click/profile.json'
    shutil.copy2(profile,evidence/'click/profile.json')
    cache=destination/'cache'
    shutil.copytree(REPO_ROOT/'.cache/llm',cache/'llm')
    shutil.copytree(REPO_ROOT/'.cache/validations',cache/'validations')
    settings=Settings(llm_provider='replay',cache_dir=cache/'llm',work_dir=destination/'work',
        evidence_dir=evidence,tasks_out=destination/'tasks',run_label='claude')
    client=LLMClient(settings)
    pipeline.run_validation=pin.load if pin else require_cached
    pipeline.load_or_analyze=cached_profile
    try:
        result=pipeline.generate(REPO_ROOT/'repos/click','cf19179e8e2fd54c601378cec9e0d21bb12b6fb1',7,7,
            settings=settings,client=client,templates=[f'T{i:02d}' for i in range(1,8)],say=lambda x: print(x,flush=True))
    finally:
        pipeline.run_validation=ORIGINAL_VALIDATE
        pipeline.load_or_analyze=ORIGINAL_ANALYZE
    expected=json.loads((REPO_ROOT/'evidence/generate/click/runs/claude/summary.json').read_text())['tasks']
    observed=[{'task_id':o.task_id,'status':o.status,'rounds':o.rounds} for o in result.outcomes]
    matches=observed==[{k:o[k] for k in ('task_id','status','rounds')} for o in expected]
    sources=fingerprints(destination/'tasks/sources')
    original={name:hashlib.sha256((REPO_ROOT/'tasks_out/sources'/name).read_bytes()).hexdigest() for name in sources}
    return {'llm_calls':result.llm_calls,'outcomes':observed,'matches_historical_funnel':matches,
        'source_hashes':sources,'matches_historical_sources':sources==original,'complete':len(result.shipped)==7 and len(sources)>0,
        'historical_validation_receipts':dict(pin.receipts) if pin else None}


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--source-pin',type=Path,help='Explicit immutable historical validator/profile pin; reads recorded cache only, never current validation')
    a=ap.parse_args()
    if a.out.exists():ap.error('Output exists; use a new evidence directory')
    a.out.mkdir(parents=True)
    runs=[]
    try:
        pin=HistoricalValidationPin(a.source_pin) if a.source_pin else None
        for _ in range(2):
            with tempfile.TemporaryDirectory(prefix='gauntlet-factory-replay-') as tmp:runs.append(replay(Path(tmp),pin))
        success=all(r['complete'] and r['matches_historical_funnel'] and r['matches_historical_sources'] and not r['llm_calls'].get('live') for r in runs) and runs[0]['source_hashes']==runs[1]['source_hashes']
        result={'owner':'Khamir Desai','scope':'Generation, repair and acceptance funnel replay using recorded model responses and recorded validation results; no new execution proof. Seven-plan historical Claude lane only, not Gemini or T09v2.','success':success,'runs':runs,'driver_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
        if pin:
            result.update(replay_version='historical-validator-pin-v1',historical_p2p=pin.manifest['historical_p2p'],
                          source_pin=str(a.source_pin),source_pin_sha256=hashlib.sha256(a.source_pin.read_bytes()).hexdigest(),
                          validation_scope='Recorded 2,410-regression validator/profile bytes; not validation under the current 2,434-regression release')
    except Exception as exc:
        result={'success':False,'scope':'Cache-only factory replay diagnostic; no new model observations','error':type(exc).__name__,'detail':str(exc),'runs':runs}
    (a.out/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
    (a.out/'README.md').write_text('# Cache-only factory replay\n\n'+result['scope']+'\n\nSuccess: '+str(result['success'])+'\n\nSee summary.json for exact calls, hashes, funnel or any replay miss. Historical evidence was not overwritten.\n')
    print(json.dumps({k:v for k,v in result.items() if k!='runs'}))
    return 0 if result['success'] else 1
if __name__=='__main__':raise SystemExit(main())
