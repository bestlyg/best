"""在原预算内交付与已选原文同源的成功示例。"""

from collections.abc import Sequence

from ...models import Evidence, MemoryRef, SourceRef
from ...ports import SemanticStore
from ...recall_session import CompositionDecision, RecallRequest
from ..retrieval.composition import EvidenceComposer


class ActionExampleComposer(EvidenceComposer):
    """在首条同源原文的位置放入一个成功示例，按配置保留或替换原文。"""

    def __init__(self, delegate: EvidenceComposer, *, replace_sources: bool) -> None:
        self.delegate = delegate
        self.replace_sources = replace_sources

    async def compose(self, request: RecallRequest, ranked: Sequence[Evidence]) -> tuple[Evidence, ...]:
        selected = tuple(await self.delegate.compose(request, ranked))
        if any(item.layer == "example" for item in selected):
            return selected
        originals = {item.ref: index for index, item in enumerate(selected)
                     if isinstance(item.ref, SourceRef) and not (item.spans or item.delivery_group or item.request_only)}
        observe = request.composition
        full = not self.replace_sources and len(selected) >= request.limit
        if observe is None and (not originals or full):
            return selected
        budget = request.budget
        spent = (sum(request.cost(item, i) for i, item in enumerate(selected))
                 if self.replace_sources or observe is not None else 0)
        if self.replace_sources:
            budget = min(budget, spent)
        attempt = (request.next_composition_attempt()
                   if observe is not None and request.next_composition_attempt else None)
        for rank, example in enumerate(ranked, 1):
            if (example.layer != "example" or not isinstance(example.ref, MemoryRef)
                    or example.spans or example.delivery_group or example.request_only):
                continue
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
            composed = (*selected[:first], example,
                        *(item for i, item in enumerate(selected[first:], first) if i not in removed))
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
                    item = selected[i]
                    observe(CompositionDecision(i + 1, item.layer, 1, "example_replaced_source", remaining,
                                                request.cost(item, i), attempt=attempt), item.ref)
                observe(CompositionDecision(rank, example.layer, 1, "selected", remaining,
                                            example_cost, attempt=attempt), example.ref)
            return composed
        return selected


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
