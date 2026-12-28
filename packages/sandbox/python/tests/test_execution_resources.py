import asyncio
from unittest.mock import AsyncMock

import best_sandbox as b
import best_vfs as vfs
import pytest
from best_sandbox._budget import Budget
from best_sandbox._metadata import DirectoryCache
from pydantic import BaseModel
from volume_fixtures import work_mounts

pytestmark = pytest.mark.asyncio


class Empty(BaseModel):
    pass


async def test_ephemeral_resources_and_revocation():
    events = []
    command = b.Command(
        "probe", input=Empty, output=Empty, handler=lambda scope, args: Empty()
    )

    async def prepare(scope):
        await asyncio.sleep(0)
        if scope.env.get("CASE") == "fail":
            raise PermissionError("revoked")
        if scope.env.get("CASE") == "grant":
            return b.ExecutionResources(
                mounts={"/input": vfs.MemoryVolume({"run.sh": 'printf "$TAG"; probe'})},
                env={"TAG": "ready"},
                commands=[command],
            )
        if scope.env.get("CASE") == "bad":
            return b.ExecutionResources(
                mounts={
                    "/input": vfs.MemoryVolume(
                        capabilities=vfs.VolumeCapabilities.read_write()
                    )
                }
            )
        return b.ExecutionResources()

    box = b.Sandbox.create(
        plugins=[
            b.SandboxPlugin(
                on_before_execute=prepare, on_session_invalidated=events.append
            )
        ]
    )
    async with box.spawn() as s:
        with pytest.raises(PermissionError):
            await s.bash("false", env={"CASE": "fail"})
        assert s.instance_id is None
        with pytest.raises(ValueError, match="read-only"):
            await s.bash("false", env={"CASE": "bad"})
        r = await s.run_file("/input/run.sh", env={"CASE": "grant"})
        assert r.exit_code == 0 and r.stdout.startswith("ready{"), r
        assert "/input" not in s.inspect()["mounts"]
        assert (
            await s.bash('test -z "$TAG" && test ! -e input && ! command -v probe')
        ).exit_code == 0
        await asyncio.gather(
            s.invalidate("permission_revoked"), s.invalidate("identity_changed")
        )
        assert [e.reason for e in events] == ["permission_revoked"]
        with pytest.raises(RuntimeError, match="closed"):
            await s.bash("false")
    await box.close()


async def test_sync_report_manual_conflict():
    box = b.Sandbox.create(workspace_commit="manual")
    async with box.spawn(mounts=work_mounts()) as s:
        await s.bash("echo a >workspace/a; echo b >workspace/b")
        assert s.last_sync.status == "pending" and len(s.last_sync.pending) == 2
        await s.commit()
        assert s.last_sync.complete and len(s.last_sync.written) == 2
        await s.bash("rm workspace/b; echo z >workspace/a")
        await s.vfs.upload("/workspace/a", b"external")
        with pytest.raises(FileExistsError):
            await s.commit()
        assert s.last_sync.conflicts == ("/workspace/a",)
        assert len(s.last_sync.pending) == 2 and not s.last_sync.deleted
        await s.discard()
        assert s.last_sync.status == "discarded"
        await s.bash("rm workspace/b")
        await s.commit()
        assert s.last_sync.deleted == ("/workspace/b",)
    await box.close()


async def test_manual_commit_can_resume_without_replaying_a_confirmed_write():
    writes = []

    class Intermittent(vfs.MemoryVolume):
        fail = True

        async def commit(self, path, content, *, version):
            if path == "b" and self.fail:
                self.fail = False
                raise OSError("temporary write failure")
            result = await super().commit(path, content, version=version)
            writes.append(path)
            return result

    volume = Intermittent(
        {"a": b"1", "b": b"2"}, capabilities=vfs.VolumeCapabilities.read_write()
    )
    calls = []

    async def run(job):
        calls.append(job)
        return b.SyncResult(exit_code=0, files={"/work/a": b"A", "/work/b": b"B"})

    box = b.Sandbox.create(
        backend=b.SyncBackend(run), mounts={"/work": volume}, workspace_commit="manual"
    )
    try:
        async with box.spawn() as session:
            await session.bash("job")
            with pytest.raises(OSError, match="temporary write failure"):
                await session.commit()
            assert session.last_sync.pending == ("/work/b",)
            await session.commit()
            assert session.last_sync.complete
            assert writes == ["a", "b"]
            assert len(calls) == 1
    finally:
        await box.close()


async def test_batch_directory_cache(tmp_path):
    path = tmp_path / "db"
    writer = vfs.DatabaseVolume(path, "n", capabilities=vfs.VolumeCapabilities.read_write())
    await writer.mkdir("a")
    await writer.commit("a/ok", b"x", version=None)
    db = vfs.DatabaseVolume(path, "n")
    assert await db.list_tree("", 1, 65536) is None
    assert await db.list_tree("", 100, 32) is None
    db.list_tree = AsyncMock(wraps=db.list_tree)
    for denied in [False, True]:
        budget = Budget(b.ResourceLimits())
        try:
            view = b.VirtualFileSystem(
                {"/data": db},
                permissions=b.SandboxPermissions(
                    deny_read=("/data/a/ok",) if denied else ()
                ),
            )
            cache = DirectoryCache(view, budget)
            await cache.get("/data")
            entries, _ = await cache.get("/data/a")
            assert [e.name for e in entries] == ([] if denied else ["ok"])
            assert db.list_tree.await_count == 1
        finally:
            budget.close()


async def test_cloud_retire_existing_and_retry():
    vms = []

    class VM:
        def __init__(self):
            self.sandbox_id = str(len(vms))
            self.commands = self
            self.set_timeout = AsyncMock()
            self.kill = AsyncMock()

        async def run(self, cmd, **opts):
            if "prepare probe " in cmd:
                await opts["on_stdout"]("cached")
                return AsyncMock()
            self.receive = opts["on_stdout"]
            return self

        async def send_stdin(self, data):
            pass

        async def wait(self):
            await self.receive('{"result":{"exitCode":1}}\n')

    async def provider(**opts):
        vms.append(VM())
        return vms[-1]

    backend = b.E2BSandboxBackend(
        "t",
        api_key="fixture",
        provider=provider,
        idle_seconds=10,
        failure_retention_seconds=20,
        max_instances=2,
    )
    box = b.Sandbox.create(backend=backend)
    async with box.spawn(defer_compute=False) as s:
        scope = s.scope
    with pytest.raises(RuntimeError, match="unavailable"):
        await backend.open_existing(scope, "wrong")
    async with b.Sandbox.create(backend=backend, identity="other").spawn() as other:
        with pytest.raises(RuntimeError, match="unavailable"):
            await backend.open_existing(other.scope, "0")
    h = await backend.open_existing(scope, "0")
    await h.close()
    assert len(vms) == 1
    async with box.spawn() as s:
        assert (await s.bash("false")).exit_code == 1
    vms[0].set_timeout.assert_awaited_with(20)
    with pytest.raises(RuntimeError):
        await backend.open_existing(scope, "0")
    async with box.spawn(defer_compute=False) as s:
        assert s.instance_id == "1"
        missing = RuntimeError()
        missing.status_code = 404
        vms[1].kill.side_effect = [TimeoutError(), missing]
        await s.invalidate("permission_revoked")
    assert vms[1].kill.await_count == 2
    denied = PermissionError("denied")
    denied.status_code = 403
    with pytest.raises(PermissionError):
        async with box.spawn(defer_compute=False) as s:
            vms[2].kill.side_effect = [denied, None]
            await s.invalidate("permission_revoked")
    assert vms[2].kill.await_count == 1
    with pytest.raises(RuntimeError, match="cleanup pending"):
        await backend.open(scope)
    await box.close()
    assert vms[2].kill.await_count == 2
    vms[0].kill.assert_awaited_once()


async def test_sync_report_partial_write_and_automatic_skip():
    class Partial(vfs.MemoryVolume):
        async def commit(self, path, data, *, version):
            if path == "b":
                raise OSError("quota")
            return await super().commit(path, data, version=version)

    volume = Partial(capabilities=vfs.VolumeCapabilities.read_write())
    box = b.Sandbox.create()
    async with box.spawn(mounts={"/workspace": volume}) as s:
        with pytest.raises(OSError, match="quota"):
            await s.bash("echo a >workspace/a; echo b >workspace/b")
        assert s.last_sync.status == "failed"
        assert s.last_sync.written == ("/workspace/a",)
        assert s.last_sync.pending == ("/workspace/b",)
        assert await s.vfs.read_file("/workspace/a") == "a\n"
        await s.bash("false")
        assert s.last_sync.status == "skipped" and not s.last_sync.complete
    await box.close()


async def test_cancel_during_preparation_never_allocates():
    entered = asyncio.Event()
    calls = []

    async def prepare(_):
        entered.set()
        await asyncio.Future()

    async def allocate(scope):
        calls.append(scope)
        raise AssertionError

    box = b.Sandbox.create(
        backend=b.SandboxBackend.create(name="check", open=allocate),
        plugins=[b.SandboxPlugin(on_before_execute=prepare)],
    )
    async with box.spawn() as s:
        job = asyncio.create_task(s.bash("false"))
        await asyncio.wait_for(entered.wait(), 2)
        await asyncio.wait_for(s.invalidate("permission_revoked"), 2)
        with pytest.raises(asyncio.CancelledError):
            await job
    assert not calls
    await box.close()
