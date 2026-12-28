import asyncio
import io
import stat
import zipfile

import best_sandbox as b
import best_vfs as vfs
import pytest
from volume_fixtures import work_mounts

pytestmark = pytest.mark.asyncio


async def test_volume_paths_and_content_versions():
    from best_vfs import VOLUME_MAX_BYTES, sha256_digest, validate_volume_path

    path = validate_volume_path("docs/a.txt")
    with pytest.raises(ValueError):
        validate_volume_path("../a.txt")
    assert VOLUME_MAX_BYTES == 64 * 1024 * 1024
    volume = vfs.MemoryVolume({path: "abc"})
    data = await volume.read(path, max_bytes=VOLUME_MAX_BYTES)
    assert await volume.stat(path) == vfs.VolumeFileStat(
        size=3, version=sha256_digest(data)
    )
    assert (
        sha256_digest(data)
        == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    )


async def test_standalone_and_session_views():
    fs = b.VirtualFileSystem(
        permissions=b.SandboxPermissions(deny_read=("/src/secret.py",))
    )
    volume = vfs.MemoryVolume({"main.py": "print(1)", "secret.py": "private"})
    fs.mount("/src", volume)
    assert await fs.listdir("/src") == [vfs.VolumeEntry("main.py", "file", 8)]
    with pytest.raises(ValueError):
        fs.mount("/src", volume)
    box = b.Sandbox.create(vfs=fs, backend=b.local_backend(volume_mode="sync"))
    fs.mount("/late", volume)
    async with box.spawn(mounts=work_mounts()) as s:
        assert await s.vfs.listdir("/") == [
            vfs.VolumeEntry("src", "directory"),
            vfs.VolumeEntry("workspace", "directory"),
        ]
        with pytest.raises(RuntimeError):
            s.vfs.mount("/extra", volume)
        with pytest.raises(PermissionError):
            await s.run_file("/src/secret.py")
        with pytest.raises(PermissionError):
            await s.vfs.write_file("/src/main.py", "oops")
        with pytest.raises(ValueError, match="disabled"):
            await s.run_file("/workspace/main.ts")
        with pytest.raises(ValueError):
            await s.run_file("/workspace/../outside.py")
        with pytest.raises(ValueError):
            await s.run_file("/workspace/a.txt")
        with pytest.raises(FileNotFoundError):
            await s.run_file("/workspace/missing.py")
        assert s.instance_id is None
        await s.vfs.write_file("/workspace/state", "before")
        assert await s.vfs.read_file("/workspace/state") == "before"
    with pytest.raises(RuntimeError):
        await s.vfs.listdir("/")
    assert await fs.read_file("/src/main.py") == "print(1)"
    await box.close()


async def test_run_file_project_and_persistence(tmp_path):
    fs = b.VirtualFileSystem()
    fs.mount(
        "/workspace",
        b.DirectoryVolume(tmp_path, capabilities=vfs.VolumeCapabilities.read_write()),
    )
    await fs.mkdir("/workspace/sub")
    await fs.write_file("/workspace/sub/helper.py", "number = 42")
    path = "/workspace/sub/main file.py"
    await fs.write_file(
        path,
        """import os, sys
from helper import number
assert __file__.endswith('/sub/main file.py')
assert sys.flags.isolated
print(number, os.environ["LABEL"])
open("workspace/result", "w").write(str(number))
""",
    )
    box = b.Sandbox.create(vfs=fs)
    async with box.spawn() as s:
        r = await s.run_file(path, env={"LABEL": "ok"}, call_id="file-1")
        assert not r.exit_code, r.stderr
        assert r.stdout == "42 ok\n" and r.call_id == "file-1"
        await s.vfs.write_file(
            "/workspace/fail.sh", "echo bad > workspace/result; exit 9"
        )
        assert (await s.run_file("/workspace/fail.sh")).exit_code == 9
    assert (tmp_path / "result").read_text() == "42"
    async with box.spawn() as s:
        assert await s.vfs.read_file("/workspace/result") == "42"
    await box.close()


async def test_snapshot_restore_limits_and_queue():
    box = b.Sandbox.create()
    async with box.spawn(mounts=work_mounts()) as s:
        await s.vfs.mkdir("/workspace/empty")
        await s.vfs.upload("/workspace/文件", b"\x00\xff")
        job = asyncio.create_task(s.bash("echo saved > workspace/log"))
        await asyncio.sleep(0)
        snap = await s.snapshot("/workspace")
        assert not (await job).exit_code
        await s.vfs.write_file("/workspace/extra", "keep")
        with pytest.raises(FileExistsError):
            await s.restore(snap, mount="/workspace")
        await s.restore(snap, mount="/workspace", replace=True)
        assert await s.vfs.listdir("/workspace") == [
            vfs.VolumeEntry("empty", "directory"),
            vfs.VolumeEntry("log", "file", 6),
            vfs.VolumeEntry("文件", "file", 2),
        ]
    async with box.spawn(mounts=work_mounts()) as s:
        await s.restore(snap, mount="/workspace")
        assert await s.vfs.read_file("/workspace/log") == "saved\n"
        assert await s.vfs.download("/workspace/文件") == b"\x00\xff"
        assert s.instance_id is None
    async with box.spawn(
        mounts=work_mounts(),
        permissions=b.SandboxPermissions(deny_write=("/workspace/log",)),
    ) as s:
        with pytest.raises(PermissionError):
            await s.restore(snap, mount="/workspace")
        assert await s.vfs.listdir("/workspace") == []
    await box.close()


async def test_bad_snapshot_does_not_modify_workspace():
    box = b.Sandbox.create()
    link = zipfile.ZipInfo("link")
    link.external_attr = (stat.S_IFLNK | 0o777) << 16
    async with box.spawn(mounts=work_mounts()) as s:
        for bad in ("../oops", "/input/run", "a\\b", "C:/tmp", link, "x/file"):
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as z:
                z.writestr("x", b"keep")
                z.writestr(bad, b"x")
            with pytest.raises(ValueError):
                await s.restore(buf.getvalue(), mount="/workspace")
            assert await s.vfs.listdir("/workspace") == []
    await box.close()


async def test_opendal_conditionally_create_and_read():
    volume = vfs.OpenDALVolume(
        "memory", capabilities=vfs.VolumeCapabilities(create=True, mkdir=True)
    )
    fs = b.VirtualFileSystem({"/store": volume})
    await fs.mkdir("/store/src")
    await fs.write_file("/store/src/run.py", "print(42)")
    assert await fs.listdir("/store") == [vfs.VolumeEntry("src", "directory")]
    assert await fs.listdir("/store/src") == [vfs.VolumeEntry("run.py", "file", 9)]
    assert await volume.read_range("src/run.py", 6, 15) == b"42)"
    assert await volume.read_range("src/run.py", 30, 3) == b""
    with pytest.raises(ValueError, match="limit"):
        await fs.download("/store/src/run.py", max_bytes=3)
    with pytest.raises(FileExistsError):
        await fs.write_file("/store/src/run.py", "replace")
    with pytest.raises(FileNotFoundError):
        await fs.read_file("/store/missing")
    with pytest.raises(ValueError, match="Unsupported"):
        vfs.OpenDALVolume("memory", capabilities=vfs.VolumeCapabilities(write=True))
    box = b.Sandbox.create(vfs=fs, backend=b.local_backend(volume_mode="sync"))
    async with box.spawn() as s:
        assert (await s.run_file("/store/src/run.py")).stdout == "42\n"
    await box.close()


async def test_mount_mappings_are_copied_and_layers_never_shadow():
    from types import MappingProxyType

    shared = vfs.MemoryVolume({"rate": "6"})
    mounts = {"/catalog": shared}
    readonly: vfs.VolumeMounts = MappingProxyType(mounts)
    fs = b.VirtualFileSystem(readonly)
    box = b.Sandbox.create(mounts=mounts)
    mounts["/catalog"] = vfs.MemoryVolume({"rate": "99"})
    assert await fs.read_file("/catalog/rate") == "6"
    with pytest.raises(TypeError):
        box.mounts["/catalog"] = shared
    with pytest.raises(ValueError, match="Duplicate"):
        b.Sandbox.create(vfs=fs, mounts=mounts)
    for kwargs in ({"mounts": mounts}, {"vfs": fs}):
        with pytest.raises(ValueError, match="Duplicate"):
            async with box.spawn(**kwargs):
                pytest.fail("expected mount collision")
    workspace = vfs.MemoryVolume(capabilities=vfs.VolumeCapabilities.read_write())
    extra = {"/workspace": workspace}
    order = b.VirtualFileSystem({"/order": vfs.MemoryVolume({"count": "7"})})
    async with box.spawn(vfs=order, mounts=extra) as s:
        extra.clear()
        assert s.inspect()["mounts"] == ["/catalog", "/order", "/workspace"]
        assert await s.vfs.read_file("/catalog/rate") == "6"
        assert await s.vfs.read_file("/order/count") == "7"
        await s.vfs.write_file("/workspace/out", "42")
        assert await workspace.read("out") == b"42"
        assert s.instance_id is None
    async with box.spawn() as next_session:
        assert await next_session.vfs.listdir("/") == [
            vfs.VolumeEntry("catalog", "directory"),
        ]
        assert "/workspace" not in next_session.mounts
    await box.close()


async def test_mount_validation_is_shared_by_all_entry_points():
    box = b.Sandbox.create()
    src = vfs.MemoryVolume()
    for bad in (
        [],
        [("/input", src)],
        {"/input": object()},
        *(
            {k: src}
            for k in ("input", "/", "/etc", "/Upper", "/input/child", "/a\n", 1)
        ),
    ):
        with pytest.raises((TypeError, ValueError)):
            b.VirtualFileSystem(bad)
        with pytest.raises((TypeError, ValueError)):
            b.Sandbox.create(mounts=bad)
        with pytest.raises((TypeError, ValueError)):
            async with box.spawn(mounts=bad):
                pytest.fail("invalid mounts accepted")
    assert not box.list()
    await box.close()


async def test_defaults_are_snapshots():
    paths = ["/workspace/private"]
    commands = []
    box = b.Sandbox.create(
        permissions=b.SandboxPermissions(deny_write=paths), commands=commands
    )
    paths.clear()
    commands.append(None)
    try:
        async with box.spawn(mounts=work_mounts()) as session:
            with pytest.raises(PermissionError):
                await session.vfs.write_file("/workspace/private", "no")
    finally:
        await box.close()
    with pytest.raises(TypeError):
        b.Sandbox.create(permissions={"denyWrite": []})
