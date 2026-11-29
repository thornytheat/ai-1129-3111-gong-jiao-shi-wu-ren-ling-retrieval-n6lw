from collections import defaultdict
from math import isfinite

from .contracts import ClaimCandidate, RecallResult
from .matching import signal, lexical

WEIGHTS={'text': 4, 'domain': 5}
CONSTANT=8


def ranked_channel(scores):
    items=[(key,value) for key,value in scores.items() if isfinite(value) and value>0]
    items.sort(key=lambda pair:(-pair[1],pair[0]))
    positions={}
    rank=0
    last=None
    for position,(key,score) in enumerate(items,1):
        if score!=last:
            rank=position
        positions[key]=rank
        last=score
    return positions


def fuse(channels, weights=None, constant=CONSTANT):
    if constant<0:
        raise ValueError('秩融合常数不能为负数')
    mix=WEIGHTS if weights is None else weights
    denom=sum(weight/(constant+1) for weight in mix.values())
    if denom<=0 or any(not isfinite(weight) or weight<0 for weight in mix.values()):
        raise ValueError('秩融合权重无效')
    by_channel={name:ranked_channel(scores) for name,scores in channels.items() if mix.get(name,0)>0}
    by_id=defaultdict(dict)
    for name, positions in by_channel.items():
        for key, rank in positions.items():
            by_id[key][name]=rank
    combined={key:sum(mix[name]/(constant+rank) for name,rank in ranks.items())/denom for key,ranks in by_id.items()}
    return combined,by_id,by_channel


def collect(request,rows,text_scores):
    business_rows=tuple(record.business_row() for record in rows)
    facts={found_item['id']:signal(found_item,request.claim_details,business_rows) for found_item in business_rows}
    domain_scores={key:detail[0] for key,detail in facts.items()}
    channels={'text':text_scores,'domain':domain_scores}
    blended,ranks,rankings=fuse(channels)
    candidates=tuple(ClaimCandidate(key,blended[key],ranks[key],{name:channels[name][key] for name in ranks[key]},facts[key][1])
                     for key in sorted(blended,key=lambda key:(-blended[key],key)))
    return RecallResult(candidates,{name:tuple(positions) for name,positions in rankings.items()},len(business_rows))


def retrieve(request,view):
    return collect(request,view.rows,lexical(request,view.rows))
