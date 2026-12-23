"""Send the same HTTP requests to independent engines, compare complete success payloads."""

import asyncio
from pathlib import Path

import httpx
import pytest
from best_memory import AccessContext, BestMemory, SpaceRef
from best_memory.ports import AccessResolver
from best_memory_server import create_app


class Resolver(AccessResolver):
    async def resolve(self, request):
        if request.token not in ("alice", "bob"):
            raise PermissionError
        space = SpaceRef(request.token, "inbox")
        return AccessContext(request.token, "agent", {space}, {space})


@pytest.mark.asyncio
async def test_service_contract():
    app = create_app(BestMemory(environ={}), access_resolver=Resolver())
    node = await asyncio.create_subprocess_exec(
        "node",
        str(Path(__file__).with_name("http-fixture.mjs")),
        stdout=asyncio.subprocess.PIPE,
        stdin=asyncio.subprocess.PIPE,
    )
    try:
        port = int(await asyncio.wait_for(node.stdout.readline(), 10))
        async with (
            app.router.lifespan_context(app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url="http://test"
            ) as py,
            httpx.AsyncClient(
                base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=5
            ) as ts,
        ):

            async def compare(path, body=None, status=200, user="alice"):
                results = []
                for client in (py, ts):
                    headers = {"Authorization": f"Bearer {user}"} if user else {}
                    reply = await client.request(
                        "POST" if body else "GET", path, json=body, headers=headers
                    )
                    assert reply.status_code == status, (path, reply.text)
                    assert reply.headers["Cache-Control"] == "no-store"
                    results.append(reply.json())
                if status == 200:
                    assert results[0] == results[1], path
                return results[0]

            await compare("/healthz", user=None)
            await compare("/v1/status", user=None, status=401)
            await compare("/v1/status")
            text = "Use the blue ledger for invoices."
            source = dict(
                source_id="invoice", source_version="v1", text=text, speaker="user"
            )
            batch = dict(space_id="inbox", sources=[source])
            await compare("/v1/observations", {**batch, "tenant_id": "bob"}, 422)
            await compare("/v1/observations", {**batch, "space_id": "other"}, 403)
            result = await compare("/v1/observations", batch)
            receipt = result["receipts"][0]
            ref = receipt["ref"]
            await compare("/v1/observations", batch)
            await compare(
                "/v1/operations/status",
                dict(space_id="inbox", operation_id=receipt["operation_id"]),
            )
            await compare("/v1/evidence", {"ref": ref})
            await compare("/v1/evidence/batch", {"ordered_refs": [ref]})
            await compare("/v1/evidence", {"ref": ref}, 404, "bob")
            query = dict(query="invoices", budget=len(text), limit=1)
            for options in (
                {},
                {"budget": len(text) - 1},
                {"layout": "timestamped_lines"},
                {"allowed_refs": []},
                {"spaces": []},
            ):
                await compare("/v1/recall", {**query, **options})
            await compare("/v1/recall", query, user="bob")
            await compare("/v1/recall", {**query, "spaces": ["other"]}, 403)
            await compare(
                "/v1/observations",
                {
                    **batch,
                    "sources": [{**source, "source_version": "v2", "withdrawn": True}],
                },
            )
            await compare("/v1/evidence", {"ref": ref, "historical": True}, 404)
            restored = {**source, "source_version": "v3"}
            for change in (
                {},
                {"expected_previous_version": None},
                {"expected_previous_version": "v1"},
            ):
                await compare(
                    "/v1/observations",
                    {**batch, "sources": [{**restored, **change}]},
                    409,
                )
            await compare(
                "/v1/observations",
                {**batch, "sources": [{**restored, "expected_previous_version": "v2"}]},
            )
            await compare("/v1/evidence", {"ref": ref, "historical": True}, 404)
    finally:
        node.stdin.close()
        try:
            await asyncio.wait_for(node.wait(), 5)
        except TimeoutError:
            node.kill()
            await node.wait()
            raise
    assert node.returncode == 0
