import asyncio
import json

import pytest
from best_sandbox import Sandbox

pytestmark = pytest.mark.asyncio


async def test_langchain_validation_and_limits():
    adapters = pytest.importorskip("best_sandbox.langchain", exc_type=ImportError)
    box = Sandbox.create()
    async with box.spawn() as session:
        bash, python = adapters.sandbox_tools(session, timeout=0.2)
        assert [bash.name, python.name] == ["sandbox_bash", "sandbox_python"]
        with pytest.raises(ValueError):
            await bash.ainvoke({"code": " "})
        assert not session.inspect()["executions"]
        output = json.loads(await bash.ainvoke({"code": "sleep 5"}))
        assert output["timed_out"] and output["exit_code"] == 124
    with pytest.raises(RuntimeError):
        await bash.ainvoke({"code": "echo after-close"})
    await box.close()


async def test_piagent_failure_and_cancellation():
    adapters = pytest.importorskip("best_sandbox.piagent", exc_type=ImportError)
    box = Sandbox.create()
    async with box.spawn() as session:
        bash, _ = adapters.sandbox_tools(session)
        with pytest.raises(RuntimeError, match='"exit_code": 7'):
            await bash.execute("bad", {"code": "exit 7"})
        cancel = asyncio.Event()
        task = asyncio.create_task(bash.execute("stop", {"code": "sleep 10"}, cancel))
        async with asyncio.timeout(4):
            while session.inspect()["executions"].get("stop") != "running":
                await asyncio.sleep(0.01)
            cancel.set()
            with pytest.raises(asyncio.CancelledError):
                await task
        assert session.inspect()["executions"]["stop"] == "cancelled"
        result = await bash.execute("again", {"code": "echo ready"})
        assert result.details["stdout"].strip() == "ready"
    await box.close()


async def test_piagent_scoped_registration():
    adapters = pytest.importorskip("best_sandbox.piagent", exc_type=ImportError)
    from pi_agent_core import Agent

    agent = Agent()
    box = Sandbox.create()
    async with box.spawn() as session:
        existing = adapters.sandbox_tools(session)[0].model_copy(
            update={"name": "existing"}
        )
        agent.set_tools([existing])
        with adapters.attach_sandbox_tools(agent, session):
            assert [tool.name for tool in agent.state.tools] == [
                "existing",
                "sandbox_bash",
                "sandbox_python",
            ]
            with (
                pytest.raises(ValueError, match="already registered"),
                adapters.attach_sandbox_tools(agent, session),
            ):
                pytest.fail("duplicate registration accepted")
        assert agent.state.tools == [existing]
    await box.close()


async def test_dsh_plugin_entry():
    adapters = pytest.importorskip("best_sandbox.dsh", exc_type=ImportError)
    entry = adapters.plugin_config(
        server_name="worker-1", python="/opt/venv/bin/python"
    )
    assert entry["name"] == "@deepseek-ai/dsh-mcp-client"
    assert entry["config"]["command"] == "/opt/venv/bin/python"
    assert entry["config"]["args"] == ["-m", "best_sandbox.dsh"]
    with pytest.raises(ValueError):
        adapters.plugin_config(server_name="invalid name")
