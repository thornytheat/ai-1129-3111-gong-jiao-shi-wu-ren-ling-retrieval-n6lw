from copy import deepcopy
from datetime import timedelta

from transitclaim.flow import run_search,sample_run
from transitclaim.settings import case_records,source_records
from transitclaim.found_item_register.service import reconcile_snapshots


def test_future_change_eventually_visible():
    base=sample_run('primary'); source=source_records()
    later={**case_records()[0]['request'],'as_of':(base.request.as_of+timedelta(hours=6)).isoformat()}
    current=run_search(later,source)
    diff=reconcile_snapshots(base.view,current.view)
    assert 'C-6' in diff['updated']
    assert diff['new_stamp']!=diff['old_stamp']


def test_different_criteria_produce_distinct_run_id():
    before=sample_run('primary').receipt(); after=sample_run('secondary').receipt()
    assert before['audit']['claim_docket_id']!=after['audit']['claim_docket_id']


def test_no_malformed_row_leaks_to_candidates():
    flow=sample_run('primary')
    hidden={ev.key for ev in flow.view.isolated}
    assert {'C-6-REVIEW', 'C-6-CONFLICT'}<=hidden
    assert hidden.isdisjoint(flow.receipt()['audit']['selection_order'])
