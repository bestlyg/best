"""投影正文中已经逐字出现于当前查询的完整段落。"""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass
import re

from ...models import Evidence, SourceRef, TextSpan
from ...ports import SemanticStore
from ...recall_session import RecallRequest
from ...text import project_spans
from .composition import EvidenceComposer


_PARAGRAPH_BREAK = re.compile(r"\r?\n[ \t]*\r?\n(?:[ \t]*\r?\n)*")


def _paragraphs(text: str) -> Iterator[tuple[int, int]]:
    start = 0
    for boundary in _PARAGRAPH_BREAK.finditer(text):
        yield start, boundary.start()
        start = boundary.end()
    yield start, len(text)


@dataclass(frozen=True, slots=True)
class QueryOverlapConfig:
    """只省略满足最小长度的逐字段落。宿主须将召回查询完整提供给模型。"""

    minimum_chars: int = 120
    before_selection: bool = False

    def __post_init__(self):
        if type(self.minimum_chars) is not int or self.minimum_chars < 1:
            raise ValueError("The minimum overlapping paragraph length must be positive")
        if type(self.before_selection) is not bool:
            raise ValueError("Expected a boolean overlap selection option")


class QueryOverlapComposer(EvidenceComposer):
    """将独立原始来源投影为精确区间，可在选材前释放预算。"""

    def __init__(self, config: QueryOverlapConfig, delegate: EvidenceComposer, store: SemanticStore | None = None):
        if config.before_selection and store is None:
            raise ValueError("Overlap projection before selection requires a semantic store")
        self.config = config
        self.delegate = delegate
        self.store = store

    @staticmethod
    def _project(item: Evidence, duplicates: set[str]) -> Evidence:
        if not isinstance(item.ref, SourceRef) or item.spans or item.delivery_group:
            return item
        spans = []
        retained = None
        retained_end = 0
        removed = False
        for start, end in _paragraphs(item.text):
            paragraph = item.text[start:end].strip()
            if paragraph in duplicates:
                removed = True
                if retained is not None:
                    spans.append(TextSpan(retained, retained_end))
                    retained = None
            elif paragraph:
                if retained is None:
                    retained = start
                retained_end = end
        if retained is not None:
            spans.append(TextSpan(retained, retained_end))
        return project_spans(item, spans) if removed and spans else item

    async def compose(self, request: RecallRequest, ranked: Sequence[Evidence]) -> Sequence[Evidence]:
        query = request.query
        duplicates = {paragraph for start, end in _paragraphs(query)
                      if len(paragraph := query[start:end].strip()) >= self.config.minimum_chars}
        if not duplicates:
            return await self.delegate.compose(request, ranked)

        if self.config.before_selection:
            assert self.store is not None
            projections = {}
            for item in ranked:
                if request.access.permits(item.ref, request.allowed_refs):
                    projected = self._project(item, duplicates)
                    if projected is not item and len(projected.text) < len(item.text):
                        projections[item.ref] = projected
            # 工具交互可能还没组装，先核对可能被裁剪来源的定位，再由委托策略分配预算。
            if not projections:
                return await self.delegate.compose(request, ranked)
            locators = await self.store.source_locators(request.access, tuple(projections))
            safe = {ref: projected for ref, projected in projections.items()
                    if (locator := locators.get(ref)) is not None and not locator.get("pair_role")}
            return await self.delegate.compose(request, tuple(safe.get(item.ref, item) for item in ranked))

        selected = await self.delegate.compose(request, ranked)
        result = []
        for index, item in enumerate(selected):
            projected = self._project(item, duplicates)
            if projected is not item and request.cost(projected, index) <= request.cost(item, index):
                item = projected
            result.append(item)
        return tuple(result)
