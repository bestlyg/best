import asyncio
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import best_sandbox as b
import best_vfs as vfs
import pytest
from best_sandbox._budget import Budget, VolumeLimitError
from volume_fixtures import work_mounts

pytestmark = pytest.mark.asyncio


async def test_http_ranges_coalesce_validate_and_pin():
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_HEAD(self):
            self.send_response(200)
            self.send_header("Content-Length", str(1 << 30))
            self.send_header("ETag", '"a"')
            self.end_headers()

        def do_GET(self):
            if self.path == "/whole":
                self.send_response(200)
                self.send_header("ETag", '"a"')
                self.end_headers()
                return
            start, end = map(int, self.headers["Range"][6:].split("-"))
            requests.append((start, end, self.headers["If-Match"]))
            self.send_response(206)
            self.send_header(
                "Content-Range",
                f"bytes {start}-{end}/{(1 << 30) + (self.path == '/invalid')}",
            )
            self.send_header("ETag", '"b"' if self.path == "/changed" else '"a"')
            self.end_headers()
            try:
                self.wfile.write(b"x" * (end - start + 1))
            except OSError:
                pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            volume = vfs.HttpVolume(
                {
                    p: f"http://127.0.0.1:{server.server_port}/{p}"
                    for p in ("a", "invalid", "changed", "whole", "z/nested", "z0")
                }
            )
            assert (await volume.stat("a")).size == 1 << 30 and not requests
            chunks = await asyncio.gather(
                *(volume.read_range("a", i, 4096) for i in range(8))
            )
            assert chunks == [b"x" * 4096] * 8
            assert await volume.read_range("a", 5000, 1) == b"x"
            assert requests == [(0, 262143, '"a"')]
            assert [e.name for e in await volume.listdir("")] == [
                "a",
                "changed",
                "invalid",
                "whole",
                "z",
                "z0",
            ]
            assert (await volume.listdir("z")) == [vfs.VolumeEntry("nested", "file")]
            budget = Budget(
                b.ResourceLimits(
                    io_chunk_bytes=1024, execution_cache_bytes=1800, cache_ttl_ms=10000
                )
            )
            try:
                view = volume._view(budget)
                for offset in [0, 1, 1024, 0]:
                    assert await view.read_range("a", offset, 1) == b"x"
                    assert budget.bytes <= 1800
                assert requests[1:] == [
                    (0, 1023, '"a"'),
                    (1024, 2047, '"a"'),
                    (0, 1023, '"a"'),
                ]
                with pytest.raises(VolumeLimitError, match="Range support"):
                    await view.read_range("whole", 0, 1)
            finally:
                budget.close()
            for p in ["invalid", "changed"]:
                with pytest.raises(ValueError):
                    await volume.read_range(p, 0, 1)
        finally:
            server.shutdown()


async def test_update_resource_after_script():
    box = b.Sandbox.create(mounts={"/fixed": vfs.MemoryVolume()})
    async with box.spawn(mounts=work_mounts()) as s:
        for path in ["/fixed", "/workspace", "/tmp", "/x/y"]:
            with pytest.raises(ValueError):
                await s.set_resource(path, vfs.MemoryVolume())
        with pytest.raises(PermissionError):
            await s.set_resource(
                "/skills",
                vfs.MemoryVolume(capabilities=vfs.VolumeCapabilities.read_write()),
            )
        await s.set_resource("/skills", vfs.MemoryVolume({"x": "old"}))
        a = asyncio.create_task(s.bash("cat skills/x"))
        await asyncio.sleep(0.05)
        await s.set_resource("/skills", vfs.MemoryVolume({"x": "new"}))
        assert (await a).stdout == "old"
        assert (await s.bash("cat skills/x")).stdout == "new"
        await s.set_resource("/skills", None)
        assert (await s.bash("test ! -e skills/x")).exit_code == 0
        with pytest.raises(PermissionError):
            await s.vfs.download("/skills/x")
    await box.close()


async def test_revoked_http_range_cannot_be_served_from_cache():
    import urllib.error

    allowed = True

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_HEAD(self):
            if not allowed:
                self.send_error(403)
                return
            self.send_response(200)
            self.send_header("ETag", '"pinned"')
            self.send_header("Content-Length", "4")
            self.end_headers()

        def do_GET(self):
            self.send_response(206)
            self.send_header("ETag", '"pinned"')
            self.send_header("Content-Range", "bytes 0-3/4")
            self.end_headers()
            self.wfile.write(b"data")

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            volume = vfs.HttpVolume(
                {"item": f"http://127.0.0.1:{server.server_port}/item"}
            )
            assert await volume.read_range("item", 0, 4) == b"data"
            allowed = False
            with pytest.raises(urllib.error.HTTPError) as revoked:
                await volume.read_range("item", 0, 4)
            assert revoked.value.code == 403
            revoked.value.close()
        finally:
            server.shutdown()


async def test_io_waiters_cancel_close_and_release():
    from types import SimpleNamespace

    shared = Budget(SimpleNamespace(io_concurrency=1))
    other = Budget(SimpleNamespace(io_concurrency=1))

    async def reserve(budget):
        async with budget.io(1):
            return 1

    try:
        async with shared.io(1):
            pending = asyncio.create_task(reserve(other))
            cancelled = asyncio.create_task(reserve(shared))
            ready = asyncio.create_task(reserve(shared))
            await asyncio.sleep(0)
            assert not pending.done() and not ready.done()
            cancelled.cancel()
            with pytest.raises(asyncio.CancelledError):
                await cancelled
            other.close()
            with pytest.raises(VolumeLimitError):
                await asyncio.wait_for(pending, 1)
        assert await asyncio.wait_for(ready, 1) == 1
    finally:
        other.close()
        shared.close()
