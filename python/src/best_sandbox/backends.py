"""Native host transports. Guest programs receive no host credentials."""

from __future__ import annotations

import asyncio
import contextlib
import inspect
import json
import os
import re
import sys
import tempfile
import uuid
from pathlib import Path
from typing import Literal
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, build_opener

from ._guest import prepare as _prepare_guest
from ._limit_values import _DEFAULT_LIMITS
from .volumes import _NoRedirect

_GUEST = "best-sandbox-runner"


def _runner():
    name = _GUEST + (".exe" if sys.platform == "win32" else "")
    package = Path(__file__).resolve().parent
    binary = package / "_runtime" / name
    if binary.is_file():
        return binary
    # Hatch builds the same Rust target when installing this workspace editable.
    crate = package.parent.parent.parent / "runtime"
    local = crate / "target/release" / name
    if (crate / "Cargo.toml").is_file() and local.is_file():
        return local
    raise RuntimeError(
        "Missing native best-sandbox-runner. Install the matching wheel or build runtime/Cargo.toml."
    )


def _wire(obj):
    return json.dumps(obj, separators=(",", ":")).encode() + b"\n"


async def _reply(dispatch, frame):
    # Never pass host error text or oversized callback data to guest code.
    with contextlib.suppress(Exception):
        data = _wire({"value": await dispatch(frame)})
        if len(data) < 4 * 1024 * 1024:
            return data
    return b'{"error":true}\n'


class _RunnerPipe:
    """One serialized pipe per handle. A broken exchange is never retried."""

    def __init__(self, argv, *, persistent=False, stop_on_eof=False):
        self.argv = argv
        self.persistent = persistent
        self.stop_on_eof = stop_on_eof or persistent
        self.proc = None

    @staticmethod
    async def _diagnostics(stream):
        prefix = bytearray()
        while chunk := await stream.read(8192):
            prefix.extend(chunk[: 8192 - len(prefix)])
        return prefix

    async def run(self, config, dispatch):
        if self.proc is None:
            self.proc = await asyncio.create_subprocess_exec(
                *self.argv, stdin=-1, stdout=-1, stderr=-1, limit=64 * 1024 * 1024
            )
            self.errors = asyncio.create_task(self._diagnostics(self.proc.stderr))
        proc = self.proc
        keep = False
        try:
            proc.stdin.write(_wire(config))
            await proc.stdin.drain()
            while line := await proc.stdout.readline():
                msg = json.loads(line)
                if "result" in msg:
                    if self.persistent:
                        keep = True
                    elif await proc.wait():
                        break
                    return msg["result"]
                proc.stdin.write(await _reply(dispatch, msg))
                await proc.stdin.drain()
            await proc.wait()
            raise RuntimeError(
                "Runtime failed: " + (await self.errors).decode(errors="replace")[:300]
            )
        finally:
            if not keep:
                await self.close(check=False)

    async def close(self, *, check=True):
        proc, self.proc = self.proc, None
        if proc is None:
            return
        if proc.returncode is None:
            if not self.stop_on_eof:
                with contextlib.suppress(ProcessLookupError):
                    proc.terminate()
            # SIGTERM sets the stop flag but cannot wake a blocking callback
            # read. Send EOF before waiting so the Runner can drop its view.
            proc.stdin.close()
            try:
                await asyncio.wait_for(proc.wait(), 4)
            except TimeoutError:
                with contextlib.suppress(ProcessLookupError):
                    proc.kill()
                await proc.wait()
        proc.stdin.close()
        self.errors.cancel()
        if check and self.persistent and proc.returncode != 0:
            raise RuntimeError("Docker session cleanup could not be confirmed")


async def _process(argv, config, dispatch, *, stop_on_eof=False):
    return await _RunnerPipe(argv, stop_on_eof=stop_on_eof).run(config, dispatch)


class SandboxBackend:
    """Open a session-scoped execution handle and release any retained resources on close."""

    name = "custom"
    volume_mode = "sync"
    supports_network = False
    supports_commands = True
    supports_incremental = True
    read_only_fuse = False

    async def open(self, scope):
        raise NotImplementedError

    async def close(self):
        pass


class CustomBackend(SandboxBackend):
    """Wrap a trusted execution factory. The provider must enforce the capabilities it advertises."""

    def __init__(
        self, opener, *, name="custom", supports_commands=True, supports_network=False
    ):
        self.name, self._opener = name, opener
        self.supports_network, self.supports_commands = (
            supports_network,
            supports_commands,
        )

    async def open(self, scope):
        return await self._opener(scope)


class _Execution:
    def __init__(self, instance_id, run, close=None):
        self.instance_id, self.run, self._release = instance_id, run, close

    async def close(self):
        if self._release:
            await self._release()


class _Local(SandboxBackend):
    def __init__(self, *, volume_mode="sync"):
        if volume_mode not in ("sync", "fuse") and not (
            self.name == "macos" and volume_mode == "webdav"
        ):
            raise ValueError("Invalid volume mode")
        self.volume_mode = volume_mode

    async def open(self, scope):
        if self.name != {"linux": "linux", "darwin": "macos"}.get(sys.platform):
            raise RuntimeError("Wrong host platform")

        async def run(cfg, dispatch):
            return await _local_pipe(cfg).run(
                {
                    **cfg,
                    "backend": self.name,
                    **(
                        {"python": str(self.python), "runtimePaths": self.runtime_paths}
                        if isinstance(self, MacOSSandboxBackend)
                        else {}
                    ),
                },
                dispatch,
            )

        return _Execution(scope.sandbox_id, run)


def _local_pipe(cfg):
    args = [str(_runner())]
    if any(m["mode"] == "bind" for m in cfg["mounts"].values()):
        args.append("--local-bind")
    return _RunnerPipe(args)


class MacOSSandboxBackend(_Local):
    """Use Seatbelt with read-only WebDAV service mounts by default and staged writes."""

    name = "macos"
    read_only_fuse = True

    def __init__(
        self, *, volume_mode="webdav", python=sys.executable, runtime_paths=()
    ):
        super().__init__(volume_mode=volume_mode)
        self.python = python
        if (
            not isinstance(runtime_paths, (tuple, list))
            or len(runtime_paths) > 32
            or not all(
                isinstance(item, str) and item.startswith("/") and item != "/"
                for item in runtime_paths
            )
        ):
            raise ValueError("Expected absolute macOS runtime paths")
        self.runtime_paths = tuple(runtime_paths)


class LinuxSandboxBackend(_Local):
    """Run through Bubblewrap. Service mounts default to FUSE, while the workspace stays staged."""

    name = "linux"

    def __init__(self, *, volume_mode="fuse"):
        super().__init__(volume_mode=volume_mode)


class WSLBackend(SandboxBackend):
    """Run the Linux worker in a WSL2 distribution via wsl.exe, without a shell."""

    name = "wsl"

    def __init__(self, *, distribution: str | None = None, volume_mode="fuse"):
        if distribution is not None and (
            not isinstance(distribution, str)
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_. -]{0,127}", distribution)
            or distribution.endswith(" ")
        ):
            raise ValueError("Invalid WSL distribution")
        if volume_mode not in ("sync", "fuse"):
            raise ValueError("Invalid volume mode")
        self.distribution = distribution
        self.volume_mode = volume_mode

    async def open(self, scope):
        if sys.platform != "win32":
            raise RuntimeError("WSLBackend requires a Windows host")
        argv = [str(Path(os.environ["SystemRoot"]) / "System32" / "wsl.exe")]
        if self.distribution:
            argv.extend(["--distribution", self.distribution])
        argv.extend(
            ["--cd", "/", "--exec", "/usr/local/bin/best-sandbox-runner", "--wsl2"]
        )

        async def run(cfg, dispatch):
            return await _process(
                argv, {**cfg, "backend": "linux"}, dispatch, stop_on_eof=True
            )

        return _Execution(scope.sandbox_id, run)


def _windows_options(volume_mode, live_mode, python):
    if volume_mode not in ("sync", live_mode):
        raise ValueError("Invalid volume mode")
    if python is not None and (
        not isinstance(python, str) or not python or "\0" in python
    ):
        raise ValueError("Invalid Python executable")


def _windows_execution(backend, scope):
    if sys.platform != "win32":
        raise RuntimeError(f"{type(backend).__name__} requires a Windows host")

    async def run(cfg, dispatch):
        return await _process(
            [str(_runner())],
            {**cfg, "backend": backend.name, "python": backend.python},
            dispatch,
            stop_on_eof=True,
        )

    return _Execution(scope.sandbox_id, run)


class ProjFSBackend(SandboxBackend):
    """Run in Windows AppContainer with read-only ProjFS service volumes and staged writes."""

    name = "projfs"
    supports_commands = False

    def __init__(self, *, volume_mode="projfs", python: str | None = None):
        _windows_options(volume_mode, "projfs", python)
        self.volume_mode = volume_mode
        self.python = python

    async def open(self, scope):
        return _windows_execution(self, scope)


class WinFspBackend(SandboxBackend):
    """Run native Windows programs in AppContainer with WinFsp service mounts."""

    name = "winfsp"
    supports_commands = False

    def __init__(self, *, volume_mode="fuse", python: str | None = None):
        _windows_options(volume_mode, "fuse", python)
        self.volume_mode = volume_mode
        self.python = python

    async def open(self, scope):
        return _windows_execution(self, scope)


class DockerSandboxBackend(SandboxBackend):
    """Use a preloaded local container image with no network or host command callbacks."""

    name = "docker"
    supports_commands = False

    def __init__(
        self, image: str, *, lifecycle: Literal["execution", "session"] = "execution"
    ):
        if lifecycle not in ("execution", "session"):
            raise ValueError("Invalid Docker lifecycle")
        self.lifecycle = lifecycle
        if not re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9./_:@-]+", image):
            raise ValueError("Invalid image")
        self.image = image

    async def open(self, scope):
        pipe = (
            _RunnerPipe([str(_runner()), "--docker-session"], persistent=True)
            if self.lifecycle == "session"
            else None
        )

        async def run(cfg, dispatch):
            return await (pipe or _local_pipe(cfg)).run(
                {**cfg, "backend": self.name, "image": self.image}, dispatch
            )

        return _Execution(scope.sandbox_id, run, pipe.close if pipe else None)


def _platform_backend():
    if sys.platform == "linux":
        return LinuxSandboxBackend
    if sys.platform == "darwin":
        return MacOSSandboxBackend
    if sys.platform == "win32":
        return WSLBackend
    raise RuntimeError("Unsupported host platform")


def local_backend(**kwargs):
    """Select Seatbelt on macOS, Bubblewrap on Linux or WSL2 on Windows."""
    return _platform_backend()(**kwargs)


class MicroVMBackend(SandboxBackend):
    """Connect to an already provisioned Linux guest over SSH. The caller owns the VM lifecycle."""

    name = "microvm"

    def __init__(
        self, host, *, identity_file=None, port=None, ssh="ssh", volume_mode="sync"
    ):
        if not re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9._@:-]*", host) or (
            port is not None and (type(port) is not int or not 1 <= port <= 65535)
        ):
            raise ValueError("Invalid SSH destination")
        if volume_mode not in ("sync", "fuse"):
            raise ValueError("Invalid volume mode")
        self.host = host
        self.volume_mode = volume_mode
        self._args = [
            ssh,
            "-T",
            "-o",
            "BatchMode=yes",
            "-o",
            "StrictHostKeyChecking=yes",
            "-o",
            "ForwardAgent=no",
        ]
        if port is not None:
            self._args += ["-p", str(port)]
        if identity_file:
            self._args += ["-i", str(identity_file)]

    async def open(self, scope):
        async def exchange(command, payload):
            proc = await asyncio.create_subprocess_exec(
                *self._args,
                self.host,
                command,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
            )
            try:
                out, _ = await proc.communicate(payload.encode("ascii"))
            finally:
                if proc.returncode is None:
                    proc.kill()
                    await proc.wait()
            if proc.returncode or len(out) > 1024:
                raise RuntimeError("SSH guest Runner preparation failed")
            return out.decode("ascii")

        runner = await _prepare_guest(exchange)

        async def run(cfg, dispatch):
            return await _process(
                [*self._args, self.host, runner],
                {**cfg, "backend": "linux"},
                dispatch,
            )

        return _Execution(scope.sandbox_id, run)


class AgentEnvBackend(SandboxBackend):
    """Provision a temporary environment with the AgentENV CLI. Only staged volumes are supported."""

    name = "agentenv"
    supports_incremental = False
    supports_commands = False

    def __init__(self, template, *, cli="aenv"):
        if not re.fullmatch("[A-Za-z0-9][A-Za-z0-9_./:@-]*", template):
            raise ValueError("Invalid template")
        self.cli, self.template = cli, template

    async def _exec(self, *args):
        p = await asyncio.create_subprocess_exec(
            self.cli, *args, stdin=-3, stdout=-1, stderr=-1
        )
        try:
            async with asyncio.timeout(120):
                out, _ = await p.communicate()
        finally:
            if p.returncode is None:
                p.kill()
                await p.wait()
        if p.returncode or len(out) > 64 * 1024 * 1024:
            raise RuntimeError("AgentENV command failed")
        return out.decode().strip()

    async def _allocate(self):
        ident = await self._exec("start", self.template, "--detach")
        if not re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9_-]*", ident):
            raise RuntimeError("Missing sandbox ID")
        return ident

    async def open(self, scope):
        # Cancelling the CLI after allocation could lose the ID needed for deletion.
        allocation = asyncio.create_task(self._allocate())
        try:
            ident = await asyncio.shield(allocation)
        except asyncio.CancelledError:
            with contextlib.suppress(Exception):
                await self._exec("delete", await allocation)
            raise

        async def exchange(command, payload):
            args = ("exec", ident, "--", "/bin/sh", "-c")
            if not payload:
                return await self._exec(*args, command)
            dest = temp + "/best-" + uuid.uuid4().hex
            with tempfile.TemporaryDirectory() as d:
                source = Path(d) / "runner"
                source.write_bytes(payload.encode("ascii"))
                await self._exec("upload", ident, str(source), dest)
            return await self._exec(
                *args, f"""trap 'rm -f {dest}' EXIT; {command} < {dest}"""
            )

        # Detached starts return before envd is ready. Retry only this read-only
        # check. Upload and execution must never be replayed on transport failure.
        try:
            async with asyncio.timeout(30):
                while True:
                    try:
                        temp = await self._exec(
                            "exec",
                            ident,
                            "--",
                            "/bin/sh",
                            "-c",
                            "printf '%s' \"${TMPDIR:-/tmp}\"",
                        )
                        break
                    except RuntimeError:
                        await asyncio.sleep(0.25)
            # This is the transport directory outside the sandbox. Only allow
            # absolute, shell-safe components before interpolating into a trap.
            temp = temp.rstrip("/")
            if not re.fullmatch(r"(/[\w.-]+)+", temp, re.ASCII) or {
                "..",
                ".",
            }.intersection(temp.split("/")):
                raise RuntimeError("Invalid AgentENV temporary directory")
            runner = await _prepare_guest(exchange)
        except BaseException:
            await self._exec("delete", ident)
            raise

        async def run(cfg, dispatch):
            dest = temp + "/best-" + uuid.uuid4().hex
            with tempfile.TemporaryDirectory() as d:
                p = Path(d) / "input"
                p.write_bytes(_wire({**cfg, "backend": "linux"}))
                await self._exec("upload", ident, str(p), dest)
                result = await self._exec(
                    "exec",
                    ident,
                    "--",
                    "/bin/sh",
                    "-c",
                    'trap "rm -f ' + dest + '" EXIT; ' + runner + " < " + dest,
                )
                return json.loads(result)["result"]

        async def release():
            await self._exec("delete", ident)

        return _Execution(ident, run, release)


async def _wait_for_cube(vm):
    """Probe only the authenticated guest route. Never retry a command."""
    import httpx

    try:
        async with asyncio.timeout(10):
            while True:
                try:
                    response = await vm._envd_api.get("/health", timeout=2)
                except httpx.TransportError:
                    pass
                else:
                    if 200 <= response.status_code < 300:
                        return
                    if response.status_code not in {502, 503, 504}:
                        raise RuntimeError("Cube guest health check rejected")
                await asyncio.sleep(0.25)
    except TimeoutError as exc:
        raise RuntimeError("Cube guest readiness timed out") from exc


async def _cloud_prepare(vm):
    async def exchange(command, payload):
        output = ""

        async def receive(chunk):
            nonlocal output
            if len(output) + len(chunk) > 1024:
                raise RuntimeError("Invalid guest Runner preparation response")
            output += chunk

        proc = await vm.commands.run(
            command,
            background=True,
            stdin=True,
            user="root",
            retain_output=False,
            timeout=120,
            on_stdout=receive,
        )
        try:
            for start in range(0, len(payload), 65536):
                await proc.send_stdin(payload[start : start + 65536])
            await proc.wait()
            return output
        except BaseException:
            with contextlib.suppress(Exception):
                async with asyncio.timeout(3):
                    await proc.kill()
            with contextlib.suppress(Exception):
                async with asyncio.timeout(3):
                    await proc.disconnect()
            raise

    return await _prepare_guest(exchange)


class E2BSandboxBackend(SandboxBackend):
    """Lease one cloud VM per session. Idle reuse is opt-in and keyed by the identity namespace."""

    name = "e2b"

    def __init__(
        self,
        template,
        *,
        api_key,
        volume_mode="sync",
        max_instances=4,
        idle_seconds=0,
        provider=None,
    ):
        if (
            not template
            or not api_key
            or type(idle_seconds) is not int
            or not 0 <= idle_seconds <= 600
            or type(max_instances) is not int
            or not 1 <= max_instances <= 128
        ):
            raise ValueError("Invalid cloud configuration")
        if volume_mode not in ("sync", "fuse"):
            raise ValueError("Invalid volume mode")
        self.volume_mode = volume_mode
        self._options = {
            "template": template,
            "api_key": api_key,
            "secure": True,
            "allow_internet_access": False,
            "timeout": 300,
        }
        self._provider = provider
        self._capacity = max_instances
        self._slots = asyncio.Semaphore(max_instances)
        self._idle = {}
        self._ttl = idle_seconds

    async def _allocate(self, owner=None):
        options = (
            self._options
            if owner is None
            else {**self._options, "metadata": {"best_sandbox_owner": owner}}
        )
        if self._provider:
            return await self._provider(**options)
        from e2b import AsyncSandbox

        if self.name == "cube":
            from e2b.connection_config import ConnectionConfig

            class Guest(AsyncSandbox):
                def __init__(self, **kw):
                    token = kw.get("traffic_access_token")
                    if token:
                        # get_api_params() omits guest headers. Preserve envd's access
                        # token and routing information without exposing the API key.
                        config = kw["connection_config"]
                        kw["connection_config"] = ConnectionConfig(
                            **config.get_api_params(),
                            extra_sandbox_headers={
                                **config.sandbox_headers,
                                "e2b-traffic-access-token": token,
                            },
                        )
                    super().__init__(**kw)

            vm = await Guest.create(**options)
            if not vm.traffic_access_token:
                # Allocation already succeeded. Reject before executing guest RPCs
                # but keep the handle long enough to release the remote resource.
                await vm.kill()
                raise RuntimeError("Cube traffic authentication required")
            return vm
        return await AsyncSandbox.create(**options)

    async def _reconcile(self, owner):
        if self._provider:
            await self._provider.reconcile(owner)
            return
        from e2b import AsyncSandbox, SandboxQuery

        opts = {
            k: self._options[k] for k in ("api_key", "api_url") if k in self._options
        }
        if self.name == "cube":
            # Only the ID and ownership tag are needed. Cube does not expose
            # every billing and retention field in E2B's SandboxInfo model.
            owned = await asyncio.to_thread(_cube_owned, opts, owner)
        else:
            paginator = AsyncSandbox.list(
                query=SandboxQuery(metadata={"best_sandbox_owner": owner}), **opts
            )
            owned = []
            while paginator.has_next:
                for vm in await paginator.next_items():
                    if (vm.metadata or {}).get("best_sandbox_owner") == owner:
                        owned.append(vm.sandbox_id)
        for sandbox_id in owned:
            await AsyncSandbox.kill(sandbox_id, **opts)

    async def open(self, scope):
        return await self._open(scope)

    async def _open(self, scope, owner=None):
        key = scope.identity
        pair = self._idle.pop(key, None)
        if pair:
            vm, timer = pair
            timer.cancel()
        else:
            if self._slots.locked() and self._idle:
                await self._discard(next(iter(self._idle)))
            if self._slots.locked():
                raise RuntimeError("Instance capacity exhausted")
            await self._slots.acquire()
            allocation = asyncio.create_task(self._allocate(owner))
            try:
                vm = await asyncio.shield(allocation)
                if self.name == "cube" and self._provider is None:
                    await _wait_for_cube(vm)
            except BaseException:
                try:
                    if not allocation.cancelled():
                        with contextlib.suppress(Exception):
                            await (await allocation).kill()
                finally:
                    self._slots.release()
                raise
        try:
            if pair:
                # A reused VM may have only a few seconds left on its idle lease.
                await vm.set_timeout(180)
            runner = await _cloud_prepare(vm)
        except BaseException:
            try:
                await vm.kill()
            finally:
                self._slots.release()
            raise
        usable = True

        async def run(cfg, dispatch):
            nonlocal usable
            if not usable:
                if cfg.get("purgeCache"):
                    # Direct cloud handles destroy the whole VM after an unknown result.
                    return {}
                raise RuntimeError("Instance retired")
            result = None
            buffer = ""

            async def receive(chunk):
                nonlocal buffer, result
                buffer += chunk
                if len(buffer) > 64 * 1024 * 1024:
                    raise ValueError("Response exceeds limit")
                while "\n" in buffer:
                    line, buffer = buffer.split("\n", 1)
                    frame = json.loads(line)
                    if "result" in frame:
                        result = frame["result"]
                    else:
                        await proc.send_stdin(await _reply(dispatch, frame))

            proc = None
            try:
                budget = (
                    cfg["timeout"]
                    + 2
                    * cfg.get("limits", {}).get(
                        "transferSeconds", _DEFAULT_LIMITS["transfer_seconds"]
                    )
                    + 10
                )
                if owner is None:
                    await vm.set_timeout(int(budget) + 60)
                proc = await vm.commands.run(
                    runner,
                    background=True,
                    stdin=True,
                    on_stdout=receive,
                    retain_output=False,
                    timeout=budget,
                    user="root",
                )
                await proc.send_stdin(_wire({**cfg, "backend": "linux"}))
                await proc.wait()
                if result is None:
                    raise RuntimeError("No runtime result")
                return result
            except BaseException:
                # The manager retires the VM once its other leases drain.
                if owner is None:
                    usable = False
                if proc is not None:
                    with contextlib.suppress(Exception):
                        async with asyncio.timeout(3):
                            await proc.kill()
                    with contextlib.suppress(Exception):
                        async with asyncio.timeout(3):
                            await proc.disconnect()
                raise

        async def expire():
            await asyncio.sleep(self._ttl)
            await self._discard(key)

        async def release():
            retained = False
            try:
                if self._ttl and usable and key not in self._idle:
                    # A failed renewal retires the VM. A concurrent release may
                    # have occupied the identity's slot while we awaited the API.
                    with contextlib.suppress(Exception):
                        await vm.set_timeout(self._ttl)
                        if key not in self._idle:
                            self._idle[key] = (vm, asyncio.create_task(expire()))
                            retained = True
            finally:
                if not retained:
                    try:
                        await vm.kill()
                    finally:
                        self._slots.release()

        handle = _Execution(vm.sandbox_id, run, release)
        handle._renew = vm.set_timeout
        return handle

    async def _discard(self, key):
        pair = self._idle.pop(key, None)
        if pair:
            vm, timer = pair
            if timer != asyncio.current_task():
                timer.cancel()
            try:
                await vm.kill()
            finally:
                self._slots.release()

    async def close(self):
        for k in list(self._idle):
            await self._discard(k)


def _cube_owned(opts, owner):
    params = {"metadata": urlencode({"best_sandbox_owner": owner})}
    base = opts["api_url"].rstrip("/") + "/v2/sandboxes?"
    owned = []
    seen = set()
    while True:
        req = Request(base + urlencode(params), headers={"X-API-Key": opts["api_key"]})
        with build_opener(_NoRedirect()).open(req, timeout=10) as response:
            rows = json.loads(response.read(4 << 20))
            token = response.headers.get("X-Next-Token")
        for row in rows:
            if (row.get("metadata") or {}).get("best_sandbox_owner") == owner:
                ident = row["sandboxID"]
                if not re.fullmatch("[a-zA-Z0-9_-]+", ident):
                    raise ValueError("Invalid owned instance ID")
                owned.append(ident)
        if not token:
            return owned
        if token in seen:
            raise ValueError("Repeated pagination token")
        seen.add(token)
        params["nextToken"] = token


class CubeSandboxBackend(E2BSandboxBackend):
    """Use an E2B-compatible control plane and a separately authenticated guest endpoint."""

    name = "cube"

    def __init__(
        self, template, *, endpoint, sandbox_url=None, volume_mode="fuse", **kwargs
    ):
        super().__init__(template, volume_mode=volume_mode, **kwargs)
        for value in (endpoint, sandbox_url):
            parsed = urlsplit(value or "")
            if (
                parsed.scheme not in {"https", "http"}
                or not parsed.hostname
                or parsed.username is not None
                or parsed.password is not None
                or parsed.query
                or parsed.fragment
            ):
                raise ValueError("Expected Cube API and guest endpoints")
        # Guest ingress is independent of outbound internet access. Private
        # ingress is required for Cube to issue a traffic access token.
        self._options.update(
            api_url=endpoint,
            sandbox_url=sandbox_url,
            network={"allow_public_traffic": False},
        )


def backend_from_config(cfg):
    kind = cfg.get("type", "local")
    types = {
        "macos": MacOSSandboxBackend,
        "linux": LinuxSandboxBackend,
        "docker": DockerSandboxBackend,
        "wsl": WSLBackend,
        "projfs": ProjFSBackend,
        "winfsp": WinFspBackend,
        "cube": CubeSandboxBackend,
        "e2b": E2BSandboxBackend,
        "microvm": MicroVMBackend,
        "agentenv": AgentEnvBackend,
    }
    if kind == "local":
        kind = _platform_backend().name
    if kind not in types or set(cfg) - set(types) - {"type"}:
        raise ValueError("Unknown backend")
    # Validate every table without opening credentials or constructing inactive backends.
    for name, settings in cfg.items():
        if name == "type":
            continue
        if not isinstance(settings, dict):
            raise TypeError(f"Expected a backend table for {name}")
        if name not in ("cube", "e2b"):
            inspect.signature(types[name]).bind_partial(**settings)
        elif set(settings) - {
            "template",
            "api_key_file",
            "max_instances",
            "idle_seconds",
            "volume_mode",
            *({"endpoint", "sandbox_url"} if name == "cube" else set()),
        }:
            raise ValueError("Unsupported cloud configuration field")
    opts = dict(cfg.get(kind, {}))
    if kind in ("cube", "e2b"):
        file = Path(opts.pop("api_key_file"))
        if not file.is_absolute():
            raise ValueError("Expected absolute credential path")
        opts["api_key"] = file.read_text().strip()
    return types[kind](**opts)
