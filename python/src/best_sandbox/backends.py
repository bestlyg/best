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
from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable, Mapping, Sequence
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, build_opener

from ._guest import prepare as _prepare_guest
from ._limit_values import _DEFAULT_LIMITS
from .config import ResourceLimits
from .volumes import _NoRedirect

if TYPE_CHECKING:
    from .core import SessionScope

_WORKER = [sys.executable, "-I", "-B", str(Path(__file__).with_name("_execution.py"))]


def _wire(obj):
    data = json.dumps(obj, separators=(",", ":")).encode() + b"\n"
    if len(data) > 64 << 20:
        raise ValueError("Encoded frame exceeds 64 MiB limit")
    return data


async def _reply(dispatch, frame):
    # Never pass host error text or oversized callback data to guest code.
    with contextlib.suppress(Exception):
        data = _wire({"value": await dispatch(frame)})
        if len(data) < 4 * 1024 * 1024:
            return data
    return b'{"error":true}\n'


class BackendExecution(ABC):
    """Execution handle for one session. Override run and release owned resources in close."""

    def __init__(self, instance_id: str | None = None):
        self.instance_id = instance_id

    @abstractmethod
    async def run(
        self, frame: dict[str, Any], dispatch: Callable[[dict], Awaitable[Any]]
    ) -> dict:
        """Run a frame, propagating cancellation to the provider and awaiting cleanup."""
        ...

    async def close(self) -> None:
        """Release this session's resources. Stateless handles need no cleanup."""

    @staticmethod
    def create(
        run: Callable[[dict, Callable[[dict], Awaitable[Any]]], Awaitable[dict]],
        *,
        instance_id: str | None = None,
        close: Callable[[], Awaitable[None]] | None = None,
    ) -> BackendExecution:
        """Bind an async operation and optional release callback to a session."""
        return _CallbackExecution(run, instance_id, close)


class _CallbackExecution(BackendExecution):
    def __init__(self, run, instance_id, close):
        super().__init__(instance_id)
        self._run, self._release = run, close
        self._closed = False

    async def run(self, frame, dispatch):
        if self._closed:
            raise RuntimeError("Execution handle closed")
        return await self._run(frame, dispatch)

    async def close(self):
        if not self._closed:
            self._closed = True
            if self._release is not None:
                await self._release()


class SandboxBackend(ABC):
    """Implement run for independent calls, or open for a session-owned execution."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Stable event label, independent of the execution driver."""
        ...

    volume_mode = "sync"
    platform: str | None = None
    supports_network = False
    supports_commands = False
    shared_sync_input = False
    supports_incremental = False
    read_only_fuse = False

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        if cls.open is SandboxBackend.open and cls.run is SandboxBackend.run:
            raise TypeError("Backend must implement run or open")

    async def run(
        self,
        scope: SessionScope,
        frame: dict[str, Any],
        dispatch: Callable[[dict], Awaitable[Any]],
    ) -> dict:
        """Stateless entry point. Backends overriding open use their own handle instead."""
        raise NotImplementedError("Use the execution returned by open")

    async def open(self, scope: SessionScope) -> BackendExecution:
        """Bind run to this scope. Override to acquire a session-specific resource."""
        if self.platform is not None and self.platform != sys.platform:
            raise RuntimeError("Wrong host platform")
        return BackendExecution.create(
            partial(self.run, scope), instance_id=scope.sandbox_id
        )

    async def close(self) -> None:
        """Release shared resources once the sandbox has closed all sessions."""

    @staticmethod
    def create(
        *,
        name: str,
        run: Callable[
            [SessionScope, dict[str, Any], Callable[[dict], Awaitable[Any]]],
            Awaitable[dict],
        ]
        | None = None,
        open: Callable[[SessionScope], Awaitable[BackendExecution]] | None = None,
        close: Callable[[], Awaitable[None]] | None = None,
        supports_commands: bool = False,
        shared_sync_input: bool = False,
        supports_incremental: bool = False,
        supports_network: bool = False,
    ) -> SandboxBackend:
        """Build a backend with exactly one run or open callback and an optional shared cleanup."""
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Expected a backend name")
        if (run is None) == (open is None) or not callable(
            run if run is not None else open
        ):
            raise TypeError("Expected exactly one run or open callback")
        if close is not None and not callable(close):
            raise TypeError("Expected a close callback")
        if not all(
            isinstance(flag, bool)
            for flag in (
                supports_commands,
                supports_incremental,
                supports_network,
                shared_sync_input,
            )
        ):
            raise TypeError("Expected boolean backend capabilities")
        backend = _CallbackBackend(name, run, open, close)
        backend.supports_commands = supports_commands
        backend.shared_sync_input = shared_sync_input
        backend.supports_incremental = supports_incremental
        backend.supports_network = supports_network
        return backend


class _CallbackBackend(SandboxBackend):
    name = ""

    def __init__(self, name, run, opener, close):
        self.name = name
        self._opener = opener
        if run is not None:
            self.run = run
        if close is not None:
            self.close = close

    async def open(self, scope):
        if self._opener is not None:
            return await self._opener(scope)
        return await super().open(scope)


class ExecutionPipe(BackendExecution):
    """One serialized pipe per handle. A broken exchange is never retried."""

    def __init__(
        self,
        argv: Sequence[str],
        *,
        persistent: bool = False,
        stop_on_eof: bool = False,
    ):
        super().__init__()
        if not isinstance(persistent, bool) or not isinstance(stop_on_eof, bool):
            raise TypeError("Expected boolean pipe options")
        if (
            not isinstance(argv, Sequence)
            or not argv
            or isinstance(argv, (str, bytes))
            or not all(isinstance(a, str) and "\0" not in a for a in argv)
            or not argv[0]
        ):
            raise ValueError("Expected a trusted executable and argument list")
        self._busy = False
        self._argv = tuple(argv)
        self._persistent = persistent
        self._stop_on_eof = stop_on_eof or persistent
        self._proc = None

    @staticmethod
    async def _diagnostics(stream):
        prefix = bytearray()
        while chunk := await stream.read(8192):
            prefix.extend(chunk[: 8192 - len(prefix)])
        return prefix

    async def run(
        self, frame: dict[str, Any], dispatch: Callable[[dict], Awaitable[Any]]
    ) -> dict:
        """Exchange one frame. Overlapping calls on the same pipe are rejected."""
        if self._busy:
            raise RuntimeError("Execution pipe busy")
        self._busy = True
        try:
            return await self._exchange(frame, dispatch)
        finally:
            self._busy = False

    async def _exchange(self, config, dispatch):
        if self._proc is None:
            self._proc = await asyncio.create_subprocess_exec(
                *self._argv, stdin=-1, stdout=-1, stderr=-1, limit=64 * 1024 * 1024
            )
            self._errors = asyncio.create_task(self._diagnostics(self._proc.stderr))
        proc = self._proc
        keep = False
        try:
            proc.stdin.write(_wire(config))
            await proc.stdin.drain()
            while line := await proc.stdout.readline():
                msg = json.loads(line)
                if "result" in msg:
                    if self._persistent:
                        keep = True
                    elif await proc.wait():
                        break
                    return msg["result"]
                proc.stdin.write(await _reply(dispatch, msg))
                await proc.stdin.drain()
            await proc.wait()
            raise RuntimeError(
                "Runtime failed: " + (await self._errors).decode(errors="replace")[:300]
            )
        finally:
            if not keep:
                await self._stop(check=False)

    async def close(self) -> None:
        """Stop the child and check that persistent execution shut down cleanly."""
        await self._stop(check=True)

    async def _stop(self, *, check):
        proc, self._proc = self._proc, None
        if proc is None:
            return
        if proc.returncode is None:
            if sys.platform != "win32" and (
                not self._stop_on_eof or (self._persistent and not check)
            ):
                with contextlib.suppress(ProcessLookupError):
                    proc.terminate()
            # SIGTERM sets the stop flag but cannot wake a blocking callback
            # read. Send EOF before waiting so the worker can drop its view.
            proc.stdin.close()
            try:
                await asyncio.wait_for(proc.wait(), 4)
            except TimeoutError:
                with contextlib.suppress(ProcessLookupError):
                    proc.kill()
                await proc.wait()
        proc.stdin.close()
        self._errors.cancel()
        if check and self._persistent and proc.returncode != 0:
            raise RuntimeError("Execution pipe cleanup could not be confirmed")


async def execute_process(
    argv: Sequence[str],
    frame: dict[str, Any],
    dispatch: Callable[[dict], Awaitable[Any]],
    *,
    stop_on_eof: bool = False,
) -> dict:
    """Send a single execution frame to a trusted protocol process. Never evaluate script text here."""
    return await ExecutionPipe(argv, stop_on_eof=stop_on_eof).run(frame, dispatch)


async def prepare_guest(exchange: Callable[[str, str], Awaitable[str]]) -> str:
    """Provision the Python module using a trusted Linux command and stdin transport."""
    return await _prepare_guest(exchange)


async def _file_operation(fn, *args, **kwargs):
    # A cancelled caller can remove its temporary directory immediately on return.
    # Finish the bounded disk operation before relinquishing the directory.
    task = asyncio.create_task(asyncio.to_thread(fn, *args, **kwargs))
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        with contextlib.suppress(Exception):
            await task
        raise


async def stage_files(
    root: str | Path,
    files: Mapping[str, str | None],
    limits: ResourceLimits | None = None,
) -> None:
    """Materialize a synchronized mount in an empty private directory owned by the caller."""
    from ._execution import stage

    if not isinstance(files, Mapping):
        raise TypeError("Expected a synchronized file tree")
    await _file_operation(
        stage,
        Path(root),
        files,
        None,
        (limits or ResourceLimits())._frame(),
        enforce_input_limits=True,
    )


async def collect_files(
    root: str | Path, limits: ResourceLimits | None = None
) -> dict[str, str | None]:
    """Read a complete synchronized file tree after the writer has stopped."""
    from ._execution import collect

    return await _file_operation(
        collect, Path(root), {}, None, (limits or ResourceLimits())._frame()
    )


def _local_pipe(cfg):
    args = list(_WORKER)
    if any(m["mode"] == "bind" for m in cfg["mounts"].values()):
        args.append("--local-bind")
    return ExecutionPipe(args)


class MacOSSandboxBackend(SandboxBackend):
    """Use Seatbelt with read-only WebDAV service mounts by default and staged writes."""

    name = "macos"
    supports_commands = True
    supports_incremental = True
    platform: str = "darwin"
    read_only_fuse = True

    def __init__(
        self, *, volume_mode="webdav", python=sys.executable, runtime_paths=()
    ):
        if volume_mode not in ("sync", "webdav", "fuse"):
            raise ValueError("Invalid volume mode")
        self.volume_mode = volume_mode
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

    async def run(
        self,
        scope: SessionScope,
        frame: dict[str, Any],
        dispatch: Callable[[dict], Awaitable[Any]],
    ) -> dict:
        return await _local_pipe(frame).run(
            {
                **frame,
                "backend": "macos",
                "python": str(self.python),
                "runtimePaths": self.runtime_paths,
            },
            dispatch,
        )


class LinuxSandboxBackend(SandboxBackend):
    """Run through Bubblewrap. Service mounts default to FUSE, while the workspace stays staged."""

    name = "linux"
    supports_commands = True
    supports_incremental = True
    platform: str = "linux"

    def __init__(self, *, volume_mode="fuse"):
        if volume_mode not in ("sync", "fuse"):
            raise ValueError("Invalid volume mode")
        self.volume_mode = volume_mode

    async def run(
        self,
        scope: SessionScope,
        frame: dict[str, Any],
        dispatch: Callable[[dict], Awaitable[Any]],
    ) -> dict:
        return await _local_pipe(frame).run({**frame, "backend": "linux"}, dispatch)


class WSLBackend(SandboxBackend):
    """Run the SDK execution module inside WSL2 via wsl.exe and wslpath."""

    name = "wsl"
    supports_commands = True
    supports_incremental = True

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

    async def open(self, scope: SessionScope) -> BackendExecution:
        if sys.platform != "win32":
            raise RuntimeError("WSLBackend requires a Windows host")
        argv = [str(Path(os.environ["SystemRoot"]) / "System32" / "wsl.exe")]
        if self.distribution:
            argv.extend(["--distribution", self.distribution])
        argv.extend(
            [
                "--cd",
                "/",
                "--exec",
                "/bin/sh",
                "-c",
                'grep -qi microsoft-standard /proc/sys/kernel/osrelease || exit 1; exec python3 -IB "$(wslpath -u "$1")"',
                "sdk",
                _WORKER[-1],
            ]
        )

        async def run(cfg, dispatch):
            return await execute_process(
                argv, {**cfg, "backend": "linux"}, dispatch, stop_on_eof=True
            )

        return BackendExecution.create(run, instance_id=scope.sandbox_id)


def _windows_options(volume_mode, live_mode, python):
    if volume_mode not in ("sync", live_mode):
        raise ValueError("Invalid volume mode")
    if python is not None and (
        not isinstance(python, str) or not python or "\0" in python
    ):
        raise ValueError("Invalid Python executable")


def _windows_execution(backend, scope, driver):
    if sys.platform != "win32":
        raise RuntimeError(f"{type(backend).__name__} requires a Windows host")

    async def run(cfg, dispatch):
        return await execute_process(
            list(_WORKER),
            {**cfg, "backend": driver, "python": backend.python},
            dispatch,
            stop_on_eof=True,
        )

    return BackendExecution.create(run, instance_id=scope.sandbox_id)


class ProjFSBackend(SandboxBackend):
    """Run in Windows AppContainer with read-only ProjFS service volumes and staged writes."""

    name = "projfs"
    supports_incremental = True

    def __init__(self, *, volume_mode="projfs", python: str | None = None):
        _windows_options(volume_mode, "projfs", python)
        self.volume_mode = volume_mode
        self.python = python

    async def open(self, scope: SessionScope) -> BackendExecution:
        return _windows_execution(self, scope, "projfs")


class WinFspBackend(SandboxBackend):
    """Run native Windows programs in AppContainer with WinFsp service mounts."""

    name = "winfsp"
    supports_incremental = True

    def __init__(self, *, volume_mode="fuse", python: str | None = None):
        _windows_options(volume_mode, "fuse", python)
        self.volume_mode = volume_mode
        self.python = python

    async def open(self, scope: SessionScope) -> BackendExecution:
        return _windows_execution(self, scope, "winfsp")


class DockerSandboxBackend(SandboxBackend):
    """Use a preloaded local container image with no network or host command callbacks."""

    name = "docker"
    supports_incremental = True

    def __init__(
        self, image: str, *, lifecycle: Literal["execution", "session"] = "execution"
    ):
        if lifecycle not in ("execution", "session"):
            raise ValueError("Invalid Docker lifecycle")
        self.lifecycle = lifecycle
        if not re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9./_:@-]+", image):
            raise ValueError("Invalid image")
        self.image = image

    async def open(self, scope: SessionScope) -> BackendExecution:
        pipe = (
            ExecutionPipe([*_WORKER, "--docker-session"], persistent=True)
            if self.lifecycle == "session"
            else None
        )

        async def run(cfg, dispatch):
            return await (pipe or _local_pipe(cfg)).run(
                {**cfg, "backend": "docker", "image": self.image}, dispatch
            )

        return BackendExecution.create(
            run, instance_id=scope.sandbox_id, close=pipe.close if pipe else None
        )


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
    supports_commands = True
    supports_incremental = True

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

    async def open(self, scope: SessionScope) -> BackendExecution:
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
                raise RuntimeError("SSH guest module preparation failed")
            return out.decode("ascii")

        worker = await prepare_guest(exchange)

        async def run(cfg, dispatch):
            return await execute_process(
                [*self._args, self.host, worker],
                {**cfg, "backend": "linux"},
                dispatch,
            )

        return BackendExecution.create(run, instance_id=scope.sandbox_id)


class AgentEnvBackend(SandboxBackend):
    """Provision a temporary environment with the AgentENV CLI. Only staged volumes are supported."""

    name = "agentenv"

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

    async def open(self, scope: SessionScope) -> BackendExecution:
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
                source = Path(d) / "worker"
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
            worker = await prepare_guest(exchange)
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
                    'trap "rm -f ' + dest + '" EXIT; ' + worker + " < " + dest,
                )
                return json.loads(result)["result"]

        async def release():
            await self._exec("delete", ident)

        return BackendExecution.create(run, instance_id=ident, close=release)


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
                raise RuntimeError("Invalid guest module preparation response")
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
            for start in range(0, len(payload), 32768):
                await proc.send_stdin(payload[start : start + 32768])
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

    return await prepare_guest(exchange)


class E2BSandboxBackend(SandboxBackend):
    """Lease one cloud VM per session. Idle reuse is opt-in and keyed by the identity namespace."""

    name = "e2b"
    supports_commands = True
    supports_incremental = True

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

        if isinstance(self, CubeSandboxBackend):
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
        if isinstance(self, CubeSandboxBackend):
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

    async def open(self, scope: SessionScope) -> BackendExecution:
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
                if isinstance(self, CubeSandboxBackend) and self._provider is None:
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
            worker = await _cloud_prepare(vm)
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
                    worker,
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

        handle = BackendExecution.create(run, instance_id=vm.sandbox_id, close=release)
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
