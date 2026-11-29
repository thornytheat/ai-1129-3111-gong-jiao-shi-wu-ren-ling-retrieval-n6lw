from contextlib import closing
from sqlite3 import connect
from datetime import timezone
from functools import singledispatch
from collections import defaultdict
from datetime import datetime
from decimal import Decimal
import hashlib
import json
import math

from .contracts import Isolation, CustodyRecord, CustodyLedger

SCHEMA = {'line': 'text',
 'stop': 'int',
 'found': 'int',
 'kind': 'text',
 'color': 'text',
 'marks': ['text'],
 'custody': 'text',
 'desk': 'text',
 'shelf': 'text'}


def utc(value):
    if not isinstance(value,str):
        raise ValueError('记录缺少带时区时间')
    when=datetime.fromisoformat(value.replace('Z','+00:00'))
    if when.utcoffset() is None:
        raise ValueError('记录时间无时区')
    return when


def canonical(data):
    return json.dumps(data,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False)


def atomic(value, expected):
    match expected:
        case 'bool':
            return value is True or value is False
        case 'text':
            return isinstance(value,str) and 0<len(value.strip()) and len(value)<=640
        case 'int':
            return type(value) is int and value in range(1_000_000_001)
        case 'number':
            return type(value) in {int,float} and math.isfinite(value) and 0<=value<=10**9
    return False


@singledispatch
def conforms(expected,value):
    return atomic(value,expected)


@conforms.register(list)
def array_spec(expected,value):
    return isinstance(value,list) and len(value)<=48 and all(conforms(expected[0],element) for element in value)


@conforms.register(tuple)
def pair_spec(expected,value):
    if not isinstance(value,list) or len(value)!=len(expected):
        return False
    return all(conforms(description,element) for description,element in zip(expected,value))


def matches(value,spec):
    return conforms(spec,value)


def record(ref,entry,release,left,right,digest):
    raw=entry.get('facts')
    if not isinstance(raw,dict):
        raise ValueError('业务字段缺失或类型异常')
    selected={}
    for column,description in SCHEMA.items():
        actual=raw.get(column)
        if not conforms(description,actual):
            raise ValueError('业务字段缺失或类型异常')
        selected[column]=actual
    problems=verify_facts(selected)
    if problems:
        raise ValueError('、'.join(problems))
    facets=tuple(entry.get(name) for name in ('title','index_text','group'))
    if any(not atomic(text,'text') for text in facets):
        raise ValueError('需完整登记描述字段')
    return CustodyRecord(ref,entry['revision'],release,left,right,entry['status'],*facets,selected,digest)





LATEST_ROWS='''
    SELECT entity, signed, fingerprint, live_from, live_to, payload
    FROM (
        SELECT *, DENSE_RANK() OVER (PARTITION BY entity ORDER BY revision DESC, signed DESC) AS precedence
        FROM revisions WHERE signed <= ? AND live_from <= ? AND (live_to IS NULL OR ? < live_to)
    ) AS effective
    WHERE precedence=1 ORDER BY entity, fingerprint
'''


def staging_rows(source, flags, moment):
    for entry in source:
        entity=entry.get('id') if isinstance(entry,dict) else None
        if not matches(entity,'text'):
            flags.add(('未标识记录','标识缺失'))
            continue
        try:
            signed=utc(entry.get('published_at'))
            if signed>moment:
                continue
            begin=utc(entry.get('effective_from'))
            expire=utc(entry['effective_to']) if entry.get('effective_to') is not None else None
            revision=entry.get('revision')
            if expire is not None and expire<=begin:
                raise ValueError('生效区间倒置')
            if type(revision) is not int or revision<1 or entry.get('status') not in ('live','retired'):
                raise ValueError('修订或状态无效')
            payload=canonical(entry)
            stamp=lambda dt:dt.astimezone(timezone.utc).isoformat()
            yield entity,revision,stamp(signed),stamp(begin),stamp(expire) if expire else None,hashlib.sha256(payload.encode()).hexdigest(),payload
        except (TypeError,ValueError) as problem:
            flags.add((entity,str(problem)))


def materialize(events, moment):
    from itertools import groupby
    issues=set()
    accepted=[]
    with closing(connect(':memory:')) as ledger:
        ledger.execute('CREATE TABLE revisions(entity, revision, signed, live_from, live_to, fingerprint, payload)')
        ledger.executemany('INSERT INTO revisions VALUES (?, ?, ?, ?, ?, ?, ?)',staging_rows(events,issues,moment))
        now=moment.astimezone(timezone.utc).isoformat()
        cursor=ledger.execute(LATEST_ROWS,(now,now,now))
        for entity,custody_station in groupby(cursor,key=lambda found_item:found_item[0]):
            choices={rev[2]:rev for rev in custody_station}
            if len(choices)>1:
                issues.add((entity,'同一修订存在冲突'))
                continue
            _,signed,checksum,begin,expire,payload=choices.popitem()[1]
            data=json.loads(payload)
            if data['status']=='retired':
                issues.add((entity,'已下架'))
                continue
            try:
                accepted.append(record(entity,data,utc(signed),utc(begin),utc(expire) if expire else None,checksum))
            except ValueError as error:
                issues.add((entity,str(error)))
    fingerprint=hashlib.sha256(canonical([(a.key,a.revision,a.title,a.group,a.index_text,a.facts) for a in accepted]).encode()).hexdigest()
    return CustodyLedger(tuple(accepted),tuple(Isolation(*entry) for entry in sorted(issues)),fingerprint)


def verify_facts(found_item):
    checks=[(0<=found_item['found']<1440,'拾获时分无效'),
            (found_item['custody'] in ('held','claimed','transferred'),'入柜状态错误'),
            (found_item['stop']>0,'站序从一开始')]
    return [label for allowed,label in checks if not allowed]
