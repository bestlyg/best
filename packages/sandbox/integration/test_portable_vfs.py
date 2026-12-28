"""Use both installed SDKs with in-memory ZIPs and a loopback-only S3 fixture."""

import json
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

import best_sandbox as b
import best_vfs as vfs
import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.asyncio


def node(script, data):
    return subprocess.run(
        ["node", "--input-type=module", "-e", script],
        cwd=ROOT,
        input=data,
        capture_output=True,
        check=True,
        timeout=20,
    ).stdout


async def test_cross_language_snapshot_roundtrip():
    box = b.Sandbox.create()
    async with box.spawn(
        mounts={
            "/workspace": vfs.MemoryVolume(capabilities=vfs.VolumeCapabilities.read_write())
        }
    ) as first:
        await first.vfs.mkdir("/workspace/src")
        await first.vfs.mkdir("/workspace/empty")
        await first.vfs.write_file(
            "/workspace/src/运行.sh",
            'echo saved > "${BEST_SANDBOX_ROOT%/}/workspace/value"',
        )
        await first.vfs.upload("/workspace/data", b"\x00\xff")
        data = await first.snapshot("/workspace")
    saved = node(
        """
        import { readFileSync } from 'node:fs';
        import { Sandbox } from 'best-sandbox';
        import { MemoryVolume, VolumeCapabilities } from 'best-vfs';
        const box = Sandbox.create();
        const s = await box.spawn({mounts:{"/workspace": new MemoryVolume({}, {capabilities:VolumeCapabilities.readWrite()})}});
        try {
            await s.restore(readFileSync(0),{mount:"/workspace"});
            const r = await s.runFile("/workspace/src/运行.sh");
            if(r.exitCode) throw Error(r.stderr);
            process.stdout.write(await s.snapshot("/workspace"));
        } finally { await s.close(); await box.close(); }
    """,
        data,
    )
    async with box.spawn(
        mounts={
            "/workspace": vfs.MemoryVolume(capabilities=vfs.VolumeCapabilities.read_write())
        }
    ) as last:
        await last.restore(saved, mount="/workspace")
        assert await last.vfs.read_file("/workspace/value") == "saved\n"
        assert await last.vfs.download("/workspace/data") == b"\x00\xff"
        assert await last.vfs.listdir("/workspace/empty") == []
        assert last.instance_id is None
    await box.close()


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
            volume = vfs.OpenDALVolume(
                "s3",
                options,
                capabilities=vfs.VolumeCapabilities(create=True, write=True),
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


async def test_cross_language_incremental_history(tmp_path):
    store = b.DirectoryVolume(tmp_path, capabilities=vfs.VolumeCapabilities.read_write())
    history = b.WorkspaceHistory(store)
    box = b.Sandbox.create()
    async with box.spawn(
        mounts={
            "/workspace": vfs.MemoryVolume(capabilities=vfs.VolumeCapabilities.read_write())
        }
    ) as s:
        await s.vfs.upload("/workspace/中文", bytes(2 << 20))
        version = await history.capture(s, "/workspace")
        child = node(
            """
            import { readFileSync } from "node:fs";
            import { Sandbox, WorkspaceHistory, DirectoryVolume } from "best-sandbox";
            import { MemoryVolume, VolumeCapabilities } from "best-vfs";
            const [root, version] = JSON.parse(readFileSync(0, "utf8"));
            const h = new WorkspaceHistory(new DirectoryVolume(root, {capabilities: VolumeCapabilities.readWrite()}));
            const b = Sandbox.create(), s = await b.spawn({mounts:{"/workspace": new MemoryVolume({}, {capabilities:VolumeCapabilities.readWrite()})}});
            try {
                await h.restore(s,version,{mount:"/workspace"});
                if (await h.capture(s,"/workspace") !== version) throw Error("Incompatible manifests");
                await s.vfs.writeFile("/workspace/new","v2");
                process.stdout.write(await h.capture(s,"/workspace"));
            } finally { await s.close(); await b.close(); }
            """,
            json.dumps([str(tmp_path), version]).encode(),
        ).decode()
        await history.restore(s, child, mount="/workspace", path="new")
        assert await s.vfs.read_file("/workspace/new") == "v2"
    await box.close()


async def test_sqlite_file_versions_cross_language(tmp_path):
    path = tmp_path / "shared.sqlite"
    vol = vfs.DatabaseVolume(
        path, "shared", capabilities=vfs.VolumeCapabilities.read_write()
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


async def test_two_level_sqlite_listing_transactions(tmp_path):
    """Count transactions for the same SQLite tree through both SDK metadata caches."""
    import sqlite3
    from contextlib import closing
    from unittest.mock import AsyncMock

    from best_sandbox._budget import Budget
    from best_sandbox._metadata import DirectoryCache
    from best_vfs.database import _SCHEMA

    path = tmp_path / "catalog.sqlite"
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript(_SCHEMA)
        db.executemany(
            "INSERT INTO vfs_files VALUES(?,?,?,?,?,?)",
            (("n", str(i), "", str(i), "0", None) for i in range(100)),
        )
        db.executemany(
            "INSERT INTO vfs_files VALUES(?,?,?,?,?,?)",
            (
                ("n", f"{i}/{j}", str(i), str(j), "v" * 32, b"xyz")
                for i in range(100)
                for j in range(100)
            ),
        )
    for options, expected in [({}, 1), ({"directory_prefetch_entries": 1}, 101)]:
        volume = vfs.DatabaseVolume(path, "n")
        volume._run = AsyncMock(wraps=volume._run)
        budget = Budget(b.ResourceLimits(**options))
        try:
            cache = DirectoryCache(b.VirtualFileSystem({"/data": volume}), budget)
            entries, _ = await cache.get("/data")
            assert len(entries) == 100
            for entry in entries:
                children, _ = await cache.get("/data/" + entry.name)
                assert len(children) == 100 and all(c.size == 3 for c in children)
            assert volume._run.await_count == expected
        finally:
            budget.close()

    node(
        """
        import {readFileSync} from "node:fs";
        import assert from "node:assert/strict";
        import {VirtualFileSystem} from "best-sandbox";
        import {DatabaseVolume} from "best-vfs";
        import {Budget} from "./typescript/dist/budget.mjs";
        import {DirectoryCache} from "./typescript/dist/metadata.mjs";
        const path=readFileSync(0,"utf8");
        for(const [options,expected] of [[{},1],[{directoryPrefetchEntries:1},101]]){
          const v=new DatabaseVolume(path,"n"), budget=new Budget(options);
          let count=0;
          const run=v.run.bind(v);
          v.run=(...args)=>{count++;return run(...args)};
          try{
            const cache=new DirectoryCache(new VirtualFileSystem({"/data":v}),budget);
            const {entries}=await cache.get("/data");
            assert.equal(entries.length,100);
            for(const e of entries){
              const page=await cache.get("/data/"+e.name);
              assert.equal(page.entries.length,100);
              assert.ok(page.entries.every(c=>c.size===3));
            }
            assert.equal(count,expected);
          }finally{budget.close()}
        }
    """,
        str(path).encode(),
    )
