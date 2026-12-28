"""模拟宿主动态消息，验证只留引用和访问时授权。"""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass, replace

from best_memory import (
    AccessContext,
    BestMemory,
    ReadScope,
    ReadStatus,
    Source,
    SourceConnection,
    SourcePolicy,
    SourceQuery,
    SourceReadResult,
    SourceRef,
    SpaceRef,
    WaitFor,
    builtin_registry,
    default_config,
)
from best_memory.runtime import EmptyConfig
from best_memory.ports import QueryableSourceProvider
from best_memory.runtime import PluginBinding, PluginSpec


@dataclass(frozen=True)
class MessageConnection:
    """示例连接参数，指定宿主消息所属的数据集。"""

    dataset: str


@dataclass(frozen=True)
class MessageLocator:
    """示例定位参数，供宿主按消息标识回读原文。"""

    message_id: str


class HostMessages(QueryableSourceProvider):
    """模拟可撤权、可变更版本的宿主消息源，演示只保存引用时的回读。"""

    provider_id = "host-message"
    config_model = MessageConnection
    locator_model = MessageLocator

    def __init__(self) -> None:
        self.authorized = True
        self.version = "1"
        self.text = "Synthetic hosted message"

    async def search(self, connection, request, access, query, limit):
        """模拟在当前用户的可读消息中搜索，仅返回定位符供核心重新授权读取。"""
        if (not self.authorized or request.space not in access.read_spaces
                or query.casefold() not in self.text.casefold()):
            return ()
        ref = SourceRef(request.space, connection.connection_id, "msg-1", self.version)
        return (Source(ref, {"message_id": "msg-1"}, "user", None),)

    async def read_many(
        self,
        connection: SourceConnection,
        refs: Sequence[Source],
        access: ReadScope,
    ) -> Sequence[SourceReadResult]:
        assert connection.config["dataset"] == "demo"
        results = []
        for source in refs:
            if source.ref.space not in access.read_spaces or not self.authorized:
                results.append(SourceReadResult(source.ref, ReadStatus.DENIED))
            elif source.locator["message_id"] != "msg-1":
                results.append(SourceReadResult(source.ref, ReadStatus.DELETED))
            elif source.ref.source_version != self.version:
                results.append(
                    SourceReadResult(source.ref, ReadStatus.CHANGED, actual_version=self.version)
                )
            else:
                results.append(SourceReadResult(source.ref, ReadStatus.OK, self.text, self.version))
        return results


async def main():
    space = SpaceRef("tenant", "project")
    access = AccessContext("tenant", "user", frozenset({space}), frozenset({space}))
    provider = HostMessages()
    registry = builtin_registry()
    registry.register(
        PluginSpec("host.dynamic-message", 1, "source", EmptyConfig),
        lambda cfg: provider,
    )

    default = default_config()
    config = replace(
        default,
        bindings=default.bindings + (PluginBinding("host-messages", "host.dynamic-message"),),
        providers=default.providers + ("host-messages",),
        connections=default.connections
        + (
            SourceConnection(
                "workspace-message",
                "host-message",
                {"dataset": "demo"},
                SourcePolicy(
                    persist_content=False,
                    index_content=False,
                    persist_derivations=False,
                    recheck_access_on_use=True,
                ),
            ),
            SourceConnection(
                "live-message", "host-message", {"dataset": "demo"},
                SourcePolicy(persist_reference=False, persist_content=False, index_content=False,
                             persist_derivations=False, recheck_access_on_use=True),
            ),
        ),
    )

    async with BestMemory(config, registry) as runtime:
        memory = runtime.engine
        assert memory is not None
        ref = SourceRef(space, "workspace-message", "msg-1", "1")
        source = Source(ref, {"message_id": "msg-1"}, "user", None)
        await memory.observe(access, space, [source], wait_for=WaitFor.PUBLISHED)

        stored = await memory.store.source(ref)
        assert stored is not None and stored.text is None
        evidence = await memory.read_evidence(access, ref)
        assert evidence is not None and evidence.text == provider.text

        local = Source(SourceRef(space, "inline", "decision", "1"), {}, "user", None,
                       "The message confirmed the decision.")
        await memory.observe(access, space, [local], wait_for=WaitFor.ACCEPTED)
        queries = (SourceQuery(space, "live-message"),)
        hits = await memory.recall(access, "message", 2000, source_queries=queries)
        assert any(hit.ref == local.ref and not hit.request_only for hit in hits)
        live = next(hit for hit in hits if hit.request_only)
        assert live.text == provider.text and live.sources == () and live.ref.source_id != "msg-1"
        assert await memory.store.source(SourceRef(space, "live-message", "msg-1", "1")) is None

        provider.authorized = False
        assert await memory.read_evidence(access, ref) is None
        remaining = await memory.recall(access, "message", 2000, source_queries=queries)
        assert all(not hit.request_only for hit in remaining)
        print("Reference-only and live recall passed")


if __name__ == "__main__":
    asyncio.run(main())
