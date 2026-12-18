from __future__ import annotations

import asyncio
import base64
import inspect
import time
import warnings
from collections.abc import Mapping, Sequence
from contextlib import contextmanager
from dataclasses import replace
from typing import TYPE_CHECKING

from ._budget import Budget
from ._limit_values import _DEFAULT_LIMITS
from ._metadata import DirectoryCache
from ._staging import StagedFiles, execution_result
from ._workspace import WORKSPACE, decode_block, encoded_size
from .config import (
    _environment,
    _execution_limits,
)
from .models import (
    RuntimeExecutor,
    SandboxResult,
    WorkspaceSyncResult,
    _id,
    _register,
    _valid,
    _value,
)
from .plugins import (
    ExecutionEndEvent,
    ExecutionResources,
    ExecutionStartEvent,
    InstanceOpenEvent,
    SessionInvalidatedEvent,
    WorkspaceTransferEvent,
    _dispatch,
)
from .runtimes import RuntimeKind
from .vfs import VirtualFileSystem, _file, _merge_mounts
from .views import _storage_paths
from .volumes import (
    VOLUME_MAX_BYTES,
    DirectoryVolume,
    MemoryVolume,
    Volume,
    VolumeCapabilities,
    VolumeMounts,
)

if TYPE_CHECKING:
    from .backends import BackendExecution


def _check_cleanup(task):
    if not task.cancelled() and task.exception() is not None:
        warnings.warn("Expired sandbox session cleanup failed", RuntimeWarning)


class SandboxProcess:
    """Bounded binary stdin/stdout for a process running under the session policy."""

    def __init__(self, session, args):
        self._pending = bytearray()
        self._reader = asyncio.StreamReader()
        self._size = 0
        self._eof = self._seen = False
        self._task = asyncio.create_task(session._enqueue(*args, self._exchange))
        self._task.add_done_callback(lambda _: self._reader.feed_eof())

    def _exchange(self, frame):
        self._seen = True
        if frame.get("data"):
            chunk = base64.b64decode(frame["data"], validate=True)
            if len(chunk) > 65536 or self._size >= 262144:
                raise ValueError("Invalid process frame")
            self._size += len(chunk)
            self._reader.feed_data(chunk)
        size = 0 if frame.get("blocked") else 65536
        data = bytes(self._pending[:size])
        del self._pending[:size]
        return {
            "data": base64.b64encode(data).decode(),
            "eof": self._eof and not data,
            "paused": self._size >= 262144,
        }

    async def write(self, data: bytes) -> None:
        if not isinstance(data, bytes) or len(data) > 262144:
            raise ValueError("Expected at most 256 KiB")
        while not self._task.done() and not self._eof:
            if len(self._pending) + len(data) <= 262144:
                self._pending.extend(data)
                return
            await asyncio.sleep(0.01)
        raise BrokenPipeError("Process closed")

    def end(self) -> None:
        self._eof = True

    async def read(self, length: int = 65536) -> bytes:
        if type(length) is not int or not 0 < length <= 262144:
            raise ValueError("Invalid block size")
        data = await self._reader.read(length)
        self._size -= len(data)
        return data

    async def wait(self) -> SandboxResult:
        result = await self._task
        if not self._seen and not result.exit_code:
            raise RuntimeError("Backend did not open a process channel")
        return result

    def kill(self) -> None:
        self._task.cancel()


class SandboxSession:
    """A private workspace and a serial queue of executions. Host file and service calls can run independently."""

    def __init__(self, owner, scope, mounts: VolumeMounts, commands, services):
        self.owner, self.scope = owner, scope
        self.commands, self.services = commands, services
        self._lock = asyncio.Lock()
        self._jobs = {}
        self._states = {}
        self._last_sync = None
        self._opening = None
        self._handle: BackendExecution | None = None
        self._instance_id = None
        self._chunk = None
        self._resources = set()
        self._pending = None
        self._token = _id() if owner._mode == "incremental" else None
        self._closing = None
        self._created = self._last = time.monotonic()
        self._busy = 0
        self.vfs = VirtualFileSystem(mounts, permissions=scope.permissions)
        self.vfs._fallback = min(
            scope.limits.io_inflight_bytes or _DEFAULT_LIMITS["io_inflight_bytes"],
            scope.limits.volume_fallback_bytes
            if scope.limits.volume_fallback_bytes is not None
            else _DEFAULT_LIMITS["volume_fallback_bytes"],
        )
        if WORKSPACE not in mounts:
            self.vfs.mount(
                WORKSPACE, MemoryVolume(capabilities=VolumeCapabilities.read_write())
            )
        self.mounts = self.vfs._bind(self._ensure, self._activity)
        self._plan_mounts(self.mounts)
        if (
            scope.permissions.network != "deny"
            and owner.backend.supports_network is not True
        ):
            raise NotImplementedError("Backend only supports offline execution")
        if commands and owner.backend.supports_commands is not True:
            raise NotImplementedError("Host commands unavailable")

    def _plan_mounts(self, volumes):
        """Validate the entire candidate before exposing any new host directory."""
        from .backends import DockerSandboxBackend, LinuxSandboxBackend

        permissions = self.scope.permissions
        backend = self.owner.backend
        mode = backend.volume_mode
        result = {}
        for target, volume in volumes.items():
            caps = volume.capabilities
            writable = caps.writable and not permissions.denies(target, True)
            name = target[1:]
            if not isinstance(volume, DirectoryVolume) or volume.mode != "bind":
                live = (
                    target != WORKSPACE
                    and not isinstance(volume, DirectoryVolume)
                    and not permissions.denies(target)
                    and (
                        mode == "fuse"
                        or (
                            mode in ("webdav", "projfs")
                            and not writable
                            and caps.read
                            and caps.listdir
                        )
                    )
                )
                if live and writable and backend.read_only_fuse:
                    raise NotImplementedError("Writable service volumes require sync")
                result[name] = {"mode": mode if live else "sync", "writable": writable}
                continue
            if type(self.owner.backend) not in (
                LinuxSandboxBackend,
                DockerSandboxBackend,
            ):
                raise ValueError("bind requires a local Linux or Docker backend")
            if target == WORKSPACE:
                raise ValueError(f"bind is unavailable for {WORKSPACE}")
            if type(volume) is not DirectoryVolume or volume.capabilities not in (
                VolumeCapabilities.read_only(),
                VolumeCapabilities.read_write(),
            ):
                raise ValueError(
                    "bind requires a complete read-only or read-write directory"
                )
            if permissions.denies(target) or any(
                path.startswith(target + "/")
                for path in permissions.deny_read + permissions.deny_write
            ):
                raise PermissionError("bind cannot filter paths inside a directory")
            if writable and self.owner._commit == "manual":
                raise ValueError("Writable bind cannot use manual commit")
            for other, mounted in volumes.items():
                if other != target and any(
                    volume.root.is_relative_to(root) or root.is_relative_to(volume.root)
                    for root in _storage_paths(mounted)
                ):
                    raise ValueError("Overlapping bind directories")
            result[name] = {
                "mode": "bind",
                "source": str(volume.root),
                "writable": writable,
            }
        return result

    @property
    def runtimes(self) -> tuple[RuntimeKind, ...]:
        """The immutable runtime list selected by the sandbox owner."""
        return self.owner.runtimes

    @property
    def sandbox_id(self):
        return self.scope.sandbox_id

    @property
    def instance_id(self):
        return self._instance_id

    def inspect(self):
        """Return execution states and mount names without exposing script text or file data."""
        return {
            "sandboxId": self.sandbox_id,
            "instanceId": self.instance_id,
            "mounts": list(self.mounts),
            "executions": dict(self._states),
        }

    def _remaining(self, now):
        if self._closing is not None:
            return float("inf")
        policy = self.owner._lifecycle
        deadline = (
            self._created + policy.session_max_seconds
            if policy.session_max_seconds
            else float("inf")
        )
        if policy.session_idle_seconds and not self._busy and not self._jobs:
            deadline = min(deadline, self._last + policy.session_idle_seconds)
        return deadline - now

    def _ensure(self):
        if self._closing is not None:
            raise RuntimeError("Session closed")
        if self._remaining(time.monotonic()) <= 0:
            self._begin_close("instance_expired").add_done_callback(_check_cleanup)
            raise RuntimeError("Session closed")

    @contextmanager
    def _activity(self):
        self._ensure()
        self._busy += 1
        try:
            yield
        finally:
            self._last = time.monotonic()
            self._busy -= 1

    async def _preallocate(self):
        with self._activity():
            self._opening = asyncio.create_task(self._start())
            try:
                await self._opening
                self._ensure()
            finally:
                self._opening = None

    async def _start(self):
        self._ensure()
        if not self._handle:
            self._handle = await self.owner.backend.open(self.scope)
            self._instance_id = getattr(self._handle, "instance_id", None)
            _dispatch(
                self.owner._plugins,
                InstanceOpenEvent(
                    self.sandbox_id, self.owner.backend.name, self.instance_id
                ),
            )
        return self._handle

    async def snapshot(self) -> bytes:
        """Capture a workspace ZIP after previously queued scripts have finished."""
        return await self._workspace_job(self.vfs.snapshot)

    async def restore(self, data: bytes, *, replace: bool = False) -> None:
        """Serialize a workspace restore with scripts. Replacing visible contents requires explicit opt-in."""
        await self._workspace_job(lambda: self.vfs.restore(data, replace=replace))

    async def _workspace_job(self, operation):
        # Queue with create_task like _enqueue, so a just-submitted script gets
        # its turn before a snapshot even when it hasn't acquired the lock yet.
        async def run():
            async with self._lock:
                self._ensure()
                return await operation()

        with self._activity():
            return await asyncio.create_task(run())

    async def call(self, name, input):
        """Invoke a trusted host service without booting compute or registering a shell command."""
        with self._activity():
            if name not in self.services:
                raise PermissionError("Unknown service")
            return await _value(self.services[name](self.scope, input))

    async def _dispatch(self, frame, scope, directories, commands):
        """Resolve runtime callbacks against the current session only."""
        if frame.get("op") == "commandChunk":
            offset = frame["offset"]
            if not self._chunk or offset != self._chunk[0]:
                raise ValueError("Unexpected block")
            data = self._chunk[1]
            end = min(offset + (256 << 10), len(data))
            self._chunk = (end, data) if end < len(data) else None
            return base64.b64encode(data[offset:end]).decode()
        if frame.get("op") == "command":
            name = frame["name"]
            args = frame.get("args")
            if (
                name not in commands
                or not isinstance(args, list)
                or len(args) > 256
                or not all(isinstance(a, str) and len(a) <= 8192 for a in args)
            ):
                raise PermissionError("Invalid command")
            file = None
            if "file" in frame:
                file = decode_block(frame["file"], 2 << 20).decode()
            directories.clear()
            r = await commands[name]._dispatch(scope, args, file)
            result = {"stdout": r.stdout, "stderr": r.stderr, "exitCode": r.exit_code}
            if r.file is not None:
                result["file"] = r.file
            # One ordered byte stream keeps UTF-8 boundaries and file data independent.
            parts = [
                result[k].encode() for k in ("stdout", "stderr", "file") if k in result
            ]
            sizes = [len(part) for part in parts]
            if commands[name].result_mode == "value" and sizes[0] > 8 << 20:
                return {
                    "stdout": "",
                    "stderr": "Command output too large\n",
                    "exitCode": 1,
                }
            if sum(sizes) > 256 << 10:
                self._chunk = (0, b"".join(parts))
                return {"exitCode": r.exit_code, "bytes": sizes}
            return result
        if frame.get("op") != "volume":
            raise ValueError("Invalid frame")
        op, path = frame["method"], frame["path"].removesuffix("/")
        if "/" + path.split("/")[1] not in self._live:
            raise PermissionError(path)
        budget = directories.budget
        if op == "list":
            return await directories.page(
                path,
                frame.get("offset", 0),
                frame.get("details", False),
            )
        if op in ("stat", "read"):
            if op == "stat":
                parent, _, name = path.rpartition("/")
                _, index = await directories.get(parent, name)
                child = index.get(name)
                if child is None:
                    raise FileNotFoundError(path)
                if child.type == "directory":
                    return {"dir": True}
            v, p = directories.vfs._resolve(path, "read")
            v, p = directories.reader(v, p)
            if op == "stat":
                size = child.size
                if size is None:
                    size = await directories.size(path, v, p)
                return {"size": size}
            offset, length = frame["offset"], frame["length"]
            if (
                type(offset) is not int
                or offset < 0
                or type(length) is not int
                or not 0 <= length <= budget.chunk
            ):
                budget.fail("Volume chunk limit exceeded")
            if v.range_mode == "whole":
                whole = await directories.whole(path, v, p)
                data = whole[offset : offset + length]
            else:
                data = await v.read_range(p, offset, length)
            if len(data) > length:
                budget.fail("Oversized volume read")
            return base64.b64encode(data).decode()
        if op == "create":
            return await directories.vfs.upload(path, b"", exclusive=True)
        if op in ("truncate", "write"):
            v, p = directories.vfs._resolve(path, "read")
            old = await directories.whole(path, v, p)
            offset = frame.get("offset", frame.get("size"))
            if type(offset) is not int or not 0 <= offset <= VOLUME_MAX_BYTES:
                raise ValueError("Invalid offset")
            encoded = frame.get("data", "")
            if encoded_size(encoded) > min(budget.chunk, budget.fallback - offset):
                budget.fail("Volume write exceeds whole-file fallback limit")
            extra = base64.b64decode(encoded, validate=True)
            return await directories.vfs.upload(
                path,
                old[:offset].ljust(offset, b"\0")
                + extra
                + (old[offset + len(extra) :] if op == "write" else b""),
            )
        if op == "mkdir":
            return await directories.vfs.mkdir(path)
        if op in ("unlink", "rmdir"):
            return await directories.vfs.remove(path, directory=op == "rmdir")
        if op == "rename":
            return await directories.vfs.rename(path, frame["to"])
        raise ValueError("Unknown operation")

    async def set_resource(self, target: str, source: Volume | None) -> None:
        """Queue an authorized read-only resource for later scripts. Pass None to revoke it."""

        async def update():
            if self._pending is not None:
                raise RuntimeError("Commit or discard pending changes first")
            if target not in self._resources and (
                target in self.mounts or source is None
            ):
                raise ValueError("Cannot modify a static or unknown mount")
            self.vfs._resource(target, source, self._plan_mounts)
            if source is None:
                self._resources.remove(target)
            else:
                self._resources.add(target)

        await self._workspace_job(update)

    @property
    def last_sync(self) -> WorkspaceSyncResult | None:
        """Latest staged changes, including pending paths after manual commit or failure."""
        return self._last_sync

    async def _publish(self, staged):
        try:
            await staged.commit()
        except BaseException:
            self._last_sync = staged.report("failed")
            raise
        self._last_sync = staged.report("committed")

    async def commit(self) -> None:
        """Apply pending staged changes after checking the original versions."""

        async def apply():
            if self._pending is None:
                raise RuntimeError("No pending changes")
            await self._publish(self._pending)
            self._pending = None

        await self._workspace_job(apply)

    async def discard(self) -> None:
        """Drop a pending staged result without writing any files."""

        async def drop():
            if self._pending:
                self._last_sync = self._pending.report("discarded")
            self._pending = None

        await self._workspace_job(drop)

    async def _execute(
        self,
        kind,
        code,
        timeout,
        max_output_bytes,
        scope,
        entry,
        argv,
        cwd,
        stdin,
        deadline,
        budget,
        exchange=None,
    ):
        """Keep private workspaces staged. Serve eligible service volumes on demand."""
        if self._pending is not None:
            raise RuntimeError("Commit or discard pending changes first")
        self._last_sync = None
        limits = self.scope.limits
        backend = self.owner.backend
        volumes, vfs, commands = self.mounts, self.vfs, self.commands
        for plugin in self.owner._plugins:
            if plugin.on_before_execute is None:
                continue
            resources = plugin.on_before_execute(scope)
            if inspect.isawaitable(resources):
                resources = await resources
            if not isinstance(resources, ExecutionResources):
                raise TypeError("Expected ExecutionResources")
            self._ensure()
            scope = replace(scope, env=_environment(scope.env, resources.env))
            commands = _register((*commands.values(), *resources.commands))
            if commands and backend.supports_commands is not True:
                raise NotImplementedError("Host commands unavailable")
            extra = _merge_mounts(resources.mounts)
            if any(v.capabilities.writable for v in extra.values()):
                raise ValueError("Execution resources must be read-only")
            if extra:
                volumes = _merge_mounts(volumes, extra)
        if volumes is not self.mounts:
            vfs = VirtualFileSystem(volumes, permissions=scope.permissions)
            vfs._fallback = self.vfs._fallback
            vfs._bind(self._ensure, self._activity)
        if entry is not None:
            vfs._resolve(entry, "read")
        mounts = self._plan_mounts(volumes)
        staged = StagedFiles(vfs, limits, bool(self._token), backend.shared_sync_input)
        self._live = await staged.prepare(mounts)
        transfer = staged.transfer
        directories = DirectoryCache(vfs, budget)
        if cwd is not None:
            vfs._resolve(cwd, "listdir")
            mount = _file(cwd)[0]
            if "/" + mount in self._live:
                async with budget.io(budget.directory_bytes):
                    await directories.get(cwd, limit=1)
            elif mounts[mount]["mode"] != "bind":
                await vfs.listdir(cwd)
        if entry is not None:
            root, rel = _file(entry)
            if mounts.get(root, {}).get("mode") == "bind":
                vfs._resolve(entry, "read")
            elif "/" + root in self._live:
                volume, name = vfs._resolve(entry, "read")
                volume, name = directories.reader(volume, name)
                async with budget.io(budget.fallback):
                    if type(volume).stat is Volume.stat:
                        if await volume._metadata_size(name) is None:
                            await directories.whole(entry, volume, name)
                    elif (await volume.stat(name)).is_dir:
                        raise IsADirectoryError(entry)
            elif mounts.get(root, {}).get("files", {}).get(rel) is None:
                raise FileNotFoundError(entry)
        handle = await self._start()

        async def dispatch(frame):
            if not active:
                raise RuntimeError("Execution callback expired")
            if exchange and frame.get("op") == "pipe":
                return exchange(frame)
            if transfer and frame.get("op") == "phase":
                seconds = {
                    "execute": timeout + 10,
                    "collect": limits.transfer_seconds
                    or _DEFAULT_LIMITS["transfer_seconds"],
                }[frame["stage"]]
                deadline.reschedule(asyncio.get_running_loop().time() + seconds)
                return True
            if transfer and frame.get("op") == "workspace":
                return await transfer.dispatch(frame)
            if frame.get("op") != "volume":
                return await self._dispatch(frame, scope, directories, commands)
            method = frame.get("method")
            amount = 0
            if method in ("list", "stat"):
                amount = budget.directory_bytes
            elif method == "read":
                source, _ = directories.reader(*vfs._resolve(frame["path"], "read"))
                amount = budget.chunk
                if source.range_mode != "range":
                    amount = max(amount, budget.fallback)
            elif method in ("write", "truncate"):
                amount = budget.fallback
            async with budget.io(amount):
                return await self._dispatch(frame, scope, directories, commands)

        request = {
            "protocol": 9,
            **({"duplex": True} if exchange else {}),
            **({"workspaceCache": self._token} if transfer else {}),
            "collectOnFailure": self.owner._commit != "success",
            **({"entry": entry} if entry is not None else {}),
            "env": dict(scope.env),
            "kind": kind,
            "argv": list(argv),
            **({"cwd": cwd} if cwd is not None else {}),
            **({"stdin": stdin} if stdin is not None else {}),
            "code": code,
            "timeout": timeout,
            "maxOutput": max_output_bytes,
            "limits": limits._frame(),
            "commands": list(commands),
            "commandFiles": {
                k: [c.file_input or "", c.file_output or ""]
                for k, c in commands.items()
                if c.file_input or c.file_output
            },
            "mounts": mounts,
            "denyWrite": list(
                self.scope.permissions.deny_write + self.scope.permissions.deny_read
            ),
        }
        active = True
        try:
            r = await handle.run(request, dispatch)
        finally:
            active = False
        # A provider can swallow cancellation while finishing remote cleanup.
        # A late reply must not make the cancelled job publish staged writes.
        if asyncio.current_task().cancelling():
            raise asyncio.CancelledError
        if budget.error:
            raise budget.error
        if transfer:
            _dispatch(
                self.owner._plugins,
                WorkspaceTransferEvent(
                    self.sandbox_id,
                    backend.name,
                    transfer.sent_bytes,
                    transfer.received_bytes,
                ),
            )
        result = SandboxResult(
            **execution_result(r, max_output_bytes, limits.stderr_bytes)
        )
        collect_failure = self.owner._commit != "success" and result.exit_code > 0
        if (
            (result.exit_code == 0 or collect_failure)
            and (not result.timed_out or "trees" in r)
            and not result.output_limited
        ):
            try:
                staged.accept(r.get("trees", {}))
            except Exception:
                self._last_sync = staged.report("failed")
                raise
            if self.owner._commit == "manual":
                self._pending = staged
                self._last_sync = staged.report("pending")
            else:
                await self._publish(staged)
        else:
            self._last_sync = staged.report("skipped")
        return result

    def bind_runtime(
        self,
        kind: RuntimeKind,
        *,
        timeout: float = 30,
        max_output_bytes: int = 65536,
    ) -> RuntimeExecutor:
        """Bind one enabled runtime to a callback without creating tools or changing the agent."""
        self._ensure()
        if kind not in self.runtimes:
            raise ValueError("Unknown or disabled runtime")
        _execution_limits(self.scope.limits, timeout, max_output_bytes)

        async def execute(
            code: str,
            *,
            call_id: str | None = None,
            cancel_event: asyncio.Event | None = None,
        ) -> SandboxResult:
            if not isinstance(code, str) or not code.strip():
                raise ValueError("Expected nonempty code")
            if cancel_event is not None and cancel_event.is_set():
                raise asyncio.CancelledError
            pending = self.run(
                kind,
                code,
                call_id=call_id,
                timeout=timeout,
                max_output_bytes=max_output_bytes,
            )
            if cancel_event is None:
                return await pending
            job = asyncio.create_task(pending)
            stop = asyncio.create_task(cancel_event.wait())
            try:
                done, _ = await asyncio.wait(
                    (job, stop), return_when=asyncio.FIRST_COMPLETED
                )
                if job not in done:
                    raise asyncio.CancelledError
                return await job
            finally:
                job.cancel()
                stop.cancel()
                await asyncio.gather(job, stop, return_exceptions=True)

        return execute

    async def run(
        self,
        kind: RuntimeKind,
        code: str,
        *,
        timeout=30,
        max_output_bytes=1048576,
        argv: Sequence[str] = (),
        cwd: str | None = None,
        stdin: str | None = None,
        call_id=None,
        env: Mapping[str, str] | None = None,
    ) -> SandboxResult:
        """Serialize commands per session. The execution timeout excludes time spent waiting in the queue."""
        return await self._enqueue(
            kind, code, None, timeout, max_output_bytes, call_id, env, argv, cwd, stdin
        )

    async def run_file(
        self,
        path: str,
        *,
        timeout=30,
        max_output_bytes=1048576,
        argv: Sequence[str] = (),
        cwd: str | None = None,
        stdin: str | None = None,
        call_id=None,
        env: Mapping[str, str] | None = None,
    ) -> SandboxResult:
        """Run an existing mounted script by filename, using its extension to select an enabled runtime."""
        _file(path)
        kind = {
            "sh": "bash",
            "bash": "bash",
            "py": "python",
            "js": "js",
            "mjs": "js",
            "cjs": "js",
            "ts": "ts",
            "mts": "ts",
            "cts": "ts",
        }.get(path.rsplit(".", 1)[-1])
        if kind is None:
            raise ValueError("Unsupported script extension")
        return await self._enqueue(
            kind, "", path, timeout, max_output_bytes, call_id, env, argv, cwd, stdin
        )

    async def start_process(
        self,
        argv: Sequence[str],
        *,
        cwd: str | None = None,
        timeout: float = 30,
        max_output_bytes: int = 1048576,
    ) -> SandboxProcess:
        """Start a binary channel in one isolated execution view."""
        self._ensure()
        if not self.owner.backend.supports_process or "bash" not in self.runtimes:
            raise RuntimeError(
                "Backend or runtime does not support interactive processes"
            )
        if isinstance(argv, (bytes, str)) or not argv or not argv[0]:
            raise ValueError("Expected an executable")
        return SandboxProcess(
            self,
            (
                "bash",
                'exec -- "$@"',
                None,
                timeout,
                max_output_bytes,
                None,
                None,
                tuple(argv),
                cwd,
                "",
            ),
        )

    async def _enqueue(
        self,
        kind,
        code,
        entry,
        timeout,
        max_output_bytes,
        call_id,
        env,
        argv,
        cwd,
        stdin,
        exchange=None,
    ):
        self._ensure()
        if kind not in self.runtimes:
            raise ValueError("Unknown or disabled runtime")
        scope = (
            self.scope
            if env is None
            else replace(self.scope, env=_environment(self.scope.env, env))
        )
        if (
            isinstance(argv, (str, bytes))
            or not isinstance(argv, Sequence)
            or len(argv) > 256
            or not all(
                isinstance(a, str) and "\0" not in a and len(a.encode()) <= 8192
                for a in argv
            )
            or sum(len(a.encode()) + 1 for a in argv) > 65536
        ):
            raise ValueError("Invalid arguments")
        argv = tuple(argv)
        if stdin is not None and (
            not isinstance(stdin, str) or len(stdin.encode()) > 8 << 20
        ):
            raise ValueError("Invalid stdin")
        key = _id() if call_id is None else _valid(call_id)
        if key in self._states:
            raise ValueError("Duplicate call ID")
        limits = self.scope.limits
        timeout, max_output_bytes = _execution_limits(limits, timeout, max_output_bytes)
        self._states[key] = "queued"

        async def run():
            async with self._lock:
                self._ensure()
                self._states[key] = "running"
                transfer = (
                    limits.transfer_seconds or _DEFAULT_LIMITS["transfer_seconds"]
                )
                budget = transfer if self._token else timeout + transfer
                async with asyncio.timeout(budget) as deadline:
                    volume_budget = Budget(limits)
                    try:
                        return await self._execute(
                            kind,
                            code,
                            timeout,
                            max_output_bytes,
                            scope,
                            entry,
                            argv,
                            cwd,
                            stdin,
                            deadline,
                            volume_budget,
                            exchange,
                        )
                    finally:
                        volume_budget.close()
                        self._chunk = None

        started = time.monotonic()
        self._jobs[key] = asyncio.create_task(run())
        _dispatch(
            self.owner._plugins,
            ExecutionStartEvent(self.sandbox_id, self.owner.backend.name, key, kind),
        )
        try:
            try:
                result = await self._jobs[key]
            except TimeoutError as exc:
                raise TimeoutError("Sandbox transfer timed out") from exc
            self._states[key] = (
                "timed_out"
                if result.timed_out
                else "failed"
                if result.exit_code
                else "succeeded"
            )
            return replace(result, call_id=key)
        except asyncio.CancelledError:
            self._states[key] = "cancelled"
            raise
        except BaseException:
            self._states[key] = "failed"
            raise
        finally:
            self._last = time.monotonic()
            self._jobs.pop(key, None)
            _dispatch(
                self.owner._plugins,
                ExecutionEndEvent(
                    self.sandbox_id,
                    self.owner.backend.name,
                    key,
                    status=self._states[key],
                    elapsed_ms=round(1000 * (time.monotonic() - started)),
                ),
            )

    async def bash(self, code, *, env: Mapping[str, str] | None = None, **kwargs):
        """Run Bash with a timeout in seconds. Inspect the returned exit status even when the call resolves."""
        return await self.run("bash", code, env=env, **kwargs)

    async def python(self, code, *, env: Mapping[str, str] | None = None, **kwargs):
        """Run a fresh Python interpreter. Files persist across commands in this session, interpreter globals do not."""
        return await self.run("python", code, env=env, **kwargs)

    async def ts(
        self, code: str, *, env: Mapping[str, str] | None = None, **kwargs
    ) -> SandboxResult:
        """Run TypeScript as a Node.js ES module with erasable types and no type checking."""
        return await self.run("ts", code, env=env, **kwargs)

    async def js(self, code: str, *, env: Mapping[str, str] | None = None, **kwargs):
        """Run a fresh Node.js ES module. Enable js in Sandbox.create before use."""
        return await self.run("js", code, env=env, **kwargs)

    async def cancel(self, call_id):
        """Request cancellation by call ID. Return false when that call is no longer pending."""
        task = self._jobs.get(call_id)
        if not task:
            return False
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        return True

    async def invalidate(self, reason: str) -> None:
        """Revoke this session once, cancel work and prevent direct cloud reuse."""
        await asyncio.shield(self._begin_close(reason))

    def _begin_close(self, reason=None):
        if self._closing is None:
            if reason is not None and reason not in (
                "identity_changed",
                "configuration_changed",
                "permission_revoked",
                "instance_expired",
                "instance_reclaimed",
                "connection_lost",
            ):
                raise ValueError("Invalid session reason")
            self._closing = asyncio.create_task(self._release(reason))
            if reason:
                _dispatch(
                    self.owner._plugins,
                    SessionInvalidatedEvent(
                        self.sandbox_id, self.owner.backend.name, reason
                    ),
                )
        return self._closing

    async def close(self):
        """Cancel queued and running scripts, discard pending changes and release this session once."""
        await asyncio.shield(self._begin_close())

    async def _release(self, reason):
        try:
            active = list(self._jobs.values())
            if self._opening:
                active.append(self._opening)
            for job in active:
                job.cancel()
            await asyncio.gather(*active, return_exceptions=True)
            async with self._lock:
                if self._pending:
                    self._last_sync = self._pending.report("discarded")
                self._pending = None
                if self._handle:
                    try:
                        if self._token:
                            await _purge_cache(self._handle, self._token)
                    finally:
                        if reason and hasattr(self._handle, "_retire"):
                            self._handle._retire()
                        await self._handle.close()
        finally:
            self._handle = self._chunk = None
            self.vfs._detach()
            self.owner._forget(self)


async def _purge_cache(handle, token):
    async def unexpected(_):
        raise RuntimeError("Unexpected callback during cache cleanup")

    async with asyncio.timeout(10):
        await handle.run(
            {
                "protocol": 9,
                "kind": "bash",
                "code": "",
                "timeout": 5,
                "maxOutput": 1,
                "mounts": {},
                "commands": [],
                "denyWrite": [],
                "workspaceCache": token,
                "purgeCache": True,
            },
            unexpected,
        )
