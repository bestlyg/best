import asyncio
import base64
import os

import best_sandbox as b
import best_vfs as vfs
import pytest
from best_sandbox._budget import Budget, VolumeLimitError
from best_sandbox._metadata import DirectoryCache

pytestmark = pytest.mark.asyncio


def live(mounts, limits, check, **options):
    backend = b.LinuxSandboxBackend(volume_mode="fuse")

    class Handle:
        async def run(self, cfg, dispatch):
            async def call(method, path, **kwargs):
                return await dispatch(
                    {"op": "volume", "method": method, "path": path, **kwargs}
                )

            await check(cfg, call)
            return {"exitCode": 0, "stdout": "", "stderr": "", "trees": {}}

        async def close(self):
            pass

    async def open_handle(scope):
        return Handle()

    backend.open = open_handle
    return b.Sandbox.create(
        backend=backend, mounts=mounts, limits=b.ResourceLimits(**limits), **options
    )


async def execute(box):
    try:
        async with box.spawn() as session:
            await session.bash("true")
    finally:
        await box.close()


async def test_config_roundtrip(tmp_path):
    config = tmp_path / "sandbox.toml"
    config.write_text(
        "[sandbox.limits]\ndirectory_page_entries=3\ndirectory_prefetch_entries=11\nio_chunk_bytes=1024\nmount_cache_bytes=777\n"
    )
    cfg = b.SandboxConfig.from_file(config)
    with pytest.raises(ValueError, match="already configured"):
        cfg.create(limits=b.ResourceLimits())
    box = cfg.create()
    async with box.spawn() as session:
        assert session.scope.limits._frame() == {
            "directoryPageEntries": 3,
            "directoryPrefetchEntries": 11,
            "ioChunkBytes": 1024,
            "mountCacheBytes": 777,
        }
    await box.close()
    for value in [0, 129, True]:
        with pytest.raises(ValueError):
            b.ResourceLimits(io_concurrency=value)
    config.write_text("[sandbox.limits]\ncache_ttl_ms=0\n")
    with pytest.raises(ValueError):
        b.SandboxConfig.from_file(config)


async def test_lru_ttl_pins_and_concurrent_reservations():
    a = Budget(
        b.ResourceLimits(
            process_cache_bytes=200, execution_cache_bytes=120, io_concurrency=3
        )
    )
    c = Budget(
        b.ResourceLimits(
            process_cache_bytes=150, io_inflight_bytes=100, io_concurrency=2
        )
    )
    try:
        assert a.put("one", 1, 60) and a.put("two", 2, 60)
        assert a.get("one") == 1
        assert c.put("other", 3, 60)
        assert a.get("two") is None and a.bytes + c.bytes == 120
        assert a.put("big", 4, 110) and a.get("one") is None and c.bytes == 0
        assert not a.put("huge", 5, 121)
        assert c.put("ttl", 6, 10, ttl=0.001)
        await asyncio.sleep(0.012)
        assert c.get("ttl") is None
        for amount, expected in [(40, 2), (60, 1)]:
            running = peak = 0

            async def work(scope, amount=amount):
                nonlocal running, peak
                async with scope.io(amount):
                    running += 1
                    peak = max(peak, running)
                    await asyncio.sleep(0.01)
                    running -= 1

            await asyncio.gather(*(work(s) for s in [a, c] * 3))
            assert peak == expected
        assert a.put("pin", 7, 100, pin=True)
        with pytest.raises(VolumeLimitError, match="version"):
            c.put("pin", 8, 100, pin=True)
        assert a.get("pin") == 7
    finally:
        a.close()
        c.close()
    assert a.bytes == c.bytes == 0


async def test_authorized_pages_stat_and_no_cross_session_reuse():
    class Catalog(vfs.Volume):
        scans = 0

        async def listdir(self, path):
            raise AssertionError("requires iterating")

        async def iterdir(self, path):
            self.scans += 1
            yield vfs.VolumeEntry("secret", "file", 17)
            yield vfs.VolumeEntry("sub", "directory")
            for i in range(2048):
                yield vfs.VolumeEntry(str(i), "file", i, "host-only")

        async def read(self, path, *, max_bytes):
            raise AssertionError("unexpected content read")

    catalog = Catalog()

    async def check(cfg, call):
        assert cfg["protocol"] == 10 and cfg["limits"]["directoryPageEntries"] == 31
        result = []
        offset = 0
        while True:
            page = await call("list", "/assets/", offset=offset)
            assert len(page["entries"]) <= 31
            result += page["entries"]
            offset = page["next"]
            if offset is None:
                break
            assert offset == len(result)
        assert result == [{"name": "sub", "type": "directory"}] + [
            {"name": str(i), "type": "file", "size": i} for i in range(2048)
        ]
        assert await call("stat", "/assets/0") == {"size": 0}
        with pytest.raises(FileNotFoundError):
            await call("stat", "/assets/secret")

    box = live(
        {"/assets": catalog},
        {"directory_page_entries": 31, "volume_entries": 2050},
        check,
        permissions=b.SandboxPermissions(deny_read=("/assets/secret",)),
    )
    async with box.spawn() as session:
        await session.bash("true")
        await session.bash("true")
    await box.close()
    assert catalog.scans == 2


async def test_mutation_and_alias_invalidation():
    vol = vfs.MemoryVolume({"x": "a"}, capabilities=vfs.VolumeCapabilities.read_write())
    budget = Budget(b.ResourceLimits())
    fs = b.VirtualFileSystem()
    fs.mount("/a", vol)
    fs.mount("/b", vol)
    cache = DirectoryCache(fs, budget)
    try:
        assert (await cache.get("/a"))[1]["x"].size == 1
        await fs.write_file("/b/x", "abc")
        assert (await cache.get("/a"))[1]["x"].size == 3
        await fs.rename("/b/x", "/b/y")
        assert set((await cache.get("/a"))[1]) == {"y"}
        await fs.remove("/b/y")
        assert not (await cache.get("/a"))[1]
    finally:
        budget.close()


@pytest.mark.parametrize(
    "limits,message",
    [
        ({"volume_entries": 1}, "entry limit"),
        ({"volume_operations": 1}, "operation limit"),
        ({"io_inflight_bytes": 128}, "in-flight"),
        ({"directory_page_entries": 1, "execution_cache_bytes": 64}, "pagination"),
        ({"io_chunk_bytes": 1}, "chunk limit"),
        ({"volume_fallback_bytes": 2}, "fallback"),
    ],
)
async def test_limits_latched_even_if_guest_ignores_error(limits, message):
    class Slow(vfs.Volume):
        async def listdir(self, path):
            return [vfs.VolumeEntry("x", "file", 4), vfs.VolumeEntry("y", "directory")]

        async def read(self, path, *, max_bytes):
            raise AssertionError("known oversize must fail before reading")

    async def check(cfg, call):
        try:
            await call("list", "/data")
            await call("read", "/data/x", offset=0, length=2)
        except VolumeLimitError:
            pass

    with pytest.raises(VolumeLimitError, match=message):
        await execute(live({"/data": Slow()}, limits, check))


async def test_multi_session_multi_mount_chunk_admission():
    class Large(vfs.Volume):
        busy = peak = 0

        async def listdir(self, path):
            return [vfs.VolumeEntry("x", "file", 1 << 35)]

        async def read(self, path, *, max_bytes):
            raise AssertionError("no whole file")

        async def read_range(self, path, offset, length):
            assert offset == 1 << 34 and length == 1024
            self.busy += 1
            self.peak = max(self.peak, self.busy)
            await asyncio.sleep(0.01)
            self.busy -= 1
            return bytes(length)

    large = Large()

    async def check(cfg, call):
        data = await asyncio.gather(
            *(
                call("read", path, offset=1 << 34, length=1024)
                for path in ["/a/x", "/b/x"]
            )
        )
        assert all(base64.b64decode(x) == bytes(1024) for x in data)

    await asyncio.gather(
        *(
            execute(
                live(
                    {"/a": large, "/b": large},
                    {
                        "io_chunk_bytes": 1024,
                        "io_inflight_bytes": 2048,
                        "io_concurrency": 4,
                    },
                    check,
                )
            )
            for _ in range(3)
        )
    )
    assert large.peak == 2


@pytest.mark.skipif(not os.getenv("BEST_TEST_FUSE"), reason="requires live FUSE")
async def test_real_glob_and_find():
    class Catalog(vfs.MemoryVolume):
        scans = 0

        async def listdir(self, path):
            self.scans += 1
            return await super().listdir(path)

        async def read(self, *args, **kwargs):
            raise AssertionError("unexpected file read")

    dirs = {f"d{i}/sub{j}" for i in range(3) for j in range(4)}
    files = {f"d{i}/f{j}" for i in range(3) for j in range(2)}
    vol = Catalog({p + "/x": "ok" for p in dirs} | {p: "ok" for p in files})
    box = b.Sandbox.create(
        backend=b.local_backend(volume_mode="fuse"),
        mounts={"/assets": vol},
        limits=b.ResourceLimits(directory_page_entries=2),
    )
    try:
        async with box.spawn() as s:
            for cmd, expected in [
                ("ls -d */*/", {p + "/" for p in dirs}),
                (
                    "find . -maxdepth 2",
                    {"."}
                    | {f"./d{i}" for i in range(3)}
                    | {"./" + p for p in dirs | files},
                ),
            ]:
                vol.scans = 0
                r = await s.bash("cd assets && " + cmd, timeout=15)
                assert r.exit_code == 0 and set(r.stdout.splitlines()) == expected
                assert vol.scans == 4
    finally:
        await box.close()


@pytest.mark.skipif(not os.getenv("BEST_TEST_FUSE"), reason="requires live FUSE")
async def test_live_read_respects_smaller_inflight_budget():
    box = b.Sandbox.create(
        backend=b.local_backend(volume_mode="fuse"),
        mounts={"/assets": vfs.MemoryVolume({"x": "z" * 65537})},
        limits=b.ResourceLimits(io_chunk_bytes=65536, io_inflight_bytes=4096),
    )
    try:
        async with box.spawn() as session:
            result = await session.bash("wc -c < assets/x")
            assert result.exit_code == 0 and result.stdout.strip() == "65537", result
    finally:
        await box.close()


@pytest.mark.skipif(not os.getenv("BEST_TEST_FUSE"), reason="requires live FUSE")
async def test_large_directory_and_file_across_kernel_buffers():
    import hashlib

    blob = bytes(range(256)) * 40960
    files = {f"a{i:05}.txt": "ok" for i in range(4096)}
    vol = vfs.MemoryVolume(files | {"blob": blob})
    box = b.Sandbox.create(
        backend=b.local_backend(volume_mode="fuse"),
        mounts={"/assets": vol},
        limits=b.ResourceLimits(
            directory_page_entries=64,
            io_chunk_bytes=65536,
            volume_fallback_bytes=1024,
            cache_ttl_ms=10000,
        ),
    )
    try:
        async with box.spawn() as session:
            result = await session.python(
                """
import hashlib
import os

names = os.listdir("assets")
assert len(names) == 4097
assert set(names) == {f"a{i:05}.txt" for i in range(4096)} | {"blob"}
with open("assets/blob", "rb") as f:
    print(hashlib.file_digest(f, "sha256").hexdigest())
""",
                timeout=40,
            )
            assert result.exit_code == 0, result.stderr
            assert result.stdout.strip() == hashlib.sha256(blob).hexdigest()
    finally:
        await box.close()


async def test_unknown_size_enrichment_does_not_read_contents():
    class Catalog(vfs.Volume):
        stats = 0

        async def listdir(self, path):
            return [vfs.VolumeEntry("x", "file")]

        async def stat(self, path):
            self.stats += 1
            return vfs.VolumeFileStat(size=0, version="private")

        async def read(self, path, *, max_bytes):
            raise AssertionError("unexpected download")

    catalog = Catalog()

    async def check(cfg, call):
        page = await call("list", "/data")
        assert page["entries"] == [{"name": "x", "type": "file"}]
        assert catalog.stats == 0
        page = await call("list", "/data", details=True)
        assert page["entries"] == [{"name": "x", "type": "file", "size": 0}]
        assert await call("stat", "/data/x") == {"size": 0}
        assert catalog.stats == 1

    await execute(live({"/data": catalog}, {}, check))


async def test_first_page_rewind_and_nested_fallback():
    class Counter(vfs.Volume):
        calls = 0

        async def listdir(self, path):
            raise AssertionError("must stream")

        async def iterdir(self, path):
            for i in range(10000):
                self.calls += 1
                yield vfs.VolumeEntry(str(i), "file", 4)

        async def read(self, path, *, max_bytes):
            assert max_bytes == 4
            return b"data"

    source = Counter()
    mount = vfs.CompositeVolume({"docs": vfs.SubVolume(source, "root")})

    async def check(cfg, call):
        path = "/assets/docs"
        first = await call("list", path)
        assert first["next"] == 32 and source.calls == 32
        assert await call("stat", path + "/2") == {"size": 4}
        assert await call("list", path) == first and source.calls == 32
        assert (await call("list", path, offset=10))[
            "next"
        ] == 42 and source.calls == 42
        assert (
            base64.b64decode(await call("read", path + "/1", offset=1, length=2))
            == b"at"
        )

    await execute(
        live(
            {"/assets": mount},
            {"directory_page_entries": 32, "volume_fallback_bytes": 4},
            check,
        )
    )


async def test_concurrent_details_and_next_page_reuse_cursor():
    class Slow(vfs.Volume):
        async def iterdir(self, path):
            for i in range(8):
                await asyncio.sleep(0)
                yield vfs.VolumeEntry(str(i), "file")

        async def listdir(self, path):
            raise AssertionError("unexpected eager list")

        async def read(self, path, *, max_bytes):
            raise AssertionError("unexpected eager read")

        async def stat(self, path):
            await asyncio.sleep(0)
            return vfs.VolumeFileStat(size=0)

    budget = Budget(b.ResourceLimits(directory_page_entries=4))
    fs = b.VirtualFileSystem()
    fs.mount("/data", Slow())
    cache = DirectoryCache(fs, budget)
    try:
        await cache.page("/data", 0, False)
        detail, second = await asyncio.gather(
            cache.page("/data", 0, True), cache.page("/data", 4, False)
        )
        assert detail["entries"][0]["size"] == 0
        assert second["entries"][0]["name"] == "4"
        assert await cache.page("/data", 8, False) == {"entries": [], "next": None}
        cache.clear()
        with pytest.raises(VolumeLimitError, match="expired"):
            await cache.page("/data", 4, False)
    finally:
        budget.close()


async def test_mount_transport_follows_volume_contract_independent_of_name():
    class Staged(vfs.Volume):
        sync_only = True

        async def listdir(self, path):
            return []

        async def read(self, path, *, max_bytes):
            raise FileNotFoundError(path)

    class LiveMemory(vfs.MemoryVolume):
        sync_only = False

    async def check(cfg, call):
        assert cfg["mounts"]["workspace"]["mode"] == "fuse"
        assert cfg["mounts"]["reports"]["mode"] == "sync"

    mounts = {
        "/workspace": LiveMemory(capabilities=vfs.VolumeCapabilities.read_write()),
        "/reports": Staged(),
    }
    await execute(live(mounts, {}, check))
