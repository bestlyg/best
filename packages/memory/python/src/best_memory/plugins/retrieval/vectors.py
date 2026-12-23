"""本地向量索引及其逐版本分块配置。"""

from __future__ import annotations

from dataclasses import dataclass
from collections.abc import Iterable, Sequence
from functools import partial
from itertools import islice
import json
import sqlite3
from struct import Struct
from uuid import uuid4

try:
    import numpy as np
except ModuleNotFoundError as error:
    if error.name != "numpy":
        raise
    np = None

from .scoring import CosineSimilarity
from ...models import ReadScope, Candidate, Ref, TextSpan, VectorChunk
from ...ports import VectorIndex
from ...storage.sqlite import _decoded, _encoded


def _rank_chunks(chunks: Iterable[tuple[Ref | str, int, int, Sequence[float]]], embedding: Sequence[float], limit: int,
                 max_chunks_per_ref: int) -> Sequence[Candidate]:
    similarity = CosineSimilarity(embedding)
    scores: dict[Ref | str, list[tuple[float, int, int]]] = {}
    if np is None:
        for ref, start, end, vector in chunks:
            scores.setdefault(ref, []).append((similarity(vector), start, end))
    else:
        query = np.asarray(embedding, dtype=np.float64)
        rows = iter(chunks)
        # 有界分批，使用双精度累加。einsum 避免每次并发召回各自启动多线程矩阵乘法。
        while batch := list(islice(rows, 256)):
            matrix = np.asarray([row[3] for row in batch], dtype=np.float64)
            if matrix.shape != (len(batch), len(query)):
                raise ValueError("Vector dimension mismatch")
            norms = np.sqrt(np.einsum("ij,ij->i", matrix, matrix)) * similarity.norm
            if not np.isfinite(norms).all():
                raise ValueError("Invalid embedding magnitude")
            dots = np.einsum("ij,j->i", matrix, query)
            values = np.divide(dots, norms, out=np.zeros_like(dots), where=norms != 0)
            for (ref, start, end, _), value in zip(batch, values.tolist(), strict=True):
                scores.setdefault(ref, []).append((value, start, end))
    for matches in scores.values():
        matches.sort(key=lambda match: match[0], reverse=True)
    ranked = sorted(scores.items(), key=lambda row: row[1][0][0], reverse=True)[:limit]
    # 先确定入围版本，再解码持久化引用和构造正文区间。分数相同时保留原有输入次序。
    candidates = []
    for ref, matches in ranked:
        spans = tuple(dict.fromkeys(TextSpan(start, end) for _, start, end in matches[:max_chunks_per_ref]))
        candidates.append(Candidate(_decoded(ref) if isinstance(ref, str) else ref, matches[0][0], "vector", spans))
    return candidates


class InMemoryVectorIndex(VectorIndex):
    """精确余弦向量索引，适于单机和契约测试。"""

    def __init__(self, *, max_chunks_per_ref: int = 1) -> None:
        if type(max_chunks_per_ref) is not int or max_chunks_per_ref < 1:
            raise ValueError("max_chunks_per_ref must be positive")
        self.max_chunks_per_ref = max_chunks_per_ref
        self.rows: dict[tuple[Ref, int], VectorChunk] = {}
        self.dimension: int | None = None
        self._consumer_id = "vector:memory:" + uuid4().hex

    @property
    def consumer_id(self) -> str:
        return self._consumer_id

    async def has_chunks(self, access: ReadScope) -> bool:
        return any(ref.space in access.read_spaces for ref, _ in self.rows)

    async def upsert(self, chunk: VectorChunk) -> None:
        vector = chunk.embedding
        if self.dimension is not None and len(vector) != self.dimension:
            raise ValueError("Vector dimension mismatch")
        self.dimension = len(vector)
        self.rows[chunk.ref, chunk.chunk_no] = chunk

    async def remove(self, ref: Ref) -> None:
        for key in tuple(self.rows):
            if key[0] == ref:
                del self.rows[key]

    async def search(
        self, access: ReadScope, embedding: Sequence[float], limit: int,
        *, allowed: frozenset[Ref] | None = None,
    ) -> Sequence[Candidate]:
        if self.dimension is not None and len(embedding) != self.dimension:
            raise ValueError("Vector dimension mismatch")
        chunks = ((ref, chunk.start_char, chunk.end_char, chunk.embedding) for (ref, _), chunk in self.rows.items()
                  if ref.space in access.read_spaces and (allowed is None or ref in allowed))
        return _rank_chunks(chunks, embedding, limit, self.max_chunks_per_ref)


class SQLiteVectorIndex(VectorIndex):
    """用本地 SQLite 持久化分块，按可读空间执行精确余弦检索。"""

    def __init__(self, config: SQLiteVectorConfig) -> None:
        self.max_chunks_per_ref = config.max_chunks_per_ref
        self.db = sqlite3.connect(config.path, isolation_level=None)
        try:
            self.db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS index_metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS chunks (
                    ref TEXT NOT NULL, chunk_no INTEGER NOT NULL, tenant TEXT NOT NULL, space TEXT NOT NULL,
                    start_char INTEGER NOT NULL, end_char INTEGER NOT NULL, embedding BLOB NOT NULL,
                    UNIQUE(ref, chunk_no)
                );
                CREATE INDEX IF NOT EXISTS vector_space ON chunks(tenant, space);
            """)
            self.db.execute("INSERT OR IGNORE INTO index_metadata VALUES ('generation', ?)", (uuid4().hex,))
            # 精度属于整库。已写入过向量的老库仍以双精度读写，避免半途混用两种格式。
            self.db.execute("""INSERT OR IGNORE INTO index_metadata
                SELECT 'precision', CASE WHEN EXISTS (
                    SELECT 1 FROM index_metadata WHERE key='dimension'
                ) THEN 'float64' ELSE 'float32' END""")
            precision = self.db.execute("SELECT value FROM index_metadata WHERE key='precision'").fetchone()[0]
            self._format = {"float32": "f", "float64": "d"}[precision]
            self._consumer_id = "vector:sqlite:" + self.db.execute(
                "SELECT value FROM index_metadata WHERE key='generation'",
            ).fetchone()[0]
        except BaseException:
            self.db.close()
            raise

    @property
    def consumer_id(self) -> str:
        return self._consumer_id

    @property
    def dimension(self) -> int | None:
        row = self.db.execute("SELECT value FROM index_metadata WHERE key='dimension'").fetchone()
        return int(row[0]) if row else None

    async def has_chunks(self, access: ReadScope) -> bool:
        scopes = json.dumps([(space.tenant_id, space.space_id) for space in access.read_spaces])
        return self.db.execute(
            """SELECT 1 FROM json_each(?) AS scope CROSS JOIN chunks
               ON chunks.tenant = scope.value->>0 AND chunks.space = scope.value->>1 LIMIT 1""",
            (scopes,),
        ).fetchone() is not None

    async def upsert(self, chunk: VectorChunk) -> None:
        await self.apply_change(None, (chunk,))

    async def apply_change(self, previous: Ref | None, chunks: Sequence[VectorChunk]) -> None:
        """同一事件只提交一次。失败时保留旧版本，供游标重试。"""
        if not chunks:
            if previous is not None:
                await self.remove(previous)
            return
        dimension = len(chunks[0].embedding)
        if any(len(chunk.embedding) != dimension for chunk in chunks):
            raise ValueError("Vector dimension mismatch")
        encode = Struct(f"<{dimension}{self._format}").pack
        rows = [(_encoded(c.ref), c.chunk_no, c.ref.space.tenant_id, c.ref.space.space_id,
                 c.start_char, c.end_char, encode(*c.embedding)) for c in chunks]
        self.db.execute("BEGIN IMMEDIATE")
        try:
            self.db.execute("INSERT OR IGNORE INTO index_metadata VALUES ('dimension', ?)", (dimension,))
            if self.dimension != dimension:
                raise ValueError("Vector dimension mismatch")
            if previous is not None:
                await self.remove(previous)
            self.db.executemany("""INSERT INTO chunks VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(ref, chunk_no) DO UPDATE SET start_char=excluded.start_char,
                end_char=excluded.end_char, embedding=excluded.embedding""", rows)
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise

    async def remove(self, ref: Ref) -> None:
        self.db.execute("DELETE FROM chunks WHERE ref=?", (_encoded(ref),))

    async def search(self, access: ReadScope, embedding: Sequence[float], limit: int,
                     *, allowed: frozenset[Ref] | None = None) -> Sequence[Candidate]:
        if not access.read_spaces or (allowed is not None and not allowed):
            return ()
        dimension = self.dimension
        if dimension is not None and len(embedding) != dimension:
            raise ValueError("Vector dimension mismatch")
        scopes = json.dumps([(space.tenant_id, space.space_id) for space in access.read_spaces])
        if allowed is None:
            rows = self.db.execute("""SELECT ref, start_char, end_char, embedding FROM chunks
                WHERE (tenant, space) IN (SELECT value->>0, value->>1 FROM json_each(?)) ORDER BY rowid""", (scopes,))
        else:
            keys = json.dumps([_encoded(ref) for ref in allowed if ref.space in access.read_spaces])
            # 从白名单逐键定位分块，避免把同一空间内未授权给本次请求的向量传到 Python。
            rows = self.db.execute("""SELECT chunks.ref, chunks.start_char, chunks.end_char, chunks.embedding
                FROM json_each(?) AS permitted CROSS JOIN chunks ON chunks.ref = permitted.value
                WHERE (chunks.tenant, chunks.space) IN (SELECT value->>0, value->>1 FROM json_each(?))
                ORDER BY chunks.rowid""", (keys, scopes))
        if np is None:
            decode = Struct(f"<{len(embedding)}{self._format}").unpack
        else:
            decode = partial(np.frombuffer, dtype=np.dtype("<" + self._format))
        chunks = ((ref, start, end, decode(vector) if isinstance(vector, bytes) else json.loads(vector))
                  for ref, start, end, vector in rows)
        return _rank_chunks(chunks, embedding, limit, self.max_chunks_per_ref)

    def close(self) -> None:
        """关闭本次运行的 SQLite 连接。"""
        self.db.close()


@dataclass(frozen=True, slots=True)
class VectorIndexConfig:
    """控制每个证据版本可同时召回的向量分块数量。"""

    max_chunks_per_ref: int = 1


@dataclass(frozen=True, slots=True)
class SQLiteVectorConfig:
    """数据库文件与同一证据版本可交付的向量分块上限。"""

    path: str
    max_chunks_per_ref: int = 1

    def __post_init__(self) -> None:
        if not isinstance(self.path, str) or not self.path:
            raise ValueError("Vector database requires a path")
        if type(self.max_chunks_per_ref) is not int or self.max_chunks_per_ref < 1:
            raise ValueError("max_chunks_per_ref must be positive")
