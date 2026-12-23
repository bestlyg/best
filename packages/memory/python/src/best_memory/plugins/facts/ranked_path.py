"""在主计划缺少路径时，对宿主提出的完整事实路径做有界重排。"""

from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import islice
from math import isfinite
from sys import maxsize

from ...models import Candidate, Ref, SourceRef, TextSpan
from ...ports import PairScorer
from ...recall_session import RecallRequest, RecallSession
from ...text import contains_term, text_selector_span
from .contracts import FactEvidence, path_assertions
from .planning import MAX_QUERY_CHARS, FactQuestion, FactQuestionConfig
from .reader import FactPathLimitExceeded, FactReader


class FactPathProposalProvider(ABC):
    """从当前请求和宿主管理的索引提出路径。只提供主体及有向谓词。"""

    @abstractmethod
    async def propose(self, request: RecallRequest) -> Sequence[FactQuestion]:
        """按优先级提供提案，实际路径由 SDK 在本次请求范围内核验。"""


@dataclass(frozen=True, slots=True)
class RankedFactPathFallbackConfig:
    """限制在线读取规模和单条完整路径的评分输入。"""

    max_proposals: int = 32
    max_paths_per_proposal: int = 16
    max_candidates: int = 32
    max_scoring_chars: int = 2048
    supplement_max_tail_items: int | None = None
    score_ambiguous_abstention: bool = False

    def __post_init__(self) -> None:
        if any(type(limit) is not int or limit < 1 for limit in (
            self.max_proposals, self.max_paths_per_proposal, self.max_candidates, self.max_scoring_chars,
        )):
            raise ValueError("Fact path fallback limits must be positive integers")
        tail = self.supplement_max_tail_items
        if tail is not None and (type(tail) is not int or tail < 0):
            raise ValueError("Fact path supplement tail limit must be a nonnegative integer")
        if type(self.score_ambiguous_abstention) is not bool:
            raise ValueError("Fact path ambiguous abstention flag must be a boolean")


@dataclass(frozen=True, slots=True)
class RankedFactPath:
    """记录获准的路径版本和对应计划，供提交前重新解析。"""

    plan: FactQuestion
    refs: tuple[Ref, ...]


class RankedFactPathFallback:
    """在共享期限内重排可见路径，最后仍由原会话暂存整组事实。"""

    def __init__(
        self, config: RankedFactPathFallbackConfig, proposals: FactPathProposalProvider, scorer: PairScorer,
    ) -> None:
        self.config = config
        self.proposals = proposals
        self.scorer = scorer

    async def select(
        self, session: RecallSession, reader: FactReader, vocabulary: FactQuestionConfig,
    ) -> RankedFactPath | None:
        """仅用已核验证据评分，返回完整断言组的确切版本。"""
        request = session.request
        if (not request.query.strip() or len(request.query) > MAX_QUERY_CHARS
                or request.allowed_refs is not None and not request.allowed_refs):
            return None
        routes: dict[tuple[Ref, ...], tuple[FactQuestion | None, tuple[FactEvidence, ...]]] = {}
        offered = await self.proposals.propose(request)
        for plan in dict.fromkeys(islice(offered, self.config.max_proposals)):
            if (not contains_term(request.query, plan.subject)
                    or not 0 < len(plan.hops) <= min(vocabulary.max_hops, request.limit)
                    or any(hop.predicate not in vocabulary.predicates for hop in plan.hops)):
                continue
            paths = await self._read(session, reader, plan)
            candidate: FactQuestion | None = plan
            if self._ambiguous(paths):
                session.count("fact_path_ranked_fallback_ambiguous", 1)
                if not self.config.score_ambiguous_abstention:
                    continue
                # 保留所有可见结论。若这一组最贴题，回退普通召回，避免转而交付较弱的路径。
                facts = {hit.ref: hit for path in paths for hit in path}
                paths = (tuple(facts.values()),)
                candidate = None
            for path in paths:
                refs = tuple(hit.ref for hit in path)
                if len(set(refs)) != len(refs) or not all(map(session.model_eligible, path)):
                    continue
                if candidate is None:
                    routes[refs] = (None, path)
                elif sum(request.cost(hit, index) for index, hit in enumerate(path)) <= request.budget:
                    routes.setdefault(refs, (candidate, path))
                if len(routes) == self.config.max_candidates:
                    break
            if len(routes) == self.config.max_candidates:
                break
        if not routes:
            return None

        # 多处引文支持同一事实时保留完整依据。缺一处则评分使用已授权的事实正文。
        quotes: dict[Ref, tuple[tuple[SourceRef, TextSpan], ...]] = {}
        for hit in (hit for _, path in routes.values() for hit in path):
            if hit.ref in quotes:
                continue
            offered = tuple((selector.source, span) for selector in hit.source_selectors
                            if session.permits(selector.source) and (span := text_selector_span(selector.locator)))
            if len(offered) == len(hit.source_selectors) and {ref for ref, _ in offered} == set(hit.sources):
                quotes[hit.ref] = offered
        staged = RecallSession(
            session.engine, request.access, request.query, maxsize, maxsize, request.allowed_refs,
            request.at, request.historical, trace=session.trace, attributes=request.attributes,
        )
        refs = dict.fromkeys(ref for path in routes for ref in path)
        refs.update(dict.fromkeys(source for excerpts in quotes.values() for source, _ in excerpts))
        candidates = await staged.resolve(tuple(Candidate(ref, 0.0, "fact_path_scoring") for ref in refs))
        approved = {hit.ref: hit for hit in await staged.finalize(await staged.eligible(candidates))
                    if staged.model_eligible(hit)}

        texts: dict[tuple[Ref, ...], str] = {}
        for path in routes:
            if any(ref not in approved for ref in path):
                continue
            parts = []
            for ref in path:
                text = approved[ref].text
                excerpts = quotes.get(ref, ())
                if excerpts and all(source in approved and span.end_char <= len(approved[source].text)
                                    for source, span in excerpts):
                    original = "\n".join(approved[source].text[span.start_char:span.end_char]
                                         for source, span in excerpts)
                    text = original if len(excerpts) == 1 else f"{text}\n{original}"
                parts.append(text)
            document = "\n".join(parts)
            if len(document) <= self.config.max_scoring_chars:
                texts[path] = document
        if not texts:
            return None
        abstentions = {path for path in texts if routes[path][0] is None}
        if abstentions:
            session.count("fact_path_ranked_fallback_abstention_candidates", len(abstentions))
            if len(abstentions) == len(texts):
                return None
        with session.measure("fact_path.ranked_fallback.score"):
            scores = await self.scorer.score(request.query, tuple(texts.values()))
        if len(scores) != len(texts) or any(not isfinite(score) for score in scores):
            raise ValueError("Invalid fact path scores")
        session.count("fact_path_ranked_fallback_scored", len(scores))
        selected = max(zip(texts, scores, strict=True), key=lambda row: (row[1], row[0] in abstentions))[0]
        plan = routes[selected][0]
        if plan is None:
            session.count("fact_path_ranked_fallback_abstained", 1)
            return None
        selected_evidence = tuple(approved[ref] for ref in selected)
        if len(await staged.finalize(selected_evidence)) != len(selected):
            return None
        return RankedFactPath(plan, selected)

    async def is_current(self, session: RecallSession, reader: FactReader, path: RankedFactPath) -> bool:
        """新发布的勘误可能使仍可回读的旧版本失去适用性。"""
        current = await self._read(session, reader, path.plan)
        return not self._ambiguous(current) and any(tuple(hit.ref for hit in branch) == path.refs for branch in current)

    @staticmethod
    def _ambiguous(paths: tuple[tuple[FactEvidence, ...], ...]) -> bool:
        if len(paths) < 2:
            return False
        assertions = path_assertions(paths[0])
        return any(path_assertions(path) != assertions for path in paths[1:])

    async def _read(
        self, session: RecallSession, reader: FactReader, plan: FactQuestion,
    ) -> tuple[tuple[FactEvidence, ...], ...]:
        request = session.request
        try:
            paths = await reader.paths(
                session.engine, request.access, plan.subject, plan.hops,
                valid_at=request.at, allowed_refs=request.allowed_refs, query=request.query,
                context=request.attributes or {}, max_paths=self.config.max_paths_per_proposal,
            )
        except FactPathLimitExceeded:
            return ()
        return paths
