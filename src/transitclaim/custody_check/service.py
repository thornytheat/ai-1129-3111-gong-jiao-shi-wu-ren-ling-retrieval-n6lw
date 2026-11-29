from collections import Counter,defaultdict
from .contracts import CustodyDecision, Eligibility
from .rules import screen,collection_requirements


def decide(claim_option,record,brief):
    business=record.business_row()
    diagnostics=claim_option.evidence.copy()
    causes=tuple(dict.fromkeys(screen(business,brief,diagnostics)))
    if causes:
        diagnostics.update(review_requirements=collection_requirements(business,brief,diagnostics))
    return CustodyDecision(record.key,record.title,record.revision,record.group,causes,claim_option.relevance,business,diagnostics)


def assess(ticket,view,recalled):
    present={record.key:record for record in view.rows}
    pool=defaultdict(list)
    decided=set()
    for hit in recalled.results:
        if hit.key in decided:
            raise ValueError(f'重复候选 {hit.key}')
        if hit.key not in present:
            raise ValueError(f'快照未覆盖候选 {hit.key}')
        offered=present[hit.key]
        decided.add(hit.key)
        claim_check=decide(hit,offered,ticket.claim_details)
        pool[claim_check.allowed].append(claim_check)
    return Eligibility(tuple(pool[True]),tuple(pool[False]))


def rejection_summary(batch):
    reason_tallies=defaultdict(list)
    for result in batch.rejected:
        for rank,reason in enumerate(result.reasons):
            reason_tallies[reason].append((rank,result.key))
    first={reason:sum(rank==0 for rank,_ in items) for reason,items in reason_tallies.items()}
    return {'candidate_count':batch.considered,'passed_count':len(batch.admitted),'rejected_count':len(batch.rejected),
            'first_cause':{key:count for key,count in first.items() if count},
            'all_causes':{key:len(items) for key,items in reason_tallies.items()},'affected_by_cause':{key:[entry[1] for entry in items] for key,items in reason_tallies.items()}}


def compatible_ids(batch):
    return tuple(custody_pick.key for custody_pick in batch.admitted)

REVIEW_DIMENSIONS = {'失物身份': ['线路不同', '站序不在下车后六站', '拾获不在三小时内', '物品类别不同', '缺少可公开识别特征'], '柜台状态': ['物品已不在柜']}


def review_matrix(batch):
    groups={}
    dimensions={reason:dimension for dimension,reasons in REVIEW_DIMENSIONS.items() for reason in reasons}
    for outcome in batch.rejected:
        if not outcome.reasons:
            continue
        for reason in outcome.reasons:
            category=dimensions.get(reason,'需人工复核')
            record=groups.setdefault(category,{'records':set(),'reasons':set(),'critical':[]})
            record['records'].add(outcome.key)
            record['reasons'].add(reason)
            if reason==outcome.reasons[0]:
                record['critical'].append(outcome.key)
    return [{'domain':name,'candidate_ids':sorted(evidence['records']),'reasons':sorted(evidence['reasons']),
             'primary_count':len(evidence['critical']),
             'related_count':len(evidence['records']),
             'needs_joint_review':len(evidence['reasons'])>1,
             'all_records_blocked':len(evidence['critical'])==len(evidence['records']),
             'first_blocked_ids':sorted(evidence['critical'])} for name,evidence in sorted(groups.items())]
