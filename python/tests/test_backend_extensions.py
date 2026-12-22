"""Exercise third-party backends using only public imports."""

import asyncio
import inspect
import sys
from types import SimpleNamespace

import best_sandbox as b
import pytest
from best_sandbox.backends import (
    ExecutionPipe,
    collect_files,
    execute_process,
    prepare_guest,
    stage_files,
)
from volume_fixtures import work_mounts


def test_backend_abstract_contracts():
    for cls in (b.SandboxBackend, b.BackendExecution):
        assert inspect.isabstract(cls)
        with pytest.raises(TypeError):
            cls()
    for name in b.__all__:
        if name.endswith("Backend") and name != "SandboxBackend":
            cls = getattr(b, name)
            assert issubclass(cls, b.SandboxBackend) and not inspect.isabstract(cls)
    assert issubclass(ExecutionPipe, b.BackendExecution)
    for helper in (
        ExecutionPipe,
        stage_files,
        collect_files,
        execute_process,
        prepare_guest,
    ):
        assert not hasattr(b, helper.__name__)
    with pytest.raises(TypeError, match="run or open"):

        class Incomplete(b.SandboxBackend):
            name = "incomplete"


@pytest.mark.asyncio
async def test_default_open_binds_scope_and_checks_platform():
    class Echo(b.SandboxBackend):
        name = "echo-service"

        async def run(self, scope, frame, dispatch):
            return {"stdout": scope.sandbox_id, "stderr": "", "exitCode": 0}

    backend = Echo()
    with pytest.raises(NotImplementedError, match="workspace"):
        b.Sandbox.create(backend=backend, workspace_mode="incremental")
    box = b.Sandbox.create(backend=backend)
    try:
        async with (
            box.spawn(mounts=work_mounts()) as a,
            box.spawn(mounts=work_mounts()) as other,
        ):
            assert a.sandbox_id != other.sandbox_id
            for s in (a, other, a):
                result = await s.bash("probe")
                assert result.stdout == s.sandbox_id == s.instance_id
    finally:
        await box.close()
    backend.platform = "foreign"
    with pytest.raises(RuntimeError, match="Wrong host"):
        await backend.open(SimpleNamespace(sandbox_id="s"))


@pytest.mark.asyncio
@pytest.mark.skipif(sys.platform not in {"darwin", "linux"}, reason="native backend")
async def test_local_subclass_name_does_not_select_isolation():
    class Named(
        b.MacOSSandboxBackend if sys.platform == "darwin" else b.LinuxSandboxBackend
    ):
        name = "my-service"

    box = b.Sandbox.create(backend=Named(volume_mode="sync"))
    try:
        async with box.spawn() as s:
            assert (await s.bash("printf hello")).stdout == "hello"
    finally:
        await box.close()


@pytest.mark.asyncio
async def test_session_release_precedes_backend_shutdown_on_cancellation():
    log = []
    started = asyncio.Event()

    class Handle(b.BackendExecution):
        async def run(self, frame, dispatch):
            started.set()
            try:
                await asyncio.Event().wait()
            finally:
                log.append("cancel")

        async def close(self):
            log.append("release")

    class Backend(b.SandboxBackend):
        name = "lease"

        async def open(self, scope):
            log.append("open")
            return Handle(scope.sandbox_id)

        async def close(self):
            log.append("close")

    box = b.Sandbox.create(backend=Backend())
    try:
        async with box.spawn() as session:
            task = asyncio.create_task(session.bash("wait", call_id="wait"))
            await asyncio.wait_for(started.wait(), 3)
            assert await session.cancel("wait")
            await asyncio.gather(task, return_exceptions=True)
    finally:
        await box.close()
    await box.close()
    assert log == ["open", "cancel", "release", "close"]


@pytest.mark.asyncio
async def test_callback_handle_cleanup_is_idempotent():
    released = []

    async def run(frame, dispatch):
        return frame

    async def release():
        released.append(True)

    handle = b.BackendExecution.create(run, close=release, instance_id="id")
    assert handle.instance_id == "id"
    assert await handle.run({"answer": 42}, None) == {"answer": 42}
    await handle.close()
    await handle.close()
    with pytest.raises(RuntimeError, match="closed"):
        await handle.run({}, None)
    assert released == [True]


@pytest.mark.asyncio
async def test_public_synchronized_file_helpers(tmp_path):
    tree = {"nested": None, "nested/x": "AP8=", "empty": "", "empty-dir": None}
    limits = b.ResourceLimits(files=4, file_bytes=2, workspace_bytes=2)
    await stage_files(tmp_path, tree, limits)
    assert await collect_files(tmp_path, limits) == tree
    with pytest.raises(ValueError, match="empty staging"):
        await stage_files(tmp_path, {"empty": "eA=="})
    assert (tmp_path / "empty").read_bytes() == b""
    with pytest.raises(ValueError, match="limit"):
        await collect_files(tmp_path, b.ResourceLimits(workspace_bytes=1))
    if sys.platform != "win32":
        (tmp_path / "link").symlink_to(tmp_path / "nested/x")
        with pytest.raises(ValueError, match="Unsafe"):
            await collect_files(tmp_path)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "tree",
    [
        {"../escaped": "YQ=="},
        {"/abs": ""},
        {"bad\\path": ""},
        {"bad": "!@!"},
        {"a/b/c": None},
        {"a": "YWJj"},
    ],
)
async def test_staging_rejects_invalid_paths_data_and_limits(tmp_path, tree):
    with pytest.raises(ValueError):
        await stage_files(tmp_path, tree, b.ResourceLimits(file_bytes=2, files=2))
    assert not (tmp_path.parent / "escaped").exists()


@pytest.mark.asyncio
async def test_public_process_transport():
    program = """
import json, os, sys
for request in sys.stdin:
    print(json.dumps({'op': 'probe', 'pid': os.getpid()}), flush=True)
    reply = json.loads(sys.stdin.readline())
    print(json.dumps({'result': {'exitCode':0,'stdout':reply['value'],'stderr':''}}), flush=True)
    if not json.loads(request)['keep']: break
"""
    argv = [sys.executable, "-IB", "-c", program]
    pids = []
    waiting = asyncio.Event()
    release = asyncio.Event()

    async def dispatch(msg):
        assert msg["op"] == "probe"
        pids.append(msg["pid"])
        waiting.set()
        await release.wait()
        return "ok"

    pipe = ExecutionPipe(argv, persistent=True)
    try:
        pending = asyncio.create_task(pipe.run({"keep": True}, dispatch))
        await asyncio.wait_for(waiting.wait(), 5)
        with pytest.raises(RuntimeError, match="busy"):
            await pipe.run({"keep": True}, dispatch)
        release.set()
        assert (await pending)["stdout"] == "ok"
        assert (await pipe.run({"keep": True}, dispatch))["stdout"] == "ok"
        assert len(pids) == 2 and pids[0] == pids[1]
    finally:
        release.set()
        await pipe.close()
    assert (await execute_process(argv, {"keep": False}, dispatch))["stdout"] == "ok"
    assert len(pids) == 3


@pytest.mark.asyncio
async def test_guest_bootstrap_cache_hit_uses_public_api():
    async def exchange(command, payload):
        assert "best-sandbox-prepare probe py " in command and not payload
        return "cached"

    assert (await prepare_guest(exchange)).startswith(
        'python3 -IB "$HOME/.best-sandbox-exec/'
    )


@pytest.mark.asyncio
async def test_backend_factory_binds_scope_and_requires_explicit_capabilities():
    log = []

    async def run(scope, frame, dispatch):
        log.append(scope.sandbox_id)
        return {"stdout": frame["code"], "stderr": "", "exitCode": 0}

    async def close():
        log.append("close")

    for invalid in [
        {},
        {"run": run, "open": run},
        {"run": True},
        {"run": run, "supports_commands": "yes"},
        {"open": run, "close": 0},
    ]:
        with pytest.raises(TypeError):
            b.SandboxBackend.create(name="probe", **invalid)
    backend = b.SandboxBackend.create(name="probe", run=run, close=close)
    assert not (
        backend.supports_network
        or backend.supports_commands
        or backend.supports_incremental
    )
    with pytest.raises(NotImplementedError, match="workspace"):
        b.Sandbox.create(backend=backend, workspace_mode="incremental")
    box = b.Sandbox.create(backend=backend)
    try:
        async with box.spawn(mounts=work_mounts()) as session:
            assert (await session.bash("first")).stdout == "first"
            assert log == [session.sandbox_id]
            assert session.instance_id == session.sandbox_id
    finally:
        await box.close()
    assert log == [session.sandbox_id, "close"]
    for allow in (False, True):
        backend = b.SandboxBackend.create(name="probe", run=run, supports_network=allow)
        box = b.Sandbox.create(
            backend=backend, permissions=b.SandboxPermissions(network="allow")
        )
        try:
            if allow:
                async with box.spawn(mounts=work_mounts()) as session:
                    assert (await session.bash("probe")).stdout == "probe"
            else:
                with pytest.raises(NotImplementedError, match="offline"):
                    async with box.spawn(mounts=work_mounts()):
                        pytest.fail("unexpected network capability")
        finally:
            await box.close()


@pytest.mark.asyncio
async def test_host_commands_require_explicit_opt_in():
    from pydantic import BaseModel, RootModel

    class Empty(BaseModel, extra="forbid"):
        pass

    text = RootModel[str]
    cmd = b.Command("probe", input=Empty, output=text, handler=lambda *_: text("ok"))

    callbacks = []
    probe = {"op": "command", "name": "probe", "args": []}

    async def run(scope, frame, dispatch):
        callbacks.append(dispatch)
        reply = await dispatch(probe)
        return {"exitCode": 0, "stdout": reply["stdout"], "stderr": ""}

    for options in ({}, {"supports_commands": True}):
        backend = b.SandboxBackend.create(name="tool", run=run, **options)
        box = b.Sandbox.create(backend=backend, commands=[cmd])
        try:
            if options:
                async with box.spawn() as session:
                    assert (await session.bash("probe")).stdout == "ok"
                    with pytest.raises(RuntimeError, match="expired"):
                        await callbacks[0](probe)
            else:
                with pytest.raises(NotImplementedError, match="Host commands"):
                    async with box.spawn():
                        pytest.fail("unexpected command callback")
        finally:
            await box.close()
