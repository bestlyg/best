"""全文、向量、结构化断言和来源顺序检索通道。"""

from __future__ import annotations

import asyncio
from collections import Counter
from dataclasses import dataclass, replace
from collections.abc import Mapping, Sequence
from math import isfinite, log1p
from types import MappingProxyType
from .localization import LexicalLocator
from .passages import PassageFeatures
from ...recall_session import measure_retrieval
from ...text import terms
from ...models import ReadScope, Candidate, Layer, Ref, SourceRef, TextChunk, TextSpan
from ...ports import (
    CandidateFusion,
    MemoryFileStore,
    EmbeddingModel,
    ClaimQueryPlanner,
    Retriever,
    SemanticStore,
    VectorIndex,
)
from .chunking import PassageMeter, QueryEmbeddingConfig, SlidingTextChunker
from .fusion import ReciprocalRankFusion


class LexicalRetriever(Retriever):
    """本地 BM25 词法检索，可按语义层和原始来源范围控制候选。"""

    def __init__(self, store: SemanticStore, *, layers: Sequence[Layer | str] | None = None,
                 include_sources: bool = True, span_chars: int | None = None, span_overlap: int = 0,
                 max_spans_per_ref: int = 1, scoring_unit: str = "document",
                 files: MemoryFileStore | None = None, locator: LexicalLocator | None = None,
                 memory_title_only: bool = False, include_speaker: bool = False,
                 features: PassageFeatures | None = None) -> None:
        self.files = files
        if type(include_sources) is not bool:
            raise ValueError("include_sources must be a boolean")
        if type(memory_title_only) is not bool:
            raise ValueError("memory_title_only must be a boolean")
        self.memory_title_only = memory_title_only
        if type(include_speaker) is not bool or (include_speaker and scoring_unit != "document"):
            raise ValueError("Speaker indexing requires a boolean option and document scoring")
        self.include_speaker = include_speaker
        if features is not None and scoring_unit != "document":
            raise ValueError("Supplementary lexical features require document scoring")
        self.features = features
        if type(max_spans_per_ref) is not int or max_spans_per_ref < 1:
            raise ValueError("Maximum lexical spans must be positive")
        if scoring_unit not in ("document", "passage"):
            raise ValueError("Invalid lexical scoring unit")
        if scoring_unit == "passage" and span_chars is None:
            raise ValueError("Passage scoring requires span_chars")
        if locator is not None and (scoring_unit != "document" or span_chars is None):
            raise ValueError("Lexical locator requires document scoring and span_chars")
        self.locator = locator
        self.scoring_unit = scoring_unit
        self.store = store
        self.layers = frozenset(layers) if layers is not None else None
        self.include_sources = include_sources
        self.span_chunker = (SlidingTextChunker(max_chars=span_chars, overlap=span_overlap)
                             if span_chars is not None else None)
        self.max_spans_per_ref = max_spans_per_ref

    async def search(self, access: ReadScope, query: str, limit: int) -> Sequence[Candidate]:
        return await self.search_scoped(access, query, limit, None)

    async def search_scoped(
        self, access: ReadScope, query: str, limit: int, allowed: frozenset[Ref] | None,
    ) -> Sequence[Candidate]:
        if allowed is not None and not allowed:
            return ()
        docs: list[tuple[Ref, Counter[str], int, TextSpan | None]] = []
        source_texts: dict[Ref, str] = {}
        tokens = sorted(set(terms(query)))
        extra = self.features.extract(query).difference(tokens) if self.features else set()
        refs = await self.store.candidates(access, allowed_refs=allowed)
        indexed: Mapping[SourceRef, str] = {}
        if (self.include_sources and self.span_chunker is None
                and not self.include_speaker and self.features is None):
            indexed = await self.store.indexed_source_terms(
                access, tuple(ref for ref in refs if isinstance(ref, SourceRef)),
            )

        def document_counts(fields: tuple[str, ...], words: list[str]) -> Counter[str]:
            # 特征只按文档是否命中计一次，不改变原词频、文长或定位器的词表。字段之间不能造出短语。
            counts = Counter(words)
            if extra and self.features:
                found: set[str] = set()
                for field in fields:
                    found.update(extra.intersection(self.features.extract(field)))
                counts.update("\0" + key for key in found)
            return counts

        for ref in refs:
            speaker = ""
            fields: tuple[str, ...]
            if isinstance(ref, SourceRef):
                if not self.include_sources:
                    continue
                if ref in indexed:
                    words = indexed[ref].split()
                    docs.append((ref, Counter(words), len(words), None))
                    continue
                row = await self.store.source(ref)
                text = row.text if row and not row.withdrawn else None
                if not text:
                    continue
                fields = (text,)
                if self.include_speaker and row is not None:
                    speaker = row.speaker
            else:
                record = await self.store.record(ref)
                if not record or record.withdrawn or (self.layers is not None and record.layer not in self.layers):
                    continue
                if self.memory_title_only:
                    # 可把历史请求作为匹配键。此处不加载外部正文，交付仍由引擎按版本回读。
                    words = terms(record.title)
                    docs.append((ref, document_counts((record.title,), words), len(words), None))
                    continue
                body = record.content
                if body is None:
                    if self.files is None or not record.file_key or not record.content_hash:
                        raise ValueError("Lexical retrieval requires the configured body store")
                    body = await self.files.read(record.file_key, record.content_hash)
                fields = (record.title, body, record.subject, *(str(c.value) for c in record.claims))
                text = " ".join(fields)
            if self.span_chunker is not None and isinstance(ref, SourceRef):
                if self.scoring_unit == "passage":
                    for part in self.span_chunker.split(text):
                        span = TextSpan(part.start_char, part.end_char)
                        words = terms(text, span=span)
                        docs.append((ref, Counter(words), len(words), span))
                    continue
                source_texts[ref] = text
            # 记忆的检索文本含标题和结构化字段，不能把合成文本的偏移当作正文区间。
            words = terms(text)
            counts = document_counts(fields, words)
            # 发言人只贡献词频。姓名长度与正文无关，未命中姓名时应保持普通 BM25 的分数和排序。
            if speaker:
                counts.update(terms(speaker))
            docs.append((ref, counts, len(words), None))
        scoring_tokens = tokens + ["\0" + key for key in sorted(extra)]
        result = []
        n = len(docs)
        avg = sum(size for _, _, size, _ in docs) / max(n, 1) or 1
        df = {t: sum(t in c for _, c, _, _ in docs) for t in scoring_tokens}
        idf = {t: log1p((n - count + 0.5) / (count + 0.5)) for t, count in df.items()}
        for ref, counts, size, passage in docs:
            score = sum(
                idf[t]
                * counts[t]
                * 2.2
                / (counts[t] + 1.2 * (0.25 + 0.75 * size / avg))
                for t in scoring_tokens
                if t in counts
            )
            if score > 0:
                result.append(Candidate(ref, score, "lexical", (passage,) if passage is not None else ()))
        result.sort(key=lambda c: c.score, reverse=True)
        if self.scoring_unit == "passage":
            # 按最佳片段给来源排序。先合并同版本的命中，再消耗来源名额。
            grouped: dict[Ref, Candidate] = {}
            for hit in result:
                best = grouped.get(hit.ref)
                if best is None:
                    if len(grouped) < limit:
                        grouped[hit.ref] = hit
                elif len(best.spans) < self.max_spans_per_ref:
                    grouped[hit.ref] = replace(best, spans=best.spans + hit.spans)
            return list(grouped.values())
        ranked = result[:limit]
        if self.span_chunker is None:
            return ranked
        idf = {t: idf[t] for t in tokens}
        localized = []
        for candidate in ranked:
            matches = []
            # 文档排名仍使用 BM25。原文区间按罕见查询词的覆盖量排名，避免重复出现的词占满预算。
            text = source_texts.get(candidate.ref, "")
            if self.locator is not None and text:
                windows = self.locator.locate(text, MappingProxyType(idf), width=self.span_chunker.max_chars,
                                              overlap=self.span_chunker.overlap, limit=self.max_spans_per_ref)
                if not isinstance(windows, tuple) or len(windows) > self.max_spans_per_ref or any(
                    not isinstance(s, TextSpan) or s.end_char > len(text)
                    or s.end_char - s.start_char > self.span_chunker.max_chars for s in windows
                ):
                    raise ValueError("Invalid lexical locator windows")
                localized.append(replace(candidate, spans=windows))
                continue
            for part in self.span_chunker.split(text):
                span = TextSpan(part.start_char, part.end_char)
                present = set(terms(text, span=span))
                weight = sum(idf[token] for token in tokens if token in present)
                if weight > 0:
                    matches.append((weight, span))
            matches.sort(key=lambda match: match[0], reverse=True)
            spans = tuple(span for _, span in matches[:self.max_spans_per_ref])
            localized.append(replace(candidate, spans=spans))
        return localized


class QueryEmbeddingTimeout(TimeoutError):
    """在线查询编码耗尽宿主配置的等待时间。"""


class VectorRetriever(Retriever):
    """用分块向量检索当前授权空间，按配置返回命中区间或完整来源引用。"""

    def __init__(
        self, index: VectorIndex, model: EmbeddingModel, *, project_matches: bool = True,
        query_timeout_seconds: float | None = None,
    ) -> None:
        if type(project_matches) is not bool:
            raise ValueError("project_matches must be a boolean")
        if query_timeout_seconds is not None and (
            type(query_timeout_seconds) not in (int, float)
            or not isfinite(query_timeout_seconds) or query_timeout_seconds <= 0
        ):
            raise ValueError("Query embedding timeout must be positive and finite")
        self.index = index
        self.model = model
        self.project_matches = project_matches
        self.query_timeout_seconds = query_timeout_seconds

    async def search(self, access: ReadScope, query: str, limit: int) -> Sequence[Candidate]:
        return await self.search_scoped(access, query, limit, None)

    async def search_scoped(
        self, access: ReadScope, query: str, limit: int, allowed: frozenset[Ref] | None,
    ) -> Sequence[Candidate]:
        if limit < 1 or allowed == frozenset() or not access.read_spaces:
            return ()
        with measure_retrieval("vector.probe"):
            if not await self.index.has_chunks(access):
                return ()
        deadline = asyncio.timeout(self.query_timeout_seconds)
        try:
            async with deadline:
                with measure_retrieval("vector.embedding"):
                    vector = await self.model.embed_query(query)
        except TimeoutError as error:
            if not deadline.expired():
                raise
            raise QueryEmbeddingTimeout("Query embedding exceeded its deadline") from error
        with measure_retrieval("vector.search"):
            candidates = await self.index.search(access, vector, limit, allowed=allowed)
        if self.project_matches:
            return candidates
        # 分块仅参与来源排序，由核心回读、校验及预算控制完整来源。
        return tuple(replace(candidate, spans=()) for candidate in candidates)


class MeasuredQueryRetriever(Retriever):
    """按宿主计量分段查询同一通道，再融合各段的候选和出处区间。"""

    def __init__(
        self, config: QueryEmbeddingConfig, retriever: Retriever, meter: PassageMeter,
        fusion: CandidateFusion | None = None,
    ) -> None:
        self.config = config
        self.retriever = retriever
        self.meter = meter
        self.fusion = fusion or ReciprocalRankFusion(merge_channel_spans=True)

    async def search(self, access: ReadScope, query: str, limit: int) -> Sequence[Candidate]:
        return await self.search_scoped(access, query, limit, None)

    async def search_scoped(
        self, access: ReadScope, query: str, limit: int, allowed: frozenset[Ref] | None,
    ) -> Sequence[Candidate]:
        if limit < 1 or allowed == frozenset():
            return ()
        # 先核对所有段是否可编码，再向下游发起第一次检索。逐段透传同一权限和版本集合。
        parts = await asyncio.to_thread(
            self.meter.fit, (TextChunk(0, len(query), query),), max_parts=self.config.max_parts,
        )
        if len(parts) == 1:
            return await self.retriever.search_scoped(access, query, limit, allowed)
        rounds = []
        for part in parts:
            candidates = await self.retriever.search_scoped(access, part.text, limit, allowed)
            rounds.append((part.text, (candidates,)))
        fused = await self.fusion.fuse_rounds(tuple(rounds))
        return sorted(fused, key=lambda candidate: candidate.score, reverse=True)[:limit]


class SQLiteFTSRetriever(Retriever):
    """SQLite 事务内维护的全文索引。"""

    def __init__(self, store) -> None:
        self.store = store

    async def search(self, access: ReadScope, query: str, limit: int) -> Sequence[Candidate]:
        return await self.store.search_text(access, query, limit)


class IndexedSourceRetriever(Retriever):
    """从已建立全文索引的来源补充完整对话，供预算较大的场景与其他通道组合。"""

    def __init__(self, store) -> None:
        self.store = store

    async def search(self, access: ReadScope, query: str, limit: int) -> Sequence[Candidate]:
        return await self.store.indexed_sources(access, limit)


class SemanticClaimRetriever(Retriever):
    """结构化查询规划器由宿主注入，SQL 仅执行类型化条件。"""

    def __init__(self, store: SemanticStore, planner: ClaimQueryPlanner) -> None:
        self.store = store
        self.planner = planner

    async def search(self, access, query, limit):
        refs = []
        for condition in await self.planner.plan(access, query):
            refs.extend(await self.store.search_claims(access, condition, limit))
        return [Candidate(ref, 1.0, "claim") for ref in tuple(dict.fromkeys(refs))[:limit]]


@dataclass(frozen=True, slots=True)
class LexicalSearchConfig:
    """指定 BM25 可召回的记忆层及是否包括直接来源。"""

    layers: tuple[str, ...] | None = None
    include_sources: bool = True
    memory_title_only: bool = False
    span_chars: int | None = None
    span_overlap: int = 0
    max_spans_per_ref: int = 1
    scoring_unit: str = "document"


@dataclass(frozen=True, slots=True)
class VectorSearchConfig:
    """设置向量检索的交付粒度和在线编码等待上限。"""

    project_matches: bool = True
    query_timeout_seconds: float | None = None
