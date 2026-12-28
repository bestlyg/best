import asyncio
import os
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import best_sandbox as b
import best_vfs as vfs
import pytest
from volume_fixtures import work_mounts

pytestmark = pytest.mark.asyncio


async def test_policy_defaults_and_configuration(tmp_path):
    assert b.SandboxLifecycle() == b.SandboxLifecycle(900, 3600, 60)
    for value in (
        None,
        [],
        {"unknown": 1},
        {"session_idle_seconds": True},
        {"session_max_seconds": 86401},
        {"session_idle_seconds": -1},
        {"cleanup_interval_seconds": 0},
        {"cleanup_interval_seconds": 3601},
        {"session_max_seconds": 0.5},
    ):
        with pytest.raises(ValueError):
            b.SandboxConfig({"lifecycle": value})
    path = tmp_path / "sandbox.toml"
    path.write_text(
        "[sandbox.lifecycle]\nsession_idle_seconds = 0\nsession_max_seconds = 0\n"
    )
    cfg = b.SandboxConfig.from_file(path)
    b.SandboxConfig.from_files([path, path])
    with pytest.raises(ValueError):
        cfg.create(lifecycle=b.SandboxLifecycle())
    box = cfg.create()
    async with box.spawn():
        assert box._timer is None
    await box.close()


async def test_sweep_respects_busy_sessions_and_refreshes_on_completion():
    gate = asyncio.Event()

    class SlowVolume(vfs.MemoryVolume):
        async def read(self, *args, **kwargs):
            await gate.wait()
            return await super().read(*args, **kwargs)

    async def wait(*_):
        await gate.wait()
        return {"exitCode": 0}

    box = b.Sandbox.create(
        lifecycle=b.SandboxLifecycle(1, 0, 1),
        mounts={"/data": SlowVolume({"n": "42"})},
        services={"wait": wait},
        backend=b.SandboxBackend.create(
            name="custom",
            open=AsyncMock(return_value=SimpleNamespace(run=wait, close=AsyncMock())),
        ),
    )
    async with (
        box.spawn() as idle,
        box.spawn() as service,
        box.spawn() as reader,
        box.spawn() as script,
    ):
        pending = asyncio.gather(
            service.call("wait", None),
            reader.vfs.read_file("/data/n"),
            script.bash("wait"),
        )
        async with asyncio.timeout(5):
            while box.get(idle.sandbox_id) is not None:
                await asyncio.sleep(0.05)
        assert len(box.list()) == 3
        gate.set()
        assert (await pending)[1] == "42"
        assert len(await reader.vfs.listdir("/")) == 1
        with pytest.raises(RuntimeError, match="Session closed"):
            await idle.vfs.listdir("/")
        async with asyncio.timeout(5):
            while box.list():
                await asyncio.sleep(0.05)
        assert box._timer is None
    await box.close()


async def test_max_age_cancels_script_and_queue():
    async def run(*args):
        await asyncio.sleep(20)

    handle = SimpleNamespace(run=run, close=AsyncMock())
    box = b.Sandbox.create(
        backend=b.SandboxBackend.create(
            name="custom", open=AsyncMock(return_value=handle)
        ),
        lifecycle=b.SandboxLifecycle(0, 1, 60),
    )
    async with box.spawn() as s:
        async with asyncio.timeout(5):
            results = await asyncio.gather(
                s.bash("sleep"), s.bash("next"), return_exceptions=True
            )
        assert all(isinstance(e, asyncio.CancelledError) for e in results)
    handle.close.assert_awaited_once()
    await box.close()


async def test_cascading_shutdown_preserves_external_volume_and_frees_private_view():
    trace = []

    async def factory(scope):
        async def close():
            trace.append(scope.sandbox_id)

        return SimpleNamespace(close=close)

    backend = b.SandboxBackend.create(name="custom", open=factory)
    backend.close = AsyncMock(side_effect=lambda: trace.append("backend"))
    vol = vfs.MemoryVolume({"n": "saved"}, capabilities=vfs.VolumeCapabilities.read_write())
    box = b.Sandbox.create(backend=backend)
    async with (
        box.spawn(
            mounts=work_mounts(),
            defer_compute=False,
        ) as a,
        box.spawn(mounts={"/workspace": vol}, defer_compute=False) as other,
    ):
        await a.vfs.write_file("/workspace/n", "discard")
        await asyncio.gather(box.close(), a.close(), box.close())
        assert not box.list() and not a.mounts and not other.mounts
        assert trace[-1] == "backend" and sorted(trace[:-1]) == sorted(
            [a.sandbox_id, other.sandbox_id]
        )
        assert await vol.read("n") == b"saved"
        with pytest.raises(RuntimeError, match="Sandbox closed"):
            async with box.spawn(mounts=work_mounts()):
                pytest.fail("new session after shutdown")
    backend.close.assert_awaited_once()


async def test_close_during_preallocation():
    entered = asyncio.Event()

    async def factory(scope):
        entered.set()
        await asyncio.sleep(20)

    box = b.Sandbox.create(backend=b.SandboxBackend.create(name="custom", open=factory))

    async def open_session():
        async with box.spawn(defer_compute=False):
            pytest.fail("late session")

    pending = asyncio.create_task(open_session())
    await entered.wait()
    async with asyncio.timeout(3):
        await box.close()
        with pytest.raises(asyncio.CancelledError):
            await pending
    assert not box.list()


@pytest.mark.skipif(os.name == "nt", reason="Unix local worker")
async def test_real_cache_purged_on_automatic_close():
    box = b.SandboxConfig(
        {
            "lifecycle": {"session_idle_seconds": 1, "cleanup_interval_seconds": 1},
            "workspace_mode": "incremental",
        }
    ).create()
    async with box.spawn(mounts=work_mounts()) as s:
        await s.vfs.write_file("/workspace/n", "1")
        assert (await s.bash("cat workspace/n")).stdout == "1"
        cache = (
            Path(tempfile.gettempdir())
            / f"best-sandbox-{os.geteuid()}"
            / f"best-work-{s._token}"
        )
        assert cache.exists()
        async with asyncio.timeout(5):
            while box.list():
                await asyncio.sleep(0.05)
        assert not cache.exists()
    await box.close()


async def test_cleanup_failure_does_not_skip_siblings_or_backend():
    events = []

    async def acquire(scope):
        async def close():
            events.append(scope.session_id)
            if scope.session_id == "broken":
                raise RuntimeError("release failure")

        return SimpleNamespace(close=close)

    backend = b.SandboxBackend.create(name="custom", open=acquire)
    backend.close = AsyncMock(side_effect=lambda: events.append("backend"))
    box = b.Sandbox.create(backend=backend)
    async with box.spawn(session_id="ok", defer_compute=False):
        with pytest.raises(RuntimeError, match="release failure"):
            async with box.spawn(session_id="broken", defer_compute=False):
                with pytest.raises(RuntimeError, match="release failure"):
                    await box.close()
    assert events[-1] == "backend"
    assert sorted(events[:-1]) == ["broken", "ok"]
    assert box.list() == []


@pytest.mark.skipif(os.name == "nt", reason="Unix pipe cancellation")
async def test_shutdown_during_blocked_worker_callback(monkeypatch):
    from best_sandbox._workspace import Transfer

    ready = asyncio.Event()

    async def stalled(self, frame):
        ready.set()
        await asyncio.sleep(20)

    monkeypatch.setattr(Transfer, "dispatch", stalled)
    box = b.Sandbox.create(workspace_mode="incremental")
    async with box.spawn(mounts=work_mounts()) as session:
        await session.vfs.write_file("/workspace/input", "example")
        job = asyncio.create_task(session.bash("true"))
        await asyncio.wait_for(ready.wait(), 5)
        # Graceful EOF must wake the callback reader before the four-second
        # SIGKILL fallback, or the worker cannot drop its temporary directory.
        await asyncio.wait_for(box.close(), 3)
        with pytest.raises(asyncio.CancelledError):
            await job
    assert not box.list()
