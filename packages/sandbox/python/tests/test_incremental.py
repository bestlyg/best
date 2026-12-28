import asyncio

import best_sandbox as b
import best_vfs as vfs
import pytest
from volume_fixtures import work_mounts

pytestmark = pytest.mark.asyncio


async def test_incremental_blocks_and_replacement():
    counts = []

    def record(event):
        counts.append((event.sent_bytes, event.received_bytes))

    box = b.Sandbox.create(
        workspace_mode="incremental",
        workspace_commit="completed",
        plugins=[b.SandboxPlugin(on_workspace_transfer=record)],
    )
    async with box.spawn(mounts=work_mounts()) as s:
        m = 1 << 20
        await s.vfs.upload("/workspace/one", b"x" * (9 * m))
        for _ in range(3):
            assert (
                await s.bash('test -f "${BEST_SANDBOX_ROOT%/}/workspace/one"')
            ).exit_code == 0
        await s.vfs.upload("/workspace/two", b"y" * (24 * m))
        result = await s.bash(
            'cd "${BEST_SANDBOX_ROOT%/}/workspace"; echo ok > log; exit 7'
        )
        assert (
            result.exit_code == 7 and await s.vfs.read_file("/workspace/log") == "ok\n"
        )
        assert counts == [(9 * m, 0), (0, 0), (0, 0), (24 * m, 3)]
        result = await s.bash(
            'cd "${BEST_SANDBOX_ROOT%/}/workspace"; rm one log; mkdir log; echo hello > log/sub; : > empty'
        )
        assert result.exit_code == 0 and counts[-1] == (0, 6)
        assert await s.vfs.listdir("/workspace") == [
            vfs.VolumeEntry("empty", "file", 0),
            vfs.VolumeEntry("log", "directory"),
            vfs.VolumeEntry("two", "file", 24 * m),
        ]
        await s.bash(
            'cd "${BEST_SANDBOX_ROOT%/}/workspace"; rm -r log; echo hello > log'
        )
        assert await s.vfs.read_file("/workspace/log") == "hello\n"
        assert counts[-1] == (0, 6)
        await s.vfs.upload("/workspace/big", bytes(64 * m))
        assert (await s.bash("true")).exit_code == 0 and counts[-1] == (64 * m, 0)
    await box.close()


@pytest.mark.parametrize("mode", ["sync", "incremental"])
async def test_manual_and_conflicts(mode):
    box = b.Sandbox.create(workspace_mode=mode, workspace_commit="manual")
    async with box.spawn(mounts=work_mounts()) as s:
        path = "/workspace/log"
        script = 'echo diagnostic > "${BEST_SANDBOX_ROOT%/}/workspace/log"; exit 7'
        await s.bash(script)
        assert not await s.vfs.listdir("/workspace")
        with pytest.raises(RuntimeError, match="discard"):
            await s.bash("true")
        await s.discard()
        await s.bash(script)
        await s.commit()
        assert await s.vfs.read_file(path) == "diagnostic\n"
        await s.bash('echo guest > "${BEST_SANDBOX_ROOT%/}/workspace/log"')
        await s.vfs.write_file(path, "host")
        with pytest.raises(FileExistsError):
            await s.commit()
        await s.discard()
        assert await s.vfs.read_file(path) == "host"
    await box.close()


async def test_completed_requires_terminal_result():
    box = b.Sandbox.create(workspace_mode="incremental", workspace_commit="completed")
    async with box.spawn(mounts=work_mounts()) as s:
        assert not (await s.bash("exit 124")).timed_out
        result = await s.bash(
            'echo ok > "${BEST_SANDBOX_ROOT%/}/workspace/log"; sleep 3', timeout=0.5
        )
        assert result.timed_out and await s.vfs.read_file("/workspace/log") == "ok\n"
        await s.bash(
            'echo bad > "${BEST_SANDBOX_ROOT%/}/workspace/log"; echo abc',
            max_output_bytes=1,
        )
        task = asyncio.create_task(
            s.bash(
                'echo no > "${BEST_SANDBOX_ROOT%/}/workspace/log"; sleep 5',
                call_id="cancel",
            )
        )
        await asyncio.sleep(0.2)
        assert await s.cancel("cancel")
        with pytest.raises(asyncio.CancelledError):
            await task
        assert await s.vfs.read_file("/workspace/log") == "ok\n"
    await box.close()


async def test_oversized_replacement_rejects_execution_and_preserves_host():
    events = []
    box = b.Sandbox.create(
        workspace_mode="incremental",
        limits=b.ResourceLimits(file_bytes=4096),
        plugins=[b.SandboxPlugin(on_workspace_transfer=events.append)],
    )
    async with box.spawn(mounts=work_mounts()) as s:
        path = "/workspace/report"
        await s.vfs.write_file(path, "old")
        assert (await s.bash("cat workspace/report")).stdout == "old"
        await s.vfs.upload(path, bytes(4097))
        with pytest.raises(ValueError, match="limit"):
            await s.bash("echo overwrite > workspace/report")
        assert len(events) == 1
        assert await s.vfs.download(path) == bytes(4097)
        await s.vfs.remove(path)
        assert (await s.bash("test ! -e workspace/report")).exit_code == 0
        assert events[-1].sent_bytes == 0
    await box.close()


async def test_transfer_clocks_are_separate_from_script(monkeypatch):
    from best_sandbox._workspace import Transfer

    dispatch = Transfer.dispatch

    async def slow(self, frame):
        await asyncio.sleep(3 if frame["method"] == "get" else 10.2)
        return await dispatch(self, frame)

    monkeypatch.setattr(Transfer, "dispatch", slow)
    box = b.Sandbox.create(
        workspace_mode="incremental",
        workspace_commit="completed",
        limits=b.ResourceLimits(transfer_seconds=20),
    )
    async with box.spawn(mounts=work_mounts()) as s:
        await s.vfs.write_file("/workspace/in", "hello")
        result = await s.bash("cat workspace/in > workspace/out", timeout=1)
        assert (
            result.exit_code == 0 and await s.vfs.read_file("/workspace/out") == "hello"
        )
        result = await s.bash("sleep 3", timeout=1)
        assert result.exit_code == 124 and result.timed_out
    await box.close()
    short = b.Sandbox.create(
        workspace_mode="incremental", limits=b.ResourceLimits(transfer_seconds=1)
    )
    async with short.spawn(mounts=work_mounts()) as s:
        await s.vfs.write_file("/workspace/in", "hello")
        with pytest.raises(TimeoutError, match="transfer"):
            await s.bash("rm workspace/in", timeout=30)
        assert await s.vfs.read_file("/workspace/in") == "hello"
    await short.close()


async def test_independent_stderr_limit():
    box = b.Sandbox.create(limits=b.ResourceLimits(output_bytes=3, stderr_bytes=4))
    async with box.spawn() as s:
        assert (await s.bash("printf abc; printf 1234 >&2")).exit_code == 0
        assert (await s.bash("printf 12345 >&2")).exit_code != 0
    await box.close()


async def test_interrupted_cloud_call_is_not_replayed_during_close():
    calls = []

    class VM:
        sandbox_id = "fixture"

        async def set_timeout(self, timeout):
            pass

        async def kill(self):
            calls.append("release")

        async def run(self, *args, **kw):
            if "best-sandbox-prepare probe " in args[0]:
                await kw["on_stdout"]("cached")
                return self
            calls.append("run")
            return self

        async def send_stdin(self, data):
            pass

        async def wait(self):
            pass

        async def disconnect(self):
            calls.append("disconnect")

    async def allocate(**kwargs):
        vm = VM()
        vm.commands = vm
        return vm

    box = b.Sandbox.create(
        backend=b.E2BSandboxBackend(
            "fixture", api_key="test", provider=allocate, idle_seconds=30
        ),
        workspace_mode="incremental",
        workspace_commit="completed",
    )
    with pytest.raises(RuntimeError, match="No runtime result"):
        async with box.spawn() as s:
            await s.bash("true")
    await box.close()
    assert calls == ["run", "release", "disconnect", "release"]
