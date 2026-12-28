import os
import sys
from pathlib import Path

import best_sandbox as b
import best_vfs as vfs
import pytest
from volume_fixtures import work_mounts

pytestmark = pytest.mark.asyncio


async def test_scratch_and_system_roots_are_reserved(tmp_path):
    config = tmp_path / "sandbox.toml"
    for key in ("workspace_path", "temp_path"):
        config.write_text(f'{key} = "/project"')
        with pytest.raises(ValueError):
            b.SandboxConfig.from_file(config)
        with pytest.raises(TypeError):
            b.Sandbox.create(**{key: "/project"})

    volume = vfs.MemoryVolume()
    for path in ("/tmp", "/usr", "/com1", "/dir/sub"):
        with pytest.raises(ValueError):
            b.Sandbox.create(mounts={path: volume})

    box = b.Sandbox.create()
    try:
        with pytest.raises(ValueError):
            async with box.spawn(mounts={"/tmp": volume}):
                pytest.fail("scratch mount accepted")
        async with box.spawn(mounts=work_mounts()) as s:
            for path in ("/tmp", "/workspace"):
                with pytest.raises(ValueError):
                    await s.set_resource(path, volume)
            assert set(s.mounts) == {"/workspace"}
            await s.vfs.write_file("/workspace/x", "ok")
            data = await s.snapshot("/workspace")
        async with box.spawn(
            mounts=work_mounts(),
            permissions=b.SandboxPermissions(deny_write=("/workspace",)),
        ) as s:
            with pytest.raises(PermissionError):
                await s.restore(data, mount="/workspace")
    finally:
        await box.close()


@pytest.mark.parametrize("mode", ["sync", "incremental"])
async def test_workspace_transfer_and_private_tmp(mode):
    box = b.Sandbox.create(
        workspace_mode=mode,
        mounts={"/project": vfs.MemoryVolume({"input": "data"})},
        backend=b.local_backend(volume_mode="sync"),
    )
    history = b.WorkspaceHistory(
        vfs.MemoryVolume(capabilities=vfs.VolumeCapabilities.read_write())
    )
    try:
        async with box.spawn(mounts=work_mounts()) as s:
            await s.vfs.write_file("/workspace/x", "hello")
            result = await s.bash(
                'set -eu; test "$PWD" = "${BEST_SANDBOX_ROOT%/}/workspace"; test "$TMP" = "$TMPDIR"; test "$TEMP" = "$TMPDIR"; '
                'cat x ../project/input > "$TMPDIR/part"; cat "$TMPDIR/part" > "${BEST_SANDBOX_ROOT%/}/workspace/out"; echo "$TMPDIR"',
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
                'print((pathlib.Path(os.environ["BEST_SANDBOX_ROOT"]) / "workspace" / "out").read_text())'
            )
            assert result.stdout == "hellodata\n", result
            data = await s.snapshot("/workspace")
            version = await history.capture(s, "/workspace")
            await s.vfs.write_file("/workspace/x", "edited")
            await history.restore(s, version, mount="/workspace", replace=True)
            assert await s.vfs.read_file("/workspace/x") == "hello"
        async with box.spawn(mounts=work_mounts()) as other:
            await other.restore(data, mount="/workspace")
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
        async with box.spawn(mounts=work_mounts()) as s:
            result = await s.bash(
                'set -eu; test "$TMPDIR" = /tmp; test "$BEST_SANDBOX_ROOT" = /; echo a > "$TMPDIR/x"'
            )
            assert result.exit_code == 0, result
            result = await s.python(
                "import os,tempfile\np=tempfile.gettempdir()\n"
                'assert p == "/tmp" and os.statvfs(p).f_blocks * os.statvfs(p).f_frsize == 8 << 20\n'
                'open(os.environ["BEST_SANDBOX_ROOT"]+"/workspace/out","w").write(open(p+"/x").read())'
            )
            assert result.exit_code == 0, result
            assert await s.vfs.read_file("/workspace/out") == "a\n"
    finally:
        await box.close()


async def test_empty_view_and_explicit_workspace(tmp_path):
    box = b.Sandbox.create()
    async with box.spawn() as s:
        assert not s.inspect()["mounts"] and await s.vfs.listdir("/") == []
        assert (await s.bash("printf root", cwd="/")).stdout == "root"
        with pytest.raises(ValueError, match="Unknown mount"):
            await s.snapshot("/workspace")
        await s.set_resource("/workspace", vfs.MemoryVolume({"x": "readonly"}))
        assert await s.vfs.read_file("/workspace/x") == "readonly"
        with pytest.raises(PermissionError):
            await s.vfs.write_file("/workspace/x", "no")
        await s.set_resource("/workspace", None)
        assert await s.vfs.listdir("/") == []
    await box.close()
    config = tmp_path / "sandbox.toml"
    config.write_text(
        f'[sandbox.backend]\ntype="docker"\n[sandbox.backend.docker]\nimage="test"\n[sandbox.mounts.workspace]\ntype="directory"\npath="{tmp_path.as_posix()}"\nmode="bind"'
    )
    box = b.SandboxConfig.from_file(config).create()
    async with box.spawn() as s:
        assert s.inspect()["mounts"] == ["/workspace"]
        assert s.instance_id is None
    await box.close()


async def test_incremental_mounts_share_budget_but_keep_paths_separate():
    rw = vfs.VolumeCapabilities.read_write()
    box = b.Sandbox.create(
        backend=b.local_backend(volume_mode="sync"),
        workspace_mode="incremental",
        mounts={
            "/workspace": vfs.MemoryVolume({"n": "A"}, capabilities=rw),
            "/project": vfs.MemoryVolume({"n": "B"}, capabilities=rw),
            "/input": vfs.MemoryVolume({"n": "C"}),
        },
    )
    try:
        async with box.spawn() as s:
            result = await s.bash(
                "cat workspace/n project/n input/n; printf left > workspace/n; printf right > project/n"
            )
            assert result.stdout == "ABC" and result.exit_code == 0
            assert s.last_sync.sent_bytes == 3 and s.last_sync.received_bytes == 9
            assert (
                await s.bash("cat workspace/n project/n input/n")
            ).stdout == "leftrightC"
            assert s.last_sync.sent_bytes == s.last_sync.received_bytes == 0
            data = await s.snapshot("/project")
            history = b.WorkspaceHistory(vfs.MemoryVolume(capabilities=rw))
            version = await history.capture(s, "/project")
        async with box.spawn(mounts={"/copy": vfs.MemoryVolume(capabilities=rw)}) as s:
            assert await s.vfs.read_file("/workspace/n") == "left"
            await s.restore(data, mount="/copy")
            assert await s.vfs.read_file("/copy/n") == "right"
            await history.restore(s, version, mount="/workspace", replace=True)
            assert await s.vfs.read_file("/workspace/n") == "right"
    finally:
        await box.close()
    box = b.Sandbox.create(
        backend=b.local_backend(volume_mode="sync"),
        workspace_mode="incremental",
        limits=b.ResourceLimits(workspace_bytes=3),
        mounts={"/a": vfs.MemoryVolume({"n": "12"}), "/b": vfs.MemoryVolume({"n": "34"})},
    )
    async with box.spawn() as s:
        with pytest.raises(ValueError, match="limit"):
            await s.bash("true")
    await box.close()


async def test_incremental_file_limit_applies_before_any_volume_is_written():
    rw = vfs.VolumeCapabilities.read_write()
    box = b.Sandbox.create(
        backend=b.local_backend(volume_mode="sync"),
        workspace_mode="incremental",
        limits=b.ResourceLimits(files=1),
        mounts={
            "/first": vfs.MemoryVolume(capabilities=rw),
            "/second": vfs.MemoryVolume(capabilities=rw),
        },
    )
    try:
        async with box.spawn() as s:
            with pytest.raises((RuntimeError, ValueError), match="limit"):
                await s.bash("touch first/file second/file")
            assert await s.vfs.listdir("/first") == []
            assert await s.vfs.listdir("/second") == []
    finally:
        await box.close()
