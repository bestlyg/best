"""按显式更正、条件和业务生效时间解析事实冲突。"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from graphlib import CycleError, TopologicalSorter

from ...models import MemoryRecord, MemoryRef, SpaceRef
from .contracts import Relation, fact_conditions


class ConflictResolver(ABC):
    """从同空间、主体、谓词的已核验版本中选择。"""

    def select_applicable(
        self, facts: Sequence[MemoryRecord], *, context: Mapping[str, str] | None,
    ) -> set[MemoryRef]:
        """处理请求中适用的事实。默认仅在相同条件的组内处理冲突。"""
        groups: dict[frozenset[tuple[str, str]], list[MemoryRecord]] = {}
        for row in facts:
            groups.setdefault(frozenset(fact_conditions(row).items()), []).append(row)
        selected: set[MemoryRef] = set()
        for group in groups.values():
            keep = self.select(group)
            if not keep <= {row.ref for row in group}:
                raise ValueError("Conflict resolver expanded the candidate set")
            selected.update(keep)
        return selected

    @abstractmethod
    def select(self, facts: Sequence[MemoryRecord]) -> set[MemoryRef]:
        """从适用条件完全相同的一组事实中选择。未解决的矛盾可以同时保留。"""


def select_visible_facts(
    facts: Sequence[MemoryRecord], resolver: ConflictResolver, *, context: Mapping[str, str] | None = None,
) -> set[MemoryRef]:
    """在已核验版本内按同空间、主体和谓词消解冲突。"""
    groups: dict[tuple[SpaceRef, str, str], list[MemoryRecord]] = {}
    for row in facts:
        key = (row.ref.space, row.subject, row.claims[0].predicate)
        groups.setdefault(key, []).append(row)
    selected: set[MemoryRef] = set()
    for group in groups.values():
        keep = resolver.select_applicable(group, context=context)
        if not keep <= {row.ref for row in group}:
            raise ValueError("Conflict resolver expanded the candidate set")
        selected.update(keep)
    return selected


class ExplicitCorrections(ConflictResolver):
    """应用明确的版本边，或以带引文的旧值匹配较早的事实。"""

    def select(self, facts):
        retained = {item.ref for item in facts}
        corrections: dict[MemoryRef, set[MemoryRef]] = {}
        for item in facts:
            claim = item.claims[0]
            targets = {
                MemoryRef(item.ref.space, key, version) for kind, key, version in claim.qualifiers.get("links", [])
                if kind in (Relation.CORRECTS, Relation.INVALIDATES, Relation.SUPERSEDES)
            } & retained
            before = item.effective_from
            previous = claim.qualifiers.get("corrects_value")
            if previous is not None and before is not None:
                # 只匹配同组的较早声明。更正之后重新采用旧值，仍是一条独立的新声明。
                targets.update(
                    other.ref for other in facts if other.effective_from is not None
                    and other.effective_from < before and other.claims[0].value == previous
                )
            if targets:
                corrections[item.ref] = targets
        superseded = set().union(*corrections.values())
        if corrections.keys().isdisjoint(superseded):
            return retained - superseded
        try:
            TopologicalSorter(corrections).prepare()
        except CycleError:
            component = _correction_components(corrections)
            return retained - {
                target for source, targets in corrections.items() for target in targets
                if component[source] != component[target]
            }
        return retained - superseded


def _correction_components(corrections: Mapping[MemoryRef, set[MemoryRef]]) -> dict[MemoryRef, MemoryRef]:
    """按逆向可达性标识循环内的版本，避免深层更正历史耗尽调用栈。"""
    incoming = {ref: set() for ref in corrections}
    for source, targets in corrections.items():
        for target in targets:
            incoming.setdefault(target, set()).add(source)
    visited: set[MemoryRef] = set()
    finished: list[MemoryRef] = []
    for root in incoming:
        if root in visited:
            continue
        visited.add(root)
        pending = [(root, iter(corrections.get(root, ())))]
        while pending:
            ref, children = pending[-1]
            child = next(children, None)
            if child is None:
                finished.append(ref)
                pending.pop()
            elif child not in visited:
                visited.add(child)
                pending.append((child, iter(corrections.get(child, ()))))

    components: dict[MemoryRef, MemoryRef] = {}
    for root in reversed(finished):
        if root in components:
            continue
        components[root] = root
        connected = [root]
        while connected:
            for ref in incoming[connected.pop()]:
                if ref not in components:
                    components[ref] = root
                    connected.append(ref)
    return components


@dataclass(frozen=True, slots=True)
class LatestFactConfig:
    """宿主指定整体取单值的谓词，或按 JSON 对象中稳定的业务键分别取单值。"""

    predicates: tuple[str, ...] = ()
    key_fields: dict[str, str] = field(default_factory=dict)
    prefer_specific: bool = False

    def __post_init__(self):
        if (not isinstance(self.predicates, (list, tuple)) or not isinstance(self.key_fields, dict)
                or not (self.predicates or self.key_fields)
                or any(not isinstance(p, str) or not p.strip()
                       for p in (*self.predicates, *self.key_fields, *self.key_fields.values()))
                or set(self.predicates).intersection(self.key_fields)):
            raise ValueError("Expected distinct single-valued and keyed fact predicates")
        if type(self.prefer_specific) is not bool:
            raise ValueError("Expected a boolean specific-condition preference")
        object.__setattr__(self, "predicates", tuple(self.predicates))
        object.__setattr__(self, "key_fields", dict(self.key_fields))


class LatestEffective(ExplicitCorrections):
    """先处理显式纠正，再从仍有效的单值事实中保留最新起点，并列及无日期的依据不猜测。"""

    def __init__(self, config: LatestFactConfig):
        self.config = config

    def select_applicable(
        self, facts: Sequence[MemoryRecord], *, context: Mapping[str, str] | None,
    ) -> set[MemoryRef]:
        """有显式上下文时，按单值属性或项目保留条件集合中的极大项。"""
        selected = super().select_applicable(facts, context=context)
        if not self.config.prefer_specific or context is None or not facts:
            return selected
        predicate = facts[0].claims[0].predicate
        key = self.config.key_fields.get(predicate)
        if key is None and predicate not in self.config.predicates:
            return selected
        kept = [row for row in facts if row.ref in selected]
        items = (kept,) if key is None else self._by_key(kept, key).values()
        result: set[MemoryRef] = set()
        for item in items:
            conditions = {row.ref: frozenset(fact_conditions(row).items()) for row in item}
            # 条件较多但互不包含的两个事实都保留，避免替宿主猜测条件优先级。
            condition_sets = set(conditions.values())
            result.update(
                ref for ref, required in conditions.items() if not any(required < other for other in condition_sets)
            )
        return result

    def select(self, facts: Sequence[MemoryRecord]) -> set[MemoryRef]:
        if not facts:
            return set()
        predicate = facts[0].claims[0].predicate
        key = self.config.key_fields.get(predicate)
        if key is None:
            return self._latest(facts) if predicate in self.config.predicates else super().select(facts)

        # 先分组再应用纠正。同一用户的一项偏好不能覆盖另一项，缺键时也不能合并为匿名组。
        return {ref for group in self._by_key(facts, key).values() for ref in self._latest(group)}

    @staticmethod
    def _by_key(facts: Sequence[MemoryRecord], key: str) -> dict[str, list[MemoryRecord]]:
        """按断言值中的稳定项目键分组。"""
        groups: dict[str, list[MemoryRecord]] = {}
        for row in facts:
            value = row.claims[0].value
            item = value.get(key) if isinstance(value, dict) else None
            if not isinstance(item, str) or not item.strip():
                raise ValueError("Expected a nonempty string key in a structured fact")
            groups.setdefault(item, []).append(row)
        return groups

    def _latest(self, facts: Sequence[MemoryRecord]) -> set[MemoryRef]:
        retained = super().select(facts)
        dated = {row.ref: row.effective_from for row in facts
                 if row.ref in retained and row.effective_from is not None}
        if dated:
            latest = max(dated.values())
            retained.difference_update(ref for ref, start in dated.items() if start < latest)
        return retained
