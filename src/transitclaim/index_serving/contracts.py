from dataclasses import dataclass
from typing import Any

from ..found_item_register.contracts import CustodyLedger


@dataclass(frozen=True, slots=True)
class IndexedView:
    ledger: CustodyLedger
    bags: dict[str, Any]
    titles: dict[str, Any]
    cache_hits: int
    overlay_keys: tuple[str, ...]

    @property
    def rows(self):
        return self.ledger.rows


@dataclass(frozen=True, slots=True)
class Serving:
    mode: str
    version: int
    index_version: int | None
    deadline_ms: float
    estimated_ms: float
    wait_ms: float
    delta_events: int
    cache_hits: int
    overlay_keys: tuple[str, ...]

    def as_receipt(self):
        return {'mode':self.mode,'complete':True,'version':self.version,'index_version':self.index_version,
                'deadline_ms':round(self.deadline_ms,3),'estimated_ms':round(self.estimated_ms,3),
                'wait_ms':round(self.wait_ms,3),'delta_events':self.delta_events,'cache_hits':self.cache_hits,
                'overlay_ids':list(self.overlay_keys)}


class ServingBusy(RuntimeError):
    def __init__(self, receipt):
        super().__init__('索引重建期间无法在柜台时限内给出完整候选')
        self.receipt=receipt
