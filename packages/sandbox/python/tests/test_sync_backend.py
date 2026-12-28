import asyncio

import best_sandbox as b
import best_vfs as vfs
import pytest
from volume_fixtures import work_mounts

pytestmark = pytest.mark.asyncio


async def test_sync_file_entry_permissions_and_manual_delta(monkeypatch):
    monkeypatch.setattr(
        b.backends, "_local_pipe", lambda *_: pytest.fail("unexpected local execution")
    )

    async def execute(job):
        assert job.scope.env == {"LABEL": "new"}
        assert (job.code, job.kind, job.entry) == ("", "bash", "/input/main.sh")
        assert (job.argv, job.stdin, job.cwd) == (("a",), "b", "/workspace")
        assert job.files["/input/main.sh"] == b"example"
        assert "/input/secret" not in job.files
        assert job.writable_mounts == ("/workspace",)
        return b.SyncResult(
            0,
            stdout="ok",
            files={"/workspace/new": None, "/workspace/new/bin": b"\xff"},
            removed=["/workspace/old"],
        )

    box = b.Sandbox.create(
        backend=b.SyncBackend(execute),
        mounts={"/input": vfs.MemoryVolume({"main.sh": "example", "secret": "x"})},
        permissions=b.SandboxPermissions(deny_read=("/input/secret",)),
        workspace_commit="manual",
        env={"LABEL": "old"},
    )
    try:
        async with box.spawn(mounts=work_mounts()) as s:
            await s.vfs.write_file("/workspace/old", "delete")
            await s.vfs.write_file("/workspace/keep", "keep")
            r = await s.run_file(
                "/input/main.sh",
                argv=["a"],
                stdin="b",
                cwd="/workspace",
                env={"LABEL": "new"},
            )
            assert r.stdout == "ok"
            assert await s.vfs.read_file("/workspace/old") == "delete"
            await s.commit()
            assert await s.vfs.read_file("/workspace/keep") == "keep"
            assert await s.vfs.download("/workspace/new/bin") == b"\xff"
            with pytest.raises(FileNotFoundError):
                await s.vfs.read_file("/workspace/old")
    finally:
        await box.close()


async def test_rejected_updates_never_publish():
    async def execute(job):
        if job.code == "failure":
            return b.SyncResult(1, files={"/workspace/x": b"bad"})
        if job.code == "oversize":
            return b.SyncResult(
                0, stdout="好", stderr="!", files={"/workspace/x": b"bad"}
            )
        return b.SyncResult(0, files={"/workspace/x": b"bad", job.code: b"x"})

    box = b.Sandbox.create(
        backend=b.SyncBackend(execute),
        mounts={"/input": vfs.MemoryVolume()},
        permissions=b.SandboxPermissions(deny_write=("/workspace/no",)),
    )
    try:
        async with box.spawn(mounts=work_mounts()) as s:
            await s.vfs.write_file("/workspace/x", "base")
            for path in [
                "/input/other",
                "/workspace/no",
                "/workspace/../x",
                "/unknown/y",
                "/workspace/none/x",
                "oversize",
            ]:
                with pytest.raises((ValueError, PermissionError)):
                    await s.bash(path, max_output_bytes=3)
            assert (await s.bash("failure")).exit_code == 1
            assert await s.vfs.read_file("/workspace/x") == "base"
    finally:
        await box.close()


async def test_sync_refuses_unsupported_features_and_excess_data():
    async def execute(job):
        pytest.fail("unsafe job reached provider")

    backend = b.SyncBackend(execute)
    with pytest.raises(NotImplementedError, match="stream"):
        b.Sandbox.create(backend=backend, workspace_mode="incremental")
    for options, match in [
        ({"permissions": b.SandboxPermissions(network="allow")}, "offline"),
        ({"limits": b.ResourceLimits(processes=1)}, "OS limits"),
        ({"limits": b.ResourceLimits(workspace_bytes=3)}, "transfer"),
    ]:
        box = b.Sandbox.create(
            backend=backend,
            mounts={
                "/a": vfs.MemoryVolume({"x": "aa"}),
                "/b": vfs.MemoryVolume({"y": "bb"}),
            },
            **options,
        )
        try:
            with pytest.raises((ValueError, NotImplementedError), match=match):
                async with box.spawn() as s:
                    await s.bash("job")
        finally:
            await box.close()


async def test_sync_cancel_reaches_service():
    started = asyncio.Event()
    stopped = asyncio.Event()

    async def execute(job):
        started.set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            # Simulate a transport returning a response as the cancel request arrives.
            return b.SyncResult(0, files={"/workspace/late": b"stale"})
        finally:
            stopped.set()

    box = b.Sandbox.create(backend=b.SyncBackend(execute))
    try:
        async with box.spawn(mounts=work_mounts()) as s:
            call = asyncio.create_task(s.bash("job", call_id="job"))
            await asyncio.wait_for(started.wait(), 2)
            assert await s.cancel("job")
            with pytest.raises(asyncio.CancelledError):
                await call
            assert stopped.is_set()
            with pytest.raises(FileNotFoundError):
                await s.vfs.read_file("/workspace/late")
    finally:
        await box.close()
