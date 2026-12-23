"""同一实例在写入和召回时共用的决策插件。"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from typing import TYPE_CHECKING

from ..models import Evidence, Source
from ..ports import Retriever
from ..recall_session import RecallRequest
from ..text import contains_term

if TYPE_CHECKING:
    from .retrieval.composition import OverflowExcerpt


class RoutingPolicy(ABC):
    """仅在已装配的能力里选择处理路径，不能改变授权、版本和预算。"""

    @abstractmethod
    def review(self, source: Source) -> bool:
        """判断这条可派生来源是否适合形成对话记忆。"""

    @abstractmethod
    def defer(self, query: str, retriever: Retriever) -> bool:
        """决定哪些通道仅在首批证据不足时执行。"""

    @abstractmethod
    def sufficient(self, request: RecallRequest, candidates: Sequence[Evidence]) -> bool:
        """检查首批合格证据能否满足本次查找和交付预算。"""

    @abstractmethod
    def excerpt(self, request: RecallRequest, candidates: Sequence[Evidence]) -> OverflowExcerpt | None:
        """在完整来源无法交付时选择原文窗口策略。"""

    @abstractmethod
    def rerank(self, candidates: Sequence[Evidence]) -> bool:
        """决定是否值得调用允许保留初排的模型重排器。"""


class AdaptiveRouting(RoutingPolicy):
    """依据来源类型、引号表达的查找意图和可比较的候选决定工作量。"""

    def __init__(self, overflow: OverflowExcerpt, vector: Retriever | None = None) -> None:
        self.overflow = overflow
        self.vector = vector

    def review(self, source: Source) -> bool:
        kind = source.locator.get("source_kind")
        if kind is not None:
            return kind == "message"
        return source.speaker not in ("tool", "system", "document")

    def defer(self, query: str, retriever: Retriever) -> bool:
        text = query.strip()
        return (retriever is self.vector and bool(text[1:-1].strip())
                and (text[0], text[-1]) in (('"', '"'), ("“", "”")))

    def sufficient(self, request: RecallRequest, candidates: Sequence[Evidence]) -> bool:
        phrase = request.query.strip()[1:-1].strip().casefold()
        return (bool(candidates) and request.cost(candidates[0], 0) <= request.budget
                and contains_term(candidates[0].text.casefold(), phrase))

    def excerpt(self, request: RecallRequest, candidates: Sequence[Evidence]) -> OverflowExcerpt | None:
        if any(request.cost(item, 0) <= request.budget for item in candidates):
            return None
        return self.overflow

    def rerank(self, candidates: Sequence[Evidence]) -> bool:
        return len(candidates) > 1
