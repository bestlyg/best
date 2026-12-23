"""为普通召回装配具有限时与降级能力的事实路径。"""

import asyncio
from abc import ABC, abstractmethod
from collections import OrderedDict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from hashlib import sha256
from itertools import islice
import json
from math import isfinite
from time import monotonic

from ...models import Evidence, Ref
from ...ports import RecallStrategy
from ...recall_session import RecallRequest, RecallSession
from ...text import contains_term
from ..retrieval.planning import PlanningUnavailable
from .contracts import FactEvidence, FactHop, path_assertions
from .planning import FactAnchorProvider, FactQuestion, FactQuestionPlanner
from .ranked_path import RankedFactPath, RankedFactPathFallback
from .reader import FactPathLimitExceeded, FactReader


@dataclass(frozen=True, slots=True)
class FactPathRecallConfig:
    """为规划和独立路径查询分配在线等待上限。"""

    timeout_seconds: float = 2.0
    max_anchor_hops: int = 16
    prefer_verified_anchors: bool = False
    fallback_plan_ttl_seconds: float = 0.0
    max_continuation_hops: int = 16
    include_source_quotes: bool = False

    def __post_init__(self) -> None:
        if (type(self.timeout_seconds) not in (int, float) or not isfinite(self.timeout_seconds)
                or self.timeout_seconds <= 0):
            raise ValueError("Fact path timeout must be positive and finite")
        if type(self.max_anchor_hops) is not int or self.max_anchor_hops < 1:
            raise ValueError("Fact anchor hop limit must be positive")
        if type(self.max_continuation_hops) is not int or self.max_continuation_hops < 1:
            raise ValueError("Fact continuation hop limit must be positive")
        if type(self.prefer_verified_anchors) is not bool:
            raise ValueError("Verified anchor preference must be a boolean")
        if (type(self.fallback_plan_ttl_seconds) not in (int, float)
                or not isfinite(self.fallback_plan_ttl_seconds) or self.fallback_plan_ttl_seconds < 0):
            raise ValueError("Fallback plan TTL must be nonnegative and finite")


class FactContinuationProvider(ABC):
    """为当前路径末端提出下一跳方向。宿主可按索引排序，核心重读所有证据。"""

    @abstractmethod
    async def next_hops(self, request: RecallRequest, endpoint: str) -> Sequence[FactHop]:
        """按优先级返回有向谓词，宿主应以本次请求的读空间查询索引。"""


@dataclass(frozen=True, slots=True)
class _PathMatch:
    """保留已走通的计划，便于用原有方向和条件继续读取。"""

    plan: FactQuestion
    paths: tuple[tuple[FactEvidence, ...], ...]
    conflicting: bool = False


class FactPathRecall(RecallStrategy):
    """只在唯一完整的当前事实路径可用时采用它，否则交给现有召回。"""

    def __init__(
        self, config: FactPathRecallConfig, planner: FactQuestionPlanner, reader: FactReader, delegate: RecallStrategy,
        anchors: FactAnchorProvider | None = None,
        continuation: FactContinuationProvider | None = None,
        fallback: RankedFactPathFallback | None = None,
    ) -> None:
        if config.prefer_verified_anchors and anchors is None:
            raise ValueError("Verified anchor preference requires an anchor provider")
        self.config = config
        self.planner = planner
        self.reader = reader
        self.delegate = delegate
        self.anchors = anchors
        self.continuation = continuation
        self.fallback = fallback
        self._fallback_plans: OrderedDict[tuple, tuple[float, FactQuestion]] = OrderedDict()

    @property
    def consumer_ids(self) -> tuple[str, ...]:
        return self.delegate.consumer_ids

    async def sync_index(self, engine, access, space, *, through_seq=None) -> None:
        await self.delegate.sync_index(engine, access, space, through_seq=through_seq)

    async def recall(self, session: RecallSession):
        request = session.request
        if request.historical or request.source_queries:
            return await self.delegate.recall(session)

        deadline = asyncio.timeout(self.config.timeout_seconds)
        try:
            with session.measure("fact_path"):
                async with deadline:
                    match = await self._paths(session)
        except PlanningUnavailable:
            session.count("fact_path_unavailable", 1)
            return await self.delegate.recall(session)
        except TimeoutError:
            if not deadline.expired():
                raise
            session.count("fact_path_timed_out", 1)
            return await self.delegate.recall(session)
        except FactPathLimitExceeded:
            session.count("fact_path_limit", 1)
            return await self.delegate.recall(session)

        paths = match.paths if match is not None and not match.conflicting else ()
        if len(paths) > 1:
            assertions = path_assertions(paths[0])
            if any(path_assertions(path) != assertions for path in paths[1:]):
                paths = ()
            else:
                session.count("fact_path_equivalent", len(paths) - 1)

        for path in paths:
            refs = tuple(hit.ref for hit in path)
            if (len(refs) <= request.limit and len(set(refs)) == len(refs)
                    and sum(request.cost(hit, i) for i, hit in enumerate(path)) <= request.budget):
                assert match is not None
                plan = match.plan
                if self.continuation is not None and len(refs) < request.limit:
                    # 续查与追加证据的暂存都只能使用原路径预算中剩下的在线时间。
                    remaining = asyncio.timeout_at(deadline.when())
                    try:
                        with session.measure("fact_path.continuation"):
                            async with remaining:
                                extra = await self._continuation_refs(session, plan, path, refs)
                                if extra and (resolved := await session.prepare_ordered(
                                    (*refs, *extra.values()), include_source_quotes=self.config.include_source_quotes,
                                    verify_publication=lambda: self._verify_path(
                                        session, plan, refs, deadline.when(), extra,
                                    ),
                                )):
                                    session.count("fact_path_continuation_selected", len(extra))
                                    session.count("fact_path_selected", 1)
                                    return resolved
                    except TimeoutError:
                        if not remaining.expired():
                            raise
                        session.count("fact_path_continuation_timed_out", 1)
                # 暂存失败时保留普通召回。暂存成功也要在真正交付前检查独立写入的更正。
                preparation = asyncio.timeout_at(deadline.when())
                try:
                    async with preparation:
                        resolved = await session.prepare_ordered(
                            refs, include_source_quotes=self.config.include_source_quotes,
                            verify_publication=lambda: self._verify_path(session, plan, refs, deadline.when()),
                        )
                except TimeoutError:
                    if not preparation.expired():
                        raise
                    session.count("fact_path_timed_out", 1)
                    break
                if resolved:
                    session.count("fact_path_selected", 1)
                    return resolved
                break
        if match is None and self.fallback is not None:
            return await self._ranked_fallback(session, self.fallback, deadline.when())
        session.count("fact_path_delegated", 1)
        return await self.delegate.recall(session)

    async def _ranked_fallback(
        self, session: RecallSession, fallback: RankedFactPathFallback, deadline: float | None,
    ) -> tuple[Evidence, ...]:
        selected = None
        max_tail = fallback.config.supplement_max_tail_items
        try:
            with session.measure("fact_path.ranked_fallback"):
                async with asyncio.timeout_at(deadline):
                    selected = await fallback.select(session, self.reader, self.planner.config)
                    if (selected is not None and max_tail is None
                            and await fallback.is_current(session, self.reader, selected)):
                        if result := await session.prepare_ordered(
                            selected.refs, include_source_quotes=self.config.include_source_quotes,
                            verify_publication=lambda: self._verify_ranked_path(session, fallback, selected, deadline),
                        ):
                            session.count("fact_path_ranked_fallback_selected", 1)
                            return result
        except (ConnectionError, TimeoutError):
            session.count("fact_path_ranked_fallback_unavailable", 1)
        session.count("fact_path_delegated", 1)
        normal = await self.delegate.recall(session)
        if selected is not None and max_tail is not None and normal:
            try:
                await session.prepare_ordered_supplement(
                    selected.refs, max_tail_items=max_tail, deadline=deadline,
                    include_source_quotes=self.config.include_source_quotes,
                    verify_publication=lambda: self._verify_ranked_path(session, fallback, selected, deadline),
                )
            except (ConnectionError, TimeoutError):
                session.count("ordered_supplement_unavailable", 1)
        return tuple(normal)

    async def _verify_path(
        self, session: RecallSession, plan: FactQuestion, refs: tuple[Ref, ...], deadline: float | None,
        extensions: Mapping[FactQuestion, Ref] | None = None,
    ) -> bool:
        """在原期限内重查同一业务时点，物理版本可读不能证明断言仍适用。"""
        try:
            async with asyncio.timeout_at(deadline):
                paths = await self._read(session, plan)
                selected = next((path for path in paths if tuple(hit.ref for hit in path) == refs), None)
                if selected is None or any(path_assertions(path) != path_assertions(selected) for path in paths):
                    return False
                for extended, ref in (extensions or {}).items():
                    tails = await self._continuation_tails(session, extended, refs)
                    if not any(hit.ref == ref for hit in tails):
                        return False
                return True
        except (FactPathLimitExceeded, ConnectionError, TimeoutError):
            return False

    async def _verify_ranked_path(
        self, session: RecallSession, fallback: RankedFactPathFallback, path: RankedFactPath, deadline: float | None,
    ) -> bool:
        """直接交付和尾部补充共用选配策略自身的路径上限与冲突规则。"""
        try:
            async with asyncio.timeout_at(deadline):
                return await fallback.is_current(session, self.reader, path)
        except (ConnectionError, TimeoutError):
            return False

    async def _continuation_refs(
        self, session: RecallSession, plan: FactQuestion, path: tuple[FactEvidence, ...], refs: tuple[Ref, ...],
    ) -> dict[FactQuestion, Ref]:
        assert self.continuation is not None
        endpoint = path[-1].subject if plan.hops[-1].reverse else path[-1].value
        if not isinstance(endpoint, str) or not endpoint or not all(session.model_eligible(hit) for hit in path):
            return {}
        request = session.request
        budget = request.budget - sum(request.cost(hit, i) for i, hit in enumerate(path))
        if budget <= 0:
            return {}
        proposed = await self.continuation.next_hops(request, endpoint)
        steps = dict.fromkeys(islice(proposed, self.config.max_continuation_hops))
        extra: dict[FactQuestion, Ref] = {}
        seen = set(refs)
        for step in steps:
            extended = FactQuestion(plan.subject, (*plan.hops, step))
            tails = await self._continuation_tails(session, extended, refs)
            available = [hit for hit in tails if hit.ref not in seen]
            if not available:
                continue
            position = len(refs) + len(extra)
            selected = min(available, key=lambda hit: request.cost(hit, position))
            cost = request.cost(selected, position)
            if cost <= budget:
                extra[extended] = selected.ref
                budget -= cost
                seen.add(selected.ref)
                if position + 1 == request.limit or budget <= 0:
                    break
        return extra

    async def _continuation_tails(
        self, session: RecallSession, extended: FactQuestion, prefix: tuple[Ref, ...],
    ) -> tuple[FactEvidence, ...]:
        """仅接受相同前缀导出的同一端点。每个扩展方向单独核验。"""
        try:
            branches = await self._read(session, extended)
        except FactPathLimitExceeded:
            return ()
        tails = tuple(branch[-1] for branch in branches if tuple(hit.ref for hit in branch[:-1]) == prefix
                      and branch[-1].ref not in prefix)
        if not tails or not all(map(session.model_eligible, tails)):
            return ()
        reverse = extended.hops[-1].reverse
        values = {json.dumps(hit.subject if reverse else hit.value, sort_keys=True) for hit in tails}
        return tails if len(values) == 1 else ()

    async def _paths(self, session: RecallSession) -> _PathMatch | None:
        if self.config.prefer_verified_anchors:
            paths = await self._anchored_paths(session, phase="anchor_plan")
            if paths:
                return paths
        paths = await self._planned_paths(session, phase="plan")
        if not paths and self.anchors is not None and not self.config.prefer_verified_anchors:
            return await self._anchored_paths(session, phase="replan")
        return paths

    async def _anchored_paths(
        self, session: RecallSession, *, phase: str,
    ) -> _PathMatch | None:
        request = session.request
        assert self.anchors is not None
        # 宿主索引只提供候选。交给模型前重新检查当前版本、范围及所有依赖的模型使用策略。
        with session.measure("fact_path.anchors"):
            proposed = await self.anchors.first_hops(request)
            contextual = dict(proposed.contextual_subjects)
            pairs = ((subject, hop) for subject, hops in proposed.hops.items()
                     if subject.strip() and (subject in contextual or contains_term(request.query, subject))
                     for hop in dict.fromkeys(hops) if hop.predicate in self.planner.config.predicates)
            checked_pairs = tuple(islice(pairs, self.config.max_anchor_hops))
            available: dict[str, list[FactHop]] = {}
            for subject, hop in checked_pairs:
                try:
                    evidence = await self._read(session, FactQuestion(subject, (hop,)))
                except FactPathLimitExceeded:
                    continue
                if any(session.model_eligible(path[0]) for path in evidence):
                    available.setdefault(subject, []).append(hop)
        if not available:
            return None
        session.count("fact_path_replanned" if phase == "replan" else "fact_path_anchor_planned", 1)
        return await self._planned_paths(session, phase=phase, first_hops=available, contextual=contextual)

    async def _planned_paths(
        self, session: RecallSession, *, phase: str,
        first_hops: Mapping[str, Sequence[FactHop]] | None = None,
        contextual: Mapping[str, str] | None = None,
    ) -> _PathMatch | None:
        request = session.request
        ttl = self.config.fallback_plan_ttl_seconds
        key = None
        if ttl:
            # 只缓存计划。请求正文用摘要标识，宿主主体说明及已核验的首跳也必须一致。
            key = (sha256(request.query.encode()).digest(), request.access, request.allowed_refs,
                   frozenset((request.attributes or {}).items()),
                   frozenset((subject, frozenset(hops)) for subject, hops in (first_hops or {}).items()),
                   frozenset((contextual or {}).items()))
        try:
            with session.measure(f"fact_path.{phase}"):
                if first_hops is None:
                    plans = await self.planner.plans(request.query)
                else:
                    plans = await self.planner.plans(request.query, first_hops=first_hops, contextual_subjects=contextual)
        except PlanningUnavailable:
            cached = self._fallback_plans.get(key) if key is not None else None
            if cached is not None and cached[0] > monotonic():
                paths = await self._read(session, cached[1])
                if paths:
                    session.count("fact_path_plan_reused", 1)
                    return _PathMatch(cached[1], paths)
            raise

        match = None
        if len(plans) > 1:
            session.count("fact_path_proposed_plans", len(plans))
        for plan in plans:
            paths = await self._read(session, plan)
            if not paths:
                continue
            if match is None:
                match = _PathMatch(plan, paths)
                continue
            # 可走通的备选并不代表它们能支持同一结论，不按模型给定的顺位覆盖真实分歧。
            assertions = path_assertions(match.paths[0])
            if any(path_assertions(path) != assertions for path in paths):
                if key is not None:
                    self._fallback_plans.pop(key, None)
                session.count("fact_path_conflicting_plans", 1)
                return _PathMatch(match.plan, match.paths, conflicting=True)
        if key is not None:
            self._fallback_plans.pop(key, None)
            if match is not None:
                assertions = path_assertions(match.paths[0])
                if all(path_assertions(path) == assertions for path in match.paths[1:]):
                    self._fallback_plans[key] = monotonic() + ttl, match.plan
                    if len(self._fallback_plans) > 128:
                        self._fallback_plans.popitem(last=False)
        return match

    async def _read(self, session: RecallSession, plan: FactQuestion | None) -> tuple[tuple[FactEvidence, ...], ...]:
        if plan is None:
            return ()
        request = session.request
        with session.measure("fact_path.read"):
            return await self.reader.paths(
                session.engine, request.access, plan.subject, plan.hops, query=request.query,
                valid_at=request.at, allowed_refs=request.allowed_refs, context=request.attributes or {},
            )
