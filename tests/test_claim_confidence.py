from copy import deepcopy
from dataclasses import replace

from transitclaim.flow import sample_run,run_search
from transitclaim.claim_confidence.service import select,text_baseline
from transitclaim.settings import source_records,case_records


def test_only_admitted_candidates_can_rank():
    flow=sample_run('primary')
    candidates=flow.selection.ordered+flow.selection.alternatives
    assert {v.key for v in candidates}=={v.key for v in flow.eligibility.admitted}
    assert {v.key for v in candidates}.isdisjoint(v.key for v in flow.eligibility.rejected)


def test_truncation_keeps_order_and_holds_alternatives():
    flow=sample_run('primary')
    reduced=select(replace(flow.request,top_k=1),flow.eligibility)
    assert reduced.ordered==flow.selection.ordered[:1]
    assert reduced.alternatives==flow.selection.ordered[1:]+flow.selection.alternatives


def test_reversing_input_has_same_ranking():
    flow=sample_run('primary')
    flipped=replace(flow.eligibility,admitted=tuple(reversed(flow.eligibility.admitted)))
    assert select(flow.request,flipped)==flow.selection


def test_results_preserve_source_evidence():
    first=sample_run('primary').selection.ordered[0]
    assert first.evidence['same_source_before']==0
    assert 'matched_feature_fraction' in first.evidence
    assert 0<=first.score<=1


def test_text_baseline_respects_hard_rules():
    flow=sample_run('primary')
    baseline=text_baseline(flow.eligibility,flow.recall,2)
    assert set(baseline)<={v.key for v in flow.eligibility.admitted}
    assert len(baseline)<=2


def test_exact_same_request_exact_same_audit():
    payload=deepcopy(case_records()[0]['request'])
    first=run_search(payload,source_records()).receipt()
    second=run_search(payload,source_records()).receipt()
    assert first==second
