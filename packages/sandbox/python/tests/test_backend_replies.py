import json
from pathlib import Path

import best_sandbox as b
import best_vfs as vfs
import pytest
from volume_fixtures import work_mounts

pytestmark = pytest.mark.asyncio
cases = json.loads(
    (Path(__file__).parents[2] / "contracts/backend-replies.json").read_text(
        encoding="utf-8"
    )
)


def create(reply, **options):
    async def run(scope, frame, dispatch):
        return reply

    return b.Sandbox.create(
        backend=b.SandboxBackend.create(name="test", run=run),
        mounts={"/input": vfs.MemoryVolume()},
        **options,
    )


@pytest.mark.parametrize("reply", cases["invalid"].values(), ids=cases["invalid"])
async def test_reject_reply_before_publishing(reply):
    box = create(
        reply, limits=b.ResourceLimits(files=2, file_bytes=2, workspace_bytes=3)
    )
    try:
        async with box.spawn(mounts=work_mounts()) as s:
            await s.vfs.write_file("/workspace/x", "ok")
            with pytest.raises((ValueError, TypeError, PermissionError)):
                await s.bash("test", max_output_bytes=3)
            assert await s.vfs.read_file("/workspace/x") == "ok"
    finally:
        await box.close()


@pytest.mark.parametrize("reply", cases["valid"])
async def test_valid_reply(reply):
    box = create(
        reply, limits=b.ResourceLimits(files=2, file_bytes=2, workspace_bytes=3)
    )
    try:
        async with box.spawn(mounts=work_mounts()) as s:
            result = await s.bash("test", max_output_bytes=3)
            assert result.output_limited is reply.get("outputLimited", False)
            assert result.timed_out is reply.get("timedOut", False)
            if "trees" in reply:
                assert await s.vfs.read_file("/workspace/x") == "AB"
    finally:
        await box.close()


async def test_manual_commit_owns_result():
    tree = {"x": "QUJD"}
    box = create(
        {"exitCode": 0, "trees": {"workspace": tree}}, workspace_commit="manual"
    )
    try:
        async with box.spawn(mounts=work_mounts()) as s:
            await s.bash("test")
            tree["x"] = "REVG"
            await s.commit()
            assert await s.vfs.read_file("/workspace/x") == "ABC"
    finally:
        await box.close()


async def test_sync_input_budget_stops_before_read():
    reads = []

    class Count(vfs.MemoryVolume):
        async def read(self, path, *, max_bytes):
            reads.append(max_bytes)
            return await super().read(path, max_bytes=max_bytes)

    async def execute(job):
        pytest.fail("oversized input reached provider")

    box = b.Sandbox.create(
        backend=b.SyncBackend(execute),
        limits=b.ResourceLimits(workspace_bytes=3),
        mounts={root: Count({"x": "12"}) for root in ("/a", "/b", "/c")},
    )
    try:
        async with box.spawn() as s:
            with pytest.raises(ValueError, match="transfer"):
                await s.bash("test")
            assert reads == [3]
    finally:
        await box.close()


async def test_call_limits_cannot_use_coercion_or_fractional_bytes():
    box = create({"exitCode": 0})
    try:
        async with box.spawn() as s:
            for options in (
                {"timeout": True},
                {"max_output_bytes": 1.5},
                {"max_output_bytes": "1"},
            ):
                with pytest.raises(ValueError, match="execution limits"):
                    await s.bash("test", **options)
                with pytest.raises(ValueError, match="execution limits"):
                    s.bind_runtime("bash", **options)
    finally:
        await box.close()


async def test_sync_overflow_never_publishes_and_delta_has_a_separate_budget():
    async def execute(job):
        if job.code == "overflow":
            return b.SyncResult(1, output_limited=True, files={"/workspace/old": b"no"})
        return b.SyncResult(0, files={"/workspace/new": b"ok"})

    box = b.Sandbox.create(
        backend=b.SyncBackend(execute),
        limits=b.ResourceLimits(workspace_bytes=2),
        workspace_commit="completed",
    )
    try:
        async with box.spawn(mounts=work_mounts()) as s:
            await s.vfs.write_file("/workspace/old", "ab")
            assert (await s.bash("overflow")).output_limited
            assert await s.vfs.read_file("/workspace/old") == "ab"
            await s.bash("add")
            assert await s.vfs.read_file("/workspace/new") == "ok"
    finally:
        await box.close()


async def test_sync_reads_unknown_size_once_and_resets_budget_per_call():
    reads = []

    class Count(vfs.MemoryVolume):
        async def listdir(self, path):
            return [vfs.VolumeEntry("x", "file")]

        async def read(self, path, *, max_bytes):
            reads.append(max_bytes)
            return await super().read(path, max_bytes=max_bytes)

    async def execute(job):
        return b.SyncResult(0)

    box = b.Sandbox.create(
        backend=b.SyncBackend(execute),
        limits=b.ResourceLimits(workspace_bytes=5, file_bytes=4),
        mounts={
            root: Count({"x": "12"}, capabilities=vfs.VolumeCapabilities.read_write())
            for root in ("/a", "/b")
        },
    )
    try:
        async with box.spawn() as s:
            await s.bash("first")
            await s.bash("second")
            assert reads == [4, 3, 4, 3]
    finally:
        await box.close()


async def test_direct_sync_handle_validates_both_directions():
    calls = []

    async def execute(job):
        calls.append(job.code)
        if job.code == "path":
            return b.SyncResult(0, files={"/workspace/a/x": b"x"})
        return b.SyncResult(0, stdout="too long")

    backend = b.SyncBackend(execute)
    box = b.Sandbox.create(backend=backend, limits=b.ResourceLimits(workspace_bytes=2))
    try:
        async with box.spawn(mounts=work_mounts()) as s:
            handle = await backend.open(s.scope)
            try:
                for code, content, error in (
                    ("large", "QUJD", "transfer"),
                    ("bad", "!", "Base64"),
                    ("out", "YQ==", "Output"),
                    ("path", "", "parent"),
                ):
                    frame = {
                        "protocol": 10,
                        "kind": "bash",
                        "code": code,
                        "timeout": 1,
                        "maxOutput": 2,
                        "commands": [],
                        "denyWrite": [],
                        "mounts": {
                            "workspace": {
                                "mode": "sync",
                                "writable": True,
                                "files": {"x": content},
                            }
                        },
                    }
                    with pytest.raises(ValueError, match=error):
                        await handle.run(frame, None)
                assert calls == ["out", "path"]
            finally:
                await handle.close()
    finally:
        await box.close()
