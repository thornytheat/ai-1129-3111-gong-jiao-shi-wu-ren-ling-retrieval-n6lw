from math import log2
from statistics import fmean

from .contracts import Judgment


def judgments(label, grades):
    if not isinstance(grades,dict) or any(type(grade) is not int or not 0<=grade<=3 for grade in grades.values()):
        raise ValueError('人工相关性等级应为 0 至 3')
    return Judgment(dict(grades),label)


def dcg(grades):
    return sum((2**grade-1)/log2(position+2) for position,grade in enumerate(grades))


def unique_prefix(ranking, cutoff):
    if cutoff<1:
        raise ValueError('评估截位应大于零')
    return list(dict.fromkeys(ranking))[:cutoff]


def measure(ranking, baseline, truth, cutoff):
    graded=truth.graded
    positive=truth.positives
    if not positive:
        return {'case':truth.label,'status':'无正例','nDCG':None,'baseline_nDCG':None,
                'recall':None,'precision':None,'unjudged':len(unique_prefix(ranking,cutoff))}
    picked=unique_prefix(ranking,cutoff)
    control=unique_prefix(baseline,cutoff)
    ideal=dcg(sorted(graded.values(),reverse=True)[:cutoff])
    matches=len(set(picked)&positive)
    return {'case':truth.label,'status':'已评估','nDCG':dcg(graded.get(key,0) for key in picked)/ideal,
            'baseline_nDCG':dcg(graded.get(key,0) for key in control)/ideal,'recall':matches/len(positive),
            'precision':matches/max(1,len(picked)),'unjudged':sum(key not in graded for key in picked)}


def aggregate(scores):
    judged=[score for score in scores if score['status']=='已评估']
    metrics={name:fmean(value[name] for value in judged) if judged else None
             for name in ('nDCG','baseline_nDCG','recall','precision')}
    return {'cases':len(scores),'judged':len(judged),'empty_truth':len(scores)-len(judged),
            'averages':metrics,'per_case':scores}
