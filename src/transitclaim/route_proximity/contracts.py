from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class ClaimCandidate:
    key: str
    relevance: float
    channel_ranks: dict[str,int]
    raw_scores: dict[str,float]
    evidence: dict[str,Any]

    def as_receipt(self):
        return {'id':self.key,'relevance':round(self.relevance,6),'channel_ranks':self.channel_ranks,
                'raw_scores':{name:round(score,6) for name,score in self.raw_scores.items()},'evidence':self.evidence}


@dataclass(frozen=True, slots=True)
class RecallResult:
    results: tuple[ClaimCandidate,...]
    channels: dict[str,tuple[str,...]]
    scanned: int

    def as_receipt(self):
        return {'scanned':self.scanned,'recalled':len(self.results),'channels':self.channels,
                'candidates':[hit.as_receipt() for hit in self.results]}
