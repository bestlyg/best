import sys

import best_sandbox as b
import best_vfs as vfs
import pytest
from volume_fixtures import work_mounts

pytestmark = pytest.mark.asyncio


async def test_history_reuses_blocks_and_restores_one_file():
    store = vfs.MemoryVolume(capabilities=vfs.VolumeCapabilities.read_write())
    history = b.WorkspaceHistory(store)
    box = b.Sandbox.create()
    async with box.spawn(mounts=work_mounts()) as s:
        await s.vfs.mkdir("/workspace/sub")
        await s.vfs.upload("/workspace/sub/a", b"x" * (2 << 20))
        await s.vfs.write_file("/workspace/b", "before")
        first = await history.capture(s, "/workspace")
        assert (
            await history.capture(s, "/workspace") == first
            and len(await store.listdir("")) == 3
        )
        await s.vfs.write_file("/workspace/b", "after")
        await s.vfs.remove("/workspace/sub/a")
        second = await history.capture(s, "/workspace")
        assert await history.diff(first, second) == {
            "added": [],
            "changed": ["b"],
            "removed": ["sub/a"],
        }
        view = await history.open(first)
        assert await view.read("b") == b"before"
        assert [item.name for item in await view.listdir("sub")] == ["a"]
        assert await view.read_range("sub/a", (1 << 20) - 2, 4) == b"xxxx"
        with pytest.raises(PermissionError):
            await view.unlink("b")
        await history.restore(s, first, mount="/workspace", path="sub/a")
        assert await s.vfs.read_file("/workspace/b") == "after"
        assert [len(chunk) async for chunk in history.read(first, "sub/a")] == [
            1 << 20,
            1 << 20,
        ]
        with pytest.raises(FileExistsError):
            await history.restore(s, first, mount="/workspace")
        await history.restore(s, first, mount="/workspace", replace=True)
        assert await history.capture(s, "/workspace") == first
        await store.commit(first, b"[]", version=first)
        with pytest.raises(ValueError, match="digest"):
            await history.restore(s, first, mount="/workspace", replace=True)
    await box.close()


async def test_limits_from_base_toml(tmp_path):
    cfg = tmp_path / "sandbox.toml"
    cfg.write_text(
        '[sandbox]\nworkspace_mode="incremental"\n[sandbox.limits]\nfiles=2\nworkspace_bytes=16\noutput_bytes=8\ntimeout=1\n'
    )
    base = b.SandboxConfig.from_file(cfg)
    box = base.create()
    async with box.spawn(mounts=work_mounts()) as s:
        assert (await s.bash("printf 123456789", max_output_bytes=1024)).exit_code != 0
        assert (await s.bash("sleep 5", timeout=5)).timed_out
        with pytest.raises(RuntimeError):
            await s.bash("touch a b c", cwd="/workspace")
        assert not await s.vfs.listdir("/workspace")
        with pytest.raises(RuntimeError):
            await s.bash("echo 123456789123456789 > x", cwd="/workspace")
        assert not await s.vfs.listdir("/workspace")
    b.SandboxConfig.from_files([cfg, cfg])
    await box.close()


@pytest.mark.skipif(sys.platform not in ("darwin", "linux"), reason="Unix rlimits")
async def test_cpu_and_file_limits():
    box = b.Sandbox.create(limits=b.ResourceLimits(cpu_seconds=1, file_bytes=4096))
    async with box.spawn(mounts=work_mounts()) as s:
        assert (await s.bash("ulimit -t")).stdout.strip() == "1"
        timed = await s.bash("while :; do :; done", timeout=6)
        assert timed.exit_code != 0 and not timed.timed_out
        # A buffered write can fail only on close. Make that error part of the
        # script instead of leaving it to Python's file finalizer.
        result = await s.python(
            "with open('workspace/out', 'wb') as f: f.write(b'x' * 65536)"
        )
        assert result.exit_code != 0 and not await s.vfs.listdir("/workspace")
    await box.close()


@pytest.mark.skipif(sys.platform != "linux", reason="Linux rlimits")
async def test_linux_process_and_memory_limits():
    box = b.Sandbox.create(
        limits=b.ResourceLimits(processes=4096, memory_bytes=128 << 20)
    )
    async with box.spawn() as s:
        result = await s.python(
            "import resource;print(resource.getrlimit(resource.RLIMIT_NPROC)[0]);print(resource.getrlimit(resource.RLIMIT_AS)[0]); a=bytearray(256<<20)"
        )
        assert (
            result.stdout.split() == ["4096", str(128 << 20)] and result.exit_code != 0
        ), result
    await box.close()


@pytest.mark.skipif(sys.platform != "linux", reason="Linux process namespace")
async def test_cancel_reaps_background_descendants():
    import asyncio
    import secrets
    from pathlib import Path

    marker = secrets.token_hex(16)

    def alive():
        for proc in Path("/proc").glob("[0-9]*/cmdline"):
            try:
                if marker.encode() in proc.read_bytes():
                    return True
            except OSError:
                continue
        return False

    box = b.Sandbox.create()
    try:
        async with box.spawn() as s:
            task = asyncio.create_task(
                s.bash(f"bash -c 'exec -a {marker} sleep 30' & wait", call_id="tree")
            )
            async with asyncio.timeout(6):
                while not alive():
                    await asyncio.sleep(0.05)
            assert await s.cancel("tree")
            with pytest.raises(asyncio.CancelledError):
                await task
            async with asyncio.timeout(4):
                while alive():
                    await asyncio.sleep(0.05)
    finally:
        await box.close()


async def test_history_range_checks_only_requested_blocks():
    store = vfs.MemoryVolume(capabilities=vfs.VolumeCapabilities.read_write())
    history = b.WorkspaceHistory(store)
    box = b.Sandbox.create()
    try:
        async with box.spawn(mounts=work_mounts()) as s:
            await s.vfs.upload("/workspace/x", b"a" * (1 << 20) + b"last")
            view = await history.open(await history.capture(s, "/workspace"))
            await store.unlink(vfs.sha256_digest(b"last"))
            assert await view.read_range("x", 0, 2) == b"aa"
            with pytest.raises(FileNotFoundError):
                await view.read_range("x", 1 << 20, 1)
            with pytest.raises(FileNotFoundError):
                await view.read("x")
    finally:
        await box.close()
