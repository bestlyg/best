"""Exercise both pinned E2B SDKs against loopback REST and Connect RPC endpoints.

The server checks the wire exchange. It never evaluates guest code or contacts
a provider. Only synthetic credentials are used.
"""

import asyncio
import json
import socket
from contextlib import asynccontextmanager
from pathlib import Path

import pytest
import uvicorn
from best_sandbox import Command, CubeSandboxBackend, E2BSandboxBackend, Sandbox
from e2b.envd.process import process_connect as rpc
from e2b.envd.process import process_pb as pb
from protobuf import Oneof
from pydantic import BaseModel, RootModel
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

Text = RootModel[str]


class NoArgs(BaseModel, extra="forbid"):
    pass


ROOT = Path(__file__).resolve().parents[1]


def event(kind, payload):
    return pb.StartResponse(event=pb.ProcessEvent(event=Oneof(kind, payload)))


def stdout(data):
    return event("data", pb.ProcessEvent.DataEvent(output=Oneof("stdout", data)))


class LocalEnvd(rpc.Process):
    def __init__(self):
        self.inputs = asyncio.Queue()

    async def start(self, request, ctx):
        assert request.stdin
        assert "best-sandbox-runner" in " ".join(request.process.args)
        yield event("start", pb.ProcessEvent.StartEvent(pid=17))
        frame = await asyncio.wait_for(self.inputs.get(), 5)
        assert frame["code"] == "input_num" and frame["backend"] == "linux"
        assert frame["commands"] == ["input_num"]
        assert frame["env"] == {"NUMBER": "21"}
        # Deliberately split a callback frame across two output events.
        yield stdout(b'{"op":"command","name":"input_')
        yield stdout(b'num","args":[]}\n')
        reply = await asyncio.wait_for(self.inputs.get(), 5)
        assert reply["value"]["stdout"] == "21"
        yield stdout(json.dumps({"result": reply["value"]}).encode() + b"\n")
        yield event(
            "end", pb.ProcessEvent.EndEvent(exit_code=0, exited=True, status="exited")
        )

    async def send_input(self, request, ctx):
        assert request.process.selector.value == 17
        self.inputs.put_nowait(json.loads(request.input.input.value))
        return pb.SendInputResponse()


class ControlPlane:
    def __init__(self, kind, missing):
        self.kind = kind
        self.missing = missing
        self.health = iter([502, 503, 204])
        self.probed = asyncio.Event()
        self.calls = []
        self.guest = rpc.ProcessASGIApplication(LocalEnvd())

    async def __call__(self, scope, receive, send):
        req = Request(scope, receive)
        path = req.url.path
        self.calls.append((req.method, path, req.headers))
        if path.startswith("/process.Process/"):
            return await self.guest(scope, receive, send)
        if path == "/v2/sandboxes" and req.method == "POST":
            params = await req.json()
            assert (
                params["templateID"] == "fixture"
                and params["allow_internet_access"] is False
            )
            if self.kind == "cube":
                # Cube only issues its guest traffic token for private ingress.
                assert params.get("network", {}).get("allowPublicTraffic") is False
            response = JSONResponse(
                {
                    "templateID": "fixture",
                    "sandboxID": "fixture-id",
                    "clientID": "client",
                    "envdVersion": "0.5.0",
                    "envdAccessToken": "fixture-envd",
                    "trafficAccessToken": None if self.missing else "fixture-traffic",
                },
                status_code=201,
            )
        elif path == "/health":
            self.probed.set()
            response = Response(status_code=next(self.health, 503))
        elif (req.method, path) in {
            ("DELETE", "/sandboxes/fixture-id"),
            ("POST", "/sandboxes/fixture-id/timeout"),
        }:
            response = Response(status_code=204)
        else:
            response = Response(status_code=404)
        await response(scope, receive, send)


@asynccontextmanager
async def loopback(app):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(
            uvicorn.Config(
                app, lifespan="off", access_log=False, log_level="error", ws="none"
            )
        )
        task = asyncio.create_task(server.serve(sockets=[sock]))
        try:
            async with asyncio.timeout(5):
                while not server.started:
                    if task.done():
                        await task
                        raise RuntimeError("Loopback server stopped")
                    await asyncio.sleep(0.01)
            yield f"http://127.0.0.1:{sock.getsockname()[1]}"
        finally:
            server.should_exit = True
            await asyncio.wait_for(task, 5)


async def run_python(kind, endpoint, missing):
    opts = {"template": "fixture", "api_key": "fixture-control", "volume_mode": "sync"}
    backend = (
        CubeSandboxBackend(**opts, endpoint=endpoint, sandbox_url=endpoint)
        if kind == "cube"
        else E2BSandboxBackend(**opts)
    )
    box = Sandbox.create(
        backend=backend,
        commands=[
            Command(
                "input_num",
                input=NoArgs,
                output=Text,
                handler=lambda scope, _: Text(scope.env["NUMBER"]),
            )
        ],
    )
    try:
        async with box.spawn() as session:
            if missing:
                with pytest.raises(
                    RuntimeError, match="traffic authentication required"
                ):
                    await session.bash("input_num")
            else:
                result = await session.bash(
                    "input_num", timeout=10, env={"NUMBER": "21"}
                )
                assert (result.exit_code, result.stdout, session.instance_id) == (
                    0,
                    "21",
                    "fixture-id",
                )
    finally:
        await box.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("language", ["python", "node"])
@pytest.mark.parametrize(
    "kind,mode",
    [
        ("e2b", "ok"),
        *(("cube", mode) for mode in ("ok", "missing", "denied", "cancel", "timeout")),
    ],
)
async def test_cloud_wire(monkeypatch, language, kind, mode):
    missing = mode == "missing"
    app = ControlPlane(kind, missing)
    if mode not in ("ok", "missing"):
        app.health = iter([403] if mode == "denied" else [])
    async with loopback(app) as endpoint:
        for key in ("E2B_API_URL", "E2B_SANDBOX_URL"):
            monkeypatch.setenv(key, endpoint)
        monkeypatch.setenv("E2B_DEBUG", "false")
        monkeypatch.setenv("E2B_HTTP_VERSION", "1.1")
        monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
        if language == "python":
            if mode == "cancel":
                job = asyncio.create_task(run_python(kind, endpoint, False))
                await asyncio.wait_for(app.probed.wait(), 5)
                job.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await job
            elif mode in ("denied", "timeout"):
                with pytest.raises(
                    RuntimeError,
                    match="rejected" if mode == "denied" else "readiness timed out",
                ):
                    await run_python(kind, endpoint, False)
            else:
                await run_python(kind, endpoint, missing)
        else:
            proc = await asyncio.create_subprocess_exec(
                "node",
                str(ROOT / "integration/cloud.mjs"),
                kind,
                endpoint,
                mode,
            )
            try:
                assert await asyncio.wait_for(proc.wait(), 20) == 0
            finally:
                if proc.returncode is None:
                    proc.kill()
                    await proc.wait()
    lifecycle = [
        (verb, path) for verb, path, _ in app.calls if not path.startswith("/process.")
    ]
    expected = [("POST", "/v2/sandboxes")]
    if mode not in ("ok", "missing"):
        probes = sum(p == "/health" for _, p in lifecycle)
        assert probes >= 1 and (mode != "denied" or probes == 1)
        expected.extend([("GET", "/health")] * probes)
    if mode == "ok":
        if kind == "cube":
            expected.extend([("GET", "/health")] * 3)
        expected.append(("POST", "/sandboxes/fixture-id/timeout"))
    assert lifecycle == [*expected, ("DELETE", "/sandboxes/fixture-id")]
    guest_calls = [path for _, path, _ in app.calls if path.startswith("/process.")]
    assert guest_calls == (
        []
        if mode != "ok"
        else [
            "/process.Process/Start",
            "/process.Process/SendInput",
            "/process.Process/SendInput",
        ]
    )
    for _, path, headers in app.calls:
        if path.startswith("/process.") or path == "/health":
            assert headers.get("e2b-sandbox-id") == "fixture-id"
            assert headers.get("e2b-sandbox-port") == "49983"
            assert headers.get("x-access-token") == "fixture-envd"
            assert headers.get("e2b-traffic-access-token") == (
                "fixture-traffic" if kind == "cube" else None
            )
            assert "x-api-key" not in headers
        else:
            assert headers.get("x-api-key") == "fixture-control"
            assert "e2b-traffic-access-token" not in headers
            assert "x-access-token" not in headers
