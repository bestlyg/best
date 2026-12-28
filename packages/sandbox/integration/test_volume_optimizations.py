"""Count upstream requests on loopback, including the real OpenDAL bindings."""

import collections
import json
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
from best_sandbox import VirtualFileSystem
from best_vfs import HttpVolume, OpenDALVolume
from best_sandbox._budget import Budget
from best_sandbox._metadata import DirectoryCache

ROOT = Path(__file__).resolve().parents[1]


class Server(ThreadingHTTPServer):
    def get_request(self):
        self.calls["connections"] += 1
        return super().get_request()


class S3(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    disable_nagle_algorithm = True

    def log_message(self, *args):
        pass

    def do_HEAD(self):
        self.server.calls["HEAD"] += 1
        if "Cookie" in self.headers:
            self.send_error(403)
            return
        if self.path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "/item0")
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Set-Cookie", "secret=bad; Path=/")
        self.send_header("Content-Length", "11")
        self.send_header("ETag", '"v"')
        self.end_headers()

    def do_GET(self):
        self.server.calls["GET"] += 1
        q = parse_qs(urlsplit(self.path).query)
        if "list-type" not in q:
            self.send_error(400)
            return
        start = int(q.get("continuation-token", ["0"])[0])
        end = min(start + min(int(q.get("max-keys", ["512"])[0]), 512), 4096)
        xml = f'<?xml version="1.0" encoding="UTF-8"?><ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/"><Name>projects</Name><Prefix>dir/</Prefix><KeyCount>{end - start}</KeyCount><MaxKeys>512</MaxKeys><IsTruncated>{str(end < 4096).lower()}</IsTruncated>'
        if end < 4096:
            xml += f"<NextContinuationToken>{end}</NextContinuationToken>"
        xml += "".join(
            f'<Contents><Key>dir/record-{i:04}.txt</Key><LastModified>2026-12-10T08:00:00.000Z</LastModified><ETag>"v"</ETag><Size>11</Size><StorageClass>STANDARD</StorageClass></Contents>'
            for i in range(start, end)
        )
        payload = (xml + "</ListBucketResult>").encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/xml")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


@pytest.fixture
def server():
    with Server(("127.0.0.1", 0), S3) as s:
        s.calls = collections.Counter()
        thread = threading.Thread(
            target=s.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True
        )
        thread.start()
        try:
            yield s
        finally:
            s.shutdown()
            thread.join()


def node(script, data):
    return subprocess.run(
        ["node", "--input-type=module", "-e", script, json.dumps(data)],
        cwd=ROOT,
        timeout=20,
        check=True,
        capture_output=True,
    ).stdout


@pytest.mark.asyncio
@pytest.mark.parametrize("lang", ["py", "ts"])
@pytest.mark.parametrize("all_pages", [False, True])
async def test_paging_with_metadata(server, lang, all_pages):
    options = {
        "bucket": "projects",
        "region": "us-east-1",
        "access_key_id": "fake",
        "secret_access_key": "fake",
        "endpoint": f"http://127.0.0.1:{server.server_port}",
    }
    if lang == "py":
        vol = OpenDALVolume("s3", options)
        budget = Budget()
        try:
            cache = DirectoryCache(VirtualFileSystem({"/assets": vol}), budget)
            page = await cache.page("/assets/dir", 0, True)
            entries = list(page["entries"])
            while all_pages and page["next"] is not None:
                assert page["next"] == len(entries)
                page = await cache.page("/assets/dir", page["next"], True)
                entries.extend(page["entries"])
            next_offset = page["next"]
        finally:
            budget.close()
    else:
        entries, next_offset = json.loads(
            node(
                """
            import {OpenDALVolume} from 'best-vfs'
            import {VirtualFileSystem} from './typescript/dist/vfs.mjs'
            import {Budget} from './typescript/dist/budget.mjs'
            import {DirectoryCache} from './typescript/dist/metadata.mjs'
            const [options, allPages] = JSON.parse(process.argv[1]);
            const v = new OpenDALVolume('s3', options);
            const b = new Budget({});
            const cache = new DirectoryCache(new VirtualFileSystem({'/assets': v}), b);
            let page = await cache.page('/assets/dir', 0, true);
            const entries = [...page.entries];
            while (allPages && page.next != null) {
              if (page.next !== entries.length) throw Error("Incorrect offset");
              page = await cache.page('/assets/dir', page.next, true);
              entries.push(...page.entries);
            }
            console.log(JSON.stringify([entries, page.next]));
            b.close();
        """,
                [options, all_pages],
            )
        )
    assert next_offset == (None if all_pages else 256)
    assert len(entries) == (4096 if all_pages else 256)
    assert all(
        e["name"] == f"record-{i:04}.txt" and e["size"] == 11
        for i, e in enumerate(entries)
    )
    assert server.calls["GET"] == (8 if all_pages else 1)
    assert server.calls["HEAD"] == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("lang", ["py", "ts"])
async def test_http_pool(server, lang):
    paths = {
        f"item{i}": f"http://127.0.0.1:{server.server_port}/item{i}" for i in range(32)
    }
    paths["redirect"] = f"http://127.0.0.1:{server.server_port}/redirect"
    if lang == "py":
        volume = HttpVolume(paths)
        try:
            for i in range(32):
                assert (await volume.stat(f"item{i}")).size == 11
            with pytest.raises(OSError):
                await volume.stat("redirect")
        finally:
            await volume.aclose()
    else:
        node(
                """
                import {HttpVolume} from 'best-vfs';
            import assert from 'node:assert/strict';
            const volume=new HttpVolume(JSON.parse(process.argv[1]));
            for(let i=0;i<32;i++)assert.equal((await volume.stat('item'+i)).size,11)
            await assert.rejects(volume.stat('redirect'));
        """,
            paths,
        )
    assert server.calls == {"connections": 1, "HEAD": 33}
