"""从原文命中区间选择可交付的完整证据。"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from collections.abc import Callable, Mapping, Sequence
from itertools import islice
from math import isfinite
import re
from ...text import merge_text_spans, project_spans, terms
from ...models import Evidence, Ref, TextSpan
from ...ports import PairScorer, SpanContext, SpanSelector
from .ranking import select_with_budget, unique_evidence


class SentenceSpanContext(SpanContext):
    """引文之外的文字到最近的句界或换行结束，保持原引文完整。"""

    # 数字后的点号也可能是列表序号；保留作引文的上下文。
    boundaries = re.compile(r"[\r\n]+|[。！？]+|[!?]+(?=\s|$)|(?<!\d)\.(?=\s|$)")

    def narrow(self, window: str, anchor: TextSpan) -> TextSpan:
        start, end = 0, len(window)
        for boundary in self.boundaries.finditer(window):
            if boundary.end() <= anchor.start_char:
                start = boundary.end()
            elif boundary.end() == anchor.end_char or boundary.start() >= anchor.end_char:
                end = boundary.end()
                break
        return TextSpan(start, end)


@dataclass(frozen=True, slots=True)
class SpanCoverageConfig:
    """可选地把追加窗口的预算留给首轮未覆盖的查询词。"""

    require_new_terms: bool = False

    def __post_init__(self):
        if type(self.require_new_terms) is not bool:
            raise ValueError("require_new_terms must be boolean")


class AllSpansSelector(SpanSelector):
    """将每个来源的已核验区间作为一组保留，由组装器一次核算整个组。"""

    async def select(self, query, candidates, matches, budget, limit, *, cost):
        return matches


class CoverageSpanSelector(SpanSelector):
    """先按相关性保留各个来源的最高分区间，再按轮次分配剩余字符预算。"""

    def __init__(self, config: SpanCoverageConfig = SpanCoverageConfig()):
        self.config = config

    async def select(
        self,
        query: str,
        candidates: Sequence[Evidence],
        matches: Mapping[Ref, tuple[TextSpan, ...]],
        budget: int,
        limit: int,
        *, cost: Callable[[Evidence, int], int],
    ) -> Mapping[Ref, tuple[TextSpan, ...]]:
        chosen = {ref: spans[:1] for ref, spans in matches.items()}
        remaining = budget
        retained: list[Evidence] = []
        costs: dict[Ref, int] = {}
        for item in sorted(candidates, key=lambda row: row.score, reverse=True):
            if len(retained) == limit:
                break
            if item.ref in matches:
                # 首选区间连同引用信息放不下时，尝试同一版本的其他真实命中，禁止截断造出新区间。
                for span in matches[item.ref]:
                    size = cost(project_spans(item, (span,)), len(retained))
                    if size <= remaining:
                        chosen[item.ref] = (span,)
                        break
                else:
                    continue
            else:
                size = cost(item, len(retained))
                if size > remaining:
                    continue
            retained.append(item)
            costs[item.ref] = size
            remaining -= size
        rounds = max((len(matches.get(item.ref, ())) for item in retained), default=0)
        if rounds < 2:
            return chosen
        missing = None
        if self.config.require_new_terms:
            missing = set(terms(query))
            # 只计入首轮实际放下的全文或区间，避免候选中未交付的文字抑制后续命中。
            for item in retained:
                first = chosen[item.ref][0] if item.ref in chosen else None
                missing.difference_update(terms(item.text, span=first))

        # 合并可能改变分隔符和引用格式，须按同一位置的投影总成本计算增量。
        for index in range(1, rounds):
            for position, item in enumerate(retained):
                ref = item.ref
                if ref not in matches or index >= len(matches[ref]):
                    continue
                span = matches[ref][index]
                if span in chosen[ref]:
                    continue
                updated = (*chosen[ref], span)
                size = cost(project_spans(item, updated), position)
                extra = size - costs[ref]
                if extra > remaining:
                    continue
                if missing is not None:
                    if not missing:
                        return chosen
                    # 相邻窗口可能补全跨切点的词。不能把分隔后或截断的半个词算作新命中。
                    gained = missing.intersection(
                        token for part in merge_text_spans(updated) for token in terms(item.text, span=part)
                    )
                    if not gained:
                        continue
                    missing -= gained
                chosen[ref] = updated
                costs[ref] = size
                remaining -= extra
        return chosen


class WholeFirstSpanSelector(CoverageSpanSelector):
    """按原相关度逐项尝试已获准的全文，放不下再沿用该版本的命中窗口。"""

    async def select(
        self,
        query: str,
        candidates: Sequence[Evidence],
        matches: Mapping[Ref, tuple[TextSpan, ...]],
        budget: int,
        limit: int,
        *, cost: Callable[[Evidence, int], int],
    ) -> Mapping[Ref, tuple[TextSpan, ...]]:
        ordered = dict(matches)
        for item in candidates:
            spans = matches.get(item.ref, ())
            if len(spans) < 2:
                continue
            # 只能在会话已核验的备选中移动全文。候选带有完整正文不代表通道允许扩大原文范围。
            whole = TextSpan(0, len(item.text))
            if whole in spans:
                ordered[item.ref] = (whole, *(span for span in spans if span != whole))
        return await super().select(query, candidates, ordered, budget, limit, cost=cost)


class CompactSpanSelector(WholeFirstSpanSelector):
    """保留全文优先方案的完整引用，只在完整引用和总条数都增加时改用整条来源。"""

    async def select(
        self,
        query: str,
        candidates: Sequence[Evidence],
        matches: Mapping[Ref, tuple[TextSpan, ...]],
        budget: int,
        limit: int,
        *, cost: Callable[[Evidence, int], int],
    ) -> Mapping[Ref, tuple[TextSpan, ...]]:
        original = await super().select(query, candidates, matches, budget, limit, cost=cost)
        alternative = dict(original)
        for row in candidates:
            if row.ref in matches:
                whole = TextSpan(0, len(row.text))
                # 仅替换明确提供全文备选的引用。其余命中保持原来的区间和优先级。
                if whole in matches[row.ref]:
                    alternative[row.ref] = (whole,)
        if alternative == original:
            return original

        ranked = sorted(candidates, key=lambda row: row.score, reverse=True)

        def delivery(plan: Mapping[Ref, tuple[TextSpan, ...]]) -> tuple[int, set[Ref]]:
            # 按默认排序与预算组装试算，去重、合并区间和位置费用都可能改变可交付集合。
            rows = [project_spans(row, plan[row.ref]) if row.ref in plan else row for row in ranked]
            chosen = select_with_budget(unique_evidence(rows), budget, limit=limit, cost=cost)
            return len(chosen), {row.ref for row in chosen if not row.spans}

        size, retained = delivery(original)
        count, complete = delivery(alternative)
        return alternative if count > size and complete > retained else original


class AnchorSpanSelector(CoverageSpanSelector):
    """优先保留低频查询词在不同位置的命中，其余预算沿用来源覆盖策略。"""

    async def select(
        self,
        query: str,
        candidates: Sequence[Evidence],
        matches: Mapping[Ref, tuple[TextSpan, ...]],
        budget: int,
        limit: int,
        *, cost: Callable[[Evidence, int], int],
    ) -> Mapping[Ref, tuple[TextSpan, ...]]:
        tokens = set(terms(query))
        counts: Counter[str] = Counter()
        # 只统计本轮可交付范围，重叠的通道、上下文与全文备选不能重复贡献词频。
        for item in candidates:
            for span in merge_text_spans(matches.get(item.ref, ())):
                counts.update(t for t in terms(item.text, span=span) if t in tokens)
        if not counts:
            return await super().select(query, candidates, matches, budget, limit, cost=cost)

        minimum = min(counts.values())
        anchors = {t for t, n in counts.items() if n == minimum}
        ranked = dict(matches)
        for item in candidates:
            spans = matches.get(item.ref, ())
            if len(spans) < 2:
                continue
            # 同一对象的多次陈述可能相互修订。保留所有窗口，未命中时沿用通道优先级。
            hits = {
                s: sum(t in anchors for t in terms(item.text, span=s))
                for s in spans
            }
            ranked[item.ref] = tuple(sorted(spans, key=hits.__getitem__, reverse=True))
        return await super().select(query, candidates, ranked, budget, limit, cost=cost)


class CrossEncoderSpanSelector(CoverageSpanSelector):
    """在原文投影前对每份证据的匹配区间进行相关性重排。"""

    uses_model = True

    def __init__(self, scorer: PairScorer, *, max_pairs: int = 160) -> None:
        if type(max_pairs) is not int or max_pairs < 1:
            raise ValueError("Maximum span scoring pairs must be positive")
        super().__init__()
        self.scorer = scorer
        self.max_pairs = max_pairs

    async def select(
        self,
        query: str,
        candidates: Sequence[Evidence],
        matches: Mapping[Ref, tuple[TextSpan, ...]],
        budget: int,
        limit: int,
        *, cost: Callable[[Evidence, int], int],
    ) -> Mapping[Ref, tuple[TextSpan, ...]]:
        ordered = sorted(candidates, key=lambda item: item.score, reverse=True)
        # 只有同一来源的多个区间才有比较意义。先为各来源分配一对，再轮流补充。
        groups = []
        windows: list[tuple[Evidence, TextSpan]] = []
        for item in ordered:
            spans = tuple(dict.fromkeys(
                span for span in matches.get(item.ref, ()) if span.end_char - span.start_char <= budget
            ))
            if len(spans) < 2:
                continue
            if len(windows) + 2 > self.max_pairs:
                break
            windows.extend((item, span) for span in spans[:2])
            groups.append((item, spans))
        windows.extend(islice((
            (item, spans[i]) for i in range(2, max((len(s) for _, s in groups), default=0))
            for item, spans in groups if i < len(spans)
        ), self.max_pairs - len(windows)))
        if not windows:
            return await super().select(query, candidates, matches, budget, limit, cost=cost)
        scores = await self.scorer.score(query, [item.text[span.start_char:span.end_char] for item, span in windows])
        if len(scores) != len(windows) or any(not isfinite(score) for score in scores):
            raise ValueError("Invalid span pair scores")
        weights = {(item.ref, span): score for (item, span), score in zip(windows, scores, strict=True)}
        # 仅改变同一来源的区间优先级，来源之间继续使用召回排序。
        ranked = {
            ref: tuple(sorted(spans, key=lambda span: weights.get((ref, span), float("-inf")), reverse=True))
            for ref, spans in matches.items()
        }
        return await super().select(query, candidates, ranked, budget, limit, cost=cost)


@dataclass(frozen=True, slots=True)
class CrossEncoderSpanConfig:
    """限制单次请求中交叉编码器评分的查询和区间对数。"""

    max_pairs: int = 160
