import os
import sys
from pathlib import Path

import best_sandbox as b
import pytest

pytestmark = pytest.mark.asyncio


async def test_path_configuration_and_collisions(tmp_path):
    base = tmp_path / "base.toml"
    base.write_text('workspace_path = "/project"\ntemp_path = "/scratch"\n')
    config = b.SandboxConfig.from_file(base)
    box = config.create()
    assert (box.workspace_path, box.temp_path) == ("/project", "/scratch")
    override = config.create(workspace_path="/docs", temp_path="/cache")
    assert (override.workspace_path, override.temp_path) == ("/docs", "/cache")
    await override.close()
    with pytest.raises(PermissionError):
        b.SandboxConfig.from_files([base, base])
    for bad in (
        "",
        "/",
        "data",
        "/a/b",
        "/../etc",
        "/usr",
        "/com1",
        "/Bad",
        None,
        "/x\n",
    ):
        for key in ("temp_path", "workspace_path"):
            with pytest.raises(ValueError):
                b.SandboxConfig({key: bad})
            with pytest.raises(ValueError):
                b.Sandbox.create(**{key: bad})
    with pytest.raises(ValueError):
        config.create(temp_path="/project")
    vol = b.MemoryVolume()
    for target in ("/project", "/scratch"):
        with pytest.raises(ValueError):
            config.create(mounts={target: vol})
    with pytest.raises(ValueError):
        async with box.spawn(mounts={"/scratch": vol}):
            pytest.fail("scratch mount accepted")
    async with box.spawn() as s:
        with pytest.raises(ValueError):
            await s.set_resource("/scratch", vol)
        assert set(s.mounts) == {"/project"}
        await s.vfs.write_file("/project/x", "ok")
        data = await s.snapshot()
    async with box.spawn(
        permissions=b.SandboxPermissions(deny_write=("/project",))
    ) as s:
        with pytest.raises(PermissionError):
            await s.restore(data)
    await box.close()


@pytest.mark.parametrize("mode", ["sync", "incremental"])
async def test_workspace_transfer_and_private_tmp(mode):
    box = b.Sandbox.create(
        workspace_path="/project",
        temp_path="/scratch",
        workspace_mode=mode,
        mounts={"/workspace": b.MemoryVolume({"input": "data"})},
        backend=b.local_backend(volume_mode="sync"),
    )
    history = b.WorkspaceHistory(
        b.MemoryVolume(capabilities=b.VolumeCapabilities.read_write())
    )
    try:
        async with box.spawn() as s:
            assert s.vfs.workspace_path == s.scope.workspace_path == "/project"
            await s.vfs.write_file("/project/x", "hello")
            result = await s.bash(
                'set -eu; test "$PWD" = "$BEST_SANDBOX_WORKSPACE"; test "$TMP" = "$TMPDIR"; '
                'cat x ../workspace/input > "$TMPDIR/part"; cat "$TMPDIR/part" > "$BEST_SANDBOX_WORKSPACE/out"; echo "$TMPDIR"',
                cwd="/project",
            )
            assert result.exit_code == 0, result
            temp = Path(result.stdout.strip())
            assert temp.name == "scratch"
            if sys.platform == "darwin":
                assert not temp.exists()
            assert await s.vfs.read_file("/project/out") == "hellodata"
            result = await s.python(
                "import os,tempfile,pathlib\n"
                "p = pathlib.Path(tempfile.gettempdir())\n"
                'assert p.name == "scratch" and not (p / "part").exists()\n'
                'print((pathlib.Path(os.environ["BEST_SANDBOX_WORKSPACE"]) / "out").read_text())'
            )
            assert result.stdout == "hellodata\n", result
            data = await s.snapshot()
            version = await history.capture(s)
            await s.vfs.write_file("/project/x", "edited")
            await history.restore(s, version, replace=True)
            assert await s.vfs.read_file("/project/x") == "hello"
        async with box.spawn() as other:
            await other.restore(data)
            assert await other.vfs.read_file("/project/out") == "hellodata"
            assert await other.vfs.read_file("/workspace/input") == "data"
    finally:
        await box.close()


@pytest.mark.skipif(not os.getenv("BEST_TEST_DOCKER"), reason="needs Docker")
async def test_docker_session_custom_scratch():
    box = b.Sandbox.create(
        backend=b.DockerSandboxBackend("python:3.12-slim", lifecycle="session"),
        workspace_path="/project",
        temp_path="/scratch",
        limits=b.ResourceLimits(scratch_bytes=8 << 20),
    )
    try:
        async with box.spawn() as s:
            result = await s.bash(
                'set -eu; test "$TMPDIR" = /scratch; test "$BEST_SANDBOX_WORKSPACE" = /project; echo a > "$TMPDIR/x"'
            )
            assert result.exit_code == 0, result
            result = await s.python(
                "import os,tempfile\np=tempfile.gettempdir()\n"
                'assert p == "/scratch" and os.statvfs(p).f_blocks * os.statvfs(p).f_frsize == 8 << 20\n'
                'open("/project/out","w").write(open(p+"/x").read())'
            )
            assert result.exit_code == 0, result
            assert await s.vfs.read_file("/project/out") == "a\n"
    finally:
        await box.close()
