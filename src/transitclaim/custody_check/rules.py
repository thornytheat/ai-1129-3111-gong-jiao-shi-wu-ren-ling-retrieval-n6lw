def screen(found_item,request,context):
    checks=[(context['same_line'],'线路不同'),(0<=context['stop_gap']<=6,'站序不在下车后六站'),
            (0<=context['delay_minutes']<=180,'拾获不在三小时内'),(request['kind']==found_item['kind'],'物品类别不同'),
            (found_item['custody']=='held','物品已不在柜'),(context['color_match'] or context['matching_marks'],'缺少可公开识别特征')]
    return [label for ok,label in checks if not ok]


def collection_requirements(found_item, claim_details, context):
    return {'claim_custody_status':found_item['custody'],'declared_stop':claim_details['stop'],
            'unconfirmed_public_marks':sorted(set(claim_details['marks'])-set(found_item['marks'])),
            'delay_within_window':0<=context['delay_minutes']<=180}
