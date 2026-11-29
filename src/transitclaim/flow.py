from dataclasses import dataclass

from .claim_intake.service import parse, describe_request
from .found_item_register.service import snapshot, snapshot_receipt
from .route_proximity.service import retrieve
from .custody_check.service import assess, rejection_summary, review_matrix
from .claim_confidence.service import select, text_baseline, shortlist_tradeoffs
from .handover_journal.service import trace, evaluate_results
from .settings import case_records,source_records


@dataclass(frozen=True,slots=True)
class Flow:
    request: object
    view: object
    recall: object
    eligibility: object
    selection: object

    def receipt(self):
        accounting=trace(self.request,self.view,self.recall,self.eligibility,self.selection)
        return {**self.selection.as_receipt(),'audit':accounting,'rejections':[d.as_receipt() for d in self.eligibility.rejected],
                'review_by_dimension':review_matrix(self.eligibility),'tradeoffs':shortlist_tradeoffs(self.selection),
                'baseline':text_baseline(self.eligibility,self.recall,self.request.top_k)}

    def stage(self, stage):
        functions={'request':lambda:describe_request(self.request),'snapshot':lambda:snapshot_receipt(self.view),
                   'recall':self.recall.as_receipt,'eligibility':self.eligibility.as_receipt,
                   'ranking':self.selection.as_receipt,'audit':self.receipt}
        return functions[stage]()


def run_search(payload,events):
    request=parse(payload)
    view=snapshot(events,request.as_of)
    recalled=retrieve(request,view)
    eligible=assess(request,view,recalled)
    selected=select(request,eligible)
    return Flow(request,view,recalled,eligible,selected)


def replay(cases, events, cutoff=5):
    if len(cases)>60 or not 1<=cutoff<=30:
        raise ValueError('回放最多 60 单，截位为 1 至 30')
    runs={}
    for entry in cases:
        payload={**entry['request'],'top_k':cutoff}
        runs[entry['key']]=run_search(payload,events).receipt()
    result=evaluate_results(runs,cases,cutoff)
    result['cutoff']=cutoff
    result['funnel_by_case']={name:value['audit']['counts'] for name,value in runs.items()}
    return result


def sample_case(key):
    for entry in case_records():
        if entry['key']==key:
            return entry
    raise KeyError(key)


def sample_run(key):
    return run_search(sample_case(key)['request'],source_records())
