import asyncio
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import best_sandbox as b
import best_vfs as vfs
import pytest
from volume_fixtures import work_mounts

IMAGE = "python:3.12-slim"
docker = pytest.mark.skipif(not os.getenv("BEST_TEST_DOCKER"), reason="needs Docker")
write = vfs.VolumeCapabilities.read_write()


def test_bind_config(tmp_path):
    config = tmp_path / "sandbox.toml"
    config.write_text(f"""
[sandbox.backend]
type = "docker"
[sandbox.backend.docker]
image = "{IMAGE}"
lifecycle = "session"
[sandbox.mounts.project]
type = "directory"
path = '{tmp_path}'
mode = "bind"
writable = true
""")
    c = b.SandboxConfig.from_file(config)
    box = c.create()
    assert box.backend.lifecycle == "session"
    assert box.mounts["/project"].mode == "bind"
    assert box.mounts["/project"].capabilities == write
    with pytest.raises(ValueError, match="Duplicate"):
        c.create(mounts={"/project": vfs.MemoryVolume()})
    base = tmp_path / "base.toml"
    base.write_text('[sandbox.backend]\ntype="local"')
    with pytest.raises(PermissionError, match="mounts"):
        b.SandboxConfig.from_files([config, base])
    for opts in [{"path": "."}, {"writable": 1}, {"mode": "fuse"}, {"type": "http"}]:
        with pytest.raises(ValueError):
            b.SandboxConfig(
                {
                    "mounts": {
                        "project": {"type": "directory", "path": str(tmp_path), **opts}
                    }
                }
            )
    with pytest.raises(ValueError):
        b.DockerSandboxBackend(IMAGE, lifecycle="global")


@pytest.mark.asyncio
async def test_bind_rejects_filtered_or_forwarded_views(tmp_path):
    class DerivedDocker(b.DockerSandboxBackend):
        pass

    class DerivedLinux(b.LinuxSandboxBackend):
        pass

    class DerivedMacOS(b.MacOSSandboxBackend):
        pass

    volume = b.DirectoryVolume(tmp_path, mode="bind", capabilities=write)
    for options, mounts in [
        ({"permissions": b.SandboxPermissions(deny_read=["/project/secret"])}, {}),
        ({"permissions": b.SandboxPermissions(deny_write=["/project/x"])}, {}),
        ({"workspace_commit": "manual"}, {}),
        ({"backend": b.WSLBackend()}, {}),
        ({"backend": DerivedMacOS()}, {}),
        (
            {
                "backend": b.SandboxBackend.create(
                    name="docker", open=b.DockerSandboxBackend(IMAGE).open
                )
            },
            {},
        ),
        ({"backend": DerivedDocker(IMAGE)}, {}),
        ({"backend": DerivedLinux()}, {}),
        ({}, {"/other": b.DirectoryVolume(tmp_path)}),
        (
            {},
            {
                "/other": vfs.CompositeVolume(
                    {
                        "nested": vfs.ManifestVolume(
                            {"x": (b.DirectoryVolume(tmp_path), "a")}
                        )
                    }
                )
            },
        ),
        ({}, {"/other": vfs.DatabaseVolume(tmp_path / "data.db", "test")}),
        ({}, {"/other": vfs.GitVolume(tmp_path, "a" * 40)}),
        (
            {},
            {
                "/partial": b.DirectoryVolume(
                    tmp_path, mode="bind", capabilities=vfs.VolumeCapabilities(write=True)
                ),
                "/project": vfs.MemoryVolume(),
            },
        ),
    ]:
        box = b.Sandbox.create(**{"backend": b.DockerSandboxBackend(IMAGE), **options})
        with pytest.raises((ValueError, PermissionError), match="bind"):
            async with box.spawn(mounts={"/project": volume, **mounts}):
                pytest.fail("bind must fail before compute")
        await box.close()


@pytest.mark.asyncio
async def test_dynamic_mount_validation_preserves_previous_view(tmp_path):
    for backend, options, reason in [
        (b.WSLBackend(), {}, "local Linux"),
        (
            b.MacOSSandboxBackend(),
            {"mounts": {"/other": b.DirectoryVolume(tmp_path)}},
            "Overlapping",
        ),
        (
            b.DockerSandboxBackend(IMAGE),
            {"mounts": {"/other": b.DirectoryVolume(tmp_path)}},
            "Overlapping",
        ),
    ]:
        box = b.Sandbox.create(backend=backend, **options)
        async with box.spawn() as s:
            await s.set_resource("/data", vfs.MemoryVolume({"x": "old"}))
            with pytest.raises((PermissionError, ValueError), match=reason):
                await s.set_resource("/data", b.DirectoryVolume(tmp_path, mode="bind"))
            assert await s.vfs.read_file("/data/x") == "old"
            assert s.instance_id is None
            if sys.platform == "darwin" and backend.name == "macos":
                assert (await s.bash("cat data/x")).stdout == "old"
            await s.set_resource("/data", None)
        await box.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("platform", ["linux", "macos", "docker"])
async def test_direct_mount_bypasses_staging(platform):
    if platform == "docker" and not os.getenv("BEST_TEST_DOCKER"):
        pytest.skip("needs Docker")
    if platform == "linux" and sys.platform != "linux":
        pytest.skip("needs Linux")
    if platform == "macos" and sys.platform != "darwin":
        pytest.skip("needs macOS")
    backend = (
        b.LinuxSandboxBackend()
        if platform == "linux"
        else b.MacOSSandboxBackend()
        if platform == "macos"
        else b.DockerSandboxBackend(IMAGE)
    )
    with TemporaryDirectory(dir=Path.home()) as root:
        source = Path(root) / "project"
        cache = Path(root) / "cache"
        source.mkdir()
        cache.mkdir(mode=0o700)
        (source / "main.sh").write_text(
            'wc -c < big; echo cached > "${BEST_SANDBOX_ROOT%/}/cache/file"; exit 7'
        )
        with (source / "big").open("wb") as f:
            f.truncate(65 << 20)
        box = b.Sandbox.create(
            backend=backend,
            mounts={
                "/cache": b.DirectoryVolume(cache, mode="bind", capabilities=write),
            },
        )
        try:
            async with box.spawn() as s:
                await s.set_resource("/project", b.DirectoryVolume(source, mode="bind"))
                with pytest.raises(ValueError, match="Overlapping"):
                    await s.set_resource("/alias", b.DirectoryVolume(source))
                out = await s.run_file("/project/main.sh", cwd="/project")
                assert out.exit_code == 7 and int(out.stdout) == 65 << 20, out
                assert (cache / "file").read_text() == "cached\n"
                assert (
                    await s.bash('touch "${BEST_SANDBOX_ROOT%/}/project/no"')
                ).exit_code != 0
                assert not (source / "no").exists()
            async with box.spawn(
                permissions=b.SandboxPermissions(deny_write=["/cache"])
            ) as s:
                out = await s.bash(
                    'cat "${BEST_SANDBOX_ROOT%/}/cache/file"; touch "${BEST_SANDBOX_ROOT%/}/cache/no"'
                )
                assert out.stdout == "cached\n" and out.exit_code != 0
            assert cache.stat().st_mode & 0o777 == 0o700
        finally:
            await box.close()


async def assert_removed(identifier):
    assert identifier.strip()
    listing = await asyncio.create_subprocess_exec(
        "docker",
        "ps",
        "-aq",
        "--filter",
        f"id={identifier.strip()}",
        stdout=asyncio.subprocess.PIPE,
    )
    stdout, _ = await listing.communicate()
    assert listing.returncode == 0 and not stdout.strip()


@docker
@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["sync", "incremental"])
async def test_docker_session(mode):
    class NamedDocker(b.DockerSandboxBackend):
        name = "team-container"

    box = b.Sandbox.create(
        backend=NamedDocker(IMAGE, lifecycle="session"), workspace_mode=mode
    )
    try:
        async with (
            box.spawn(mounts=work_mounts()) as a,
            box.spawn(mounts=work_mounts()) as other,
        ):
            one = await a.bash(
                "echo $HOSTNAME; echo first >/workspace/a; touch /tmp/marker",
                env={"ONLY_ONE": "x"},
            )
            two = await a.bash(
                'test -f /tmp/marker && test -z "$ONLY_ONE" && echo $HOSTNAME && cat /workspace/a'
            )
            assert (
                one.exit_code == two.exit_code == 0
                and two.stdout == one.stdout + "first\n"
            )
            separate = await other.bash("test ! -e /tmp/marker && echo $HOSTNAME")
            assert separate.exit_code == 0 and separate.stdout != one.stdout
            await a.vfs.write_file("/workspace/a", "new")
            assert (await a.bash("cat /workspace/a")).stdout == "new"
            assert (await a.bash("echo bad >/workspace/a; exit 7")).exit_code == 7
            assert (await a.bash("cat /workspace/a")).stdout == "new"
            assert (await a.bash("sleep 10", timeout=0.3)).timed_out
            assert (await a.bash("test ! -e /tmp/marker")).exit_code == 0
            last = (await a.bash("echo $HOSTNAME")).stdout.strip()
            assert last
        await assert_removed(last)
    finally:
        await box.close()


@docker
@pytest.mark.asyncio
async def test_session_cancellation_and_orphans():
    box = b.Sandbox.create(backend=b.DockerSandboxBackend(IMAGE, lifecycle="session"))
    try:
        async with box.spawn() as s:
            first = await s.bash(
                "echo $HOSTNAME; sleep 30 </dev/null >/dev/null 2>&1 &"
            )
            next_call = await s.bash("echo $HOSTNAME")
            assert (
                first.exit_code == next_call.exit_code == 0
                and first.stdout != next_call.stdout
            )
            await assert_removed(first.stdout)
            task = asyncio.create_task(s.bash("sleep 30", call_id="wait"))
            await asyncio.sleep(0.3)
            assert await s.cancel("wait")
            await asyncio.gather(task, return_exceptions=True)
            await assert_removed(next_call.stdout)
            final = await s.bash("echo $HOSTNAME")
            assert final.exit_code == 0 and final.stdout != next_call.stdout
    finally:
        await box.close()
