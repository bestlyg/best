import asyncio
import json
import os
from pathlib import Path

import best_sandbox as b
import pytest
from best_sandbox._runtime.runner import execute

HERE = Path(__file__).resolve().parents[2] / "contracts"
pytestmark = pytest.mark.asyncio


async def test_js_module_and_cross_language_files(monkeypatch):
    monkeypatch.setenv("HOST_ONLY_MARKER", "private")
    config = b.SandboxConfig.from_file(HERE / "javascript.toml")
    source = b.MemoryVolume({"report.mjs": (HERE / "report.mjs").read_text()})
    box = config.create(
        mounts=[b.Mount("/input", source)],
        commands=[b.Command("job_label", lambda s, a: s.env["LABEL"] + "-" + a[0])],
    )
    async with box.spawn() as s:
        assert s.runtimes == ("js", "bash", "python")
        assert not (await s.run("bash", "echo 21 > workspace/value")).exit_code
        r = await s.js('import "./input/report.mjs"', env={"LABEL": "once"})
        assert r.exit_code == 0, r.stderr
        assert r.stdout == "once undefined undefined\n"
        result = await s.python("print(open('workspace/report').read())")
        assert result.stdout == "once-total:42\n"
        assert (
            await s.run("js", "console.log(process.env.LABEL)")
        ).stdout == "session\n"
        denied = await s.js(
            'import {writeFile} from "node:fs/promises"; await writeFile("input/data", "x")'
        )
        assert denied.exit_code
    await box.close()


async def test_runtime_selection_and_protocol(tmp_path, monkeypatch):
    for bad in [[], ["js", b.NodeRuntime()], ["node"], "js", [None]]:
        with pytest.raises(ValueError):
            b.Sandbox.create(runtimes=bad)
    with pytest.raises(ValueError):
        b.Command("node", lambda *_: "")
    with pytest.raises(PermissionError):
        b.SandboxConfig.from_files([HERE / "base.toml", HERE / "javascript.toml"])
    box = b.Sandbox.create()
    async with box.spawn() as s:
        assert s.runtimes == ("bash", "python")
        with pytest.raises(ValueError, match="disabled"):
            await s.js("ignored")
        with pytest.raises(ValueError, match="Unknown"):
            await s.run("other", "ignored")
        assert not s.inspect()["executions"] and not s.instance_id
    await box.close()
    for protocol, kind in [(1, "js"), (2, "bash"), (1, "other")]:
        with pytest.raises(ValueError, match="protocol"):
            execute({"backend": "linux", "kind": kind, "protocol": protocol})
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(RuntimeError, match="requires node"):
        execute({"backend": "linux", "kind": "js", "protocol": 2})


async def test_js_limits_cancellation_and_failed_writes():
    enabled = [b.BashRuntime(), b.PythonRuntime(), b.NodeRuntime()]
    box = b.Sandbox.create(runtimes=enabled)
    enabled.clear()
    async with box.spawn() as s:
        assert s.runtimes == ("bash", "python", "js")
        failed = await s.js(
            'import {writeFile} from "node:fs/promises"; await writeFile("workspace/drop", "x"); process.exitCode = 7'
        )
        assert failed.exit_code == 7 and not await s.listdir("/workspace")
        too_long = await s.js('console.log("abcdef")', max_output_bytes=3)
        assert too_long.exit_code and "limit" in too_long.stderr
        wait = "await new Promise(r => setTimeout(r, 5000))"
        timed = await s.js(wait, timeout=0.3)
        assert timed.timed_out and timed.exit_code == 124
        pending = asyncio.create_task(s.js(wait, call_id="stop"))
        async with asyncio.timeout(4):
            while s.inspect()["executions"].get("stop") != "running":
                await asyncio.sleep(0.01)
            assert await s.cancel("stop")
            with pytest.raises(asyncio.CancelledError):
                await pending
        assert s.inspect()["executions"]["stop"] == "cancelled"
        assert (await s.js("console.log(42)")).stdout == "42\n"
    await box.close()


async def test_js_only_tools():
    langchain = pytest.importorskip("best_sandbox.langchain", exc_type=ImportError)
    pi = pytest.importorskip("best_sandbox.piagent", exc_type=ImportError)
    dsh = pytest.importorskip("best_sandbox.dsh", exc_type=ImportError)
    from mcp.shared.memory import create_connected_server_and_client_session
    from pi_agent_core import Agent

    def factory():
        return b.Sandbox.create(runtimes=[b.NodeRuntime()])

    server = dsh.create_server(factory)
    async with create_connected_server_and_client_session(server) as client:
        assert [tool.name for tool in (await client.list_tools()).tools] == [
            "sandbox_js"
        ]
        reply = await client.call_tool("sandbox_js", {"code": "console.log(42)"})
        assert not reply.isError and reply.structuredContent["stdout"] == "42\n"
    box = factory()
    async with box.spawn() as s:
        with pytest.raises(ValueError, match="disabled"):
            await s.bash("echo 1")
        tools = langchain.SandboxMiddleware(s).tools
        assert [t.name for t in tools] == ["sandbox_js"]
        args = {"code": "console.log(42)"}
        assert json.loads(await tools[0].ainvoke(args))["stdout"] == "42\n"
        agent = Agent()
        with pi.attach_sandbox_tools(agent, s) as tools:
            assert [t.name for t in agent.state.tools] == ["sandbox_js"]
            assert (await tools[0].execute("one", args)).details["stdout"] == "42\n"
        assert not agent.state.tools
    await box.close()


@pytest.mark.skipif(
    not os.getenv("BEST_TEST_NODE_IMAGE"), reason="Requires a preloaded Node image"
)
async def test_js_docker():
    box = b.Sandbox.create(
        backend=b.DockerSandboxBackend(os.environ["BEST_TEST_NODE_IMAGE"]),
        runtimes=["js"],
    )
    async with box.spawn() as s:
        result = await s.js(
            'import {writeFile} from "node:fs/promises"; await writeFile("workspace/data", process.env.LABEL)',
            env={"LABEL": "ok"},
        )
        assert not result.exit_code, result.stderr
        assert await s.read_file("/workspace/data") == "ok"
    await box.close()
