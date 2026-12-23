"""按实例配置类型集合和允许的直接父类型。"""

from dataclasses import dataclass
from collections.abc import Mapping, Sequence

from ..models import MemoryRecord
from ..ports import DependencyPolicy


@dataclass(frozen=True)
class TypePolicy(DependencyPolicy):
    """键为注册类型，值为允许的父类型。空列表表示只接受直接来源。"""

    parents: Mapping[str, Sequence[str]]

    def __post_init__(self):
        for names in self.parents.values():
            if not isinstance(names, (tuple, list)) or not set(names) <= self.parents.keys():
                raise ValueError("Unknown dependency type")

    def validate(self, record: MemoryRecord, parents: Sequence[MemoryRecord]) -> None:
        allowed = self.parents.get(record.layer)
        if allowed is None or any(parent.layer not in allowed for parent in parents):
            raise ValueError("Unregistered memory type or forbidden dependency")
