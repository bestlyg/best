"""Exercise the public packages together without provisioning an execution backend."""

import pytest
import best_sandbox as sandbox
import best_vfs as vfs


@pytest.mark.asyncio
async def test_best_vfs_mounts_keep_permissions_and_ownership():
    assert sandbox.Volume is vfs.Volume
    assert sandbox.MemoryVolume is vfs.MemoryVolume
    source = vfs.MemoryVolume({"public": "ok", "secret": "hidden"})
    joined = vfs.UnionVolume({"base": source})
    output = vfs.MemoryVolume(capabilities=vfs.VolumeCapabilities.read_write())
    fs = vfs.VirtualFileSystem(
        {"/data": joined, "/out": output},
        permissions=vfs.VfsPermissions(
            deny_read=("/data/secret",), deny_write=("/out/locked",)
        ),
    )
    box = sandbox.Sandbox.create(vfs=fs)
    fs.unmount("/data")
    try:
        async with box.spawn() as session:
            assert await session.vfs.read_file("/data/public") == "ok"
            with pytest.raises(PermissionError):
                await session.vfs.read_file("/data/secret")
            with pytest.raises(PermissionError):
                await session.vfs.write_file("/out/locked", "blocked")
            with pytest.raises(RuntimeError):
                session.vfs.unmount("/out")
            await session.vfs.write_file("/out/result", "saved")
        assert await fs.read_file("/out/result") == "saved"
    finally:
        await box.close()
    with pytest.raises(ValueError):
        sandbox.Sandbox.create(vfs=vfs.VirtualFileSystem({"/tmp": source}))
