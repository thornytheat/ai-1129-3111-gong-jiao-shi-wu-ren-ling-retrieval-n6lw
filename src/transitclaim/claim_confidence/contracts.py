from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class ClaimMatch:
    key: str
    title: str
    group: str
    revision: int
    score: float
    original_score: float
    utility: float
    evidence: dict[str,Any]

    def as_receipt(self, order):
        return {'id':self.key,'title':self.title,'group':self.group,'revision':self.revision,'rank':order,
                'score':round(self.score,6),'relevance':round(self.original_score,6),'business_score':round(self.utility,6),
                'evidence':self.evidence}


@dataclass(frozen=True, slots=True)
class Selection:
    ordered: tuple[ClaimMatch,...]
    alternatives: tuple[ClaimMatch,...]
    additional: dict[str,Any]

    def as_receipt(self):
        return {'results':[row.as_receipt(i) for i,row in enumerate(self.ordered,1)],
                'alternatives':[row.as_receipt(i) for i,row in enumerate(self.alternatives,len(self.ordered)+1)],
                'decision':self.additional}
