"""macOS WebDAV and the HTTP contract shared with Windows ProjFS."""

import asyncio
import http.client
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import best_sandbox as b
import best_vfs as vfs
import pytest
from pydantic import BaseModel, RootModel
from volume_fixtures import work_mounts

Text = RootModel[str]


class Mounted(BaseModel, extra="forbid"):
    path: str


mac = pytest.mark.skipif(sys.platform != "darwin", reason="Requires macOS mount_webdav")


def test_macos_volume_modes(monkeypatch):
    cfg = b.SandboxConfig.from_file(
        Path(__file__).resolve().parents[2] / "contracts/macos.toml"
    )
    assert cfg.create().backend.volume_mode == "webdav"
    assert b.MacOSSandboxBackend().volume_mode == "webdav"
    for mode in ("sync", "fuse", "webdav"):
        assert b.MacOSSandboxBackend(volume_mode=mode).volume_mode == mode
    for cls in (b.LinuxSandboxBackend, b.WSLBackend, b.WinFspBackend):
        with pytest.raises(ValueError):
            cls(volume_mode="webdav")
    monkeypatch.setattr(b.backends.sys, "platform", "darwin")
    assert b.local_backend().volume_mode == "webdav"
    assert (
        b.SandboxConfig({"backend": {"type": "local"}}).create().backend.volume_mode
        == "webdav"
    )


@pytest.mark.skipif(
    sys.platform != "darwin"
    and not (sys.platform == "win32" and os.getenv("BEST_TEST_PROJFS")),
    reason="Requires macOS WebDAV or enabled Windows ProjFS",
)
@pytest.mark.asyncio
async def test_http_read_on_demand_and_staged_writes(monkeypatch):
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    requests = []
    payload = b"01234567" * 100000

    class Origin(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_HEAD(self):
            requests.append(
                (self.command, self.path, self.headers.get("Authorization"))
            )
            self.send_response(200)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()

        def do_GET(self):
            self.do_HEAD()
            self.wfile.write(payload)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Origin)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    windows = sys.platform == "win32"
    box = b.Sandbox.create(
        backend=b.ProjFSBackend() if windows else b.MacOSSandboxBackend(),
        mounts={
            "/assets": vfs.HttpVolume(
                {
                    "nested/a & 字.txt": url + "/a",
                    "nested/ignored": url + "/b",
                    "nested/private": url + "/c",
                },
                headers={"Authorization": "Bearer demo"},
            ),
            "/output": vfs.MemoryVolume(capabilities=vfs.VolumeCapabilities.read_write()),
        },
        permissions=b.SandboxPermissions(deny_read=("/assets/nested/private",)),
    )
    try:
        assert box.backend.volume_mode == ("projfs" if windows else "webdav")
        async with box.spawn(mounts=work_mounts()) as s:
            result = await s.python("""
import os
from pathlib import Path
root=Path("assets/nested")
assert (root/'ignored').stat().st_size == 800000
assert sorted(os.listdir(root))==['a & 字.txt','ignored']
p=root/'a & 字.txt'
assert p.stat().st_size == 800000
assert not (root/'private').exists()
assert p.read_bytes()==b'01234567'*100000
try: p.write_bytes(b'overwritten')
except OSError: pass
else: raise AssertionError("writable input")
Path('output/ok').write_text('yes')
Path('workspace/x').write_text('42')
print(os.getcwd())
""")
            assert result.exit_code == 0, result
            assert not Path(result.stdout.strip()).exists()
            assert [p for method, p, _ in requests if method == "GET"] == ["/a"]
            assert all(p != "/c" and auth == "Bearer demo" for _, p, auth in requests)
            assert await s.vfs.read_file("/output/ok") == "yes"
            assert await s.vfs.read_file("/workspace/x") == "42"
            failed = await s.python(
                "open('output/ok','w').write('no')\nraise SystemExit(7)"
            )
            assert failed.exit_code == 7
            assert await s.vfs.read_file("/output/ok") == "yes"
    finally:
        await box.close()
        server.shutdown()
        server.server_close()


@mac
@pytest.mark.asyncio
async def test_mount_cookie_and_cleanup_after_cancel():
    ready = asyncio.get_running_loop().create_future()

    def mounted(scope, request):
        ready.set_result(Path(request.path))
        return Text("")

    box = b.Sandbox.create(
        mounts={"/assets": vfs.MemoryVolume({"a": "42"})},
        commands=[b.Command("mounted", input=Mounted, output=Text, handler=mounted)],
    )
    try:
        async with box.spawn() as s:
            task = asyncio.create_task(s.bash('mounted --path "$PWD" && exec sleep 20'))
            try:
                # The first call also starts the backend, mounts WebDAV and
                # launches the command client. Only probe a confirmed live mount.
                done, _ = await asyncio.wait(
                    {task, ready}, timeout=45, return_when=asyncio.FIRST_COMPLETED
                )
                if task in done:
                    pytest.fail(
                        f"Script exited before the mount probe: {task.result()!r}"
                    )
                assert ready in done, "Timed out starting the WebDAV mount and command"
                directory = ready.result()
                marker = f" on {directory}/assets (webdav,"
                mounts = await asyncio.to_thread(
                    subprocess.check_output, ["/sbin/mount"], text=True
                )
                endpoint = urlsplit(
                    next(
                        line.split(marker)[0]
                        for line in mounts.splitlines()
                        if marker in line
                    )
                )
                assert endpoint.hostname == "127.0.0.1"

                def probe():
                    conn = http.client.HTTPConnection(
                        "127.0.0.1", endpoint.port, timeout=3
                    )
                    try:
                        conn.request("GET", endpoint.path.rstrip("/") + "/a")
                        return conn.getresponse().status
                    finally:
                        conn.close()

                assert await asyncio.to_thread(probe) == 403
            finally:
                if not task.done():
                    task.cancel()
                    with pytest.raises(asyncio.CancelledError):
                        await task
            assert task.cancelled()
            assert not directory.exists()
            result = await s.bash("cat assets/a")
            assert result.stdout == "42", result
    finally:
        await box.close()


@mac
@pytest.mark.asyncio
async def test_composed_webdav_only_generates_requested_file():
    calls = []

    def generate(key):
        calls.append(key)
        return key

    gen = vfs.GeneratedVolume(
        {"foo": lambda: generate("foo"), "bar": lambda: generate("bar")}
    )
    selected = vfs.ManifestVolume({"a": (gen, "foo"), "b": (gen, "bar")})
    box = b.Sandbox.create(mounts={"/input": vfs.CompositeVolume({"nested": selected})})
    try:
        async with box.spawn() as session:
            result = await session.bash("cat input/nested/a")
            assert result.exit_code == 0 and result.stdout == "foo", result
            assert calls == ["foo"]
    finally:
        await box.close()
