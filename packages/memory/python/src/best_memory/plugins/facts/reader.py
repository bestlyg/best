"""在同一证据会话内读取有效事实和完整关系路径。"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import fields, replace
from datetime import datetime
from sys import maxsize
from types import MappingProxyType

from ...models import (
    Candidate, ClaimQuery, Evidence, MemoryRecord, MemoryRef, ReadScope, Ref, SourceRef, SpaceRef, utcnow,
)
from ...recall_session import RecallSession
from .contracts import FactEvidence, FactHop, FactPredicates, fact_applies, fact_conditions
from .resolution import ConflictResolver, select_visible_facts


class FactPathLimitExceeded(ValueError):
    """路径数量超过本次读取限额，还不能据此判断路径是否唯一。"""


class FactReader:
    """按提交日志还原当时可知的版本，再按业务有效时间和当前来源策略回读。"""

    def __init__(self, resolver: ConflictResolver, predicates: FactPredicates | None = None):
        self.resolver = resolver
        self.predicates = predicates if predicates is not None else FactPredicates()

    async def query(
        self, engine, access: ReadScope, subject: str, predicate: str, *,
        valid_at: datetime | None = None, known_at: datetime | None = None,
        allowed_refs: frozenset[Ref] | None = None, query: str = "",
        context: Mapping[str, str] | None = None,
    ) -> tuple[FactEvidence, ...]:
        """known_at 缺省为当前，显式历史查询也不能绕过当前撤回。"""
        paths = await self.paths(
            engine, access, subject, (predicate,), valid_at=valid_at, known_at=known_at,
            allowed_refs=allowed_refs, query=query, max_paths=maxsize, context=context,
        )
        return tuple(path[0] for path in paths)

    async def paths(
        self, engine, access: ReadScope, subject: str, predicates: Sequence[str | FactHop], *,
        valid_at: datetime | None = None, known_at: datetime | None = None,
        allowed_refs: frozenset[Ref] | None = None, query: str = "", max_paths: int = 256,
        context: Mapping[str, str] | None = None,
        budget: int | None = None, overhead: Callable[[Evidence, int], int] | None = None,
    ) -> tuple[tuple[FactEvidence, ...], ...]:
        """沿同空间的主体与字符串值遍历，只交付条件相容且能整条放入预算的路径。"""
        if isinstance(predicates, str) or not predicates:
            raise ValueError("Expected a nonempty sequence of fact hops")
        if type(max_paths) is not int or max_paths < 1:
            raise ValueError("Invalid fact path limit")
        if budget is not None and (type(budget) is not int or budget < 1):
            raise ValueError("Fact path budget must be positive")
        hops = tuple(step if isinstance(step, FactHop) else FactHop(step) for step in predicates)
        route = tuple(FactHop(self.predicates.canonical(hop.predicate), hop.reverse) for hop in hops)
        # 主体解析期间有异步读取。固定本次请求的上下文，避免同一个路径使用两份条件。
        context = None if context is None else MappingProxyType(dict(context))
        at = valid_at or utcnow()
        if at.utcoffset() is None or (known_at is not None and known_at.utcoffset() is None):
            raise ValueError("Fact query time requires a timezone")
        spaces = access.read_spaces
        if allowed_refs is not None:
            spaces = spaces.intersection(ref.space for ref in allowed_refs if isinstance(ref, MemoryRef))
        if not spaces:
            return ()
        async with engine.request():
            session = RecallSession(
                engine, access, query, maxsize, maxsize, allowed_refs, at, known_at is not None, attributes=context,
            )
            history = None if known_at is None else await self._history(
                session, spaces, known_at, frozenset(step.predicate for step in route)
            )
            frontier: dict[tuple[SpaceRef, str], list[tuple[tuple[Ref, ...], dict[str, str]]]] = {
                (space, subject): [((), {})] for space in sorted(spaces, key=lambda s: s.space_id)
            }
            records: dict[Ref, MemoryRecord] = {}
            evidence: dict[Ref, Evidence] = {}
            for depth, step in enumerate(route):
                batch: dict[Ref, MemoryRecord] = {}
                grouped: dict[SpaceRef, set[str]] = {}
                for space, key in frontier:
                    grouped.setdefault(space, set()).add(key)
                for space, keys in grouped.items():
                    batch.update(await self._hop_records(session, space, keys, step, history))
                if context is not None:
                    batch = {
                        ref: row for ref, row in batch.items()
                        if fact_applies(row, context)
                    }
                if not batch:
                    return ()
                records.update(batch)
                found = await session.resolve(tuple(Candidate(ref, 0.0, "fact") for ref in batch))
                evidence.update((hit.ref, hit) for hit in found)
                last = depth == len(route) - 1
                if last:
                    # 读取末端时上游可能被撤回。所有节点在同一轮复核，断链时整条丢弃。
                    checked = await session.finalize(await session.eligible(tuple(evidence.values())))
                    selected = self._select(records, checked, context)
                else:
                    selected = self._select(batch, await session.eligible(found), context)
                active = {hit.ref: hit for hit in selected}
                pending: dict[tuple[SpaceRef, str], list[tuple[tuple[Ref, ...], dict[str, str]]]] = {}
                paths: list[tuple[Ref, ...]] = []
                for hit in selected:
                    if hit.ref not in batch:
                        continue
                    value = batch[hit.ref].claims[0].value
                    origin, destination = (value, hit.subject) if step.reverse else (hit.subject, value)
                    if not isinstance(origin, str) or (not last and not isinstance(destination, str)):
                        continue
                    conditions = fact_conditions(batch[hit.ref])
                    for prefix, inherited in frontier.get((hit.ref.space, origin), ()):
                        # 某一跳未声明的条件仍可约束后续跳。
                        if any(inherited.get(key, expected) != expected for key, expected in conditions.items()):
                            continue
                        if last and any(ref not in active for ref in prefix):
                            continue
                        if len(paths) == max_paths:
                            raise FactPathLimitExceeded("Fact path limit exceeded")
                        paths.append((*prefix, hit.ref))
                        if not last and isinstance(destination, str):
                            pending.setdefault((hit.ref.space, destination), []).append(
                                (paths[-1], {**inherited, **conditions})
                            )
                if not pending:
                    break
                frontier = pending
            # 只将完整路径上的最终证据与同一精确版本的断言结合。多条路径共用的节点只构造一次。
            results = {}
            for ref in dict.fromkeys(ref for path in paths for ref in path):
                row, hit = records[ref], active[ref]
                claim, = row.claims
                results[ref] = FactEvidence(
                    **{f.name: getattr(hit, f.name) for f in fields(Evidence)},
                    predicate=claim.predicate, value=claim.value,
                    conditions=dict(fact_conditions(row)),
                )
            delivered = tuple(tuple(results[ref] for ref in path) for path in paths)
            if budget is None:
                return delivered
            # 预算在版本和冲突复核之后计费。共享节点若在两条结果中出现，两次展示都计费。
            request = replace(session.request, budget=budget, overhead=overhead)
            selected_paths: list[tuple[FactEvidence, ...]] = []
            remaining = budget
            position = 0
            for path in delivered:
                cost = sum(request.cost(hit, i) for i, hit in enumerate(path, position))
                if cost <= remaining:
                    selected_paths.append(path)
                    remaining -= cost
                    position += len(path)
            return tuple(selected_paths)

    async def _hop_records(
        self, session: RecallSession, space: SpaceRef, keys: set[str], step: FactHop,
        history: dict[tuple[SpaceRef, str], dict[str, dict[Ref, MemoryRecord]]] | None,
    ) -> dict[Ref, MemoryRecord]:
        """反向匹配只用于找到主体，冲突解析仍需要这些主体的全部候选。"""
        predicate = step.predicate
        if history is not None:
            subjects = history.get((space, predicate), {})
            if step.reverse:
                keys = {
                    subject for subject, rows in subjects.items()
                    if any(isinstance(row.claims[0].value, str) and row.claims[0].value in keys
                           for row in rows.values())
                }
            return {ref: row for subject in sorted(keys) for ref, row in subjects.get(subject, {}).items()}
        if step.reverse:
            targets: set[str] = set()
            for value in sorted(keys):
                rows = await self._claim_records(session, space, ClaimQuery(predicate, text_value=value))
                targets.update(row.subject for row in rows)
            keys = targets
        batch: dict[Ref, MemoryRecord] = {}
        for subject in sorted(keys):
            rows = await self._claim_records(session, space, ClaimQuery(predicate, subject))
            batch.update((row.ref, row) for row in rows)
        return batch

    async def _claim_records(
        self, session: RecallSession, space: SpaceRef, condition: ClaimQuery,
    ) -> list[MemoryRecord]:
        """在有效范围内回查完整冲突候选，键和数据类型都以精确版本的断言为准。"""
        store = session.engine.store
        access = session.request.access.narrow((space,))
        rows = []
        for predicate in self.predicates.spellings(condition.predicate):
            search = replace(condition, predicate=predicate)
            refs = await store.search_claims(access, search, limit=maxsize)
            for ref in refs:
                if ref.space != space or not session.permits(ref):
                    continue
                row = await store.record(ref)
                if (row and row.layer == "fact" and len(row.claims) == 1
                        and row.claims[0].predicate == predicate
                        and (condition.subject is None or row.subject == condition.subject)
                        and (condition.text_value is None or row.claims[0].value == condition.text_value)):
                    rows.append(self.predicates.normalize(row))
        return sorted(rows, key=lambda row: row.ref.memory_id)

    def _select(
        self, records: dict[Ref, MemoryRecord], checked: Sequence[Evidence], context: Mapping[str, str] | None,
    ) -> tuple[Evidence, ...]:
        """只让策略比较同空间、主体、谓词下已通过当前读取核验的记录。"""
        selected = select_visible_facts([records[hit.ref] for hit in checked], self.resolver, context=context)
        return tuple(hit for hit in checked if hit.ref in selected)

    async def _history(
        self, session: RecallSession, spaces: frozenset[SpaceRef], known_at: datetime, predicates: frozenset[str],
    ) -> dict[tuple[SpaceRef, str], dict[str, dict[Ref, MemoryRecord]]]:
        """对每个空间只重放一次，按路径所需的谓词建立请求内索引。"""
        engine = session.engine
        index: dict[tuple[SpaceRef, str], dict[str, dict[Ref, MemoryRecord]]] = {}
        for space in sorted(spaces, key=lambda s: s.space_id):
            heads: set[Ref] = set()
            offset = 0
            while batch := await engine.store.changes(space, offset, 256):
                for event in batch:
                    if event.occurred_at > known_at:
                        continue
                    if event.previous_ref:
                        heads.discard(event.previous_ref)
                    heads.add(event.object_ref)
                offset = batch[-1].seq

            async def visible(ref: Ref) -> bool:
                if ref not in heads:
                    return False
                if isinstance(ref, SourceRef):
                    return True
                row = await engine.store.record(ref)
                if not row or row.withdrawn:
                    return False
                dependencies: tuple[Ref, ...] = (*row.parents, *row.sources)
                for dep in dependencies:
                    if not await visible(dep):
                        return False
                return True

            for ref in sorted((r for r in heads if isinstance(r, MemoryRef)), key=lambda r: r.memory_id):
                if not session.permits(ref):
                    continue
                row = await engine.store.record(ref)
                if not row or row.layer != "fact" or len(row.claims) != 1:
                    continue
                literal = row.claims[0].predicate
                predicate = self.predicates.canonical(literal)
                if predicate in predicates and await visible(ref):
                    index.setdefault((space, predicate), {}).setdefault(row.subject, {})[ref] = (
                        self.predicates.normalize(row)
                    )
        return index
