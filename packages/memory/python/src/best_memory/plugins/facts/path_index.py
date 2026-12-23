"""在后台预组织有原文依据的两跳事实路径，供现有读取器核验。"""

from __future__ import annotations

import asyncio
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from sys import maxsize
from typing import TYPE_CHECKING
import json
import sqlite3

from ...models import AccessContext, CommitReceipt, MemoryRecord, MemoryRef, SourceRef, SpaceRef, identity
from ...ports import SemanticStore, SpaceProcessor, VersionConflict
from ...recall_session import RecallRequest
from ...text import contains_term, terms
from .contracts import FactHop, fact_conditions
from .planning import MAX_QUERY_CHARS, FactQuestion
from .ranked_path import FactPathProposalProvider

if TYPE_CHECKING:
    from ...engine import MemoryEngine


@dataclass(frozen=True, slots=True)
class FactPathIndexConfig:
    """指定独立索引库和每空间的候选上限。可限定宿主认可的正向谓词对。"""

    path: str = ":memory:"
    routes: tuple[tuple[str, str], ...] = ()
    max_proposals: int = 32
    max_anchor_tokens: int = 16
    max_witnesses: int = 100_000

    def __post_init__(self):
        if not isinstance(self.path, str) or not self.path:
            raise ValueError("Fact path index requires a database path")
        if (not isinstance(self.routes, (list, tuple))
                or any(not isinstance(pair, (list, tuple)) or len(pair) != 2
                       or any(not isinstance(p, str) or not p.strip() for p in pair) for pair in self.routes)):
            raise ValueError("Expected pairs of forward fact predicates")
        if any(type(n) is not int or n < 1 for n in (self.max_proposals, self.max_witnesses, self.max_anchor_tokens)):
            raise ValueError("Fact path index limits must be positive integers")
        object.__setattr__(self, "routes", tuple(sorted(set(map(tuple, self.routes)))))


class IndexedFactPaths(SpaceProcessor, FactPathProposalProvider):
    """按空间发布可重建的路径索引，在线仍由事实读取器决定哪些结论有效。"""

    event_names = ("source.observed", "source.revised", "source.withdrawn", "memory.published", "memory.withdrawn")

    def __init__(self, config: FactPathIndexConfig, store: SemanticStore):
        self.config = config
        self.store = store
        self._routes = frozenset(config.routes)
        self._namespace = identity("fact-path-index-v3", json.dumps(config.routes), str(config.max_anchor_tokens))
        if config.path != ":memory:":
            Path(config.path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(config.path)
        self.db.executescript("""
            PRAGMA journal_mode = WAL;
            CREATE TABLE IF NOT EXISTS path_index_heads (
                namespace TEXT NOT NULL, tenant TEXT NOT NULL, space TEXT NOT NULL, seq INTEGER NOT NULL,
                PRIMARY KEY (namespace, tenant, space)
            );
            CREATE TABLE IF NOT EXISTS path_index_witnesses (
                namespace TEXT NOT NULL, tenant TEXT NOT NULL, space TEXT NOT NULL,
                anchor_key TEXT NOT NULL, first_predicate TEXT NOT NULL,
                second_predicate TEXT NOT NULL, first_fact TEXT NOT NULL, second_fact TEXT NOT NULL,
                first_source TEXT NOT NULL, second_source TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS path_index_lookup ON path_index_witnesses(namespace, tenant, space, anchor_key);
        """)

    def close(self) -> None:
        """释放运行时持有的连接。"""
        self.db.close()

    async def run(
        self, engine: MemoryEngine, access: AccessContext, space: SpaceRef, name: str,
    ) -> Sequence[CommitReceipt]:
        """从同一空间已提交的事实版本构建索引，构建失败时保留上一个快照。"""
        if space not in access.read_spaces or space not in access.write_spaces:
            raise PermissionError("Fact path indexing requires readable and writable scope")
        scope = access.narrow((space,))
        key = self._namespace, space.tenant_id, space.space_id
        latest = await self.store.changes_before(space, maxsize, 1)
        seq = latest[0].seq if latest else 0
        current = self.db.execute(
            "SELECT seq FROM path_index_heads WHERE namespace=? AND tenant=? AND space=?", key,
        ).fetchone()
        if current is None or current[0] < seq:
            records = []
            approved: dict[SourceRef, bool] = {}
            for idx, ref in enumerate(await self.store.candidates(scope)):
                if idx and idx % 128 == 0:
                    await asyncio.sleep(0)
                if not isinstance(ref, MemoryRef) or not scope.permits(ref):
                    continue
                row = await self.store.record(ref)
                if (row is None or row.layer != "fact" or row.withdrawn or row.parents or row.use_restrictions
                        or len(row.claims) != 1 or not row.sources
                        or set(row.sources) != {selector.source for selector in row.source_selectors}):
                    continue
                for source in row.sources:
                    if source not in approved:
                        original = await engine.read_source_for_derivation(
                            scope, source, for_model=True, copies_content=True,
                        )
                        approved[source] = original is not None and not original.withdrawn
                    if not approved[source]:
                        break
                else:
                    records.append(row)
            witnesses = await asyncio.to_thread(self._witnesses, records)
            if await self.store.changes_before(space, maxsize, 1) != latest:
                raise VersionConflict("Fact sources changed during path index build")
            with self.db:
                # 同一事务发布快照和进度。并行运行的旧快照不可覆盖较新的空间数据。
                published = self.db.execute("""
                    INSERT INTO path_index_heads VALUES (?, ?, ?, ?)
                    ON CONFLICT(namespace, tenant, space) DO UPDATE SET seq=excluded.seq
                    WHERE excluded.seq > path_index_heads.seq
                """, (*key, seq))
                if published.rowcount:
                    self.db.execute(
                        "DELETE FROM path_index_witnesses WHERE namespace=? AND tenant=? AND space=?", key,
                    )
                    self.db.executemany("INSERT INTO path_index_witnesses VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                                        ((*key, *witness) for witness in witnesses))
        consumer = self.consumer_id(name)
        offset = await self.store.offset(space, consumer)
        if seq > offset:
            try:
                await self.store.advance(space, consumer, offset, seq)
            except VersionConflict:
                if await self.store.offset(space, consumer) < seq:
                    raise
        return ()

    def _witnesses(self, records: Sequence[MemoryRecord]):
        """用同一主体值连接两份不同原文。仅保存提案与原件引用，条件冲突时跳过。"""
        by_subject: dict[str, list[MemoryRecord]] = defaultdict(list)
        for row in records:
            by_subject[row.subject].append(row)
        originals = {
            row.ref: (frozenset((ref.connection_id, ref.source_id) for ref in row.sources),
                      json.dumps([(ref.connection_id, ref.source_id, ref.source_version) for ref in row.sources]))
            for row in records
        }
        result = []
        for first in records:
            claim, = first.claims
            anchor = terms(first.subject)
            if (not anchor or len(anchor) > self.config.max_anchor_tokens
                    or not isinstance(claim.value, str) or claim.value == first.subject):
                continue
            origin_keys, origin_versions = originals[first.ref]
            conditions = fact_conditions(first)
            anchor_key = identity("path-anchor", *anchor)
            first_version = json.dumps((first.ref.memory_id, first.ref.version))
            for second in by_subject.get(claim.value, ()):
                following, = second.claims
                predicates = claim.predicate, following.predicate
                if self._routes and predicates not in self._routes:
                    continue
                target_keys, target_versions = originals[second.ref]
                if len(origin_keys | target_keys) < 2:
                    continue
                if any(conditions.get(k, v) != v for k, v in fact_conditions(second).items()):
                    continue
                if len(result) >= self.config.max_witnesses:
                    raise ValueError("Fact path index witness limit exceeded")
                result.append((anchor_key, *predicates, first_version,
                               json.dumps((second.ref.memory_id, second.ref.version)), origin_versions,
                               target_versions))
        return result

    async def propose(self, request: RecallRequest) -> Sequence[FactQuestion]:
        """按当前有效范围和值得核对的主体给出候选，不读取原文或输出后台断言值。"""
        words = terms(request.query) if len(request.query) <= MAX_QUERY_CHARS else []
        if not words or not request.access.read_spaces or request.allowed_refs == frozenset():
            return ()
        scope = request.access
        spaces = {space.space_id: space for space in scope.read_spaces}
        tokens = set(words)
        keys = {
            identity("path-anchor", *words[start:end])
            for start in range(len(words))
            for end in range(start + 1, min(len(words), start + self.config.max_anchor_tokens) + 1)
        }
        rows = self.db.execute("""
            SELECT space, first_predicate, second_predicate, first_fact, second_fact, first_source, second_source
            FROM path_index_witnesses
            WHERE namespace=? AND tenant=? AND space IN (SELECT value FROM json_each(?))
            AND anchor_key IN (SELECT value FROM json_each(?))
        """, (self._namespace, scope.tenant_id, json.dumps(sorted(spaces)),
              json.dumps(sorted(keys))))
        # 只给实际提案回查版本。先按完整主体短语选路，再按排名尝试各路的原件。
        matching: dict[tuple[str, str, str], list[tuple[MemoryRef, str, str, str]]] = defaultdict(list)
        subjects: dict[tuple[str, str], tuple[str, MemoryRef] | None] = {}
        for space_id, p1, p2, first, second, origin, target in rows:
            key = space_id, first
            if key not in subjects:
                head = MemoryRef(spaces[space_id], *json.loads(first))
                row = await self.store.record(head) if scope.permits(head, request.allowed_refs) else None
                subjects[key] = ((row.subject, head)
                                 if row is not None and contains_term(request.query, row.subject) else None)
            subject = subjects[key]
            if subject is None:
                continue
            name, head = subject
            if request.allowed_refs is not None and MemoryRef(head.space, *json.loads(second)) not in request.allowed_refs:
                continue
            matching[(name, p1, p2)].append((head, second, origin, target))
        predicates = {p for _, first, second in matching for p in (first, second)}
        relation_words = {p: tokens.intersection(terms(p)) for p in predicates}
        ranked = sorted(matching, key=lambda plan: (
            -len(relation_words[plan[1]] | relation_words[plan[2]]), -len(plan[0]), *plan,
        ))
        approved = []
        for subject, p1, p2 in ranked:
            groups = matching[(subject, p1, p2)]
            for start in range(0, len(groups), 16):
                witnesses = [
                    (head, MemoryRef(head.space, *json.loads(tail)),
                     *(SourceRef(head.space, *source) for listing in (origin, target) for source in json.loads(listing)))
                    for head, tail, origin, target in groups[start:start + 16]
                ]
                versions = tuple(dict.fromkeys(ref for group in witnesses for ref in group))
                active = set(await self.store.resolve_active(scope, versions))
                if any(active.issuperset(group) for group in witnesses):
                    approved.append(FactQuestion(subject, (FactHop(p1), FactHop(p2))))
                    break
            if len(approved) == self.config.max_proposals:
                break
        return tuple(approved)
