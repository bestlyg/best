import asyncio
import sys

import best_sandbox as b
import best_vfs as vfs
import pytest
from volume_fixtures import work_mounts

pytestmark = pytest.mark.asyncio


@pytest.mark.skipif(sys.platform == "win32", reason="requires Unix guest")
async def test_interactive_binary_channel():
    box = b.Sandbox.create(backend=b.local_backend(volume_mode="sync"))
    try:
        async with box.spawn(mounts=work_mounts()) as s:
            async with asyncio.timeout(20):
                p = await s.start_process(
                    ["bash", "-c", "cat; printf done > result"], cwd="/workspace"
                )
                data = b"\xff" * 175000
                await p.write(data)
                await p.write(data)
                p.end()
                out = bytearray()
                while chunk := await p.read():
                    out.extend(chunk)
                assert (await p.wait()).exit_code == 0
                assert out == data * 2
                assert await s.vfs.read_file("/workspace/result") == "done"
    finally:
        await box.close()


async def test_search_hints_budget_and_permissions():
    class Index(vfs.MemoryVolume):
        async def search_candidates(self, *args):
            yield "ok"
            yield "hidden"

    box = b.Sandbox.create(
        mounts={"/assets": Index({"ok": b"abc", "hidden": b"secret"})}
    )
    try:
        async with box.spawn(
            permissions=b.SandboxPermissions(deny_read=("/assets/hidden",))
        ) as s:
            assert await s.vfs.find("/assets") == ["/assets/ok"]
            assert (await s.vfs.stat("/assets/ok")).size == 3
            assert await s.vfs.read_range("/assets/ok", 1, 2) == b"bc"
            with pytest.raises(ValueError, match="budget"):
                await s.vfs.find("/assets", limit=1)
    finally:
        await box.close()


async def test_range_native_and_fallback_budget(tmp_path):
    (tmp_path / "file").write_bytes(b"abcdefgh")

    class Whole(vfs.MemoryVolume):
        async def read(self, path, *, max_bytes):
            assert max_bytes == 3
            return await super().read(path, max_bytes=max_bytes)

    box = b.Sandbox.create(
        mounts={
            "/src": b.DirectoryVolume(tmp_path),
            "/remote": Whole({"file": "abcdef"}),
        },
        limits=b.ResourceLimits(volume_fallback_bytes=3),
    )
    try:
        async with box.spawn() as s:
            assert await s.vfs.read_range("/src/file", 6, 5) == b"gh"
            with pytest.raises(ValueError, match="limit"):
                await s.vfs.read_range("/remote/file", 0, 1)
    finally:
        await box.close()


async def test_search_routes_nested_indexes_and_scans_only_unindexed_children():
    calls, closed = [], []

    class Index(vfs.MemoryVolume):
        async def search_candidates(self, path, glob, pattern, limit):
            calls.append((path, glob, pattern, limit))
            try:
                yield "ok.txt"
                yield "hidden"
            finally:
                closed.append(path)

        async def iterdir(self, path):
            raise AssertionError("indexed subtree must not be scanned")

    indexed = Index({"tenant/ok.txt": b"abc", "tenant/hidden": b"secret"})
    tree = vfs.CompositeVolume(
        {
            "db": vfs.SubVolume(indexed, "tenant"),
            "local": vfs.MemoryVolume({"a": b"text"}),
            "blocked": indexed,
        }
    )
    box = b.Sandbox.create(mounts={"/docs": tree})
    try:
        async with box.spawn(
            permissions=b.SandboxPermissions(
                deny_read=("/docs/db/hidden", "/docs/blocked")
            )
        ) as s:
            assert sorted(await s.vfs.search_candidates("/docs", "db/*.txt", "abc", 10)) == [
                "/docs/db/ok.txt",
                "/docs/local/a",
            ]
            assert len(calls) == 1 and calls[0][:3] == ("tenant", "**/*", "abc")
            assert 0 < calls[0][-1] <= 7
            assert await s.vfs.find("/docs/db", "*.txt", "abc") == ["/docs/db/ok.txt"]
            assert calls[-1] == ("tenant", "*.txt", "abc", 4096)
            with pytest.raises(ValueError, match="budget"):
                await s.vfs.find("/docs/db", limit=1)
            assert closed == ["tenant"] * 3
    finally:
        await box.close()
