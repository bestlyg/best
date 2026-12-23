"""SQLite 默认权威存储，版本、证据边、头指针、事件同事务提交。"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections.abc import Mapping, Sequence
from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import overload
from uuid import uuid4

from ..models import (
    ReadScope,
    Candidate,
    ChangeEvent,
    Claim,
    ClaimQuery,
    CommitReceipt,
    JSON,
    MemoryRecord,
    MemoryRef,
    Ref,
    Revision,
    Source,
    SourcePositionRange,
    SourceRef,
    SourceSelector,
    SourceTimeWindow,
    SourceWriteCondition,
    SpaceRef,
    utcnow,
)
from ..ports import SemanticStore, VersionConflict

_SCHEMA = """
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS spaces (
    tenant TEXT NOT NULL, space TEXT NOT NULL, PRIMARY KEY(tenant, space)
);
CREATE TABLE IF NOT EXISTS source_versions (
    tenant TEXT NOT NULL, space TEXT NOT NULL, connection TEXT NOT NULL,
    source TEXT NOT NULL, version TEXT NOT NULL, locator TEXT NOT NULL,
    speaker TEXT NOT NULL, occurred_at TEXT, recorded_at TEXT NOT NULL,
    withdrawn INTEGER NOT NULL, content TEXT,
    PRIMARY KEY(tenant, space, connection, source, version),
    FOREIGN KEY(tenant, space) REFERENCES spaces(tenant, space)
);
CREATE INDEX IF NOT EXISTS source_position ON source_versions(
    tenant, space, connection, json_extract(locator, '$.session'), json_extract(locator, '$.ordinal')
) WHERE withdrawn=0 AND json_type(locator, '$.ordinal')='integer';
CREATE TABLE IF NOT EXISTS sources (
    tenant TEXT NOT NULL, space TEXT NOT NULL, connection TEXT NOT NULL,
    source TEXT NOT NULL, version TEXT NOT NULL,
    PRIMARY KEY(tenant, space, connection, source),
    FOREIGN KEY(tenant, space, connection, source, version)
        REFERENCES source_versions(tenant, space, connection, source, version)
);
CREATE TABLE IF NOT EXISTS memory_versions (
    tenant TEXT NOT NULL, space TEXT NOT NULL, memory TEXT NOT NULL,
    version INTEGER NOT NULL, layer TEXT NOT NULL, subject TEXT NOT NULL,
    speaker TEXT NOT NULL, title TEXT NOT NULL, occurred_at TEXT,
    recorded_at TEXT NOT NULL, effective_from TEXT, effective_until TEXT,
    withdrawn INTEGER NOT NULL, content TEXT, file_key TEXT, digest TEXT,
    restrictions TEXT NOT NULL,
    PRIMARY KEY(tenant, space, memory, version),
    FOREIGN KEY(tenant, space) REFERENCES spaces(tenant, space)
);
CREATE INDEX IF NOT EXISTS memory_restrictions ON memory_versions(tenant, space, memory, version)
    WHERE withdrawn=0 AND restrictions<>'[]';
CREATE INDEX IF NOT EXISTS memory_claim_subject ON memory_versions(
    tenant, space, subject, recorded_at DESC, memory, version
) WHERE withdrawn=0;
CREATE TABLE IF NOT EXISTS memories (
    tenant TEXT NOT NULL, space TEXT NOT NULL, memory TEXT NOT NULL,
    version INTEGER NOT NULL,
    PRIMARY KEY(tenant, space, memory),
    FOREIGN KEY(tenant, space, memory, version)
        REFERENCES memory_versions(tenant, space, memory, version)
);
CREATE TABLE IF NOT EXISTS source_evidence (
    tenant TEXT NOT NULL, space TEXT NOT NULL, memory TEXT NOT NULL, version INTEGER NOT NULL,
    connection TEXT NOT NULL, source TEXT NOT NULL, source_version TEXT NOT NULL, selector TEXT,
    ordinal INTEGER NOT NULL,
    UNIQUE(tenant, space, memory, version, ordinal),
    PRIMARY KEY(tenant, space, memory, version, connection, source, source_version),
    FOREIGN KEY(tenant, space, memory, version)
        REFERENCES memory_versions(tenant, space, memory, version),
    FOREIGN KEY(tenant, space, connection, source, source_version)
        REFERENCES source_versions(tenant, space, connection, source, version)
);
CREATE INDEX IF NOT EXISTS source_dependents
    ON source_evidence(tenant, space, connection, source, source_version);
CREATE TABLE IF NOT EXISTS memory_parents (
    tenant TEXT NOT NULL, space TEXT NOT NULL, memory TEXT NOT NULL, version INTEGER NOT NULL,
    parent TEXT NOT NULL, parent_version INTEGER NOT NULL, ordinal INTEGER NOT NULL,
    UNIQUE(tenant, space, memory, version, ordinal),
    PRIMARY KEY(tenant, space, memory, version, parent, parent_version),
    FOREIGN KEY(tenant, space, memory, version)
        REFERENCES memory_versions(tenant, space, memory, version),
    FOREIGN KEY(tenant, space, parent, parent_version)
        REFERENCES memory_versions(tenant, space, memory, version)
);
CREATE INDEX IF NOT EXISTS memory_dependents
    ON memory_parents(tenant, space, parent, parent_version);
CREATE TABLE IF NOT EXISTS memory_claims (
    tenant TEXT NOT NULL, space TEXT NOT NULL, memory TEXT NOT NULL, version INTEGER NOT NULL,
    ordinal INTEGER NOT NULL, predicate TEXT NOT NULL, value TEXT NOT NULL, qualifiers TEXT NOT NULL,
    PRIMARY KEY(tenant, space, memory, version, ordinal),
    FOREIGN KEY(tenant, space, memory, version)
        REFERENCES memory_versions(tenant, space, memory, version)
);
CREATE INDEX IF NOT EXISTS claim_predicate ON memory_claims(tenant, space, predicate);
CREATE INDEX IF NOT EXISTS claim_text_value ON memory_claims(tenant, space, predicate, value);
CREATE VIRTUAL TABLE IF NOT EXISTS search_fts USING fts5(
    tenant UNINDEXED, space UNINDEXED, identity UNINDEXED, ref UNINDEXED,
    text, tokenize='unicode61'
);
CREATE TABLE IF NOT EXISTS changes (
    seq INTEGER PRIMARY KEY AUTOINCREMENT, tenant TEXT NOT NULL, space TEXT NOT NULL,
    event_id TEXT NOT NULL UNIQUE, event_type TEXT NOT NULL, operation_id TEXT NOT NULL,
    object_ref TEXT NOT NULL, previous_ref TEXT, occurred_at TEXT NOT NULL,
    correlation_id TEXT NOT NULL, causation_id TEXT, fingerprint TEXT NOT NULL,
    UNIQUE(tenant, space, operation_id)
);
CREATE INDEX IF NOT EXISTS scope_changes ON changes(tenant, space, seq);
CREATE INDEX IF NOT EXISTS source_changes_by_identity ON changes(
    tenant, space, json_extract(object_ref, '$.connection_id'),
    json_extract(object_ref, '$.source_id'), seq
) WHERE json_extract(object_ref, '$.connection_id') IS NOT NULL;
CREATE TABLE IF NOT EXISTS processor_offsets (
    tenant TEXT NOT NULL, space TEXT NOT NULL, consumer TEXT NOT NULL, seq INTEGER NOT NULL,
    PRIMARY KEY(tenant, space, consumer)
);
"""


# 来源版本是提供方的不透明标识。用变更序号判断来源版本是否登记在每次撤回之后。
_HISTORICAL_SOURCE_HEAD = """
(h.version=w.version OR NOT EXISTS (
    SELECT 1 FROM changes revoked
    WHERE revoked.tenant=w.tenant AND revoked.space=w.space
      AND json_extract(revoked.object_ref, '$.connection_id')=w.connection
      AND json_extract(revoked.object_ref, '$.source_id')=w.source
      AND revoked.event_type='source.withdrawn'
      AND NOT EXISTS (
          SELECT 1 FROM changes observed
          WHERE observed.tenant=w.tenant AND observed.space=w.space
            AND json_extract(observed.object_ref, '$.connection_id')=w.connection
            AND json_extract(observed.object_ref, '$.source_id')=w.source
            AND json_extract(observed.object_ref, '$.source_version')=w.version
            AND observed.seq>revoked.seq
      )
))
"""

_HISTORICAL_MEMORY_HEAD = """
(h.version=w.version OR NOT EXISTS (
    SELECT 1 FROM memory_versions revoked
    WHERE revoked.tenant=w.tenant AND revoked.space=w.space AND revoked.memory=w.memory
      AND revoked.version>w.version AND revoked.withdrawn=1
))
"""


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


def _encoded(ref: Ref) -> str:
    return _json(asdict(ref))


def _decoded(value: str) -> Ref:
    fields = json.loads(value)
    fields["space"] = SpaceRef(**fields["space"])
    return SourceRef(**fields) if "source_id" in fields else MemoryRef(**fields)


def _scope(space: SpaceRef) -> tuple[str, str]:
    return space.tenant_id, space.space_id


def _source_key(ref: SourceRef) -> tuple:
    return (*_scope(ref.space), ref.connection_id, ref.source_id, ref.source_version)


def _memory_key(ref: MemoryRef) -> tuple:
    return (*_scope(ref.space), ref.memory_id, ref.version)


def _date(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


class SQLiteSemanticStore(SemanticStore):
    """在 SQLite 事务中维护版本、证据关系、全文索引、事件及消费者进度。"""

    def __init__(self, path: str | Path = ":memory:") -> None:
        self.db = sqlite3.connect(path, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA busy_timeout=5000")
        self.db.execute("PRAGMA journal_mode=WAL")
        # 旧表未保存发布次序，不能按 ID 重建来源或父节点顺序。
        for table in ("source_evidence", "memory_parents"):
            columns = {row["name"] for row in self.db.execute("SELECT name FROM pragma_table_info(?)", (table,))}
            if columns and "ordinal" not in columns:
                self.db.close()
                raise ValueError("Unordered evidence schema: rebuild from the original ordered records")
        self.db.executescript(_SCHEMA)

    @contextmanager
    def _transaction(self, *, write: bool = True):
        if self.db.in_transaction:
            yield
            return
        self.db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        try:
            yield
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise

    def _receipt(self, space: SpaceRef, operation: str, fingerprint: str) -> CommitReceipt | None:
        row = self.db.execute(
            "SELECT * FROM changes WHERE tenant=? AND space=? AND operation_id=?",
            (*_scope(space), operation),
        ).fetchone()
        if row:
            if row["fingerprint"] != fingerprint:
                raise VersionConflict("Operation ID was already used for different input")
            return CommitReceipt(operation, _decoded(row["object_ref"]), row["seq"])
        return None

    def _event(
        self,
        ref: Ref,
        previous: Ref | None,
        kind: str,
        operation: str,
        fingerprint: str,
        cause: ChangeEvent | None,
    ) -> CommitReceipt:
        cursor = self.db.execute(
            """INSERT INTO changes(tenant,space,event_id,event_type,operation_id,object_ref,
            previous_ref,occurred_at,correlation_id,causation_id,fingerprint)
            VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
            (
                *_scope(ref.space),
                uuid4().hex,
                kind,
                operation,
                _encoded(ref),
                _encoded(previous) if previous else None,
                utcnow().isoformat(),
                cause.correlation_id if cause else operation,
                cause.event_id if cause else None,
                fingerprint,
            ),
        )
        assert cursor.lastrowid is not None
        return CommitReceipt(operation, ref, cursor.lastrowid)

    @staticmethod
    def _fingerprint(value: Source | Revision) -> str:
        data = asdict(value)
        # 重投的采集时间不是来源内容的一部分。
        data.pop("recorded_at", None)
        if "record" in data:
            data["record"].pop("recorded_at", None)
        return hashlib.sha256(_json(data).encode()).hexdigest()

    async def observe(
        self, source: Source, operation_id: str, *, index_content: bool = True,
        condition: SourceWriteCondition | None = None,
    ) -> CommitReceipt:
        ref = source.ref
        fingerprint = self._fingerprint(source)
        with self._transaction():
            prior = self._receipt(ref.space, operation_id, fingerprint)
            if prior:
                return prior
            head = self.db.execute(
                """SELECT version, withdrawn FROM sources
                JOIN source_versions USING(tenant,space,connection,source,version)
                WHERE tenant=? AND space=? AND connection=? AND source=?""",
                _source_key(ref)[:-1],
            ).fetchone()
            previous_version = head["version"] if head is not None else None
            if condition is not None:
                if condition.expected_previous_version != previous_version:
                    raise VersionConflict("Source changed since the expected version")
            elif head is not None and head["withdrawn"] and not source.withdrawn:
                raise VersionConflict("Restoring a withdrawn source requires its current withdrawal version")
            previous = (SourceRef(ref.space, ref.connection_id, ref.source_id, previous_version)
                        if previous_version is not None else None)
            existing = await self.source(ref)
            if existing:
                if self._fingerprint(existing) != fingerprint:
                    raise VersionConflict("Source version content differs")
                raise VersionConflict("Source version was already observed; reuse operation ID")
            self.db.execute("INSERT OR IGNORE INTO spaces VALUES(?,?)", _scope(ref.space))
            self.db.execute(
                "INSERT INTO source_versions VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (
                    *_source_key(ref),
                    _json(source.locator),
                    source.speaker,
                    source.occurred_at.isoformat() if source.occurred_at else "",
                    source.recorded_at.isoformat(),
                    int(source.withdrawn),
                    source.text,
                ),
            )
            self.db.execute(
                """INSERT INTO sources VALUES(?,?,?,?,?)
                ON CONFLICT(tenant,space,connection,source) DO UPDATE SET version=excluded.version""",
                _source_key(ref),
            )
            self._update_fts(ref, source.text if index_content and not source.withdrawn else None)
            kind = (
                "source.withdrawn"
                if source.withdrawn
                else ("source.revised" if previous else "source.observed")
            )
            return self._event(ref, previous, kind, operation_id, fingerprint, None)

    async def _assert_current_lineage(self, parent: MemoryRef, target: MemoryRef, checked: set[MemoryRef]) -> None:
        if parent.memory_id == target.memory_id:
            raise ValueError("Cyclic memory dependency")
        if parent in checked:
            return
        checked.add(parent)
        row = await self.record(parent)
        if row is None or not row.effective(utcnow()) or await self.current(parent) != parent:
            raise ValueError("Invalid parent version")
        for source in row.sources:
            source_row = await self.source(source)
            if not source_row or source_row.withdrawn or await self.current(source) != source:
                raise ValueError("Invalid ancestor source version")
        for ancestor in row.parents:
            await self._assert_current_lineage(ancestor, target, checked)

    async def publish(
        self, revision: Revision, *, cause: ChangeEvent | None = None, index_text: str | None = None
    ) -> CommitReceipt:
        record = revision.record
        ref = record.ref
        fingerprint = self._fingerprint(revision)
        with self._transaction():
            prior = self._receipt(ref.space, revision.operation_id, fingerprint)
            if prior:
                return prior
            previous = await self.current(ref)
            if (previous.version if previous else 0) != revision.expected_version:
                raise VersionConflict("Memory version conflict")
            if ref.version != revision.expected_version + 1:
                raise VersionConflict("Invalid next memory version")
            if previous:
                prior_row = await self.record(previous)
                assert prior_row is not None
                if prior_row.layer != record.layer:
                    raise ValueError("A revision cannot change the memory layer")
            if record.withdrawn and previous is None:
                raise ValueError("Cannot withdraw an unknown memory")
            for src in record.sources:
                row = await self.source(src)
                if row is None or row.withdrawn or await self.current(src) != src:
                    raise ValueError("Invalid source version")
            checked: set[MemoryRef] = set()
            for parent in record.parents:
                await self._assert_current_lineage(parent, ref, checked)
            self.db.execute("INSERT OR IGNORE INTO spaces VALUES(?,?)", _scope(ref.space))
            self.db.execute(
                "INSERT INTO memory_versions VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    *_memory_key(ref),
                    record.layer,
                    record.subject,
                    record.speaker,
                    record.title,
                    record.occurred_at.isoformat() if record.occurred_at else "",
                    record.recorded_at.isoformat(),
                    record.effective_from.isoformat() if record.effective_from else None,
                    record.effective_until.isoformat() if record.effective_until else None,
                    int(record.withdrawn),
                    record.content,
                    record.file_key,
                    record.content_hash,
                    _json([asdict(rule) if isinstance(rule, SourceTimeWindow) else rule
                           for rule in record.use_restrictions]),
                ),
            )
            selectors: dict[SourceRef, list[Mapping[str, JSON]]] = {}
            for item in record.source_selectors:
                selectors.setdefault(item.source, []).append(item.locator)
            self.db.executemany(
                "INSERT INTO source_evidence VALUES(?,?,?,?,?,?,?,?,?)",
                [
                    (
                        *_memory_key(ref),
                        source.connection_id,
                        source.source_id,
                        source.source_version,
                        _json(selectors[source]) if source in selectors else None,
                        i,
                    )
                    for i, source in enumerate(record.sources)
                ],
            )
            self.db.executemany(
                "INSERT INTO memory_parents VALUES(?,?,?,?,?,?,?)",
                [(*_memory_key(ref), p.memory_id, p.version, i) for i, p in enumerate(record.parents)],
            )
            self.db.executemany(
                "INSERT INTO memory_claims VALUES(?,?,?,?,?,?,?,?)",
                [
                    (*_memory_key(ref), i, c.predicate, _json(c.value), _json(c.qualifiers))
                    for i, c in enumerate(record.claims)
                ],
            )
            self.db.execute(
                """INSERT INTO memories VALUES(?,?,?,?)
                ON CONFLICT(tenant,space,memory) DO UPDATE SET version=excluded.version""",
                _memory_key(ref),
            )
            self._update_fts(ref, index_text if not record.withdrawn else None)
            kind = "memory.withdrawn" if record.withdrawn else "memory.published"
            return self._event(ref, previous, kind, revision.operation_id, fingerprint, cause)

    async def publish_batch(self, revisions, *, cause, consumer_id, expected_offset):
        with self._transaction():
            if await self.offset(cause.space, consumer_id) != expected_offset:
                raise VersionConflict("Consumer offset conflict")
            if any(revision.record.ref.space != cause.space for revision, _ in revisions):
                raise ValueError("Batch contains a different space")
            receipts = [
                await self.publish(revision, cause=cause, index_text=index_text)
                for revision, index_text in revisions
            ]
            await self.advance(cause.space, consumer_id, expected_offset, cause.seq)
            return tuple(receipts)

    def _update_fts(self, ref: Ref, text: str | None) -> None:
        identity_fields = (
            ["source", ref.connection_id, ref.source_id]
            if isinstance(ref, SourceRef)
            else ["memory", ref.memory_id]
        )
        key = _json(identity_fields)
        self.db.execute(
            "DELETE FROM search_fts WHERE tenant=? AND space=? AND identity=?",
            (*_scope(ref.space), key),
        )
        if text:
            from ..text import terms

            self.db.execute(
                "INSERT INTO search_fts VALUES(?,?,?,?,?)",
                (*_scope(ref.space), key, _encoded(ref), " ".join(terms(text))),
            )

    async def indexed_source_terms(
        self, access: ReadScope, refs: Sequence[SourceRef],
    ) -> Mapping[SourceRef, str]:
        """复用写入时生成的来源分词，只查请求中的精确版本。"""
        wanted = {_encoded(ref): ref for ref in refs if ref.space in access.read_spaces}
        if not wanted:
            return {}
        # FTS 的 ref 列不参与全文索引。将精确引用一次传入，只扫描一次全文表。
        rows = self.db.execute(
            """SELECT ref, text FROM search_fts WHERE tenant=?
            AND ref IN (SELECT value FROM json_each(?))""",
            (access.tenant_id, _json(list(wanted))),
        )
        return {wanted[row["ref"]]: row["text"] for row in rows}

    async def search_text(
        self, access: ReadScope, query: str, limit: int
    ) -> tuple[Candidate, ...]:
        from ..text import terms

        query_terms = tuple(dict.fromkeys(terms(query)))
        if not query_terms or not access.read_spaces:
            return ()
        expression = " OR ".join('"' + term + '"' for term in query_terms[:256])
        spaces = sorted(s.space_id for s in access.read_spaces)
        marks = ",".join("?" for _ in spaces)
        rows = self.db.execute(
            "SELECT ref, bm25(search_fts) AS score FROM search_fts "
            f"WHERE search_fts MATCH ? AND tenant=? AND space IN ({marks}) "
            "ORDER BY score LIMIT ?",
            (expression, access.tenant_id, *spaces, limit),
        )
        return tuple(Candidate(_decoded(row["ref"]), -row["score"], "fts5") for row in rows)

    async def indexed_sources(self, access: ReadScope, limit: int) -> tuple[Candidate, ...]:
        """枚举获准持久索引中的来源版本；按索引写入顺序保留最近的记录。"""
        if not access.read_spaces:
            return ()
        spaces = sorted(s.space_id for s in access.read_spaces)
        marks = ",".join("?" for _ in spaces)
        rows = self.db.execute(
            f"""SELECT ref FROM search_fts
            WHERE tenant=? AND space IN ({marks}) AND json_extract(identity, '$[0]')='source'
            ORDER BY rowid DESC LIMIT ?""",
            (access.tenant_id, *spaces, limit),
        )
        return tuple(Candidate(_decoded(row["ref"]), 1.0, "timeline") for row in rows)

    async def search_claims(
        self, access: ReadScope, query: ClaimQuery, limit: int = 40
    ) -> tuple[MemoryRef, ...]:
        refs = []
        if query.subject is not None:
            # 给定主体时从主体索引开始，避免按常见谓词扫描同一空间的所有主体。
            records = """memory_versions v INDEXED BY memory_claim_subject
                CROSS JOIN memory_claims c USING(tenant,space,memory,version)"""
            scope = "v.tenant=? AND v.space=?"
            subject_filter = " AND v.subject=?"
            subject_params = (query.subject,)
        else:
            records = """memory_claims c
                JOIN memory_versions v USING(tenant,space,memory,version)"""
            scope = "c.tenant=? AND c.space=?"
            subject_filter = ""
            subject_params = ()
        value_filter = " AND c.value=?" if query.text_value is not None else ""
        value_params = (_json(query.text_value),) if value_filter else ()
        for space in sorted(access.read_spaces, key=lambda s: s.space_id):
            rows = self.db.execute(
                f"""SELECT v.memory,v.version,c.qualifiers FROM {records}
                JOIN memories m USING(tenant,space,memory,version)
                WHERE {scope} AND c.predicate=? AND v.withdrawn=0
                {subject_filter}{value_filter} ORDER BY v.recorded_at DESC""",
                (*_scope(space), query.predicate, *subject_params, *value_params),
            )
            for row in rows:
                qualifiers = json.loads(row["qualifiers"])
                if all(qualifiers.get(key) == value for key, value in query.qualifiers.items()):
                    ref = MemoryRef(space, row["memory"], row["version"])
                    if ref not in refs:
                        refs.append(ref)
                    if len(refs) >= limit:
                        return tuple(refs)
        return tuple(refs)

    async def facts_from_source(
        self, access: ReadScope, source: SourceRef, limit: int, *, allowed_refs: frozenset[Ref] | None = None,
    ) -> tuple[MemoryRef, ...]:
        if not access.permits(source, allowed_refs) or limit <= 0:
            return ()
        allowed = None
        if allowed_refs is not None:
            entries = [(ref.memory_id, ref.version) for ref in allowed_refs
                       if isinstance(ref, MemoryRef) and ref.space == source.space]
            if not entries:
                return ()
            allowed = _json(entries)
        rows = self.db.execute(
            """SELECT v.memory, v.version FROM source_evidence e INDEXED BY source_dependents
                CROSS JOIN memories h USING(tenant,space,memory,version)
                CROSS JOIN memory_versions v USING(tenant,space,memory,version)
                WHERE e.tenant=? AND e.space=? AND e.connection=? AND e.source=? AND e.source_version=?
                  AND v.layer='fact' AND v.withdrawn=0
                  AND 1=(SELECT count(*) FROM memory_claims c WHERE
                    (c.tenant,c.space,c.memory,c.version)=(v.tenant,v.space,v.memory,v.version))
                  AND (? IS NULL OR EXISTS(SELECT 1 FROM json_each(?) a
                    WHERE json_extract(a.value,'$[0]')=v.memory AND json_extract(a.value,'$[1]')=v.version))
                ORDER BY v.recorded_at DESC, v.memory LIMIT ?""",
            (*_scope(source.space), source.connection_id, source.source_id, source.source_version,
             allowed, allowed, limit),
        )
        return tuple(MemoryRef(source.space, row["memory"], row["version"]) for row in rows)

    async def source(self, ref: SourceRef, *, current_only: bool = False) -> Source | None:
        # 版本头和正文属于同一个读取快照，前台无需先查头再读取精确版本。
        heads = "JOIN sources USING (tenant,space,connection,source,version)" if current_only else ""
        active = "AND v.withdrawn=0" if current_only else ""
        row = self.db.execute(
            f"SELECT v.* FROM source_versions v {heads} "
            f"WHERE v.tenant=? AND v.space=? AND v.connection=? AND v.source=? AND v.version=? {active}",
            _source_key(ref),
        ).fetchone()
        if not row:
            return None
        return Source(
            ref,
            json.loads(row["locator"]),
            row["speaker"],
            _date(row["occurred_at"]),
            row["content"],
            bool(row["withdrawn"]),
            datetime.fromisoformat(row["recorded_at"]),
        )

    async def source_locators(
        self, access: ReadScope, refs: Sequence[SourceRef], *, current_only: bool = False,
    ) -> dict[SourceRef, dict[str, JSON]]:
        wanted = list(dict.fromkeys(ref for ref in refs if ref.space in access.read_spaces))
        result = {}
        # 与当前头做精确等值连接，避免先逐条读取正文检查版本或把旧引用换成新引用。
        heads = "JOIN sources USING (tenant,space,connection,source,version)" if current_only else ""
        # 每项六个参数，分批兼容 999 个绑定参数的 SQLite。仅取定位信息，不把长正文带回插件。
        for start in range(0, len(wanted), 160):
            batch = wanted[start:start + 160]
            values = ",".join(["(?,?,?,?,?,?)"] * len(batch))
            rows = self.db.execute(
                f"WITH wanted(i,tenant,space,connection,source,version) AS (VALUES {values}) "
                "SELECT wanted.i, v.locator FROM wanted JOIN source_versions v "
                f"USING (tenant,space,connection,source,version) {heads} WHERE v.withdrawn=0",
                [value for i, ref in enumerate(batch) for value in (i, *_source_key(ref))],
            )
            for row in rows:
                result[batch[row["i"]]] = json.loads(row["locator"])
        return result

    async def sources_at_positions(
        self, access: ReadScope, ranges: Sequence[SourcePositionRange],
    ) -> dict[SourceRef, Mapping[str, JSON]]:
        visible = [row for row in ranges if row.space in access.read_spaces]
        if any(not -(2 ** 63) <= value < 2 ** 63 for row in visible
               for value in (row.start, row.stop, row.session) if type(value) is int):
            return dict(await super().sources_at_positions(access, visible))
        result = {}
        for row in visible:
            for match in self.db.execute(
                """SELECT v.source, v.version, v.locator FROM source_versions v
                JOIN sources USING (tenant,space,connection,source,version)
                WHERE v.tenant=? AND v.space=? AND v.connection=? AND v.withdrawn=0
                  AND json_type(v.locator, '$.session')=? AND json_extract(v.locator, '$.session')=?
                  AND json_type(v.locator, '$.ordinal')='integer'
                  AND json_extract(v.locator, '$.ordinal')>=? AND json_extract(v.locator, '$.ordinal')<?""",
                (*_scope(row.space), row.connection_id, "integer" if type(row.session) is int else "text",
                 row.session, row.start, row.stop),
            ):
                ref = SourceRef(row.space, row.connection_id, match["source"], match["version"])
                result[ref] = json.loads(match["locator"])
        return result

    async def record(self, ref: MemoryRef) -> MemoryRecord | None:
        key = _memory_key(ref)
        where = " WHERE tenant=? AND space=? AND memory=? AND version=?"
        row = self.db.execute("SELECT * FROM memory_versions" + where, key).fetchone()
        if not row:
            return None
        sources = tuple(
            SourceRef(ref.space, r["connection"], r["source"], r["source_version"])
            for r in self.db.execute(
                "SELECT * FROM source_evidence"
                + where
                + " ORDER BY ordinal",
                key,
            )
        )
        selectors: list[SourceSelector] = []
        for r in self.db.execute(
            "SELECT * FROM source_evidence" + where + " AND selector IS NOT NULL ORDER BY ordinal", key
        ):
            source = SourceRef(ref.space, r["connection"], r["source"], r["source_version"])
            locations = json.loads(r["selector"])
            # 既有边以对象存放单个定位，新边以数组存放同一来源的多处定位。
            selectors.extend(SourceSelector(source, location)
                             for location in ([locations] if isinstance(locations, dict) else locations))
        parents = tuple(
            MemoryRef(ref.space, r["parent"], r["parent_version"])
            for r in self.db.execute(
                "SELECT * FROM memory_parents" + where + " ORDER BY ordinal", key
            )
        )
        claims = tuple(
            Claim(r["predicate"], json.loads(r["value"]), json.loads(r["qualifiers"]))
            for r in self.db.execute(
                "SELECT * FROM memory_claims" + where + " ORDER BY ordinal", key
            )
        )
        return MemoryRecord(
            ref,
            row["layer"],
            row["title"],
            row["subject"],
            row["speaker"],
            _date(row["occurred_at"]),
            row["content"],
            sources,
            parents,
            claims,
            _date(row["effective_from"]),
            _date(row["effective_until"]),
            datetime.fromisoformat(row["recorded_at"]),
            bool(row["withdrawn"]),
            row["file_key"],
            row["digest"],
            tuple(SourceTimeWindow(**{**rule, "start": _date(rule["start"]), "stop": _date(rule["stop"])})
                  if isinstance(rule, dict) else rule for rule in json.loads(row["restrictions"])),
            tuple(selectors),
        )

    @overload
    async def current(self, ref: MemoryRef) -> MemoryRef | None: ...
    @overload
    async def current(self, ref: SourceRef) -> SourceRef | None: ...
    async def current(self, ref: Ref) -> Ref | None:
        if isinstance(ref, SourceRef):
            row = self.db.execute(
                "SELECT version FROM sources WHERE tenant=? AND space=? AND connection=? AND source=?",
                _source_key(ref)[:-1],
            ).fetchone()
            return (
                SourceRef(ref.space, ref.connection_id, ref.source_id, row["version"])
                if row
                else None
            )
        row = self.db.execute(
            "SELECT version FROM memories WHERE tenant=? AND space=? AND memory=?",
            _memory_key(ref)[:-1],
        ).fetchone()
        return MemoryRef(ref.space, ref.memory_id, row["version"]) if row else None

    async def resolve_active(
        self, access: ReadScope, refs: Sequence[Ref], *, historical: bool = False,
        unregistered: frozenset[SourceRef] = frozenset(),
    ) -> tuple[Ref, ...]:
        wanted = [ref for ref in refs if ref.space in access.read_spaces]
        if not wanted:
            return ()
        sources = []
        memories = []
        for i, ref in enumerate(wanted):
            if isinstance(ref, SourceRef):
                sources.append((i, *_source_key(ref), ref in unregistered))
            elif ref.version < 2 ** 63:
                memories.append((i, *_memory_key(ref), False))

        active = set()
        # 两类引用及各批次在同一读快照内完成，只查版本和撤回标记，不加载正文或证据关系。
        with self._transaction(write=False):
            for rows, heads, versions, keys in (
                (sources, "sources", "source_versions", ("tenant", "space", "connection", "source")),
                (memories, "memories", "memory_versions", ("tenant", "space", "memory")),
            ):
                head_key = " AND ".join(f"h.{key}=w.{key}" for key in keys)
                exact_key = " AND ".join(f"v.{key}=w.{key}" for key in keys)
                permitted_head = "h.version=w.version"
                if historical:
                    permitted_head = _HISTORICAL_SOURCE_HEAD if rows is sources else _HISTORICAL_MEMORY_HEAD
                # 每项最多七个参数，分批兼容 999 个绑定参数的 SQLite。
                for start in range(0, len(rows), 128):
                    batch = rows[start:start + 128]
                    placeholders = "(" + ",".join("?" for _ in batch[0]) + ")"
                    values = ",".join([placeholders] * len(batch))
                    # 首次登记改变来源权威性，即使版本相同也不能沿用登记前的临时结果。
                    matched = self.db.execute(
                        f"WITH wanted(i,{','.join(keys)},version,transient) AS (VALUES {values}) "
                        f"SELECT w.i FROM wanted w LEFT JOIN {heads} h ON {head_key} "
                        f"LEFT JOIN {versions} v ON {exact_key} AND v.version=w.version "
                        "WHERE (w.transient=1 AND h.version IS NULL) "
                        f"OR (w.transient=0 AND v.withdrawn=0 AND {permitted_head})",
                        [value for row in batch for value in row],
                    )
                    active.update(row["i"] for row in matched)
        return tuple(ref for i, ref in enumerate(wanted) if i in active)

    async def restriction_refs(self, access: ReadScope) -> tuple[MemoryRef, ...]:
        return tuple(
            MemoryRef(space, row["memory"], row["version"])
            for space in sorted(access.read_spaces, key=lambda s: s.space_id)
            for row in self.db.execute(
                """SELECT memory, version FROM memory_versions
                JOIN memories USING(tenant, space, memory, version)
                WHERE tenant=? AND space=? AND withdrawn=0 AND restrictions<>'[]'
                ORDER BY memory""", _scope(space)
            )
        )

    async def memory_headers(self, access: ReadScope, *, layer: str = "", allowed_refs=None):
        """只取当前版本的目录列，避免按层反复回读正文、声明和依赖。"""
        if allowed_refs is not None:
            return await super().memory_headers(access, layer=layer, allowed_refs=allowed_refs)
        rows = []
        for space in sorted(access.read_spaces, key=lambda s: s.space_id):
            rows.extend(
                (MemoryRef(space, row["memory"], row["version"]), row["layer"], row["title"])
                for row in self.db.execute(
                    """SELECT memory, version, layer, title FROM memories
                       JOIN memory_versions USING(tenant, space, memory, version)
                       WHERE tenant=? AND space=? AND withdrawn=0 AND (?='' OR layer=?) ORDER BY memory""",
                    (*_scope(space), layer, layer),
                )
            )
        return rows

    async def candidates(self, access: ReadScope, *, allowed_refs: frozenset[Ref] | None = None) -> tuple[Ref, ...]:
        if allowed_refs is not None:
            active = await self.resolve_active(access, tuple(allowed_refs))
            # 与全空间枚举保留相同顺序，避免同分候选因白名单或集合顺序而重排。
            return tuple(sorted(
                active, key=lambda ref: (ref.space.space_id, 0, ref.connection_id, ref.source_id)
                if isinstance(ref, SourceRef) else (ref.space.space_id, 1, ref.memory_id),
            ))
        refs: list[Ref] = []
        for space in sorted(access.read_spaces, key=lambda s: s.space_id):
            refs.extend(
                SourceRef(space, r["connection"], r["source"], r["version"])
                for r in self.db.execute(
                    "SELECT * FROM sources WHERE tenant=? AND space=? ORDER BY connection, source", _scope(space)
                )
            )
            refs.extend(
                MemoryRef(space, r["memory"], r["version"])
                for r in self.db.execute(
                    "SELECT * FROM memories WHERE tenant=? AND space=? ORDER BY memory", _scope(space)
                )
            )
        return tuple(refs)

    async def changes(self, space: SpaceRef, after: int, limit: int) -> tuple[ChangeEvent, ...]:
        rows = self.db.execute(
            "SELECT * FROM changes WHERE tenant=? AND space=? AND seq>? ORDER BY seq LIMIT ?",
            (*_scope(space), after, limit),
        )
        return self._events(space, rows)

    async def changes_before(self, space: SpaceRef, before: int, limit: int) -> tuple[ChangeEvent, ...]:
        # 序号由所有空间共享，不能用 before - limit 代替同空间倒序分页。
        rows = self.db.execute(
            "SELECT * FROM changes WHERE tenant=? AND space=? AND seq<? ORDER BY seq DESC LIMIT ?",
            (*_scope(space), before, limit),
        )
        return self._events(space, rows)

    @staticmethod
    def _events(space, rows) -> tuple[ChangeEvent, ...]:
        return tuple(
            ChangeEvent(
                r["event_id"],
                r["event_type"],
                space,
                r["seq"],
                r["operation_id"],
                _decoded(r["object_ref"]),
                _decoded(r["previous_ref"]) if r["previous_ref"] else None,
                datetime.fromisoformat(r["occurred_at"]),
                r["correlation_id"],
                r["causation_id"],
            )
            for r in rows
        )

    async def receipt(self, space: SpaceRef, operation_id: str) -> CommitReceipt | None:
        row = self.db.execute(
            "SELECT object_ref,seq FROM changes WHERE tenant=? AND space=? AND operation_id=?",
            (*_scope(space), operation_id),
        ).fetchone()
        return CommitReceipt(operation_id, _decoded(row["object_ref"]), row["seq"]) if row else None

    async def offset(self, space: SpaceRef, consumer_id: str) -> int:
        row = self.db.execute(
            "SELECT seq FROM processor_offsets WHERE tenant=? AND space=? AND consumer=?",
            (*_scope(space), consumer_id),
        ).fetchone()
        return row["seq"] if row else 0

    async def advance(self, space: SpaceRef, consumer_id: str, expected: int, seq: int) -> None:
        with self._transaction():
            if seq < expected or await self.offset(space, consumer_id) != expected:
                raise VersionConflict("Consumer offset conflict")
            self.db.execute(
                """INSERT INTO processor_offsets VALUES(?,?,?,?)
                ON CONFLICT(tenant,space,consumer) DO UPDATE SET seq=excluded.seq""",
                (*_scope(space), consumer_id, seq),
            )

    async def close(self) -> None:
        self.db.close()
