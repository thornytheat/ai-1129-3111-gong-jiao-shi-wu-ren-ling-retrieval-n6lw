from functools import partial
from json import JSONDecodeError,loads
from pathlib import Path

TITLE='公交失物认领检索'
ROLE='公交失物招领专员'
FORM='失物登记单'
SCENARIO='线路站序与时间近邻、可公开匹配特征、认领状态'
HERE=Path(__file__).resolve().parents[2]
WORKBENCH=HERE/'workbench'
FEEDS={'catalog':HERE/'sample_data'/'公交失物入柜清单.json','requests':HERE/'sample_data'/'reference_requests.json'}


def invalid(value):
    raise ValueError(f'录入的数值 {value} 不是有限数')


def read_json(file):
    source=Path(file)
    if not source.is_file():
        raise FileNotFoundError(source.name)
    try:
        return loads(source.read_text(encoding='utf-8-sig'),parse_constant=invalid)
    except JSONDecodeError as error:
        raise ValueError(f'{source.name} 第 {error.lineno} 行无法解析') from error


def load_rows(category,given=None):
    selected=FEEDS[category] if given is None else given
    tabular=read_json(selected)
    if not isinstance(tabular,list):
        raise ValueError(f'{category} 需要按列表提供')
    return tabular


def source_records(path=None):
    return load_rows('catalog',path)


def case_records():
    catalog=load_rows('requests')
    indices={}
    for mark in catalog:
        if not isinstance(mark,dict) or not mark.get('key'):
            raise ValueError('内置单据缺少编号')
        key=mark['key']
        if key in indices:
            raise ValueError('内置单据编号冲突 '+key)
        indices[key]=mark
    return list(indices.values())
