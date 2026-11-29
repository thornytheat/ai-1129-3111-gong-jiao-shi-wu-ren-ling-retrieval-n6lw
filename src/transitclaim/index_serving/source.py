class LedgerSource:
    """只增版本化台账：补录与撤回都追加事件并推进版本，旧版本保持冻结可查。"""

    def __init__(self, events):
        if not isinstance(events,(list,tuple)):
            raise ValueError('台账必须为记录列表')
        self._versions=[tuple(events)]

    @property
    def version(self):
        return len(self._versions)

    def at(self, version=None):
        if version is None:
            version=self.version
        if type(version) is not int or not 1<=version<=self.version:
            raise ValueError(f'未知台账版本 {version}')
        return self._versions[version-1]

    def publish(self, entries):
        if not isinstance(entries,(list,tuple)) or not entries:
            raise ValueError('补录至少一条记录')
        for entry in entries:
            if not isinstance(entry,dict) or not entry.get('id'):
                raise ValueError('补录记录缺少标识')
        self._versions.append(self.at()+tuple(entries))
        return self.version

    def withdraw(self, key, moment):
        if moment.utcoffset() is None:
            raise ValueError('撤回时间必须含时区')
        related=[event for event in self.at() if isinstance(event,dict) and event.get('id')==key]
        if not related:
            raise ValueError(f'台账中不存在 {key}')
        latest=max(related,key=lambda event:event.get('revision') or 0)
        if latest.get('status')=='retired':
            raise ValueError(f'{key} 已撤回')
        stamp=moment.isoformat()
        retired={**latest,'revision':(latest.get('revision') or 0)+1,'status':'retired',
                 'published_at':stamp,'effective_from':stamp,'effective_to':None}
        self._versions.append(self.at()+(retired,))
        return self.version
