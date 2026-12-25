"""按会话重建原始顺序并组织相邻证据。"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, replace
from collections.abc import Iterable, Mapping, Sequence
from itertools import groupby
from math import isfinite
from types import MappingProxyType
from .transitions import session_locator
from .composition import BudgetComposer, EvidenceComposer, select_evidence_blocks, source_interactions
from ...recall_session import CompositionDecision, RecallRequest
from ...models import JSON, Evidence, MemoryRef, Ref, SourceRef, TextChunk, TextSpan
from ...ports import PairScorer, PassageFilter, SemanticStore
from ...text import terms


def _session_order(
    items: Sequence[Ref], locators: Mapping[SourceRef, Mapping[str, JSON]],
    *, group_adjacent: bool = False, movable: set[Ref] | None = None,
) -> tuple[list[Ref], dict[Ref, tuple]]:
    """默认在各会话自己的位置内复序。成段模式只聚合原序号连续的已选引用。"""
    refs = list(items)
    positions: dict[Ref, tuple] = {}
    groups: dict[tuple, list[tuple[int, int]]] = {}
    incomplete = set()
    for index, ref in enumerate(refs):
        if not isinstance(ref, SourceRef) or ref not in locators:
            continue
        if (locator := session_locator(ref, locators[ref])) is None:
            continue
        key, ordinal = locator
        if ordinal is None:
            incomplete.add(key)
        else:
            groups.setdefault(key, []).append((ordinal, index))
    blocks: dict[int, list[Ref]] = {}
    for key, group in groups.items():
        # 只检查本次可见的入选项。序号不必连续，但组内缺失或重复时不能推断顺序和邻接关系。
        if key in incomplete or len({ordinal for ordinal, _ in group}) != len(group):
            continue
        for ordinal, index in group:
            positions[refs[index]] = (*key, ordinal)
        # 固定位置的原话仍参与会话完整性检查，只有允许移动的项才参加排序。
        if movable is not None:
            group = [(ordinal, index) for ordinal, index in group if refs[index] in movable]
        if group_adjacent:
            # 连续序号减去排序后的位置为常数。每段占用该段中最靠前的名次，断点两侧独立竞争。
            for _, run in groupby(enumerate(sorted(group)), key=lambda row: row[1][0] - row[0]):
                indices = [i for _, (_, i) in run]
                if len(indices) > 1:
                    for i in indices:
                        blocks[i] = []
                    blocks[min(indices)] = [refs[i] for i in indices]
        else:
            ordered = [refs[index] for _, index in sorted(group)]
            for (_, index), ref in zip(group, ordered, strict=True):
                refs[index] = ref
    if blocks:
        refs = [item for i, ref in enumerate(refs) for item in blocks.get(i, [ref])]
    return refs, positions


@dataclass(frozen=True, slots=True)
class SelectionProtectionConfig:
    """宿主指定原选择中不能因重排丢失的角色及完整交互。"""

    preserve_roles: tuple[str, ...] = ()
    preserve_complete: bool = False

    def __post_init__(self):
        if type(self.preserve_complete) is not bool:
            raise ValueError("Complete pair protection must be boolean")
        if (not isinstance(self.preserve_roles, (tuple, list))
                or any(not isinstance(role, str) or not role.strip() for role in self.preserve_roles)):
            raise ValueError("Expected nonempty source role names")
        object.__setattr__(self, "preserve_roles", tuple(self.preserve_roles))

    def protected(
        self, locators: Mapping[SourceRef, Mapping[str, JSON]], ranked: Sequence[Evidence], baseline: Sequence[Evidence],
    ) -> set[Ref]:
        """在全体可见候选中消除配对歧义，只保护原来已完整入选的交互。"""
        chosen = {item.ref for item in baseline}
        required: set[Ref] = {ref for ref, loc in locators.items()
                              if ref in chosen and loc.get("role") in self.preserve_roles}
        if self.preserve_complete:
            complete = {item.ref for item in baseline if not item.spans}
            for parent, *responses in source_interactions(ranked, locators):
                ref = ranked[parent].ref
                if ref in complete:
                    for index in responses:
                        if ranked[index].ref in complete:
                            required.update((ref, ranked[index].ref))
        return required


class AnchorComposer(EvidenceComposer):
    """在首个命中的连续段内成组预留，默认包含整段。必需成员无法一起交付时沿用原选择。"""

    def __init__(self, store: SemanticStore, delegate: EvidenceComposer, *,
                 config: SelectionProtectionConfig = SelectionProtectionConfig()):
        self.store = store
        self.delegate = delegate
        self.config = config

    def required_ordinals(self, start: int, anchor: int, end: int) -> Sequence[int]:
        """按原序选取必须同时交付的成员，范围仅限锚点所在的连续候选段。"""
        return range(start, end + 1)

    async def compose(self, request, ranked):
        baseline = await self.delegate.compose(request, ranked)
        if not baseline or len(baseline) == len(ranked) or not isinstance(baseline[0].ref, SourceRef):
            return baseline
        refs = [item.ref for item in ranked if isinstance(item.ref, SourceRef)]
        locators = await self.store.source_locators(request.access, refs)
        _, positions = _session_order(refs, locators)
        anchor = positions.get(baseline[0].ref)
        if anchor is None:
            return baseline
        # 只在已核验的完整原话中向两边连续走。没有入围的引用或裁剪过的正文都是断点。
        items = {positions[item.ref]: item for item in ranked if item.ref in positions and not item.spans}
        if anchor not in items:
            return baseline
        *key, start = anchor
        end = start
        while (*key, start - 1) in items:
            start -= 1
        while (*key, end + 1) in items:
            end += 1
        required_positions = self.required_ordinals(start, anchor[-1], end)
        if len(required_positions) > request.limit:
            return baseline
        block = [items[(*key, n)] for n in required_positions]
        required = {item.ref for item in block}
        if required.issubset(item.ref for item in baseline):
            return baseline
        remainder = [item for item in ranked if item.ref not in required]
        selected = await self.delegate.compose(request, block + remainder)
        if not required.issubset(item.ref for item in selected if not item.spans):
            return baseline
        protected = self.config.protected(locators, ranked, baseline)
        if protected.issubset(item.ref for item in selected if not item.spans):
            return selected
        # 只有原先受保护的证据被挤掉时，才在连续段之后为这些引用优先留位。
        repaired = block + sorted(remainder, key=lambda item: item.ref not in protected)
        selected = await self.delegate.compose(request, repaired)
        return selected if (required | protected).issubset(item.ref for item in selected if not item.spans) else baseline


class BoundaryComposer(AnchorComposer):
    """优先保留连续段的起点、首个命中与末端状态。其余成员仍按原相关性竞争。"""

    def required_ordinals(self, start: int, anchor: int, end: int) -> Sequence[int]:
        return sorted({start, anchor, end})


@dataclass(frozen=True, slots=True)
class NeighborConfig(SelectionProtectionConfig):
    """可要求两条不同发言中的查询词各有补充，再使用邻接名次。"""

    require_complementary_terms: bool = False

    def __post_init__(self):
        SelectionProtectionConfig.__post_init__(self)
        if type(self.require_complementary_terms) is not bool:
            raise ValueError("Complementary query terms option must be boolean")


class NeighborComposer(EvidenceComposer):
    """仅用本次候选中相邻原话的原始名次辅助选材，再按宿主预算交付。"""

    def __init__(self, store: SemanticStore, delegate: EvidenceComposer, *,
                 config: SelectionProtectionConfig = NeighborConfig()):
        self.store = store
        self.delegate = delegate
        self.config = config
        self.require_complementary_terms = isinstance(config, NeighborConfig) and config.require_complementary_terms

    async def compose(self, request, ranked):
        refs = [item.ref for item in ranked]
        sources = [ref for ref in refs if isinstance(ref, SourceRef)]
        locators = await self.store.source_locators(request.access, sources)
        _, positions = _session_order(refs, locators)
        original = {positions[ref]: i for i, ref in enumerate(refs) if ref in positions}
        matches: tuple[set[str], ...] = ()
        if self.require_complementary_terms:
            query_terms = set(terms(request.query))
            matches = tuple(query_terms.intersection(terms(item.text)) for item in ranked)

        def priority(index: int) -> int:
            position = positions.get(refs[index])
            if position is None:
                return 2 * index
            *key, n = position
            best = index
            # 只用更靠前邻居的原始名次，避免沿会话递推。
            for ordinal in (n - 1, n + 1):
                other = original.get((*key, ordinal), index)
                if other >= best:
                    continue
                if matches and (ranked[index].speaker == ranked[other].speaker
                                or not matches[index] - matches[other] or not matches[other] - matches[index]):
                    continue
                best = other
            return index + best

        indices = sorted(range(len(ranked)), key=priority)
        if all(i == j for i, j in enumerate(indices)):
            return await self.delegate.compose(request, ranked)
        ordered = [ranked[i] for i in indices]
        selected = await self.delegate.compose(request, ordered)
        if not self.config.preserve_roles and not self.config.preserve_complete:
            return selected
        delivered = {item.ref for item in selected if not item.spans}
        baseline = await self.delegate.compose(request, ranked)
        required = self.config.protected(locators, ranked, baseline)
        if required <= delivered:
            return selected
        # 只固定原本能交付的受保护引用在候选队列中的位置，其余候选仍按邻接优先级竞争。
        movable = iter(item for item in ordered if item.ref not in required)
        pinned = [item if item.ref in required else next(movable) for item in ranked]
        # 位置费、正文长度和层限额仍可能挤掉必需项，由原组装器重新计费，失败才整批退回。
        repaired = await self.delegate.compose(request, pinned)
        return repaired if required.issubset(item.ref for item in repaired if not item.spans) else baseline


def _speaker_pairs(
    ranked: Sequence[Evidence], locators: Mapping[SourceRef, Mapping[str, JSON]], roles: tuple[str, ...],
) -> Iterable[tuple[int, int]]:
    """只用同会话的连续序号和发言角色识别两条完整原话。"""
    _, positions = _session_order([item.ref for item in ranked], locators)
    indices = {position: i for i, item in enumerate(ranked)
               if not item.spans and (position := positions.get(item.ref)) is not None}
    for (*session, ordinal), first in indices.items():
        second = indices.get((*session, ordinal + 1))
        if second is not None and (ranked[first].speaker, ranked[second].speaker) == roles:
            yield first, second


@dataclass(frozen=True, slots=True)
class RetainedNeighborConfig:
    """保留原交付前缀，可依据已声明的回复关系或原始发言顺序补证。"""

    retain_percent: int = 90
    interaction_only: bool = False
    adjacent_speakers: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if type(self.retain_percent) is not int or not 1 <= self.retain_percent <= 100:
            raise ValueError("Retained evidence percentage must be an integer from 1 to 100")
        if type(self.interaction_only) is not bool:
            raise ValueError("Interaction-only selection must be boolean")
        speakers = self.adjacent_speakers
        if (not isinstance(speakers, (tuple, list)) or len(speakers) not in (0, 2)
                or any(not isinstance(role, str) or not role.strip() for role in speakers)
                or len(set(speakers)) != len(speakers)):
            raise ValueError("Expected two distinct adjacent speaker roles")
        if self.interaction_only and speakers:
            raise ValueError("Choose explicit interactions or adjacent speaker roles")
        object.__setattr__(self, "adjacent_speakers", tuple(speakers))


class RetainedNeighborComposer(EvidenceComposer):
    """固定原交付前缀，再让相邻原话或有明确关联的回复竞争剩余预算。"""

    def __init__(self, store: SemanticStore, *, config: RetainedNeighborConfig = RetainedNeighborConfig(),
                 delegate: EvidenceComposer | None = None) -> None:
        self.store = store
        self.config = config
        self.delegate = BudgetComposer() if delegate is None else delegate

    async def compose(self, request: RecallRequest, ranked: Sequence[Evidence]) -> Sequence[Evidence]:
        baseline = await self.delegate.compose(request, ranked)
        keep = (self.config.retain_percent * len(baseline) + 99) // 100
        if keep == len(baseline):
            return baseline
        prefix = tuple(baseline[:keep])
        locators = await self.store.source_locators(
            request.access, [item.ref for item in ranked if isinstance(item.ref, SourceRef)],
        )
        if self.config.interaction_only:
            groups = source_interactions(ranked, locators)
            return await self._complete_groups(request, ranked, baseline, prefix, groups)
        if roles := self.config.adjacent_speakers:
            return await self._complete_groups(
                request, ranked, baseline, prefix, _speaker_pairs(ranked, locators, roles),
            )
        by_position: dict[tuple, SourceRef | None] = {}
        for ref, locator in locators.items():
            if (position := session_locator(ref, locator)) is not None and position[1] is not None:
                key = (*position[0], position[1])
                by_position[key] = None if key in by_position else ref
        positions = {ref: position for position, ref in by_position.items() if ref is not None}
        priority: dict[Ref, int] = {}
        for rank, anchor in enumerate(prefix):
            if anchor.spans or not isinstance(anchor.ref, SourceRef) or anchor.ref not in positions:
                continue
            *session, ordinal = positions[anchor.ref]
            for offset in (-1, 1):
                if (neighbor := by_position.get((*session, ordinal + offset))) is not None:
                    priority.setdefault(neighbor, rank)
        if not priority:
            return baseline
        retained = {item.ref for item in prefix}
        remainder = sorted((item for item in ranked if item.ref not in retained),
                           key=lambda item: priority.get(item.ref, keep))
        selected = await self.delegate.compose(request, (*prefix, *remainder))
        return selected if tuple(selected[:keep]) == prefix else baseline

    async def _complete_groups(
        self, request: RecallRequest, ranked: Sequence[Evidence], baseline: Sequence[Evidence],
        prefix: tuple[Evidence, ...], groups: Iterable[tuple[int, ...]],
    ) -> Sequence[Evidence]:
        """只提升已选锚点的组内成员，并保住原先已交付的完整组。"""
        anchors = {item.ref: rank for rank, item in enumerate(prefix) if not item.spans}
        full = {item.ref for item in baseline if not item.spans}
        retained = {item.ref for item in prefix}
        protected: set[Ref] = set()
        pending: list[set[Ref]] = []
        priority: dict[Ref, int] = {}
        for group in groups:
            members = {ranked[index].ref for index in group}
            if members <= full:
                protected.update(members)
            elif matches := members & anchors.keys():
                pending.append(members)
                priority.update(dict.fromkeys(members - retained, min(anchors[ref] for ref in matches)))
        if not pending:
            return baseline
        remainder = sorted((item for item in ranked if item.ref not in retained),
                           key=lambda item: priority.get(item.ref, len(prefix)))
        selected = await self.delegate.compose(request, (*prefix, *remainder))
        delivered = {item.ref for item in selected if not item.spans}
        # 多返回交互完整补齐后才采用新排序，避免仅由挤走原完整组带来表面收益。
        if tuple(selected[:len(prefix)]) == prefix and protected <= delivered and any(
            members <= delivered for members in pending
        ):
            return selected
        return baseline


@dataclass(frozen=True, slots=True)
class AdjacentSpeakersConfig:
    """按宿主指定的两个发言角色识别相邻原话。"""

    adjacent_speakers: tuple[str, ...] = ("user", "assistant")

    def __post_init__(self) -> None:
        roles = self.adjacent_speakers
        if (not isinstance(roles, (tuple, list)) or len(roles) != 2
                or any(not isinstance(role, str) or not role.strip() for role in roles)
                or roles[0] == roles[1]):
            raise ValueError("Expected two distinct adjacent speaker roles")
        object.__setattr__(self, "adjacent_speakers", tuple(roles))


class SpeakerPairRankComposer(EvidenceComposer):
    """给同会话相邻发言确定共同顺位，可将一对原话作为一个交付单位。"""

    def __init__(
        self, config: AdjacentSpeakersConfig, store: SemanticStore, delegate: EvidenceComposer | None = None,
    ) -> None:
        self.config = config
        self.store = store
        self.delegate = delegate

    async def compose(self, request: RecallRequest, ranked: Sequence[Evidence]) -> Sequence[Evidence]:
        if any(item.delivery_group for item in ranked):
            if self.delegate is not None:
                return await self.delegate.compose(request, ranked)
            blocks = (tuple(entries) for _, entries in groupby(
                ranked, key=lambda item: item.delivery_group or (item.ref,),
            ))
            # 外层传入的组可能已有成员被筛选，只交付仍完整且保持原序的组。
            return select_evidence_blocks(request, (
                block for block in blocks
                if not block[0].delivery_group or (
                    tuple(item.ref for item in block) == block[0].delivery_group
                    and all(not item.spans for item in block)
                )
            ))

        refs = tuple(item.ref for item in ranked if isinstance(item.ref, SourceRef)
                     and request.access.permits(item.ref, request.allowed_refs))
        locators = await self.store.source_locators(request.access, refs) if len(refs) >= 2 else {}
        pairs = tuple(
            (left, right) for left, right in _speaker_pairs(ranked, locators, self.config.adjacent_speakers)
            if all(not locators[ranked[index].ref].get("pair_role") for index in (left, right))
        )
        if not pairs:
            if self.delegate is not None:
                return await self.delegate.compose(request, ranked)
            return select_evidence_blocks(request, ((item,) for item in ranked))

        grouped = {index for pair in pairs for index in pair}
        ordered = [(index + 1, index, (item,)) for index, item in enumerate(ranked) if index not in grouped]
        for left, right in pairs:
            # 名次调和平均等价于平均倒数名次；时间顺序用于确定组内呈现。
            priority = 2 * (left + 1) * (right + 1) / (left + right + 2)
            members = (ranked[left], ranked[right])
            if self.delegate is None:
                order = tuple(item.ref for item in members)
                members = tuple(replace(item, delivery_group=order) for item in members)
            ordered.append((priority, min(left, right), members))
        blocks = tuple(block for _, _, block in sorted(ordered, key=lambda row: row[:2]))
        if self.delegate is not None:
            return await self.delegate.compose(request, tuple(item for block in blocks for item in block))
        return select_evidence_blocks(request, iter(blocks))


class AdjacentSwapComposer(EvidenceComposer):
    """在预算用尽时，用一条相邻原话替换排名较低且独立的原话。"""

    def __init__(self, config: AdjacentSpeakersConfig, store: SemanticStore, delegate: EvidenceComposer):
        self.config = config
        self.store = store
        self.delegate = delegate

    async def compose(self, request: RecallRequest, ranked: Sequence[Evidence]) -> Sequence[Evidence]:
        omitted: set[Ref] = set()

        def observe(decision: CompositionDecision, ref: Ref) -> None:
            if decision.reason == "character_budget":
                omitted.add(ref)
            if request.composition is not None:
                request.composition(decision, ref)

        baseline = tuple(await self.delegate.compose(replace(request, composition=observe), ranked))
        if not omitted or not baseline:
            return baseline
        raw = {item.ref: (rank, item) for rank, item in enumerate(ranked)
               if isinstance(item.ref, SourceRef) and not item.spans and not item.delivery_group}
        locators = await self.store.source_locators(
            request.access, [item.ref for item in ranked if isinstance(item.ref, SourceRef)],
        )
        partners: dict[Ref, Ref] = {}
        for before, after in _speaker_pairs(ranked, locators, self.config.adjacent_speakers):
            left, right = ranked[before].ref, ranked[after].ref
            if left in raw and right in raw:
                partners[left], partners[right] = right, left
        chosen = {item.ref for item in baseline}
        cited = {ref for item in baseline if not isinstance(item.ref, SourceRef) for ref in item.sources}
        paired = {ranked[index].ref for group in source_interactions(ranked, locators) for index in group}
        protected = chosen | cited
        anchors = sorted((raw[item.ref][0], index, item) for index, item in enumerate(baseline)
                         if item.ref in raw and item.ref in partners and not item.spans and not item.delivery_group)
        removable = sorted(
            ((raw[item.ref][0], index) for index, item in enumerate(baseline)
             if item.ref in raw and not item.spans and not item.delivery_group
             and item.ref not in cited and item.ref not in paired and partners.get(item.ref) not in protected),
            reverse=True,
        )
        for rank, index, anchor in anchors:
            partner = partners[anchor.ref]
            if partner not in omitted or partner in protected:
                continue
            _, added = raw[partner]
            insert = index + (anchor.speaker == self.config.adjacent_speakers[0])
            for victim_rank, victim in removable:
                if victim_rank <= rank:
                    break
                trial = list(baseline)
                trial.insert(insert, added)
                del trial[victim + (insert <= victim)]
                if sum(request.cost(item, i) for i, item in enumerate(trial)) > request.budget:
                    continue
                # 只让原委托确认一次可负担替换，避免绕过层、角色或宿主预算。
                decisions: list[tuple[CompositionDecision, Ref]] = []

                def record(decision: CompositionDecision, ref: Ref) -> None:
                    decisions.append((decision, ref))

                test = replace(request, composition=record if request.composition is not None else None)
                selected = tuple(await self.delegate.compose(test, trial))
                if selected != tuple(trial):
                    return baseline
                if request.composition is not None:
                    for decision, ref in decisions:
                        request.composition(decision, ref)
                return selected
        return baseline


@dataclass(frozen=True, slots=True)
class ScoredNeighborConfig:
    """限制从多少个已选原话找邻句，以及等待在线评分的最长时间。"""

    anchors: int = 8
    score_timeout_seconds: float = 2.0

    def __post_init__(self) -> None:
        if type(self.anchors) is not int or self.anchors < 1:
            raise ValueError("Neighbor anchor count must be positive")
        if (type(self.score_timeout_seconds) not in (int, float)
                or not isfinite(self.score_timeout_seconds) or self.score_timeout_seconds <= 0):
            raise ValueError("Neighbor score timeout must be positive and finite")


class ScoredNeighborComposer(EvidenceComposer):
    """条数触顶时为已选靠前原话补一条相关邻句，保留其余交付。"""

    def __init__(
        self, config: ScoredNeighborConfig, store: SemanticStore, delegate: EvidenceComposer, scorer: PairScorer,
    ) -> None:
        self.config, self.store, self.delegate, self.scorer = config, store, delegate, scorer

    async def compose(self, request: RecallRequest, ranked: Sequence[Evidence]) -> Sequence[Evidence]:
        baseline = tuple(await self.delegate.compose(request, ranked))
        score_sources = request.score_sources
        if score_sources is None or not baseline or len(baseline) != request.limit or len(ranked) <= len(baseline):
            return baseline
        tail = baseline[-1]
        if (not isinstance(tail.ref, SourceRef) or tail.spans or tail.delivery_group
                or any(isinstance(item.ref, MemoryRef) and tail.ref in item.sources for item in baseline)):
            return baseline
        refs = [item.ref for item in ranked if isinstance(item.ref, SourceRef)
                and request.access.permits(item.ref, request.allowed_refs)]
        locators = await self.store.source_locators(request.access, refs)
        if tail.ref not in locators or locators[tail.ref].get("pair_role"):
            return baseline
        _, positions = _session_order(refs, locators)
        anchors = [item.ref for item in baseline[:-1]
                   if isinstance(item.ref, SourceRef) and not item.spans][:self.config.anchors]
        neighbors = {}
        for index, ref in enumerate(anchors):
            if (position := positions.get(ref)) is not None:
                *session, ordinal = position
                for offset in (-1, 1):
                    neighbors.setdefault((*session, ordinal + offset), index)
        chosen = {item.ref for item in baseline}
        last = len(baseline) - 1
        remaining = request.budget - sum(request.cost(item, index) for index, item in enumerate(baseline[:-1]))
        replacements = [
            (neighbors[positions[item.ref]], index, item)
            for index, item in enumerate(ranked)
            if isinstance(item.ref, SourceRef) and item.ref not in chosen and not item.spans
            and not item.delivery_group and positions.get(item.ref) in neighbors
            and not locators[item.ref].get("pair_role") and request.cost(item, last) <= remaining
        ]
        if not replacements:
            return baseline
        ordered = [item for _, _, item in sorted(replacements, key=lambda row: row[:2])]
        deadline = asyncio.timeout(self.config.score_timeout_seconds)
        try:
            async with deadline:
                scores = await score_sources(self.scorer, [item.ref for item in ordered])
        except TimeoutError:
            if not deadline.expired():
                raise
            return baseline
        eligible = [item for item in ordered if item.ref in scores]
        if not eligible:
            return baseline
        selected = max(eligible, key=lambda item: scores[item.ref])
        trial = (*baseline[:-1], selected)
        decisions: list[tuple[CompositionDecision, Ref]] = []

        def record(decision: CompositionDecision, ref: Ref) -> None:
            decisions.append((decision, ref))

        check = replace(request, composition=record if request.composition is not None else None)
        if tuple(await self.delegate.compose(check, trial)) != trial:
            return baseline
        if request.composition is not None:
            for decision, ref in decisions:
                request.composition(decision, ref)
        return trial


@dataclass(frozen=True, slots=True)
class SessionConfig:
    """默认恢复同会话顺序，可按连续片段聚合或按已知事件时间跨会话排列。"""

    group_adjacent: bool = False
    order_by_time: bool = False
    projected_sources_only: bool = False

    def __post_init__(self):
        if any(type(value) is not bool for value in (
            self.group_adjacent, self.order_by_time, self.projected_sources_only,
        )):
            raise ValueError("Session ordering options require booleans")
        if self.group_adjacent and self.order_by_time:
            raise ValueError("Choose contiguous session grouping or chronological ordering")
        if self.group_adjacent and self.projected_sources_only:
            raise ValueError("Contiguous session grouping cannot preserve unprojected positions")


class SessionComposer(EvidenceComposer):
    """先由委托选材，再按会话顺序或连续片段交付，不添加或移除证据。"""

    def __init__(self, store: SemanticStore, delegate: EvidenceComposer, *, config: SessionConfig = SessionConfig()):
        self.store = store
        self.delegate = delegate
        self.config = config

    async def compose(self, request, ranked):
        selected = await self.delegate.compose(request, ranked)
        if len({item.ref for item in selected}) != len(selected):
            raise ValueError("Composer returned duplicate references")
        blocks: dict[Ref, tuple[Evidence, ...]] = {}
        for order, entries in groupby(selected, key=lambda item: item.delivery_group or (item.ref,)):
            block = tuple(entries)
            if tuple(item.ref for item in block) != order:
                # 保留委托提交的残缺组，由核心执行原有完整性检查。
                return selected
            blocks[order[0]] = block
        # 整组以首条证据的精确版本定位。复序不拆组，也不加载正文或替换为当前头。
        movable = None
        if self.config.projected_sources_only:
            # 长度不同的组互换会移动夹在中间的完整消息。只移动占用一个槽位的原文片段。
            movable = {ref for ref, block in blocks.items()
                       if len(block) == 1 and not block[0].delivery_group
                       and isinstance(ref, SourceRef) and block[0].spans}
            if len(movable) < 2:
                return selected
        sources = [ref for ref in blocks if isinstance(ref, SourceRef)]
        locators = await self.store.source_locators(request.access, sources)
        refs, _ = _session_order(list(blocks), locators, group_adjacent=self.config.group_adjacent, movable=movable)
        if self.config.order_by_time:
            # 稳定排序保留同一时间下已经复原的会话顺序。未知时间的证据集中放到末尾。
            times = {ref: block[0].occurred_at for ref, block in blocks.items()}
            timeline = iter(sorted((ref for ref in refs if movable is None or ref in movable),
                                   key=lambda ref: (times[ref] is None, times[ref])))
            refs = [next(timeline) if movable is None or ref in movable else ref for ref in refs]
        ordered = tuple(item for ref in refs for item in blocks[ref])
        # 格式开销可同时依赖序号和内容，调序后不再容纳全部已选正文时保留原序。
        if sum(request.cost(item, i) for i, item in enumerate(ordered)) > request.budget:
            return selected
        return ordered


@dataclass(frozen=True, slots=True)
class SessionCohesionConfig:
    """为最靠前的若干会话提前聚合有限的同会话候选，避免单条开场占满预算。"""

    max_sessions: int = 8
    max_followups: int = 6
    max_session_chars: int = 4096
    min_opening_ratio: float = 0.0
    opening_probe_limit: int = 30

    def __post_init__(self) -> None:
        if type(self.max_sessions) is not int or self.max_sessions < 1:
            raise ValueError("Session cohesion max_sessions must be a positive integer")
        if type(self.max_followups) is not int or self.max_followups < 1:
            raise ValueError("Session cohesion max_followups must be a positive integer")
        if type(self.max_session_chars) is not int or self.max_session_chars < 1:
            raise ValueError("Session cohesion max_session_chars must be a positive integer")
        if (type(self.min_opening_ratio) not in (int, float)
                or not isfinite(self.min_opening_ratio)
                or not 0.0 <= self.min_opening_ratio <= 1.0):
            raise ValueError("Session cohesion min_opening_ratio must be in [0, 1]")
        if type(self.opening_probe_limit) is not int or self.opening_probe_limit < 1:
            raise ValueError("Session cohesion opening_probe_limit must be a positive integer")


class SessionCohesionComposer(EvidenceComposer):
    """按首条命中顺序在靠前会话后补齐同会话候选，再交给委托组装器按预算选材。"""

    def __init__(self, store: SemanticStore, delegate: EvidenceComposer, *,
                 config: SessionCohesionConfig = SessionCohesionConfig(),
                 passthrough: EvidenceComposer | None = None) -> None:
        self.store = store
        self.delegate = delegate
        self.config = config
        self.passthrough = delegate if passthrough is None else passthrough

    async def compose(self, request: RecallRequest, ranked: Sequence[Evidence]) -> Sequence[Evidence]:
        if len(ranked) < 2:
            return await self.passthrough.compose(request, ranked)
        refs = [
            item.ref for item in ranked
            if isinstance(item.ref, SourceRef) and not item.delivery_group
            and request.access.permits(item.ref, request.allowed_refs)
        ]
        if len(refs) < 2:
            return await self.passthrough.compose(request, ranked)
        locators = await self.store.source_locators(request.access, refs)
        session_of: dict[int, tuple] = {}
        by_session: dict[tuple, list[int]] = {}
        session_order: list[tuple] = []
        located_ordinals: list[int] = []
        for index, item in enumerate(ranked):
            if not isinstance(item.ref, SourceRef) or item.delivery_group or item.ref not in locators:
                continue
            located = session_locator(item.ref, locators[item.ref])
            if located is None:
                continue
            session, ordinal = located
            session_of[index] = session
            if ordinal is not None:
                located_ordinals.append(ordinal)
            if session not in by_session:
                session_order.append(session)
                by_session[session] = []
            by_session[session].append(index)
        # 仅当存在多个会话时才有跨会话抢占；单会话或无会话定位直接沿用原序。
        if len(session_order) < 2:
            return await self.passthrough.compose(request, ranked)
        if self.config.min_opening_ratio > 0.0:
            probe = located_ordinals[:self.config.opening_probe_limit]
            if not probe or (sum(1 for ordinal in probe if ordinal == 0) / len(probe)) < self.config.min_opening_ratio:
                return await self.passthrough.compose(request, ranked)
        promoted = set(session_order[:self.config.max_sessions])
        cap = min(self.config.max_session_chars, request.budget)
        reordered: list[Evidence] = []
        emitted: set[int] = set()
        for index, item in enumerate(ranked):
            if index in emitted:
                continue
            reordered.append(item)
            emitted.add(index)
            session = session_of.get(index)
            if session is None or session not in promoted:
                continue
            promoted.remove(session)
            spent = len(item.text)
            added = 0
            for candidate in by_session[session]:
                if candidate in emitted:
                    continue
                if added >= self.config.max_followups:
                    break
                follow = ranked[candidate]
                size = len(follow.text)
                if spent + size > cap:
                    continue
                reordered.append(follow)
                emitted.add(candidate)
                spent += size
                added += 1
        return await self.delegate.compose(request, reordered)


@dataclass(frozen=True, slots=True)
class SessionPassageConfig:
    """决定在已提供的区间中保留哪些同会话消息。"""

    context: str = "none"


class SessionOrderedFilter(PassageFilter):
    """按会话位置为筛选器排序，再按策略补充已获准的会话上下文。"""

    def __init__(self, store: SemanticStore, delegate: PassageFilter, *, context: str = "none"):
        if context not in ("none", "neighbors", "session"):
            raise ValueError("Invalid session context mode")
        self.context = context
        self.store = store
        self.delegate = delegate
        self.uses_model = delegate.uses_model

    async def select(
        self, query: str, passages: Mapping[Ref, tuple[TextChunk, ...]],
    ) -> Mapping[Ref, tuple[TextSpan, ...]] | None:
        locators = {}
        for ref in passages:
            if isinstance(ref, SourceRef):
                row = await self.store.source(ref)
                if row is not None and not row.withdrawn:
                    locators[ref] = row.locator
        refs, positions = _session_order(list(passages), locators)
        # 扩展起点可能按相关度提供，同一来源内仍须恢复原文顺序，不合并或改写可选区间。
        ordered = {ref: tuple(sorted(passages[ref], key=lambda p: p.start_char)) for ref in refs}
        selected = await self.delegate.select(query, MappingProxyType(ordered))
        if self.context == "none" or not selected:
            return selected
        # 键含空间、连接和会话。只扩展本次锚点，保留锚点自身的精确区间。
        anchors = {position for ref, position in positions.items() if ref in selected}
        if self.context == "neighbors":
            targets = {(*pos[:-1], pos[-1] + step) for pos in anchors for step in (-1, 1)}
        else:
            sessions = {pos[:-1] for pos in anchors}
            targets = {pos for pos in positions.values() if pos[:-1] in sessions}
        result = dict(selected)
        for ref, position in positions.items():
            if ref not in selected and position in targets:
                result[ref] = tuple(TextSpan(p.start_char, p.end_char) for p in ordered[ref])
        return result
