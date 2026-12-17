import os
import sys
from pathlib import Path

import best_sandbox as b
import pytest

pytestmark = pytest.mark.asyncio


async def test_layout_is_reserved_and_cannot_be_reconfigured(tmp_path):
    config = tmp_path / "sandbox.toml"
    for key in ("workspace_path", "temp_path"):
        config.write_text(f'{key} = "/project"')
        with pytest.raises(ValueError):
            b.SandboxConfig.from_file(config)
        with pytest.raises(TypeError):
            b.Sandbox.create(**{key: "/project"})

    volume = b.MemoryVolume()
    for path in ("/workspace", "/tmp", "/usr", "/com1", "/dir/sub"):
        with pytest.raises(ValueError):
            b.Sandbox.create(mounts={path: volume})

    box = b.Sandbox.create()
    try:
        with pytest.raises(ValueError):
            async with box.spawn(mounts={"/tmp": volume}):
                pytest.fail("scratch mount accepted")
        async with box.spawn() as s:
            for path in ("/tmp", "/workspace"):
                with pytest.raises(ValueError):
                    await s.set_resource(path, volume)
            assert set(s.mounts) == {"/workspace"}
            await s.vfs.write_file("/workspace/x", "ok")
            data = await s.snapshot()
        async with box.spawn(
            permissions=b.SandboxPermissions(deny_write=("/workspace",))
        ) as s:
            with pytest.raises(PermissionError):
                await s.restore(data)
    finally:
        await box.close()


@pytest.mark.parametrize("mode", ["sync", "incremental"])
async def test_workspace_transfer_and_private_tmp(mode):
    box = b.Sandbox.create(
        workspace_mode=mode,
        mounts={"/project": b.MemoryVolume({"input": "data"})},
        backend=b.local_backend(volume_mode="sync"),
    )
    history = b.WorkspaceHistory(
        b.MemoryVolume(capabilities=b.VolumeCapabilities.read_write())
    )
    try:
        async with box.spawn() as s:
            await s.vfs.write_file("/workspace/x", "hello")
            result = await s.bash(
                'set -eu; test "$PWD" = "$BEST_SANDBOX_WORKSPACE"; test "$TMP" = "$TMPDIR"; test "$TEMP" = "$TMPDIR"; '
                'cat x ../project/input > "$TMPDIR/part"; cat "$TMPDIR/part" > "$BEST_SANDBOX_WORKSPACE/out"; echo "$TMPDIR"',
                cwd="/workspace",
            )
            assert result.exit_code == 0, result
            temp = Path(result.stdout.strip())
            assert temp.is_absolute()
            if sys.platform == "darwin":
                assert not temp.exists()
            assert await s.vfs.read_file("/workspace/out") == "hellodata"
            result = await s.python(
                "import os,tempfile,pathlib\n"
                "p = pathlib.Path(tempfile.gettempdir())\n"
                'assert p == pathlib.Path(os.environ["TMPDIR"]) and not (p / "part").exists()\n'
                'print((pathlib.Path(os.environ["BEST_SANDBOX_WORKSPACE"]) / "out").read_text())'
            )
            assert result.stdout == "hellodata\n", result
            data = await s.snapshot()
            version = await history.capture(s)
            await s.vfs.write_file("/workspace/x", "edited")
            await history.restore(s, version, replace=True)
            assert await s.vfs.read_file("/workspace/x") == "hello"
        async with box.spawn() as other:
            await other.restore(data)
            assert await other.vfs.read_file("/workspace/out") == "hellodata"
            assert await other.vfs.read_file("/project/input") == "data"
            assert {entry.name for entry in await other.vfs.listdir("/workspace")} == {
                "x",
                "out",
            }
    finally:
        await box.close()


@pytest.mark.skipif(not os.getenv("BEST_TEST_DOCKER"), reason="needs Docker")
async def test_docker_session_managed_scratch_and_size_limit():
    box = b.Sandbox.create(
        backend=b.DockerSandboxBackend("python:3.12-slim", lifecycle="session"),
        limits=b.ResourceLimits(scratch_bytes=8 << 20),
    )
    try:
        async with box.spawn() as s:
            result = await s.bash(
                'set -eu; test "$TMPDIR" = /tmp; test "$BEST_SANDBOX_WORKSPACE" = /workspace; echo a > "$TMPDIR/x"'
            )
            assert result.exit_code == 0, result
            result = await s.python(
                "import os,tempfile\np=tempfile.gettempdir()\n"
                'assert p == "/tmp" and os.statvfs(p).f_blocks * os.statvfs(p).f_frsize == 8 << 20\n'
                'open(os.environ["BEST_SANDBOX_WORKSPACE"]+"/out","w").write(open(p+"/x").read())'
            )
            assert result.exit_code == 0, result
            assert await s.vfs.read_file("/workspace/out") == "a\n"
    finally:
        await box.close()
