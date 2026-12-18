from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import secrets
import stat
import time
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

from .backends import BackendExecution, E2BSandboxBackend, SandboxBackend
from .config import SandboxPermissions
from .models import SandboxIdentity, SessionScope
from .plugins import InstancePoolEvent, SandboxPlugin, _dispatch, _prepare_plugins
from .session import _purge_cache

_MAX = 64 << 20
_BLOCK = 256 << 10


async def _send(writer, item):
    data = json.dumps(
        item, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    ).encode()
    if len(data) > _MAX:
        raise ValueError("Oversized manager frame")
    writer.write(len(data).to_bytes(4))
    for start in range(0, len(data), _BLOCK):
        writer.write(data[start : start + _BLOCK])
        await writer.drain()


async def _receive(reader):
    n = int.from_bytes(await reader.readexactly(4))
    if n > _MAX:
        raise ValueError("Oversized manager frame")
    if not n:
        return None
    data = bytearray()
    while len(data) < n:
        data.extend(await reader.readexactly(min(n - len(data), _BLOCK)))
    msg = json.loads(data)
    if not isinstance(msg, dict):
        raise TypeError("Invalid manager frame")
    if "error" in msg:
        raise RuntimeError(msg["error"])
    return msg


class ManagedBackend(SandboxBackend):
    """Use the trusted manager over a private Unix socket. Each session has one non-replayable lease."""

    name = "managed"
    supports_commands = True
    supports_incremental = True

    def __init__(self, socket_path: str | Path, *, volume_mode: str = "sync"):
        if volume_mode not in ("sync", "fuse", "webdav"):
            raise ValueError("Invalid volume mode")
        self._socket = os.fspath(socket_path)
        self.volume_mode = volume_mode

    async def status(self) -> list[dict]:
        """Read provider IDs, active lease counts and retirement state without opening a lease."""
        reader, writer = await asyncio.open_unix_connection(self._socket)
        try:
            await _send(writer, {"status": True})
            return (await _receive(reader))["instances"]
        finally:
            writer.close()
            await writer.wait_closed()

    async def open(self, scope: SessionScope) -> BackendExecution:
        reader, writer = await asyncio.open_unix_connection(self._socket)
        lock = asyncio.Lock()

        async def send(msg):
            async with lock:
                await _send(writer, msg)

        try:
            await send(
                {
                    "identity": scope.identity.key,
                    "version": scope.identity.version,
                    "mode": self.volume_mode,
                    "sandboxId": scope.sandbox_id,
                    "sessionId": scope.session_id,
                    "executionId": scope.execution_id,
                }
            )
            hello = await _receive(reader)
            interval = hello["leaseSeconds"] / 3
        except BaseException:
            writer.close()
            raise

        async def heartbeat():
            while True:
                await asyncio.sleep(interval)
                async with lock:
                    writer.write(bytes(4))
                    await writer.drain()

        pulse = asyncio.create_task(heartbeat())

        async def run(cfg, dispatch):
            if writer.is_closing() or reader.at_eof():
                if cfg.get("purgeCache"):
                    return {}
                raise RuntimeError("Lease ended")
            try:
                await send({"run": cfg})
                while True:
                    msg = await _receive(reader)
                    if "result" in msg:
                        return msg["result"]
                    answer = {"failed": True}
                    with contextlib.suppress(Exception):
                        answer = {"value": await dispatch(msg["callback"])}
                    await send(answer)
            except (asyncio.IncompleteReadError, OSError) as exc:
                writer.close()
                raise RuntimeError("Lease ended") from exc
            except BaseException:
                writer.close()
                raise

        async def close():
            pulse.cancel()
            await asyncio.gather(pulse, return_exceptions=True)
            try:
                if not writer.is_closing() and not reader.at_eof():
                    await send({"close": True})
                    await _receive(reader)
            finally:
                writer.close()
                with contextlib.suppress(OSError):
                    await writer.wait_closed()

        return BackendExecution.create(
            run, instance_id=hello["instanceId"], close=close
        )


@dataclass(eq=False)
class _Instance:
    identity: SandboxIdentity
    handle: BackendExecution
    clients: set = field(default_factory=set)
    idle: float = 0
    retired: bool = False
    renew_at: float = 0


class InstanceManager:
    """Own a host-wide pool for trusted workers. Use a dedicated backend and a private socket directory."""

    def __init__(
        self,
        backend: SandboxBackend,
        socket_path: str | Path,
        *,
        max_instances: int = 4,
        max_leases: int = 1,
        idle_seconds: int = 30,
        lease_seconds: int = 30,
        plugins: Sequence[SandboxPlugin] = (),
    ):
        for value, lo, hi in (
            (max_instances, 1, 128),
            (max_leases, 1, 128),
            (idle_seconds, 0, 600),
            (lease_seconds, 3, 600),
        ):
            if type(value) is not int or not lo <= value <= hi:
                raise ValueError("Invalid pool limits")
        if backend.supports_commands is not True or backend.volume_mode not in (
            "sync",
            "fuse",
            "webdav",
        ):
            raise ValueError("Expected a duplex backend")
        if isinstance(backend, E2BSandboxBackend) and (
            backend._ttl or backend._retention or max_instances > backend._capacity
        ):
            raise ValueError(
                "Use a dedicated backend with idle_seconds=0, failure_retention_seconds=0 and sufficient capacity"
            )
        self._backend = backend
        self._path = Path(socket_path).absolute()
        self._capacity = max_instances
        self._leases = max_leases
        self._ttl = idle_seconds
        self._lease = lease_seconds
        self._plugins = _prepare_plugins(plugins)
        self._pool = []
        self._lock = asyncio.Lock()
        self._clients = set()
        self._versions = {}
        self._server = None
        self._failed = False

    def _emit(self, op, instance):
        _dispatch(
            self._plugins,
            InstancePoolEvent(
                instance.handle.instance_id,
                self._backend.name,
                op,
                len(instance.clients),
            ),
        )

    def status(self) -> list[dict]:
        """Report pool state. Never include identity keys, commands or authorization headers."""
        return [
            {
                "instanceId": i.handle.instance_id,
                "leases": len(i.clients),
                "retired": i.retired,
            }
            for i in self._pool
        ]

    async def start(self) -> None:
        """Acquire the single-owner lock, reconcile owned cloud instances and start listening."""
        import fcntl

        if self._server:
            raise RuntimeError("Manager already running")
        self._path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        m = self._path.parent.lstat()
        if not stat.S_ISDIR(m.st_mode) or m.st_uid != os.geteuid() or m.st_mode & 0o077:
            raise PermissionError("Use a private socket directory (0700)")
        self._guard = await asyncio.to_thread(
            Path(str(self._path) + ".owner").open, "a+"
        )
        try:
            fcntl.flock(self._guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self._guard.seek(0)
            self._owner = self._guard.read().strip()
            if self._owner and isinstance(self._backend, E2BSandboxBackend):
                if len(self._owner) != 64 or any(
                    c not in "0123456789abcdef" for c in self._owner
                ):
                    raise ValueError("Invalid owner record")
                await self._backend._reconcile(self._owner)
            if not self._owner:
                self._owner = secrets.token_hex(32)
                self._guard.write(self._owner)
                self._guard.flush()
                os.fsync(self._guard.fileno())
            if self._path.is_socket():
                self._path.unlink()
            self._server = await asyncio.start_unix_server(
                self._client, path=self._path
            )
            self._path.chmod(0o600)
            self._timer = asyncio.create_task(self._maintain())
        except BaseException:
            self._guard.close()
            raise

    async def _retire(self, item):
        item.retired = True
        if item.clients or item not in self._pool:
            return
        try:
            await item.handle.close()
        except BaseException:
            self._failed = True
            self._emit("cleanup_failed", item)
            raise
        self._pool.remove(item)
        self._emit("retire", item)

    async def _rotate(self, key, version):
        self._versions[key] = version
        for item in list(self._pool):
            if item.identity.key == key and item.identity.version < version:
                for writer in item.clients:
                    writer.close()
                await self._retire(item)

    async def revoke(self, identity: SandboxIdentity) -> None:
        """Disconnect the specified identity version and reject it until a newer version is used."""
        async with self._lock:
            await self._rotate(
                identity.key,
                max(self._versions.get(identity.key, 0), identity.version + 1),
            )

    async def _acquire(self, scope, writer):
        async with self._lock:
            key = scope.identity
            if key.version < self._versions.get(key.key, 1):
                raise PermissionError("Retired identity")
            if key.version > self._versions.get(key.key, 1):
                await self._rotate(key.key, key.version)
            item = next(
                (
                    i
                    for i in self._pool
                    if i.identity == key
                    and not i.retired
                    and len(i.clients) < self._leases
                ),
                None,
            )
            if not item:
                if len(self._pool) >= self._capacity:
                    idle = [i for i in self._pool if not i.clients]
                    if not idle:
                        raise _Capacity()
                    await self._retire(min(idle, key=lambda i: i.idle))
                handle = await (
                    self._backend._open(scope, self._owner)
                    if isinstance(self._backend, E2BSandboxBackend)
                    else self._backend.open(scope)
                )
                item = _Instance(key, handle)
                self._pool.append(item)
                self._emit("allocate", item)
            item.clients.add(writer)
            self._emit("acquire", item)
            return item

    async def _release(self, item, writer, clean):
        async with self._lock:
            item.clients.discard(writer)
            item.idle = time.monotonic()
            self._emit("release", item)
            if item.retired or not clean or not self._ttl:
                await self._retire(item)

    async def _maintain(self):
        while True:
            await asyncio.sleep(1)
            for item in list(self._pool):
                async with self._lock:
                    if item not in self._pool:
                        continue
                    if item.retired and not item.clients:
                        continue
                    if not item.clients and time.monotonic() - item.idle >= self._ttl:
                        with contextlib.suppress(Exception):
                            await self._retire(item)
                        continue
                if hasattr(item.handle, "_renew") and time.monotonic() >= item.renew_at:
                    with contextlib.suppress(Exception):
                        async with asyncio.timeout(10):
                            await item.handle._renew(self._lease + 60)
                        item.renew_at = time.monotonic() + min(20, self._lease / 2)
                        self._emit("renew", item)
                        continue
                    logging.getLogger(__name__).warning("Lease renewal failed")
                    async with self._lock:
                        for writer in item.clients:
                            writer.close()
                        with contextlib.suppress(Exception):
                            await self._retire(item)

    async def _client(self, reader, writer):
        task = asyncio.current_task()
        self._clients.add(task)
        item = None
        workers = []
        clean = False
        token = None
        try:
            async with asyncio.timeout(self._lease):
                hello = await _receive(reader)
            if not hello:
                raise ValueError("Missing manager request")
            if hello.get("status"):
                await _send(writer, {"instances": self.status()})
                return
            if hello["mode"] != self._backend.volume_mode:
                raise ValueError("Volume mode mismatch")
            scope = SessionScope(
                SandboxIdentity(hello["identity"], hello["version"]),
                hello["sessionId"],
                hello["executionId"],
                SandboxPermissions(),
                sandbox_id=hello["sandboxId"],
            )
            item = await self._acquire(scope, writer)
            await _send(
                writer,
                {"instanceId": item.handle.instance_id, "leaseSeconds": self._lease},
            )
            inbox = asyncio.Queue(maxsize=2)

            async def receive():
                while True:
                    async with asyncio.timeout(self._lease):
                        msg = await _receive(reader)
                    if msg is not None:
                        inbox.put_nowait(msg)

            async def dispatch(frame):
                await _send(writer, {"callback": frame})
                answer = await inbox.get()
                return answer["value"]

            async def serve():
                nonlocal token
                while True:
                    msg = await inbox.get()
                    if msg.get("close"):
                        return
                    frame = msg["run"]
                    if not isinstance(frame, dict):
                        raise TypeError("Invalid execution request")
                    mounts = frame.get("mounts")
                    if not isinstance(mounts, dict) or any(
                        not isinstance(m, dict)
                        or m.get("mode") not in ("sync", self._backend.volume_mode)
                        or "source" in m
                        for m in mounts.values()
                    ):
                        raise ValueError("Invalid mount for managed execution")
                    if "workspaceCache" in frame:
                        if self._backend.supports_incremental is not True:
                            raise ValueError("Backend cannot stream workspace blocks")
                        if token and token != frame["workspaceCache"]:
                            raise ValueError("Workspace changed within lease")
                        token = frame["workspaceCache"]
                    result = await item.handle.run(frame, dispatch)
                    if frame.get("purgeCache"):
                        token = None
                    await _send(writer, {"result": result})

            workers = [asyncio.create_task(f()) for f in (receive, serve)]
            done, _ = await asyncio.wait(workers, return_when=asyncio.FIRST_COMPLETED)
            if workers[0] in done:
                workers[0].result()
            workers[1].result()
            clean = True
        except (
            OSError,
            RuntimeError,
            TypeError,
            ValueError,
            KeyError,
            asyncio.QueueFull,
            asyncio.IncompleteReadError,
        ) as exc:
            with contextlib.suppress(Exception):
                await _send(
                    writer,
                    {
                        "error": "Instance capacity exhausted"
                        if isinstance(exc, _Capacity)
                        else "Manager request failed"
                    },
                )
        finally:
            for job in workers:
                job.cancel()
            await asyncio.gather(*workers, return_exceptions=True)
            try:
                if item:
                    # A disconnected worker can no longer send its own purge.
                    # Clear the lease cache even when other leases keep the VM alive.
                    try:
                        if token:
                            await _purge_cache(item.handle, token)
                    finally:
                        await self._release(item, writer, clean and not token)
                if clean:
                    await _send(writer, {"closed": True})
            finally:
                self._clients.discard(task)
                writer.close()

    async def close(self) -> None:
        """Stop accepting leases, cancel active executions and release all owned instances."""
        if not self._server:
            return
        self._server.close()
        self._timer.cancel()
        await asyncio.gather(self._timer, return_exceptions=True)
        clients = list(self._clients)
        for task in clients:
            task.cancel()
        await asyncio.gather(*clients, return_exceptions=True)
        await self._server.wait_closed()
        try:
            for item in list(self._pool):
                with contextlib.suppress(Exception):
                    await self._retire(item)
            await self._backend.close()
            if self._pool or self._failed:
                raise RuntimeError("Incomplete instance cleanup")
            self._guard.truncate(0)
            self._guard.flush()
        finally:
            self._path.unlink(missing_ok=True)
            self._guard.close()
            self._server = None


class _Capacity(RuntimeError):
    pass
