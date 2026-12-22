"""Use both installed SDKs with in-memory ZIPs and a loopback-only S3 fixture."""

import json
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

import best_vfs as b
import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.asyncio


def node(script, data):
    return subprocess.run(
        ["node", "--input-type=module", "-e", script],
        cwd=ROOT / "typescript",
        input=data,
        capture_output=True,
        check=True,
        timeout=20,
    ).stdout


async def test_opendal_conditional_s3_writes():
    writes = []
    objects = {}

    class Storage(BaseHTTPRequestHandler):
        def reply(self, status, body=b"", tag=None):
            self.send_response(status)
            if tag:
                self.send_header("ETag", tag)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def do_GET(self):
            if self.path not in objects:
                self.reply(404)
                return
            tag, data = objects[self.path]
            if self.headers.get("If-Match", tag) != tag:
                self.reply(412)
                return
            self.reply(200, data, tag)

        do_HEAD = do_GET

        def do_PUT(self):
            match = self.headers.get("If-Match")
            create = self.headers.get("If-None-Match")
            body = self.rfile.read(int(self.headers["Content-Length"]))
            writes.append((match, create))
            old = objects.get(self.path)
            if (create == "*" and old) or (match and (not old or match != old[0])):
                self.reply(412, b"<Error><Code>PreconditionFailed</Code></Error>")
                return
            tag = f'"version-{len(writes)}"'
            objects[self.path] = (tag, body)
            self.reply(200, tag=tag)

    with ThreadingHTTPServer(("127.0.0.1", 0), Storage) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            options = {
                "bucket": "projects",
                "region": "us-east-1",
                "access_key_id": "fake",
                "secret_access_key": "fake",
                "endpoint": f"http://127.0.0.1:{server.server_port}",
            }
            volume = b.OpenDALVolume(
                "s3",
                options,
                capabilities=b.VolumeCapabilities(create=True, write=True),
            )
            version = await volume.commit("main.py", b"one", version=None)
            assert (
                await volume.commit("main.py", b"two", version=version) == '"version-2"'
            )
            with pytest.raises(FileExistsError):
                await volume.commit("main.py", b"stale", version=version)
            node(
                """
                import {readFileSync} from "node:fs";
                import {OpenDALVolume, VolumeCapabilities} from "best-vfs";
                import assert from "node:assert/strict";
                const volume=new OpenDALVolume("s3",JSON.parse(readFileSync(0,"utf8")),{
                   capabilities:new VolumeCapabilities({create:true,write:true})});
                const old=await volume.stat("main.py");
                assert.equal(old.version,'"version-2"');
                await volume.commit("main.py",Buffer.from("three"),{version:old.version});
                await assert.rejects(volume.commit("main.py",Buffer.from("bad"),{version:old.version}),/conflict/);
                await assert.rejects(volume.commit("main.py",Buffer.from("bad"),{version:null}),/conflict/);
            """,
                json.dumps(options).encode(),
            )
            assert await volume.read("main.py") == b"three"
            assert writes == [
                (None, "*"),
                ('"version-1"', None),
                ('"version-1"', None),
                ('"version-2"', None),
                ('"version-2"', None),
                (None, "*"),
            ]
        finally:
            server.shutdown()
            worker.join()


async def test_sqlite_file_versions_cross_language(tmp_path):
    path = tmp_path / "shared.sqlite"
    vol = b.DatabaseVolume(
        path, "shared", capabilities=b.VolumeCapabilities.read_write()
    )
    await vol.mkdir("文档")
    version = await vol.commit("文档/report", b"python", version=None)
    result = node(
        """
        import {readFileSync} from "node:fs";
        import {DatabaseVolume,VolumeCapabilities} from "best-vfs";
        import assert from "node:assert/strict";
        const [path,token]=JSON.parse(readFileSync(0,"utf8"));
        const db=new DatabaseVolume(path,"shared",{capabilities:VolumeCapabilities.readWrite()});
        assert.equal(Buffer.from(await db.read("文档/report")).toString(),"python");
        const updated=await db.commit("文档/report",Buffer.from("node"),{version:token});
        process.stdout.write(updated);
    """,
        json.dumps([str(path), version]).encode(),
    ).decode()
    assert await vol.read("文档/report") == b"node"
    assert (await vol.stat("文档/report")).version == result
    with pytest.raises(FileExistsError):
        await vol.commit("文档/report", b"old", version=version)


async def test_cross_language_snapshot():
    volume = b.MemoryVolume(
        {"中文/a": "文本", "data": b"\x00\xff", "private": "never"},
        capabilities=b.VolumeCapabilities.read_write(),
    )
    fs = b.VirtualFileSystem(
        {"/src": volume}, permissions=b.VfsPermissions(deny_read=["/src/private"])
    )
    await fs.mkdir("/src/empty")
    result = node(
        """
        import {readFileSync} from "node:fs";
        import {MemoryVolume,VolumeCapabilities,VirtualFileSystem} from "best-vfs";
        import assert from "node:assert/strict";
        const fs=new VirtualFileSystem({"/incoming":new MemoryVolume({}, {capabilities:VolumeCapabilities.readWrite()})});
        await fs.restore(readFileSync(0),{mount:"/incoming"});
        assert.equal(await fs.readFile("/incoming/中文/a"),"文本");
        assert.deepEqual([...await fs.download("/incoming/data")],[0,255]);
        assert.deepEqual(await fs.listDir("/incoming/empty"),[]);
        await assert.rejects(fs.readFile("/incoming/private"));
        await fs.writeFile("/incoming/中文/a","updated");
        process.stdout.write(await fs.snapshot("/incoming"));
    """,
        await fs.snapshot("/src"),
    )
    await fs.restore(result, mount="/src", replace=True)
    assert await fs.read_file("/src/中文/a") == "updated"
    assert await volume.read("private") == b"never"
    assert await fs.listdir("/src/empty") == []
    assert await fs.download("/src/data") == b"\x00\xff"


async def test_http_ranges_cache_etag_and_isolation():
    counts = []
    version = ['"v1"']

    class Files(BaseHTTPRequestHandler):
        def serve(self, head):
            data = b"abcdef" if version[0] == '"v1"' else b"uvwxyz"
            partial = bool(self.headers.get("Range"))
            if not head:
                counts.append((self.headers.get("Range"), self.headers.get("If-Match")))
            self.send_response(206 if partial else 200)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("ETag", version[0])
            if partial:
                self.send_header("Content-Range", "bytes 0-5/6")
            self.end_headers()
            if not head:
                self.wfile.write(data)

        def do_GET(self):
            self.serve(False)

        def do_HEAD(self):
            self.serve(True)

    with ThreadingHTTPServer(("127.0.0.1", 0), Files) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        url = f"http://127.0.0.1:{server.server_port}/a"
        src = b.HttpVolume({"nested/f": url})
        try:
            fs = b.VirtualFileSystem({"/http": src})
            assert await fs.read_range("/http/nested/f", 2, 3) == b"cde"
            assert await fs.read_range("/http/nested/f", 1, 2) == b"bc"
            version[0] = '"v2"'
            assert await fs.read_range("/http/nested/f", 1, 2) == b"vw"
            node(
                """
                import {readFileSync} from "node:fs";
                import assert from "node:assert/strict";
                import {HttpVolume,VirtualFileSystem} from "best-vfs";
                const url=readFileSync(0,"utf8");
                for(let i=0;i<2;i++){
                  const fs=new VirtualFileSystem({"/http":new HttpVolume({"nested/f":url})});
                  assert.equal(Buffer.from(await fs.readRange("/http/nested/f",1,2)).toString(),"vw");
                  assert.equal(Buffer.from(await fs.readRange("/http/nested/f",2,3)).toString(),"wxy");
                }
            """,
                url.encode(),
            )
            assert counts == [
                ("bytes=0-5", tag) for tag in ['"v1"', '"v2"', '"v2"', '"v2"']
            ]
        finally:
            await src.aclose()
            server.shutdown()
            worker.join()
