import asyncio
import io
import json
import zipfile
from pathlib import Path

import best_vfs as b
import pytest

pytestmark = pytest.mark.asyncio
RW = b.VolumeCapabilities.read_write()
SAMPLE = json.loads(
    (Path(__file__).parents[2] / "contracts/union.json").read_text(encoding="utf8")
)


def layers():
    return {k: b.MemoryVolume(v, capabilities=RW) for k, v in SAMPLE["sources"].items()}


async def test_explicit_mounts_and_permissions():
    v = b.MemoryVolume(
        {"a": "yes", "hidden/file": "secret", "hidden2": "ok"}, capabilities=RW
    )
    deny = ["/tmp/hidden"]
    fs = b.VirtualFileSystem(
        permissions=b.VfsPermissions(deny_read=deny, deny_write=["/tmp/a"])
    )
    deny.clear()
    assert await fs.listdir("/") == []
    fs.mount("/tmp", v)
    assert [e.name for e in await fs.listdir("/tmp")] == ["a", "hidden2"]
    with pytest.raises(ValueError):
        fs.mount("/tmp", v)
    for p in ("bad", "/", "/a/b", "/.."):
        with pytest.raises(ValueError):
            fs.mount(p, v)
    with pytest.raises(PermissionError):
        await fs.write_file("/tmp/a", "x")
    with pytest.raises(PermissionError):
        await fs.read_file("/tmp/hidden/file")
    with pytest.raises(PermissionError):
        await fs.rename("/tmp/hidden2", "/tmp/hidden/file")
    assert await fs.read_file("/tmp/a") == "yes"
    fs.unmount("/tmp")
    with pytest.raises(PermissionError):
        await fs.stat("/tmp")
    assert await v.read("a") == b"yes"


@pytest.mark.parametrize("case", SAMPLE["priority"])
async def test_union_contract(case):
    vol = b.UnionVolume(layers(), conflict=case["policy"])
    fs = b.VirtualFileSystem(
        {"/data": vol}, permissions=b.VfsPermissions(deny_read=["/data/root"])
    )
    assert sorted(await fs.find("/")) == SAMPLE["visible"]
    assert [e.name for e in await fs.listdir("/data/docs/api")] == ["a.md", "b.md"]
    assert await fs.read_file("/data/docs/common.md") == case["value"]
    assert list(await vol.origins("docs/common.md")) == case["origins"]
    assert await fs.read_range("/data/docs/api/b.md", 0, 3) == "世".encode()
    assert (await fs.stat("/data/docs/api")).is_dir
    for p in SAMPLE["forbidden"]:
        with pytest.raises(PermissionError):
            await fs.download(p)
    for p in SAMPLE["invalid"]:
        with pytest.raises(ValueError):
            await fs.read_file(p)
    with pytest.raises(PermissionError):
        await fs.write_file("/data/file", "x")
    with pytest.raises(ValueError):
        await fs.find("/", limit=1)


async def test_conflict_priority_and_scan_bound():
    merged = b.UnionVolume(layers())
    with pytest.raises(FileExistsError):
        await merged.listdir("docs")
    with pytest.raises(FileExistsError):
        await merged.read("docs/common.md")
    assert await merged.read("docs/api/a.md") == b"hello"
    mix = b.UnionVolume(
        {"a": b.MemoryVolume({"p/q": "a"}), "b": b.MemoryVolume({"p": "b"})},
        conflict="first",
    )
    with pytest.raises(FileExistsError):
        await mix.read("p/q")
    with pytest.raises(ValueError):
        await b.UnionVolume(layers(), max_entries=1).listdir("")
    with pytest.raises(PermissionError):
        b.UnionVolume({"x": b.MemoryVolume()}, write_target="x")
    with pytest.raises(ValueError):
        b.UnionVolume(layers(), write_target="absent")


async def test_explicit_target_version_and_shadowing():
    src = layers()
    fs = b.VirtualFileSystem(
        {"/docs": b.UnionVolume(src, write_target="local", conflict="last")}
    )
    await fs.mkdir("/docs/new")
    token = await fs.write_file("/docs/new/file", "v1", exclusive=True)
    assert await src["local"].read("new/file") == b"v1"
    path = "/docs/new/file"
    assert (await fs.stat(path)).version == token
    results = await asyncio.gather(
        *(fs.commit(path, data, version=token) for data in (b"a", b"b")),
        return_exceptions=True,
    )
    assert sum(isinstance(x, FileExistsError) for x in results) == 1
    with pytest.raises(PermissionError):
        await fs.write_file("/docs/root", "changed")
    with pytest.raises(PermissionError):
        await fs.remove("/docs/docs/common.md")
    with pytest.raises(FileExistsError):
        await fs.write_file("/docs/root", "changed", exclusive=True)
    await fs.remove(path)
    await fs.remove("/docs/new", directory=True)
    assert await src["base"].read("root") == b"zero"


async def test_cache_is_bounded_private_and_cannot_serve_partial_lists():
    base = b.MemoryVolume({"a": "a", "b": "b"}, capabilities=RW)
    cache = b.CachedVolume(base, max_bytes=150)
    assert await cache.read("a") == b"a"
    await base.commit("a", b"z", version=(await base.stat("a")).version)
    assert await cache.read("a") == b"a"
    with pytest.raises(ValueError):
        await cache.read("a", max_bytes=0)
    assert await cache.read("b") == b"b"
    assert await cache.read("a") == b"z"
    assert 0 < cache.cached_bytes <= 150
    cache.invalidate()
    assert cache.cached_bytes == 0
    cache = b.CachedVolume(base, ttl_ms=5)
    iterator = cache.iterdir("")
    await anext(iterator)
    await iterator.aclose()
    assert len(await cache.listdir("")) == 2
    await base.unlink("b")
    await asyncio.sleep(0.02)
    assert len(await cache.listdir("")) == 1


async def test_directory_snapshot_and_restore(tmp_path):
    fs = b.VirtualFileSystem(
        {
            "/local": b.DirectoryVolume(tmp_path, capabilities=RW),
            "/out": b.MemoryVolume(capabilities=RW),
        },
        permissions=b.VfsPermissions(deny_read=["/local/private"]),
    )
    (tmp_path / "private").write_text("hidden")
    await fs.mkdir("/local/f")
    await fs.write_file("/local/f/文", "hello")
    await fs.rename("/local/f/文", "/local/f/file")
    archive = await fs.snapshot("/local")
    await fs.restore(archive, mount="/out")
    assert await fs.read_file("/out/f/file") == "hello"
    with pytest.raises(FileExistsError):
        await fs.restore(archive, mount="/out")
    assert sorted(await fs.find("/out")) == ["/out/f/file"]
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as z:
        z.writestr("ok", "a")
        z.writestr("../escape", "b")
    with pytest.raises(ValueError):
        await fs.restore(stream.getvalue(), mount="/out", replace=True)
    assert await fs.read_file("/out/f/file") == "hello"


async def test_nested_fallback_and_paging():
    class Source(b.Volume):
        async def listdir(self, path):
            raise AssertionError("Must use streaming")

        async def iterdir(self, path):
            for n in range(100000):
                yield b.VolumeEntry(str(n), "file")

        async def read(self, path, *, max_bytes):
            assert max_bytes == 8 << 20
            return b"abcdef"

    fs = b.VirtualFileSystem({"/z": b.CompositeVolume({"a": Source()})})
    with pytest.raises(ValueError):
        await fs.listdir("/z/a", limit=4)
    assert await fs.read_range("/z/a/1", 1, 2) == b"bc"


async def test_fsspec_memory():
    import fsspec

    src = fsspec.filesystem("memory")
    src.pipe_file("/bucket/path", b"0123")
    fs = b.VirtualFileSystem({"/bucket": b.FsspecVolume(src, "/bucket")})
    assert await fs.read_range("/bucket/path", 1, 2) == b"12"


async def test_stream_globs_metadata_and_direct_capabilities(tmp_path):
    base = b.MemoryVolume(
        {"folder/📄.md": "00123", "one.md": "1", "folder/sub/two.md": "2", "other": "3"}
    )
    with pytest.raises(PermissionError):
        await base.commit("created", b"data", version=None)
    vol = b.CompositeVolume(
        {"tree": base, "files": b.ManifestVolume({"d/n": (base, "one.md")})}
    )
    fs = b.VirtualFileSystem(
        {"/a": vol, "/b": b.DirectoryVolume(tmp_path, capabilities=RW)}
    )
    for path in ["/a/tree", "/a/tree/folder", "/a/files/d"]:
        assert (await fs.stat(path)).is_dir
    assert await fs.find("/a/tree", "*.md") == ["/a/tree/one.md"]
    assert await fs.find("/a/tree", "**/?.md") == ["/a/tree/folder/📄.md"]
    assert len(await fs.find("/a/tree", "**/*.md")) == 3
    assert [x async for x in fs.iter_bytes("/a/tree/folder/📄.md", chunk_bytes=2)] == [
        b"00",
        b"12",
        b"3",
    ]
    token = await fs.write_file("/b/a", "old")
    assert (await fs.stat("/b/a")).version == token
    await fs.commit("/b/a", b"new", version=token)
    with pytest.raises(FileExistsError):
        await fs.commit("/b/a", b"stale", version=token)


async def test_reject_symlinks_and_denied_restore(tmp_path):
    source = b.VirtualFileSystem({"/a": b.MemoryVolume({"ok": "yes", "z": "no"})})
    target = b.VirtualFileSystem(
        {"/b": b.DirectoryVolume(tmp_path, capabilities=RW)},
        permissions=b.VfsPermissions(deny_write=["/b/z"]),
    )
    with pytest.raises(PermissionError):
        await target.restore(await source.snapshot("/a"), mount="/b")
    assert not list(tmp_path.iterdir())
    (tmp_path / "file").write_text("source")
    (tmp_path / "link").symlink_to(tmp_path / "file")
    with pytest.raises(PermissionError):
        await target.read_file("/b/link")
    with pytest.raises(PermissionError):
        await target.write_file("/b/link", "changed")
    assert (tmp_path / "file").read_text() == "source"


async def test_failed_write_and_failed_verification_stop_retries():
    class UncertainVolume(b.MemoryVolume):
        attempts = 0

        async def commit(self, path, content, *, version):
            self.attempts += 1
            raise TimeoutError("lost response")

        async def stat(self, path):
            raise ConnectionError("cannot verify")

    volume = UncertainVolume(capabilities=RW)
    fs = b.VirtualFileSystem({"/work": volume})
    checkpoint = {}
    for _ in range(2):
        with pytest.raises(RuntimeError, match="Commit outcome unknown: /work/a"):
            await fs._apply_diff(
                {"work": {"a": "eA=="}}, {"work": ({}, {})}, checkpoint=checkpoint
            )
    assert volume.attempts == 1
    assert checkpoint["/work/a"] == ("unknown", None)
