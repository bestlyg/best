"""优先交付宿主已经形成并排好顺序的完整证据。"""

from abc import ABC, abstractmethod
import asyncio
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from math import isfinite

from ...models import Evidence, Ref
from ...ports import RecallStrategy
from ...recall_session import RecallRequest, RecallSession
from .composition_policy import DEFAULT_COVERAGE_ATTRIBUTE, requested_coverage


@dataclass(frozen=True, slots=True)
class OrderedEvidenceAlternatives:
    """同一业务范围内按发布优先级排列的完整证据组。"""

    groups: tuple[tuple[Ref, ...], ...]
    is_current: Callable[[], Awaitable[bool]] | None = None


class OrderedEvidenceProvider(ABC):
    """用本次业务范围查找后台已发布的精确证据版本。"""

    @abstractmethod
    async def locate(self, request: RecallRequest) -> Sequence[Ref] | OrderedEvidenceAlternatives:
        """返回完整有序版本或备选组，未命中返回空序列。查找时禁止等待或启动形成。"""


@dataclass(frozen=True, slots=True)
class OrderedEvidenceConfig:
    """限制完整证据的在线查找时间，并指明宿主传入的覆盖需求字段。"""

    timeout_seconds: float = 0.5
    coverage_attribute: str = DEFAULT_COVERAGE_ATTRIBUTE

    def __post_init__(self) -> None:
        value = self.timeout_seconds
        if type(value) not in (int, float) or not isfinite(value) or value <= 0:
            raise ValueError("Ordered evidence timeout must be positive and finite")
        if not isinstance(self.coverage_attribute, str) or not self.coverage_attribute.strip():
            raise ValueError("Expected an evidence coverage attribute name")


class OrderedEvidenceRecall(RecallStrategy):
    """命中整组有效版本时按原序交付，否则沿用正常召回及其索引。"""

    def __init__(
        self, config: OrderedEvidenceConfig, provider: OrderedEvidenceProvider, delegate: RecallStrategy,
    ) -> None:
        self.config = config
        self.provider = provider
        self.delegate = delegate

    @property
    def consumer_ids(self) -> tuple[str, ...]:
        return self.delegate.consumer_ids

    async def sync_index(self, engine, access, space, *, through_seq=None) -> None:
        await self.delegate.sync_index(engine, access, space, through_seq=through_seq)

    async def recall(self, session: RecallSession) -> Sequence[Evidence]:
        request = session.request
        coverage = requested_coverage(request, self.config.coverage_attribute)
        if request.historical or request.source_queries:
            return await self.delegate.recall(session)
        if coverage == "focused":
            # 明确请求精确取证时，覆盖策略需要访问原召回的候选。
            session.count("ordered_evidence_delegated", 1)
            return await self.delegate.recall(session)

        deadline = asyncio.timeout(self.config.timeout_seconds)
        try:
            async with deadline:
                with session.measure("ordered_evidence.locate"):
                    publication = await self.provider.locate(request)
                    groups = (publication.groups if isinstance(publication, OrderedEvidenceAlternatives)
                              else (tuple(publication),))
                with session.measure("ordered_evidence.validate"):
                    check = publication.is_current if isinstance(publication, OrderedEvidenceAlternatives) else None

                    async def verify_publication() -> bool:
                        # 最终提交前仍要遵循本次目录查询及校验的整体等待上限。
                        assert check is not None
                        expires = deadline.when()
                        assert expires is not None
                        if asyncio.get_running_loop().time() >= expires:
                            return False
                        remaining = asyncio.timeout_at(expires)
                        try:
                            async with remaining:
                                return await check()
                        except TimeoutError:
                            if not remaining.expired():
                                raise
                            return False

                    for index, refs in enumerate(groups):
                        if evidence := await session.prepare_ordered(
                            refs, verify_publication=verify_publication if check is not None else None,
                        ):
                            if index:
                                session.count("ordered_evidence_alternative", index)
                            session.count("ordered_evidence_selected", len(evidence))
                            return evidence
        except TimeoutError:
            if not deadline.expired():
                raise
            session.count("ordered_evidence_timed_out", 1)

        session.count("ordered_evidence_delegated", 1)
        return await self.delegate.recall(session)
