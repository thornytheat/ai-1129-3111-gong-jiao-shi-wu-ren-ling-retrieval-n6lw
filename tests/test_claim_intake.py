from copy import deepcopy
from datetime import timezone

import pytest

from transitclaim.claim_intake.contracts import RequestError
from transitclaim.claim_intake.service import parse,describe_request,tokenize
from transitclaim.settings import case_records


def test_receives_business_fields():
    payload=case_records()[0]['request']
    request=parse(payload)
    assert set(request.claim_details)=={'color', 'kind', 'line', 'lost', 'marks', 'stop'}
    assert request.as_of.tzinfo==timezone.utc
    assert request.text==payload['text']
    assert request.top_k==payload['top_k']


def test_original_offsets():
    # TRAP-45
    raw='☂ ＡＢCafe\u0301蓝伞？！'
    view={span.term:span.excerpt(raw) for span in tokenize(raw)}
    assert view['abcafé']=='ＡＢCafe\u0301'
    assert view['蓝伞']=='蓝伞'
    assert view['伞']=='伞'


def test_no_naive_timestamp():
    body=deepcopy(case_records()[0]['request'])
    body['as_of']='2026-11-29T11:00:00'
    with pytest.raises(RequestError) as error:
        parse(body)
    assert 'as_of' in error.value.errors


def test_reports_all_missing_fields():
    body=deepcopy(case_records()[0]['request'])
    body['criteria']={'unexpected':True}
    with pytest.raises(RequestError) as error:
        parse(body)
    assert set(error.value.errors)=={'color', 'kind', 'line', 'lost', 'marks', 'stop'}|{'unexpected'}


def test_invalid_page_limit():
    body=deepcopy(case_records()[0]['request'])
    body['top_k']=True
    with pytest.raises(RequestError) as error:
        parse(body)
    assert error.value.errors=={'top_k':'应为 1 至 30 的整数'}


def test_punctuation_does_not_invent_terms():
    payload=deepcopy(case_records()[0]['request'])
    payload['text']='!?!—'
    assert describe_request(parse(payload))['terms']==[]
