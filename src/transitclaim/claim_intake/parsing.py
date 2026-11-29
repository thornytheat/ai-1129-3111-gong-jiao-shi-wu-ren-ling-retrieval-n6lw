from datetime import datetime, timezone
import re
import unicodedata

from .contracts import Span

TOKENS = re.compile(r'[\u3400-\u9fff]|(?:(?![\u3400-\u9fff])[^\W\d_])+|\d+', flags=re.UNICODE)
CJK = re.compile(r'[\u3400-\u9fff]')
MAX_TEXT = 640


def fragments(text):
    anchors = []
    start = 0
    for end,char in enumerate(text):
        if end and not unicodedata.category(char).startswith('M') and char not in ('\ufe0f','\ufe0e'):
            anchors.append((start,end))
            start = end
    if text:
        anchors.append((start,len(text)))
    chunks=[]
    offsets=[]
    for start,end in anchors:
        folded=unicodedata.normalize('NFKC',text[start:end]).casefold()
        chunks.append(folded)
        offsets.extend([(start,end)]*len(folded))
    return ''.join(chunks),offsets


def tokenize(raw):
    from itertools import groupby
    canonical,source_map=fragments(raw)
    def category(ch):
        if CJK.fullmatch(ch):
            return 'han'
        if ch.isdecimal():
            return 'number'
        return 'letters' if ch.isalpha() else 'separator'
    answer=[]
    for kind,segment in groupby(enumerate(canonical),key=lambda pair:category(pair[1])):
        seq=list(segment)
        if kind=='separator':
            continue
        if kind=='han':
            for position,current in seq:
                answer.append(Span(current,*source_map[position]))
                if position<seq[-1][0]:
                    answer.append(Span(current+canonical[position+1],source_map[position][0],source_map[position+1][1]))
            continue
        origin=seq[0][0]; stop=seq[-1][0]
        answer.append(Span(canonical[origin:stop+1],source_map[origin][0],source_map[stop][1]))
    return tuple(answer)


def instant(value):
    if not isinstance(value,str) or 'T' not in value:
        raise ValueError('需要带时区的 ISO 8601 时间')
    parsed=datetime.fromisoformat(value.replace('Z','+00:00'))
    if parsed.utcoffset() is None:
        raise ValueError('时间必须含时区')
    return parsed.astimezone(timezone.utc)


def typed(value, kind):
    if kind=='text' and isinstance(value,str) and value.strip() and len(value)<=MAX_TEXT:
        return unicodedata.normalize('NFKC',value).strip()
    if kind=='int' and type(value) is int and 0<=value<=1_000_000_000:
        return value
    if kind=='bool' and type(value) is bool:
        return value
    if kind=='tags' and isinstance(value,list) and len(value)<=30:
        if all(isinstance(tag,str) and 0<len(tag.strip())<=80 for tag in value):
            return tuple(dict.fromkeys(unicodedata.normalize('NFKC',tag).strip() for tag in value))
    raise ValueError({'text':'应为非空文本','int':'应为非负整数','bool':'应为布尔值','tags':'应为短文本列表'}[kind])
