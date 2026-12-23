"""Omni 对话评估的真实回环 HTTP 通道，答案与评分仍由原生运行器处理。"""

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime
from hmac import compare_digest
from secrets import token_urlsafe
import socket

import httpx
from pydantic import TypeAdapter
import uvicorn

from best_memory import AccessContext, SourceSelector, TextSpan
from best_memory.models import Evidence
from best_memory.ports import AccessResolver
from best_memory.recall_session import CompositionDecision
from best_memory_server import BearerRequest, create_app
from best_memory_server.contracts import Identity

_REFERENCE = TypeAdapter(Identity)


class _LoopbackGrant(AccessResolver):
    """一个用户历史绑定一个临时凭据，重用生产 HTTP 权限入口。"""

    def __init__(self, access: AccessContext) -> None:
        self.access = access
        self.token = token_urlsafe(32)

    async def resolve(self, request: object) -> AccessContext:
        if isinstance(request, BearerRequest) and compare_digest(request.token.encode(), self.token.encode()):
            return self.access
        raise PermissionError("Invalid evaluation credential")


class DialogueHTTP:
    """逐历史建立独立的实际 HTTP 运行时，保持 SDK 模型、状态和预算不变。"""

    def __init__(self, access: AccessContext) -> None:
        self.grant = _LoopbackGrant(access)

    @asynccontextmanager
    async def open(self, memory):
        """由 ASGI lifespan 启停候选，访问凭据仅存在内存中。"""
        app = create_app(memory, access_resolver=self.grant)
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            endpoint = f"http://127.0.0.1:{listener.getsockname()[1]}"
            server = uvicorn.Server(uvicorn.Config(app, access_log=False, log_level="error"))
            task = asyncio.create_task(server.serve(sockets=[listener]))
            try:
                async with asyncio.timeout(15):
                    while not server.started:
                        if task.done():
                            await task
                            raise RuntimeError("HTTP candidate failed to start")
                        await asyncio.sleep(0.01)
                async with httpx.AsyncClient(
                    base_url=endpoint, headers={"Authorization": f"Bearer {self.grant.token}"},
                    trust_env=False, timeout=3600,
                ) as self.client:
                    yield memory
            finally:
                server.should_exit = True
                await task

    async def observe(self, access, space, records, *, wait_for):
        """使用正常观察端点写入完整对话历史。"""
        if access != self.grant.access or space not in access.write_spaces:
            raise ValueError("HTTP history scope differs from its registered grant")
        if not records:
            return
        response = await self.client.post("/v1/observations", json={
            "space_id": space.space_id, "wait_for": wait_for.value,
            "sources": [
                {"connection_id": record.ref.connection_id, "source_id": record.ref.source_id,
                 "source_version": record.ref.source_version, "locator": dict(record.locator),
                 "speaker": record.speaker, "text": record.text, "withdrawn": record.withdrawn,
                 "occurred_at": record.occurred_at.isoformat() if record.occurred_at else None}
                for record in records
            ],
        })
        response.raise_for_status()

    async def recall(self, access, query, budget, *, limit, trace, overhead):
        """用与原生序列化一致的行计费读取证据，答题和打分仍走原生函数。"""
        if access != self.grant.access or overhead is None:
            raise ValueError("Expected the original HTTP history scope and line budget")
        response = await self.client.post("/v1/recall", json={
            "spaces": sorted(space.space_id for space in access.read_spaces), "query": query,
            "budget": budget, "limit": limit, "layout": "timestamped_lines", "include_trace": True,
            "include_composition": trace.composition is not None,
        })
        response.raise_for_status()
        body = response.json()
        trace.stages.extend(map(tuple, body["trace"]))
        if trace.timings_ms is not None:
            trace.timings_ms.update(body["timings_ms"])
        if trace.composition is not None:
            decisions = body["composition_decisions"]
            if decisions is None:
                trace.has_request_only_candidates = True
            else:
                trace.composition.extend(CompositionDecision(**decision) for decision in decisions)

        def reference(value):
            return _REFERENCE.validate_python(value).resolve(access.tenant_id)

        def evidence(value):
            value["ref"] = reference(value["ref"])
            value["sources"] = tuple(reference(ref) for ref in value["sources"])
            value["delivery_group"] = tuple(reference(ref) for ref in value["delivery_group"])
            value["spans"] = tuple(TextSpan(**span) for span in value["spans"])
            value["source_selectors"] = tuple(SourceSelector(reference(row["source"]), row["locator"])
                                              for row in value["source_selectors"])
            for key in ("occurred_at", "valid_from", "valid_until"):
                if value[key] is not None:
                    value[key] = datetime.fromisoformat(value[key])
            return Evidence(**value)

        return tuple(evidence(value) for value in body["evidence"])
