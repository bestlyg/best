import asyncio
import io
import json
import os
import sys
import zipfile
from pathlib import Path

import best_sandbox as b
import pytest
from pydantic import BaseModel, RootModel

Text = RootModel[str]


class Hello(BaseModel, extra="forbid"):
    name: str


class NoArgs(BaseModel, extra="forbid"):
    pass


HERE = Path(__file__).resolve().parents[2] / "contracts"
pytestmark = pytest.mark.asyncio


async def test_validate_all_backend_fields_but_only_resolve_the_selected_backend():
    backend = {"type": "macos", "e2b": {"api_key_file": "/not/read"}}
    box = b.SandboxConfig({"backend": backend}).create()
    try:
        assert box.backend.name == "macos"
    finally:
        await box.close()
    for name in ("linux", "docker", "e2b"):
        invalid = {**backend, name: {"python": "unused"}}
        with pytest.raises(ValueError if name == "e2b" else TypeError):
            b.SandboxConfig({"backend": invalid}).create()


async def test_storage_contract():
    for fixture in json.loads((HERE / "identity.json").read_text()):
        identity = b.SandboxIdentity(**fixture["identity"])
        assert b.SandboxStorage(identity, "c", "e").root == fixture["root"]

    a = b.SandboxStorage("build", "job", "first")
    second = b.SandboxStorage(b.SandboxIdentity(key="build"), "job", "second")
    other = b.SandboxStorage("build", "other", "first")
    assert a.identity == b.SandboxIdentity("build", 1)
    assert a.root == second.root == other.root
    assert a.shared == other.shared == a.root + "/shared"
    assert a.session.startswith(a.root + "/sessions/")
    assert a.workspace == second.workspace == a.session + "/workspace"
    assert a.snapshots != second.snapshots
    assert a.session != other.session
    assert a.root != b.SandboxStorage("test", "job", "first").root


async def test_identity_and_session_scope():
    assert b.Sandbox.create().identity != b.Sandbox.create().identity
    box = b.Sandbox.create(identity="build", services={"info": lambda scope, _: scope})
    async with box.spawn(session_id="job") as a, box.spawn("job") as other:
        scope = await a.call("info", None)
        assert scope.identity == box.identity == b.SandboxIdentity("build")
        assert scope.session_id == "job"
        assert scope.execution_id != other.scope.execution_id
        assert scope.sandbox_id != other.sandbox_id
        assert scope.storage.workspace == other.scope.storage.workspace
        assert scope.storage.snapshots != other.scope.storage.snapshots
        await a.vfs.write_file("/workspace/n", "42")
        assert not await other.vfs.listdir("/workspace")
    async with box.spawn() as fresh:
        assert fresh.scope.session_id != "job"
        assert fresh.scope.storage.root == scope.storage.root
    await box.close()


async def test_invalid_identifiers():
    for invalid in ["", "  ", "\ud800", 0, False, {"key": 42}]:
        with pytest.raises(ValueError):
            b.Sandbox.create(identity=invalid)
        with pytest.raises(ValueError):
            b.SandboxStorage("build", invalid, "e")
        with pytest.raises(ValueError):
            b.SandboxStorage("build", "s", invalid)
    for version in [0, -1, True, 1.2, "2", 2**53]:
        with pytest.raises(ValueError):
            b.SandboxIdentity("build", version)
    with pytest.raises(TypeError):
        b.SandboxIdentity(unknown="bad")
    box = b.Sandbox.create()
    with pytest.raises(TypeError):
        async with box.spawn(unknown="bad"):
            pass
    with pytest.raises(ValueError):
        async with box.spawn(session_id=" "):
            pass
    async with box.spawn() as session:
        with pytest.raises(ValueError):
            await session.bash("true", call_id=" ")
        assert not session.inspect()["executions"]
    assert not box.list()


async def test_contract():
    config = b.SandboxConfig.from_file(
        HERE / "base.toml", requirements=HERE / "requirements.toml"
    )
    permissions = config.permissions("reports")
    assert permissions.denies("/workspace/private")
    assert all(
        permissions.denies("/workspace/" + k, True) for k in ["locked", "managed"]
    )
    with pytest.raises(PermissionError):
        b.SandboxConfig.from_files([HERE / "base.toml"] * 2)
    with pytest.raises(ValueError):
        b.SandboxConfig({"permissions": {"a": {"extends": "a"}}})
    with pytest.raises(ValueError, match="Unknown backend"):
        b.SandboxConfig({"backend": {"local": {"volume_mode": "sync"}}}).create()
    async with config.create(profile="reports", identity="reports").spawn() as s:
        assert s.scope.identity.key == "reports"
        with pytest.raises(PermissionError):
            await s.vfs.write_file("/workspace/managed", "x")


async def test_memory_and_storage(tmp_path):
    volume = b.DirectoryVolume(tmp_path, capabilities=b.VolumeCapabilities.read_write())
    box = b.Sandbox.create(services={"sum": lambda scope, args: sum(args)})
    async with (
        box.spawn("c", mounts={"/workspace": volume}) as a,
        box.spawn("c") as other,
    ):
        assert a.sandbox_id != other.sandbox_id
        await a.vfs.mkdir("/workspace/output")
        await a.vfs.write_file("/workspace/output/试.txt", "test")
        assert not await other.vfs.listdir("/workspace")
        assert await a.call("sum", [1, 2]) == 3
        assert (
            zipfile.ZipFile(io.BytesIO(await a.vfs.snapshot())).read("output/试.txt")
            == b"test"
        )
        with pytest.raises(FileExistsError):
            await a.vfs.write_file("/workspace/output/试.txt", "x", exclusive=True)
        with pytest.raises(ValueError):
            await other.vfs.read_file("/workspace/../data")
    assert not box.list()
    with pytest.raises(RuntimeError):
        await a.vfs.read_file("/workspace/output/试.txt")
    async with box.spawn("c", mounts={"/workspace": volume}) as c:
        assert await c.vfs.read_file("/workspace/output/试.txt") == "test"


async def test_custom_backend_events_and_cancel():
    events = []

    class Log:
        def info(self, message):
            events.append(json.loads(message))

    def broken(event):
        raise ValueError()

    class Handle:
        async def run(self, frame, dispatch):
            if frame["code"] == "slow":
                await asyncio.sleep(10)
            return {"exitCode": 0, "stdout": "ok"}

        async def close(self):
            events.append({"op": "release"})

    async def open_backend(scope):
        return Handle()

    box = b.Sandbox.create(
        backend=b.CustomBackend(open_backend),
        plugins=[b.SandboxPlugin(on_event=broken), b.logger_plugin(Log())],
    )
    async with box.spawn() as s:
        job = asyncio.create_task(s.bash("slow", call_id="x"))
        await asyncio.sleep(0.01)
        assert await s.cancel("x")
        with pytest.raises(asyncio.CancelledError):
            await job
        assert (await s.python("secret input")).stdout == "ok"
    assert [e["op"] for e in events][-2:] == ["release", "session.close"]
    assert "secret input" not in str(events)


async def test_native():
    commands = [
        b.Command(
            "say_hi",
            input=Hello,
            output=Text,
            handler=lambda scope, request: Text(
                scope.execution_id + " " + request.name
            ),
        )
    ]
    box = b.Sandbox.create(
        backend=b.local_backend(volume_mode="sync"), commands=commands
    )
    async with box.spawn(
        execution_id="turn",
        commands=[
            b.Command(
                "day_name", input=NoArgs, output=Text, handler=lambda *_: Text("Monday")
            )
        ],
    ) as s:
        r = await s.bash("say_hi --name Ada > workspace/msg && day_name")
        assert r.exit_code == 0 and r.stdout == "Monday", r
        assert (
            await s.python("print(open('workspace/msg').read())")
        ).stdout.strip() == "turn Ada"
        assert (await s.bash("echo lost > workspace/msg; exit 9")).exit_code == 9
        assert await s.vfs.read_file("/workspace/msg") == "turn Ada"
        assert (await s.bash("sleep 3", timeout=0.4)).timed_out
        assert (await s.bash("echo after")).stdout == "after\n"


async def test_native_permissions_and_conflict(tmp_path):
    secret = tmp_path / "private"
    secret.write_text("private data")
    mem = b.MemoryVolume({"test": "v1"}, capabilities=b.VolumeCapabilities(write=True))

    async def replace(scope, request):
        await mem.commit("test", b"v2", version=(await mem.stat("test")).version)
        return Text("")

    box = b.Sandbox.create(
        backend=b.local_backend(volume_mode="sync"),
        mounts={"/source": mem},
        commands=[
            b.Command("change_version", input=NoArgs, output=Text, handler=replace)
        ],
    )
    async with box.spawn() as s:
        assert (await s.bash("cat " + str(secret))).exit_code != 0
        with pytest.raises(FileExistsError):
            await s.bash("change_version && echo fail > source/test")
        assert await s.vfs.read_file("/source/test") == "v2"
        with pytest.raises(PermissionError):
            await s.vfs.write_file("/source/new", "x")
        with pytest.raises(PermissionError):
            await s.bash("echo fail > source/new")


@pytest.mark.parametrize("mode", ["docker", "fuse"])
async def test_optional(mode):
    if not os.environ.get("BEST_TEST_" + mode.upper()):
        pytest.skip("Opt-in integration")
    backend = (
        b.DockerSandboxBackend("python:3.12-slim")
        if mode == "docker"
        else b.local_backend(volume_mode="fuse")
    )
    async with b.Sandbox.create(
        backend=backend,
        mounts={
            "/source": b.MemoryVolume(
                {"file": "123", "read.sh": 'cat "$SOURCE" > workspace/x'}
            )
        },
    ).spawn() as s:
        r = await s.run_file("/source/read.sh", env={"SOURCE": "source/file"})
        assert r.exit_code == 0, r
        assert await s.vfs.read_file("/workspace/x") == "123"


@pytest.mark.parametrize("cube", [True, False])
async def test_cloud_protocol(cube):
    history = []
    received = []

    class FakeVM:
        sandbox_id = "instance"
        commands = None

        async def set_timeout(self, t):
            pass

        async def kill(self):
            history.append("kill")

        async def run(self, source, **kw):
            if "best-sandbox-prepare probe " in source:
                from unittest.mock import AsyncMock

                await kw["on_stdout"]("preinstalled")
                return AsyncMock()
            assert kw["stdin"] and source == "best-sandbox-runner"
            self.receive = kw["on_stdout"]
            return self

        async def send_stdin(self, data):
            frame = json.loads(data)
            assert frame["backend"] == "linux"
            assert frame["protocol"] == 8
            assert frame["kind"] == ("js" if received else "bash")
            received.append(frame["env"])

        async def wait(self):
            await self.receive('{"result":{"exitCode":0,"stdout":"remote"}}\n')

    async def provider(**opts):
        history.append("allocate")
        assert opts["secure"] and not opts["allow_internet_access"]
        vm = FakeVM()
        vm.commands = vm
        return vm

    opts = {
        "api_key": "fixture",
        "template": "guest",
        "idle_seconds": 30,
        "provider": provider,
    }
    backend = (
        b.CubeSandboxBackend(
            endpoint="https://cube.example", sandbox_url="https://guest.example", **opts
        )
        if cube
        else b.E2BSandboxBackend(**opts)
    )
    # A backend may retain a VM across handles, but never across isolation keys or versions.
    for identity in [
        "build",
        b.SandboxIdentity("build"),
        "test",
        b.SandboxIdentity("build", 2),
    ]:
        box = b.Sandbox.create(
            backend=backend, identity=identity, runtimes=["bash", "js"]
        )
        async with box.spawn(session_id="job") as s:
            assert s.instance_id is None
            env = {"FIRST": "yes"} if not received else {}
            result = (
                await s.bash("echo remote", env=env)
                if env
                else await s.js("console.log(1)")
            )
            assert result.stdout == "remote"
            assert s.instance_id == "instance"
    await backend.close()
    assert received == [{"FIRST": "yes"}, {}, {}, {}]
    assert history == ["allocate"] * 3 + ["kill"] * 3


@pytest.mark.parametrize("kind", ["agentenv", "microvm"])
async def test_remote_cli(kind, tmp_path):
    cli = tmp_path / "guest"
    cli.write_text((HERE / "guest.py").read_text())
    cli.chmod(0o700)
    backend = (
        b.MicroVMBackend("vm.example", ssh=str(cli))
        if kind == "microvm"
        else b.AgentEnvBackend("example", cli=str(cli))
    )
    async with b.Sandbox.create(backend=backend).spawn() as session:
        assert (await session.python("print(7)", env={"MODE": "guest"})).stdout == "7\n"
    assert (tmp_path / "ok").exists()


async def test_cancel_agentenv_readiness(tmp_path):
    cli = tmp_path / "guest"
    cli.write_text((HERE / "guest.py").read_text())
    cli.chmod(0o700)
    (tmp_path / "cold").touch()
    backend = b.AgentEnvBackend("example", cli=str(cli))
    opening = asyncio.create_task(backend.open(None))
    try:
        async with asyncio.timeout(5):
            while not (tmp_path / "checking").exists():
                await asyncio.sleep(0.02)
    finally:
        opening.cancel()
        with pytest.raises(asyncio.CancelledError):
            await opening
    assert (tmp_path / "ok").exists()
    assert not (tmp_path / "request").exists()


async def test_linux_defaults():
    cfg = b.SandboxConfig({"backend": {"type": "linux"}})
    assert cfg.create().backend.volume_mode == "fuse"
    assert b.LinuxSandboxBackend(volume_mode="sync").volume_mode == "sync"


async def test_concurrent_pool_release():
    killed = []
    created = 0

    class VM:
        def __init__(self, identifier):
            self.sandbox_id = identifier
            self.commands = self

        async def run(self, command, **kw):
            from unittest.mock import AsyncMock

            assert "best-sandbox-prepare probe " in command
            await kw["on_stdout"]("preinstalled")
            return AsyncMock()

        async def set_timeout(self, _):
            await asyncio.sleep(0)  # Let both releases observe the empty cache.

        async def kill(self):
            killed.append(self.sandbox_id)

    async def allocate(**_):
        nonlocal created
        created += 1
        return VM(str(created))

    opts = {"template": "guest", "api_key": "fixture", "provider": allocate}
    backend = b.E2BSandboxBackend(**opts, idle_seconds=30, max_instances=2)
    box = b.Sandbox.create(backend=backend)
    both_open = asyncio.Barrier(2)

    async def session():
        async with box.spawn(defer_compute=False):
            await both_open.wait()

    try:
        await asyncio.gather(session(), session())
        assert len(killed) == 1
    finally:
        await box.close()
    assert sorted(killed) == ["1", "2"]
    with pytest.raises(ValueError):
        b.E2BSandboxBackend(**opts, idle_seconds=0.5)
    with pytest.raises(ValueError):
        b.E2BSandboxBackend(**opts, max_instances=True)


@pytest.mark.skipif(sys.platform != "darwin", reason="macOS Seatbelt")
async def test_explicit_runtime_dependency(tmp_path):
    dependency = tmp_path / "dictionary"
    hidden = tmp_path / "private"
    dependency.write_text("visible")
    hidden.write_text("private")
    box = b.Sandbox.create(
        backend=b.MacOSSandboxBackend(runtime_paths=[str(dependency)])
    )
    async with box.spawn() as s:
        r = await s.bash(
            'cat "$1" && ! cat "$2" 2>/dev/null && ! (echo no > "$1") 2>/dev/null',
            argv=[str(dependency), str(hidden)],
        )
        assert r.stdout == "visible" and r.exit_code == 0, r
    await box.close()
    assert dependency.read_text() == "visible"


async def test_runner_error_collects_split_diagnostics():
    from best_sandbox.backends import _process

    script = (
        "import os, time; os.write(2, b'Error: '); time.sleep(0.05); "
        "os.write(2, b'runner unavailable' + b'!' * 20000); raise SystemExit(1)"
    )
    with pytest.raises(RuntimeError, match="Error: runner unavailable") as exc:
        await _process([sys.executable, "-c", script], {}, None)
    assert len(str(exc.value)) <= len("Runtime failed: ") + 300
