"""One invocation, one disposable view. The only input is a versioned frame on stdin."""

import base64
import contextlib
import errno
import json
import os
import re
import selectors
import shutil
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from collections.abc import Mapping
from pathlib import Path

BUDGET = 32 * 1024 * 1024
LOCK = threading.Lock()


# Also used by the Python SDK. The worker must remain a standalone script.
_RESERVED = {
    "PATH",
    "HOME",
    "TMPDIR",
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
_PREFIXES = ("BEST_SANDBOX_", "LD_", "DYLD_", "PYTHON")


def guest_env(*layers):
    """Validate every layer and copy the effective guest variables, never the host environment."""
    merged = {}
    for layer in layers:
        if not isinstance(layer, Mapping):
            raise TypeError("Expected an environment mapping")
        for key, value in layer.items():
            if (
                not isinstance(key, str)
                or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key)
                or key in _RESERVED
                or key.startswith(_PREFIXES)
            ):
                raise ValueError("Invalid or reserved environment variable name")
            if not isinstance(value, str) or "\0" in value:
                raise ValueError("Expected an environment string without NUL")
            if re.search(r"[\ud800-\udfff]", value):
                raise ValueError("Invalid Unicode in environment variable")
            merged[key] = value
    if sum(len(k) + len(v.encode("utf-8")) + 2 for k, v in merged.items()) > 65536:
        raise ValueError("Guest environment exceeds 64 KiB")
    return merged


def send(data):
    print(json.dumps(data, separators=(",", ":")), flush=True)


def request(op, **data):
    """Serialize the request and its reply together because callbacks share one pair of pipes."""
    with LOCK:
        send(dict(op=op, **data))
        reply = json.loads(sys.stdin.buffer.readline(48 * 1024 * 1024))
        if "error" in reply:
            raise PermissionError("Host refused operation")
        return reply["value"]


CLIENT = """#!/usr/bin/env python3
import os,sys,socket,json
with socket.socket(socket.AF_UNIX) as s:
    s.connect(os.path.join(os.path.dirname(os.path.realpath(__file__)),'host.sock'))
    s.sendall(json.dumps([os.path.basename(sys.argv[0]),sys.argv[1:]]).encode())
    s.shutdown(socket.SHUT_WR)
    r=json.load(s.makefile())
    sys.stdout.write(r['stdout'])
    sys.stderr.write(r['stderr'])
    sys.exit(r['exitCode'])
"""


def listen(server):
    """Forward command names and arguments only. The SDK resolves the actual host callback."""
    while True:
        try:
            c, _ = server.accept()
        except OSError:
            return
        with c:
            c.settimeout(30)
            try:
                name, args = json.loads(c.makefile("rb").read(262145))
                response = request("command", name=name, args=args)
            except (OSError, ValueError, TypeError, KeyError, RecursionError):
                response = {"stdout": "", "stderr": "Command failed\n", "exitCode": 1}
            with contextlib.suppress(OSError):
                c.sendall(json.dumps(response).encode())


@contextlib.contextmanager
def live(name, path, writable):
    """Mount an on-demand service volume for this invocation and unmount it before cleanup."""
    from fuse import FUSE, FuseOSError, Operations

    ready = threading.Event()

    class View(Operations):
        def init(self, root):
            ready.set()

        def call(self, method, p, **kw):
            try:
                return request("volume", method=method, path="/" + name + p, **kw)
            except PermissionError:
                raise FuseOSError(errno.ENOENT)

        def getattr(self, p, fh=None):
            info = self.call("stat", p) if p != "/" else {"dir": True}
            mode = stat.S_IFDIR | 0o555 if info.get("dir") else stat.S_IFREG | 0o444
            return {
                "st_mode": mode | (0o222 if writable else 0),
                "st_size": info.get("size") or 0,
                "st_nlink": 1,
                "st_uid": os.getuid(),
                "st_gid": os.getgid(),
            }

        def readdir(self, p, fh):
            return [".", ".."] + [x.rstrip("/") for x in self.call("list", p)]

        def read(self, p, size, offset, fh):
            return base64.b64decode(self.call("read", p, offset=offset, length=size))

        def truncate(self, p, length, fh=None):
            self.call("truncate", p, size=length)

        def create(self, p, mode, fi=None):
            self.call("create", p)
            return 0

        def write(self, p, data, offset, fh):
            self.call("write", p, offset=offset, data=base64.b64encode(data).decode())
            return len(data)

        def mkdir(self, p, mode):
            self.call("mkdir", p)

        def rmdir(self, p):
            self.call("rmdir", p)

        def unlink(self, p):
            self.call("unlink", p)

        def rename(self, p, new):
            self.call("rename", p, to="/" + name + new)

    opts = {
        "ro": not writable,
        "foreground": True,
        "nothreads": True,
        "attr_timeout": 0,
        "entry_timeout": 0,
    }
    if sys.platform == "darwin":
        opts.update(backend="fskit", local=True, nobrowse=True)
    th = threading.Thread(
        target=FUSE, args=(View(), str(path)), kwargs=opts, daemon=True
    )
    th.start()
    try:
        for _ in range(160):
            if ready.wait(0.05):
                if os.path.ismount(path):
                    break
                time.sleep(0.05)
            if not th.is_alive():
                raise RuntimeError("FUSE unavailable")
        else:
            raise TimeoutError("Mount timeout")
        yield
    finally:
        if ready.is_set():
            cmd = (
                ["/sbin/umount", str(path)]
                if sys.platform == "darwin"
                else [shutil.which("fusermount3") or "fusermount", "-u", str(path)]
            )
            subprocess.run(cmd, check=True, timeout=8)
        th.join(3)


def seatbelt(view, tmp, commands, writable, denied, node=None):
    q = lambda p: json.dumps(str(p), ensure_ascii=False)
    program = [
        "(version 1)",
        "(deny default)",
        '(allow file-read* (literal "/"))(allow process-exec process-fork sysctl-read file-read-metadata)',
        "(allow signal (target same-sandbox))",
        '(allow file-write* (literal "/dev/null"))',
    ]
    for folder in [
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
        Path(sys.base_prefix).resolve(),
        Path(sys.executable).resolve(),
        view,
        tmp,
    ]:
        program.append("(allow file-read* (subpath " + q(folder) + "))")
    if node:
        program.append("(allow file-read* (literal " + q(node) + "))")
    if commands:
        program.append("(allow file-read* (subpath " + q(commands) + "))")
        program.append(
            "(allow network-outbound (remote unix-socket (path "
            + q(commands / "host.sock")
            + ")))"
        )
    for p in [tmp, *[view / n for n in writable]]:
        program.append("(allow file-write* (subpath " + q(p) + "))")
    for path in denied:
        program.append(
            "(deny file-write* (subpath " + q(view / path.lstrip("/")) + "))"
        )
    return ["/usr/bin/sandbox-exec", "-p", "\n".join(program)]


def linux(view, commands, writable, variables, node=None):
    argv = [
        "bwrap",
        "--unshare-all",
        "--die-with-parent",
        "--new-session",
        "--cap-drop",
        "ALL",
        "--dev",
        "/dev",
        "--tmpfs",
        "/tmp",
    ]
    for p in [
        "/usr",
        "/bin",
        "/lib",
        "/lib64",
        "/sbin",
        "/etc/ld.so.cache",
        "/etc/alternatives",
    ]:
        if os.path.exists(p):
            argv += ["--ro-bind", p, p]
    for p in view.iterdir():
        argv += ["--bind" if p.name in writable else "--ro-bind", str(p), "/" + p.name]
    if node:
        argv += ["--ro-bind", str(node), "/run/best/node"]
    if commands:
        argv += ["--ro-bind", str(commands), "/run/best/bin"]
    for key, value in variables.items():
        argv += ["--setenv", key, value]
    return argv + ["--remount-ro", "/", "--chdir", "/", "--"]


def run(argv, cwd, env, code, limit, deadline):
    """Drain both output pipes concurrently and stop the process group when the budget expires."""
    proc = subprocess.Popen(
        argv,
        cwd=cwd,
        env=env,
        stdin=code,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
    )
    buffers = [bytearray(), bytearray()]
    status = None
    try:
        with selectors.DefaultSelector() as sel:
            for i, f in enumerate([proc.stdout, proc.stderr]):
                sel.register(f, selectors.EVENT_READ, i)
            while sel.get_map():
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError
                for k, _ in sel.select(remaining):
                    b = os.read(k.fd, 65536)
                    if not b:
                        sel.unregister(k.fd)
                        continue
                    if len(b) > limit:
                        raise OverflowError
                    buffers[k.data].extend(b)
                    limit -= len(b)
        status = proc.wait(timeout=max(0.001, deadline - time.monotonic()))
    except (TimeoutError, subprocess.TimeoutExpired):
        status = 124
        buffers[1] = b"Timeout"
    except OverflowError:
        status = 1
        buffers[1] = b"Output limit exceeded"
    finally:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(proc.pid, signal.SIGKILL)
        proc.wait()
    return {
        "stdout": buffers[0].decode(errors="replace"),
        "stderr": buffers[1].decode(errors="replace"),
        "exitCode": status,
        "timedOut": status == 124,
    }


def collect(root):
    """Read a bounded staged tree and reject entries that cannot be represented as files or directories."""
    if not stat.S_ISDIR(root.lstat().st_mode):
        raise ValueError("Mount root was replaced")
    data = {}
    total = 0

    def walk(path):
        nonlocal total
        for file in path.iterdir():
            if len(data) >= 4096:
                raise ValueError("Too many files")
            name = file.relative_to(root).as_posix()
            mode = file.lstat().st_mode
            if stat.S_ISDIR(mode):
                data[name] = None
                walk(file)
            elif stat.S_ISREG(mode) and file.lstat().st_nlink == 1:
                with open(
                    file, "rb", opener=lambda p, f: os.open(p, f | os.O_NOFOLLOW)
                ) as f:
                    raw = f.read(BUDGET - total + 1)
                total += len(raw)
                if total > BUDGET:
                    raise ValueError("Workspace too large")
                data[name] = base64.b64encode(raw).decode()
            else:
                raise ValueError("Unsupported file type")

    walk(root)
    return data


def execute(cfg):
    """Assemble a disposable filesystem view and an explicit guest environment for one command."""
    kind = cfg["backend"]
    node = None
    match cfg["protocol"], cfg["kind"]:
        case 1, "bash":
            exe = ["/bin/bash", "--noprofile", "--norc", "-s"]
        case 1, "python":
            exe = ["python3", "-I", "-B", "-"]
        case 2, "js":
            binary = "node"
            if kind != "docker":
                # Resolve on the execution machine before mounting any guest files.
                search = os.pathsep.join(
                    p for p in os.get_exec_path() if os.path.isabs(p)
                )
                found = shutil.which("node", path=search)
                if not found:
                    raise RuntimeError("JavaScript requires node on the runner PATH")
                node = Path(found).resolve(strict=True)
                binary = str(node) if kind == "macos" else "/run/best/node"
            exe = [binary, "--no-global-search-paths", "--input-type=module", "-"]
        case _:
            raise ValueError("Incompatible protocol or unknown runtime")
    variables = guest_env(cfg.get("env", {}))
    deadline = time.monotonic() + cfg["timeout"]
    docker_name = "best-" + uuid.uuid4().hex
    with contextlib.ExitStack() as stack:
        root = Path(
            stack.enter_context(
                tempfile.TemporaryDirectory(
                    prefix="bs-",
                    dir=str(Path.home())
                    if kind == "docker" and sys.platform == "darwin"
                    else "/tmp",
                )
            )
        ).resolve()
        tmp = root / "tmp"
        view = root / "view"
        tmp.mkdir()
        view.mkdir()
        live_names = cfg["live"]
        writable = cfg["writable"]
        for name, tree in cfg["trees"].items():
            dest = view / name
            dest.mkdir()
            if name in live_names:
                stack.enter_context(live(name, dest, name in writable))
                continue
            for rel, content in tree.items():
                if rel.startswith("/") or ".." in rel.split("/"):
                    raise ValueError("Invalid path")
                p = dest / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                if content is None:
                    p.mkdir(exist_ok=True)
                else:
                    with p.open("xb") as dest_file:
                        dest_file.write(base64.b64decode(content, validate=True))
        commands = None
        if cfg["commands"]:
            commands = root / "bin"
            commands.mkdir()
            for name in cfg["commands"]:
                p = commands / name
                p.write_text(CLIENT)
                p.chmod(0o555)
            server = stack.enter_context(socket.socket(socket.AF_UNIX))
            server.bind(str(commands / "host.sock"))
            (commands / "host.sock").chmod(0o666)
            server.listen()
            threading.Thread(target=listen, args=(server,), daemon=True).start()
        env = {
            "HOME": "/tmp",
            "TMPDIR": "/tmp",
            "PATH": "/run/best/bin:/usr/local/bin:/usr/bin:/bin",
            "LANG": "C.UTF-8",
            "BEST_SANDBOX_WORKSPACE": "/workspace",
        }
        cwd = view
        if kind == "macos":
            prefix = Path(sys.executable).resolve().parent
            env.update(
                PATH=f"{commands or prefix}:{prefix}:/usr/bin:/bin",
                HOME=str(tmp),
                TMPDIR=str(tmp),
                BEST_SANDBOX_WORKSPACE=str(view / "workspace"),
            )
            if cfg["kind"] == "python":
                exe[0] = str(Path(sys.executable).resolve())
            # Pass literals to the guest, never through shell expansion or the host launcher's environment.
            if variables:
                exe = [
                    "/usr/bin/env",
                    *(f"{k}={v}" for k, v in variables.items()),
                    *exe,
                ]
            argv = seatbelt(view, tmp, commands, writable, cfg["denyWrite"], node) + exe
        elif kind == "linux":
            argv = linux(view, commands, writable, variables, node) + exe
        elif kind == "docker":
            argv = [
                "docker",
                "run",
                "-i",
                "--rm",
                "--pull=never",
                "--name",
                docker_name,
                "--read-only",
                "--network=none",
                "--cap-drop=ALL",
                "--security-opt=no-new-privileges",
                "--pids-limit=96",
                "--memory=1g",
                "--tmpfs",
                "/tmp:rw,nosuid,nodev,size=64m",
                "--user",
                "65534:65534",
                "-e",
                "BEST_SANDBOX_WORKSPACE=/workspace",
            ]
            for key, value in variables.items():
                argv += ["--env", f"{key}={value}"]
            for p in view.iterdir():
                if p.name in writable:
                    for x in [p, *p.rglob("*")]:
                        x.chmod(0o777 if x.is_dir() else 0o666)
                argv += [
                    "--mount",
                    "type=bind,source="
                    + str(p)
                    + ",target=/"
                    + p.name
                    + ("" if p.name in writable else ",readonly"),
                ]
            if cfg["kind"] == "js":
                argv += ["--workdir", "/"]
            argv += ["--entrypoint", exe[0], cfg["image"], *exe[1:]]
            env = {
                k: v
                for k, v in os.environ.items()
                if k
                in ("PATH", "HOME", "DOCKER_HOST", "DOCKER_CONTEXT", "DOCKER_CONFIG")
            }
        else:
            raise ValueError("Unknown runtime")
        with tempfile.TemporaryFile() as f:
            f.write(cfg["code"].encode())
            f.seek(0)
            try:
                result = run(argv, cwd, env, f, cfg["maxOutput"], deadline)
            finally:
                if kind == "docker":
                    subprocess.run(
                        ["docker", "rm", "-f", docker_name],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        check=False,
                        timeout=10,
                    )
        result["trees"] = (
            {n: collect(view / n) for n in writable if n not in live_names}
            if not result["exitCode"]
            else {}
        )
        return result


if __name__ == "__main__":

    def stop(*args):
        raise SystemExit(130)

    signal.signal(signal.SIGTERM, stop)
    try:
        send(
            {"result": execute(json.loads(sys.stdin.buffer.readline(64 * 1024 * 1024)))}
        )
    except Exception as e:
        print(type(e).__name__ + ": " + str(e)[:200], file=sys.stderr)
        raise SystemExit(1) from e
