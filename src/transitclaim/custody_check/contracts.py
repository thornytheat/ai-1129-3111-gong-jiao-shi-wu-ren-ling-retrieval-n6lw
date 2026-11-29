from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class CustodyDecision:
    key: str
    title: str
    revision: int
    group: str
    reasons: tuple[str,...]
    relevance: float
    business_row: dict[str,Any]
    evidence: dict[str,Any]

    @property
    def allowed(self):
        return not self.reasons

    def as_receipt(self):
        return {'id':self.key,'title':self.title,'revision':self.revision,'group':self.group,
                'reasons':list(self.reasons),'allowed':self.allowed,'relevance':round(self.relevance,6),
                'evidence':self.evidence}


@dataclass(frozen=True, slots=True)
class Eligibility:
    admitted: tuple[CustodyDecision,...]
    rejected: tuple[CustodyDecision,...]

    @property
    def considered(self):
        return len(self.admitted)+len(self.rejected)

    def as_receipt(self):
        return {'considered':self.considered,'admitted':[d.as_receipt() for d in self.admitted],
                'rejected':[d.as_receipt() for d in self.rejected]}
