"""按宿主规则为一次模型调用组装上下文，规则及会话由宿主持有。"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from contextlib import nullcontext
from dataclasses import dataclass, field
from datetime import datetime
from enum import IntEnum
from sys import maxsize
from typing import TYPE_CHECKING

from ..models import Evidence, MemoryRef, ReadScope, Ref, SourceQuery, SourceRef, SpaceRef, TextSpan, utcnow
from ..recall_session import RecallSession, RecallTrace
from ..text import project_spans

if TYPE_CHECKING:
    from ..engine import MemoryEngine
    from ..ports import RecallStrategy
    from .views.view import MemoryView


class Lifetime(IntEnum):
    """生效范围和同键覆盖顺序，短期覆盖长期。"""

    PERSISTENT = 0
    SESSION = 1
    REQUEST = 2


@dataclass(frozen=True, slots=True)
class CurrentMemory:
    """每次组装时在请求范围内解析的记忆标识，不固定修订号。"""

    space: SpaceRef
    memory_id: str


@dataclass(frozen=True, slots=True)
class ContextRequest:
    """可信宿主给出本次请求、会话和任务；data 供业务视图策略解释。"""

    request_id: str
    query: str
    session_id: str | None = None
    task: str | None = None
    data: object = None
    attributes: Mapping[str, str] | None = field(default=None, kw_only=True)

    def __post_init__(self) -> None:
        if not self.request_id:
            raise ValueError("Missing context request identity")


@dataclass(frozen=True, slots=True)
class InjectionRule:
    """由宿主或目录策略选出的规则；owner 绑定短期作用域，时间窗采用左闭右开。"""

    key: str
    target: str | CurrentMemory | SourceQuery | SourceRef
    lifetime: Lifetime = Lifetime.PERSISTENT
    owner: str | None = None
    task: str | None = None
    on_recall_hit: bool = False
    required: bool = False
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    source_spans: tuple[TextSpan, ...] = ()

    def __post_init__(self) -> None:
        if not self.key or not isinstance(self.lifetime, Lifetime):
            raise ValueError("Invalid injection rule")
        if ((self.lifetime == Lifetime.PERSISTENT and self.owner is not None)
                or (self.lifetime != Lifetime.PERSISTENT and not self.owner)):
            raise ValueError("Invalid rule owner for lifetime")
        if not isinstance(self.target, (str, CurrentMemory, SourceQuery, SourceRef)) or self.target == "":
            raise ValueError("Invalid injection target")
        if (not isinstance(self.source_spans, tuple)
                or any(not isinstance(span, TextSpan) for span in self.source_spans)
                or (self.source_spans and not isinstance(self.target, SourceRef))):
            raise ValueError("Injection spans require an exact source version")
        if self.on_recall_hit and not isinstance(self.target, CurrentMemory):
            raise ValueError("Recall trigger requires a memory target")
        if any(t is not None and t.utcoffset() is None for t in (self.starts_at, self.ends_at)):
            raise ValueError("Rule time must have a timezone")
        if self.starts_at and self.ends_at and self.starts_at >= self.ends_at:
            raise ValueError("Invalid rule time window")

    def matches(self, request: ContextRequest, now: datetime) -> bool:
        """先按作用域、任务和时间过滤，再在已命中的规则间消解冲突。"""
        return (
            (self.lifetime != Lifetime.REQUEST or self.owner == request.request_id)
            and (self.lifetime != Lifetime.SESSION or self.owner == request.session_id)
            and (self.task is None or self.task == request.task)
            and (self.starts_at is None or self.starts_at <= now)
            and (self.ends_at is None or now < self.ends_at)
        )


@dataclass(frozen=True, slots=True)
class ContextItem:
    """一个规则注入的正文与出处；固定文案由宿主提供，evidence 为空。"""

    key: str
    text: str
    evidence: Evidence | None = None


@dataclass(frozen=True, slots=True)
class MissingInjection:
    """已命中但无法完整交付的规则及原因，required 表示宿主需要处理。"""

    key: str
    reason: str
    required: bool


@dataclass(frozen=True, slots=True)
class ResolvedContext:
    """本次模型调用可用的有序内容，以及未满足的规则。"""

    items: tuple[ContextItem, ...]
    missing: tuple[MissingInjection, ...]


async def resolve_context(
    engine: MemoryEngine,
    access: ReadScope,
    request: ContextRequest,
    rules: Sequence[InjectionRule],
    budget: int,
    *,
    view: MemoryView | None = None,
    allowed_refs: frozenset[Ref] | None = None,
    trace: RecallTrace | None = None,
) -> ResolvedContext:
    """按独立注入规则解析一次请求的上下文，可选用 MemoryView 进一步限定可见范围。"""
    now = utcnow()
    active = [rule for rule in rules if rule.matches(request, now)]
    if view is not None:
        with trace.measure("context.targets") if trace is not None else nullcontext():
            refs = await view.references(view.search_path, query=request.query) if any(
                isinstance(rule.target, CurrentMemory) for rule in active
            ) else frozenset()
            visible = {CurrentMemory(ref.space, ref.memory_id): ref for ref in refs if isinstance(ref, MemoryRef)}
        effective_allowed = view.allowed_refs if allowed_refs is None else (
            allowed_refs if view.allowed_refs is None else view.allowed_refs & allowed_refs
        )
        with trace.measure("context.compose") if trace is not None else nullcontext():
            return await _compose(
                view.engine, view.access, request, budget, active, visible, refs, effective_allowed, trace,
                strategy=view.recall_strategy(view.search_path),
            )
    with trace.measure("context.targets") if trace is not None else nullcontext():
        visible: dict[CurrentMemory, MemoryRef] = {}
        targets = {r.target for r in active if isinstance(r.target, CurrentMemory)}
        for target in targets:
            if target.space not in access.read_spaces or allowed_refs == frozenset():
                continue
            ref = await engine.store.current(MemoryRef(target.space, target.memory_id, 1))
            if ref is not None and access.permits(ref, allowed_refs):
                visible[target] = ref
    with trace.measure("context.compose") if trace is not None else nullcontext():
        return await _compose(engine, access, request, budget, active, visible, allowed_refs, allowed_refs, trace)


async def resolve_injections(
    engine: MemoryEngine, access: ReadScope, request: ContextRequest, rules: Sequence[InjectionRule],
    budget: int, *, allowed_refs: frozenset[Ref] | None = None, trace: RecallTrace | None = None,
) -> ResolvedContext:
    """无目录时按规则点查当前版本，召回触发和实时来源共用请求范围及可选白名单。"""
    return await resolve_context(engine, access, request, rules, budget, allowed_refs=allowed_refs, trace=trace)


async def _compose(
    engine: MemoryEngine, access: ReadScope, request: ContextRequest, budget: int,
    active: Sequence[InjectionRule], visible: dict[CurrentMemory, MemoryRef],
    recall_refs: frozenset[Ref] | None, allowed_refs: frozenset[Ref] | None, trace: RecallTrace | None,
    *, strategy: RecallStrategy | None = None,
) -> ResolvedContext:
    """按触发、优先级和预算统一组装，所有证据仍由引擎回读。"""
    if type(budget) is not int or budget < 0:
        raise ValueError("Context budget must be nonnegative")
    hits = set()
    if visible and any(rule.on_recall_hit for rule in active):
        with trace.measure("context.trigger_recall") if trace is not None else nullcontext():
            ranked = await engine.recall(access, request.query, maxsize, allowed_refs=recall_refs,
                                         attributes=request.attributes, strategy=strategy)
        hits = {item.ref for item in ranked}

    groups: dict[str, list[InjectionRule]] = {}
    for rule in active:
        if rule.on_recall_hit and isinstance(rule.target, CurrentMemory) and visible.get(rule.target) not in hits:
            continue
        groups.setdefault(rule.key, []).append(rule)
    winners = []
    for key, group in groups.items():
        lifetime = max(rule.lifetime for rule in group)
        winning = [rule for rule in group if rule.lifetime == lifetime]
        if len(winning) != 1:
            raise ValueError(f"Ambiguous injection rule: {key}")
        winners.append(winning[0])

    winners.sort(key=lambda r: not r.required)
    targets: dict[str, Ref | SourceQuery] = {}
    for rule in winners:
        if isinstance(rule.target, CurrentMemory) and rule.target in visible:
            targets[rule.key] = visible[rule.target]
        elif isinstance(rule.target, (SourceQuery, SourceRef)):
            targets[rule.key] = rule.target
    evidence = {}
    if targets:
        with trace.measure("context.read_evidence") if trace is not None else nullcontext():
            evidence = await RecallSession.read_groups(engine, access, request.query, targets, allowed_refs=allowed_refs)

    items: list[ContextItem] = []
    missing = []
    for rule in winners:
        target = rule.target
        if isinstance(target, str):
            batch = [ContextItem(rule.key, target)]
        else:
            selected = evidence.get(rule.key, ())
            if rule.source_spans and selected:
                # 使用限制已在全文上核验。任一区间超出原文时，整条规则不可交付。
                item, = selected
                selected = ((project_spans(item, rule.source_spans),)
                            if all(span.end_char <= len(item.text) for span in rule.source_spans) else ())
            batch = [ContextItem(rule.key, item.text, item) for item in selected]
        size = sum(len(item.text) for item in batch)
        if not batch or size > budget:
            missing.append(MissingInjection(rule.key, "budget" if batch else "unavailable", rule.required))
            continue
        budget -= size
        items.extend(batch)
    return ResolvedContext(tuple(items), tuple(missing))
