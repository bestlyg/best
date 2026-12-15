import asyncio

import best_sandbox as b
import pytest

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
    async with box.spawn() as s:
        m = 1 << 20
        await s.upload("/workspace/one", b"x" * (9 * m))
        for _ in range(3):
            assert (
                await s.bash('test -f "$BEST_SANDBOX_WORKSPACE/one"')
            ).exit_code == 0
        await s.upload("/workspace/two", b"y" * (24 * m))
        result = await s.bash('cd "$BEST_SANDBOX_WORKSPACE"; echo ok > log; exit 7')
        assert result.exit_code == 7 and await s.read_file("/workspace/log") == "ok\n"
        assert counts == [(9 * m, 0), (0, 0), (0, 0), (24 * m, 3)]
        result = await s.bash(
            'cd "$BEST_SANDBOX_WORKSPACE"; rm one log; mkdir log; echo hello > log/sub; : > empty'
        )
        assert result.exit_code == 0 and counts[-1] == (0, 6)
        assert await s.listdir("/workspace") == ["empty", "log/", "two"]
        await s.bash('cd "$BEST_SANDBOX_WORKSPACE"; rm -r log; echo hello > log')
        assert await s.read_file("/workspace/log") == "hello\n"
        assert counts[-1] == (0, 6)
        await s.upload("/workspace/big", bytes(64 * m))
        assert (await s.bash("true")).exit_code == 0 and counts[-1] == (64 * m, 0)
    await box.close()


@pytest.mark.parametrize("mode", ["sync", "incremental"])
async def test_manual_and_conflicts(mode):
    box = b.Sandbox.create(workspace_mode=mode, workspace_commit="manual")
    async with box.spawn() as s:
        path = "/workspace/log"
        script = 'echo diagnostic > "$BEST_SANDBOX_WORKSPACE/log"; exit 7'
        await s.bash(script)
        assert not await s.listdir("/workspace")
        with pytest.raises(RuntimeError, match="discard"):
            await s.bash("true")
        await s.discard()
        await s.bash(script)
        await s.commit()
        assert await s.read_file(path) == "diagnostic\n"
        await s.bash('echo guest > "$BEST_SANDBOX_WORKSPACE/log"')
        await s.write_file(path, "host")
        with pytest.raises(FileExistsError):
            await s.commit()
        await s.discard()
        assert await s.read_file(path) == "host"
    await box.close()


async def test_completed_requires_terminal_result():
    box = b.Sandbox.create(workspace_mode="incremental", workspace_commit="completed")
    async with box.spawn() as s:
        assert not (await s.bash("exit 124")).timed_out
        result = await s.bash(
            'echo ok > "$BEST_SANDBOX_WORKSPACE/log"; sleep 3', timeout=0.5
        )
        assert result.timed_out and await s.read_file("/workspace/log") == "ok\n"
        await s.bash(
            'echo bad > "$BEST_SANDBOX_WORKSPACE/log"; echo abc', max_output_bytes=1
        )
        task = asyncio.create_task(
            s.bash('echo no > "$BEST_SANDBOX_WORKSPACE/log"; sleep 5', call_id="cancel")
        )
        await asyncio.sleep(0.2)
        assert await s.cancel("cancel")
        with pytest.raises(asyncio.CancelledError):
            await task
        assert await s.read_file("/workspace/log") == "ok\n"
    await box.close()


async def test_oversized_replacement_rejects_execution_and_preserves_host():
    events = []
    box = b.Sandbox.create(
        workspace_mode="incremental",
        limits=b.ResourceLimits(file_bytes=4096),
        plugins=[b.SandboxPlugin(on_workspace_transfer=events.append)],
    )
    async with box.spawn() as s:
        path = "/workspace/report"
        await s.write_file(path, "old")
        assert (await s.bash("cat workspace/report")).stdout == "old"
        await s.upload(path, bytes(4097))
        with pytest.raises(ValueError, match="limit"):
            await s.bash("echo overwrite > workspace/report")
        assert len(events) == 1
        assert await s.download(path) == bytes(4097)
        await s.remove(path)
        assert (await s.bash("test ! -e workspace/report")).exit_code == 0
        assert events[-1].sent_bytes == 0
    await box.close()
