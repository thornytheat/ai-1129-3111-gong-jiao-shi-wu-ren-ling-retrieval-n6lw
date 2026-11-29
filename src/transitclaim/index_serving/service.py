from dataclasses import dataclass
from threading import Lock
from time import monotonic

from ..claim_intake.contracts import RequestError
from ..claim_intake.service import parse
from ..claim_confidence.service import select
from ..custody_check.service import assess
from ..flow import Flow
from ..settings import source_records
from .contracts import Serving, ServingBusy
from .index import assemble_view, build_index, retrieve_indexed
from .source import LedgerSource

REBUILD_BASE_MS=40.0
REBUILD_PER_EVENT_MS=0.4
OVERLAY_BASE_MS=6.0
OVERLAY_PER_EVENT_MS=0.9
QUERY_BASE_MS=3.0
MAX_DEADLINE_MS=600_000


def rebuild_ms(event_count):
    return REBUILD_BASE_MS+REBUILD_PER_EVENT_MS*event_count


def overlay_ms(delta):
    return OVERLAY_BASE_MS+OVERLAY_PER_EVENT_MS*delta


class ManualClock:
    def __init__(self, start=0.0):
        self.now=float(start)

    def __call__(self):
        return self.now

    def advance(self, ms):
        if ms<0:
            raise ValueError('时钟不能回拨')
        self.now+=ms


@dataclass(frozen=True, slots=True)
class RebuildPlan:
    version: int
    eta_ms: float


@dataclass(frozen=True, slots=True)
class ServedSearch:
    flow: Flow
    serving: Serving

    def receipt(self):
        return {**self.flow.receipt(),'serving':self.serving.as_receipt()}


class IndexServing:
    """重建期间的查单服役：新索引可等则等，等不起用旧索引叠加补录增量，再不行如实回绝。"""

    def __init__(self, source, clock=None):
        self.source=source
        self.clock=clock or (lambda:monotonic()*1000)
        self._lock=Lock()
        self._index=None
        self._pending=None
        self._schedule()

    def _schedule(self):
        version=self.source.version
        self._pending=RebuildPlan(version,self.clock()+rebuild_ms(len(self.source.at(version))))

    def _build(self, version):
        self._index=build_index(self.source.at(version),version)
        self._pending=None

    def _poll(self):
        if self._pending is not None and self.clock()>=self._pending.eta_ms:
            self._build(self._pending.version)

    def settle(self):
        with self._lock:
            if self._pending is not None:
                self._build(self._pending.version)
        return self

    def publish(self, entries):
        with self._lock:
            self.source.publish(entries)
            self._schedule()
        return self.source.version

    def withdraw(self, key, moment):
        with self._lock:
            self.source.withdraw(key,moment)
            self._schedule()
        return self.source.version

    def _decide(self, target, event_count, deadline_ms):
        index=self._index
        if index is not None and index.version>=target:
            return 'indexed',0.0,0
        delta=event_count-(index.event_count if index is not None else 0)
        pending=self._pending
        if pending is not None and pending.version>=target:
            wait=max(0.0,pending.eta_ms-self.clock())
            if QUERY_BASE_MS+wait<=deadline_ms:
                return 'waited',wait,delta
        if QUERY_BASE_MS+overlay_ms(delta)<=deadline_ms:
            return 'overlay',0.0,delta
        retry=pending.eta_ms-self.clock() if pending is not None else rebuild_ms(event_count)
        raise ServingBusy({'mode':'unavailable','complete':False,'version':target,
                           'index_version':index.version if index is not None else None,
                           'deadline_ms':round(deadline_ms,3),'delta_events':delta,
                           'retry_after_ms':round(max(0.0,retry),3),
                           'reason':'索引重建中，等待重建与旧索引叠加补录都超出柜台时限'})

    def search(self, payload, deadline_ms, version=None):
        if isinstance(deadline_ms,bool) or not isinstance(deadline_ms,(int,float)) or not 0<deadline_ms<=MAX_DEADLINE_MS:
            raise ValueError('柜台时限应为正数毫秒')
        request=parse(payload)
        with self._lock:
            target=version if version is not None else self.source.version
            events=self.source.at(target)
            self._poll()
            mode,wait,delta=self._decide(target,len(events),deadline_ms)
            if mode=='waited':
                self._build(self._pending.version)
            index=self._index
        indexed=assemble_view(events,request.as_of,index)
        recalled=retrieve_indexed(request,indexed)
        eligible=assess(request,indexed.ledger,recalled)
        selected=select(request,eligible)
        estimate=QUERY_BASE_MS+wait if mode=='waited' else QUERY_BASE_MS+(overlay_ms(delta) if mode=='overlay' else 0.0)
        serving=Serving(mode,target,index.version if index is not None else None,deadline_ms,estimate,
                        wait,delta,indexed.cache_hits,indexed.overlay_keys)
        return ServedSearch(Flow(request,indexed.ledger,recalled,eligible,selected),serving)


def check_scenario(payload, supplements, withdrawals, deadline_ms):
    issues={}
    if isinstance(deadline_ms,bool) or not isinstance(deadline_ms,(int,float)) or not 0<deadline_ms<=MAX_DEADLINE_MS:
        issues['deadline_ms']='柜台时限应为正数毫秒'
    if not isinstance(supplements,(list,tuple)) or any(not isinstance(entry,dict) or not entry.get('id') for entry in supplements):
        issues['supplements']='补录应为带标识的记录列表'
    if not isinstance(withdrawals,(list,tuple)) or any(not isinstance(key,str) or not key for key in withdrawals):
        issues['withdrawals']='撤回应为标识列表'
    if issues:
        raise RequestError(issues)


def run_served_search(payload, ledger=None, supplements=(), withdrawals=(), deadline_ms=100.0, settle_rebuild=False):
    check_scenario(payload,supplements,withdrawals,deadline_ms)
    events=source_records() if ledger is None else ledger
    serving=IndexServing(LedgerSource(events),clock=ManualClock()).settle()
    if supplements:
        serving.publish(list(supplements))
    moment=parse(payload).as_of
    for key in withdrawals:
        serving.withdraw(key,moment)
    if settle_rebuild:
        serving.settle()
    return serving.search(payload,deadline_ms)
