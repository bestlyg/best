"""在已核验的同层依据中选材，不改变当前父版本与修订目标。"""

from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass

from ..models import MemoryRecord, MemoryRef


class SupportSelector(ABC):
    """决定额外依据的版本和顺序。只允许返回候选中已有的引用。"""

    @abstractmethod
    async def select(
        self, parent: MemoryRecord, candidates: Sequence[MemoryRecord],
    ) -> Sequence[MemoryRef]:
        """当前经历由整理器保留。返回空序列表示不追加同层依据。"""


@dataclass(frozen=True, slots=True)
class SupportBudget:
    """额外依据的正文字符总量。预算不包含当前经历、修订目标和协议字段。"""

    max_chars: int

    def __post_init__(self):
        if type(self.max_chars) is not int or self.max_chars < 1:
            raise ValueError("Support budget must be a positive integer")


class BudgetedSupportSelector(SupportSelector):
    """按候选顺序放入完整正文，过长的记录不占用后续记录的名额。"""

    def __init__(self, config: SupportBudget):
        self.config = config

    async def select(
        self, parent: MemoryRecord, candidates: Sequence[MemoryRecord],
    ) -> Sequence[MemoryRef]:
        remaining = self.config.max_chars
        refs = []
        for row in candidates:
            if row.content and len(row.content) <= remaining:
                refs.append(row.ref)
                remaining -= len(row.content)
        return tuple(refs)
