from .contracts import CustodyLedger
from .mapping import materialize


def snapshot(events,as_of) -> CustodyLedger:
    if not isinstance(events,(list,tuple)):
        raise ValueError('台账必须为记录列表')
    if len(events)>5000:
        raise ValueError('单次台账最多 5000 条记录')
    view=materialize(events,as_of)
    view.assert_unique()
    return view


def snapshot_receipt(view):
    isolation=[{'id':flag.key,'reason':flag.reason} for flag in view.isolated]
    return {'stamp':view.stamp,'visible':len(view.rows),'isolated':len(isolation),'issues':isolation,
            'records':[{'id':found_item.key,'revision':found_item.revision,'title':found_item.title,'group':found_item.group,
                        'published_at':found_item.published.isoformat()} for found_item in view.rows]}


def reconcile_snapshots(before,after):
    older={found_item.key:found_item for found_item in before.rows}
    newer={found_item.key:found_item for found_item in after.rows}
    retained=older.keys()&newer.keys()
    updates=[key for key in sorted(retained) if older[key]!=newer[key]]
    return {'added':sorted(newer.keys()-older.keys()),'removed':sorted(older.keys()-newer.keys()),
            'updated':updates,'stable':sorted(retained-set(updates)),
            'old_stamp':before.stamp,'new_stamp':after.stamp}
