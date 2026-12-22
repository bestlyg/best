import asyncio
import os
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock

import best_sandbox as b
import pytest
from volume_fixtures import work_mounts

pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.skipif(os.name == "nt", reason="Unix manager"),
]


@pytest.fixture
def socket_path():
    with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
        yield Path(tmp) / "leases.sock"


@pytest.mark.parametrize("mode", ["bind", "sync", "incremental"])
async def test_manager_rejects_local_sources_and_unsupported_incremental(
    socket_path, mode
):
    provider = AsyncMock(instance_id="fake")
    backend = b.SandboxBackend.create(
        name="custom", supports_commands=True, open=AsyncMock(return_value=provider)
    )
    owner = b.InstanceManager(backend, socket_path)
    await owner.start()
    try:
        client = b.ManagedBackend(socket_path)
        scope = b.SessionScope(
            b.SandboxIdentity("worker"), "job", "run", b.SandboxPermissions()
        )
        handle = await client.open(scope)
        try:
            mount = {"mode": mode, "source": str(socket_path.parent), "writable": False}
            frame = {"protocol": 10, "mounts": {"data": mount}}
            if mode == "incremental":
                frame = {"protocol": 10, "mounts": {}, "workspaceCache": "session"}
            with pytest.raises(RuntimeError, match="Manager request failed"):
                await handle.run(frame, None)
            provider.run.assert_not_called()
        finally:
            await handle.close()
    finally:
        await owner.close()


async def test_capacity_reuse_revocation_and_heartbeat(socket_path):
    backend = b.local_backend(volume_mode="sync")
    events = []
    owner = b.InstanceManager(
        backend,
        socket_path,
        max_instances=1,
        max_leases=2,
        lease_seconds=3,
        idle_seconds=1,
        plugins=[b.SandboxPlugin(on_instance_pool=events.append)],
    )
    await owner.start()
    client = b.ManagedBackend(socket_path)
    app = b.Sandbox.create(identity="worker", backend=client)
    other = b.Sandbox.create(identity="other", backend=b.ManagedBackend(socket_path))
    try:
        with pytest.raises(BlockingIOError):
            await b.InstanceManager(backend, socket_path).start()
        async with (
            app.spawn(
                mounts=work_mounts(),
                defer_compute=False,
            ) as first,
            app.spawn(
                mounts=work_mounts(),
                defer_compute=False,
            ) as second,
        ):
            assert first.instance_id == second.instance_id
            assert (await client.status())[0]["leases"] == 2
            for box in (app, other):
                with pytest.raises(RuntimeError, match="capacity"):
                    async with box.spawn(
                        mounts=work_mounts(),
                        defer_compute=False,
                    ):
                        pass
            a, c = await asyncio.gather(
                first.bash("echo a > workspace/log;sleep 3.2"),
                second.bash("echo b > workspace/log"),
            )
            assert a.exit_code == c.exit_code == 0
            assert await first.vfs.read_file("/workspace/log") == "a\n"
            assert await second.vfs.read_file("/workspace/log") == "b\n"
        async with app.spawn(
            mounts=work_mounts(),
            defer_compute=False,
        ) as third:
            assert third.instance_id == first.instance_id
        await owner.revoke(b.SandboxIdentity("worker"))
        with pytest.raises(RuntimeError):
            async with app.spawn(
                mounts=work_mounts(),
                defer_compute=False,
            ):
                pass
        fresh = b.Sandbox.create(
            identity=b.SandboxIdentity("worker", 2), backend=client
        )
        async with fresh.spawn(
            mounts=work_mounts(),
            defer_compute=False,
        ) as rotated:
            assert rotated.instance_id != first.instance_id
        await fresh.close()
        async with asyncio.timeout(4):
            while await client.status():
                await asyncio.sleep(0.1)
        assert [e.action for e in events].count("allocate") == 2
    finally:
        await owner.close()
        await app.close()
        await other.close()
    assert not socket_path.exists()


async def test_cancel_retires_and_no_replay(socket_path):
    owner = b.InstanceManager(
        b.local_backend(volume_mode="sync"), socket_path, max_instances=1
    )
    await owner.start()
    box = b.Sandbox.create(
        identity="worker",
        backend=b.ManagedBackend(socket_path),
        workspace_mode="incremental",
    )
    try:
        async with box.spawn(defer_compute=False) as s:
            task = asyncio.create_task(s.bash("sleep 5", call_id="call"))
            await asyncio.sleep(0.2)
            assert await s.cancel("call")
            with pytest.raises(asyncio.CancelledError):
                await task
            with pytest.raises(RuntimeError, match="Lease ended"):
                await s.bash("true")
        async with asyncio.timeout(4):
            while owner.status():
                await asyncio.sleep(0.05)
    finally:
        await owner.close()
        await box.close()


async def test_manager_recovers_only_owned_orphans(socket_path):
    calls = []

    class Provider:
        async def reconcile(self, owner):
            calls.append(owner)

    backend = b.CubeSandboxBackend(
        "template",
        api_key="private",
        endpoint="https://api.invalid",
        sandbox_url="https://data.invalid",
        provider=Provider(),
    )
    owner = b.InstanceManager(backend, socket_path)
    stamp = Path(str(socket_path) + ".owner")
    stamp.write_text("f" * 64)
    await owner.start()
    try:
        assert calls == ["f" * 64]
    finally:
        await owner.close()
    assert not stamp.read_text()


@pytest.mark.parametrize("stop", ["revoke", "shutdown"])
async def test_interrupt_live_lease_without_replay(socket_path, stop):
    owner = b.InstanceManager(b.local_backend(volume_mode="sync"), socket_path)
    await owner.start()
    identity = b.SandboxIdentity("shared")
    box = b.Sandbox.create(
        identity=identity,
        backend=b.ManagedBackend(socket_path),
        workspace_mode="incremental",
        workspace_commit="completed",
    )
    try:
        async with box.spawn(mounts=work_mounts()) as s:
            await s.vfs.write_file("/workspace/log", "old")
            task = asyncio.create_task(s.bash("echo changed > workspace/log; sleep 20"))
            await asyncio.sleep(0.4)
            assert owner.status()[0]["leases"] == 1
            async with asyncio.timeout(6):
                if stop == "revoke":
                    await owner.revoke(identity)
                else:
                    await owner.close()
                with pytest.raises(RuntimeError):
                    await task
                with pytest.raises(RuntimeError):
                    await s.bash("true")
                assert await s.vfs.read_file("/workspace/log") == "old"
                while owner.status():
                    await asyncio.sleep(0.05)
            assert not (
                Path(tempfile.gettempdir())
                / f"best-sandbox-{os.geteuid()}"
                / f"best-work-{s._token}"
            ).exists()
    finally:
        await owner.close()
        await box.close()
