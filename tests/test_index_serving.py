import json
from copy import deepcopy
from datetime import timedelta
from threading import Thread

import pytest
from fastapi.testclient import TestClient

from transitclaim.api import app
from transitclaim.claim_intake.service import parse
from transitclaim.cli import main
from transitclaim.flow import run_search
from transitclaim.index_serving.contracts import ServingBusy
from transitclaim.index_serving.service import (IndexServing,ManualClock,QUERY_BASE_MS,overlay_ms,
                                                rebuild_ms,run_served_search)
from transitclaim.index_serving.source import LedgerSource
from transitclaim.settings import case_records,source_records

client=TestClient(app)


def request_payload():
    return deepcopy(case_records()[0]['request'])


def query_moment():
    return parse(case_records()[0]['request']).as_of


def backfill(key='C-90',published='2026-11-29T10:30:00+08:00'):
    entry=deepcopy(source_records()[0])
    entry['id']=key
    entry['published_at']=published
    entry['effective_from']=published
    entry['title']='滨河三路 · 墨绿木柄折伞（补录）'
    entry['facts']={**entry['facts'],'shelf':'B-11'}
    return entry


def served_ledger():
    return source_records()


def overlay_deadline():
    return QUERY_BASE_MS+overlay_ms(1)+1


def waited_deadline():
    return QUERY_BASE_MS+rebuild_ms(len(served_ledger())+1)+1


def bare(receipt):
    return {field:value for field,value in receipt.items() if field!='serving'}


def test_overlay_recalls_fresh_backfill_before_rebuild():
    # 等重建会耽误柜台；旧索引叠加补录增量先行服役，新线索命中的在柜物品必须召回
    events=served_ledger(); supplement=backfill()
    served=run_served_search(request_payload(),ledger=events,supplements=[supplement],deadline_ms=overlay_deadline())
    assert served.serving.mode=='overlay'
    assert served.serving.overlay_keys==('C-90',)
    assert served.serving.cache_hits==len(served.flow.view.rows)-1
    assert 'C-90' in [row['id'] for row in served.receipt()['results']]


def test_waited_when_rebuild_fits_counter_deadline():
    events=served_ledger()
    served=run_served_search(request_payload(),ledger=events,supplements=[backfill()],deadline_ms=waited_deadline())
    assert served.serving.mode=='waited'
    assert served.serving.wait_ms>0
    assert served.serving.index_version==served.serving.version==2
    assert served.serving.estimated_ms<=served.serving.deadline_ms


def test_busy_when_deadline_allows_no_complete_path():
    # 系统判定这单在柜台时限内拿不到完整候选，如实回绝并给出重试时间
    with pytest.raises(ServingBusy) as captured:
        run_served_search(request_payload(),ledger=served_ledger(),supplements=[backfill()],deadline_ms=1.0)
    receipt=captured.value.receipt
    assert receipt['complete'] is False
    assert receipt['retry_after_ms']==rebuild_ms(len(served_ledger())+1)


def test_served_modes_match_full_scan_of_same_version():
    # 三种服役方式的召回和排序都与同一版柜存记录的全量检索一致
    events=served_ledger(); supplement=backfill()
    source=LedgerSource(events); source.publish([supplement])
    reference=run_search(request_payload(),source.at(2)).receipt()
    for deadline in (overlay_deadline(),waited_deadline()):
        served=run_served_search(request_payload(),ledger=events,supplements=[supplement],deadline_ms=deadline)
        assert bare(served.receipt())==reference
    settled=run_served_search(request_payload(),ledger=events,supplements=[supplement],
                              deadline_ms=overlay_deadline(),settle_rebuild=True)
    assert settled.serving.mode=='indexed'
    assert bare(settled.receipt())==reference


def test_concurrent_update_does_not_disturb_pinned_query():
    # 查单钉住版本；补录并发到达时，在途查单仍按同一版柜存记录召回与排序
    events=served_ledger()
    serving=IndexServing(LedgerSource(events),clock=ManualClock()).settle()
    before=run_search(request_payload(),serving.source.at(1)).receipt()
    serving.publish([backfill()])
    pinned=serving.search(request_payload(),deadline_ms=1.0,version=1)
    assert pinned.serving.mode=='indexed'
    assert pinned.serving.version==1
    assert bare(pinned.receipt())==before


def test_threaded_publish_and_search_stay_version_consistent():
    # 多线程并发补录与查单：每一单的召回和排序都等于其所钉版本的全量检索
    events=served_ledger()
    serving=IndexServing(LedgerSource(events),clock=ManualClock()).settle()
    references={1:run_search(request_payload(),serving.source.at(1)).receipt()}
    failures=[]
    def reader():
        for _ in range(40):
            try:
                served=serving.search(request_payload(),deadline_ms=1e5)
                receipt=served.receipt()
                version=receipt['serving']['version']
                reference=references.setdefault(version,run_search(request_payload(),serving.source.at(version)).receipt())
                assert bare(receipt)==reference
            except Exception as problem:
                failures.append(problem)
    def writer():
        for round_no in range(6):
            serving.publish([backfill(key=f'C-9{round_no}')])
    threads=[Thread(target=reader) for _ in range(4)]+[Thread(target=writer)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert not failures
    assert serving.source.version==7


def test_withdrawn_item_never_enters_candidates_via_old_index():
    # 撤回登记后旧索引仍缓存该物品词项，但它不得进候选
    events=served_ledger()
    serving=IndexServing(LedgerSource(events),clock=ManualClock()).settle()
    serving.withdraw('C-6',query_moment())
    served=serving.search(request_payload(),deadline_ms=overlay_deadline())
    assert served.serving.mode=='overlay'
    receipt=served.receipt()
    assert bare(receipt)==bare(run_search(request_payload(),serving.source.at(2)).receipt())
    involved=[row['id'] for row in receipt['results']]+[row['id'] for row in receipt['alternatives']]+[row['id'] for row in receipt['rejections']]
    assert 'C-6' not in involved
    assert 'C-6' not in receipt['audit']['selection_order']


def test_late_record_not_yet_effective_stays_hidden():
    # 补录未生效前不得污染候选（TRAP-42 在服役路径上同样成立）
    future=backfill(key='C-91',published='2026-11-29T12:00:00+08:00')
    served=run_served_search(request_payload(),ledger=served_ledger(),supplements=[future],deadline_ms=overlay_deadline())
    assert served.serving.mode=='overlay'
    assert served.serving.overlay_keys==()
    assert 'C-91' not in str(served.receipt()['audit'])


def test_rebuild_completion_turns_serving_indexed():
    events=served_ledger()
    clock=ManualClock()
    serving=IndexServing(LedgerSource(events),clock=clock).settle()
    serving.publish([backfill()])
    clock.advance(rebuild_ms(len(events)+1))
    served=serving.search(request_payload(),deadline_ms=1.0)
    assert served.serving.mode=='indexed'
    assert served.serving.delta_events==0


def test_withdraw_unknown_item_rejected():
    serving=IndexServing(LedgerSource(served_ledger()),clock=ManualClock()).settle()
    with pytest.raises(ValueError):
        serving.withdraw('C-404',query_moment()+timedelta(minutes=1))


def test_api_serving_overlay_and_consistency():
    payload={'request':request_payload(),'supplements':[backfill()],'deadline_ms':overlay_deadline()}
    response=client.post('/api/v1/index_serving',json=payload)
    assert response.status_code==200
    body=response.json()
    assert body['serving']['mode']=='overlay'
    assert body['serving']['complete'] is True
    assert 'C-90' in [row['id'] for row in body['results']]


def test_api_serving_busy_is_503():
    payload={'request':request_payload(),'supplements':[backfill()],'deadline_ms':1.0}
    response=client.post('/api/v1/index_serving',json=payload)
    assert response.status_code==503
    assert response.json()['code']=='SERVING_INCOMPLETE'
    assert response.json()['retry_after_ms']>0


def test_api_serving_validates_scenario():
    response=client.post('/api/v1/index_serving',json={'request':request_payload(),'deadline_ms':-2})
    assert response.status_code==422
    assert response.json()['fields']=={'deadline_ms':'柜台时限应为正数毫秒'}
    assert client.post('/api/v1/index_serving',json={'deadline_ms':10}).status_code==422


def test_api_serving_scenario_errors_are_422():
    missing_id=client.post('/api/v1/index_serving',json={'request':request_payload(),'supplements':[{'revision':1}]})
    assert missing_id.status_code==422
    assert 'supplements' in missing_id.json()['fields']
    unknown=client.post('/api/v1/index_serving',json={'request':request_payload(),'withdrawals':['C-404']})
    assert unknown.status_code==422
    assert 'scenario' in unknown.json()['fields']


def test_cli_serve_overlay(capsys,tmp_path):
    delta=tmp_path/'delta.json'
    delta.write_text(json.dumps([backfill()],ensure_ascii=False),encoding='utf-8')
    assert main(['serve','primary','--delta',str(delta),'--deadline',str(overlay_deadline())])==0
    result=json.loads(capsys.readouterr().out)
    assert result['serving']['mode']=='overlay'
    assert 'C-90' in [row['id'] for row in result['results']]


def test_cli_serve_busy(capsys):
    assert main(['serve','primary','--withdraw','C-6','--deadline','1'])==2
    captured=capsys.readouterr()
    assert json.loads(captured.err)['code']=='SERVING_INCOMPLETE'
    assert captured.out==''
