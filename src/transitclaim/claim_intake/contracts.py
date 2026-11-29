from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass(frozen=True, slots=True)
class Span:
    term: str
    start: int
    end: int

    def excerpt(self, raw: str) -> str:
        return raw[self.start:self.end]


@dataclass(frozen=True, slots=True)
class ClaimForm:
    text: str
    as_of: datetime
    claim_details: dict[str, Any]
    terms: tuple[Span, ...]
    top_k: int

    @property
    def distinct_terms(self) -> frozenset[str]:
        return frozenset(span.term for span in self.terms)


class RequestError(ValueError):
    def __init__(self, errors: dict[str, str]):
        super().__init__('查询参数需要修正')
        self.errors = errors
