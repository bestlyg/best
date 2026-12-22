from __future__ import annotations

import asyncio
import contextlib
import json
import sys
from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable, Mapping, Sequence
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Any

from ._guest import prepare as _prepare_guest
from .config import ResourceLimits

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
    supports_process = False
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
