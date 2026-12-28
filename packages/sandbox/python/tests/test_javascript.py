import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

import best_sandbox as b
import best_vfs as vfs
import pytest
from best_sandbox.backends import _WORKER
from pydantic import BaseModel, RootModel
from volume_fixtures import work_mounts

Text = RootModel[str]


class Label(BaseModel, extra="forbid"):
    suffix: str


HERE = Path(__file__).resolve().parents[2] / "contracts"
pytestmark = pytest.mark.asyncio


async def test_js_module_and_cross_language_files(monkeypatch):
    monkeypatch.setenv("HOST_ONLY_MARKER", "private")
    config = b.SandboxConfig.from_file(HERE / "javascript.toml")
    source = vfs.MemoryVolume({"report.mjs": (HERE / "report.mjs").read_text()})
    box = config.create(
        mounts={"/input": source},
        commands=[
            b.Command(
                "job_label",
                input=Label,
                output=Text,
                handler=lambda s, request: Text(s.env["LABEL"] + "-" + request.suffix),
            )
        ],
    )
    async with box.spawn(mounts=work_mounts()) as s:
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
    for bad in [[], ["ts", "ts"], [{"kind": "ts"}], ["node"], "js", [None]]:
        with pytest.raises(ValueError):
            b.Sandbox.create(runtimes=bad)
    with pytest.raises(ValueError):
        b.Command("node", input=Label, output=Text, handler=lambda *_: Text(""))
    b.SandboxConfig.from_files([HERE / "base.toml", HERE / "javascript.toml"])
    box = b.Sandbox.create()
    async with box.spawn() as s:
        assert s.runtimes == ("bash", "python")
        with pytest.raises(ValueError, match="disabled"):
            await s.ts("ignored")
        with pytest.raises(ValueError, match="disabled"):
            await s.js("ignored")
        with pytest.raises(ValueError, match="Unknown"):
            await s.run("other", "ignored")
        assert not s.inspect()["executions"] and not s.instance_id
    await box.close()
    cfg = {
        "backend": "macos" if sys.platform == "darwin" else "linux",
        "code": "echo ignored",
        "timeout": 5,
        "maxOutput": 1024,
        "commands": [],
        "mounts": {},
        "denyWrite": [],
    }

    def failure(protocol, kind, **options):
        frame = dict(cfg, protocol=protocol, kind=kind, **options)
        r = subprocess.run(
            _WORKER,
            check=False,
            text=True,
            input=json.dumps(frame) + "\n",
            capture_output=True,
            timeout=5,
        )
        assert r.returncode and not r.stdout
        return r.stderr

    for protocol in (0, 9, 11):
        assert "protocol" in failure(protocol, "bash")
    assert "runtime" in failure(10, "unknown")
    for name in json.loads((HERE / "env-invalid.json").read_text()):
        assert "environment" in failure(10, "bash", env={name: "x"})
    monkeypatch.setenv("PATH", str(tmp_path))
    assert "require node" in failure(10, "js")


async def test_explicit_typescript():
    box = b.Sandbox.create(runtimes=["ts"])
    async with box.spawn() as s:
        assert s.runtimes == ("ts",)
        result = await s.ts(
            "const x: number = await Promise.resolve(21); console.log(2*x)"
        )
        assert (result.exit_code, result.stdout) == (0, "42\n"), result.stderr
    await box.close()


async def test_js_limits_cancellation_and_failed_writes():
    enabled = ["bash", "python", "js"]
    box = b.Sandbox.create(runtimes=enabled)
    enabled.clear()
    async with box.spawn(mounts=work_mounts()) as s:
        assert s.runtimes == ("bash", "python", "js")
        failed = await s.js(
            'import {writeFile} from "node:fs/promises"; await writeFile("workspace/drop", "x"); process.exitCode = 7'
        )
        assert failed.exit_code == 7 and not await s.vfs.listdir("/workspace")
        too_long = await s.js('console.log("abcdef")', max_output_bytes=3)
        assert (
            too_long.output_limited
            and too_long.exit_code
            and "limit" in too_long.stderr
        )
        assert not failed.output_limited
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


@pytest.mark.parametrize(
    ("runtime", "code"),
    [
        ("js", "console.log(42)"),
        ("ts", "const n: number = 42; console.log(n)"),
    ],
)
async def test_node_only_executor(runtime, code):
    box = b.Sandbox.create(runtimes=[runtime])
    async with box.spawn() as s:
        with pytest.raises(ValueError, match="disabled"):
            s.bind_runtime("bash")
        run = s.bind_runtime(runtime)
        assert (await run(code)).stdout == "42\n"
    await box.close()


@pytest.mark.skipif(
    not os.getenv("BEST_TEST_NODE_IMAGE"), reason="Requires a preloaded Node image"
)
async def test_js_docker():
    box = b.Sandbox.create(
        backend=b.DockerSandboxBackend(os.environ["BEST_TEST_NODE_IMAGE"]),
        runtimes=["js"],
    )
    async with box.spawn(mounts=work_mounts()) as s:
        result = await s.js(
            'import {writeFile} from "node:fs/promises"; await writeFile("workspace/data", process.env.LABEL)',
            env={"LABEL": "ok"},
        )
        assert not result.exit_code, result.stderr
        assert await s.vfs.read_file("/workspace/data") == "ok"
    await box.close()
