"""为命中的画像事实补查有原始依据的自述关系。"""

import asyncio
from dataclasses import dataclass

from ...models import ClaimQuery, Expansion, MemoryRef, SourceRef, identity
from ...ports import EvidenceExpander, SemanticStore
from .contracts import PROFILE_RELATIONS, profile_source_key


@dataclass(frozen=True, slots=True)
class ProfileUpdateRecallConfig:
    """指定查询的画像关系、锚点上限，以及是否补查另一端的事实。"""

    anchors: int = 8
    per_relation: int = 2
    source_anchors: int = 0
    include_counterpart: bool = False
    relations: tuple[str, ...] = ("change", "exception")

    def __post_init__(self):
        if any(type(n) is not int or n < 1 for n in (self.anchors, self.per_relation)):
            raise ValueError("Profile update recall limits must be positive integers")
        if type(self.source_anchors) is not int or self.source_anchors < 0:
            raise ValueError("Profile source anchor limit must be a nonnegative integer")
        if type(self.include_counterpart) is not bool:
            raise ValueError("Expected a boolean counterpart option")
        if (not isinstance(self.relations, (list, tuple)) or not self.relations
                or any(relation not in PROFILE_RELATIONS for relation in self.relations)
                or len(set(self.relations)) != len(self.relations)):
            raise ValueError("Expected distinct profile relation types")
        object.__setattr__(self, "relations", tuple(self.relations))


class ProfileUpdateExpander(EvidenceExpander):
    """按已命中的精确事实版本补查关系，版本、授权与依赖由召回会话复核。"""

    def __init__(self, config: ProfileUpdateRecallConfig, store: SemanticStore):
        self.config = config
        self.store = store

    async def expand(self, access, query, candidates, *, allowed_refs):
        anchors = sorted((item for item in candidates if access.permits(item.ref, allowed_refs)),
                         key=lambda item: item.score, reverse=True)
        facts = [item for item in anchors if isinstance(item.ref, MemoryRef) and item.layer == "fact"]
        matches_by_anchor = [
            (item.ref, item.subject, "fact", identity(item.ref.memory_id, str(item.ref.version)))
            for item in facts[:self.config.anchors]
        ]
        if self.config.source_anchors:
            sources = [item.ref for item in anchors if isinstance(item.ref, SourceRef)]
            matches_by_anchor.extend(
                (ref, None, "source", profile_source_key(ref)) for ref in sources[:self.config.source_anchors]
            )
        links = [(ref, subject, direction, kind, value, relation)
                 for ref, subject, kind, value in matches_by_anchor
                 for direction in ("earlier", "later") for relation in self.config.relations]
        matches = await asyncio.gather(*(
            self.store.search_claims(
                access.narrow((anchor.space,)),
                ClaimQuery("profile.relation", subject, {f"{direction}_{kind}": value}, relation),
                self.config.per_relation,
            )
            for anchor, subject, direction, kind, value, relation in links
        ))
        known = {item.ref for item in candidates}
        routes = tuple(dict.fromkeys(
            (anchor, direction, ref)
            for (anchor, _, direction, _, _, _), refs in zip(links, matches, strict=True)
            for ref in refs if access.permits(ref, allowed_refs)
        ))
        proposals = dict.fromkeys(Expansion(ref, anchor) for anchor, _, ref in routes if ref not in known)
        if not self.config.include_counterpart:
            return tuple(proposals)

        records = {}
        for anchor, direction, ref in routes:
            if ref not in records:
                records[ref] = await self.store.record(ref)
            relation = records[ref]
            if (relation is None or relation.layer != "profile_evolution" or relation.withdrawn
                    or relation.use_restrictions or len(relation.parents) != 2):
                continue
            earlier, later = relation.parents
            parent, counterpart = (earlier, later) if direction == "earlier" else (later, earlier)
            if (parent == counterpart or counterpart in known or not access.permits(counterpart, allowed_refs)
                    or not access.permits(parent, allowed_refs)):
                continue
            if isinstance(anchor, SourceRef):
                if parent not in records:
                    records[parent] = await self.store.record(parent)
                original = records[parent]
                if original is None or anchor not in original.sources:
                    continue
            elif anchor != parent:
                continue
            # 另一条事实是独立候选，但由这条关系触发。交付前继续复核关系和两侧来源。
            proposals.setdefault(Expansion(counterpart, anchor, via=ref))
        return tuple(proposals)
