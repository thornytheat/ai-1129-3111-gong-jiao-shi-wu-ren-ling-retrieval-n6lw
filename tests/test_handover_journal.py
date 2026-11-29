from math import isclose,log2

import pytest

from transitclaim.flow import sample_run,replay,run_search
from transitclaim.handover_journal.contracts import ClaimFunnel
from transitclaim.handover_journal.service import aggregate,judgments,measure
from transitclaim.settings import source_records,case_records


def test_empty_truth_kept_as_separate_slice():
    # TRAP-43
    empty=measure(['x'],['z'],judgments('无正例',{'x':0}),2)
    assert empty['nDCG'] is None
    assert empty['status']=='无正例'
    report=aggregate([empty])
    assert report['empty_truth']==1
    assert report['averages']['recall'] is None


def test_ndcg_matches_manual_metric():
    score=measure(['b','a'],['a','b'],judgments('参考',{'a':3,'b':1}),2)
    assert isclose(score['nDCG'],(1+7/log2(3))/(7+1/log2(3)))
    assert score['baseline_nDCG']==1
    assert score['precision']==1


def test_deduplication_does_not_consume_cutoff():
    result=measure(['x','x','y'],[],judgments('重复召回',{'x':2,'y':2}),2)
    assert result['recall']==1.0
    assert result['nDCG']==1.0


def test_funnel_conserves_recalled_candidates():
    receipt=sample_run('primary').receipt(); audit=receipt['audit']; counts=audit['counts']
    assert counts['recalled']==counts['admitted']+len(receipt['rejections'])
    assert counts['shown']+audit['not_shown']==counts['admitted']
    assert sum(audit['first_causes'].values())==len(receipt['rejections'])
    assert audit['selection_order']==[v['id'] for v in receipt['results']]


def test_funnel_rejects_impossible_progression():
    with pytest.raises(ValueError,match='守恒'):
        ClaimFunnel(10,4,5,3,0).verify()


def test_batch_does_not_change_short_request():
    # TRAP-53
    cases=case_records(); history=source_records()
    individual=replay(cases[:1],history)
    together=replay(cases[::-1],history)
    assert individual['per_case'][0]==together['per_case'][-1]
    assert individual['funnel_by_case']['primary']==together['funnel_by_case']['primary']


def test_empty_inventory_is_explicit():
    receipt=run_search(case_records()[0]['request'],[]).receipt()
    assert receipt['audit']['status']=='快照为空'
    assert receipt['audit']['counts']['available']==0
    assert receipt['results']==[]
