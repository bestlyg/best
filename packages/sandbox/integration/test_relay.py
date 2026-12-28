"""Optional transport test between two trusted processes. No network service in the SDK."""

import asyncio
import os
import secrets
import tempfile
from pathlib import Path

import best_sandbox as b
import best_vfs as vfs
import pytest
from pydantic import BaseModel, RootModel


class Echo(BaseModel):
    text: str


async def _relay(reader, writer, ws):
    """Forward bounded binary messages in both directions. EOF cancels the peer."""

    async def upload():
        while data := await reader.read(256 << 10):
            await ws.send(data)

    async def download():
        async for data in ws:
            writer.write(data)
            await writer.drain()

    jobs = [asyncio.create_task(fn()) for fn in (upload, download)]
    try:
        await asyncio.wait(jobs, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for job in jobs:
            job.cancel()
        await asyncio.gather(*jobs, return_exceptions=True)
        writer.close()
        await ws.close()


@pytest.mark.skipif(os.name == "nt", reason="Unix sockets")
@pytest.mark.asyncio
async def test_websocket_transport():
    await exercise_relay(b.local_backend(volume_mode="sync"))


async def exercise_relay(backend):
    from contextlib import AsyncExitStack

    pytest.importorskip("websockets", minversion="15")
    from websockets.asyncio.client import connect
    from websockets.asyncio.server import serve

    ticket = secrets.token_hex()
    calls = []
    ready = asyncio.Event()

    def echo(scope, req):
        calls.append(req.text)
        ready.set()
        return RootModel[str](req.text)

    async with AsyncExitStack() as stack:
        directory = Path(stack.enter_context(tempfile.TemporaryDirectory(dir="/tmp")))
        origin = directory / "owner"
        proxy = directory / "worker"
        manager = b.InstanceManager(backend, origin, max_instances=1, max_leases=2)
        await manager.start()
        stack.push_async_callback(manager.close)

        # This fixture authenticates both ends on loopback. Only trusted workers
        # are allowed to build worker requests or choose an identity.
        async def server(ws):
            if not secrets.compare_digest(
                ws.request.headers.get("Authorization", ""), ticket
            ):
                await ws.close(code=1008)
                return
            await _relay(*await asyncio.open_unix_connection(origin), ws)

        listener = await stack.enter_async_context(
            serve(server, "127.0.0.1", 0, max_size=256 << 10, compression=None)
        )
        url = f"ws://127.0.0.1:{listener.sockets[0].getsockname()[1]}"
        async with connect(url, proxy=None) as denied:
            await denied.wait_closed()
            assert denied.close_code == 1008 and not manager.status()

        async def client(reader, writer):
            async with connect(
                url,
                additional_headers={"Authorization": ticket},
                max_size=256 << 10,
                compression=None,
                proxy=None,
            ) as ws:
                await _relay(reader, writer, ws)

        await stack.enter_async_context(
            await asyncio.start_unix_server(client, path=proxy)
        )
        identity = b.SandboxIdentity()
        box = b.Sandbox.create(
            identity=identity,
            backend=b.ManagedBackend(proxy, volume_mode=backend.volume_mode),
            commands=[b.Command("reply", Echo, RootModel[str], echo)],
            workspace_mode="incremental",
            workspace_commit="completed",
        )
        stack.push_async_callback(box.close)
        a = await stack.enter_async_context(
            box.spawn(
                mounts={
                    "/workspace": vfs.MemoryVolume(
                        capabilities=vfs.VolumeCapabilities.read_write()
                    )
                },
                defer_compute=False,
            )
        )
        c = await stack.enter_async_context(
            box.spawn(
                mounts={
                    "/workspace": vfs.MemoryVolume(
                        capabilities=vfs.VolumeCapabilities.read_write()
                    )
                },
                defer_compute=False,
            )
        )
        assert a.instance_id == c.instance_id
        payload = secrets.token_bytes(9 << 20)
        await a.vfs.upload("/workspace/input", payload)
        r, other = await asyncio.gather(
            a.bash("cp input output && reply --text ok", cwd="/workspace", timeout=120),
            c.bash("test ! -e workspace/input && echo isolated", timeout=90),
        )
        assert r.stdout == "ok" and other.stdout == "isolated\n"
        assert await a.vfs.download("/workspace/output") == payload
        ready.clear()
        task = asyncio.create_task(
            a.bash("reply --text cancel; sleep 60", call_id="job", timeout=90)
        )
        await asyncio.wait_for(ready.wait(), 60)
        assert await a.cancel("job")
        with pytest.raises(asyncio.CancelledError):
            await task
        ready.clear()
        task = asyncio.create_task(c.bash("reply --text revoked; sleep 60", timeout=90))
        await asyncio.wait_for(ready.wait(), 60)
        await manager.revoke(identity)
        with pytest.raises(RuntimeError):
            await asyncio.wait_for(task, 10)
        assert calls == ["ok", "cancel", "revoked"]
        async with asyncio.timeout(30):
            while manager.status():
                await asyncio.sleep(0.1)
        return manager._owner
