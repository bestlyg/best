"""从当前可见的语义场景补查事件或其原话。"""

import asyncio
from dataclasses import dataclass
from typing import Literal

from ...models import ClaimQuery, Expansion
from ...ports import EvidenceExpander, SemanticStore
from ..formation.semantic_scenes import SCENE, SCENE_ANCHOR, scene_anchor


@dataclass(frozen=True, slots=True)
class SceneRecallConfig:
    """限定场景扩展的锚点、场景数、目标类型及引用数量。"""

    max_members: int = 8
    max_anchors: int = 32
    scenes_per_anchor: int = 4
    target: Literal["event", "source", "quote"] = "event"

    def __post_init__(self):
        if any(type(value) is not int or value < 1
               for value in (self.max_members, self.max_anchors, self.scenes_per_anchor)):
            raise ValueError("Expected positive scene expansion limits")
        if self.target not in ("event", "source", "quote"):
            raise ValueError("Expected scene expansion target event, source or quote")


class SemanticSceneExpander(EvidenceExpander):
    """从已核验事件或其原文命中找到同场的版本引用，交由召回核心回读。"""

    def __init__(self, config: SceneRecallConfig, store: SemanticStore):
        self.config = config
        self.store = store

    async def expand(self, access, query, candidates, *, allowed_refs):
        ordered = sorted(candidates, key=lambda item: item.score, reverse=True)
        anchors = {}
        for item in ordered:
            if not access.permits(item.ref, allowed_refs):
                continue
            for ref in (item.ref, *item.sources):
                if access.permits(ref, allowed_refs):
                    anchors.setdefault(ref, item.ref)
            if len(anchors) >= self.config.max_anchors:
                break
        wanted = tuple(anchors.items())[:self.config.max_anchors]
        if not wanted:
            return ()
        matches = await asyncio.gather(*(
            self.store.search_claims(access.narrow((ref.space,)),
                                     ClaimQuery(SCENE_ANCHOR, text_value=scene_anchor(ref)),
                                     self.config.scenes_per_anchor)
            for ref, _ in wanted
        ))
        routes = {}
        for (key, anchor), refs in zip(wanted, matches, strict=True):
            for ref in refs:
                routes.setdefault(ref, []).append((key, anchor))
        known = {item.ref for item in candidates}
        proposals = {}
        for ref, options in routes.items():
            if not access.permits(ref, allowed_refs):
                continue
            scene = await self.store.record(ref)
            if scene is None or scene.layer != SCENE or scene.withdrawn or scene.use_restrictions or len(scene.parents) < 2:
                continue
            members = (ref, *scene.parents)
            if (any(not access.permits(member, allowed_refs) for member in members)
                    or len(await self.store.resolve_active(access, members)) != len(members)):
                continue
            records = [await self.store.record(member) for member in scene.parents]
            origins = {source for row in records if row is not None for source in row.sources}
            if any(not access.permits(origin, allowed_refs) for origin in origins):
                continue
            scope = set(members) | origins
            anchor = next((matched for key, matched in options if key in scope), None)
            if anchor is None:
                continue
            # 仅选择事件实际引用的原话。via 让核心在交付前继续复核完整场景链。
            targets = (scene.parents if self.config.target == "event" else
                       tuple(selector.source for row in records if row is not None
                             for selector in row.source_selectors))
            cite = self.config.target == "quote"
            for target in targets:
                if target not in known:
                    proposals.setdefault(target, Expansion(target, anchor, use_source_selector=cite, via=ref))
                    if len(proposals) == self.config.max_members:
                        return tuple(proposals.values())
        return tuple(proposals.values())
