from collections import Counter
from dataclasses import dataclass
import hashlib

from ..claim_intake.service import tokenize
from ..found_item_register.mapping import canonical
from ..found_item_register.service import snapshot
from ..route_proximity.matching import lexical_scores
from ..route_proximity.service import collect
from .contracts import IndexedView


def fingerprint(entry):
    return hashlib.sha256(canonical(entry).encode()).hexdigest()


@dataclass(frozen=True, slots=True)
class Tokenized:
    bag: Counter
    title: Counter


def tokenize_texts(title, text):
    return Tokenized(Counter(word.term for word in tokenize(text)),
                     Counter(word.term for word in tokenize(title)))


@dataclass(frozen=True, slots=True)
class LedgerIndex:
    """按事件载荷指纹缓存分词结果；可见性判定不属于索引，查单时按台账版本现算。"""
    version: int
    event_count: int
    cache: dict


def build_index(events, version):
    cache={}
    for entry in events:
        if not isinstance(entry,dict):
            continue
        title,text=entry.get('title'),entry.get('index_text')
        if not isinstance(title,str) or not isinstance(text,str):
            continue
        cache.setdefault(fingerprint(entry),tokenize_texts(title,text))
    return LedgerIndex(version,len(events),cache)


def assemble_view(events, as_of, index=None):
    view=snapshot(events,as_of)
    cache=index.cache if index is not None else {}
    bags={}
    titles={}
    misses=[]
    for row in view.rows:
        found=cache.get(row.digest)
        if found is None:
            found=tokenize_texts(row.title,row.index_text)
            misses.append(row.key)
        bags[row.key]=found.bag
        titles[row.key]=found.title
    return IndexedView(view,bags,titles,len(view.rows)-len(misses),tuple(misses))


def retrieve_indexed(request, indexed):
    text_scores=lexical_scores(request.distinct_terms,indexed.bags,indexed.titles)
    return collect(request,indexed.rows,text_scores)
