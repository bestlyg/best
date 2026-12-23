"""按来源依赖、相邻记录和工具调用关系展开已核验候选。"""

from __future__ import annotations

from dataclasses import dataclass
from collections.abc import Sequence
from .transitions import request_ids, request_reference, session_locator
from ...models import ReadScope, Evidence, Expansion, MemoryRef, Ref, SourcePositionRange, SourceRef
from ...ports import EvidenceExpander, Retriever, SemanticStore


@dataclass(frozen=True, slots=True)
class SourceLineageConfig:
    """配置锚点规模、补充的来源数及原文区间策略。"""

    text_connections: tuple[str, ...] = ()
    quotes_only: bool = False
    limit: int = 8
    source_limit: int | None = None


class SourceLineageExpander(EvidenceExpander):
    """从排名靠前的候选沿证据链补充其原始来源。"""

    def __init__(
        self, limit: int = 8, *, text_connections: Sequence[str] = (), quotes_only: bool = False,
        source_limit: int | None = None, retriever: Retriever | None = None,
    ) -> None:
        if (isinstance(text_connections, str) or not isinstance(text_connections, (tuple, list))
                or any(not isinstance(name, str) or not name.strip() for name in text_connections)):
            raise ValueError("Expected source connection IDs")
        if type(quotes_only) is not bool:
            raise ValueError("Expected a boolean quote-only expansion option")
        if type(limit) is not int or limit < 1:
            raise ValueError("Source lineage requires a positive anchor limit")
        if source_limit is not None and (type(source_limit) is not int or source_limit < 1):
            raise ValueError("Source lineage requires a positive source limit")
        if retriever is not None and source_limit is None:
            raise ValueError("Ranked source lineage requires a source limit")
        self.limit = limit
        self.text_connections = frozenset(text_connections)
        self.quotes_only = quotes_only
        self.source_limit = source_limit
        self.retriever = retriever

    async def expand(self, access, query, candidates, *, allowed_refs):
        if self.quotes_only:
            ranked = sorted(
                (item for item in candidates
                 if isinstance(item.ref, MemoryRef) and access.permits(item.ref, allowed_refs)),
                key=lambda item: item.score, reverse=True,
            )[:self.limit]
            # 关系的引文可存在于父版本。把锚点同时设为依赖路径，由核心复核再定位原话。
            proposals = tuple(dict.fromkeys(
                Expansion(source, item.ref, use_source_selector=True, via=item.ref)
                for item in ranked
                for source in item.sources
                if source.connection_id in self.text_connections and access.permits(source, allowed_refs)
            ))
        else:
            proposals = tuple(dict.fromkeys(
                Expansion(source, item.ref, source.connection_id in self.text_connections)
                for item in sorted(candidates, key=lambda item: item.score, reverse=True)[:self.limit]
                for source in item.sources
                if access.permits(source, allowed_refs)
            ))
        if self.source_limit is None or not proposals:
            return proposals
        by_source: dict[Ref, list[Expansion]] = {}
        selected = {item.ref for item in candidates}
        for proposal in proposals:
            # 已交付的部分占用自己的名额，来源上限只统计新增引用。
            if proposal.ref not in selected:
                by_source.setdefault(proposal.ref, []).append(proposal)
        if self.retriever is None:
            ordered = tuple(by_source)
        else:
            scope = frozenset(by_source)
            if not scope:
                return ()
            hits = await self.retriever.search_scoped(access, query, self.source_limit, scope)
            ordered = tuple(dict.fromkeys(hit.ref for hit in hits if hit.ref in scope))
        return tuple(proposal for ref in ordered[:self.source_limit] for proposal in by_source[ref])


class RequestExpander(EvidenceExpander):
    """按响应明确引用的版本补查先前请求，不遍历可见空间或推断相邻关系。"""

    def __init__(self, store: SemanticStore):
        self.store = store

    async def expand(self, access, query, candidates, *, allowed_refs):
        anchors = [item.ref for item in candidates
                   if isinstance(item.ref, SourceRef) and access.permits(item.ref, allowed_refs)]
        known = set(anchors)
        locators = await self.store.source_locators(access, anchors)
        links = []
        for ref in anchors:
            response = locators.get(ref)
            if response is None or response.get("pair_role") != "response" or "pair_ids" in response:
                continue
            end = session_locator(ref, response)
            target = request_reference(ref, response)
            key = response.get("pair_id")
            if end is None or end[1] is None or not isinstance(key, str) or not key.strip() or target is None:
                continue
            # 已入围的请求不重复加分。白名单在读定位信息之前生效，核心随后复核版本和使用限制。
            if target in known or not access.permits(target, allowed_refs):
                continue
            links.append((target, ref, key, end))
        requests = await self.store.source_locators(access, [link[0] for link in links])
        result = []
        for target, ref, key, end in links:
            request = requests.get(target)
            if request is None or key not in request_ids(request):
                continue
            start = session_locator(target, request)
            if start is not None and start[0] == end[0] and start[1] is not None and start[1] < end[1]:
                result.append(Expansion(target, ref))
        return result


class AdjacentSourceExpander(EvidenceExpander):
    """通过宿主给出的会话与序号找邻近原话，不假设任意 ID 可按字符串推断顺序。"""

    def __init__(self, store: SemanticStore, radius: int = 1, anchors: int = 8) -> None:
        self.store = store
        self.radius = radius
        self.anchors = anchors
        if type(radius) is not int or type(anchors) is not int or radius < 1 or anchors < 1:
            raise ValueError("Expansion limits must be positive integers")

    async def expand(
        self, access: ReadScope, query: str, candidates: Sequence[Evidence], *, allowed_refs: frozenset[Ref] | None,
    ) -> Sequence[Expansion]:
        anchors: dict[SourceRef, Ref] = {}
        for item in sorted(candidates, key=lambda item: item.score, reverse=True):
            for ref in item.sources:
                anchors.setdefault(ref, item.ref)
        selected = list(anchors.items())[:self.anchors]
        if not selected:
            return ()
        if allowed_refs is None:
            anchor_positions = await self.store.source_locators(access, [ref for ref, _ in selected], current_only=True)
            ranges = []
            for ref, locator in anchor_positions.items():
                position = session_locator(ref, locator)
                if position is not None and position[1] is not None:
                    (space, connection, session), ordinal = position
                    ranges.append(SourcePositionRange(space, connection, session,
                                                      ordinal - self.radius, ordinal + self.radius + 1))
            locators = await self.store.sources_at_positions(access, tuple(dict.fromkeys(ranges)))
        else:
            # 白名单先收窄定位查询，后端不会带回集合之外的来源元数据。
            sources = [ref for ref in allowed_refs if isinstance(ref, SourceRef) and access.permits(ref)]
            locators = await self.store.source_locators(access, sources, current_only=True)
        neighbors: dict[tuple, SourceRef | None] = {}
        for ref, row in locators.items():
            locator = session_locator(ref, row)
            if locator is None or locator[1] is None:
                continue
            key = (*locator[0], locator[1])
            # 位置冲突时既不能充当锚点，也不能按存储返回顺序任选一条邻居。
            neighbors[key] = None if key in neighbors else ref
        positions = {ref: key for key, ref in neighbors.items() if ref is not None}
        result = []
        for anchor, owner in selected:
            position = positions.get(anchor)
            if position is None:
                continue
            for offset in range(-self.radius, self.radius + 1):
                key = (*position[:-1], position[-1] + offset)
                adjacent = neighbors.get(key)
                if adjacent is not None and adjacent != anchor:
                    result.append(Expansion(adjacent, owner))
        return tuple(dict.fromkeys(result))


@dataclass(frozen=True, slots=True)
class AdjacentSourceConfig:
    """限定每个锚点两侧的序号距离和单次扩展的锚点数。"""

    radius: int = 1
    anchors: int = 8
