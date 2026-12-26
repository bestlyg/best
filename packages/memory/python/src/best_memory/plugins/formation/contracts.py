"""记忆形成、批量形成和整理的插件契约。"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable, Iterable, Sequence
from typing import TypeVar

from ...models import ChangeEvent, MemoryRecord, MemoryRef, ReadScope, Revision, Source, SpaceRef
from ...ports import SemanticStore


_Row = TypeVar("_Row", Source, MemoryRecord)
ReviewInputGuard = Callable[[Sequence[Source]], Awaitable[None]]
CurateInputGuard = Callable[[Sequence[Source | MemoryRecord]], Awaitable[None]]


def formation_groups(
    observations: Iterable[tuple[_Row, ChangeEvent]], batch_chars: int | None,
) -> Iterable[list[tuple[_Row, ChangeEvent]]]:
    """保留每条有效输入的原文和事件。单条超长时独占一组，不截断证据。"""
    group: list[tuple[_Row, ChangeEvent]] = []
    size = 0
    for row, event in observations:
        text = row.text if isinstance(row, Source) else row.content
        if row.withdrawn or not text:
            continue
        if group and (batch_chars is None or size + len(text) > batch_chars):
            yield group
            group, size = [], 0
        group.append((row, event))
        size += len(text)
    if group:
        yield group


class Reviewer(ABC):
    """处理来源变更，提出直接引用来源版本的经历修订。"""

    uses_model = False
    copies_content = False
    consumes_layers: tuple[str, ...] = ("source",)
    produces_layers: tuple[str, ...] = ()

    @abstractmethod
    async def review(
        self, access: ReadScope, source: Source, event: ChangeEvent
    ) -> Sequence[Revision]:
        """为本次来源事件返回零个或多个经历修订，由引擎统一发布并推进消费偏移。"""


class BatchReviewer(Reviewer):
    """在同一空间内联合观察多个来源事件，并一次性提出批量修订。"""

    batch_size = 100

    async def review(
        self, access: ReadScope, source: Source, event: ChangeEvent
    ) -> Sequence[Revision]:
        for group in self.groups(((source, event),)):
            return await self.review_batch(access, group)
        return ()

    def groups(
        self, observations: Sequence[tuple[Source, ChangeEvent]],
    ) -> Iterable[Sequence[tuple[Source, ChangeEvent]]]:
        """每组交给一次模型调用，所有分组仍属于同一笔消费事务。"""
        return (observations,)

    async def review_guarded(
        self, access: ReadScope, observations: Sequence[tuple[Source, ChangeEvent]],
        *, check_inputs: ReviewInputGuard,
    ) -> Sequence[Revision]:
        """默认逐组核验后发出请求。多次请求的实现须在每次外发前核验对应来源。"""
        if self.uses_model:
            await check_inputs([source for source, _ in observations])
        return await self.review_batch(access, observations)

    @abstractmethod
    async def review_batch(
        self, access: ReadScope, observations: Sequence[tuple[Source, ChangeEvent]]
    ) -> Sequence[Revision]:
        """仅处理 groups 产生的一组已核验来源，由引擎统一提交全部提案与消费偏移。"""


class Curator(ABC):
    """根据父记忆及相关记录提炼下一层记忆，提出可追溯的修订。"""

    uses_model = False
    consumes_layers: tuple[str, ...] = ()
    produces_layers: tuple[str, ...] = ()

    def related_layers(self, parent: MemoryRecord) -> tuple[str, ...] | None:
        """声明相关记录的语义层。None 接受全部记忆层，空元组无需检索。"""
        return None

    def matches_related_subject(self, parent: MemoryRecord, row: MemoryRecord) -> bool:
        """声明整理目标的主体匹配策略。引擎独立检查空间、来源和派生权限。"""
        return row.subject == parent.subject

    def accepts_related(self, parent: MemoryRecord, row: MemoryRecord) -> bool:
        """在相关记录占用整理名额前做策略筛选，不能放宽已核验的读取与派生限制。"""
        return True

    async def curate_guarded(
        self, access: ReadScope, parent: MemoryRecord, event: ChangeEvent, related: Sequence[MemoryRecord], *,
        check_inputs: CurateInputGuard,
    ) -> Sequence[Revision]:
        """处理器已核验父版本。自行查找其他依据时，在模型调用前用同一守卫复核。"""
        return await self.curate(access, parent, event, related)

    @abstractmethod
    async def curate(
        self,
        access: ReadScope,
        parent: MemoryRecord,
        event: ChangeEvent,
        related: Sequence[MemoryRecord] = (),
    ) -> Sequence[Revision]:
        """根据本次父版本及相关记忆提出派生修订，由引擎统一提交。"""


class BatchCurator(Curator):
    """联合处理同一空间内的父记忆。选择回看时，历史依据的事件为 None，不重复消费。"""

    lookback_events = 0

    async def curate(
        self,
        access: ReadScope,
        parent: MemoryRecord,
        event: ChangeEvent,
        related: Sequence[MemoryRecord] = (),
    ) -> Sequence[Revision]:
        for group in self.groups(((parent, event),)):
            return await self.curate_batch(access, group)
        return ()

    def groups(
        self, observations: Sequence[tuple[MemoryRecord, ChangeEvent | None]],
    ) -> Iterable[Sequence[tuple[MemoryRecord, ChangeEvent | None]]]:
        """每组交给一次模型调用，所有分组仍属于同一笔消费事务。"""
        return (observations,)

    async def history_refs(
        self, store: SemanticStore, access: ReadScope, space: SpaceRef, before: int,
        observations: Sequence[tuple[MemoryRecord, ChangeEvent]],
    ) -> Sequence[MemoryRef]:
        """选择本批之前的历史依据。处理器在交给模型前重新核验读取范围及来源。"""
        prior = await store.changes_before(space, before, self.lookback_events)
        return tuple(change.object_ref for change in prior if isinstance(change.object_ref, MemoryRef))

    @abstractmethod
    async def curate_batch(
        self, access: ReadScope, observations: Sequence[tuple[MemoryRecord, ChangeEvent | None]]
    ) -> Sequence[Revision]:
        """仅处理 groups 产生的一组已核验父版本，返回本组派生修订。"""


class RevisionSelector(ABC):
    """在批量整理提交前，从引用本组父记忆的提案中选择可保留版本。"""

    uses_model = False

    @abstractmethod
    async def select(
        self, access: ReadScope, parents: Sequence[MemoryRecord], proposals: Sequence[Revision],
    ) -> frozenset[MemoryRef]:
        """只返回原提案的引用。收到的父版本已按同一请求范围重新核验。"""
