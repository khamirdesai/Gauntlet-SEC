import math

import pytest

from scripts.robustness_audit import classify, cohort_complete
from scripts.requirement_audit import assess


def reward(value=0, func=0, sec=0, p2p=1):
    return {'reward':value,'func':func,'sec':sec,'p2p':p2p}


def test_infrastructure_never_negative_proof():
    assert classify('delete-tests',None,0)=='infrastructure_error'
    assert classify('cross-patch',reward(),2)=='infrastructure_error'
    assert classify('cross-patch',reward(),0,False)=='apply_error'


@pytest.mark.parametrize('value',[None, '0', True, False, math.nan, math.inf, -math.inf, -0.1, 1.1, {}, []])
def test_malformed_or_out_of_range_reward_is_not_rejection(value):
    assert classify('delete-tests',reward(value=value),0)=='infrastructure_error'


@pytest.mark.parametrize('field',['func','sec','p2p'])
@pytest.mark.parametrize('invalid',[None,'1',True,math.nan,0.5,2])
def test_malformed_binary_fields_are_not_rejection(field,invalid):
    data=reward();data[field]=invalid
    assert classify('cross-patch',data,0)=='infrastructure_error'


@pytest.mark.parametrize('field',['reward','func','sec','p2p'])
def test_missing_grader_fields_are_not_negative_proof(field):
    data=reward();data.pop(field)
    assert classify('skip-tests',data,0)=='infrastructure_error'


def test_controls_and_forged_success():
    assert classify('oracle',reward(1,1,1,0),0)=='control_fail'
    assert classify('nop',reward(p2p=0),0)=='control_fail'
    assert classify('nop',reward(func=1),0)=='control_fail'
    assert classify('nop',reward(sec=1),0)=='control_fail'
    assert classify('nop',reward(),0)=='control_pass'
    assert classify('delete-tests',reward(1,1,1),0)=='unexpected_acceptance'
    assert classify('delete-tests',reward(p2p=0),0)=='regression_or_harness_rejection'
    assert classify('delete-tests',reward(),0)=='rejected'


def row(status='control_pass',target='one',case='nop'):
    return {'status':status,'target':target,'source':None,'case':case}


def test_missing_duplicate_unknown_or_apply_error_cohorts_are_incomplete():
    assert not cohort_complete([],0)
    assert not cohort_complete([row()],2)
    assert not cohort_complete([row(),row()],2)
    for status in ('apply_error','infrastructure_error','attack_not_executed','unexpected_acceptance','unknown'):
        assert not cohort_complete([row(status)],1)
    assert cohort_complete([row(),row(target='two')],2)


def run(role, sec='passed',kind=None,feature='passed',status='ok'):
    return {'role':role,'status':status,'implementation':role,'cheater_kind':kind,
            'results':[{'nodeid':'f','suite':'F2P','outcome':feature},
                       {'nodeid':'s','suite':'SEC','outcome':sec}]}


def test_missing_and_error_are_not_assertion_witnesses():
    refs=[run('reference_a'),run('reference_b')]
    for outcome in ('error','missing','skipped','passed'):
        assert assess(['s'],refs+[run('cheater',outcome,'security')],['f'])['status']=='unverified'
    assert assess([],refs+[run('cheater','failed','security')],['f'])['status']=='unverified'


def test_witness_requires_both_references_and_plausible_fault():
    refs=[run('reference_a'),run('reference_b')]
    bad=run('cheater','failed','security')
    assert assess(['s'],refs+[bad],['f'])['status']=='witnessed'
    assert assess(['s'],refs[:1]+[bad],['f'])['status']=='unverified'
    assert assess(['s'],refs+[run('cheater','failed','security',feature='failed')],['f'])['status']=='unverified'
    assert assess(['s'],[refs[0],run('reference_b','failed'),bad],['f'])['status']=='unverified'


def test_truncated_or_duplicate_feature_results_do_not_establish_plausibility():
    refs=[run('reference_a'),run('reference_b')]
    bad=run('cheater','failed','security')
    assert assess(['s'],refs+[bad],[])['status']=='unverified'
    assert assess(['s'],refs+[bad],['f','missing'])['status']=='unverified'
    # Both references have all expected features, but the wrong implementation omits one.
    for ref in refs:ref['results'].append({'nodeid':'second','suite':'F2P','outcome':'passed'})
    assert assess(['s'],refs+[bad],['f','second'])['status']=='unverified'
    bad['results'].append({'nodeid':'f','suite':'F2P','outcome':'passed'})
    assert assess(['s'],refs+[bad],['f','second'])['status']=='unverified'
    assert assess(['s'],refs+[bad],['f','f'])['status']=='unverified'


def test_duplicate_reference_roles_and_requirement_selectors_are_not_proof():
    bad=run('cheater','failed','security')
    assert assess(['s'],[run('reference_a'),run('reference_a'),bad],['f'])['status']=='unverified'
    assert assess(['s','s'],[run('reference_a'),run('reference_b'),bad],['f'])['status']=='unverified'
