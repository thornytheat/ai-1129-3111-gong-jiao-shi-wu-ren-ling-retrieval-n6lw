from math import exp


def utility(found_item,request,context):
    marks=len(context['matching_marks'])/max(1,len(set(request['marks'])))
    delay=exp(-context['delay_minutes']/95)
    stop=1/(1+context['stop_gap'])
    return .39*marks+.19*context['color_match']+.23*delay+.19*stop, {'matched_feature_fraction':marks}


def postprocess(ranked, request):
    suggestions=[]
    for found_item in ranked:
        info=found_item.evidence
        suggestions.append({'record':found_item.key,'desk':info['custody_desk'],'shelf':info['public_shelf'],
                            'verify_claimant_description':len(info['matching_marks'])<2 or len(ranked)>1})
    ambiguous=[]
    for first,second in zip(ranked,ranked[1:]):
        common=set(first.evidence['matching_marks']) & set(second.evidence['matching_marks'])
        if common:
            ambiguous.append({'records':[first.key,second.key],'shared_public_marks':sorted(common)})
    return {'inspection_order':suggestions,'ambiguities':ambiguous,'identity_confirmation_required':True}
