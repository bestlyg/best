"""合并不同召回通道的候选排名和证据区间。"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, replace
from collections.abc import Sequence
from ...models import Candidate, Ref, TextSpan
from ...ports import CandidateFusion


class ReciprocalRankFusion(CandidateFusion):
    """对各通道内同一引用的首次排名计算倒数排名分数，再跨通道累加。"""

    def __init__(self, k: int = 60, *, merge_channel_spans: bool = False):
        if k < 1:
            raise ValueError("Fusion constant must be positive")
        self.k = k
        self.merge_channel_spans = merge_channel_spans

    async def fuse(self, query, channels):
        scores: dict[Ref, float] = {}
        span_channels: dict[Ref, list[tuple[int, tuple[TextSpan, ...]]]] = {}
        for channel in channels:
            seen = set()
            for rank, candidate in enumerate(channel, 1):
                if candidate.ref in seen:
                    continue
                seen.add(candidate.ref)
                scores[candidate.ref] = scores.get(candidate.ref, 0) + 1 / (self.k + rank)
                if candidate.spans:
                    span_channels.setdefault(candidate.ref, []).append((rank, candidate.spans))
        fused = []
        for ref, score in scores.items():
            ranked_spans = sorted(span_channels.get(ref, ()), key=lambda value: value[0])
            spans = ranked_spans[0][1] if ranked_spans else ()
            if self.merge_channel_spans and ranked_spans:
                # 各通道先贡献首个命中，再按区间次序纳入其他命中。
                spans = tuple(dict.fromkeys(
                    hits[index] for index in range(max(len(hits) for _, hits in ranked_spans))
                    for _, hits in ranked_spans if index < len(hits)
                ))
            fused.append(Candidate(ref, score, "rrf", spans))
        return tuple(fused)


class BestRankFusion(ReciprocalRankFusion):
    """优先保留单通道的靠前命中，最佳名次相同才比较各通道的倒数排名之和。"""

    async def fuse(self, query: str, channels: Sequence[Sequence[Candidate]]) -> tuple[Candidate, ...]:
        best: dict[Ref, int] = {}
        for channel in channels:
            for rank, hit in enumerate(channel, 1):
                best[hit.ref] = min(rank, best.get(hit.ref, rank))
        # 沿用 RRF 的版本去重和区间选择。完全同分时保持按通道首次出现的次序。
        merged = await super().fuse(query, channels)
        ordered = sorted(merged, key=lambda hit: (best[hit.ref], -hit.score))
        return tuple(replace(hit, score=1 / (self.k + i), channel="best_rank")
                     for i, hit in enumerate(ordered, 1))


class InterleavedRankFusion(ReciprocalRankFusion):
    """每轮独立融合通道，再从原问题起交替取尚未出现的版本引用。"""

    async def fuse_rounds(self, rounds):
        if len(rounds) == 1:
            return await self.fuse(*rounds[0])
        ranked = []
        for query, channels in rounds:
            items = await self.fuse(query, channels)
            ranked.append(sorted(items, key=lambda item: -item.score))

        # 同一版本只占一个位置，但各轮在原文不同位置找到的依据仍可共同交付。
        merged = {c.ref: c for c in await self.fuse(rounds[0][0], ranked)}
        queues = deque(iter(group) for group in ranked)
        output = []
        while queues:
            queue = queues.popleft()
            for item in queue:
                if item.ref in merged:
                    candidate = merged.pop(item.ref)
                    output.append(replace(candidate, score=1 / (self.k + len(output) + 1), channel="interleave"))
                    queues.append(queue)
                    break
        return tuple(output)


@dataclass(frozen=True, slots=True)
class RRFFusionConfig:
    """声明源引用的倒数排名常数及是否合用不同通道的匹配区间。"""

    k: int = 60
    merge_channel_spans: bool = False
