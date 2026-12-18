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
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

if TYPE_CHECKING:
    from .core import SessionScope

from ._transport import (
    _WORKER,
    BackendExecution,
    ExecutionPipe,
    SandboxBackend,
    _wire,
    collect_files,
    execute_process,
    prepare_guest,
    stage_files,
)
from .cloud import CubeSandboxBackend, E2BSandboxBackend

__all__ = [
    "AgentEnvBackend",
    "BackendExecution",
    "CubeSandboxBackend",
    "DockerSandboxBackend",
    "E2BSandboxBackend",
    "ExecutionPipe",
    "LinuxSandboxBackend",
    "MacOSSandboxBackend",
    "MicroVMBackend",
    "ProjFSBackend",
    "SandboxBackend",
    "WSLBackend",
    "WinFspBackend",
    "backend_from_config",
    "collect_files",
    "diagnose_backend",
    "execute_process",
    "local_backend",
    "prepare_guest",
    "stage_files",
]


def _local_pipe(cfg):
    args = list(_WORKER)
    if any(m["mode"] == "bind" for m in cfg["mounts"].values()):
        args.append("--local-bind")
    return ExecutionPipe(args)


class MacOSSandboxBackend(SandboxBackend):
    """Use Seatbelt with read-only WebDAV service mounts by default and staged writes."""

    name = "macos"
    supports_process = True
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
    supports_process = True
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
    supports_process = True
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
    supports_process = os.name != "nt"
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
    supports_process = True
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
            "failure_retention_seconds",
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


def diagnose_backend(backend: SandboxBackend) -> dict[str, list[str]]:
    """Inspect host prerequisites without starting a process, mounting or contacting a service."""
    import shutil
    from importlib.util import find_spec

    from .manager import ManagedBackend
    from .sync import SyncBackend

    if not isinstance(backend, SandboxBackend):
        raise TypeError("Expected a SandboxBackend")
    report: dict[str, list[str]] = {"passed": [], "missing": [], "manual": []}
    manual = report["manual"].append

    def check(label, ok):
        report["passed" if ok else "missing"].append(label)

    def command(name, *aliases):
        check(name, any(shutil.which(cmd) for cmd in (aliases or (name,))))

    if isinstance(backend, MacOSSandboxBackend):
        check("macOS", sys.platform == "darwin")
        command("sandbox-exec", "/usr/bin/sandbox-exec")
        command("bash", "/bin/bash")
        if backend.volume_mode != "sync":
            command("umount", "/sbin/umount")
        if backend.volume_mode == "webdav":
            command("mount_webdav", "/sbin/mount_webdav")
            manual("WebDAV loopback mount")
        elif backend.volume_mode == "fuse":
            check("macFUSE", Path("/usr/local/lib/libfuse.2.dylib").is_file())
            manual("macFUSE approval")
    elif isinstance(backend, LinuxSandboxBackend):
        check("Linux", sys.platform == "linux")
        command("bwrap")
        command("bash", "/bin/bash")
        manual("Bubblewrap user namespaces")
        if backend.volume_mode == "fuse":
            check("/dev/fuse", os.access("/dev/fuse", os.R_OK | os.W_OK))
            command("fusermount", "fusermount", "fusermount3")
            manual("libfuse.so.2, libfuse3.so.4 or libfuse3.so.3 and mount permissions")
    elif isinstance(backend, (WSLBackend, ProjFSBackend, WinFspBackend)):
        root = os.environ.get("SystemRoot")
        check("Windows", sys.platform == "win32")
        if isinstance(backend, WSLBackend):
            check("wsl.exe", root and (Path(root) / "System32/wsl.exe").is_file())
            manual("WSL2 distribution and Linux guest dependencies")
        else:
            manual("AppContainer policy and runtimes")
            if backend.volume_mode == "projfs":
                check(
                    "ProjectedFSLib.dll",
                    root and (Path(root) / "System32/ProjectedFSLib.dll").is_file(),
                )
                manual("ProjFS feature and NTFS")
            elif backend.volume_mode == "fuse":
                manual("WinFsp driver and registered library")
    elif isinstance(backend, DockerSandboxBackend):
        command("docker")
        manual("Docker daemon and local image")
    elif isinstance(backend, MicroVMBackend):
        command("SSH client", backend._args[0])
        manual("SSH access and Linux guest dependencies")
    elif isinstance(backend, AgentEnvBackend):
        command("AgentEnv CLI", backend.cli)
        manual("AgentEnv credentials and template")
    elif isinstance(backend, E2BSandboxBackend):
        if backend._provider is None:
            check("e2b", find_spec("e2b") is not None)
        manual("Cloud provider, credentials and Linux guest dependencies")
    elif isinstance(backend, ManagedBackend):
        manual("InstanceManager socket and policy")
    elif isinstance(backend, SyncBackend):
        manual("Job executor and resource limits")
    else:
        manual("Custom backend requirements")
    return report
