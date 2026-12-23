"""按实际编码器的输入上限切分正文或查询，分别计量两种前缀。"""

import asyncio
from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass, replace
from math import hypot, isfinite

from ...models import Evidence, TextChunk
from ...ports import Chunker, EmbeddingModel


class PassageMeter(ABC):
    """宿主在本地按对应编码入口的前缀、分词和特殊 token 规则检查单段输入。"""

    @abstractmethod
    def fits(self, text: str) -> bool:
        """输入可完整编码时返回 True。不能只统计截断后保留的 token。"""

    def fit(self, chunks: Sequence[TextChunk], *, max_parts: int | None = None) -> tuple[TextChunk, ...]:
        """在字符边界二分后重新计量两侧，避免假设拼接后的 token 数可加。"""
        pending = list(reversed(chunks))
        accepted: list[TextChunk] = []
        while pending:
            if max_parts is not None and len(pending) + len(accepted) > max_parts:
                raise ValueError("Embedding input exceeds the configured part limit")
            part = pending.pop()
            fits = self.fits(part.embedding_text)
            if type(fits) is not bool:
                raise TypeError("Passage meter must return a boolean")
            if fits:
                accepted.append(part)
                continue
            mid = len(part.text) // 2
            if not mid:
                raise ValueError("Cannot encode one character with its embedding context")
            cut = part.start_char + mid
            pending.append(replace(part, start_char=cut, text=part.text[mid:]))
            pending.append(replace(part, end_char=cut, text=part.text[:mid]))
        return tuple(accepted)


class MeasuredChunker(Chunker):
    """保留内层分块的顺序、原文坐标和上下文，只拆分会被编码器截断的块。"""

    def __init__(self, delegate: Chunker, meter: PassageMeter):
        self.delegate = delegate
        self.meter = meter

    async def chunks(self, evidence: Evidence) -> Sequence[TextChunk]:
        parts = await self.delegate.chunks(evidence)
        return await asyncio.to_thread(self.meter.fit, parts)


@dataclass(frozen=True, slots=True)
class QueryEmbeddingConfig:
    """限制每次查询的编码次数，超限时在首次模型调用前拒绝。"""

    max_parts: int = 32

    def __post_init__(self) -> None:
        if type(self.max_parts) is not int or self.max_parts < 1:
            raise ValueError("Query part limit must be positive")


class MeasuredQueryEmbedding(EmbeddingModel):
    """正文索引不变，超长查询分段调用原查询编码器，按原文长度合成一个检索向量。"""

    def __init__(self, config: QueryEmbeddingConfig, embedding: EmbeddingModel, meter: PassageMeter):
        self.config = config
        self.embedding = embedding
        self.meter = meter

    async def embed(self, texts: Sequence[str]) -> Sequence[Sequence[float]]:
        return await self.embedding.embed(texts)

    async def embed_query(self, text: str) -> Sequence[float]:
        parts = await asyncio.to_thread(
            self.meter.fit, (TextChunk(0, len(text), text),), max_parts=self.config.max_parts,
        )
        if len(parts) == 1:
            return await self.embedding.embed_query(text)
        # 二分后的窗口长短可能不同。先取单位方向，避免模型模长成为额外权重。
        total: list[float] = []
        for part in parts:
            vector = await self.embedding.embed_query(part.text)
            norm = hypot(*vector)
            if not len(vector) or not isfinite(norm):
                raise ValueError("Expected a finite, nonempty query vector")
            if not total:
                total = [0.0] * len(vector)
            if len(vector) != len(total):
                raise ValueError("Query embedding dimension mismatch")
            if norm:
                for i, value in enumerate(vector):
                    total[i] += value / norm * len(part.text)
        # 延续索引对零向量的定义，方向完全抵消时各候选的余弦相似度都为零。
        scale = hypot(*total) or 1.0
        return tuple(value / scale for value in total)


class WholeTextChunker(Chunker):
    """将非空正文作为一个分块，保留完整字符范围。"""

    async def chunks(self, evidence: Evidence):
        return (TextChunk(0, len(evidence.text), evidence.text),) if evidence.text else ()


class SlidingTextChunker(Chunker):
    """按固定字符预算和重叠区间切分长正文，保证首尾及中间内容均可建立索引。"""

    def __init__(self, *, max_chars: int = 1000, overlap: int = 200) -> None:
        if type(max_chars) is not int or type(overlap) is not int or not 0 <= overlap < max_chars:
            raise ValueError("Invalid chunk size or overlap")
        self.max_chars = max_chars
        self.overlap = overlap

    def window_starts(self, text: str) -> range:
        """计算完整分块的起点，首个覆盖全文末尾的窗口就是最后一个窗口。"""
        stride = self.max_chars - self.overlap
        stop = max(0, len(text) - self.max_chars) + stride if text else 0
        return range(0, stop, stride)

    def split(self, text: str) -> Sequence[TextChunk]:
        """按原文字符偏移分块，可用于向量编码和词法区间定位。"""
        chunks = []
        for start in self.window_starts(text):
            end = min(start + self.max_chars, len(text))
            chunks.append(TextChunk(start, end, text[start:end]))
        return chunks

    async def chunks(self, evidence: Evidence) -> Sequence[TextChunk]:
        return self.split(evidence.text)


class ContextualChunker(Chunker):
    """在既有分块上添加证据的角色、主题、标题与时间，供向量模型区分语境。"""

    def __init__(self, chunker: Chunker) -> None:
        self.chunker = chunker

    async def chunks(self, evidence: Evidence) -> Sequence[TextChunk]:
        context = "\n".join(
            value
            for value in (
                f"Title: {evidence.title}" if evidence.layer else "",
                f"Speaker: {evidence.speaker}",
                f"Subject: {evidence.subject}" if evidence.subject != evidence.speaker else "",
                f"Time: {evidence.occurred_at.isoformat()}" if evidence.occurred_at else "",
            )
            if value
        )
        return tuple(
            replace(
                part, embedding_context="\n".join(filter(None, (context, part.embedding_context)))
            )
            for part in await self.chunker.chunks(evidence)
        )


@dataclass(frozen=True, slots=True)
class SlidingChunkConfig:
    """控制字符分块长度及重叠，确保长正文可以完整建立向量索引。"""

    max_chars: int = 1000
    overlap: int = 200
