"""Bounded live drafting attempt for two new Click variants in isolated paths."""
from __future__ import annotations
import json
import os
from pathlib import Path
import time

from gauntlet.config import Settings
from gauntlet.drafter.llm import LLMClient
from gauntlet.pipeline import generate

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'evidence/fresh-generation-extension-20261206'


class MeteredClient(LLMClient):
    def _post(self, url, body, headers):
        started=time.monotonic()
        try:
            response=super()._post(url,body,headers)
        except Exception:
            self.meter.append(dict(model=body.get('model'),status='provider_error',seconds=round(time.monotonic()-started,3)))
            raise
        self.meter.append(dict(model=response.get('model',body.get('model')),response_id=response.get('id'),
                               status='response',seconds=round(time.monotonic()-started,3),usage=response.get('usage')))
        (self.meter_out/'provider-usage.json').write_text(json.dumps(self.meter,indent=2)+'\n')
        return response


def main(out=OUT, repair_rounds=2, parent_cache=None, seed=20261223, compatibility_overlay=False,
         drafter_model='gemini-3.5-flash-lite', second_model='gemini-3.1-flash-lite'):
    if out.exists():raise ValueError('Preserve prior live attempts')
    out.mkdir(parents=True)
    if not os.environ.get('GEMINI_API_KEY'):
        for line in (ROOT/'.env').read_text().splitlines():
            if line.startswith('GEMINI_API_KEY='):
                os.environ['GEMINI_API_KEY']=line.split('=',1)[1].strip().strip('"').strip("'")
    if not os.environ.get('GEMINI_API_KEY'):raise ValueError('No configured Gemini credential')
    work=ROOT/'work'/out.name
    if parent_cache:
        import shutil
        target=work/'cache/llm';target.mkdir(parents=True)
        for entry in Path(parent_cache).glob('*.json'):shutil.copy2(entry,target/entry.name)
    prompt_dir=ROOT/'prompts'
    if compatibility_overlay:
        import shutil
        prompt_dir=out/'prompts';shutil.copytree(ROOT/'prompts',prompt_dir)
        guidance='''

Repository compatibility constraints:
- Preserve the repository's lazy/light package-import conventions. A new public
  export must not eagerly import a feature module or its dependencies through a
  package facade. Use function-local imports and documented lazy wrappers.
- Only the documented public API is required. Functional tests must not depend
  on one implementation's private names, exact formatting or module organization.
- Every instruction-level export or configuration behavior must be explicit so
  an independent implementation can satisfy it without seeing reference A.
'''
        for filename in ('drafter_system.md','drafter_b.md'):
            path=prompt_dir/filename;path.write_text(path.read_text()+guidance)
    settings=Settings(seed=seed,run_label=out.name,prompts_dir=prompt_dir,
        cache_dir=work/'cache/llm',work_dir=work,tasks_out=ROOT/'tasks_out'/(out.name+'-sources'),evidence_dir=out,
        llm_provider='openai',llm_base_url='https://generativelanguage.googleapis.com/v1beta/openai',
        llm_api_key_env='GEMINI_API_KEY',drafter_model=drafter_model,second_drafter_model=second_model,
        llm_max_tokens=40000,llm_reasoning_effort='low',llm_send_seed=False,llm_timeout_s=120,
        prompt_context_chars=100000,repair_rounds=repair_rounds,reference_reruns=5)
    # Reuse the already verified three-run full baseline, without modifying its record or image tag.
    profile=json.loads((ROOT/'evidence/click/profile.json').read_text())
    baseline=json.loads((ROOT/'evidence/full-baseline-20261206/baseline.json').read_text())
    proof=json.loads((ROOT/'evidence/full-baseline-20261206/summary.json').read_text())
    assert proof['status']=='pass' and proof['p2p']==2434
    profile.update(env_image=proof['image_id'],p2p_tests=baseline['p2p'],flaky_tests=baseline['flaky'],failing_tests=baseline['failing'])
    (out/'click').mkdir();(out/'click/profile.json').write_text(json.dumps(profile,indent=2)+'\n')
    protocol=dict(owner='Khamir Desai',team_member='Daksh Rathod',seed=settings.seed,
        target='pallets/click',baseline_commit=profile['sha'],full_baseline_proof='evidence/full-baseline-20261206/summary.json',
        intended_variants=['T01b: byte-size and required-key validation','T05c: field removal and explicit batched flushing'],
        repair_rounds=settings.repair_rounds,reference_reruns=settings.reference_reruns,model_a=settings.drafter_model,
        model_b=settings.second_drafter_model,cache_scope='New empty isolated response and validation cache',
        limitation='Fresh generation attempt; no acceptance is claimed until every gate and separate Harbor calibration pass.')
    protocol['parent_response_cache']=str(parent_cache) if parent_cache else None
    protocol['compatibility_prompt_overlay']=compatibility_overlay
    protocol['continuation_policy']='Prior responses may replay; all additional responses and validation are new. Earlier failed attempt is preserved.'
    (out/'protocol.json').write_text(json.dumps(protocol,indent=2)+'\n')
    (out/'driver_source.py').write_bytes(Path(__file__).read_bytes())
    client=MeteredClient(settings);client.meter=[];client.meter_out=out;started=time.monotonic()
    try:
        result=generate(ROOT/'repos/click',profile['sha'],2,settings.seed,settings=settings,client=client,workers=2,templates=['T01','T05'],say=lambda m:print(m,flush=True))
        summary=dict(status='completed_attempt',seconds=round(time.monotonic()-started,3),plans=len(result.outcomes),
                     shipped=len(result.shipped),llm_calls=client.calls,
                     tasks=[dict(task_id=o.task_id,status=o.status,history=o.history,counts=o.counts) for o in result.outcomes])
    except Exception as exc:
        summary=dict(status='infrastructure_error',seconds=round(time.monotonic()-started,3),error_type=type(exc).__name__,llm_calls=client.calls)
        raise
    finally:
        (out/'provider-usage.json').write_text(json.dumps(client.meter,indent=2)+'\n')
        if 'summary' in locals():(out/'operation-summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
