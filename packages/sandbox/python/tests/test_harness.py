import asyncio

import pytest
from best_sandbox import RuntimeExecutor, Sandbox
from volume_fixtures import work_mounts

pytestmark = pytest.mark.asyncio


async def test_bind_only_changes_the_execution_dependency():
    box = Sandbox.create()
    async with box.spawn(mounts=work_mounts()) as session:
        run: RuntimeExecutor = session.bind_runtime("bash")

        async def bash(command: str):
            return (await run(command)).stdout.strip()

        tools = {"bash": bash, "lookup": str}
        assert session.instance_id is None and not session.inspect()["executions"]
        assert await tools["bash"](command="echo 21 > workspace/n") == ""
        assert await tools["bash"](command="echo $((2 * $(cat workspace/n)))") == "42"
        assert await session.vfs.read_file("/workspace/n") == "21\n"
        assert tools == {"bash": bash, "lookup": str}
        assert (await session.bind_runtime("python")("print(42)")).stdout == "42\n"
    with pytest.raises(RuntimeError, match="closed"):
        await run("echo after-close")
    with pytest.raises(RuntimeError, match="closed"):
        session.bind_runtime("bash")
    await box.close()


async def test_bound_limits_and_input_are_host_controlled():
    box = Sandbox.create()
    async with box.spawn() as session:
        with pytest.raises(ValueError):
            session.bind_runtime("bash", timeout=0)
        run = session.bind_runtime("bash", timeout=0.2)
        for code in (" ", None, {"command": "echo ignored"}):
            with pytest.raises(ValueError):
                await run(code)
        with pytest.raises(TypeError):
            await run("echo ignored", timeout=60)
        assert not session.inspect()["executions"]
        result = await run("sleep 5")
        assert result.timed_out and result.exit_code == 124
        small = session.bind_runtime("bash", max_output_bytes=3)
        assert (await small("printf abcdef")).exit_code
    await box.close()


async def test_bound_cancellation_and_failure_do_not_fall_back():
    box = Sandbox.create()
    async with box.spawn() as session:
        run = session.bind_runtime("bash")
        failed = await run("exit 7", call_id="bad")
        assert failed.exit_code == 7 and failed.call_id == "bad"
        cancel = asyncio.Event()
        task = asyncio.create_task(run("sleep 10", call_id="stop", cancel_event=cancel))
        async with asyncio.timeout(4):
            while session.inspect()["executions"].get("stop") != "running":
                await asyncio.sleep(0.01)
            cancel.set()
            with pytest.raises(asyncio.CancelledError):
                await task
        assert session.inspect()["executions"]["stop"] == "cancelled"
        with pytest.raises(asyncio.CancelledError):
            await run("echo ignored", call_id="skip", cancel_event=cancel)
        assert "skip" not in session.inspect()["executions"]
        assert (await run("echo ready")).stdout.strip() == "ready"
    await box.close()


async def test_executors_are_scoped_to_the_original_session():
    box = Sandbox.create()
    async with (
        box.spawn(mounts=work_mounts()) as first,
        box.spawn(mounts=work_mounts()) as second,
    ):
        left = first.bind_runtime("bash")
        right = second.bind_runtime("bash")
        await left("echo private > workspace/value", call_id="same")
        result = await right("test ! -e workspace/value", call_id="same")
        assert result.exit_code == 0
        assert await first.vfs.read_file("/workspace/value") == "private\n"
    await box.close()
