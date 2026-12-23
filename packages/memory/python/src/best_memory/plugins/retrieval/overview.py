"""按原文位置覆盖长历史，适用于没有局部检索锚点的概览请求。"""

from collections import deque
from dataclasses import dataclass

from ...models import ReadScope, Candidate, Ref, SourceRef, TextSpan
from ...ports import Retriever, SemanticStore
from .transitions import source_position


@dataclass(frozen=True, slots=True)
class OverviewConfig:
    """控制单份来源的采样区间上限和各段的最大字符数。"""

    span_chars: int = 800
    max_spans_per_ref: int = 16

    def __post_init__(self):
        if type(self.span_chars) is not int or self.span_chars < 1:
            raise ValueError("Invalid overview span length")
        if type(self.max_spans_per_ref) is not int or self.max_spans_per_ref < 2:
            raise ValueError("Overview requires at least two possible intervals")


class OverviewRetriever(Retriever):
    """应用显式选择此通道。按会话和序号均匀抽样，不根据问题措辞切换策略。"""

    def __init__(self, config: OverviewConfig, store: SemanticStore):
        self.config = config
        self.store = store

    def _spans(self, length: int) -> tuple[TextSpan, ...]:
        width = self.config.span_chars
        if length <= width:
            return (TextSpan(0, length),)
        count = min(self.config.max_spans_per_ref, (length + width - 1) // width)
        # 两端优先，再逐层二分中间的空隙。紧预算只取前几个区间时也能覆盖尾部。
        order = [0, count - 1]
        gaps = deque([(0, count - 1)])
        while gaps:
            left, right = gaps.popleft()
            if right - left > 1:
                mid = (left + right) // 2
                order.append(mid)
                gaps.extend(((left, mid), (mid, right)))
        spans = []
        for index in order:
            start = index * (length - width) // (count - 1)
            spans.append(TextSpan(start, start + width))
        return tuple(spans)

    async def search(self, access: ReadScope, query: str, limit: int):
        return await self.search_scoped(access, query, limit, None)

    async def search_scoped(
        self, access: ReadScope, query: str, limit: int, allowed: frozenset[Ref] | None,
    ) -> tuple[Candidate, ...]:
        if limit < 1 or allowed == frozenset():
            return ()
        sources = []
        for ref in await self.store.candidates(access, allowed_refs=allowed):
            if not isinstance(ref, SourceRef):
                continue
            row = await self.store.source(ref)
            if row is None or not row.text or (position := source_position(row)) is None:
                continue
            space, connection, session, ordinal = position
            key = (space.space_id, connection, type(session).__name__, session, ordinal, ref.source_id)
            sources.append((key, ref, len(row.text)))
        sources.sort(key=lambda item: item[0])
        count = min(limit, len(sources))
        result = []
        for rank in range(count):
            index = rank * (len(sources) - 1) // max(count - 1, 1)
            _, ref, length = sources[index]
            result.append(Candidate(ref, 1 / (rank + 1), "overview", self._spans(length)))
        return tuple(result)
