"""统一选择证据，交付格式由调用方按实际序列化方式计费。"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field, replace
from heapq import nlargest
from collections import Counter, deque
from collections.abc import Iterator, Mapping, Sequence
from itertools import groupby
import json
from math import fsum
import re

from ...models import JSON, Evidence, MemoryRef, SourceRef, SpaceRef, TextSpan
from ...ports import SemanticStore
from ...recall_session import CompositionDecision, RecallRequest
from ...text import SPAN_SEPARATOR, merge_text_spans, project_spans, terms, unique_quote_span
from .localization import LexicalLocator, TermWindowLocator
from .planning import ExcerptPolicy
from .ranking import SourceProjectionRankConfig, SourceProjectionRanker
from .transitions import request_ids, request_reference, session_locator


_JSON_QUOTE = re.compile(r'"(?:[^"\\\x00-\x1f]|\\(?:["\\/bfnrt]|u[0-9a-fA-F]{4}))*"')


class EvidenceComposer(ABC):
    """只负责选择和排序已核验的证据。最终正文与范围仍由会话复核。"""

    @abstractmethod
    async def compose(self, request: RecallRequest, ranked: Sequence[Evidence]) -> Sequence[Evidence]:
        """从有序证据中选择可交付集合。"""


@dataclass(frozen=True, slots=True)
class SourceProjectionComposeConfig(SourceProjectionRankConfig):
    """控制来源链评分、派生候选保留和原文交付顺位。"""

    retain_derived: bool = False
    restore_source_rank: bool = False


class SourceProjectionComposer(EvidenceComposer):
    """在已有重排顺序上融合派生出处，将原话交给宿主的预算组装器。"""

    def __init__(self, projector: SourceProjectionRanker, delegate: EvidenceComposer, *,
                 retain_derived: bool = False, restore_source_rank: bool = False) -> None:
        if type(retain_derived) is not bool:
            raise ValueError("Retaining derived evidence requires a boolean")
        if type(restore_source_rank) is not bool:
            raise ValueError("Restoring source rank requires a boolean")
        self.projector = projector
        self.delegate = delegate
        self.retain_derived = retain_derived
        self.restore_source_rank = restore_source_rank

    async def compose(self, request: RecallRequest, ranked: Sequence[Evidence]) -> Sequence[Evidence]:
        # 显式交付组必须完整保留给处理该组的组装器。
        if any(item.delivery_group for item in ranked):
            return await self.delegate.compose(request, ranked)
        projected = self.projector.project_ordered(
            ranked, retain_derived=self.retain_derived, uncovered_citations=request.uncovered_citations,
        )
        selected = await self.delegate.compose(request, projected)
        if not self.restore_source_rank or any(item.delivery_group for item in selected):
            return selected
        positions = {item.ref: i for i, item in enumerate(ranked)}
        sources = iter(sorted((item for item in selected if isinstance(item.ref, SourceRef)),
                              key=lambda item: positions[item.ref]))
        ordered = tuple(next(sources) if isinstance(item.ref, SourceRef) else item for item in selected)
        # 位置可能改变宿主格式的实付成本，只在原预算内采纳调序。
        return ordered if sum(request.cost(item, i) for i, item in enumerate(ordered)) <= request.budget else selected


class LineageOrderComposer(EvidenceComposer):
    """将已入选的派生证据与唯一归属的完整出处相邻交付。"""

    def __init__(self, delegate: EvidenceComposer) -> None:
        self.delegate = delegate

    async def compose(self, request: RecallRequest, ranked: Sequence[Evidence]) -> Sequence[Evidence]:
        selected = await self.delegate.compose(request, ranked)
        origins = {row.ref: i for i, row in enumerate(selected) if isinstance(row.ref, SourceRef)
                   and not row.spans and not row.delivery_group}
        derived = {i: row for i, row in enumerate(selected) if isinstance(row.ref, MemoryRef)}
        owners = Counter(source for row in derived.values() for source in row.sources)
        blocks: dict[int, tuple[Evidence, ...]] = {}
        moved: set[int] = set()
        for i, row in derived.items():
            # 不拆现有交付组，也不把被多个派生条目引用的来源归给其中一条。
            if row.delivery_group or not row.sources or any(
                source not in origins or owners[source] != 1 for source in row.sources
            ):
                continue
            positions = sorted([i, *(origins[source] for source in row.sources)])
            if positions[-1] - positions[0] == len(positions) - 1:
                continue
            blocks[positions[0]] = tuple(selected[pos] for pos in positions)
            moved.update(positions[1:])
        if not blocks:
            return selected
        ordered = tuple(item for i, row in enumerate(selected) if i not in moved for item in blocks.get(i, (row,)))
        return selected if sum(request.cost(item, i) for i, item in enumerate(ordered)) > request.budget else ordered


@dataclass(frozen=True, slots=True)
class RecencyOrderConfig:
    """限定参与时效排列的层，空表示不按层过滤。"""

    layers: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.layers, (tuple, list)) or any(
            not isinstance(layer, str) or not layer.strip() for layer in self.layers
        ):
            raise ValueError("Recency order layers must be nonempty names")
        object.__setattr__(self, "layers", tuple(self.layers))


class RecencyOrderComposer(EvidenceComposer):
    """同层同主体按发生时间倒序交付，其他条目保持原有相对位置和原子组。"""

    def __init__(self, config: RecencyOrderConfig, delegate: EvidenceComposer) -> None:
        self.config = config
        self.delegate = delegate

    async def compose(self, request: RecallRequest, ranked: Sequence[Evidence]) -> Sequence[Evidence]:
        selected = tuple(await self.delegate.compose(request, ranked))
        if len(selected) < 2:
            return selected
        allowed = frozenset(self.config.layers)
        groups: dict[tuple[str, str], list[int]] = {}
        for i, row in enumerate(selected):
            # 原子组、无主体或无发生时间的条目沿用委托顺序，不把不同时间的原文并进同一交付组。
            if row.delivery_group or not row.subject or row.occurred_at is None:
                continue
            if allowed and (row.layer or "") not in allowed:
                continue
            groups.setdefault((row.layer or "", row.subject), []).append(i)
        movable = {key: positions for key, positions in groups.items() if len(positions) > 1}
        if not movable:
            return selected
        # 只有同一层的同一主体才互为更新关系，跨主体的顺序不动。
        reordered = {
            key: sorted(positions, key=lambda i: (-selected[i].occurred_at.timestamp(), i))
            for key, positions in movable.items()
        }
        blocks = {positions[0]: reordered[key] for key, positions in movable.items()}
        moved = {i for positions in movable.values() for i in positions[1:]}
        ordered = tuple(
            item
            for i, row in enumerate(selected)
            if i not in moved
            for item in ([selected[j] for j in blocks[i]] if i in blocks else [row])
        )
        # 调序会改变标题或分隔符费用，超出预算时保留委托已选好的顺序。
        return ordered if sum(request.cost(item, i) for i, item in enumerate(ordered)) <= request.budget else selected


@dataclass(frozen=True, slots=True)
class OmitLayersConfig:
    """声明在组装完成后省略哪些独立记忆层。"""

    layers: tuple[str, ...]

    def __post_init__(self) -> None:
        if (not isinstance(self.layers, (tuple, list)) or not self.layers
                or any(not isinstance(layer, str) or not layer.strip() for layer in self.layers)):
            raise ValueError("Expected at least one nonempty layer name")
        object.__setattr__(self, "layers", tuple(self.layers))


class OmitLayersComposer(EvidenceComposer):
    """省略已选集合中的指定层，保留其余条目的顺序和原子组。"""

    def __init__(self, config: OmitLayersConfig, delegate: EvidenceComposer) -> None:
        self.layers = frozenset(config.layers)
        self.delegate = delegate

    async def compose(self, request: RecallRequest, ranked: Sequence[Evidence]) -> Sequence[Evidence]:
        selected = await self.delegate.compose(request, ranked)
        grouped = {ref for item in selected for ref in item.delivery_group}
        return tuple(item for item in selected if item.layer not in self.layers or item.ref in grouped)


@dataclass(frozen=True)
class CompositionConfig:
    """配置来源覆盖、交付条数、时间排序和排名顺序上的原文窗口补位。"""

    coverage: bool = False
    timeline: bool = False
    layer_limits: dict[str, int] = field(default_factory=dict)
    balance_layers: bool = False
    coverage_by_interval: bool = False
    count_derived_as_original_coverage: bool = True
    fit_min_chars: int = 0
    coverage_exempt_layers: tuple[str, ...] = ()
    source_limit: int | None = None
    source_speaker_budget_percent: dict[str, int] = field(default_factory=dict)
    remainder_window_chars: int = 0
    remainder_limit: int = 2

    def __post_init__(self):
        if type(self.remainder_window_chars) is not int or self.remainder_window_chars < 0:
            raise ValueError("The remainder window length must be a nonnegative integer")
        if type(self.remainder_limit) is not int or self.remainder_limit < 1:
            raise ValueError("The remainder window count must be a positive integer")
        if self.remainder_window_chars and self.timeline:
            raise ValueError("Remainder windows require incremental budgeting without timeline sorting")
        if type(self.fit_min_chars) is not int or self.fit_min_chars < 0:
            raise ValueError("The minimum ranked excerpt length must be a nonnegative integer")
        if self.fit_min_chars and self.timeline:
            raise ValueError("Ranked excerpts require incremental budgeting without timeline sorting")
        if type(self.balance_layers) is not bool:
            raise ValueError("Layer balancing requires a boolean")
        if type(self.coverage_by_interval) is not bool or (self.coverage_by_interval and not self.coverage):
            raise ValueError("Interval coverage requires source coverage to be enabled")
        if type(self.count_derived_as_original_coverage) is not bool:
            raise ValueError("Expected a boolean derived coverage option")
        if not self.count_derived_as_original_coverage and not self.coverage:
            raise ValueError("Isolating original coverage requires source coverage")
        if (not isinstance(self.coverage_exempt_layers, (list, tuple))
                or any(not isinstance(layer, str) or not layer for layer in self.coverage_exempt_layers)):
            raise ValueError("Expected layer names for source coverage exemptions")
        if self.coverage_exempt_layers and not self.coverage:
            raise ValueError("Layer exemptions require source coverage")
        object.__setattr__(self, "coverage_exempt_layers", tuple(self.coverage_exempt_layers))
        if not isinstance(self.layer_limits, dict) or any(
            not isinstance(layer, str) or not layer or type(limit) is not int or limit < 0
            for layer, limit in self.layer_limits.items()
        ):
            raise ValueError("Layer limits require layer names and nonnegative integer counts")
        if self.source_limit is not None and (type(self.source_limit) is not int or self.source_limit < 0):
            raise ValueError("Source limit must be a nonnegative integer")
        if not isinstance(self.source_speaker_budget_percent, dict) or any(
            not isinstance(speaker, str) or not speaker.strip() or type(percent) is not int or not 0 <= percent <= 100
            for speaker, percent in self.source_speaker_budget_percent.items()
        ):
            raise ValueError("Source speaker budgets require names and percentages from 0 to 100")


@dataclass(frozen=True, slots=True)
class OverflowConfig:
    """完整来源单独超出请求预算时，每个来源最多补充的原文字符数。"""

    max_chars: int = 2048
    header_chars: int = 0

    def __post_init__(self):
        if type(self.max_chars) is not int or self.max_chars < 1:
            raise ValueError("Overflow excerpt length must be a positive integer")
        if type(self.header_chars) is not int or not 0 <= self.header_chars < self.max_chars:
            raise ValueError("Overflow header allowance must be smaller than the excerpt limit")


class OverflowExcerpt:
    """为原本不可能整条入选的来源定位一个原文窗口，保留可完整交付的证据优先级。"""

    def __init__(self, config: OverflowConfig, excerpt: ExcerptPolicy):
        self.config = config
        self.excerpt = excerpt

    def locate(self, request: RecallRequest, item: Evidence) -> tuple[TextSpan, ...]:
        length = len(item.text)
        cost = request.cost(item, 0)
        if cost <= request.budget:
            return ()
        width = min(self.config.max_chars, request.budget - (cost - length))
        if width <= 0:
            return ()
        # 仅当宿主声明首行是标题时，为完整首行和分隔符预留费用。紧预算优先交付命中。
        head = item.text.find("\n", 0, self.config.header_chars + 1)
        reserve = head + len(SPAN_SEPARATOR) if 0 < head and item.text[:head].strip() else 0
        body = width - reserve if reserve < width else width
        start = self.excerpt.start(request.query, item.text, (TextSpan(0, length),), body)
        window = TextSpan(start, start + body)
        if body == width:
            return (window,)
        if start <= head:
            return (TextSpan(0, width),)
        return (TextSpan(0, head), window)


def _remainder_excerpt(
    item: Evidence, locator: LexicalLocator, weights: Mapping[str, float], width: int,
) -> Evidence | None:
    spans = locator.locate(item.text, weights, width=width, overlap=0, limit=1)
    if not spans:
        return None
    span, = spans
    if span.end_char > len(item.text) or span.end_char - span.start_char > width:
        raise ValueError("Invalid remainder window")
    return project_spans(item, spans)


class BudgetComposer(EvidenceComposer):
    """在一次分配中兼顾来源覆盖和格式开销，保留原始相关性作为稳定次序。"""

    def __init__(self, config: CompositionConfig | None = None, locator: LexicalLocator | None = None):
        self.config = config or CompositionConfig()
        self.locator = ((locator or TermWindowLocator())
                        if self.config.fit_min_chars or self.config.remainder_window_chars else None)

    def _fit_source(
        self, item: Evidence, width: int, weights: Mapping[str, float],
    ) -> Evidence | None:
        """只在单个可见区间内缩短独立来源，至少保留一半正文。"""
        if (self.locator is None or not weights or not isinstance(item.ref, SourceRef)
                or item.delivery_group or width < self.config.fit_min_chars or width * 2 < len(item.text)):
            return None
        offset = 0
        best = None
        best_score = (0.0, 0)
        for available in item.spans or (TextSpan(0, len(item.text)),):
            size = available.end_char - available.start_char
            body = item.text[offset:offset + size]
            offset += size + len(SPAN_SEPARATOR)
            available_width = min(width, size)
            if available_width < self.config.fit_min_chars or available_width * 2 < len(item.text):
                continue
            spans = self.locator.locate(body, weights, width=available_width, overlap=0, limit=1)
            if not spans:
                continue
            span, = spans
            length = span.end_char - span.start_char
            if span.end_char > size or length > available_width:
                raise ValueError("Invalid ranked excerpt window")
            if length < self.config.fit_min_chars or length * 2 < len(item.text):
                continue
            excerpt = body[span.start_char:span.end_char]
            score = (fsum(weights[word] for word in sorted(set(terms(excerpt)) & weights.keys())), length)
            if score > best_score:
                source_span = TextSpan(available.start_char + span.start_char, available.start_char + span.end_char)
                best = replace(item, text=excerpt, spans=(source_span,))
                best_score = score
        return best

    def _first_pass(
        self, request: RecallRequest, ranked: Sequence[Evidence], selected: Sequence[Evidence],
    ) -> Iterator[Evidence]:
        """默认按排名选材。排序策略可读取组装器已接纳的证据。"""
        return iter(ranked)

    @staticmethod
    def _original_coverage(
        item: Evidence, originals: Mapping[SourceRef, str],
    ) -> tuple[SourceRef, tuple[TextSpan, ...]] | None:
        """只按可核对的逐字区间记账，摘要或多来源证据独立参与选材。"""
        if isinstance(item.ref, SourceRef):
            if item.text:
                return item.ref, item.spans or (TextSpan(0, len(item.text)),)
        elif len(item.sources) == 1:
            source = item.sources[0]
            if source in originals:
                text = originals[source]
                if span := unique_quote_span(text, item.text):
                    return source, (span,)
                # 带标题的逐字经历用精确选择器定位，只有正文实际含全部引文才计覆盖。
                exact = []
                for selector in item.source_selectors:
                    start, end = selector.locator.get("start_char"), selector.locator.get("end_char")
                    if (selector.source != source or type(start) is not int or type(end) is not int
                            or not 0 <= start < end <= len(text)
                            or not unique_quote_span(item.text, text[start:end])):
                        break
                    exact.append(TextSpan(start, end))
                if exact and len(exact) == len(item.source_selectors):
                    return source, merge_text_spans(exact)
                # 结构化事实正文可以将原话呈现为 JSON 字符串，包括转义后的换行。
                spans = tuple(span for quote in _JSON_QUOTE.finditer(item.text)
                              if (span := unique_quote_span(text, json.loads(quote[0]))))
                if spans:
                    return source, spans
        return None

    async def compose(self, request, ranked):
        selected = []
        remaining = request.budget
        slots: dict[str | None, int] = dict(self.config.layer_limits)
        if self.config.source_limit is not None:
            slots[None] = self.config.source_limit
        speaker_budget = {speaker: request.budget * percent // 100
                          for speaker, percent in self.config.source_speaker_budget_percent.items()}
        decisions = request.composition
        attempt = request.next_composition_attempt() if request.next_composition_attempt is not None else None
        weights = dict.fromkeys(terms(request.query), 1.0) if self.locator is not None else {}
        ranks = {id(item): rank for rank, item in enumerate(ranked, 1)} if decisions is not None else {}
        if self.config.balance_layers:
            # 从最高排名的层开始轮流取一项，层内顺序不变。未知层和原文无需预先登记。
            buckets: dict[str | None, deque[Evidence]] = {}
            for item in ranked:
                buckets.setdefault(item.layer, deque()).append(item)
            pending = deque(buckets.values())
            ranked = []
            while pending:
                bucket = pending.popleft()
                ranked.append(bucket.popleft())
                if bucket:
                    pending.append(bucket)
        seen: set[SourceRef] = set()
        seen_originals = seen if self.config.count_derived_as_original_coverage else set()
        intervals: dict[SourceRef, tuple[TextSpan, ...]] = {}
        original_intervals = intervals if self.config.count_derived_as_original_coverage else {}
        originals = ({item.ref: item.text for item in ranked if isinstance(item.ref, SourceRef) and not item.spans}
                     if self.config.coverage_by_interval else {})
        exempt_layers = frozenset(self.config.coverage_exempt_layers)
        deferred = []
        budget_rejected = []
        remainder_width = self.config.remainder_window_chars
        remainder_slots = self.config.remainder_limit
        passes = (self._first_pass(request, ranked, selected), deferred, budget_rejected)
        for selection_pass, group in enumerate(passes, 1):
            replenishing = selection_pass == 3
            for item in group:
                if replenishing and (not remainder_slots or remaining < remainder_width
                                      or len(selected) == request.limit):
                    break
                rank = ranks[id(item)] if decisions is not None else 0
                if len(selected) == request.limit:
                    if decisions is None:
                        break
                    decisions(CompositionDecision(
                        rank, item.layer, selection_pass, "item_limit", remaining, attempt=attempt,
                    ), item.ref)
                    continue
                if slots.get(item.layer) == 0:
                    if decisions is not None:
                        decisions(CompositionDecision(
                            rank, item.layer, selection_pass, "layer_limit", remaining, attempt=attempt,
                        ), item.ref)
                    continue
                speaker_remaining = speaker_budget.get(item.speaker) if isinstance(item.ref, SourceRef) else None
                if replenishing:
                    # 普通组装已经结束。只给因字符不够落选的来源留窗口，不替换已交付正文。
                    if not weights or (speaker_remaining is not None and speaker_remaining < remainder_width):
                        continue
                    assert self.locator is not None
                    excerpt = _remainder_excerpt(item, self.locator, weights, remainder_width)
                    if excerpt is None:
                        continue
                    item = excerpt
                if speaker_remaining is not None and len(item.text) > speaker_remaining:
                    if decisions is not None:
                        decisions(CompositionDecision(
                            rank, item.layer, selection_pass, "source_speaker_budget",
                            speaker_remaining, len(item.text), attempt=attempt,
                        ), item.ref)
                    continue
                original = None
                count_coverage = self.config.coverage and item.layer not in exempt_layers
                if count_coverage and selection_pass == 1:
                    if self.config.coverage_by_interval:
                        original = self._original_coverage(item, originals)
                        covered_intervals = original_intervals if isinstance(item.ref, SourceRef) else intervals
                        covered = original is not None and all(
                            any(a.start_char <= span.start_char and span.end_char <= a.end_char
                                for a in covered_intervals.get(original[0], ())) for span in original[1]
                        )
                    else:
                        covered_sources = seen_originals if isinstance(item.ref, SourceRef) else seen
                        covered = bool(item.sources) and covered_sources.issuperset(item.sources)
                    if covered:
                        deferred.append(item)
                        if decisions is not None:
                            decisions(CompositionDecision(
                                rank, item.layer, selection_pass, "source_deferred", remaining, attempt=attempt,
                            ), item.ref)
                        continue
                available = remaining
                if self.config.timeline:
                    # 插入更早的证据可能增加已选证据的序号或标题成本，不能挤走更相关的命中。
                    ordered = sorted((*selected, item), key=lambda row: (row.occurred_at is None, row.occurred_at))
                    total = sum(request.cost(row, i) for i, row in enumerate(ordered))
                    # 重新编号后，增量包含已入选项的格式开销变化。
                    cost = total - (request.budget - remaining)
                    if total > request.budget:
                        if decisions is not None:
                            decisions(CompositionDecision(
                                rank, item.layer, selection_pass, "character_budget", available, cost, attempt=attempt,
                            ), item.ref)
                        continue
                    selected[:] = ordered
                    remaining = request.budget - total
                else:
                    cost = request.cost(item, len(selected))
                    if cost > remaining and self.config.fit_min_chars and not replenishing:
                        width = remaining - (cost - len(item.text))
                        window = self._fit_source(item, width, weights)
                        if window is not None:
                            actual = request.cost(window, len(selected))
                            if actual <= remaining:
                                item, cost = window, actual
                                if original is not None:
                                    original = self._original_coverage(item, originals)
                    if cost > remaining:
                        if (not replenishing and remainder_width and isinstance(item.ref, SourceRef)
                                and not item.spans and not item.delivery_group and len(item.text) > remainder_width):
                            budget_rejected.append(item)
                        if decisions is not None:
                            decisions(CompositionDecision(
                                rank, item.layer, selection_pass, "character_budget", available, cost, attempt=attempt,
                            ), item.ref)
                        continue
                    selected.append(item)
                    remaining -= cost
                    if replenishing:
                        remainder_slots -= 1
                if decisions is not None:
                    decisions(CompositionDecision(
                        rank, item.layer, selection_pass, "selected", available, cost, attempt=attempt,
                    ), item.ref)
                # 只在实际入选后扣减。延后考虑的同源证据与首轮共用本次请求的名额。
                if item.layer in slots:
                    slots[item.layer] -= 1
                if speaker_remaining is not None:
                    speaker_budget[item.speaker] = speaker_remaining - len(item.text)
                if original is not None:
                    source, spans = original
                    intervals[source] = merge_text_spans((*intervals.get(source, ()), *spans))
                    if original_intervals is not intervals and isinstance(item.ref, SourceRef):
                        original_intervals[source] = merge_text_spans((*original_intervals.get(source, ()), *spans))
                elif count_coverage and not self.config.coverage_by_interval:
                    seen.update(item.sources)
                    if seen_originals is not seen and isinstance(item.ref, SourceRef):
                        seen_originals.update(item.sources)
        return tuple(selected)


@dataclass(frozen=True, slots=True)
class PreferredRepresentationConfig:
    """按优先级列出宿主声明可以互相替代的派生证据层。"""

    layers: tuple[str, ...]

    def __post_init__(self) -> None:
        if (not isinstance(self.layers, (list, tuple)) or len(self.layers) < 2
                or any(not isinstance(layer, str) or not layer.strip() for layer in self.layers)
                or len(set(self.layers)) != len(self.layers)):
            raise ValueError("Expected at least two distinct evidence layers")
        object.__setattr__(self, "layers", tuple(self.layers))


class PreferredRepresentationComposer(EvidenceComposer):
    """对委托已选中的等价证据优先交付一层，按原始来源版本判断是否属于同一条经历。"""

    def __init__(self, config: PreferredRepresentationConfig, delegate: EvidenceComposer) -> None:
        self.delegate = delegate
        self.priorities = {layer: index for index, layer in enumerate(config.layers)}

    async def compose(self, request: RecallRequest, ranked: Sequence[Evidence]) -> Sequence[Evidence]:
        selected = await self.delegate.compose(request, ranked)
        best: dict[tuple[SpaceRef, frozenset[SourceRef]], int] = {}
        alternatives: dict[int, tuple[tuple[SpaceRef, frozenset[SourceRef]], int]] = {}
        for i, item in enumerate(selected):
            if (item.layer is None or item.layer not in self.priorities or not item.sources
                    or isinstance(item.ref, SourceRef) or item.spans or item.delivery_group):
                continue
            priority = self.priorities[item.layer]
            key = (item.ref.space, frozenset(item.sources))
            alternatives[i] = (key, priority)
            best[key] = min(best.get(key, priority), priority)
        retained = tuple(item for i, item in enumerate(selected)
                         if (option := alternatives.get(i)) is None or option[1] == best[option[0]])
        # 缩减正文会改变后续位置，重新按实际格式计费。
        if sum(request.cost(item, i) for i, item in enumerate(retained)) > request.budget:
            return selected
        return retained


class VerbatimCoverageComposer(EvidenceComposer):
    """原文已经交付逐字内容时，用重复事实的预算补入其他原文。"""

    def __init__(self, delegate: EvidenceComposer) -> None:
        self.delegate = delegate

    @staticmethod
    def _covered(item: Evidence, originals: Mapping[SourceRef, Evidence]) -> bool:
        """限定为同一参与者及时间下由一段精确原文支持的无条件字符串事实。"""
        if (item.layer != "fact" or isinstance(item.ref, SourceRef) or item.spans
                or item.valid_from is not None or item.valid_until is not None
                or len(item.sources) != 1):
            return False
        source = originals.get(item.sources[0])
        if (source is None or (item.subject, item.speaker, item.occurred_at)
                != (source.subject, source.speaker, source.occurred_at)):
            return False
        prefix = f"{item.subject} · {item.title} = "
        if not item.text.startswith(prefix):
            return False
        # 选材阶段只有授权候选正文。JSON 后还有条件元数据时，保留原有事实。
        literal = item.text[len(prefix):]
        if _JSON_QUOTE.fullmatch(literal) is None:
            return False
        quote = json.loads(literal)
        return unique_quote_span(source.text, quote) is not None

    async def compose(self, request: RecallRequest, ranked: Sequence[Evidence]) -> Sequence[Evidence]:
        selected = tuple(await self.delegate.compose(request, ranked))
        if any(item.delivery_group for item in ranked):
            return selected
        originals = {item.ref: item for item in selected if isinstance(item.ref, SourceRef) and not item.spans}
        retained = tuple(item for item in selected if not self._covered(item, originals))
        if len(retained) == len(selected):
            return selected
        used = {item.ref for item in selected}
        candidates = tuple(item for item in ranked if isinstance(item.ref, SourceRef) and item.ref not in used)
        if not candidates:
            return selected
        refilled = tuple(await self.delegate.compose(request, (*retained, *candidates)))
        if len(refilled) <= len(retained) or refilled[:len(retained)] != retained:
            return selected
        return refilled


class ExcerptFallbackComposer(EvidenceComposer):
    """委托组装没有选中证据时，才用同一组装器尝试超长来源的原文区间。"""

    def __init__(self, delegate: EvidenceComposer, overflow: OverflowExcerpt) -> None:
        self.delegate = delegate
        self.overflow = overflow

    async def compose(self, request: RecallRequest, ranked: Sequence[Evidence]) -> Sequence[Evidence]:
        selected = await self.delegate.compose(request, ranked)
        if selected:
            return selected
        windows = []
        for item in ranked:
            if isinstance(item.ref, SourceRef) and not item.spans:
                spans = self.overflow.locate(request, item)
                if spans:
                    windows.append(project_spans(item, spans))
        return await self.delegate.compose(request, windows) if windows else selected


@dataclass(frozen=True, slots=True)
class RebalanceConfig:
    """限制缩短的长来源数量及每条来源的总字数和窗口数。"""

    max_chars: int = 2048
    max_sources: int = 1
    max_windows: int = 1

    def __post_init__(self):
        if type(self.max_chars) is not int or self.max_chars < 1:
            raise ValueError("Rebalance excerpt length must be a positive integer")
        if type(self.max_sources) is not int or self.max_sources < 1:
            raise ValueError("Rebalance source limit must be a positive integer")
        if type(self.max_windows) is not int or self.max_windows < 1:
            raise ValueError("Rebalance window limit must be a positive integer")


class RebalanceComposer(EvidenceComposer):
    """缩短有限的长来源来增加完整证据，保留已选引用及其相对顺序。"""

    def __init__(self, config: RebalanceConfig, delegate: EvidenceComposer, excerpt: ExcerptPolicy) -> None:
        self.config = config
        self.delegate = delegate
        self.excerpt = excerpt

    def _distributed_windows(self, text: str, anchors: set[str]) -> tuple[TextSpan, ...]:
        """分开保留相距较远的完整查询词，按候选正文的实际分隔符预留字符。"""
        count = min(self.config.max_windows, len(anchors))
        width = (self.config.max_chars - (count - 1) * len(SPAN_SEPARATOR)) // count
        if count < 2 or width < 1:
            return ()
        locator = TermWindowLocator()
        missing = set(anchors)
        spans = []
        for _ in range(count):
            windows = locator.locate(text, dict.fromkeys(missing, 1.0), width=width, overlap=0, limit=1)
            if not windows:
                return ()
            span, = windows
            spans.append(span)
            missing.difference_update(terms(text, span=span))
            if not missing:
                return merge_text_spans(spans)
        return ()

    async def compose(self, request: RecallRequest, ranked: Sequence[Evidence]) -> Sequence[Evidence]:
        baseline = await self.delegate.compose(request, ranked)
        if not baseline or len(baseline) == request.limit or len(baseline) == len(ranked):
            return baseline
        width = self.config.max_chars
        sources = nlargest(
            self.config.max_sources,
            (item for item in baseline if isinstance(item.ref, SourceRef) and not item.spans
             and not item.delivery_group and len(item.text) > width),
            key=lambda item: len(item.text),
        )
        query = set(terms(request.query))
        windows = {}
        for source in sources:
            anchors = query.intersection(terms(source.text))
            if not anchors:
                continue
            start = self.excerpt.start(request.query, source.text, (TextSpan(0, len(source.text)),), width)
            if type(start) is not int or not 0 <= start <= len(source.text) - width:
                raise ValueError("Invalid rebalance excerpt offset")
            span = TextSpan(start, start + width)
            if anchors.issubset(terms(source.text, span=span)):
                windows[source.ref] = project_spans(source, (span,))
            elif (distributed := self._distributed_windows(source.text, anchors)):
                windows[source.ref] = project_spans(source, distributed)
        if not windows:
            return baseline

        # 将窗口一起计费，只接受保留旧引用及顺序且确实增加完整证据的一次重排。
        proposed = await self.delegate.compose(request, tuple(windows.get(item.ref, item) for item in ranked))
        baseline_refs = {item.ref for item in baseline}
        retained = tuple(item for item in proposed if item.ref in baseline_refs)
        expected = tuple(windows.get(item.ref, item) for item in baseline)
        if retained == expected and any(item.ref not in baseline_refs and not item.spans for item in proposed):
            return proposed
        return baseline

@dataclass(frozen=True, slots=True)
class RemainderConfig:
    """每个未入选的完整来源可补充一个固定宽度的原文窗口。"""

    width: int = 800

    def __post_init__(self):
        if type(self.width) is not int or self.width < 1:
            raise ValueError("Remainder window width must be a positive integer")


class RemainderComposer(EvidenceComposer):
    """先固定普通预算选材，再用余量按原排名补入其他来源的查询命中。"""

    def __init__(self, config: RemainderConfig, locator: LexicalLocator):
        self.config = config
        self.locator = locator

    async def compose(self, request: RecallRequest, ranked: Sequence[Evidence]) -> Sequence[Evidence]:
        selected = list(await BudgetComposer().compose(request, ranked))
        if len(selected) == request.limit or len(selected) == len(ranked):
            return selected
        remaining = request.budget - sum(request.cost(row, i) for i, row in enumerate(selected))
        width = self.config.width
        retained = {row.ref for row in selected}
        weights = dict.fromkeys(terms(request.query), 1.0)
        for item in ranked:
            if remaining < width or len(selected) == request.limit:
                break
            # 已有区间的坐标属于原文，不能在投影后的文本上再次定位。
            if (item.ref in retained or not isinstance(item.ref, SourceRef)
                    or item.spans or len(item.text) <= width):
                continue
            excerpt = _remainder_excerpt(item, self.locator, weights, width)
            if excerpt is None:
                continue
            cost = request.cost(excerpt, len(selected))
            if cost <= remaining:
                selected.append(excerpt)
                retained.add(item.ref)
                remaining -= cost
        return selected


@dataclass(frozen=True, slots=True)
class DensityConfig:
    """在可靠的上游分数和仅依据输入顺序的倒数排名之间选择。"""

    rank_k: int | None = None

    def __post_init__(self) -> None:
        if self.rank_k is not None and (type(self.rank_k) is not int or self.rank_k < 1):
            raise ValueError("The density rank constant must be a positive integer")


class DensityComposer(EvidenceComposer):
    """保留第一条可交付命中，字符紧张时比较原排序与单位预算得分两种选材。"""

    def __init__(self, config: DensityConfig | None = None) -> None:
        self.config = config if config is not None else DensityConfig()

    async def compose(self, request: RecallRequest, ranked: Sequence[Evidence]) -> Sequence[Evidence]:
        ordinary = BudgetComposer()
        baseline = await ordinary.compose(request, ranked)
        if not baseline or len(baseline) == request.limit or len(baseline) == len(ranked):
            return baseline
        if self.config.rank_k is None:
            # 默认只比较同一尺度的正相关分数。自定义重排后的顺序不能由旧分数覆盖。
            if ranked[-1].score <= 0 or any(a.score < b.score for a, b in zip(ranked, ranked[1:])):
                return baseline
            scores = {item.ref: item.score for item in ranked}
        else:
            if any(item.delivery_group for item in ranked):
                return baseline
            scores = {item.ref: 1.0 / (self.config.rank_k + i) for i, item in enumerate(ranked, 1)}
        first = baseline[0]
        remaining = request.budget - request.cost(first, 0)
        if not remaining:
            return baseline
        rest = ranked[ranked.index(first) + 1:]

        # 短消息也消耗一个名额。估算时按首个剩余位置计费，最终交付必须按实际位置重算。
        def density(item: Evidence) -> float:
            return scores[item.ref] / max(remaining, request.cost(item, 1) * (request.limit - 1))

        proposed = await ordinary.compose(request, (first, *sorted(rest, key=density, reverse=True)))
        if fsum(scores[item.ref] for item in proposed) <= fsum(scores[item.ref] for item in baseline):
            return baseline
        positions = {item.ref: i for i, item in enumerate(ranked)}
        ordered = tuple(sorted(proposed, key=lambda item: positions[item.ref]))
        if sum(request.cost(item, i) for i, item in enumerate(ordered)) > request.budget:
            return baseline
        return ordered


@dataclass(frozen=True, slots=True)
class PairConfig:
    """分别控制普通预算已经选中的独立证据与完整交互是否预留。"""

    reserve_unpaired: bool = False
    reserve_complete: bool = False

    def __post_init__(self):
        if type(self.reserve_unpaired) is not bool or type(self.reserve_complete) is not bool:
            raise ValueError("Pair reservation options must be boolean")


def source_interactions(
    ranked: Sequence[Evidence], locators: Mapping[SourceRef, Mapping[str, JSON]],
) -> Iterator[tuple[int, ...]]:
    """只接受同一可见会话内的完整交互。共享一条请求的多个返回按原始发生顺序排列。"""
    groups: dict[tuple, list[tuple[int, SourceRef, int | None]]] = {}
    requests: list[tuple[int, SourceRef, int, list[tuple]]] = []
    for i, item in enumerate(ranked):
        if not isinstance(item.ref, SourceRef):
            continue
        row = locators.get(item.ref)
        if row is None or (position := session_locator(item.ref, row)) is None:
            continue
        session, ordinal = position
        ids = request_ids(row)
        keys = [(*session, key) for key in ids]
        if ids:
            if ordinal is not None and not item.spans:
                requests.append((i, item.ref, ordinal, keys))
        elif isinstance(key := row.get("pair_id"), str) and key.strip():
            keys.append((*session, key))
        for link in keys:
            groups.setdefault(link, []).append((i, item.ref, ordinal))

    # 同一请求不能拆成多个重复计费的配对。缺端、顺序或版本有歧义时，全部退回独立选材。
    for i, ref, start, keys in requests:
        responses: dict[int, int] = {}
        for link in keys:
            members = groups[link]
            if len(members) != 2:
                break
            j, target, end = members[1] if members[0][0] == i else members[0]
            response = locators[target]
            if (end is None or end <= start or end in responses or ranked[j].spans
                    or response.get("pair_role") != "response" or "pair_ids" in response
                    or ("request_ref" in response and request_reference(target, response) != ref)):
                break
            responses[end] = j
        else:
            yield (i, *(responses[t] for t in sorted(responses)))


def _interaction_blocks(
    ranked: Sequence[Evidence], groups: Iterator[tuple[int, ...]],
) -> dict[int, tuple[Evidence, ...]]:
    """按最先命中的位置交付整组，组内维持已确认的调用和返回顺序。"""
    blocks: dict[int, tuple[Evidence, ...]] = {}
    for group in groups:
        order = tuple(ranked[i].ref for i in group)
        blocks.update(dict.fromkeys(group, ()))
        blocks[min(group)] = tuple(replace(ranked[i], delivery_group=order) for i in group)
    return blocks


class InteractionOrderComposer(EvidenceComposer):
    """在固定选材里只归拢完整的工具交互，保留其他证据的相对顺序。"""

    def __init__(self, store: SemanticStore, delegate: EvidenceComposer):
        self.store = store
        self.delegate = delegate

    async def compose(self, request: RecallRequest, ranked: Sequence[Evidence]) -> Sequence[Evidence]:
        selected = await self.delegate.compose(request, ranked)
        refs = [item.ref for item in selected if isinstance(item.ref, SourceRef)]
        if len(refs) < 2:
            return selected
        locators = await self.store.source_locators(request.access, refs)
        groups = (group for group in source_interactions(selected, locators)
                  if all(not selected[i].delivery_group for i in group))
        blocks = _interaction_blocks(selected, groups)
        if not blocks:
            return selected
        ordered = tuple(hit for i, item in enumerate(selected) for hit in blocks.get(i, (item,)))
        # 调序可改变标题或分隔符费用。保留委托已经选好的集合。
        return ordered if sum(request.cost(item, i) for i, item in enumerate(ordered)) <= request.budget else selected


class PairComposer(EvidenceComposer):
    """给同一条请求及其全部响应一起分配预算，不补读池外来源。"""

    def __init__(self, config: PairConfig, store: SemanticStore):
        self.config = config
        self.store = store

    async def compose(self, request: RecallRequest, ranked: Sequence[Evidence]) -> Sequence[Evidence]:
        refs = [item.ref for item in ranked if isinstance(item.ref, SourceRef)]
        locators = await self.store.source_locators(request.access, refs)
        pairs = _interaction_blocks(ranked, source_interactions(ranked, locators))

        reserved: deque[Evidence] = deque()
        if self.config.reserve_unpaired or self.config.reserve_complete:
            baseline = await BudgetComposer().compose(request, ranked)
            if not pairs:
                return baseline
            chosen = {hit.ref for hit in baseline}
            # 按真正的成组顺序预留，响应先命中时请求仍排在组首。仅入选一端的组继续竞争剩余预算。
            for i, item in enumerate(ranked):
                if i in pairs:
                    batch = pairs[i]
                    # 并行请求只要和一个返回已构成完整对，就不能因另一个返回尚未入选而丢掉它。
                    if (self.config.reserve_complete and batch and batch[0].ref in chosen
                            and any(hit.ref in chosen for hit in batch[1:])):
                        reserved.extend(batch)
                elif self.config.reserve_unpaired and item.ref in chosen:
                    reserved.append(item)
            # 补齐同组返回会增加条数，位置变化也会改变格式费用。无法同时满足预留条件时沿用原交付。
            if (len(reserved) > request.limit
                    or sum(request.cost(hit, j) for j, hit in enumerate(reserved)) > request.budget):
                return baseline

        blocks = (batch for i, item in enumerate(ranked) if (batch := pairs.get(i, (item,))))
        return select_evidence_blocks(request, blocks, reserved)


def select_evidence_blocks(
    request: RecallRequest,
    blocks: Iterator[tuple[Evidence, ...]],
    reserved: deque[Evidence] | None = None,
) -> tuple[Evidence, ...]:
    """按实际位置计费，条数或字符数不足时整组跳过。"""
    selected: list[Evidence] = []
    remaining = request.budget
    for block in blocks:
        if len(selected) == request.limit:
            break
        if reserved and reserved[0].ref == block[0].ref:
            # 预留的后缀已按预计位置计费，按整组消耗预留。
            for hit in block:
                remaining -= request.cost(hit, len(selected))
                selected.append(reserved.popleft())
            continue
        if len(selected) + len(block) + (len(reserved) if reserved else 0) > request.limit:
            continue
        cost = sum(request.cost(hit, i) for i, hit in enumerate(block, len(selected)))
        if cost > remaining:
            continue
        # 前插整组可能增加受保护后缀的序号或标题开销。
        if reserved and sum(request.cost(hit, i) for i, hit in enumerate(
                reserved, len(selected) + len(block))) > remaining - cost:
            continue
        selected.extend(block)
        remaining -= cost
    return tuple(selected)


class EvidenceMeter(ABC):
    """宿主提供的本地计量器。按同一单位预估单条费用并核算完整交付格式。"""

    @abstractmethod
    def item_cost(self, item: Evidence) -> int:
        """返回一条证据连同分隔符的预估成本。"""

    @abstractmethod
    def total_cost(self, items: Sequence[Evidence]) -> int:
        """使用宿主实际的排序、格式和分词方式计量一组证据。"""


@dataclass(frozen=True, slots=True)
class MeasuredBudget:
    """独立于字符预算的宿主交付上限。"""

    max_units: int

    def __post_init__(self):
        if type(self.max_units) is not int or self.max_units < 1:
            raise ValueError("Measured budget must be a positive integer")


class MeasuredComposer(EvidenceComposer):
    """在原组装结果上按宿主计量选择完整证据，先确定可交付集合，再做跨条裁剪。"""

    def __init__(self, config: MeasuredBudget, delegate: EvidenceComposer, meter: EvidenceMeter):
        self.limit = config.max_units
        self.delegate = delegate
        self.meter = meter

    @staticmethod
    def _cost(value: int) -> int:
        if type(value) is not int or value < 0:
            raise ValueError("Evidence cost must be a nonnegative integer")
        return value

    def fits(self, items: Sequence[Evidence]) -> bool:
        """交付筛选可能引入新的分隔符。宿主发送前可按相同格式复核最终批次。"""
        return self._cost(self.meter.total_cost(items)) <= self.limit

    async def compose(self, request, ranked):
        remaining = self.limit
        selected = []
        sizes = []
        candidates = await self.delegate.compose(request, ranked)
        for order, items in groupby(candidates, key=lambda item: item.delivery_group or (item.ref,)):
            group = tuple(items)
            if tuple(item.ref for item in group) != order:
                continue
            cost = sum(self._cost(self.meter.item_cost(item)) for item in group)
            if cost <= remaining:
                selected.extend(group)
                sizes.append(len(group))
                remaining -= cost
        # 拼接后的费用未必可加。精确复算超限时，按组移除末尾。
        while selected and not self.fits(selected):
            del selected[-sizes.pop():]
        return tuple(selected)
