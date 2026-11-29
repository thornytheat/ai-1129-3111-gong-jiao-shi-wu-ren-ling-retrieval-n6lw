from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ClaimFunnel:
    available: int
    recalled: int
    admitted: int
    shown: int
    isolated: int

    def verify(self):
        if self.isolated<0 or not self.available>=self.recalled>=self.admitted>=self.shown>=0:
            raise ValueError('候选量守恒校验失败')

    @property
    def status(self):
        if self.shown:
            return '可复核'
        if not self.available:
            return '快照为空'
        return '候选均未放行' if self.recalled else '未召回候选'


@dataclass(frozen=True, slots=True)
class Judgment:
    graded: dict[str,int]
    label: str

    @property
    def positives(self):
        return frozenset(key for key,grade in self.graded.items() if grade>0)
