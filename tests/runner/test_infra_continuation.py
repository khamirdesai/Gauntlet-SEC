import pytest
from gauntlet.metrics.core import Trial
from scripts.select_infra_continuation import select


def row(task,*,error='',func=1):
    return Trial('codex:gpt/sample',task,task,'T01','a',0,'full',0,{'reward':func,'func':func,'sec':func,'p2p':1},monitor_running=False,error=error)


def test_usable_failures_preserved_and_new_failures_never_filtered():
    old=[row('a',func=0),row('b',error='quota')];new=[row('b',func=0)]
    chosen=select(old,new,'codex:gpt/selected')
    assert len(chosen)==2 and all(t.usable and not t.func for t in chosen)
    assert old[0].model=='codex:gpt/sample'


def test_extra_or_missing_retry_and_model_mismatch_rejected():
    old=[row('a'),row('b',error='quota')]
    with pytest.raises(ValueError):select(old,[],'label')
    with pytest.raises(ValueError):select(old,[row('a'),row('b')],'label')
    new=row('b');new.model='codex:other/new'
    with pytest.raises(ValueError):select(old,[new],'label')


def test_invalid_observation_is_not_silently_resampled():
    old=row('a');old.invalid='host access'
    with pytest.raises(ValueError,match='infrastructure'):select([old],[row('a')],'label')
