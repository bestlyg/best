"""补查显式更正并在预算组装前解析已核验的事实版本。"""

from collections import deque
from dataclasses import dataclass

from ...models import ClaimQuery, Expansion, MemoryRecord, MemoryRef, SourceRef
from ...ports import EvidenceExpander, SemanticStore
from ...recall_session import CompositionDecision
from ..retrieval.composition import EvidenceComposer
from .contracts import FactPredicates, fact_applies
from .resolution import ConflictResolver, ExplicitCorrections, select_visible_facts


@dataclass(frozen=True, slots=True)
class FactCorrectionRecallConfig:
    """限制补查的锚点数、每组读取的版本数和显式更正的最大跳数。"""

    anchors: int = 8
    versions_per_group: int = 16
    max_hops: int = 1
    source_anchors: int = 0

    def __post_init__(self):
        limits = (self.anchors, self.versions_per_group, self.max_hops)
        if any(type(value) is not int or value < 1 for value in limits):
            raise ValueError("Fact correction recall limits must be positive integers")
        if type(self.source_anchors) is not int or self.source_anchors < 0:
            raise ValueError("Fact correction source anchor limit must be a nonnegative integer")


class FactCorrectionExpander(EvidenceExpander):
    """由已命中的旧事实提出显式更正版本，交给召回会话复核后参与组装。"""

    def __init__(self, config: FactCorrectionRecallConfig, store: SemanticStore,
                 predicates: FactPredicates | None = None):
        self.config = config
        self.store = store
        self.predicates = predicates if predicates is not None else FactPredicates()
        self.resolver = ExplicitCorrections()

    async def expand(self, access, query, candidates, *, allowed_refs):
        anchors = sorted((item for item in candidates if item.layer == "fact" and isinstance(item.ref, MemoryRef)
                          and access.permits(item.ref, allowed_refs)), key=lambda item: item.score, reverse=True)
        known = {item.ref for item in candidates}
        routes = {item.ref: item.ref for item in anchors[:self.config.anchors]}
        if self.config.source_anchors:
            sources = sorted((item for item in candidates if isinstance(item.ref, SourceRef)
                              and not item.request_only and access.permits(item.ref, allowed_refs)),
                             key=lambda item: item.score, reverse=True)
            for item in sources[:self.config.source_anchors]:
                for ref in await self.store.facts_from_source(
                    access, item.ref, self.config.versions_per_group, allowed_refs=allowed_refs,
                ):
                    if ref.space == item.ref.space and access.permits(ref, allowed_refs):
                        routes.setdefault(ref, item.ref)
        groups = {}
        for ref in routes:
            record = await self.store.record(ref)
            if record is not None and len(record.claims) == 1:
                record = self.predicates.normalize(record)
                key = record.ref.space, record.subject, record.claims[0].predicate
                groups.setdefault(key, []).append(record)

        proposals = []
        for (space, subject, predicate), group in groups.items():
            scope = access.narrow((space,))
            records: dict[MemoryRef, MemoryRecord] = {row.ref: row for row in group}
            related: dict[MemoryRef, MemoryRecord] = {}
            limit = self.config.versions_per_group
            for spelling in self.predicates.spellings(predicate):
                refs = await self.store.search_claims(scope, ClaimQuery(spelling, subject), limit)
                for ref in refs:
                    if ref in records or ref in related or not scope.permits(ref, allowed_refs):
                        continue
                    row = await self.store.record(ref)
                    if row is not None and row.layer == "fact" and len(row.claims) == 1:
                        related[ref] = self.predicates.normalize(row)
            # 不同字面写法共用链路容量，按已记录版本的时间合并各组短名单。
            latest = sorted(related.values(), key=lambda row: row.recorded_at, reverse=True)[:limit]
            records.update((row.ref, row) for row in latest)

            # 同一组只读取一次。每条边仍须由显式更正规则成立。
            edges: dict[MemoryRef, tuple[MemoryRef, ...]] = {}
            for anchor in group:
                root = routes[anchor.ref]
                # 原话触发时，作为判断依据的旧事实也必须作为中间版本受核心复核。
                prefix = (anchor.ref,) if isinstance(root, SourceRef) else ()
                pending = deque([(anchor.ref, ())])
                seen = {anchor.ref}
                while pending:
                    current, path = pending.popleft()
                    if current not in edges:
                        edges[current] = tuple(
                            ref for ref, correction in records.items() if ref != current
                            and select_visible_facts((records[current], correction), self.resolver) == {ref}
                        )
                    for ref in edges[current]:
                        if ref in seen:
                            continue
                        seen.add(ref)
                        if ref not in known:
                            proposals.append(Expansion(ref, root, via=(*prefix, *path) or None))
                        if len(path) + 1 < self.config.max_hops:
                            pending.append((ref, (*path, ref)))
        return tuple(proposals)


class FactResolutionComposer(EvidenceComposer):
    """比较已入围的事实版本，保留授权范围内的有效值与原始证据引用。"""

    def __init__(self, store: SemanticStore, resolver: ConflictResolver, delegate: EvidenceComposer,
                 predicates: FactPredicates | None = None):
        self.store = store
        self.resolver = resolver
        self.delegate = delegate
        self.predicates = predicates if predicates is not None else FactPredicates()

    async def compose(self, request, ranked):
        facts = []
        inapplicable = set()
        for item in ranked:
            if item.layer == "fact" and isinstance(item.ref, MemoryRef):
                row = await self.store.record(item.ref)
                if row is not None and len(row.claims) == 1:
                    if request.attributes is not None and not fact_applies(row, request.attributes):
                        inapplicable.add(row.ref)
                    else:
                        facts.append(self.predicates.normalize(row))
        rejected = set(inapplicable)
        if len(facts) > 1:
            retained = select_visible_facts(facts, self.resolver, context=request.attributes)
            rejected.update(row.ref for row in facts if row.ref not in retained)
        if not rejected:
            return await self.delegate.compose(request, ranked)

        # 组内只要有一个版本被排除，整组都失去成立条件。
        dropped = rejected.union(
            ref for item in ranked if rejected.intersection(item.delivery_group) for ref in item.delivery_group
        )
        if request.composition is not None:
            attempt = request.next_composition_attempt() if request.next_composition_attempt is not None else None
            for rank, item in enumerate(ranked, 1):
                if item.ref in dropped:
                    reason = ("fact_condition" if item.ref in inapplicable
                              or inapplicable.intersection(item.delivery_group) else "fact_version")
                    decision = CompositionDecision(rank, item.layer, 1, reason, request.budget, attempt=attempt)
                    request.composition(decision, item.ref)
        return await self.delegate.compose(request, tuple(item for item in ranked if item.ref not in dropped))
