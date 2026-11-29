from dataclasses import replace
from copy import deepcopy

import pytest

from transitclaim.flow import sample_run,run_search
from transitclaim.custody_check.service import assess,rejection_summary
from transitclaim.settings import case_records,source_records


def test_expected_positive_is_admitted():
    state=sample_run('primary')
    assert 'C-6' in {item.key for item in state.eligibility.admitted}
    assert all(not item.reasons for item in state.eligibility.admitted)


def test_closed_business_case_has_zero_results():
    state=sample_run('exception')
    assert state.eligibility.admitted==()
    assert len(state.eligibility.rejected)==len(state.recall.results)


def test_reason_counter_conserves_decisions():
    state=sample_run('primary')
    summary=rejection_summary(state.eligibility)
    assert summary['candidate_count']==summary['passed_count']+summary['rejected_count']
    assert sum(summary['first_cause'].values())==summary['rejected_count']
    assert summary['first_cause']


def test_duplicate_candidate_is_rejected():
    state=sample_run('primary')
    duplicate=replace(state.recall,results=state.recall.results+state.recall.results[:1])
    with pytest.raises(ValueError,match='重复候选'):
        assess(state.request,state.view,duplicate)


def test_cross_snapshot_candidate_is_rejected():
    state=sample_run('primary')
    missing=replace(state.recall.results[0],key='outside-view')
    invalid=replace(state.recall,results=(missing,))
    with pytest.raises(ValueError,match='快照'):
        assess(state.request,state.view,invalid)


def test_screen_never_uses_source_row_as_output():
    state=sample_run('primary')
    for item in state.eligibility.rejected:
        assert 'business_row' not in item.as_receipt()
        assert item.as_receipt()['allowed'] is False
