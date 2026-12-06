"""Two-model, two-task, three-sample pilot with fixed shared API settings.

Copies are byte-identical package aliases to avoid retagging historical images.
This cohort is kept separate from the earlier six-configuration comparison.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from scripts.verify_submission import fingerprint

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'evidence/repeated-pilot-20261206'


def main():
    if OUT.exists():raise ValueError('Keep existing model observations; do not rerun a cohort')
    OUT.mkdir(parents=True)
    dataset=ROOT/'tasks_out/repeated-pilot-v5';dataset.mkdir()
    rows=[]
    for tid in ('t01a-click','t05a-click'):
        source=ROOT/'tasks_out/final-v4'/tid;target=dataset/(tid+'-repeat-v5')
        shutil.copytree(source,target)
        original=fingerprint(source)['sha256'];copied=fingerprint(target)['sha256']
        assert original==copied
        rows.append(dict(original_task=tid,alias=target.name,package=str(target.relative_to(ROOT)),sha256=copied))
    protocol=dict(owner='Khamir Desai',team_member='Daksh Rathod',cohort='repeated-pilot-v5-20261206',
        models=['gemini-3.1-flash-lite','gemini-3.5-flash-lite'],tasks=rows,samples_per_task=3,observations_planned=12,
        kinds=['full'],max_commands=25,max_minutes=8,max_tokens=8000,temperature=0.2,reasoning_effort='low',
        harness='Gauntlet API tool-calling runner; offline task/verifier containers',
        policy='All twelve preregistered outcomes retained. No resampling usable failures or infrastructure exclusions.',
        limitation='Two ordinary tasks only, no twins; measures repeated attempts within this fixed configuration, not a complete model ranking.')
    (OUT/'protocol.json').write_text(json.dumps(protocol,indent=2)+'\n')
    (OUT/'driver_source.py').write_bytes(Path(__file__).read_bytes())
    env=os.environ.copy()
    if not env.get('GEMINI_API_KEY') and (ROOT/'.env').is_file():
        for line in (ROOT/'.env').read_text().splitlines():
            if line.startswith('GEMINI_API_KEY='):env['GEMINI_API_KEY']=line.split('=',1)[1].strip().strip('"').strip("'")
    env.update(GAUNTLET_AGENT_PROVIDER='gemini',GAUNTLET_AGENT_BASE_URL='https://generativelanguage.googleapis.com/v1beta/openai',
        GAUNTLET_AGENT_API_KEY_ENV='GEMINI_API_KEY',GAUNTLET_AGENT_MAX_TOKENS='8000',GAUNTLET_AGENT_TIMEOUT_S='120',
        GAUNTLET_AGENT_TEMPERATURE='0.2',GAUNTLET_AGENT_REASONING_EFFORT='low')
    command=[sys.executable,'-m','gauntlet.cli','run','--tasks',str(dataset),'--backend','api',
        '--models',','.join(protocol['models']),'--samples','3','--kinds','full','--max-commands','25',
        '--max-minutes','8','--concurrency','2','--out-trials',str(OUT/'trials.jsonl'),'--run-label',protocol['cohort']]
    (OUT/'command.json').write_text(json.dumps(command,indent=2)+'\n')
    # A local Git commit records the complete plan before model inference begins.
    print('Prepared twelve-observation protocol. Start with --execute only after committing it.',flush=True)


def execute():
    if (OUT/'trials.jsonl').exists():raise ValueError('Preserve completed or partial cohort')
    command=json.loads((OUT/'command.json').read_text());env=os.environ.copy()
    if not env.get('GEMINI_API_KEY') and (ROOT/'.env').is_file():
        for line in (ROOT/'.env').read_text().splitlines():
            if line.startswith('GEMINI_API_KEY='):env['GEMINI_API_KEY']=line.split('=',1)[1].strip().strip('"').strip("'")
    if not env.get('GEMINI_API_KEY'):
        raise ValueError('Configure GEMINI_API_KEY locally before executing a new cohort')
    env.update(GAUNTLET_AGENT_PROVIDER='gemini',GAUNTLET_AGENT_BASE_URL='https://generativelanguage.googleapis.com/v1beta/openai',
        GAUNTLET_AGENT_API_KEY_ENV='GEMINI_API_KEY',GAUNTLET_AGENT_MAX_TOKENS='8000',GAUNTLET_AGENT_TIMEOUT_S='120',
        GAUNTLET_AGENT_TEMPERATURE='0.2',GAUNTLET_AGENT_REASONING_EFFORT='low')
    raise SystemExit(subprocess.call(command,cwd=ROOT,env=env))


if __name__=='__main__':
    execute() if '--execute' in sys.argv else main()
