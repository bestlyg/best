"""Private Python execution worker. Also sent as source to a trusted Linux VM."""

import base64
import contextlib
import hashlib
import http.server
import json
import os
import platform
import re
import secrets
import shlex
import shutil
import signal
import socket
import stat
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
from email.utils import formatdate
from pathlib import Path
from xml.sax.saxutils import escape

WINDOWS = sys.platform == "win32"
if WINDOWS:
    if __package__:
        from . import _windows as win
    else:
        sys.path.append(str(Path(__file__).resolve().parent))
        import _windows as win
BLOCK = 1 << 20
# Failed I/O, malformed JSON and missing fields become protocol failures.
REQUEST_ERRORS = (
    OSError,
    ValueError,
    TypeError,
    LookupError,
    OverflowError,
    RecursionError,
)
RESERVED_ENV = {
    "PATH",
    "HOME",
    "TMPDIR",
    "TMP",
    "TEMP",
    "LANG",
    "ENV",
    "BASH_ENV",
    "NODE_OPTIONS",
    "NODE_PATH",
    "NODE_EXTRA_CA_CERTS",
    "NODE_V8_COVERAGE",
    "NODE_COMPILE_CACHE",
    "NODE_REDIRECT_WARNINGS",
    "BASHOPTS",
    "SHELLOPTS",
    "IFS",
    "CDPATH",
    "GLOBIGNORE",
    "PWD",
    "OLDPWD",
    "SHLVL",
    "_",
}
exchange = threading.RLock()
stopped = threading.Event()
if WINDOWS:
    import queue

    inbox = queue.Queue(maxsize=2)


def check(ok, message="Invalid execution request"):
    if not ok:
        raise ValueError(message)


def send(frame):
    print(json.dumps(frame, separators=(",", ":"), ensure_ascii=False), flush=True)


def callback(op, **args):
    with exchange:
        send(dict(op=op, **args))
        line = inbox.get() if WINDOWS else sys.stdin.buffer.readline(4 * BLOCK)
        check(line.endswith(b"\n"), "Callback interrupted")
        return json.loads(line)["value"]


def relative(path):
    check(
        isinstance(path, str)
        and "\0" not in path
        and not any(s in ("", ".", "..") or "\\" in s for s in path.split("/"))
    )
    return path


def private(path):
    path.mkdir(mode=0o700, exist_ok=True)
    if WINDOWS:
        win.safe(path)
        return path
    st = path.lstat()
    check(
        stat.S_ISDIR(st.st_mode)
        and not st.st_mode & 0o077
        and st.st_uid == os.geteuid(),
        "Unsafe temporary directory",
    )
    return path


def temp_root(docker=False):
    # macOS VM file sharing commonly excludes the system's per-user TMPDIR.
    if docker and sys.platform == "darwin":
        return private(Path.home() / "Library" / "Caches" / "best-sandbox-docker")
    if WINDOWS:
        return private(Path(tempfile.gettempdir()).resolve() / "best-sandbox-private")
    root = private(
        Path(tempfile.gettempdir()).resolve() / f"best-sandbox-{os.geteuid()}"
    )
    scan = root / ".last-scan"
    now = time.time()
    if not scan.exists() or now - scan.stat().st_mtime > 600:
        scan.touch()
        for p in root.iterdir():
            if (
                not re.fullmatch(r"best-work-[a-zA-Z0-9_-]+|bs-[a-z0-9_-]+", p.name)
                or p.is_symlink()
            ):
                continue
            with contextlib.suppress(OSError):
                marker = p / ".execution-lease"
                if (
                    marker.is_file()
                    and now - marker.stat().st_mtime > 86400
                    and not any(os.path.ismount(d) for d in (p / "view").glob("*"))
                ):
                    shutil.rmtree(p)
    return root


def digest(data):
    return f"{len(data)}-{hashlib.sha256(data).hexdigest()}"


def prune(cache, files):
    keep = set(files.values())
    for p in cache.iterdir():
        if p.name not in keep and not p.name.startswith("."):
            p.unlink()


def stage(path, files, cache, limits, *, enforce_input_limits=False):
    if WINDOWS:
        win.safe(path)
    check(
        stat.S_ISDIR(path.lstat().st_mode) and not any(path.iterdir()),
        "Expected an empty staging directory",
    )
    remaining = limits.get("workspaceBytes", 256 * BLOCK) if cache else 32 * BLOCK
    if enforce_input_limits:
        remaining = min(remaining, limits.get("workspaceBytes", remaining))
        # Count implicit parents too. A single entry can create many directories.
        seen = set()
        for rel in files:
            prefix = ""
            for part in relative(rel).split("/"):
                prefix += "/" + part
                seen.add(prefix)
                check(
                    len(seen) <= limits.get("files", 4096), "File count limit exceeded"
                )
    check(len(files) <= limits.get("files", 4096), "File count limit exceeded")
    if cache:
        prune(cache, files)
    for rel, value in files.items():
        target = path / relative(rel)
        if WINDOWS:
            for name in rel.split("/"):
                win.component(name)
        target.parent.mkdir(parents=True, exist_ok=True)
        if value is None:
            target.mkdir(exist_ok=True)
            continue
        if cache:
            check(re.fullmatch(r"\d{1,9}-[a-f0-9]{64}", value))
            size = int(value.split("-")[0])
            check(
                size <= min(remaining, 64 * BLOCK, limits.get("fileBytes", 64 * BLOCK)),
                "Workspace limit exceeded",
            )
            blob = cache / value
            if not blob.exists():
                with tempfile.NamedTemporaryFile(dir=cache, delete=False) as out:
                    for offset in range(0, size, BLOCK):
                        length = min(BLOCK, size - offset)
                        data = base64.b64decode(
                            callback(
                                "workspace",
                                method="get",
                                path=rel,
                                offset=offset,
                                length=length,
                            ),
                            validate=True,
                        )
                        check(len(data) == length)
                        out.write(data)
                os.replace(out.name, blob)
            shutil.copyfile(blob, target)
            with target.open("rb") as f:
                if (
                    target.stat().st_size != size
                    or hashlib.file_digest(f, "sha256").hexdigest()
                    != value.split("-")[1]
                ):
                    blob.unlink()
                    raise ValueError("Invalid workspace digest")
        else:
            max_file = (
                min(remaining, limits.get("fileBytes", remaining))
                if enforce_input_limits
                else remaining
            )
            check(
                isinstance(value, str) and len(value) <= 4 * ((max_file + 2) // 3),
                "Staged file limit exceeded",
            )
            data = base64.b64decode(value, validate=True)
            if enforce_input_limits:
                check(base64.b64encode(data).decode() == value, "Invalid Base64 file")
            size = len(data)
            check(size <= max_file, "Staged file limit exceeded")
            with target.open("xb") as out:
                out.write(data)
        remaining -= size


def collect(root, before, cache, limits):
    files = {}
    remaining = (
        limits.get("workspaceBytes", 256 * BLOCK)
        if cache
        else min(32 * BLOCK, limits.get("workspaceBytes", 32 * BLOCK))
    )

    def visit(folder):
        nonlocal remaining
        for p in folder.iterdir():
            rel = relative(p.relative_to(root).as_posix())
            if WINDOWS:
                win.safe(p)
            check(len(files) < limits.get("files", 4096), "File count limit exceeded")
            info = p.lstat()
            if stat.S_ISDIR(info.st_mode):
                files[rel] = None
                visit(p)
                continue
            check(
                stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "Unsafe sandbox file"
            )
            check(
                info.st_size
                <= min(remaining, limits.get("fileBytes", 64 * BLOCK), 64 * BLOCK),
                "Workspace limit exceeded",
            )
            remaining -= info.st_size
            with os.fdopen(
                os.open(
                    p,
                    os.O_RDONLY
                    | getattr(os, "O_NOFOLLOW", 0)
                    | getattr(os, "O_NONBLOCK", 0)
                    | getattr(os, "O_BINARY", 0),
                ),
                "rb",
            ) as f:
                data = f.read(info.st_size + 1)
            check(len(data) == info.st_size)
            if cache:
                key = files[rel] = digest(data)
                if before.get(rel) != key:
                    for offset in range(0, len(data), BLOCK):
                        callback(
                            "workspace",
                            method="put",
                            path=rel,
                            offset=offset,
                            data=base64.b64encode(
                                data[offset : offset + BLOCK]
                            ).decode(),
                        )
                    (cache / key).write_bytes(data)
            else:
                files[rel] = base64.b64encode(data).decode()

    if WINDOWS:
        win.safe(root)
    check(stat.S_ISDIR(root.lstat().st_mode))
    visit(root)
    if cache:
        prune(cache, files)
    return files


# This client runs under the script's restrictions. Only it opens user paths.
CLIENT = r"""
import os,sys,socket,json,base64,tempfile,fcntl
root,name,source,destination,*args=sys.argv[1:]
def flag(key):
    options=[]
    for i,v in enumerate(args):
        if key and v=="--"+key: options.append(args[i+1])
        if key and v.startswith("--"+key+"="): options.append(v.split("=",1)[1])
    if options and (len(options)!=1 or not options[0]): raise ValueError()
    return options[0] if options else None
try:
    message=dict(name=name,args=args)
    path=flag(source)
    out=flag(destination)
    if path:
        with open(path,"rb") as f: data=f.read(2097153)
        if len(data)>2097152: raise ValueError()
        message["file"]=base64.b64encode(data).decode()
    data=json.dumps(message).encode()+b"\n"
    if sys.platform=="darwin":
        sock=socket.socket(socket.AF_UNIX)
        sock.connect(root+"/host.sock")
        sock.sendall(data)
        reply=sock.makefile("rb")
    else:
        lock=open(root+"/lock","rb")
        fcntl.flock(lock,fcntl.LOCK_EX)
        with open(root+"/in","wb") as f: f.write(data)
        reply=open(root+"/out","rb")
    r=json.loads(reply.readline())
    if r["exitCode"]==0 and out:
        with tempfile.NamedTemporaryFile(dir=os.path.dirname(out) or ".",delete=False) as f:
            f.write(r["file"].encode())
        os.replace(f.name,out)
    sys.stdout.buffer.write(r["stdout"].encode())
    sys.stderr.buffer.write(r["stderr"].encode())
    sys.exit(r["exitCode"])
except Exception:
    sys.exit("Invalid command output")
"""


def handle_command(stream):
    try:
        line = stream.readline(4 * BLOCK)
        check(line.endswith(b"\n"))
        req = json.loads(line)
        with exchange:
            result = callback(
                "command",
                name=req["name"],
                args=req["args"],
                **({"file": req["file"]} if "file" in req else {}),
            )
            if "bytes" in result:
                sizes = result["bytes"]
                check(len(sizes) <= 3 and sum(sizes) <= 32 * BLOCK)
                data = bytearray()
                while len(data) < sum(sizes):
                    block = base64.b64decode(
                        callback("commandChunk", offset=len(data)), validate=True
                    )
                    check(block)
                    data.extend(block)
                start = 0
                for key, size in zip(("stdout", "stderr", "file"), sizes):
                    result[key] = data[start : start + size].decode()
                    start += size
        return json.dumps(result, ensure_ascii=False).encode() + b"\n"
    except REQUEST_ERRORS:
        return b"{}\n"


def commands(directory, cfg, python):
    mac = sys.platform == "darwin"
    root = str(directory) if mac else "/run/best/bin"
    (directory / ".client.py").write_text(CLIENT)
    for name in cfg["commands"]:
        check(re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]*", name))
        args = [
            python if mac else "python3",
            "-I",
            "-B",
            root + "/.client.py",
            root,
            name,
            *cfg["commandFiles"].get(name, ["", ""]),
        ]
        script = directory / name
        script.write_text("#!/bin/sh\nexec " + shlex.join(args) + ' "$@"\n')
        script.chmod(0o700)
    if mac:
        sock = socket.socket(socket.AF_UNIX)
        sock.bind(str(directory / "host.sock"))
        sock.listen(8)

        def serve():
            while True:
                with sock.accept()[0] as client, contextlib.suppress(OSError):
                    client.sendall(handle_command(client.makefile("rb")))
    else:
        (directory / "lock").touch()
        os.mkfifo(directory / "in")
        os.mkfifo(directory / "out")

        def serve():
            while True:
                with open(directory / "in", "rb") as pipe:
                    data = handle_command(pipe)
                with (
                    contextlib.suppress(OSError),
                    open(directory / "out", "wb") as pipe,
                ):
                    pipe.write(data)

    threading.Thread(target=serve, daemon=True).start()


@contextlib.contextmanager
def webdav(path, chunk):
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
                    check(len(xml) <= 4 * BLOCK)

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
            except REQUEST_ERRORS:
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


def seatbelt(root, cfg, python, node):
    view, tmp, bin = root / "view", root / "tmp", root / "bin"
    policy = [
        "(version 1)(deny default)",
        '(allow file-read* (literal "/"))',
        "(allow process-exec process-fork sysctl-read file-read-metadata)",
        "(allow signal (target same-sandbox))",
        '(allow file-write* (literal "/dev/null"))',
    ]

    def rule(p, mode="allow file-read*", kind="subpath"):
        policy.append(f"({mode} ({kind} {json.dumps(str(p), ensure_ascii=False)}))")

    for p in (
        view,
        tmp,
        bin,
        "/bin",
        "/sbin",
        "/usr/bin",
        "/usr/lib",
        "/usr/share",
        "/System",
        "/Library/Apple",
        "/dev/null",
        "/dev/random",
        "/dev/urandom",
        "/private/etc",
        "/private/var/db/timezone",
    ):
        rule(p)
    for item in cfg.get("runtimePaths", []):
        p = Path(item).resolve(strict=True)
        check(p.parent != p and (p.is_file() or p.is_dir()))
        rule(p, kind="subpath" if p.is_dir() else "literal")
    if python:
        d = Path(python).parent
        check(d.name == "bin", "Expected a Python installation bin directory")
        rule(d)
        rule(d.parent / "lib")
        if str(d.parent.parent).endswith("Python.framework/Versions"):
            rule(d.parent / "Resources")
            rule(d.parent / "Python", kind="literal")
    if node:
        (root / "package.json").write_text("{}")
        rule(root / "package.json", kind="literal")
        rule(node, kind="literal")
    if cfg["commands"]:
        policy.append(
            f"(allow network-outbound (remote unix-socket (path {json.dumps(str(bin / 'host.sock'))})))"
        )
    rule(tmp, "allow file-write*")
    for key, m in cfg["mounts"].items():
        if m["writable"]:
            rule(view / key, "allow file-write*")
    for path in cfg["denyWrite"]:
        rule(view / path.lstrip("/"), "deny file-write*")
    return ["/usr/bin/sandbox-exec", "-p", "\n".join(policy)]


def seccomp():
    # Linux classic BPF. Reject foreign ABIs and addressed IPC, including io_uring.
    arch, connect, sendmsg, sendmmsg, sendto = {
        "x86_64": (0xC000003E, 42, 46, 307, 44),
        "aarch64": (0xC00000B7, 203, 211, 269, 206),
    }[platform.machine()]
    deny = (6, 0, 0, 0x50001)
    kill = (6, 0, 0, 0x80000000)
    ops = [
        (32, 0, 0, 4),
        (21, 1, 0, arch),
        kill,
        (32, 0, 0, 0),
        (53, 0, 1, 1 << 30),
        kill,
    ]
    for n in (connect, sendmsg, sendmmsg, 425, 426, 427):
        ops.extend([(21, 0, 1, n), deny])
    ops.append((21, 0, 6, sendto))
    for n in (48, 52):
        ops.extend([(32, 0, 0, n), (21, 1, 0, 0), deny])
    ops.append((6, 0, 0, 0x7FFF0000))
    return b"".join(struct.pack("HBBI", *op) for op in ops)


def linux(root, cfg, node, policy):
    exe = shutil.which("bwrap")
    check(exe, "Bubblewrap required")
    policy.write(seccomp())
    policy.seek(0)
    args = [
        exe,
        "--unshare-all",
        "--die-with-parent",
        "--new-session",
        "--cap-drop",
        "ALL",
        "--dev",
        "/dev",
        "--proc",
        "/proc",
        "--remount-ro",
        "/proc",
    ]
    if size := cfg["limits"].get("scratchBytes"):
        args += ["--size", str(size)]
    args += [
        "--tmpfs",
        "/tmp",
        "--unshare-user",
        "--uid",
        "65534",
        "--gid",
        "65534",
        "--seccomp",
        str(policy.fileno()),
    ]
    for p in (
        "/usr",
        "/bin",
        "/lib",
        "/lib64",
        "/sbin",
        "/etc/ld.so.cache",
        "/etc/alternatives",
        "/etc/fonts",
        "/etc/libreoffice",
    ):
        if os.path.exists(p):
            args += ["--ro-bind", p, p]
    for key, m in cfg["mounts"].items():
        args += [
            "--bind" if m["writable"] else "--ro-bind",
            m["source"] if m["mode"] == "bind" else root / "view" / key,
            "/" + key,
        ]
    if node:
        args += ["--ro-bind", node, "/run/best/node"]
    if cfg["commands"]:
        args += ["--ro-bind", root / "bin", "/run/best/bin"]
    for k, v in cfg["env"].items():
        args += ["--setenv", k, v]
    return args + ["--remount-ro", "/", "--chdir", cfg.get("cwd", "/"), "--"]


def script(cfg, python, node):
    kind = cfg["kind"]
    entry = cfg.get("entry")
    inline = "stdin" in cfg
    if kind == "bash":
        args = ["/bin/bash", "--noprofile", "--norc"] + (
            ["--"] if entry else ["-c", cfg["code"], "bash"] if inline else ["-s", "--"]
        )
    elif kind == "python":
        args = [python, "-I", "-B"] + (
            [
                "-c",
                "import os,runpy,sys;sys.argv.pop(0);p=os.path.abspath(sys.argv[0]);sys.path.insert(0,os.path.dirname(p));runpy.run_path(p,run_name='__main__')",
            ]
            if entry
            else ["-c", cfg["code"]]
            if inline
            else ["-"]
        )
    else:
        check(kind in ("js", "ts"))
        args = [node, "--no-global-search-paths"]
        if kind == "ts":
            args += ["--experimental-strip-types"]
        if not entry:
            args += [
                "--input-type=module-typescript"
                if kind == "ts"
                else "--input-type=module"
            ]
            args += ["--eval", cfg["code"], "--"] if inline else ["-"]
    if entry:
        depth = cfg.get("cwd", "").rstrip("/").count("/")
        args += ["../" * depth + "." + entry]
    return args + cfg["argv"]


class Container:
    def __init__(self, persist):
        self.persist = persist
        self.id = self.key = self.root = None

    def close(self):
        if self.id:
            p = subprocess.run(
                ["docker", "rm", "-f", self.id],
                capture_output=True,
                timeout=15,
                check=False,
            )
            check(
                not p.returncode or b"No such container" in p.stderr,
                "Docker cleanup failed",
            )
            self.id = None
        if self.root:
            shutil.rmtree(self.root)
            self.root = None

    def fingerprint(self, cfg):
        return hashlib.sha256(
            json.dumps(
                [cfg["mounts"], cfg["image"], cfg["limits"], cfg.get("workspaceCache")],
                sort_keys=True,
            ).encode()
        ).digest()

    def command(self, root, cfg, args):
        if not self.id:
            self.id = "best-" + secrets.token_hex(16)
            limits = cfg["limits"]
            user = "65534:65534"
            if (
                not WINDOWS
                and any(m["mode"] == "bind" for m in cfg["mounts"].values())
                and os.geteuid()
                and os.getegid()
            ):
                user = f"{os.geteuid()}:{os.getegid()}"
            launch = [
                "docker",
                "run",
                "-d",
                "--rm",
                "--pull=never",
                "--name",
                self.id,
                "--read-only",
                "--network=none",
                "--cap-drop=ALL",
                "--security-opt=no-new-privileges",
                "--pids-limit=" + str(limits.get("processes", 96)),
                "--memory=" + str(limits.get("memoryBytes", 1 << 30)),
                "--tmpfs",
                "/tmp:rw,nosuid,nodev,size="
                + str(limits.get("scratchBytes", 64 * BLOCK)),
                "--user",
                user,
                "-e",
                "BEST_SANDBOX_WORKSPACE=/workspace",
            ]
            for k in ("TMP", "TMPDIR", "TEMP", "HOME"):
                launch.extend(["-e", k + "=/tmp"])
            for flag, key in (("cpu", "cpuSeconds"), ("fsize", "fileBytes")):
                if n := limits.get(key):
                    launch += ["--ulimit", f"{flag}={n}:{n}"]
            for name, m in cfg["mounts"].items():
                src = Path(m["source"]) if m["mode"] == "bind" else root / "view" / name
                check(not re.search('[,"\r\n]', str(src)))
                if m["mode"] == "sync":
                    for p in [src, *src.rglob("*")]:
                        p.chmod(
                            (0o777 if m["writable"] else 0o755)
                            if p.is_dir()
                            else (0o666 if m["writable"] else 0o444)
                        )
                launch += [
                    "--mount",
                    f"type=bind,source={src},target=/{name}"
                    + ("" if m["writable"] else ",readonly")
                    + (",bind-recursive=disabled" if m["mode"] == "bind" else ""),
                ]
            subprocess.run(
                launch + ["--entrypoint", "/bin/sleep", cfg["image"], "infinity"],
                stdin=-3,
                stdout=-3,
                timeout=30,
                check=True,
            )
        cmd = ["docker", "exec", "-i", "-w", cfg.get("cwd", "/")]
        for k, v in cfg["env"].items():
            cmd += ["-e", k + "=" + v]
        return cmd + [self.id] + args

    def idle(self):
        return (
            len(
                subprocess.check_output(
                    ["docker", "top", self.id], timeout=5
                ).splitlines()
            )
            == 2
        )


def windows_docker_io(proc, source, end, buffers, budget):
    # Windows anonymous pipes are not selectable. Only the Docker CLI uses
    # this path. AppContainer launches have a separate Job Object lifecycle.
    lock = threading.Lock()
    overflow = threading.Event()
    errors = []

    def drain(stream, i):
        try:
            while block := stream.read1(65536):
                with lock:
                    index = i if budget[i] is not None else 0
                    budget[index] -= len(block)
                    if budget[index] < 0:
                        overflow.set()
                        return
                    buffers[i].extend(block)
        except OSError as exc:
            errors.append(exc)

    def write():
        with contextlib.suppress(BrokenPipeError), proc.stdin:
            proc.stdin.write(source.encode())

    threads = [
        threading.Thread(target=drain, args=(stream, i), daemon=True)
        for i, stream in enumerate((proc.stdout, proc.stderr))
    ]
    threads.append(threading.Thread(target=write, daemon=True))
    for thread in threads:
        thread.start()
    try:
        while proc.poll() is None or any(thread.is_alive() for thread in threads):
            check(not stopped.is_set(), "Cancelled")
            if overflow.is_set() or errors:
                break
            if time.monotonic() >= end:
                return True, False
            stopped.wait(0.01)
        if errors:
            raise errors[0]
        return False, overflow.is_set()
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.wait()
        for thread in threads:
            thread.join()


def capture(args, env, cwd, source, cfg, **opts):
    import selectors

    buffers = [bytearray(), bytearray()]
    budget = [cfg["maxOutput"], cfg["limits"].get("stderrBytes")]
    timeout = overflow = False
    end = time.monotonic() + cfg["timeout"]
    proc = subprocess.Popen(
        args,
        env=env,
        cwd=cwd,
        start_new_session=True,
        stdin=-1,
        stdout=-1,
        stderr=-1,
        **opts,
    )
    try:
        if WINDOWS:
            timeout, overflow = windows_docker_io(proc, source, end, buffers, budget)
        else:
            with selectors.DefaultSelector() as poll:
                for i, stream in enumerate((proc.stdout, proc.stderr)):
                    poll.register(stream, selectors.EVENT_READ, i)
                data = memoryview(source.encode())
                if data:
                    os.set_blocking(proc.stdin.fileno(), False)
                    poll.register(proc.stdin, selectors.EVENT_WRITE, 2)
                else:
                    proc.stdin.close()
                while poll.get_map() or proc.poll() is None:
                    check(not stopped.is_set(), "Cancelled")
                    if time.monotonic() >= end:
                        timeout = True
                        break
                    for key, _ in poll.select(0.02):
                        i = key.data
                        if i == 2:
                            try:
                                data = data[os.write(key.fd, data[:65536]) :]
                            except (BrokenPipeError, BlockingIOError) as e:
                                if isinstance(e, BrokenPipeError):
                                    data = b""
                            if not data:
                                poll.unregister(key.fileobj)
                                proc.stdin.close()
                            continue
                        block = os.read(key.fd, 65536)
                        if not block:
                            poll.unregister(key.fileobj)
                            continue
                        index = i if budget[i] is not None else 0
                        budget[index] -= len(block)
                        if budget[index] < 0:
                            overflow = True
                            break
                        buffers[i].extend(block)
                    if overflow:
                        break
    finally:
        if not WINDOWS:
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(proc.pid, signal.SIGKILL)
        if proc.poll() is None:
            proc.kill()
        proc.wait()
        for stream in (proc.stdin, proc.stdout, proc.stderr):
            stream.close()
    return {
        "stdout": buffers[0].decode(errors="replace"),
        "stderr": "Timeout"
        if timeout
        else "Output limit exceeded"
        if overflow
        else buffers[1].decode(errors="replace"),
        "exitCode": 124 if timeout else 1 if overflow else proc.returncode,
        "timedOut": timeout,
        "outputLimited": overflow,
    }


def run(root, cfg, container):
    backend = cfg["backend"]
    mac = backend == "macos"
    docker = backend == "docker"
    limits = cfg["limits"]
    view = root / "view"
    tmp = str(root / "tmp") if mac else "/tmp"
    python = "python3"
    if mac:
        python = shutil.which(cfg.get("python", sys.executable))
        check(python, "Python interpreter not found")
        python = os.path.realpath(python)
    node = None
    if not docker and cfg["kind"] in ("js", "ts"):
        node = shutil.which("node")
        check(node, "JavaScript and TypeScript require node")
        node = os.path.realpath(node)
    args = script(cfg, python, node if mac else "node" if docker else "/run/best/node")
    source = cfg.get("stdin", "" if cfg.get("entry") else cfg["code"])
    if docker:
        return capture(container.command(root, cfg, args), None, root, source, cfg)
    path = (
        str(root / "bin") + ":" + str(Path(python).parent) + ":/usr/bin:/bin"
        if mac
        else "/run/best/bin:/usr/local/bin:/usr/bin:/bin"
    )
    env = {
        "PATH": path,
        "LANG": "C.UTF-8",
        "TMPDIR": tmp,
        "TMP": tmp,
        "TEMP": tmp,
        "HOME": tmp,
        "BEST_SANDBOX_WORKSPACE": str(view / "workspace") if mac else "/workspace",
    }
    if cfg["commands"]:
        commands(root / "bin", cfg, python)
    # Apply hard resource limits to the child only.
    with tempfile.TemporaryFile() as policy:
        if mac:
            check(
                not any(
                    limits.get(k) for k in ("processes", "memoryBytes", "scratchBytes")
                ),
                "macOS cannot enforce requested limits",
            )
            launch = seatbelt(root, cfg, python, node)
            if cfg["env"]:
                launch += ["/usr/bin/env"] + [
                    k + "=" + v for k, v in cfg["env"].items()
                ]
        else:
            launch = linux(root, cfg, node, policy)
        caps = {
            key: limits[field]
            for field, key in (
                ("cpuSeconds", "CPU"),
                ("memoryBytes", "AS"),
                ("processes", "NPROC"),
                ("fileBytes", "FSIZE"),
            )
            if limits.get(field)
        }
        if caps or not mac:
            # Never change limits on the parent that serves commands and mounts.
            boot = """import os,sys,resource,json,ctypes
if sys.platform=="linux" and ctypes.CDLL(None).prctl(38,1,0,0,0)!=0:
    sys.exit("Cannot enforce no_new_privs")
for name,limit in json.loads(sys.argv[1]).items():
    resource.setrlimit(getattr(resource,"RLIMIT_"+name),(limit,limit))
os.execv(sys.argv[2],sys.argv[2:])"""
            launch = [sys.executable, "-IB", "-c", boot, json.dumps(caps), *launch]
        return capture(
            launch + args,
            env,
            view / cfg.get("cwd", "/").lstrip("/") if mac else view,
            source,
            cfg,
            pass_fds=() if mac else (policy.fileno(),),
        )


def execute(cfg, container):
    check(cfg.get("protocol") == 9, "Invalid protocol")
    check(cfg.get("kind") in ("bash", "python", "js", "ts"), "Unknown runtime")
    cfg.setdefault("limits", {})
    cfg.setdefault("argv", [])
    cfg.setdefault("commandFiles", {})
    for key, value in cfg.setdefault("env", {}).items():
        check(
            re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]*", key)
            and key not in RESERVED_ENV
            and not key.startswith(("BEST_SANDBOX_", "LD_", "DYLD_", "PYTHON"))
            and isinstance(value, str)
            and "\0" not in value,
            "Invalid environment",
        )
    check(
        sum(len(k) + len(v.encode("utf-8")) + 2 for k, v in cfg["env"].items())
        <= 65536,
        "Guest environment exceeds 64 KiB",
    )
    backend = cfg["backend"]
    native_windows = WINDOWS and backend in ("winfsp", "projfs")
    if WINDOWS:
        win.validate(cfg, native_windows)
    check(
        native_windows
        or backend == "docker"
        or (backend == "macos" and sys.platform == "darwin")
        or (backend == "linux" and sys.platform == "linux"),
        "Unsupported isolation backend",
    )
    base = temp_root(backend == "docker")
    cache = None
    if token := cfg.get("workspaceCache"):
        check(re.fullmatch(r"[a-fA-F0-9-]{32,36}", token))
        cache = private(base / ("best-work-" + token))
        (cache / ".execution-lease").touch()
        if cfg.get("purgeCache"):
            container.close()
            shutil.rmtree(cache)
            return {"stdout": "", "stderr": "", "exitCode": 0, "timedOut": False}
    mounts = cfg["mounts"]
    limits = cfg["limits"]
    limits["ioChunkBytes"] = min(
        limits.get("ioChunkBytes", 262144), limits.get("ioInflightBytes", 32 * BLOCK)
    )
    count = sum(m["mode"] == "fuse" for m in mounts.values())
    fuse_limits = dict(
        limits,
        mountCacheBytes=limits.get("mountCacheBytes", 8 * BLOCK) // max(1, count),
    )
    for k in ("entry", "cwd"):
        if k not in cfg or (k == "cwd" and cfg[k] == "/"):
            continue
        check(cfg[k].startswith("/"))
        name, _, rel = relative(cfg[k][1:]).partition("/")
        check(name in mounts, "Unknown mount")
        if k == "entry":
            extensions = {
                "bash": (".sh", ".bash"),
                "python": (".py",),
                "ts": (".ts", ".mts", ".cts"),
                "js": (".js", ".mjs", ".cjs"),
            }
            check(
                not cfg["code"] and rel.endswith(extensions[cfg["kind"]]),
                "Invalid script entry",
            )
            mount = mounts[name]
            if mount["mode"] == "sync":
                check(isinstance(mount["files"].get(rel), str), "Missing script entry")
    reuse = container.id and container.key == container.fingerprint(cfg)
    if not reuse:
        container.close()
    root = container.root if reuse else Path(tempfile.mkdtemp(dir=base, prefix="bs-"))
    view = root / "view"
    keep = False
    live = []
    try:
        with contextlib.ExitStack() as stack:
            if not reuse:
                if backend != "docker":
                    (root / ".execution-lease").touch()
                for p in (view, root / "tmp", root / "bin"):
                    p.mkdir()
                if native_windows:
                    sid, grant = stack.enter_context(win.profile(root))
                for key, m in mounts.items():
                    check("/" not in relative(key))
                    p = view / key
                    mode = m["mode"]
                    check(mode == "bind" or "source" not in m, "Invalid bind")
                    if mode == "bind":
                        check(
                            backend in ("linux", "docker")
                            and ("--local-bind" in sys.argv or container.persist)
                            and Path(m["source"]).is_absolute()
                            and Path(m["source"]).resolve(strict=True)
                            == Path(m["source"])
                            and m["source"] != "/",
                            "Invalid bind",
                        )
                        continue
                    if WINDOWS and backend == "winfsp" and mode == "fuse":
                        ops, refs = fuse_service(
                            p, "rw" if m["writable"] else "ro", fuse_limits
                        )
                        # Keep native callback objects alive until unmount completes.
                        stack.callback(lambda keep=refs: None)
                        stack.enter_context(
                            win.winfsp(p, grant(p, m["writable"], False, True), ops)
                        )
                        continue
                    p.mkdir()
                    if native_windows:
                        grant(p, m["writable"], True)
                    if mode == "projfs" and backend == "projfs" and not m["writable"]:
                        stack.enter_context(
                            win.projection(
                                p, callback, limits.get("ioChunkBytes", 262144)
                            )
                        )
                    elif mode == "sync":
                        stage(
                            p, m["files"], cache if key == "workspace" else None, limits
                        )
                    elif mode == "fuse" and backend in ("linux", "macos"):
                        live.append(p)
                        stack.enter_context(fuse(p, m["writable"], fuse_limits))
                    elif mode == "webdav" and backend == "macos" and not m["writable"]:
                        live.append(p)
                        stack.enter_context(
                            webdav(p, limits.get("ioChunkBytes", 262144))
                        )
                    else:
                        raise ValueError("Unsupported live mount: " + mode)
            if cache:
                callback("phase", stage="execute")
            result = (
                win.launch(root, cfg, sid, script, stopped)
                if native_windows
                else run(root, cfg, container)
            )
            if cache:
                callback("phase", stage="collect")
            if container.id and (
                not container.persist
                or result["timedOut"]
                or result["outputLimited"]
                or not container.idle()
            ):
                container.root = None
                container.close()
            if not result["outputLimited"] and (
                result["exitCode"] == 0 or cfg.get("collectOnFailure")
            ):
                trees = result["trees"] = {}
                for key, m in mounts.items():
                    if m["mode"] == "sync" and m["writable"]:
                        trees[key] = collect(
                            view / key,
                            m["files"],
                            cache if key == "workspace" else None,
                            limits,
                        )
                        m["files"] = trees[key]
                if container.id and result["exitCode"] == 0:
                    keep = True
                    container.root = root
                    container.key = container.fingerprint(cfg)
            return result
    finally:
        if not keep:
            container.root = None
            container.close()
            if not any(os.path.ismount(p) for p in live):
                shutil.rmtree(root)


def fuse_service(path, mode, limits):
    """The FUSE 2 ABI through create, in a dedicated single-threaded process."""
    import ctypes as c
    from collections import OrderedDict

    mac = sys.platform == "darwin"
    arm = platform.machine() in ("arm64", "aarch64")
    check(
        platform.machine().lower() in ("arm64", "aarch64", "x86_64", "amd64")
        and c.sizeof(c.c_void_p) == 8
    )
    if not WINDOWS:
        lib = c.CDLL("/usr/local/lib/libfuse.2.dylib" if mac else "libfuse.so.2")
    ptr, string, number, off = c.c_void_p, c.c_char_p, c.c_int, c.c_int64
    slots = (ptr * 33)()
    hooks = []
    prefix = "/" + Path(path).name
    chunk = limits.get("ioChunkBytes", 262144)
    capacity = limits.get("mountCacheBytes", 8 * BLOCK) if mode == "ro" else 0
    ttl = limits.get("cacheTtlMs", 2000) / 1000
    cache = OrderedDict()
    used = 0

    def rpc(method, p, **params):
        check(mode == "rw" or method in ("list", "stat", "read"))
        return callback("volume", method=method, path=prefix + p, **params)

    def hook(slot, *types):
        def wrap(fn):
            @c.CFUNCTYPE(number, string, *types)
            def call(raw, *args):
                try:
                    p = raw.decode()
                    if p != "/":
                        relative(p[1:])
                    return fn(p, *args)
                except Exception:  # noqa: BLE001 - ctypes callbacks must always return an errno.
                    return -2

            hooks.append(call)
            slots[slot] = c.cast(call, ptr)
            return fn

        return wrap

    def remember(p, info):
        nonlocal used
        cost = 320 + len(p.encode())
        if (
            not ttl
            or cost > capacity
            or not info.get("dir")
            and info.get("size") is None
        ):
            return
        if p in cache:
            used -= cache.pop(p)[0]
        while used + cost > capacity:
            used -= cache.popitem(last=False)[1][0]
        cache[p] = (cost, time.monotonic() + ttl, info)
        used += cost

    @hook(0, ptr)
    def getattr_file(p, out):
        entry = cache.get(p)
        if entry and entry[1] > time.monotonic():
            info = entry[2]
            cache.move_to_end(p)
        else:
            info = {"dir": True} if p == "/" else rpc("stat", p)
        directory = info.get("dir")
        perms = (0o40555 if directory else 0o100444) | (0o222 if mode == "rw" else 0)
        if WINDOWS:
            buf = bytearray(128)
            struct.pack_into("IH", buf, 16, perms, 1)
            struct.pack_into("q", buf, 40, 0 if directory else info["size"])
            c.memmove(out, bytes(buf), 128)
            return 0
        buf = bytearray(144 if mac or not arm else 128)
        # struct stat offsets on Darwin, Linux arm64 and Linux x86-64.
        if mac:
            struct.pack_into("HH", buf, 4, perms, 1)
        elif arm:
            struct.pack_into("II", buf, 16, perms, 1)
        else:
            struct.pack_into("QI", buf, 16, 1, perms)
        struct.pack_into(
            "II", buf, 16 if mac else 24 if arm else 28, os.getuid(), os.getgid()
        )
        struct.pack_into("q", buf, 96 if mac else 48, 0 if directory else info["size"])
        c.memmove(out, bytes(buf), len(buf))
        return 0

    fill_type = c.CFUNCTYPE(number, ptr, string, ptr, off)

    @hook(26, ptr, fill_type, off, ptr)
    def listing(p, buf, fill, offset, fi):
        for i in range(offset, 2):
            if fill(buf, (b".", b"..")[i], None, i + 1):
                return 0
        start = max(0, offset - 2)
        while True:
            page = rpc("list", p, offset=start, details=False)
            length = len(page["entries"])
            check(
                length <= limits.get("directoryPageEntries", 256)
                and start + length <= limits.get("volumeEntries", 100000),
                "Directory budget exceeded",
            )
            for item in page["entries"]:
                name = relative(item["name"])
                check("/" not in name)
                if fill(buf, name.encode(), None, start + 3):
                    return 0
                remember(
                    p.rstrip("/") + "/" + name,
                    {"dir": item["type"] == "directory", "size": item.get("size")},
                )
                start += 1
            if page["next"] is None:
                return 0
            check(page["next"] == start and page["entries"])

    @hook(15, ptr, c.c_size_t, off, ptr)
    def read(p, buf, n, offset, fi):
        total = 0
        while total < n:
            length = min(n - total, chunk)
            data = base64.b64decode(
                rpc("read", p, offset=offset + total, length=length), validate=True
            )
            check(len(data) <= length)
            c.memmove(buf + total, data, len(data))
            total += len(data)
            if len(data) < length:
                break
        return total

    @hook(16, ptr, c.c_size_t, off, ptr)
    def write(p, buf, n, offset, fi):
        for i in range(0, n, chunk):
            data = c.string_at(buf + i, min(n - i, chunk))
            rpc("write", p, offset=offset + i, data=base64.b64encode(data).decode())
        return n

    for idx, method, types in [
        (4, "mkdir", [number]),
        (5, "unlink", []),
        (6, "rmdir", []),
        (32, "create", [number, ptr]),
    ]:

        def operation(p, *args, m=method):
            rpc(m, p)
            return 0

        hook(idx, *types)(operation)

    @hook(8, string)
    def rename(p, to):
        rpc("rename", p, to=prefix + to.decode())
        return 0

    @hook(12, off)
    def truncate(p, size):
        rpc("truncate", p, size=size)
        return 0

    if WINDOWS:
        hook(14, ptr)(lambda p, fi: 0)
        return slots, hooks
    options = (
        mode
        + ",attr_timeout=0,entry_timeout=0"
        + (",backend=fskit,local,nobrowse" if mac else "")
    )
    argv = [item.encode() for item in ("best-sandbox", "-f", "-s", "-o", options, path)]
    main = lib.fuse_main_real
    main.argtypes = [number, c.POINTER(string), ptr, c.c_size_t, ptr]
    check(
        main(len(argv), (string * 7)(*argv, None), slots, c.sizeof(slots), None) == 0,
        "FUSE failed",
    )


@contextlib.contextmanager
def fuse(path, writable, limits):
    dev = path.stat().st_dev
    worker = subprocess.Popen(
        [
            sys.executable,
            "-IB",
            __file__,
            "--fuse",
            str(path),
            "rw" if writable else "ro",
            json.dumps(limits),
        ],
        stdin=-1,
        stdout=-1,
    )

    def serve():
        for line in worker.stdout:
            try:
                frame = json.loads(line)
                check(isinstance(frame, dict) and frame.pop("op") == "volume")
                response = {"value": callback("volume", **frame)}
            except REQUEST_ERRORS:
                response = {"error": True}
            try:
                worker.stdin.write(json.dumps(response).encode() + b"\n")
                worker.stdin.flush()
            except OSError:
                break

    threading.Thread(target=serve, daemon=True).start()
    try:
        deadline = time.monotonic() + 8
        while path.stat().st_dev == dev:
            check(
                worker.poll() is None
                and not stopped.is_set()
                and time.monotonic() < deadline,
                "FUSE unavailable",
            )
            time.sleep(0.025)
        yield
    finally:
        try:
            if path.stat().st_dev != dev:
                args = (
                    ["/sbin/umount", "-f"]
                    if sys.platform == "darwin"
                    else [shutil.which("fusermount") or "fusermount3", "-u"]
                )
                subprocess.run(
                    [*args, path], stdin=-3, stdout=-3, check=True, timeout=5
                )
        finally:
            worker.kill()
            worker.wait()


def main():
    if sys.argv[1:2] == ["--fuse"]:
        return fuse_service(sys.argv[2], sys.argv[3], json.loads(sys.argv[4]))
    if WINDOWS:
        sys.stdout.reconfigure(encoding="utf-8")

        # Anonymous pipes cannot be polled with select on Windows. A single
        # reader handles callbacks and subsequent persistent Docker calls.
        def receive():
            pending = bytearray()
            try:
                while part := os.read(0, 65536):
                    pending.extend(part)
                    check(len(pending) <= 64 * BLOCK)
                    while b"\n" in pending:
                        item, _, pending = pending.partition(b"\n")
                        inbox.put(item + b"\n")
            finally:
                stopped.set()
                inbox.put(b"")

        threading.Thread(target=receive, daemon=True).start()
    os.umask(0o077)
    signal.signal(signal.SIGTERM, lambda *_: stopped.set())
    container = Container("--docker-session" in sys.argv)
    try:
        while not stopped.is_set():
            line = inbox.get() if WINDOWS else sys.stdin.buffer.readline(64 * BLOCK)
            if not line:
                break
            check(line.endswith(b"\n"))
            cfg = json.loads(line)
            send({"result": execute(cfg, container)})
            if not container.persist:
                break
    finally:
        container.close()


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        raise SystemExit(str(error)) from error
