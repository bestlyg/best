"""可追溯事实、语义边和查询证据的数据契约。"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime
from enum import StrEnum
import json
from types import MappingProxyType
from typing import cast

from ...models import Claim, Evidence, JSON, MemoryRecord, MemoryRef, Revision, Source, SourceRef, SourceSelector, identity


PROFILE_RELATIONS = ("change", "exception", "conflict")


def validate_predicate_aliases(aliases: Mapping[str, str]) -> dict[str, str]:
    """冻结宿主的关系键映射，同义写法必须直接指向规范键。"""
    if not isinstance(aliases, Mapping) or any(
        not isinstance(name, str) or not name.strip() for pair in aliases.items() for name in pair
    ):
        raise ValueError("Expected nonempty fact predicate aliases and canonical names")
    if any(aliases.get(canonical, canonical) != canonical for canonical in aliases.values()):
        raise ValueError("Fact predicate aliases must point directly to canonical names")
    return dict(aliases)


@dataclass(frozen=True, slots=True)
class FactPredicates:
    """宿主声明同义谓词，让事实读取、补查和组装共享关系键。"""

    aliases: Mapping[str, str] = field(default_factory=dict)
    _variants: Mapping[str, tuple[str, ...]] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        aliases = validate_predicate_aliases(self.aliases)
        groups: dict[str, list[str]] = {}
        for alias, canonical in sorted(aliases.items()):
            if alias != canonical:
                groups.setdefault(canonical, []).append(alias)
        variants = {canonical: (canonical, *names) for canonical, names in groups.items()}
        object.__setattr__(self, "aliases", MappingProxyType(aliases))
        object.__setattr__(self, "_variants", MappingProxyType(variants))

    def canonical(self, predicate: str) -> str:
        """将宿主已声明的写法收敛到规范谓词。"""
        return self.aliases.get(predicate, predicate)

    def spellings(self, predicate: str) -> tuple[str, ...]:
        """列出需要从存储查询的精确字面键。"""
        key = self.canonical(predicate)
        return self._variants.get(key, (key,))

    def normalize(self, row: MemoryRecord) -> MemoryRecord:
        """仅转换单断言事实的比较键，保留原文、来源、版本和业务时间。"""
        claim, = row.claims
        predicate = self.canonical(claim.predicate)
        return row if claim.predicate == predicate else replace(row, claims=(replace(claim, predicate=predicate),))


def validate_condition_aliases(
    aliases: Mapping[str, Mapping[str, str]], keys: tuple[str, ...],
) -> dict[str, dict[str, str]]:
    """同一条件键下的原文值直接映射到宿主提供的规范值。"""
    if not isinstance(aliases, Mapping) or not aliases.keys() <= set(keys):
        raise ValueError("Fact condition aliases require configured condition keys")
    for mapping in aliases.values():
        if not isinstance(mapping, Mapping) or not mapping or any(
            not isinstance(value, str) or not value.strip() for pair in mapping.items() for value in pair
        ):
            raise ValueError("Expected nonempty fact condition aliases and canonical values")
        if any(mapping.get(canonical, canonical) != canonical for canonical in mapping.values()):
            raise ValueError("Fact condition aliases must point directly to canonical values")
    return {key: dict(mapping) for key, mapping in aliases.items()}


def canonical_fact_conditions(
    conditions: Mapping[str, str], aliases: Mapping[str, Mapping[str, str]],
) -> dict[str, str]:
    """只归并已有依据的条件值，未列入宿主映射的值原样保留。"""
    return {key: aliases.get(key, {}).get(value, value) for key, value in conditions.items()}


def fact_conditions(record: MemoryRecord) -> Mapping[str, str]:
    """读取单断言事实的适用条件，未声明条件时可用于任意上下文。"""
    return cast(dict[str, str], record.claims[0].qualifiers.get("conditions", {}))


def fact_applies(record: MemoryRecord, context: Mapping[str, str]) -> bool:
    """所有已声明条件均被本次请求明确满足时，事实才适用。"""
    return all(context.get(key) == value for key, value in fact_conditions(record).items())


def parse_condition_values(proposal: object, keys: tuple[str, ...]) -> dict[str, str]:
    """核对模型返回的条件字段，只保留明确给出的值。调用方还须复核原文。"""
    if (not isinstance(proposal, dict) or proposal.keys() != set(keys)
            or any(value is not None and (not isinstance(value, str) or not value.strip())
                   for value in proposal.values())):
        raise ValueError("Invalid fact conditions")
    return {key: cast(str, proposal[key]) for key in keys if proposal[key] is not None}


def source_participant(source: Source, locator_key: str | None) -> str | None:
    """使用宿主指定的稳定身份字段，缺少该字段时不回退到显示名。"""
    value = source.speaker if locator_key is None else source.locator.get(locator_key)
    return value if isinstance(value, str) and value.strip() else None


def profile_source_key(ref: SourceRef) -> str:
    """画像关系在已收窄空间内使用完整的原始来源版本作为检索键。"""
    return identity(ref.connection_id, ref.source_id, ref.source_version)


class Relation(StrEnum):
    """语义边只描述陈述之间的关系，来源依赖另由 sources/parents 表达。"""

    SUPPORTS = "supports"
    CONTRADICTS = "contradicts"
    SUPERSEDES = "supersedes"
    CORRECTS = "corrects"
    REFINES = "refines"
    INVALIDATES = "invalidates"


@dataclass(frozen=True, slots=True)
class FactLink:
    """关联同空间内的一个精确事实版本。"""

    relation: Relation
    target: MemoryRef


@dataclass(frozen=True, slots=True)
class MemoryAtom:
    """一个版本只发布一个事实，分别记录原文时间、业务有效期和依据。"""

    ref: MemoryRef
    subject: str
    predicate: str
    value: JSON
    sources: tuple[SourceRef, ...] = ()
    parents: tuple[MemoryRef, ...] = ()
    valid_from: datetime | None = None
    valid_until: datetime | None = None
    links: tuple[FactLink, ...] = ()
    source_selectors: tuple[SourceSelector, ...] = ()
    speaker: str | None = None
    conditions: Mapping[str, str] = field(default_factory=dict)
    occurred_at: datetime | None = field(default=None, kw_only=True)
    corrects_value: JSON = field(default=None, kw_only=True)

    def __post_init__(self):
        if not isinstance(self.conditions, Mapping) or any(
            not isinstance(part, str) or not part.strip()
            for entry in self.conditions.items() for part in entry
        ):
            raise ValueError("Expected nonempty string names and values for fact conditions")
        object.__setattr__(self, "conditions", dict(self.conditions))

    def revision(self, operation_id: str) -> Revision:
        """复用语义库的版本、声明与证据事务，不引入平行事实库。"""
        if not self.subject.strip() or not self.predicate.strip():
            raise ValueError("Fact requires a subject and predicate")
        edges: list[JSON] = []
        for link in self.links:
            if link.target.space != self.ref.space or link.target == self.ref:
                raise ValueError("Invalid fact link")
            edges.append([link.relation.value, link.target.memory_id, link.target.version])
        body = json.dumps(self.value, ensure_ascii=False, sort_keys=True, allow_nan=False)
        content = f"{self.subject} · {self.predicate} = {body}"
        qualifiers: dict[str, JSON] = {"links": edges}
        if self.corrects_value is not None:
            if self.valid_from is None or self.corrects_value == self.value:
                raise ValueError("A value correction requires an effective date and a different previous value")
            qualifiers["corrects_value"] = self.corrects_value
        if self.conditions:
            conditions: dict[str, JSON] = dict(self.conditions)
            qualifiers["conditions"] = conditions
            content += "\nConditions: " + json.dumps(conditions, ensure_ascii=False, sort_keys=True)
        record = MemoryRecord(
            self.ref, "fact", self.predicate, self.subject,
            self.subject if self.speaker is None else self.speaker, self.occurred_at,
            content, self.sources, self.parents,
            claims=(Claim(self.predicate, self.value, qualifiers),),
            effective_from=self.valid_from, effective_until=self.valid_until, source_selectors=self.source_selectors,
        )
        return Revision(record, self.ref.version - 1, operation_id)


@dataclass(frozen=True, slots=True)
class FactHop:
    """指定一个谓词的遍历方向。反向从精确字符串值找到主体。"""

    predicate: str
    reverse: bool = False

    def __post_init__(self):
        if not isinstance(self.predicate, str) or not self.predicate.strip() or type(self.reverse) is not bool:
            raise ValueError("Expected a nonempty fact predicate and boolean direction")


@dataclass(frozen=True, slots=True, kw_only=True)
class FactEvidence(Evidence):
    """在最终可交付的证据上保留 JSON 值与业务时间，不暴露未核验的关联目标。"""

    predicate: str
    value: JSON = field(hash=False)
    conditions: Mapping[str, str] = field(default_factory=dict, hash=False)


def path_assertions(path: tuple[FactEvidence, ...]):
    """多个出处可以证明同一组断言。保留空间、值的 JSON 类型、有效期和条件的区别。"""
    return tuple(
        (hit.ref.space, hit.subject, hit.predicate, json.dumps(hit.value, sort_keys=True),
         hit.valid_from, hit.valid_until, frozenset(hit.conditions.items()))
        for hit in path
    )
