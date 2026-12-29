import asyncio
import subprocess
from pathlib import Path

import pytest
from best_memory import VolumeMemoryFileStore
from best_sandbox import (
    DirectoryVolume,
    DockerSandboxBackend,
    Sandbox,
    WorkspaceHistory,
)
from best_store import BestStore, DiskBlobs
from best_store.vfs import VersionedVolume
from best_vfs import CompositeVolume

pytestmark = pytest.mark.asyncio


async def test_disk_round_trip(tmp_path):
    s = await BestStore.open(tmp_path / "db", blobs=DiskBlobs(tmp_path / "blobs"))
    data = bytes(range(256)) * 1024
    base = await s.commit("main", await s.head(), {"a": data})
    try:
        await asyncio.to_thread(
            subprocess.run,
            [
                "node",
                "--input-type=module",
                "-e",
                """
        import {BestStore, DiskBlobs} from "best-store";
        import assert from "node:assert/strict";
        const [dir,base]=process.argv.slice(1);
        const s=await BestStore.open({path:dir+"/db",blobs:new DiskBlobs(dir+"/blobs")});
        assert.equal(await s.head(),base);
        assert.deepEqual(await s.read(base,"a",65534,4), Buffer.from([254,255,0,1]));
        await s.commit("main",base,{"目录/文件":"ok","a":"short"});
        await s.gc();
        await s.close();
        """,
                str(tmp_path),
                base,
            ],
            cwd=Path(__file__).parents[3],
            check=True,
            timeout=20,
        )
        assert await s.read(await s.head(), "目录/文件") == b"ok"
        assert await s.read(base, "a") == data
    finally:
        await s.close()


async def test_history_restore_and_immutable_bodies():
    s = await BestStore.open()
    start = await s.head()
    for name in ["history", "memory"]:
        await s.fork(name, start)
    vol = VersionedVolume(s, writable=True)
    box = Sandbox.create(mounts={"/work": vol})
    try:
        async with box.spawn() as session:
            await session.vfs.write_file("/work/file", "before")
            first = await s.head()
            history = WorkspaceHistory(VersionedVolume(s, "history", create_only=True))
            checkpoint = await history.capture(session, "/work")
            await session.vfs.write_file("/work/file", "after")
            fixed = VersionedVolume(s, version=first)
            assert await fixed.read("file") == b"before"
            with pytest.raises(PermissionError):
                await fixed.unlink("file")
            await history.restore(session, checkpoint, mount="/work", replace=True)
            assert await session.vfs.read_file("/work/file") == "before"
            bodies = VersionedVolume(s, "memory", create_only=True)
            files = VolumeMemoryFileStore(bodies)
            key, digest = await files.put_immutable("hidden")
            assert await files.put_immutable("hidden") == (key, digest)
            assert await files.read(key, digest) == "hidden"
            with pytest.raises(PermissionError):
                await bodies.unlink(key)
            with pytest.raises(FileNotFoundError):
                await vol.read(key)
            await vol.mkdir("empty")
            await vol.rename("file", "empty/name")
            with pytest.raises(OSError):
                await vol.rmdir("empty")
            with pytest.raises(FileExistsError):
                await vol.unlink_if_version("empty/name", "stale")
            await vol.unlink("empty/name")
            await vol.rmdir("empty")
    finally:
        await box.close()
        await s.close()


async def test_bind_cannot_expose_store(tmp_path):
    for external in [False, True]:
        store = (
            await BestStore.open(blobs=DiskBlobs(tmp_path / "blocks"))
            if external
            else await BestStore.open(tmp_path / "local.db")
        )
        box = Sandbox.create(
            backend=DockerSandboxBackend("unused"),
            mounts={
                "/raw": DirectoryVolume(tmp_path, mode="bind"),
                "/version": CompositeVolume({"nested": VersionedVolume(store)}),
            },
        )
        try:
            with pytest.raises(ValueError, match="Overlapping"):
                async with box.spawn():
                    pytest.fail("A bind exposed the version store")
        finally:
            await box.close()
            await store.close()
