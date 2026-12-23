"""以相同嵌入空间度量请求与原文的相关性。"""

from collections.abc import Sequence
from dataclasses import dataclass
from math import isfinite, sqrt

from ...models import Candidate, Ref, TextSpan
from ...ports import CandidateFusion, EmbeddingModel, PairScorer


class RelativeScoreFusion(CandidateFusion):
    """按通道内的相对分差融合，要求各通道均以更高的原始分数表示更相关。"""

    async def fuse(self, query: str, channels: Sequence[Sequence[Candidate]]) -> tuple[Candidate, ...]:
        scores: dict[Ref, float] = {}
        spans: dict[Ref, tuple[TextSpan, ...]] = {}
        span_rank: dict[Ref, int] = {}
        for channel in channels:
            if not channel:
                continue
            # 同一版本在通道内只投一票。多个分块命中不能改变归一化的下界。
            best: dict[Ref, float] = {}
            for rank, hit in enumerate(channel):
                if not isfinite(hit.score):
                    raise ValueError("Expected finite retrieval scores")
                best[hit.ref] = max(best.get(hit.ref, hit.score), hit.score)
                # 与默认 RRF 一样优先保留通道中名次靠前的原文命中，不扩大区间。
                if hit.spans and (hit.ref not in span_rank or rank < span_rank[hit.ref]):
                    span_rank[hit.ref] = rank
                    spans[hit.ref] = hit.spans
            low, high = min(best.values()), max(best.values())
            width = high - low
            if not isfinite(width):
                raise ValueError("Retrieval score range exceeds floating point limits")
            for ref, value in best.items():
                # 单条或全同分的通道只提供命中信号，不能凭原顺序制造分差。
                weight = (value - low) / width if width else 1.0
                scores[ref] = scores.get(ref, 0.0) + weight
        return tuple(Candidate(ref, score, "relative", spans.get(ref, ())) for ref, score in scores.items())


class CosineSimilarity:
    """一次查询共用查询向量的模长，零向量与所有候选的相似度为零。"""

    def __init__(self, query: Sequence[float]):
        self.query = query
        self.norm = sqrt(sum(v * v for v in query))
        if not len(query) or not isfinite(self.norm):
            raise ValueError("Expected a finite, nonempty query vector")

    def __call__(self, vector: Sequence[float]) -> float:
        if len(vector) != len(self.query):
            raise ValueError("Vector dimension mismatch")
        denom = self.norm * sqrt(sum(v * v for v in vector))
        if not isfinite(denom):
            raise ValueError("Invalid embedding magnitude")
        return sum(a * b for a, b in zip(vector, self.query, strict=True)) / denom if denom else 0.0


@dataclass(frozen=True, slots=True)
class EmbeddingScoreConfig:
    """限制一次向宿主嵌入服务提交的不同正文条数。"""

    batch_size: int = 128

    def __post_init__(self):
        if type(self.batch_size) is not int or self.batch_size < 1:
            raise ValueError("Embedding batch size must be positive")


class EmbeddingPairScorer(PairScorer):
    """用查询和正文各自的编码入口打分。去重和评分结果仅在本次调用内复用。"""

    def __init__(self, config: EmbeddingScoreConfig, embedding: EmbeddingModel):
        self.config = config
        self.embedding = embedding

    async def score(self, query: str, texts: Sequence[str]) -> Sequence[float]:
        if not texts:
            return ()
        similarity = CosineSimilarity(await self.embedding.embed_query(query))
        # 固定分批顺序，避免上游检索的排列干扰批内量化和填充。
        unique = sorted(set(texts), key=lambda text: (len(text), text))
        scores = {}
        size = self.config.batch_size
        for start in range(0, len(unique), size):
            batch = unique[start:start + size]
            vectors = await self.embedding.embed(batch)
            for text, vector in zip(batch, vectors, strict=True):
                scores[text] = similarity(vector)
        return tuple(scores[text] for text in texts)
