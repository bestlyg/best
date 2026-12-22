"""Local macOS WebDAV mount. Never required in a Linux guest."""

import base64
import contextlib
import http.server
import os
import re
import secrets
import subprocess
import threading
import urllib.parse
from email.utils import formatdate
from xml.sax.saxutils import escape


def webdav(path, chunk, *, callback, relative, check, request_errors):
    prefix = "/" + secrets.token_urlsafe(32)
    cookie = "bs=" + secrets.token_urlsafe(32)
    date = formatdate(usegmt=True)
    issued = mounted = False
    guard = threading.Lock()

    class Handler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):
            pass

        def headers_for(self, status, length=0, extra=None):
            self.close_connection = True
            self.send_response(status)
            for key, val in {
                "Connection": "close",
                "DAV": "1",
                "Allow": "OPTIONS, PROPFIND, HEAD, GET",
                "Accept-Ranges": "bytes",
                "Cache-Control": "private, no-store",
                "Last-Modified": date,
                "Content-Length": str(length),
                **(extra or {}),
            }.items():
                self.send_header(key, val)
            self.end_headers()

        def handle_request(self):
            nonlocal issued
            req = self.path
            if (
                self.headers.get("Host") != host
                or not req.startswith(prefix + "/")
                or re.search("%2[fF]", req)
            ):
                return self.headers_for(404)
            rel = urllib.parse.unquote(
                req[len(prefix) + 1 :].rstrip("/"), errors="strict"
            )
            if rel:
                relative(rel)
            depth = self.headers.get("Depth", "0")
            with guard:
                if self.command == "OPTIONS" and not rel and not issued and not mounted:
                    issued = True
                    return self.headers_for(
                        200, extra={"Set-Cookie": cookie + "; Path=" + prefix + "/"}
                    )
            if (
                self.headers.get("Cookie") != cookie
                or not mounted
                and (rel or depth != "0")
            ):
                return self.headers_for(403)
            if self.command == "OPTIONS":
                return self.headers_for(200)
            n = int(self.headers.get("Content-Length", 0))
            check(0 <= n <= 65536)
            self.rfile.read(n)

            def call(method, **kw):
                return callback(
                    "volume", method=method, path="/" + path.name + "/" + rel, **kw
                )

            info = call("stat") if rel else {"dir": True}
            check(isinstance(info, dict))
            size = info.get("size")
            if self.command == "PROPFIND":
                if depth not in ("0", "1"):
                    return self.headers_for(403)
                xml = bytearray(
                    b'<?xml version="1.0" encoding="utf-8"?><D:multistatus xmlns:D="DAV:">'
                )

                def prop(p, directory, length):
                    href = (
                        prefix
                        + "/"
                        + urllib.parse.quote(p)
                        + ("/" if directory and p else "")
                    )
                    name = escape(p.split("/")[-1])
                    kind = "<D:collection/>" if directory else ""
                    length = (
                        ""
                        if length is None
                        else f"<D:getcontentlength>{length}</D:getcontentlength>"
                    )
                    xml.extend(
                        f"<D:response><D:href>{href}</D:href><D:propstat><D:prop><D:displayname>{name}</D:displayname><D:resourcetype>{kind}</D:resourcetype>{length}<D:getlastmodified>{date}</D:getlastmodified></D:prop><D:status>HTTP/1.1 200 OK</D:status></D:propstat></D:response>".encode()
                    )
                    check(len(xml) <= 4 * (1 << 20))

                prop(rel, info.get("dir"), size)
                if info.get("dir") and depth == "1":
                    offset = 0
                    while offset is not None:
                        page = call("list", offset=offset, details=True)
                        for item in page["entries"]:
                            prop(
                                (rel + "/" if rel else "") + item["name"],
                                item["type"] == "directory",
                                item.get("size"),
                            )
                        offset = page["next"]
                xml.extend(b"</D:multistatus>")
                self.headers_for(
                    207, len(xml), {"Content-Type": "text/xml; charset=utf-8"}
                )
                self.wfile.write(xml)
                return
            if self.command == "HEAD":
                return self.headers_for(200, size or 0)
            if size is None:
                return self.headers_for(405)
            start, end = 0, size
            if "Range" in self.headers:
                match = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers["Range"])
                if not match:
                    return self.headers_for(416)
                a, b = match.groups()
                start = int(a) if a else max(0, size - int(b))
                if a and b:
                    end = min(size, int(b) + 1)
                if start >= end:
                    return self.headers_for(416)
                self.headers_for(
                    206,
                    end - start,
                    {"Content-Range": f"bytes {start}-{end - 1}/{size}"},
                )
            else:
                self.headers_for(200, size)
            while start < end:
                length = min(chunk, end - start)
                data = base64.b64decode(
                    call("read", offset=start, length=length), validate=True
                )
                check(0 < len(data) <= length)
                self.wfile.write(data)
                start += len(data)

        def do_GET(self):
            try:
                self.handle_request()
            except request_errors:
                with contextlib.suppress(OSError):
                    self.headers_for(404)

        do_OPTIONS = do_HEAD = do_PROPFIND = do_GET

    class Server(http.server.ThreadingHTTPServer):
        slots = threading.BoundedSemaphore(8)

        def process_request(self, request, client_address):
            if not self.slots.acquire(blocking=False):
                self.shutdown_request(request)
                return
            try:
                request.settimeout(10)
                super().process_request(request, client_address)
            except BaseException:
                self.slots.release()
                raise

        def process_request_thread(self, request, client_address):
            try:
                super().process_request_thread(request, client_address)
            finally:
                self.slots.release()

    with Server(("127.0.0.1", 0), Handler) as server:
        host = "127.0.0.1:" + str(server.server_port)
        threading.Thread(target=server.serve_forever, args=(0.03,), daemon=True).start()
        try:
            subprocess.run(
                [
                    "/sbin/mount_webdav",
                    "-S",
                    "-o",
                    "rdonly,nosuid,nodev,noexec,nobrowse",
                    "http://" + host + prefix + "/",
                    path,
                ],
                env={"NO_PROXY": "127.0.0.1"},
                stdin=-3,
                stdout=-3,
                timeout=8,
                check=True,
            )
            mounted = True
            yield
        finally:
            if mounted or os.path.ismount(path):
                subprocess.run(
                    ["/sbin/umount", "-f", path],
                    stdin=-3,
                    stdout=-3,
                    timeout=5,
                    check=True,
                )
            server.shutdown()
