"""Entry point for the self-contained documentation ZIP. Only serve bundled pages."""

import argparse
import mimetypes
import sys
import webbrowser
import zipfile
from contextlib import suppress
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

BASE = "/best-sandbox/"
BUNDLE = Path(sys.argv[0]).resolve()


class SiteServer(ThreadingHTTPServer):
    # The browser requests multiple JS, CSS and font chunks on the first load.
    request_queue_size = 128


class Preview(BaseHTTPRequestHandler):
    def handle(self):
        # A redirect or navigation may cancel prefetches before headers are sent.
        with suppress(BrokenPipeError, ConnectionResetError):
            super().handle()

    def do_GET(self):
        self.respond(body=True)

    def do_HEAD(self):
        self.respond(body=False)

    def respond(self, *, body):
        path = unquote(urlsplit(self.path).path)
        if path in ("/", BASE.rstrip("/")):
            self.send_response(302)
            self.send_header("Location", BASE)
            self.end_headers()
            return

        # No request path is ever opened on the host filesystem. In particular,
        # the launcher itself and unrelated files beside the ZIP are not routes.
        if not path.startswith(BASE) or ".." in path.split("/"):
            self.send_error(404)
            return
        if path == BASE + "best-sandbox-docs.zip":
            data = BUNDLE.read_bytes()
        else:
            name = path.lstrip("/")
            if path == BASE:
                name += "index.html"
            elif not Path(name).suffix:
                name += ".html"
            try:
                data = self.server.site.read(name)
            except KeyError:
                self.send_error(404)
                return
        content_type = mimetypes.guess_type(path)[0] or "text/html"
        if path.endswith(".txt"):
            content_type = "text/plain; charset=utf-8"
        if path.endswith(".toml"):
            content_type = "application/toml; charset=utf-8"
        if path.endswith(".md"):
            content_type = "text/markdown; charset=utf-8"
        if path.endswith(".js"):
            content_type = "text/javascript"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if body:
            self.wfile.write(data)

    def log_message(self, *args):
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--port", type=int, default=0)
    args = parser.parse_args()
    with (
        zipfile.ZipFile(BUNDLE) as site,
        SiteServer(("127.0.0.1", args.port), Preview) as server,
    ):
        server.site = site
        url = f"http://127.0.0.1:{server.server_port}{BASE}"
        print(url, flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            return


if __name__ == "__main__":
    main()
