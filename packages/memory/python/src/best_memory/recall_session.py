"""召回策略使用的单次证据会话，核心统一校验授权、版本、原文区间及预算。"""

from __future__ import annotations

import asyncio
from collections import Counter, defaultdict
from collections.abc import Awaitable, Callable, Mapping, Sequence
from contextlib import contextmanager, nullcontext
from contextvars import ContextVar
from dataclasses import dataclass, replace
from datetime import datetime
from itertools import count, groupby
from math import isfinite
from sys import maxsize
from time import perf_counter_ns
from types import MappingProxyType
from typing import TYPE_CHECKING, Literal

from .models import (
    RECALL_CONTEXT, ReadScope, Candidate, Evidence, Expansion, MemoryRecord, MemoryRef, Ref, Source,
    SourceQuery, SourceRef, SourceTimeWindow, SpaceRef, TextChunk, TextSpan, UseRestriction, utcnow,
)
from .ports import EvidenceExpander, PairScorer, PassageFilter, QueryableSourceProvider, Ranker, SpanContext
from .text import merge_text_spans, project_spans, scoring_text, text_selector_span, uncovered_text_citations

if TYPE_CHECKING:
    from .engine import MemoryEngine

SOURCE_QUERY_LIMIT = 8


@dataclass(frozen=True, slots=True)
class CompositionDecision:
    """一次组装判断。rank 属于当前分配尝试，input_rank 属于流水线候选。"""

    rank: int
    layer: str | None
    selection_pass: int
    reason: Literal[
        "selected", "source_deferred", "item_limit", "layer_limit", "character_budget", "source_speaker_budget",
        "fact_version", "fact_condition", "example_replaced_source", "example_source_unavailable",
        "example_replaced_trace", "example_parent_unavailable", "observation_replaced_source",
        "observation_supplemented",
    ]
    remaining: int
    cost: int | None = None
    delivered: bool | None = None
    input_rank: int | None = None
    attempt: int | None = None


@dataclass(frozen=True, slots=True)
class RecallRequest:
    """一次召回的不可变访问范围、查询及预算。"""

    access: ReadScope
    query: str
    budget: int
    limit: int
    allowed_refs: frozenset[Ref] | None
    at: datetime
    historical: bool
    source_queries: tuple[SourceQuery, ...]
    overhead: Callable[[Evidence, int], int] | None = None
    composition: Callable[[CompositionDecision, Ref], None] | None = None
    next_composition_attempt: Callable[[], int] | None = None
    attributes: Mapping[str, str] | None = None
    uncovered_citations: frozenset[tuple[MemoryRef, SourceRef]] = frozenset()
    score_sources: Callable[[PairScorer, Sequence[SourceRef]], Awaitable[Mapping[SourceRef, float]]] | None = None

    def __post_init__(self) -> None:
        # 整批检查后再交给召回插件，避免前面的合法连接已收到一个应当拒绝的请求。
        if any(source.space not in self.access.read_spaces for source in self.source_queries):
            raise PermissionError("Source query space is not readable")
        if self.attributes is not None:
            attributes = dict(self.attributes)
            if any(not isinstance(part, str) or not part.strip()
                   for item in attributes.items() for part in item):
                raise ValueError("Recall attributes require nonempty string names and values")
            object.__setattr__(self, "attributes", MappingProxyType(attributes))

    def cost(self, item: Evidence, index: int) -> int:
        """格式化器只能增加真实正文之外的字符成本。"""
        extra = self.overhead(item, index) if self.overhead else 0
        if type(extra) is not int or extra < 0:
            raise ValueError("Invalid evidence formatting overhead")
        return len(item.text) + extra


@dataclass(frozen=True, slots=True)
class _OrderedSupplement:
    """暂存在独立会话内的补充证据，余量仍由原召回的最终交付决定。"""

    staged: RecallSession
    evidence: tuple[Evidence, ...]
    max_tail_items: int
    deadline: float | None


_active_trace: ContextVar[RecallTrace | None] = ContextVar("best_memory_trace", default=None)


def measure_retrieval(stage: str):
    """将检索插件子阶段计入当前异步任务的追踪，直接调用插件时不要求创建会话。"""
    trace = _active_trace.get()
    return trace.measure(stage) if trace is not None else nullcontext()


def record_composition_choice(stage: str, *, alternative: bool) -> None:
    """只追踪采用的组装分支，不记录反馈、预测分、查询或证据引用。"""
    trace = _active_trace.get()
    if trace is not None:
        trace.stages.append((f"{stage}.{'alternative' if alternative else 'baseline'}", 1))


def record_scoring_coverage(stage: str, candidates: Sequence[Evidence], scored_indices: Sequence[int]) -> None:
    """只在收到有效打分后按层记录参与重排和沿用初排的数量。"""
    trace = _active_trace.get()
    if trace is None:
        return
    scored = set(scored_indices)
    counts = Counter((i in scored, item.layer or "source") for i, item in enumerate(candidates))
    for (is_scored, layer), size in counts.items():
        phase = "scored" if is_scored else "unscored"
        trace.stages.append((f"{stage}.{phase}.{layer}", size))


class RecallTrace:
    """按请求保存阶段计数、耗时及可选组装判断，不收集正文、查询或来源标识。"""

    def __init__(self, *, composition: bool = False, timing: bool = False) -> None:
        self.stages: list[tuple[str, int]] = []
        self.composition: list[CompositionDecision] | None = [] if composition else None
        self.timings_ms: dict[str, list[float]] | None = {} if timing else None
        self.has_request_only_candidates = False

    @contextmanager
    def measure(self, stage: str):
        """用单调时钟记录一段实际执行时间，保留重复调用和已失败的尝试。"""
        token = _active_trace.set(self)
        timings = self.timings_ms
        started = perf_counter_ns() if timings is not None else 0
        try:
            yield
        finally:
            _active_trace.reset(token)
            if timings is not None:
                timings.setdefault(stage, []).append((perf_counter_ns() - started) / 1_000_000)


class RecallSession:
    """提供一次请求内的受控证据回读，策略只能引用已核验的候选。"""

    def __init__(
        self, engine: MemoryEngine, access: ReadScope, query: str, budget: int,
        limit: int, allowed_refs: frozenset[Ref] | None, at: datetime, historical: bool,
        source_queries: tuple[SourceQuery, ...] = (),
        overhead: Callable[[Evidence, int], int] | None = None,
        trace: RecallTrace | None = None,
        *, attributes: Mapping[str, str] | None = None,
    ) -> None:
        self.trace = trace
        self.span_context: SpanContext | None = None
        self.cited_source_context_chars: int | None = None
        self.cited_source_min_chars = 0
        self.engine = engine
        self._composition_refs: dict[int, Ref] = {}
        # 宿主可复用带写入权限的上下文，读取插件只能看到本次有效读取范围。
        scope = access.narrow(access.read_spaces)
        observer = None
        next_attempt = None
        if trace is not None and trace.composition is not None:
            decisions, refs = trace.composition, self._composition_refs

            def observe(decision: CompositionDecision, ref: Ref) -> None:
                """引用仅保留在执行中的会话，追踪对象只接收匿名判断。"""
                refs[len(decisions)] = ref
                decisions.append(decision)

            observer = observe
            next_attempt = count(1).__next__
        self._request = RecallRequest(scope, query, budget, limit, allowed_refs, at, historical,
                                      source_queries, overhead, observer, next_attempt, attributes)
        self._live: dict[Ref, Source] = {}
        self._unregistered: set[SourceRef] = set()
        self._cache: dict[MemoryRef, tuple[MemoryRecord, tuple[SourceRef, ...]] | None] = {}
        self._context_matches: dict[MemoryRef, bool] = {}
        self._full: dict[Ref, Evidence] = {}
        self._projected: dict[Ref, Evidence] | None = None
        self._spans: dict[Ref, tuple[TextSpan, ...]] = {}
        self._delivery_groups: dict[Ref, tuple[Ref, ...]] = {}
        self._supplement_anchors: dict[Ref, Ref] = {}
        self._expansion_via: dict[Ref, tuple[MemoryRef, ...]] = {}
        self._eligible: set[Ref] | None = None
        self._checked_restrictions: frozenset[UseRestriction] = frozenset()
        self._ordered_publication_guard: Callable[[], Awaitable[bool]] | None = None
        self._ordered_supplement: _OrderedSupplement | None = None
        self._ordered_quote_spans: dict[Ref, tuple[TextSpan, ...]] = {}

    @classmethod
    async def read_one(
        cls, engine: MemoryEngine, access: ReadScope, target: Ref | Source, *,
        allowed_refs: frozenset[Ref] | None, query: str = "", at: datetime | None = None,
        historical: bool = False,
    ) -> Evidence | None:
        """点查不经过检索插件，使用独立会话复核限制判断期间的版本变化和撤回。"""
        ref = target.ref if isinstance(target, Source) else target
        if not access.permits(ref, allowed_refs):
            return None
        at = at or utcnow()
        if at.utcoffset() is None:
            raise ValueError("Recall time must have a timezone")
        session = cls(engine, access, query, maxsize, 1, allowed_refs, at, historical)
        checked = await session.read_direct(target)
        return engine._response_evidence(checked[0]) if checked else None

    async def read_direct(self, target: Ref | Source | None = None) -> tuple[Evidence, ...]:
        """按引用或会话绑定的单个动态查询回读，保留真实引用供核心完成交付校验。"""
        if target is None:
            (channel,) = await self.search_sources(self.request.limit)
            candidates = tuple({c.ref: c for c in channel}.values())
        else:
            ref = target.ref if isinstance(target, Source) else target
            if isinstance(target, Source):
                self._live[ref] = target
            candidates = (Candidate(ref, 0.0, "direct"),)
        found = await self.resolve(candidates)
        return await self.finalize(await self.eligible(found, apply_context=False)) if found else ()

    @classmethod
    async def read_groups(
        cls, engine: MemoryEngine, access: ReadScope, query: str,
        targets: Mapping[str, Ref | SourceQuery], *, allowed_refs: frozenset[Ref] | None,
    ) -> dict[str, tuple[Evidence, ...]]:
        """按组独立回读。全部外部等待结束后，同一快照中仍完整的组才能交付。"""
        if not targets or not access.read_spaces or allowed_refs == frozenset():
            return {}
        access = access.narrow(access.read_spaces)
        results = {}
        groups = {}
        registered: set[Ref] = set()
        temporary: set[SourceRef] = set()
        async with engine.request():
            for key, target in targets.items():
                if target.space not in access.read_spaces:
                    continue
                sources = (target,) if isinstance(target, SourceQuery) else ()
                session = cls(engine, access, query, maxsize, SOURCE_QUERY_LIMIT, allowed_refs, utcnow(), False, sources)
                try:
                    checked = await session.read_direct(None if isinstance(target, SourceQuery) else target)
                except (ConnectionError, TimeoutError, PermissionError):
                    continue
                if checked:
                    refs = set(session._dependents(checked))
                    pending = session._unregistered.intersection(refs)
                    temporary.update(pending)
                    registered.update(refs - pending)
                    groups[key] = refs, pending, session._checked_restrictions
                    results[key] = tuple(engine._response_evidence(item) for item in checked)
            if not results or len(targets) == 1:
                return results
            # 同一真实版本可能在两次读取间首次登记。只允许登记后的读取继续参与交付。
            try:
                current = frozenset(await engine._restrictions(access, utcnow()))
                active = set(await engine.store.resolve_active(
                    access, tuple(registered | temporary), unregistered=frozenset(temporary.difference(registered)),
                ))
            except (ConnectionError, TimeoutError, PermissionError):
                return {}
            return {key: results[key] for key, (refs, pending, guards) in groups.items()
                    if guards == current and refs <= active and pending.isdisjoint(registered)}

    @property
    def request(self) -> RecallRequest:
        return self._request

    def composition_request(self, ranked: Sequence[Evidence]) -> RecallRequest:
        """为本次排序提供组装编号及窗口与已核验引文的关系。"""
        async def score_sources(scorer: PairScorer, refs: Sequence[SourceRef]) -> Mapping[SourceRef, float]:
            proposed = {item.ref for item in ranked}
            return await self._score_composition_sources(scorer, tuple(ref for ref in refs if ref in proposed))

        request = replace(self.request, score_sources=score_sources)
        windows = {item.ref: item.spans for item in ranked if isinstance(item.ref, SourceRef) and item.spans}
        if windows:
            # 仅提供已读候选之间的覆盖关系。派生引用的坐标仍由核心持有。
            uncovered = frozenset(
                (item.ref, source)
                for item in ranked if isinstance(item.ref, MemoryRef)
                and (resolved := self._cache.get(item.ref)) is not None
                for source in uncovered_text_citations(windows, resolved[0].source_selectors)
            )
            if uncovered:
                request = replace(request, uncovered_citations=uncovered)
        observer = request.composition
        if observer is None:
            return request
        ranks = {item.ref: index for index, item in enumerate(ranked, 1)}

        def observe(decision: CompositionDecision, ref: Ref) -> None:
            observer(replace(decision, input_rank=ranks.get(ref)), ref)

        return replace(request, composition=observe)

    def count(self, stage: str, size: int) -> None:
        """阶段名为插件固定常量，重复阶段按调用顺序保留。"""
        if self.trace is not None:
            self.trace.stages.append((stage, size))

    def measure(self, stage: str):
        """可选的插件阶段计时，只用预定义阶段名。"""
        if self.trace is not None:
            return self.trace.measure(stage)
        return nullcontext()

    def complete_trace(self, delivered: Sequence[Evidence]) -> None:
        """组装判断和核心交付分别记账，使用同一次校验得到最终状态。"""
        if self._composition_refs:
            assert self.trace is not None and self.trace.composition is not None
            refs = {item.ref for item in delivered}
            decisions = self.trace.composition
            for index, ref in self._composition_refs.items():
                decisions[index] = replace(decisions[index], delivered=ref in refs)
            self._composition_refs.clear()

    def permits(self, ref: Ref) -> bool:
        """判断引用是否属于本次授权及调用方声明的可见集合。"""
        return self.request.access.permits(ref, self.request.allowed_refs)

    def filter_channels(self, channels: Sequence[Sequence[Candidate]]) -> tuple[tuple[Candidate, ...], ...]:
        """在融合前移除超出可见范围的引用。"""
        return tuple(tuple(c for c in group if self.permits(c.ref)) for group in channels)

    async def search_sources(self, limit: int, *, connection_concurrency: int = 1) -> tuple[tuple[Candidate, ...], ...]:
        """仅查询宿主选择的来源，按请求顺序返回各自的候选通道。"""
        if type(connection_concurrency) is not int or connection_concurrency < 1:
            raise ValueError("Source connection concurrency must be positive")
        access = self.request.access
        allowed = self.request.allowed_refs
        allowed_connections = None if allowed is None else {
            (ref.space, ref.connection_id) for ref in allowed if isinstance(ref, SourceRef)
        }
        queries = []
        by_connection = {}
        found: list[tuple[Source, ...]] = [()] * len(self.request.source_queries)
        for slot, request in enumerate(self.request.source_queries):
            connection = self.engine.connections.get(request.connection_id)
            if connection is None:
                raise ValueError("Unknown source connection")
            provider = self.engine.providers[connection.provider_id]
            if not isinstance(provider, QueryableSourceProvider):
                raise ValueError("Source connection does not support search")
            provider.validate_query(request.parameters)
            if allowed_connections is not None and (request.space, connection.connection_id) not in allowed_connections:
                # 每个请求对应一个通道。白名单排除整个来源时不访问外部服务。
                continue
            entry = slot, request, connection, provider
            queries.append(entry)
            by_connection.setdefault(connection.connection_id, []).append(entry)

        async def search(slot, request, connection, provider):
            scope = access.narrow((request.space,))
            rows = await provider.search(connection, request, scope, self.request.query, limit)
            if len(rows) > limit:
                raise ValueError("Source provider exceeded candidate limit")
            valid = []
            for row in rows:
                ref = row.ref
                if ref.space != request.space or ref.connection_id != connection.connection_id:
                    raise ValueError("Source provider returned an out-of-scope result")
                if not self.permits(ref) or row.withdrawn:
                    continue
                provider.validate_locator(dict(row.locator))
                valid.append(row)
            found[slot] = tuple(valid)

        workers = min(connection_concurrency, len(by_connection))
        if workers <= 1:
            for entry in queries:
                await search(*entry)
        else:
            groups = iter(by_connection.values())

            async def search_connections():
                # 一条连接的多个查询保持先后顺序，只有不同连接共享并发槽位。
                for group in groups:
                    for entry in group:
                        await search(*entry)

            tasks = tuple(asyncio.create_task(search_connections()) for _ in range(workers))
            try:
                await asyncio.gather(*tasks)
            finally:
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)

        channels = []
        for rows in found:
            channel = []
            for row in rows:
                ref = row.ref
                prior = self._live.get(ref)
                if prior is not None and (prior.locator != row.locator or prior.text != row.text):
                    raise ValueError("Conflicting results for one source version")
                self._live[ref] = row
                channel.append(Candidate(ref, 1 / (len(channel) + 1), ref.connection_id))
            if channel and self.trace is not None:
                self.trace.has_request_only_candidates = True
            channels.append(tuple(channel))
        return tuple(channels)

    async def _live_evidence(self, source: Source) -> Evidence | None:
        """记录本次回读所依据的登记状态，后续外部等待结束后再整批核验。"""
        access, ref = self.request.access, source.ref
        if not self.permits(ref) or source.withdrawn:
            return None
        connection = self.engine._connection(ref)
        self.engine.providers[connection.provider_id].validate_locator(dict(source.locator))
        head = await self.engine.store.current(ref)
        if head is None:
            self._unregistered.add(ref)
            text = source.text
            if text is None or connection.policy.recheck_access_on_use:
                text = await self.engine._provider_text(access, connection, source)
                if await self.engine.store.current(ref) is not None:
                    return None
        else:
            # 首次登记会改变出处及使用限制的判断依据，即使正文相同也不能沿用先前的临时判断。
            if head != ref or ref in self._unregistered:
                return None
            stored = await self.engine._read_source(access, ref)
            if stored is None:
                return None
            source = stored
            text = source.text
        if not text:
            return None
        return Evidence(ref, text, "Transient source", source.speaker, source.speaker,
                        source.occurred_at, 0.0, (ref,), request_only=True)

    async def resolve(
        self, candidates: Sequence[Candidate], *,
        offered: Sequence[Sequence[Candidate]] | None = None,
    ) -> tuple[Evidence, ...]:
        """核验候选及可选的融合输入，然后读取当前或指定历史版本。"""
        # 空区间元组表示全文，必须作为独立选项校验，不能按空集是任意集合的子集处理。
        authorized: dict[Ref, set[TextSpan | None]] = {}
        if offered is not None:
            for group in self.filter_channels(offered):
                for candidate in group:
                    authorized.setdefault(candidate.ref, set()).update(candidate.spans or (None,))
        scores: dict[Ref, float] = {}
        for candidate in candidates:
            if candidate.ref in scores or not isfinite(candidate.score):
                raise ValueError("Invalid recall candidate")
            if offered is not None and (
                candidate.ref not in authorized or not authorized[candidate.ref].issuperset(candidate.spans or (None,))
            ):
                raise ValueError("Fusion returned unsupported candidate or span")
            if not self.permits(candidate.ref):
                continue
            scores[candidate.ref] = candidate.score
            if candidate.spans:
                self._spans[candidate.ref] = candidate.spans
            else:
                self._spans.pop(candidate.ref, None)
        stored = tuple(ref for ref in scores if ref not in self._live)
        active = set(await self.engine.store.resolve_active(
            self.request.access, stored, historical=self.request.historical
        ))
        stored_sources = await self.engine._read_sources(
            self.request.access, tuple(ref for ref in stored if ref in active and isinstance(ref, SourceRef)),
            historical=self.request.historical,
        )
        evidence = []
        for ref, score in scores.items():
            if ref in self._live:
                item = await self._live_evidence(self._live[ref])
                if item is not None:
                    item = replace(item, score=score)
            elif isinstance(ref, SourceRef):
                row = stored_sources.get(ref)
                item = self.engine._source_evidence(row, score) if row is not None else None
            elif ref in active:
                item = await self.engine._evidence(
                    self.request.access, ref, score, self.request.at, self._cache,
                    historical=self.request.historical,
                )
            else:
                continue
            if item:
                if item.request_only and self.trace is not None:
                    self.trace.has_request_only_candidates = True
                if any(span.end_char > len(item.text) for span in self._spans.get(ref, ())):
                    raise ValueError("Evidence span exceeds current body")
                evidence.append(item)
        if evidence and len(scores) > 1 and not self._live.keys().isdisjoint(scores):
            # 动态回读等待期间，先读到的持久版本或上游依赖可能已失效。
            # 在候选交给限制判定、补查和重排前，用同一存储快照复核整批。
            inactive = await self._inactive_lineage(evidence)
            for ref in inactive:
                self._full.pop(ref, None)
            evidence = [item for item in evidence if item.ref not in inactive]
        self._full.update((item.ref, item) for item in evidence)
        self._eligible = None
        self._projected = None
        return tuple(evidence)

    async def prepare_ordered(
        self, refs: tuple[Ref, ...], *, verify_publication: Callable[[], Awaitable[bool]] | None = None,
        include_source_quotes: bool = False,
    ) -> tuple[Evidence, ...]:
        """暂存整组持久证据。选配引文时，将各跳获准的直接来源区间一并计费和核验。"""
        request = self.request
        if (not refs or len(refs) > request.limit or len(set(refs)) != len(refs)
                or not all(self.permits(ref) for ref in refs)):
            return ()

        staged = RecallSession(
            self.engine, request.access, request.query, request.budget, request.limit,
            request.allowed_refs, request.at, request.historical, overhead=request.overhead,
            trace=self.trace, attributes=request.attributes,
        )
        evidence = await staged.resolve(tuple(Candidate(ref, 0.0, "ordered_evidence") for ref in refs))
        if len(evidence) != len(refs) or any(item.request_only for item in evidence):
            return ()
        quote_spans = {}
        if include_source_quotes:
            evidence = await staged._ordered_with_quotes(evidence)
            if not evidence:
                return ()
            quote_spans = {item.ref: item.spans for item in evidence if isinstance(item.ref, SourceRef)}
        if (sum(request.cost(item, i) for i, item in enumerate(evidence)) > request.budget
                or len(await staged.eligible(evidence)) != len(evidence)):
            return ()

        # 采用获准的正文和依据。正式交付仍复核撤回并拒绝只剩部分成员的证据组。
        self._cache = staged._cache
        self._context_matches = staged._context_matches
        self._full = staged._full
        self._spans = staged._spans
        self._eligible = staged._eligible
        self._checked_restrictions = staged._checked_restrictions
        self._ordered_publication_guard = verify_publication
        self._ordered_quote_spans = quote_spans
        self._projected = staged._projected
        order = tuple(item.ref for item in evidence)
        if len(order) == 1:
            return evidence
        self._delivery_groups = dict.fromkeys(order, order)
        return tuple(replace(item, delivery_group=order) for item in evidence)

    async def _ordered_with_quotes(self, facts: tuple[Evidence, ...]) -> tuple[Evidence, ...]:
        """按首次引用顺序回读直接来源。同源多处引文在一个证据项中合并。"""
        spans: dict[SourceRef, list[TextSpan]] = {}
        for fact in facts:
            row = self._cache.get(fact.ref) if isinstance(fact.ref, MemoryRef) else None
            if row is None or not fact.sources:
                return ()
            citations = row[0].source_selectors
            if {selector.source for selector in citations} != set(fact.sources):
                return ()
            for citation in citations:
                span = text_selector_span(citation.locator)
                if span is None or not self.permits(citation.source):
                    return ()
                spans.setdefault(citation.source, []).append(span)
        if len(facts) + len(spans) > self.request.limit:
            return ()
        sources = await self.resolve(tuple(Candidate(ref, 0.0, "ordered_citation") for ref in spans))
        if (len(sources) != len(spans) or any(source.request_only or any(
            span.end_char > len(source.text) for span in spans[source.ref]
        ) for source in sources)):
            return ()
        self._spans.update({ref: merge_text_spans(parts) for ref, parts in spans.items()})
        evidence = (*facts, *sources)
        return self.project(evidence, self.matches(evidence))

    async def prepare_ordered_supplement(
        self, refs: tuple[Ref, ...], *, max_tail_items: int, deadline: float | None,
        verify_publication: Callable[[], Awaitable[bool]], include_source_quotes: bool = False,
    ) -> None:
        """在普通召回之后登记一条整组交付的候选。尾部交换只在最终核验通过时发生。"""
        if self._ordered_supplement is not None:
            return
        if deadline is not None and asyncio.get_running_loop().time() >= deadline:
            self.count("ordered_supplement_unavailable", 1)
            return
        request = self.request
        staged = RecallSession(
            self.engine, request.access, request.query, request.budget, request.limit,
            request.allowed_refs, request.at, request.historical, overhead=request.overhead,
            trace=self.trace, attributes=request.attributes,
        )
        async with asyncio.timeout_at(deadline):
            evidence = await staged.prepare_ordered(refs, verify_publication=verify_publication,
                                                    include_source_quotes=include_source_quotes)
        if evidence:
            self._ordered_supplement = _OrderedSupplement(staged, evidence, max_tail_items, deadline)

    async def expand(
        self, evidence: Sequence[Evidence], additions: Sequence[Expansion], *, weight: float,
    ) -> tuple[Evidence, ...]:
        """按已回读锚点接收扩展提案，任何新增引用仍须经过核心回读。"""
        if not isfinite(weight) or weight < 0:
            raise ValueError("Invalid expansion weight")
        known = {item.ref: self._full[item.ref].score for item in evidence}
        scores: dict[Ref, float] = {}
        source_spans: dict[Ref, set[TextSpan]] = {}
        whole: set[Ref] = set()
        paths: dict[Ref, tuple[MemoryRef, ...]] = {}
        for expansion in additions:
            if expansion.anchor not in known or not self.permits(expansion.ref):
                continue
            ref, via = expansion.ref, expansion.path
            score = known[expansion.anchor] * weight
            if via:
                if (ref in known or (ref in paths and (not paths[ref] or scores[ref] >= score))
                        or not await self._expansion_path(via)):
                    continue
            spans = self._cited_source_spans(expansion) if expansion.use_source_selector and ref not in known else ()
            if via and expansion.use_source_selector and not spans:
                continue
            if ref in paths and via != paths[ref]:
                source_spans.pop(ref, None)
                whole.discard(ref)
                paths[ref] = via
                scores[ref] = score
            else:
                paths[ref] = via
                scores[ref] = max(score, scores.get(ref, 0))
            if ref in known:
                continue
            if spans:
                source_spans.setdefault(ref, set()).update(spans)
            else:
                whole.add(ref)
        for ref, via in paths.items():
            if via:
                self._expansion_via[ref] = via
            else:
                self._expansion_via.pop(ref, None)
        result = [
            replace(self._full[item.ref], score=max(self._full[item.ref].score,
                                                    scores.pop(item.ref, self._full[item.ref].score)))
            for item in evidence
        ]
        self._full.update((item.ref, item) for item in result)
        result.extend(await self.resolve(tuple(
            Candidate(ref, score, "expansion",
                      tuple(sorted(source_spans.get(ref, ()), key=lambda s: (s.start_char, s.end_char)))
                      if ref not in whole else ())
            for ref, score in scores.items()
        )))
        return tuple(result)

    async def _expansion_path(self, path: tuple[MemoryRef, ...]) -> bool:
        """对所有中间记忆复用当前请求的证据链校验。"""
        for ref in path:
            if not self.permits(ref) or await self.engine._lineage(
                self.request.access, ref, self.request.at, self._cache, historical=self.request.historical,
            ) is None:
                return False
        return True

    def _expansion_sources(self, item: Evidence) -> tuple[SourceRef, ...]:
        """读取路径所依赖的精确来源版本，供来源策略和实时权限复核。"""
        sources = list(item.sources)
        for ref in self._expansion_via.get(item.ref, ()):
            route = self._cache[ref]
            assert route is not None
            sources.extend(route[1])
        return tuple(sources)

    def _cited_source_spans(self, expansion: Expansion) -> tuple[TextSpan, ...]:
        """只取核心已复核的出处。显式中间链允许沿仍可见的父记忆读取引用区间。"""
        pending = list(expansion.path) or [expansion.anchor]
        visited = set()
        spans = []
        while pending:
            ref = pending.pop()
            if not isinstance(ref, MemoryRef) or ref in visited or not self.permits(ref):
                continue
            visited.add(ref)
            if (resolved := self._cache.get(ref)) is None:
                continue
            record, _ = resolved
            for selector in record.source_selectors:
                if selector.source == expansion.ref and (span := text_selector_span(selector.locator)) is not None:
                    spans.append(span)
            if expansion.path:
                pending.extend(record.parents)
        return merge_text_spans(spans)

    def _matches_context(self, ref: MemoryRef) -> bool:
        """同一请求内复用精确版本的上下文匹配，派生记忆继承父版本的使用范围。"""
        if ref not in self._context_matches:
            resolved = self._cache[ref]
            assert resolved is not None
            record, _ = resolved
            attributes = self.request.attributes or {}
            self._context_matches[ref] = all(
                isinstance(claim.value, dict) and bool(claim.value)
                and all(value == attributes.get(key) and isinstance(value, str) for key, value in claim.value.items())
                for claim in record.claims if claim.predicate == RECALL_CONTEXT
            ) and all(self._matches_context(parent) for parent in record.parents)
        return self._context_matches[ref]

    async def _filter_source_time(
        self, evidence: tuple[Evidence, ...], windows: Mapping[tuple[SpaceRef, str], Sequence[SourceTimeWindow]],
    ) -> tuple[Evidence, ...]:
        """按已登记的来源版本回读时间，派生记忆和展开路径继承全部来源限制。"""
        applicable: dict[Ref, set[SourceRef]] = {}
        source_times: dict[SourceRef, datetime | None] = {}
        for item in evidence:
            matched = {ref for ref in self._expansion_sources(item)
                       if (ref.space, ref.connection_id) in windows}
            applicable[item.ref] = matched
            for ref in matched:
                if ref not in source_times:
                    source_times[ref] = None
                    if ref in self._unregistered or ref.space not in self.request.access.read_spaces:
                        continue
                    source = await self.engine.store.source(ref, current_only=not self.request.historical)
                    if source is not None and not source.withdrawn:
                        source_times[ref] = source.occurred_at
        return tuple(item for item in evidence if all(
            rule.contains(source_times[ref])
            for ref in applicable[item.ref] for rule in windows[(ref.space, ref.connection_id)]
        ))

    async def eligible(self, evidence: Sequence[Evidence], *, apply_context: bool = True) -> tuple[Evidence, ...]:
        """在完整原文上判断使用限制，禁止借由裁剪规避限制。"""
        originals = tuple(self._full[item.ref] for item in evidence)
        if apply_context:
            applicable = tuple(item for item in originals
                               if (not isinstance(item.ref, MemoryRef) or self._matches_context(item.ref))
                               and all(map(self._matches_context, self._expansion_via.get(item.ref, ()))))
            if len(applicable) != len(originals):
                self.count("context_excluded", len(originals) - len(applicable))
            originals = applicable
        with self.measure("eligibility.snapshot"):
            guards = await self.engine._restrictions(self.request.access, utcnow())
        windows: dict[tuple[SpaceRef, str], list[SourceTimeWindow]] = defaultdict(list)
        natural = []
        for guard in guards:
            if isinstance(rule := guard.request, SourceTimeWindow):
                windows[guard.ref.space, rule.connection_id].append(rule)
            else:
                natural.append(guard)
        if windows and originals:
            with self.measure("eligibility.source_time"):
                eligible = await self._filter_source_time(originals, windows)
            self.count("eligibility_source_time_excluded", len(originals) - len(eligible))
            originals = eligible
        if natural:
            policy = self.engine.eligibility
            if policy is None:
                self.count("eligibility_policy_unavailable", len(originals))
                originals = ()
            elif policy.uses_model:
                # 受限候选不能免审放行。限制本身若不能交给模型，也不能删去该限制后继续判断。
                if all(guard.model_eligible for guard in natural):
                    model_inputs = tuple(item for item in originals if self.model_eligible(item))
                    self.count("eligibility_candidate_forbidden", len(originals) - len(model_inputs))
                    originals = model_inputs
                else:
                    self.count("eligibility_restriction_forbidden", len(originals))
                    originals = ()
            if policy is not None and originals:
                adjudicate = {item.ref: item for item in originals}
                intermediates = dict.fromkeys(
                    ref for item in originals for ref in self._expansion_via.get(item.ref, ())
                )
                for ref in intermediates:
                    if ref not in adjudicate:
                        row = await self.engine._evidence(
                            self.request.access, ref, 0.0, self.request.at, self._cache,
                            historical=self.request.historical,
                        )
                        if row is not None and (not policy.uses_model or self.model_eligible(row)):
                            adjudicate[ref] = row
                with self.measure("eligibility.policy"):
                    filtered = await policy.filter(
                        self.request.access, self.request.query, tuple(adjudicate.values()), tuple(natural),
                    )
                refs = {item.ref for item in filtered} & adjudicate.keys()
                permitted = tuple(item for item in originals if item.ref in refs
                                  and refs.issuperset(self._expansion_via.get(item.ref, ())))
                self.count("eligibility_policy_excluded", len(originals) - len(permitted))
                originals = permitted
        self._checked_restrictions = frozenset(guards)
        self._eligible = {item.ref for item in originals}
        return originals

    def model_eligible(self, item: Evidence) -> bool:
        """临时证据或依赖任何受限来源的记忆都不能进入召回模型。"""
        return not item.request_only and self.engine._model_eligible(self._expansion_sources(item))

    async def _score_composition_sources(
        self, scorer: PairScorer, refs: Sequence[SourceRef],
    ) -> Mapping[SourceRef, float]:
        """组装器只提交引用，实际评分正文来自本轮投影并重新校验。"""
        projected, eligible = self._projected or {}, self._eligible or set()
        candidates = [projected[ref] for ref in dict.fromkeys(refs)
                      if isinstance(ref, SourceRef) and ref in eligible and ref in projected
                      and not projected[ref].spans and self.model_eligible(projected[ref])]
        if not candidates:
            return {}
        candidates = await self._recheck_registered_sources(candidates)
        current = await self.engine._restrictions(self.request.access, utcnow())
        if frozenset(current) != self._checked_restrictions:
            return {}
        inactive = await self._inactive_lineage(candidates)
        active = [item for item in candidates if item.ref not in inactive]
        if not active:
            return {}
        with self.measure("composition_source_scoring"):
            scores = await scorer.score(self.request.query, [scoring_text(item) for item in active])
        if len(scores) != len(active) or any(not isfinite(score) for score in scores):
            raise ValueError("Invalid composition source scores")
        self.count("composition_sources_scored", len(active))
        return {item.ref: score for item, score in zip(active, scores, strict=True)}

    def planning_inputs(self, evidence: Sequence[Evidence]) -> tuple[tuple[Evidence, ...], tuple[tuple[Ref, Ref], ...]]:
        """不将实时结果和受限来源转交补查插件，也不暴露集合外的依赖标识。"""
        nodes = tuple(item for item in evidence if self.model_eligible(item))
        visible = {item.ref for item in nodes}
        edges: list[tuple[Ref, Ref]] = []
        for item in nodes:
            if isinstance(item.ref, MemoryRef) and (resolved := self._cache.get(item.ref)):
                record, _ = resolved
                dependencies: tuple[Ref, ...] = (*record.sources, *record.parents)
                edges.extend((item.ref, dep) for dep in dependencies if dep in visible)
        scoped = tuple(replace(item, sources=tuple(s for s in item.sources if s in visible)) for item in nodes)
        return scoped, tuple(edges)

    def offer_whole(self, evidence: Sequence[Evidence], refs: set[Ref]) -> None:
        """为同一版本同时保留全文与局部命中，预算不足时仍可交付片段。"""
        for item in evidence:
            if item.ref not in refs or item.ref not in self._spans:
                continue
            length = len(self._full[item.ref].text)
            if self.request.cost(self._full[item.ref], 0) <= self.request.budget:
                # 全文是可扩展的备选，不能抢占其他来源的首个命中。
                full = TextSpan(0, length)
                if full not in self._spans[item.ref]:
                    self._spans[item.ref] = (*self._spans[item.ref], full)

    def _span_window(self, text: str, anchor: TextSpan, margin: int) -> TextSpan:
        start = max(0, anchor.start_char - margin)
        end = min(len(text), anchor.end_char + margin)
        if self.span_context is None or (start == anchor.start_char and end == anchor.end_char):
            return TextSpan(start, end)
        relative = TextSpan(anchor.start_char - start, anchor.end_char - start)
        narrowed = self.span_context.narrow(text[start:end], relative)
        if (not isinstance(narrowed, TextSpan) or narrowed.start_char > relative.start_char
                or narrowed.end_char < relative.end_char or narrowed.end_char > end - start):
            raise ValueError("Span context returned an unsupported range")
        return TextSpan(start + narrowed.start_char, start + narrowed.end_char)

    def matches(
        self, evidence: Sequence[Evidence], *, context_chars: int = 0,
    ) -> Mapping[Ref, tuple[TextSpan, ...]]:
        """提供已核验的命中区间及其原文内的可选上下文，保留原命中供紧预算使用。"""
        if type(context_chars) is not int or context_chars < 0:
            raise ValueError("Span context must be a non-negative integer")
        matches = {item.ref: self._spans[item.ref] for item in evidence if item.ref in self._spans}
        if context_chars:
            for ref, spans in matches.items():
                text = self._full[ref].text
                # 先交给选择器各轮实际命中的区间，再提供周边文字，避免首段扩展挤掉补查命中。
                expanded = (self._span_window(text, span, context_chars) for span in spans)
                matches[ref] = tuple(dict.fromkeys((*spans, *expanded)))
        return MappingProxyType(matches)

    async def refine(
        self, evidence: Sequence[Evidence], policy: PassageFilter, *, context_chars: int, query: str | None = None,
    ) -> tuple[tuple[Evidence, ...], int]:
        """只向插件提供已核验区间的切片，拒绝越界、跨缺口或改变来源版本的提案。"""
        eligible = self._eligible or set()
        items = tuple(self._full[e.ref] for e in evidence if e.ref in eligible)
        if not items:
            return (), 0
        if policy.uses_model and not all(map(self.model_eligible, items)):
            # 混合来源保持上一步的完整选择，既不外发受限片段，也不静默丢弃它们。
            self.count("model_filter_skipped", 1)
            return items, context_chars
        matches = self.matches(items, context_chars=context_chars)
        passages = {
            e.ref: tuple(
                TextChunk(s.start_char, s.end_char, e.text[s.start_char:s.end_char],
                          covers_source=s.start_char == 0 and s.end_char == len(e.text),
                          source_chars=len(e.text), speaker=e.speaker)
                for s in merge_text_spans(matches[e.ref])
            ) if e.ref in matches else (TextChunk(0, len(e.text), e.text, covers_source=True,
                                                   source_chars=len(e.text), speaker=e.speaker),)
            for e in items
        }
        selected = await policy.select(self.request.query if query is None else query, MappingProxyType(passages))
        if selected is None:
            self.count("passage_filter_abstained", 1)
            return items, context_chars
        approved = {}
        for ref, spans in selected.items():
            if (ref not in passages or not isinstance(spans, tuple) or not spans
                    or any(not isinstance(s, TextSpan) or not any(
                        p.start_char <= s.start_char and s.end_char <= p.end_char for p in passages[ref]
                    ) for s in spans)):
                raise ValueError("Passage filter returned unsupported evidence spans")
            approved[ref] = tuple(dict.fromkeys(spans))
        self.count("filtered_passages", sum(map(len, approved.values())))
        # 保留候选原有的全文状态，使原样放行的超长来源仍可参与预算内摘录。
        self._spans.update({
            ref: spans for ref, spans in approved.items()
            if ref in matches or spans != (TextSpan(0, len(self._full[ref].text)),)
        })
        self._eligible = set(approved)
        # 上下文已经在切片前扩展。再次扩展会把刚筛掉的正文带回交付结果。
        return tuple(e for e in items if e.ref in approved), 0

    def project(
        self, evidence: Sequence[Evidence], selected: Mapping[Ref, tuple[TextSpan, ...]], *, context_chars: int = 0,
        excerpts: Mapping[Ref, tuple[TextSpan, ...]] | None = None,
    ) -> tuple[Evidence, ...]:
        """已有命中只能选择其授权区间。仅对本次可见全文允许另行收窄为原文片段。"""
        matches = self.matches(evidence, context_chars=context_chars)
        if selected.keys() != matches.keys() or any(
            not parts or not set(parts) <= set(matches[ref]) for ref, parts in selected.items()
        ):
            raise ValueError("Span selector returned unsupported evidence spans")
        result = []
        for row in evidence:
            item = self._full[row.ref]
            if excerpts and row.ref in excerpts:
                windows = excerpts[row.ref]
                if row.ref in matches:
                    raise ValueError("Cannot replace matched evidence with an excerpt")
                item = self._excerpt(item, windows)
            if item.ref in selected:
                item = project_spans(item, selected[item.ref])
            result.append(item)
        self._projected = {item.ref: item for item in result}
        return tuple(result)

    @staticmethod
    def _excerpt(item: Evidence, windows: tuple[TextSpan, ...]) -> Evidence:
        """只允许收窄完整来源。始终从会话正文切片，不接受插件给出的替代正文。"""
        if (item.spans or not isinstance(item.ref, SourceRef) or not windows
                or any(not isinstance(s, TextSpan) or s.end_char > len(item.text) for s in windows)):
            raise ValueError("Excerpt requires an authorized full source and valid ranges")
        return project_spans(item, windows)

    async def refine_for_composition(
        self, ranked: Sequence[Evidence], policies: Sequence[PassageFilter], *, query: str | None = None,
    ) -> tuple[Evidence, ...]:
        """按既定排序收窄候选的核验区间，保留各候选的重排分数。"""
        projected = self._projected or {}
        items = tuple(projected[row.ref] for row in ranked)
        scores = {row.ref: row.score for row in ranked}
        filtered = await self._refine_passages(items, policies, "composition_filter_refs", query=query)
        return tuple(replace(item, score=scores[item.ref]) for item in filtered)

    async def refine_delivery(
        self, composed: Sequence[Evidence], policies: Sequence[PassageFilter],
    ) -> tuple[Evidence, ...]:
        """仅在组装完成的有效证据中继续收窄，保留组装顺序和原文坐标。"""
        return await self._refine_passages(await self.finalize(composed), policies, "delivery_refs")

    async def _refine_passages(
        self, items: Sequence[Evidence], policies: Sequence[PassageFilter], counter: str, *, query: str | None = None,
    ) -> tuple[Evidence, ...]:
        # 只从上一步留下的区间筛选，不能恢复此前淘汰的原文。
        self._spans = {item.ref: item.spans for item in items if item.spans}
        for policy in policies:
            if not items:
                break
            items, _ = await self.refine(items, policy, context_chars=0, query=query)
            self.count(counter, len(items))
        return self.project(items, self.matches(items))

    async def supplement(
        self, composed: Sequence[Evidence], expander: EvidenceExpander, policies: Sequence[PassageFilter],
        *, ranker: Ranker | None = None, rank_timeout: float | None = None,
    ) -> tuple[Evidence, ...]:
        """保留已核验的交付。只在剩余预算内追加仍有可见锚点的来源。"""
        baseline = await self.finalize(composed)
        baseline_refs = {item.ref for item in baseline}
        remaining = self.request.budget - sum(self.request.cost(item, i) for i, item in enumerate(baseline))
        if not baseline or len(baseline) == self.request.limit or remaining <= 0:
            return baseline
        guards = self._checked_restrictions
        projected = self._projected or {}
        proposals = await expander.expand(self.request.access, self.request.query, baseline,
                                          allowed_refs=self.request.allowed_refs)
        anchors: dict[Ref, Ref] = {}
        candidates = []
        for proposal in proposals:
            ref = proposal.ref
            if (not isinstance(ref, SourceRef) or not self.permits(ref) or proposal.anchor not in baseline_refs
                    or ref in baseline_refs or ref in anchors):
                continue
            # 已被前序阶段删去或裁剪的来源不能作为新的全文回补。
            prior = projected.get(ref)
            if ref in self._delivery_groups or (ref in self._full and (prior is None or prior.spans)):
                continue
            path = proposal.path
            if path and not await self._expansion_path(path):
                continue
            citations = self._cited_source_spans(proposal) if proposal.use_source_selector else ()
            if path:
                if proposal.use_source_selector and not citations:
                    continue
                self._expansion_via[ref] = path
            anchors[ref] = proposal.anchor
            candidates.append(Candidate(ref, 0.0, "delivery_expansion", citations))
            if len(candidates) == self.request.limit:
                break
        if not candidates:
            return baseline
        additions = await self.resolve(candidates)
        approved = await self.eligible((*baseline, *additions))
        if guards != self._checked_restrictions:
            self.count("restrictions_changed", 1)
            return ()
        approved_refs = {item.ref for item in approved}
        additions = (tuple(item for item in additions if item.ref in approved_refs)
                     if baseline_refs <= approved_refs else ())
        for policy in policies:
            if not additions:
                break
            additions, _ = await self.refine(additions, policy, context_chars=0)
        additions = self.project(additions, self.matches(additions))
        if ranker is not None and additions:
            if ranker.uses_model and not all(map(self.model_eligible, additions)):
                self.count("supplement_ranker_skipped", 1)
                if not ranker.include_unranked:
                    additions = ()
            else:
                with self.measure("supplement_ranking"):
                    deadline = asyncio.timeout(rank_timeout if ranker.uses_model else None)
                    try:
                        async with deadline:
                            ranked = await ranker.rank_scoped(
                                self.request.access, self.request.query, additions,
                                sum(len(item.text) for item in additions),
                            )
                    except TimeoutError:
                        if not deadline.expired():
                            raise
                        self.count("supplement_ranker_timed_out", 1)
                        if not ranker.include_unranked:
                            additions = ()
                    else:
                        # 排名只提供顺序，最终候选仍使用已经核验的原文及区间。
                        items_by_ref = {item.ref: item for item in additions}
                        additions = tuple(items_by_ref.pop(item.ref) for item in ranked if item.ref in items_by_ref)
        selected = list(baseline)
        for item in additions:
            if len(selected) == self.request.limit:
                break
            cost = self.request.cost(item, len(selected))
            if cost <= remaining:
                self._supplement_anchors[item.ref] = anchors[item.ref]
                selected.append(item)
                remaining -= cost
        self._eligible = {item.ref for item in selected}
        self._projected = {item.ref: item for item in selected}
        self.count("supplemented", len(selected) - len(baseline))
        return tuple(selected)

    def _dependents(self, items: Sequence[Evidence], paths: Sequence[MemoryRef] = ()) -> dict[Ref, set[MemoryRef]]:
        """从实际交付的版本向上追溯，保留所有祖先记忆和来源到其直接使用者的边。"""
        children: dict[Ref, set[MemoryRef]] = {item.ref: set() for item in items}
        children.update((ref, set()) for ref in paths)
        pending = list(children)
        while pending:
            ref = pending.pop()
            if isinstance(ref, MemoryRef):
                resolved = self._cache[ref]
                assert resolved is not None
                record, _ = resolved
                dependencies: tuple[Ref, ...] = (*record.sources, *record.parents)
                for dependency in dependencies:
                    if dependency not in children:
                        children[dependency] = set()
                        pending.append(dependency)
                    children[dependency].add(ref)
        return children

    async def _inactive_lineage(self, items: Sequence[Evidence]) -> set[Ref]:
        """一次复核后把失效状态传到依赖它的所有候选。"""
        paths = {item.ref: self._expansion_via[item.ref] for item in items if item.ref in self._expansion_via}
        children = self._dependents(items, tuple(ref for path in paths.values() for ref in path))
        active = await self.engine.store.resolve_active(
            self.request.access, tuple(children), historical=self.request.historical,
            unregistered=frozenset(ref for ref in self._unregistered if ref in children),
        )
        inactive = set(children).difference(active)
        pending = list(inactive)
        while pending:
            for child in children[pending.pop()]:
                if child not in inactive:
                    inactive.add(child)
                    pending.append(child)
        inactive.update(ref for ref, path in paths.items() if inactive.intersection(path))
        return inactive

    def _project_cited_sources(self, delivered: list[Evidence], context_chars: int) -> None:
        """最终清单确定后，仅收窄同批已交付记忆引用的全文。保持交付次序和预算。"""
        sources = {
            item.ref: item.text for item in delivered
            if isinstance(item.ref, SourceRef) and not item.spans and item.ref not in self._delivery_groups
            and len(item.text) >= self.cited_source_min_chars
        }
        windows: dict[Ref, list[TextSpan]] = {}
        for item in delivered:
            for selector in item.source_selectors:
                text = sources.get(selector.source)
                if text is not None and (span := text_selector_span(selector.locator)) and span.end_char <= len(text):
                    windows.setdefault(selector.source, []).append(self._span_window(text, span, context_chars))
        narrowed = 0
        for index, item in enumerate(delivered):
            if item.ref in windows:
                excerpt = project_spans(item, windows[item.ref])
                if excerpt.spans and self.request.cost(excerpt, index) <= self.request.cost(item, index):
                    delivered[index] = excerpt
                    narrowed += 1
        self.count("cited_sources_focused", narrowed)

    async def _recheck_registered_sources(self, items: Sequence[Evidence]) -> list[Evidence]:
        """按空间和连接批读需要实时鉴权的登记来源及依赖。"""
        required: dict[SourceRef, None] = {}
        sources = {}
        for item in items:
            if item.ref in self._live:
                continue
            rechecked = tuple(ref for ref in self._expansion_sources(item)
                              if self.engine._connection(ref).policy.recheck_access_on_use)
            sources[item.ref] = rechecked
            required.update(dict.fromkeys(rechecked))
        if not required:
            return list(items)
        active = set(await self.engine.store.resolve_active(
            self.request.access, tuple(required), historical=self.request.historical,
        ))
        reread = await self.engine._read_sources(
            self.request.access, tuple(ref for ref in required if ref in active),
            historical=self.request.historical,
        )
        return [
            item for item in items
            if all(ref in reread for ref in sources.get(item.ref, ()))
            and (item.ref not in required or (
                item.ref in reread and reread[item.ref].text == self._full[item.ref].text
            ))
        ]

    async def _read_ordered_supplement(self) -> tuple[Evidence, ...]:
        proposal = self._ordered_supplement
        if proposal is None or self._checked_restrictions != proposal.staged._checked_restrictions:
            return ()
        if proposal.deadline is not None and asyncio.get_running_loop().time() >= proposal.deadline:
            self.count("ordered_supplement_unavailable", 1)
            return ()
        try:
            with self.measure("ordered_supplement.recheck"):
                async with asyncio.timeout_at(proposal.deadline):
                    supplement = await proposal.staged.finalize(proposal.evidence)
        except (ConnectionError, TimeoutError):
            self.count("ordered_supplement_unavailable", 1)
            return ()
        if len(supplement) != len(proposal.evidence):
            return ()
        # 最后用同一批存储版本核验普通召回和补充组，连同各自的父项和原文来源。
        self._cache.update({ref: row for ref, row in proposal.staged._cache.items() if row is not None})
        return supplement

    def _fit_ordered_supplement(
        self, baseline: list[Evidence], supplement: tuple[Evidence, ...], max_tail_items: int,
    ) -> tuple[Evidence, ...]:
        baseline_refs = {item.ref for item in baseline}
        supplement_refs = {item.ref for item in supplement}
        if not baseline or supplement_refs <= baseline_refs:
            return tuple(baseline)
        # 只连续移除末尾整组证据。保留原始前缀，包括其引用、区间和交付次序。
        for removed in range(min(max_tail_items, len(supplement), len(baseline) - 1) + 1):
            cut = len(baseline) - removed
            if removed:
                group = baseline[cut].delivery_group
                if group and group == baseline[cut - 1].delivery_group:
                    continue
            kept = baseline[:cut]
            # 若普通前缀已有其中一跳，只追加缺失项会拆散或颠倒已验证的路径。
            if any(item.ref in supplement_refs for item in kept) or len(kept) + len(supplement) > self.request.limit:
                continue
            combined = (*kept, *supplement)
            if sum(self.request.cost(item, i) for i, item in enumerate(combined)) > self.request.budget:
                continue
            self.count("ordered_supplement_added", len(supplement_refs - baseline_refs))
            self.count("ordered_supplement_removed", removed)
            return combined
        return tuple(baseline)

    async def finalize(self, ranked: Sequence[Evidence]) -> tuple[Evidence, ...]:
        """独立验证策略最终引用，并以核心持有正文执行预算与版本复核。"""
        if self._eligible is None:
            await self.eligible(tuple(self._full.values()))
        eligible = self._eligible or set()
        if self._projected is None:
            evidence = tuple(item for item in self._full.values() if item.ref in eligible)
            self.project(evidence, self.matches(evidence))
        allowed = dict(self._projected or {})
        result: list[Evidence] = []
        for row in ranked:
            item = allowed.pop(row.ref, None)
            if item is None:
                raise ValueError("Ranker returned an invalid reference")
            if order := row.delivery_group:
                if (len(set(order)) != len(order) or len(order) < 2
                        or row.ref not in order or any(ref not in self._full for ref in order)):
                    raise ValueError("Invalid evidence delivery group")
                for ref in order:
                    if self._delivery_groups.setdefault(ref, order) != order:
                        raise ValueError("Conflicting evidence delivery groups")
            if row.ref in eligible:
                if row.spans and row.spans != item.spans:
                    if item.spans and any(
                        not isinstance(span, TextSpan) or not any(
                            offered.start_char <= span.start_char and span.end_char <= offered.end_char
                            for offered in item.spans
                        ) for span in row.spans
                    ):
                        raise ValueError("Excerpt exceeds the authorized evidence spans")
                    item = self._excerpt(self._full[item.ref], row.spans)
                result.append(item)
        result = await self._recheck_registered_sources(result)
        supplement = ()
        if result:
            verified = []
            for item in result:
                if item.ref in self._live:
                    fresh = await self._live_evidence(self._live[item.ref])
                    if fresh is None or fresh.text != self._full[item.ref].text:
                        continue
                verified.append(item)
            if verified and self._ordered_supplement is not None:
                supplement = await self._read_ordered_supplement()
            # 排序、筛选及来源回读都可能跨越限制变更。旧规则已影响整批候选及其顺序，
            # 不能只删除限制记录，也不能让旧结果触发新一轮模型调用。
            if verified:
                if self._ordered_publication_guard is not None:
                    with self.measure("ordered_evidence.recheck_publication"):
                        is_current = await self._ordered_publication_guard()
                    if not is_current:
                        self.count("ordered_evidence_publication_unavailable", 1)
                        return ()
                current = await self.engine._restrictions(self.request.access, utcnow())
                if frozenset(current) != self._checked_restrictions:
                    self.count("restrictions_changed", 1)
                    return ()
            # 对外部提供方的等待全部结束后，在同一存储快照复核父记忆和来源的撤回状态。
            inactive = await self._inactive_lineage((*verified, *supplement))
            result = [item for item in verified if item.ref not in inactive]
            if any(item.ref in inactive for item in supplement):
                supplement = ()
        # 撤权和版本淘汰会改变后续证据的位置，标题及序号只能按最终交付次序计费。
        remaining = self.request.budget
        delivered: list[Evidence] = []
        delivered_refs: set[Ref] = set()
        for order, entries in groupby(result, key=lambda item: self._delivery_groups.get(item.ref, (item.ref,))):
            if len(delivered) == self.request.limit:
                break
            group = tuple(entries)
            # 候选分组可能被筛选、缩短或撤回。失去任一完整成员时，其他成员也不交付。
            if len(order) > 1 and (tuple(item.ref for item in group) != order or any(
                item.spans != self._ordered_quote_spans.get(item.ref, ()) for item in group
            )):
                continue
            if len(delivered) + len(group) > self.request.limit:
                continue
            if self._supplement_anchors and any(
                item.ref in self._supplement_anchors and self._supplement_anchors[item.ref] not in delivered_refs
                for item in group
            ):
                continue
            cost = sum(self.request.cost(item, i) for i, item in enumerate(group, len(delivered)))
            if cost <= remaining:
                delivery_group = order if len(order) > 1 else ()
                for item in group:
                    if item.delivery_group != delivery_group:
                        item = replace(item, delivery_group=delivery_group)
                    if isinstance(item.ref, MemoryRef):
                        # 只在最终交付附加已授权的直接出处，避免让选材插件持有额外定位信息。
                        resolved = self._cache[item.ref]
                        assert resolved is not None
                        selectors = resolved[0].source_selectors
                        if selectors:
                            item = replace(item, source_selectors=tuple(s for s in selectors if self.permits(s.source)))
                    delivered.append(item)
                if self._supplement_anchors:
                    delivered_refs.update(item.ref for item in group)
                remaining -= cost
        if self.cited_source_context_chars is not None:
            self._project_cited_sources(delivered, self.cited_source_context_chars)
        if supplement:
            assert self._ordered_supplement is not None
            return self._fit_ordered_supplement(delivered, supplement, self._ordered_supplement.max_tail_items)
        return tuple(delivered)
