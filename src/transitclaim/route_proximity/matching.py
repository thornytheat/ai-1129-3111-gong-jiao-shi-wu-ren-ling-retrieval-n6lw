from ..claim_intake.service import tokenize
from collections import Counter
from math import exp
from math import log1p
from statistics import fmean
import re


def lexical(request, records):
    terms=request.distinct_terms
    if not terms or not records:
        return {}
    bags={found_item.key:Counter(word.term for word in tokenize(found_item.index_text)) for found_item in records}
    titles={found_item.key:Counter(word.term for word in tokenize(found_item.title)) for found_item in records}
    return lexical_scores(terms,bags,titles)


def lexical_scores(terms,bags,titles):
    if not terms or not bags:
        return {}
    mean=fmean(sum(vector.values()) for vector in bags.values()) or 1
    frequencies=Counter(word for vector in bags.values() for word in vector.keys()&terms)
    total=len(bags)
    scores={}
    for key,vector in bags.items():
        length_penalty=1.1*(.28+.72*sum(vector.values())/mean)
        contribution=0.0
        for word in sorted(terms):
            n=frequencies[word]
            presence=vector[word]+.6*titles[key][word]
            if not presence:
                continue
            idf=log1p((total-n+.5)/(n+.5))
            contribution+=idf*(2.1*presence)/(presence+length_penalty)
        if contribution>0:
            scores[key]=contribution
    return scores


def line_key(name):
    exchange=str.maketrans('一二三四五六七八九','123456789')
    return re.sub(r'[\s路-]+','',name.translate(exchange).casefold())


def signal(found_item,request,world):
    same=line_key(found_item['line'])==line_key(request['line'])
    gap=found_item['stop']-request['stop']; delay=found_item['found']-request['lost']
    common=set(found_item['marks']) & set(request['marks'])
    color=found_item['color']==request['color']; category=found_item['kind']==request['kind']
    timing=exp(-max(0,delay)/120) if delay>=0 else 0
    return (2*category+color+len(common)+same*timing)/(1+abs(gap)/4), {'same_line':same,'stop_gap':gap,
            'delay_minutes':delay,'matching_marks':sorted(common),'color_match':color,'line':found_item['line'],'found_stop':found_item['stop'],
            'found_minute':found_item['found'],'custody_desk':found_item['desk'],'public_shelf':found_item['shelf']}
