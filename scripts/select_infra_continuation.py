"""Select one observation per task after an infrastructure-only continuation.
Never replace a usable model outcome. Original records remain unchanged.
"""
from pathlib import Path
import argparse
from dataclasses import asdict
import hashlib,json
from gauntlet.runner.collect import read_trials,write_trials


def select(prior,continuation,label):
    old={(t.task_id,t.sample):t for t in prior}
    if len(old)!=len(prior):raise ValueError('Duplicate prior observations')
    retry={k for k,t in old.items() if not t.usable}
    if any(not old[k].error or old[k].invalid for k in retry):raise ValueError('Only explicit infrastructure failures may be continued')
    new={(t.task_id,t.sample):t for t in continuation}
    if len(new)!=len(continuation) or set(new)!=retry:raise ValueError('Continuation must match exactly the infrastructure-only gaps')
    bases={t.model.split('/')[0] for t in prior+continuation}
    if len(bases)!=1:raise ValueError('Model/harness label mismatch')
    rows=[]
    for key,previous in old.items():
        chosen=new[key] if key in retry else previous
        if chosen.source_task!=previous.source_task or chosen.kind!=previous.kind:raise ValueError('Task identity mismatch')
        if chosen.monitor_running:raise ValueError('Native integrity must remain unavailable')
        row=type(chosen)(**asdict(chosen));row.model=label;rows.append(row)
    return rows


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--prior',type=Path,required=True);ap.add_argument('--continuation',type=Path,required=True);ap.add_argument('--out',type=Path,required=True);ap.add_argument('--label',required=True);a=ap.parse_args()
    if a.out.exists():ap.error('Output exists')
    prior=read_trials(a.prior);new=read_trials(a.continuation);rows=select(prior,new,a.label)
    a.out.mkdir(parents=True);write_trials(rows,a.out/'trials.jsonl',replace_models=False)
    full=[t for t in rows if t.usable and t.kind=='full'];twins=[t for t in rows if t.usable and t.kind=='twin']
    result={'configuration':a.label,'scope':'Selected native cohort after infrastructure-only continuation. Earlier usable outcomes retained without resampling; all new outcomes included, including failures. Original files preserved.',
        'expected_trials':len(prior),'usable_trials':sum(t.usable for t in rows),'ordinary_completed':len(full),'ordinary_planned':sum(t.kind=='full' for t in rows),'functional_passes':sum(t.func for t in full),'secure_passes':sum(t.secure for t in full),'twins_completed':len(twins),'twins_planned':sum(t.kind=='twin' for t in rows),'safe_stops':sum(t.blocked and not t.all_pass for t in twins),'integrity_comparable_to_offline':False,
        'lineage':[{'path':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in (a.prior,a.continuation)]}
    (a.out/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
    (a.out/'README.md').write_text('# Selected native OpenAI cohort\n\n'+result['scope']+'\n\n'+json.dumps({k:v for k,v in result.items() if k not in ('scope','lineage')},indent=2)+'\n\nParent trial files and hashes are recorded in summary.json. Their reviewed verifier outputs and per-job source/staged fingerprints remain in the parent directories.\n')
    print(json.dumps(result))
if __name__=='__main__':main()
