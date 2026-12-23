"""编排可替换的召回步骤并同步索引。"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from collections.abc import Sequence
from math import isfinite
from ..routing import RoutingPolicy
from .planning import MAX_QUERY_CHARS, EvidenceGraph, PlanningUnavailable, QueryPlanner
from .composition import BudgetComposer, EvidenceComposer, OverflowExcerpt
from .composition_policy import CompositionPlan, CompositionPolicy
from ...models import SourceRef
from ...ports import (
    PassageFilter,
    RecallStrategy,
    SpaceProcessor,
    EmbeddingModel,
    CandidateFusion,
    Chunker,
    EvidenceExpander,
    Ranker,
    SpanContext,
    SpanSelector,
    Retriever,
    VectorIndex,
)
from .ranking import BudgetRanker, rerank_eligible
from .retrievers import QueryEmbeddingTimeout
from .spans import CoverageSpanSelector
from .fusion import ReciprocalRankFusion
from .chunking import WholeTextChunker


class RecallPipeline(RecallStrategy):
    """官方召回编排插件；检索规模与各阶段策略由宿主注入。"""

    def __init__(
        self, retrievers: Sequence[Retriever], *, fusion: CandidateFusion | None = None,
        expanders: Sequence[EvidenceExpander] = (), ranker: Ranker | None = None,
        composer: EvidenceComposer | None = None, overflow: OverflowExcerpt | None = None,
        planner: QueryPlanner | None = None, max_rounds: int = 1, planner_timeout_seconds: float | None = None,
        composition_use_followups: bool = False, passage_filters: Sequence[PassageFilter] = (), composition_filters: Sequence[PassageFilter] = (),
        composition_policy: CompositionPolicy | None = None, routing: RoutingPolicy | None = None,
        delivery_filters: Sequence[PassageFilter] = (),
        span_selector: SpanSelector | None = None, span_context: SpanContext | None = None,
        span_context_chars: int = 0, candidate_multiplier: int = 4, candidate_limit: int | None = None,
        expansion_weight: float = 0.85, vectors: VectorIndex | None = None,
        embedding: EmbeddingModel | None = None, chunker: Chunker | None = None,
        rerank_eligible_subset: bool = False, delivery_expander: EvidenceExpander | None = None,
        supplement_filters: Sequence[PassageFilter] = (),
        supplement_ranker: Ranker | None = None,
        cited_source_context_chars: int | None = None, cited_source_min_chars: int = 0,
        rank_timeout_seconds: float | None = None, rank_query_attribute: str | None = None,
        live_connection_concurrency: int = 4,
    ) -> None:
        if type(candidate_multiplier) is not int or candidate_multiplier < 1:
            raise ValueError("Candidate multiplier must be positive")
        if candidate_limit is not None and (type(candidate_limit) is not int or candidate_limit < 1):
            raise ValueError("Candidate limit must be positive")
        if not isfinite(expansion_weight) or expansion_weight < 0:
            raise ValueError("Invalid expansion weight")
        if (vectors is None) != (embedding is None):
            raise ValueError("Vector index and embedding model must be configured together")
        if type(rerank_eligible_subset) is not bool:
            raise ValueError("Partial model reranking requires a boolean")
        if rank_timeout_seconds is not None and (
            type(rank_timeout_seconds) not in (int, float)
            or not isfinite(rank_timeout_seconds)
            or rank_timeout_seconds <= 0
        ):
            raise ValueError("Model reranking timeout must be positive and finite")
        if rank_query_attribute is not None and (
            not isinstance(rank_query_attribute, str) or not rank_query_attribute.strip()
        ):
            raise ValueError("Ranking query attribute must be a nonempty string")
        if cited_source_context_chars is not None and (
            type(cited_source_context_chars) is not int or cited_source_context_chars < 0
        ):
            raise ValueError("Cited source context must be a nonnegative integer")
        if type(cited_source_min_chars) is not int or cited_source_min_chars < 0:
            raise ValueError("Cited source minimum length must be a nonnegative integer")
        self.routing = routing
        self.retrievers = tuple(retrievers)
        self.fusion = fusion or ReciprocalRankFusion()
        self.expanders = tuple(expanders)
        self.ranker = ranker or BudgetRanker()
        self.rerank_eligible_subset = rerank_eligible_subset
        self.rank_timeout_seconds = rank_timeout_seconds
        self.rank_query_attribute = rank_query_attribute
        if type(live_connection_concurrency) is not int or live_connection_concurrency < 1:
            raise ValueError("Source connection concurrency must be positive")
        self.live_connection_concurrency = live_connection_concurrency
        if type(max_rounds) is not int or max_rounds < 1 or (max_rounds > 1 and planner is None):
            raise ValueError("Multi-round retrieval requires a planner and a positive round limit")
        if planner_timeout_seconds is not None and (
            type(planner_timeout_seconds) not in (int, float)
            or not isfinite(planner_timeout_seconds)
            or planner_timeout_seconds <= 0
        ):
            raise ValueError("Planner timeout must be positive and finite")
        if type(composition_use_followups) is not bool:
            raise ValueError("Composition follow-ups require a boolean")
        self.composition_use_followups = composition_use_followups
        self.planner = planner
        self.max_rounds = max_rounds
        self.planner_timeout_seconds = planner_timeout_seconds
        self.overflow = overflow
        self.passage_filters = tuple(passage_filters)
        self.composer = composer or BudgetComposer()
        self.composition_filters = tuple(composition_filters)
        self.composition_policy = composition_policy
        self.delivery_filters = tuple(delivery_filters)
        self.delivery_expander = delivery_expander
        self.supplement_filters = tuple(supplement_filters)
        if supplement_ranker is not None and delivery_expander is None:
            raise ValueError("Supplement reranking requires a delivery expander")
        self.supplement_ranker = supplement_ranker
        self.cited_source_context_chars = cited_source_context_chars
        self.cited_source_min_chars = cited_source_min_chars
        self.span_selector = span_selector
        if span_selector is None and (span_context_chars or self.passage_filters):
            self.span_selector = CoverageSpanSelector()
        self.span_context_chars = span_context_chars
        self.span_context = span_context
        self.candidate_multiplier = candidate_multiplier
        self.candidate_limit = candidate_limit
        self.expansion_weight = expansion_weight
        self.vectors = vectors
        self.embedding = embedding
        self.chunker = chunker or WholeTextChunker()

    @property
    def consumer_ids(self) -> tuple[str, ...]:
        return (self.vectors.consumer_id,) if self.vectors else ()

    async def sync_index(self, engine, access, space, *, through_seq=None):
        if self.vectors is not None and self.embedding is not None:
            await engine.index_changes(access, space, self.vectors, self.embedding, self.chunker,
                                       through_seq=through_seq)

    async def recall(self, session):
        session.span_context = self.span_context
        limit = self.candidate_limit or session.request.limit * self.candidate_multiplier
        queries = [session.request.query]
        rounds = []
        timeouts = []

        async def search(slot, retriever, query):
            with session.measure(f"retriever.{slot}.{type(retriever).__name__}"):
                try:
                    return await retriever.search_scoped(session.request.access, query, limit, session.request.allowed_refs)
                except QueryEmbeddingTimeout as error:
                    timeouts.append(error)
                    return ()

        async def retrieve(query, slots, stored):
            with session.measure("stored_retrieval"):
                results = await asyncio.gather(*(search(i, self.retrievers[i], query) for i in slots))
            for i, result in zip(slots, results):
                stored[i] = result

        async def retrieve_live():
            with session.measure("live_retrieval"):
                return await session.search_sources(limit, connection_concurrency=self.live_connection_concurrency)

        async def resolve():
            channels = tuple(channel for _, group in rounds for channel in group)
            if timeouts:
                session.count("vector_query_timed_out", len(timeouts))
                if not any(channels):
                    raise timeouts[0]
            with session.measure("fusion"):
                fused = await self.fusion.fuse_rounds(tuple(rounds))
            session.count("candidates", sum(map(len, channels)))
            session.count("fused", len(fused))
            with session.measure("resolve"):
                evidence = await session.resolve(fused, offered=channels)
            session.count("resolved", len(evidence))
            # 规划与扩展只消费通过使用限制的锚点，不能由被排除的正文触发关联召回。
            with session.measure("eligibility"):
                evidence = await session.eligible(evidence)
            return channels, evidence

        for step in range(self.max_rounds):
            timeouts.clear()
            query = queries[-1]
            # 保留通道槽位，避免按位置赋权的融合插件把另一个通道当作向量通道。
            deferred = {slot for slot, r in enumerate(self.retrievers)
                        if step == 0 and self.routing is not None and self.routing.defer(query, r)}
            stored = [()] * len(self.retrievers)

            # 两路独立读取完成后再融合。补查仍复用首轮的动态来源候选。
            live_task = (
                asyncio.create_task(retrieve_live()) if step == 0 and session.request.source_queries else None
            )
            try:
                await retrieve(query, [i for i in range(len(stored)) if i not in deferred], stored)
                live = await live_task if live_task is not None else ()
            finally:
                if live_task is not None:
                    live_task.cancel()
                    await asyncio.gather(live_task, return_exceptions=True)
            rounds.append((query, session.filter_channels((*stored, *live))))
            channels, evidence = await resolve()
            if deferred and self.routing is not None:
                if self.routing.sufficient(session.request, evidence):
                    session.count("retrievers_skipped", len(deferred))
                else:
                    session.count("retrievers_resumed", len(deferred))
                    await retrieve(query, sorted(deferred), stored)
                    rounds[-1] = (query, session.filter_channels((*stored, *live)))
                    channels, evidence = await resolve()
            if step + 1 == self.max_rounds:
                break
            nodes, edges = session.planning_inputs(evidence)
            graph = EvidenceGraph(nodes, edges, session.matches(nodes))
            with session.measure("planning"):
                deadline = asyncio.timeout(self.planner_timeout_seconds)
                try:
                    async with deadline:
                        followup = await self.planner.next_query(tuple(queries), graph)
                except PlanningUnavailable:
                    session.count("planner_unavailable", 1)
                    break
                except TimeoutError:
                    # 规划未返回时保留上一轮的合规候选，继续正常排序及交付。
                    if not deadline.expired():
                        raise
                    session.count("planner_timed_out", 1)
                    break
            if followup is None:
                break
            if not isinstance(followup, str) or len(followup) > MAX_QUERY_CHARS:
                raise ValueError("Invalid retrieval query")
            followup = followup.strip()
            if not followup or followup.casefold() in {q.strip().casefold() for q in queries}:
                break
            queries.append(followup)
        expanded = len(evidence)
        if self.expanders and evidence:
            with session.measure("expansion"):
                additions = await asyncio.gather(
                    *(e.expand(session.request.access, session.request.query, evidence,
                               allowed_refs=session.request.allowed_refs) for e in self.expanders)
                )
                proposals = tuple(item for group in additions for item in group)
                if proposals:
                    evidence = await session.expand(evidence, proposals, weight=self.expansion_weight)
                    expanded = len(evidence)
            if proposals:
                with session.measure("eligibility"):
                    evidence = await session.eligible(evidence)
        session.count("expanded", expanded)
        session.count("eligible", len(evidence))
        # 同一来源的全文命中也应参与展示选择，避免仅保留无关的向量窗口。
        whole = {c.ref for channel in channels for c in channel if not c.spans}
        session.offer_whole(evidence, whole)
        context_chars = self.span_context_chars
        for policy in self.passage_filters:
            if not evidence:
                break
            with session.measure("passage_filter"):
                evidence, context_chars = await session.refine(evidence, policy, context_chars=context_chars)
            session.count("filtered_refs", len(evidence))
        matches = session.matches(evidence, context_chars=context_chars)
        selected = matches
        selector = self.span_selector
        ranker = self.ranker
        if (self.routing is not None and ranker.uses_model and ranker.include_unranked
                and not self.routing.rerank(evidence)):
            session.count("model_ranker_unneeded", 1)
            ranker = BudgetRanker()
        # 模型重排可以读取相邻项，区间插件也会收到整批候选。不能只检查打分的头部。
        model_spans = selector is not None and selector.uses_model and bool(matches)
        model_subset = None
        if model_spans or ranker.uses_model:
            model_refs = frozenset(item.ref for item in evidence if session.model_eligible(item))
            protected = len(evidence) - len(model_refs)
            if protected:
                if ranker.uses_model:
                    if ranker.include_unranked and self.rerank_eligible_subset and model_refs:
                        model_subset = model_refs
                        session.count("model_ranker_protected", protected)
                    else:
                        session.count("model_ranker_skipped", 1)
                        if not ranker.include_unranked:
                            return ()
                        ranker = BudgetRanker()
                if model_spans:
                    session.count("model_selector_skipped", 1)
                    selector = CoverageSpanSelector()
        if selector and matches:
            with session.measure("span_selection"):
                selected = await selector.select(
                    session.request.query, evidence, matches, session.request.budget, session.request.limit,
                    cost=session.request.cost,
                )
        excerpts = {}
        overflow = self.overflow
        if overflow is None and self.routing is not None and evidence and not matches:
            overflow = self.routing.excerpt(session.request, evidence)
        if overflow is not None:
            for item in evidence:
                if item.ref not in matches and isinstance(item.ref, SourceRef):
                    windows = overflow.locate(session.request, item)
                    if windows:
                        excerpts[item.ref] = windows
            if excerpts:
                session.count("overflow_excerpts", len(excerpts))
        with session.measure("projection"):
            evidence = session.project(evidence, selected, context_chars=context_chars, excerpts=excerpts)
        # 排序阶段保留后备候选，格式开销由 composer 统一计入。
        query = session.request.query
        if self.rank_query_attribute is not None and session.request.attributes is not None:
            rank_query = session.request.attributes.get(self.rank_query_attribute)
            if rank_query is not None:
                query = rank_query
                if evidence:
                    session.count("rank_query_from_attribute", 1)
        selected_plan: CompositionPlan | None = None
        if self.composition_policy is not None and evidence and ranker.uses_model and ranker.include_unranked:
            early_plan = self.composition_policy.before_source_rerank(session.request, evidence)
            # 混合来源会跳过模型片段筛选，此时保留合规子集已经获准的模型整篇重排。
            if early_plan is not None and (
                model_subset is None or not any(passage_filter.uses_model for passage_filter in early_plan.filters)
            ):
                selected_plan = early_plan
                session.count("model_ranker_skipped_for_composition", 1)
                ranker, model_subset = BudgetRanker(), None
        access = session.request.access
        rank_budget = sum(len(item.text) for item in evidence)
        timeout = self.rank_timeout_seconds if ranker.uses_model else None
        with session.measure("ranking"):
            deadline = asyncio.timeout(timeout)
            try:
                async with deadline:
                    if model_subset is None:
                        ranked = await ranker.rank_scoped(access, query, evidence, rank_budget)
                    else:
                        ranked = await rerank_eligible(ranker, access, query, evidence, model_subset)
            except TimeoutError:
                # 只处理本阶段超时，且仅在策略允许交付初排时回退。
                if not deadline.expired() or not ranker.include_unranked:
                    raise
                session.count("model_ranker_timed_out", 1)
                ranked = await BudgetRanker().rank(query, evidence, rank_budget)
        if excerpts:
            # 稳定分组，避免新增窗口抢走本来可以完整交付的来源。
            ranked = sorted(ranked, key=lambda item: item.ref in excerpts)
        session.count("projected_chars", rank_budget)
        session.count("ranked", len(ranked))
        if self.composition_policy is not None and ranked:
            if selected_plan is None:
                with session.measure("composition_policy"):
                    selected_plan = await self.composition_policy.choose(session.request, tuple(ranked))
            session.count("composition_policy_override", int(selected_plan is not None))
        composer = self.composer if selected_plan is None else selected_plan.composer
        composition_filters = self.composition_filters if selected_plan is None else selected_plan.filters
        if composition_filters:
            composition_query = None
            if self.composition_use_followups and len(queries) > 1:
                # 补查产生的新词可以定位同一候选的其他原文，预算仍按原请求核算。
                composition_query = "\n".join(queries)
                session.count("composition_followup_queries", len(queries) - 1)
            with session.measure("composition_filter"):
                ranked = await session.refine_for_composition(ranked, composition_filters, query=composition_query)
        with session.measure("composition"):
            composed = await composer.compose(session.composition_request(ranked), ranked)
        session.count("composed", len(composed))
        if self.delivery_filters:
            with session.measure("delivery_filter"):
                composed = await session.refine_delivery(composed, self.delivery_filters)
        if self.delivery_expander is not None:
            with session.measure("supplement"):
                composed = await session.supplement(
                    composed, self.delivery_expander,
                    self.passage_filters + composition_filters + self.delivery_filters + self.supplement_filters,
                    ranker=self.supplement_ranker, rank_timeout=self.rank_timeout_seconds,
                )
        session.cited_source_context_chars = self.cited_source_context_chars
        session.cited_source_min_chars = self.cited_source_min_chars
        return composed


class IndexProcessor(SpaceProcessor):
    """将召回插件的索引同步暴露给同一个具名任务调度入口。"""

    event_names = ("source.observed", "source.revised", "source.withdrawn",
                   "memory.published", "memory.withdrawn")

    def __init__(self, recall: RecallPipeline) -> None:
        if len(recall.consumer_ids) != 1:
            raise ValueError("Index processor requires one configured index consumer")
        self.recall = recall

    def consumer_id(self, name: str) -> str:
        return self.recall.consumer_ids[0]

    async def run(self, engine, access, space, name):
        await self.recall.sync_index(engine, access, space)
        return ()


@dataclass(frozen=True, slots=True)
class RecallPipelineConfig:
    """配置召回规模、扩展、原文区间上下文及模型重排。"""

    candidate_multiplier: int = 4
    candidate_limit: int | None = None
    span_context_chars: int = 0
    expansion_weight: float = 0.85
    max_rounds: int = 1
    planner_timeout_seconds: float | None = None
    composition_use_followups: bool = False
    rerank_eligible_subset: bool = False
    cited_source_context_chars: int | None = None
    cited_source_min_chars: int = 0
    rank_timeout_seconds: float | None = None
    rank_query_attribute: str | None = None
    live_connection_concurrency: int = 4
