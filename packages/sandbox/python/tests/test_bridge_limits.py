import asyncio
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import best_sandbox as b
import best_vfs as vfs
import pytest
from best_sandbox._budget import Budget
from best_sandbox._metadata import DirectoryCache
from best_sandbox._staging import StagedFiles

pytestmark = pytest.mark.asyncio


async def test_rename_has_one_winner():
    volume = vfs.MemoryVolume({"a": "ok"}, capabilities=vfs.VolumeCapabilities.read_write())
    fs = b.VirtualFileSystem({"/data": volume})
    results = await asyncio.gather(
        *(fs.rename("/data/a", "/data/" + n) for n in ("b", "c")),
        return_exceptions=True,
    )
    assert results.count(None) == 1
    assert len(await fs.listdir("/data")) == 1


async def test_slow_page_keeps_cursor_and_bounds_parallelism():
    class Slow(vfs.Volume):
        active = peak = 0

        async def listdir(self, path):
            return [vfs.VolumeEntry(str(i), "file") for i in range(5)]

        async def stat(self, path):
            self.active += 1
            self.peak = max(self.active, self.peak)
            await asyncio.sleep(0.045)
            self.active -= 1
            return vfs.VolumeFileStat(size=int(path))

        async def read(self, *args, **kwargs):
            pytest.fail("unexpected read")

    v = Slow()
    budget = Budget(
        b.ResourceLimits(cache_ttl_ms=60, directory_page_entries=4, io_concurrency=2)
    )
    cache = DirectoryCache(b.VirtualFileSystem({"/data": v}), budget)
    try:
        async with budget.io(budget.directory_bytes):
            page = await cache.page("/data", 0, True)
            assert [e["size"] for e in page["entries"]] == list(range(4))
            assert (await cache.page("/data", page["next"], True))["next"] is None
            assert v.peak == 2
    finally:
        budget.close()


async def test_sync_input_checked_before_read():
    class Count(vfs.MemoryVolume):
        reads = 0

        async def read(self, *args, **kwargs):
            self.reads += 1
            return await super().read(*args, **kwargs)

    v = Count({"x": "1234"})
    fs = b.VirtualFileSystem({"/a": v, "/b": v})
    staged = StagedFiles(fs, b.ResourceLimits(sync_input_bytes=7), False, False)
    with pytest.raises(ValueError, match="limit"):
        await staged.prepare(
            {key: {"mode": "sync", "writable": False} for key in ("a", "b")}
        )
    assert v.reads == 1


@pytest.mark.parametrize("head", [True, False])
async def test_http_fallback_once_per_call(head):
    body = b"abcdef" * 100000
    gets = []

    class Server(BaseHTTPRequestHandler):
        def do_HEAD(self):
            self.send_response(200 if head else 405)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()

        def do_GET(self):
            gets.append(self.path)
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    with ThreadingHTTPServer(("127.0.0.1", 0), Server) as origin:
        thread = Thread(target=origin.serve_forever, args=(0.01,), daemon=True)
        thread.start()
        vol = vfs.HttpVolume({"x": f"http://127.0.0.1:{origin.server_port}/x"})
        try:
            for _ in range(2):
                assert await vol.read_range("x", 111, 550000) == body[111:550111]
            assert len(gets) == 2
        finally:
            await vol.aclose()
            origin.shutdown()
            thread.join()
