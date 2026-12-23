"""为文档级词法命中选择原文区间，避免分块边界丢失关键依据。"""

from abc import ABC, abstractmethod
from bisect import bisect_left, bisect_right
from collections import Counter
from collections.abc import Mapping
from heapq import heapify, heappop, heappush
from math import fsum, sqrt
from operator import itemgetter

from ...models import TextSpan
from ...text import is_term_boundary, source_passage_spans, term_positions


class LexicalLocator(ABC):
    """接收单个已入选来源及本次查询词权重，返回按优先级排列的原文区间。"""

    @abstractmethod
    def locate(self, text: str, weights: Mapping[str, float], *, width: int, overlap: int,
               limit: int) -> tuple[TextSpan, ...]:
        """字符坐标基于未经转换的正文，窗口不得超过 width，最多返回 limit 个。"""


class TermWindowLocator(LexicalLocator):
    """以命中词为中心，优先覆盖多种低频查询词，减少重复区间。"""

    def locate(self, text: str, weights: Mapping[str, float], *, width: int, overlap: int,
               limit: int) -> tuple[TextSpan, ...]:
        windows, _ = self._windows(text, weights, width, overlap, limit)
        return tuple(windows)

    @staticmethod
    def _windows(text: str, weights: Mapping[str, float], width: int, overlap: int,
                 limit: int) -> tuple[list[TextSpan], list[tuple[str, int, int]]]:
        """返回按优先级选中的窗口和按原文顺序排列的命中，供边界策略复用同一次分词。"""
        hits = list(term_positions(text, vocabulary=weights))
        counts = Counter(token for token, _, _ in hits)
        importance = {t: weights[t] / sqrt(n) for t, n in counts.items()}
        centers = set()
        starts = set()
        for _, first, last in hits:
            if last - first <= width:
                centers.add(max(0, min((first + last - width) // 2, len(text) - width)))
                # 任一窗口可左移到最后一个完整命中的右端贴边，或抵达文首。
                # 原有命中都还在，正权重下所得分数不会降低。仅考察词中心会漏掉远端的词。
                starts.add(max(0, last - width))

        # 窗口沿原文单向移动。一个词在同一窗口反复出现时只贡献一次。
        # 仅在某个词首次进入或最后一次离开时重算。不能用浮点加减累计，否则同分会受滑动路径影响。
        frequency = dict.fromkeys(importance, 0)
        active: dict[str, float] = {}
        scores: list[tuple[float, bool, int]] = []
        score = 0.0
        left = right = 0
        for start in sorted(centers | starts):
            changed = False
            while right < len(hits) and hits[right][2] <= start + width:
                token = hits[right][0]
                if not frequency[token]:
                    active[token] = importance[token]
                    changed = True
                frequency[token] += 1
                right += 1
            while left < right and hits[left][1] < start:
                token = hits[left][0]
                frequency[token] -= 1
                if not frequency[token]:
                    del active[token]
                    changed = True
                left += 1
            if changed:
                score = fsum(active.values())
            # 同分优先居中，再取最早的原文起点。单窗只需找最大值。
            scores.append((-score, start not in centers, start))

        if limit == 1 and scores:
            start = min(scores)[2]
            return [TextSpan(start, min(start + width, len(text)))], hits

        heapify(scores)
        chosen: list[TextSpan] = []
        distance = width - overlap
        while scores and len(chosen) < limit:
            _, _, start = heappop(scores)
            if any(abs(start - s.start_char) < distance for s in chosen):
                continue
            chosen.append(TextSpan(start, min(start + width, len(text))))
            # 后续窗口左移时还可能先碰到已选窗口的重叠上限。把新出现的可行左端点
            # 放回同一排序，避免命中词的居中和贴边位置都被挡住时漏掉整段证据。
            boundary = start + distance
            if (len(chosen) == limit or boundary + width > len(text)
                    or boundary in starts or boundary in centers):
                continue
            first = bisect_left(hits, boundary, key=itemgetter(1))
            last = bisect_right(hits, boundary + width, key=itemgetter(2))
            if first < last:
                weight = fsum(importance[t] for t in {hit[0] for hit in hits[first:last]})
                heappush(scores, (-weight, True, boundary))
        return chosen, hits


class WordWindowLocator(TermWindowLocator):
    """保留命中及窗口宽度，在允许的移动范围内选择最近的两端完整词界。"""

    def locate(self, text: str, weights: Mapping[str, float], *, width: int, overlap: int,
               limit: int) -> tuple[TextSpan, ...]:
        spans, hits = self._windows(text, weights, width, overlap, limit)
        for i in range(len(spans)):
            spans[i] = self._word_boundary(text, spans, i, hits, width, overlap)
        return tuple(spans)

    @staticmethod
    def _word_boundary(text, spans, index, hits, width, overlap):
        span = spans[index]
        start, end = span.start_char, span.end_char
        if is_term_boundary(text, start) and is_term_boundary(text, end):
            return span
        # 固定首尾的完整命中即可保留窗内查询词。邻窗有可能已经缩为整句，按实际边界约束移动。
        first = bisect_left(hits, start, key=itemgetter(1))
        last = bisect_right(hits, end, key=itemgetter(2)) - 1
        lower = max(0, hits[last][2] - width)
        upper = min(len(text) - width, hits[first][1])
        for other_index, other in enumerate(spans):
            if other_index == index:
                continue
            if other.end_char - other.start_char <= overlap:
                continue
            if other.start_char <= start:
                lower = max(lower, other.end_char - overlap)
            else:
                upper = min(upper, other.start_char + overlap - width)
        offsets = (pos for d in range(1, max(start - lower, upper - start) + 1)
                   for pos in (start - d, start + d) if lower <= pos <= upper)
        for pos in offsets:
            if is_term_boundary(text, pos) and is_term_boundary(text, pos + width):
                return TextSpan(pos, pos + width)
        return span


class SentenceWindowLocator(WordWindowLocator):
    """尽量交付包含原词法命中的完整原句，沿用原排序与字符上限。"""

    def locate(self, text: str, weights: Mapping[str, float], *, width: int, overlap: int,
               limit: int) -> tuple[TextSpan, ...]:
        spans, hits = self._windows(text, weights, width, overlap, limit)
        if not spans:
            return ()
        passages = tuple(source_passage_spans(text))
        remaining = []
        for index, span in enumerate(spans):
            first = bisect_left(hits, span.start_char, key=itemgetter(1))
            last = bisect_right(hits, span.end_char, key=itemgetter(2)) - 1
            # 两端命中之间的原句连续保留。放不下时按词界处理，仍保留原有完整命中。
            left = bisect_right(passages, hits[first][1], key=lambda passage: passage.end_char)
            right = bisect_left(passages, hits[last][2], key=lambda passage: passage.end_char)
            start, end = passages[left].start_char, passages[right].end_char
            if end - start <= width and all(
                min(end, other.end_char) - max(start, other.start_char) <= overlap
                and (start, end) != (other.start_char, other.end_char)
                for j, other in enumerate(spans) if j != index
            ):
                spans[index] = TextSpan(start, end)
            else:
                remaining.append(index)
        # 先保留所有可直接交付的原句，修整词界时再把这些窗口作为边界。
        for index in remaining:
            spans[index] = self._word_boundary(text, spans, index, hits, width, overlap)
        return tuple(spans)
