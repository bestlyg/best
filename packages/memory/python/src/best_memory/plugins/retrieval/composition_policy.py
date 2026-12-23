"""按单次请求选择证据筛选和组装方式。"""

from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass

from ...models import Evidence, SourceRef
from ...ports import PassageFilter
from ...recall_session import RecallRequest
from .composition import EvidenceComposer


DEFAULT_COVERAGE_ATTRIBUTE = "evidence_coverage"


def requested_coverage(request: RecallRequest, attribute: str) -> str | None:
    """统一解释宿主声明，查找已发布证据和正常组装使用相同取值。"""
    coverage = (request.attributes or {}).get(attribute)
    if coverage is not None and coverage not in ("focused", "broad"):
        raise ValueError("Evidence coverage must be focused or broad")
    return coverage


@dataclass(frozen=True, slots=True)
class CompositionPlan:
    """将预算前的片段筛选和对应组装器绑定为同一个请求级选项。"""

    composer: EvidenceComposer
    filters: tuple[PassageFilter, ...] = ()


class CompositionPolicy(ABC):
    """从已授权和已排序的候选选择组装方案。返回 None 时沿用流水线配置。"""

    def before_source_rerank(self, request: RecallRequest, projected: Sequence[Evidence]) -> CompositionPlan | None:
        """可选地在来源重排前确定组装方案，改用融合顺序和本方案的片段处理。"""
        return None

    @abstractmethod
    async def choose(self, request: RecallRequest, ranked: Sequence[Evidence]) -> CompositionPlan | None:
        """确定本次请求的组装方案。引用、版本、预算和来源策略由原证据会话校验。"""


@dataclass(frozen=True, slots=True)
class CoverageCompositionConfig:
    """配置宿主覆盖需求字段和细粒度组装的长来源门槛。"""

    attribute: str = DEFAULT_COVERAGE_ATTRIBUTE
    min_source_chars: int = 4096
    skip_source_rerank: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.attribute, str) or not self.attribute.strip():
            raise ValueError("Expected an evidence coverage attribute name")
        if type(self.min_source_chars) is not int or self.min_source_chars < 1:
            raise ValueError("Expected a positive long source length")
        if type(self.skip_source_rerank) is not bool:
            raise ValueError("Expected a boolean source rerank option")


class CoverageCompositionPolicy(CompositionPolicy):
    """按宿主声明选择宽证据或细粒度证据的组装方案。"""

    def __init__(
        self, config: CoverageCompositionConfig, composer: EvidenceComposer, *,
        filters: Sequence[PassageFilter] = (),
        broad_composer: EvidenceComposer | None = None,
        broad_filters: Sequence[PassageFilter] = (),
    ) -> None:
        if broad_filters and broad_composer is None:
            raise ValueError("Broad coverage filters require a broad composer")
        self.config = config
        self.focused = CompositionPlan(composer, tuple(filters))
        if config.skip_source_rerank and not any(policy.uses_model for policy in self.focused.filters):
            raise ValueError("Skipping source reranking requires a model passage filter")
        self.broad = CompositionPlan(broad_composer, tuple(broad_filters)) if broad_composer is not None else None

    def _plan(self, request: RecallRequest, evidence: Sequence[Evidence]) -> CompositionPlan | None:
        coverage = requested_coverage(request, self.config.attribute)
        if coverage == "broad":
            return self.broad
        if coverage == "focused" and any(
            isinstance(item.ref, SourceRef) and len(item.text) >= self.config.min_source_chars for item in evidence
        ):
            return self.focused
        return None

    def before_source_rerank(self, request: RecallRequest, projected: Sequence[Evidence]) -> CompositionPlan | None:
        if self.config.skip_source_rerank and self._plan(request, projected) is self.focused:
            return self.focused
        return None

    async def choose(self, request: RecallRequest, ranked: Sequence[Evidence]) -> CompositionPlan | None:
        return self._plan(request, ranked)
