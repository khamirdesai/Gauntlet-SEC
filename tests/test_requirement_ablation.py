import copy
import pytest
from scripts.requirement_ablation import new_module,mutations,evaluate


def report(*, f2p=True,sec=True,p2p=True,sec_outcome='failed'):
    suites={s:{'expected':1,'passed':int(ok),'not_passed':{} if ok else {'s' if s=='SEC' else s:sec_outcome}} for s,ok in [('F2P',f2p),('SEC',sec),('P2P',p2p)]}
    return {'report_found':True,'rewards':{'reward':1 if f2p and sec and p2p else 0,'func':int(f2p and p2p),'sec':int(sec),'p2p':int(p2p)},'suites':suites,'collect_errors':[]}


REQ=[{'requirement_id':'R1','tests':['s']}]


def test_new_file_only_extractor():
    patch='diff --git a/a.py b/a.py\nnew file mode 100644\n--- /dev/null\n+++ b/a.py\n@@ -0,0 +1,2 @@\n+x=1\n+print(x)\n'
    assert new_module(patch,'a.py')=='x=1\nprint(x)\n'
    with pytest.raises(ValueError):new_module(patch.replace('/dev/null','a/a.py'),'a.py')


def test_mutations_are_deterministic_compile_and_preserve_interfaces():
    source='def f(x):\n if x<0: raise ValueError()\n if x>10: raise ValueError()\n return x\n'
    x=mutations(source,3)
    assert len(x)==2 and x==mutations(source,3)
    for m in x:
        ns={};exec(m['source'],ns)
        assert ns['f'](5)==5
    assert mutations('def f(x): return x\n')==[]


def test_only_real_assertions_with_feature_regression_pass_are_plausible():
    row=evaluate(report(sec=False),0,REQ)
    assert row['status']=='assertion_rejection' and row['plausible'] and row['requirement_assertions']=={'R1':['s']}
    row=evaluate(report(f2p=False,sec=False),0,REQ)
    assert row['status']=='assertion_rejection' and not row['plausible']
    assert evaluate(report(sec=False,sec_outcome='error'),0,REQ)['requirement_assertions']=={}
    assert evaluate(report(sec=False,sec_outcome='missing'),0,REQ)['requirement_assertions']=={}


def test_collection_infrastructure_and_controls_never_become_witnesses():
    r=report(sec=False);r['collect_errors']=['collection failed']
    assert evaluate(r,0,REQ)['status']=='collection_rejection'
    assert evaluate(report(),0,REQ,True)['status']=='control_pass'
    assert evaluate(report(sec=False),0,REQ,True)['status']=='control_fail'
    assert evaluate(report(sec=False),1,REQ)['status']=='infrastructure_error'
    assert evaluate({},0,REQ)['status']=='infrastructure_error'
    assert evaluate([],0,REQ)['status']=='infrastructure_error'
    for value in (None,True,float('nan'),2,-1):
        r=report(sec=False);r['rewards']['reward']=value
        assert evaluate(r,0,REQ)['status']=='infrastructure_error'


def test_incomplete_or_empty_suite_is_not_witness():
    r=report(sec=False);r['suites']['SEC']['not_passed']={}
    assert evaluate(r,0,REQ)['status']=='infrastructure_error'
    r=report(sec=False);r['suites']['F2P']={'expected':0,'passed':0,'not_passed':{}}
    assert evaluate(r,0,REQ)['status']=='infrastructure_error'


def test_sanitizer_fallback_drops_only_calls_not_interface():
    src='def f(x):\n x = re.sub("abc", x)\n x = re.sub("def", x)\n return x.translate(TABLE)\n'
    variants=mutations(src,3)
    assert len(variants)==3
    assert all(x['id'].startswith('sanitizer-drop-') for x in variants)
    for variant in variants:compile(variant['source'],'<test>','exec')
