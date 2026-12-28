"""在原预算内交付与已选原文同源的成功示例。"""

from collections.abc import Sequence
from dataclasses import dataclass

from ...models import Evidence, MemoryRef, SourceRef
from ...ports import SemanticStore
from ...recall_session import CompositionDecision, RecallRequest
from ..retrieval.composition import EvidenceComposer


@dataclass(frozen=True, slots=True)
class ActionExampleCompositionConfig:
    """限制单次召回交付的同源成功示例数量上限，并可在交付示例后收紧冗余原文背景预算。"""

    max_examples: int = 1
    max_background_chars: int | None = None
    max_skills: int = 0
    max_background_chars_with_skills: int | None = None

    def __post_init__(self) -> None:
        if type(self.max_examples) is not int or self.max_examples < 1:
            raise ValueError("Action example limit must be a positive integer")
        if self.max_background_chars is not None and (
            type(self.max_background_chars) is not int or self.max_background_chars < 0
        ):
            raise ValueError("Background source character budget must be a nonnegative integer")
        if type(self.max_skills) is not int or self.max_skills < 0:
            raise ValueError("Action skill limit must be a nonnegative integer")
        if self.max_background_chars_with_skills is not None and (
            type(self.max_background_chars_with_skills) is not int
            or self.max_background_chars_with_skills < 0
        ):
            raise ValueError("Skill-gated background source character budget must be a nonnegative integer")


class ActionExampleComposer(EvidenceComposer):
    """按排名在首条同源原文的位置放入最多 max_examples 个成功示例，按配置保留或替换原文。"""

    def __init__(
        self,
        delegate: EvidenceComposer,
        *,
        replace_sources: bool,
        max_examples: int = 1,
        max_background_chars: int | None = None,
        max_skills: int = 0,
        max_background_chars_with_skills: int | None = None,
    ) -> None:
        config = ActionExampleCompositionConfig(
            max_examples=max_examples,
            max_background_chars=max_background_chars,
            max_skills=max_skills,
            max_background_chars_with_skills=max_background_chars_with_skills,
        )
        self.delegate = delegate
        self.replace_sources = replace_sources
        self.max_examples = config.max_examples
        self.max_background_chars = config.max_background_chars
        self.max_skills = config.max_skills
        self.max_background_chars_with_skills = config.max_background_chars_with_skills

    async def compose(self, request: RecallRequest, ranked: Sequence[Evidence]) -> tuple[Evidence, ...]:
        selected = tuple(await self.delegate.compose(request, ranked))
        current = list(selected)
        observe = request.composition
        attempt = None
        delivered_skills = sum(1 for item in current if item.layer == "skill")
        if self.max_skills > 0:
            skill_candidates = [
                item for item in ranked
                if item.layer == "skill" and isinstance(item.ref, MemoryRef)
                and not (item.spans or item.delivery_group or item.request_only)
            ][: self.max_skills]
            if skill_candidates:
                skill_refs = {item.ref for item in skill_candidates}
                rest = [item for item in current if item.ref not in skill_refs]
                pinned: list[Evidence] = []
                for skill in skill_candidates:
                    trial = [*pinned, skill, *rest]
                    while len(trial) > request.limit or sum(request.cost(x, i) for i, x in enumerate(trial)) > request.budget:
                        # 优先从尾部裁剪原始来源，避免覆盖已选技能或示例。
                        drop_idx = next(
                            (idx for idx in range(len(rest) - 1, -1, -1) if isinstance(rest[idx].ref, SourceRef)),
                            None,
                        )
                        if drop_idx is None:
                            trial = []
                            break
                        rest.pop(drop_idx)
                        trial = [*pinned, skill, *rest]
                    if trial:
                        pinned.append(skill)
                if pinned:
                    current = [*pinned, *rest]
                    selected = tuple(current)
                    delivered_skills = sum(1 for item in current if item.layer == "skill")
        delivered_examples = sum(1 for item in selected if item.layer == "example")
        if delivered_examples >= self.max_examples:
            return selected
        if not any(item.layer == "example" and isinstance(item.ref, MemoryRef) for item in ranked):
            return selected
        has_originals = any(
            isinstance(item.ref, SourceRef) and not (item.spans or item.delivery_group or item.request_only)
            for item in current
        )
        full = not self.replace_sources and len(current) >= request.limit
        if observe is None and (not has_originals or full):
            return selected
        budget = request.budget
        spent = (sum(request.cost(item, i) for i, item in enumerate(current))
                 if self.replace_sources or observe is not None else 0)
        if self.replace_sources:
            budget = min(budget, spent)
        attempt = (request.next_composition_attempt()
                   if observe is not None and request.next_composition_attempt else None)
        delivered_refs = {item.ref for item in current}
        for rank, example in enumerate(ranked, 1):
            if delivered_examples >= self.max_examples:
                break
            if (example.layer != "example" or not isinstance(example.ref, MemoryRef)
                    or example.spans or example.delivery_group or example.request_only
                    or example.ref in delivered_refs):
                continue
            originals = {item.ref: index for index, item in enumerate(current)
                         if isinstance(item.ref, SourceRef)
                         and not (item.spans or item.delivery_group or item.request_only)}
            full = not self.replace_sources and len(current) >= request.limit
            positions = {originals[source] for source in example.sources if source in originals}
            if not positions or full:
                if observe is not None:
                    observe(CompositionDecision(rank, example.layer, 1,
                                                "example_source_unavailable" if not positions else "item_limit",
                                                max(0, budget - spent),
                                                attempt=attempt), example.ref)
                continue
            first = min(positions)
            removed = positions if self.replace_sources else set()
            composed = (*current[:first], example,
                        *(item for i, item in enumerate(current[first:], first) if i not in removed))
            costs = [request.cost(item, i) for i, item in enumerate(composed)]
            cost = sum(costs)
            example_cost = costs[first]
            if cost > budget:
                if observe is not None:
                    observe(CompositionDecision(rank, example.layer, 1, "character_budget",
                                                max(0, budget - cost + example_cost), example_cost,
                                                attempt=attempt), example.ref)
                continue
            if observe is not None:
                remaining = request.budget - cost
                for i in sorted(removed):
                    item = current[i]
                    observe(CompositionDecision(i + 1, item.layer, 1, "example_replaced_source", remaining,
                                                request.cost(item, i), attempt=attempt), item.ref)
                observe(CompositionDecision(rank, example.layer, 1, "selected", remaining,
                                            example_cost, attempt=attempt), example.ref)
            current = list(composed)
            spent = cost
            delivered_examples += 1
            delivered_refs.add(example.ref)
        if delivered_skills > 0 and delivered_examples > 0:
            # 通用技能与成功示例均已命中时，将示例紧随技能前置，避免被尾部原始日志稀释。
            skills_head = [item for item in current if item.layer == "skill"]
            examples_head = [item for item in current if item.layer == "example"]
            others_tail = [item for item in current if item.layer not in ("skill", "example")]
            current = [*skills_head, *examples_head, *others_tail]
        bg_limit: int | None = None
        if delivered_examples > 0:
            if delivered_skills > 0 and self.max_background_chars_with_skills is not None:
                bg_limit = self.max_background_chars_with_skills
            if self.max_background_chars is not None:
                bg_limit = (
                    self.max_background_chars
                    if bg_limit is None
                    else min(bg_limit, self.max_background_chars)
                )
        if bg_limit is not None:
            kept: list[Evidence] = []
            background_chars = 0
            for index, item in enumerate(current):
                if not isinstance(item.ref, SourceRef):
                    kept.append(item)
                    continue
                size = len(item.text)
                if background_chars + size <= bg_limit:
                    kept.append(item)
                    background_chars += size
                elif observe is not None:
                    observe(CompositionDecision(
                        index + 1, item.layer, 1, "example_background_budget",
                        max(0, bg_limit - background_chars), size,
                        attempt=attempt,
                    ), item.ref)
            current = kept
        return tuple(current)


class ActionExampleTraceComposer(EvidenceComposer):
    """用成功示例替换已选中的精确父轨迹，保留其他已选证据。"""

    def __init__(self, delegate: EvidenceComposer, store: SemanticStore) -> None:
        self.delegate = delegate
        self.store = store

    async def compose(self, request: RecallRequest, ranked: Sequence[Evidence]) -> tuple[Evidence, ...]:
        selected = tuple(await self.delegate.compose(request, ranked))
        if any(item.layer == "example" for item in selected):
            return selected
        traces = {
            item.ref: index for index, item in enumerate(selected)
            if item.layer == "action_trace" and isinstance(item.ref, MemoryRef)
            and not (item.spans or item.delivery_group or item.request_only)
        }
        if not traces:
            return selected
        spent = sum(request.cost(item, index) for index, item in enumerate(selected))
        budget = min(request.budget, spent)
        observe = request.composition
        attempt = (request.next_composition_attempt()
                   if observe is not None and request.next_composition_attempt else None)
        for rank, item in enumerate(ranked, 1):
            if (item.layer != "example" or not isinstance(item.ref, MemoryRef)
                    or item.spans or item.delivery_group or item.request_only
                    or not request.access.permits(item.ref, request.allowed_refs)):
                continue
            record = await self.store.record(item.ref)
            if record is None or record.layer != "example" or len(record.parents) != 1:
                continue
            index = traces.get(record.parents[0])
            if index is None:
                if observe is not None:
                    observe(CompositionDecision(rank, item.layer, 1, "example_parent_unavailable",
                                                max(0, budget - spent), attempt=attempt), item.ref)
                continue
            parent = selected[index]
            parent_cost = request.cost(parent, index)
            cost = request.cost(item, index)
            available = budget - spent + parent_cost
            if cost > available:
                if observe is not None:
                    observe(CompositionDecision(rank, item.layer, 1, "character_budget",
                                                max(0, available), cost, attempt=attempt), item.ref)
                continue
            if observe is not None:
                remaining = request.budget - spent + parent_cost - cost
                observe(CompositionDecision(index + 1, parent.layer, 1, "example_replaced_trace",
                                            remaining, parent_cost, attempt=attempt), parent.ref)
                observe(CompositionDecision(rank, item.layer, 1, "selected", remaining, cost,
                                            attempt=attempt), item.ref)
            return (*selected[:index], item, *selected[index + 1:])
        return selected
