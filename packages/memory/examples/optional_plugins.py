"""裸核心、官方 Reviewer、第三方 Curator 与召回策略的完整装配示例。"""

import asyncio
from dataclasses import dataclass

from best_memory import AccessContext, BestMemory, Layer, MemoryRecord, MemoryRef, Revision, Source, SourceRef, SpaceRef, builtin_registry
from best_memory.models import identity
from best_memory.plugins.formation.contracts import Curator
from best_memory.ports import RecallStrategy, Retriever
from best_memory.runtime import EmptyConfig, PluginSpec


@dataclass(frozen=True)
class KnowledgeOptions:
    """宿主为示例知识标题指定前缀。"""

    prefix: str = "Observation"


class HostCurator(Curator):
    """将经历整理为一个来源可追溯的知识记录。"""

    def __init__(self, options: KnowledgeOptions) -> None:
        self.options = options

    async def curate(self, access, parent, event, related=()):
        if parent.layer != Layer.EPISODE:
            return ()
        ref = MemoryRef(parent.ref.space, identity(
            "host-knowledge", parent.ref.memory_id, str(parent.ref.version)
        ), 1)
        record = MemoryRecord(
            ref, Layer.KNOWLEDGE, f"{self.options.prefix}: {parent.title}",
            parent.subject, parent.speaker, parent.occurred_at, parent.content,
            parents=(parent.ref,),
        )
        return (Revision(record, 0, identity("host-curate", event.event_id)),)


class DirectRecall(RecallStrategy):
    """将单通道策略接到核心的授权证据会话。"""

    def __init__(self, retriever: Retriever) -> None:
        self.retriever = retriever

    async def recall(self, session):
        request = session.request
        candidates = await self.retriever.search(request.access, request.query, request.limit)
        evidence = await session.eligible(await session.resolve(candidates))
        return session.project(evidence, session.matches(evidence))


async def main():
    space = SpaceRef("demo", "reports")
    access = AccessContext("demo", "alice", frozenset({space}), frozenset({space}))
    source = Source(SourceRef(space, "inline", "one", "1"), {}, "alice", None, "Use PDF.")

    async with BestMemory(environ={}) as bare:
        receipts = await bare.engine.observe(access, space, [source])
        assert [receipt.ref for receipt in receipts] == [source.ref]

    registry = builtin_registry()
    registry.register(
        PluginSpec("app.knowledge", 1, "curator", KnowledgeOptions),
        lambda opts: HostCurator(opts),
    )
    registry.register(
        PluginSpec("app.direct-recall", 1, "recall", EmptyConfig, ("retriever",)),
        lambda opts, retriever: DirectRecall(retriever),
    )
    config = {
        "bindings": {
            "episode": {"plugin_id": "episode.review", "dependencies": {"store": "store"}},
            "review": {"plugin_id": "review.processor", "dependencies": {"reviewer": "episode"}},
            "knowledge": {"plugin_id": "app.knowledge", "options": {"prefix": "Report"}},
            "curate": {"plugin_id": "curate.processor", "dependencies": {"curator": "knowledge"}},
            "recall": {"plugin_id": "app.direct-recall", "dependencies": {"retriever": "search"}},
        },
        "processors": ["review", "curate"],
        "eager_processors": ["review", "curate"],
    }
    async with BestMemory(config, registry, environ={}) as runtime:
        receipts = await runtime.engine.observe(access, space, [source])
        refs = [receipt.ref for receipt in receipts if isinstance(receipt.ref, MemoryRef)]
        layers = {(await runtime.engine.store.record(ref)).layer for ref in refs}
        assert layers == {Layer.EPISODE, Layer.KNOWLEDGE}
        assert await runtime.engine.recall(access, "PDF", 1000)
        print("Optional formation and external recall configured")


if __name__ == "__main__":
    asyncio.run(main())
