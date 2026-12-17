"""Public lifecycle, policy enforcement and versioned volume transactions."""

from __future__ import annotations

import asyncio
import base64
import inspect
import json
import re
import time
from collections.abc import Awaitable, Callable, Mapping, Sequence
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass, field, replace
from types import MappingProxyType
from typing import TYPE_CHECKING, Generic, Literal, Protocol, TypeVar
from uuid import uuid4

from ._budget import Budget
from ._command import command_parser as _command_parser
from ._metadata import DirectoryCache
from ._workspace import Transfer
from .config import ResourceLimits, SandboxPermissions, _environment
from .plugins import (
    ExecutionEndEvent,
    ExecutionStartEvent,
    InstanceOpenEvent,
    SandboxPlugin,
    SessionCloseEvent,
    SessionOpenEvent,
    WorkspaceTransferEvent,
    _dispatch,
    _prepare_plugins,
)
from .runtimes import BashRuntime, NodeRuntime, PythonRuntime, _runtime_names
from .vfs import VirtualFileSystem, _file, _merge_mounts
from .volumes import (
    VOLUME_MAX_BYTES,
    DirectoryVolume,
    HttpVolume,
    MemoryVolume,
    Volume,
    VolumeCapabilities,
    VolumeEntry,
    VolumeMounts,
    sha256_digest,
)


def _id():
    return uuid4().hex


def _valid(name: str) -> str:
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Expected a nonblank identifier")
    # Reject lone surrogates before hashing or passing an ID to a callback.
    name.encode("utf-8")
    return name


@dataclass(frozen=True)
class SandboxIdentity:
    """Host-defined isolation key. Increment version to start a new storage and idle VM namespace."""

    key: str = field(default_factory=_id)
    version: int = 1

    def __post_init__(self):
        _valid(self.key)
        if type(self.version) is not int or not 1 <= self.version <= 2**53 - 1:
            raise ValueError("Invalid version")


def _identity(value: SandboxIdentity | str) -> SandboxIdentity:
    if isinstance(value, SandboxIdentity):
        return value
    return SandboxIdentity(key=value)


@dataclass(frozen=True, init=False)
class SandboxStorage:
    """Derive portable storage keys. A session ID groups workspaces across runs without persisting files."""

    identity: SandboxIdentity
    session_id: str
    execution_id: str

    def __init__(
        self, identity: SandboxIdentity | str, session_id: str, execution_id: str
    ):
        object.__setattr__(self, "identity", _identity(identity))
        object.__setattr__(self, "session_id", _valid(session_id))
        object.__setattr__(self, "execution_id", _valid(execution_id))

    @property
    def root(self):
        i = self.identity
        payload = json.dumps(
            [i.key, i.version], ensure_ascii=False, separators=(",", ":")
        )
        return "sandboxes/" + sha256_digest(payload.encode())

    @property
    def shared(self):
        return self.root + "/shared"

    @property
    def session(self):
        return self.root + "/sessions/" + sha256_digest(self.session_id.encode())

    @property
    def workspace(self):
        return self.session + "/workspace"

    @property
    def snapshots(self):
        return self.session + "/snapshots/" + sha256_digest(self.execution_id.encode())


@dataclass(frozen=True)
class SessionScope:
    """Trusted context. Commands see the effective call environment, services see session defaults."""

    identity: SandboxIdentity
    session_id: str
    execution_id: str
    permissions: SandboxPermissions
    sandbox_id: str = field(default_factory=_id)
    env: Mapping[str, str] = field(default_factory=dict, repr=False, hash=False)
    limits: ResourceLimits = field(default_factory=ResourceLimits)

    def __post_init__(self):
        object.__setattr__(self, "env", _environment(self.env))

    @property
    def storage(self):
        """Derive stable keys for an external storage implementation."""
        return SandboxStorage(self.identity, self.session_id, self.execution_id)


if TYPE_CHECKING:
    from pydantic import BaseModel

_Input = TypeVar("_Input", bound="BaseModel")
_Output = TypeVar("_Output", bound="BaseModel")


_RESERVED_COMMANDS = frozenset(
    [
        "bash",
        "sh",
        "python",
        "python3",
        "node",
        "env",
        "exit",
        "cd",
        "eval",
        "exec",
        "cat",
        "ls",
        "rm",
        "cp",
        "mv",
        "chmod",
        "mkdir",
        "printf",
        "echo",
        "pwd",
        "true",
        "false",
        "test",
        "export",
    ]
)


@dataclass(frozen=True)
class Command(Generic[_Input, _Output]):
    """Expose a host callback with Pydantic input and output models."""

    name: str
    input: type[_Input]
    output: type[_Output]
    handler: Callable[[SessionScope, _Input], _Output | Awaitable[_Output]]
    positionals: Sequence[str] = ()
    file_input: str | None = None
    file_output: str | None = None
    result_mode: Literal["value", "streams"] = "value"
    _parse: Callable = field(init=False, repr=False, compare=False)

    def __post_init__(self):
        from pydantic import BaseModel

        if (
            not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", self.name)
            or self.name in _RESERVED_COMMANDS
            or not callable(self.handler)
        ):
            raise ValueError("Reserved or invalid command")
        if not all(
            isinstance(model, type)
            and issubclass(model, BaseModel)
            and model is not BaseModel
            for model in (self.input, self.output)
        ):
            raise TypeError("Expected Pydantic input and output model classes")
        if self.result_mode not in ("value", "streams") or (
            self.file_output and self.result_mode != "streams"
        ):
            raise ValueError("File output requires streams result mode")
        if isinstance(self.positionals, (str, bytes)):
            raise TypeError("Expected positional fields")
        object.__setattr__(self, "positionals", tuple(self.positionals))
        object.__setattr__(
            self,
            "_parse",
            _command_parser(
                self.name,
                self.input.model_json_schema(),
                self.positionals,
                self.file_input,
                self.file_output,
            ),
        )

    async def _dispatch(self, scope, args, file=None):
        try:
            data = self._parse(args, file)
        except (ValueError, RecursionError):
            return CommandResult(stderr="Invalid command input\n", exit_code=2)
        result = await self.invoke(scope, data)
        if not result.exit_code and (self.file_output in data) != (
            result.file is not None
        ):
            return CommandResult(stderr="Invalid command output\n", exit_code=1)
        return result

    async def invoke(
        self, scope: SessionScope, input: _Input | dict[str, object]
    ) -> CommandResult:
        """Validate a structured request, run the handler and emit the checked output."""
        from pydantic import BaseModel

        # Keep rejected values, validation details and host exceptions off the wire.
        failure = CommandResult(stderr="Invalid command input\n", exit_code=2)
        with suppress(Exception):
            if isinstance(input, self.input):
                data = input.model_dump(round_trip=True, warnings="error")
                request = self.input.model_validate(data, by_name=True)
            elif isinstance(input, dict):
                request = self.input.model_validate(input)
            else:
                return failure
            failure = CommandResult(stderr="Command failed\n", exit_code=1)
            result = await _value(self.handler(scope, request))
            failure = CommandResult(stderr="Invalid command output\n", exit_code=1)
            # Do not trust a mutated or constructed model instance.
            if isinstance(result, BaseModel):
                result = result.model_dump(round_trip=True, warnings="error")
            checked = self.output.model_validate(result, by_name=True)
            data = checked.model_dump(mode="json", warnings="error")
            if self.result_mode == "streams":
                streams = CommandResult(**data)
                if (
                    type(streams.exit_code) is not int
                    or not 0 <= streams.exit_code <= 255
                    or not isinstance(streams.stdout, str)
                    or not isinstance(streams.stderr, str)
                    or (
                        streams.file is not None
                        and (
                            not isinstance(streams.file, str)
                            or len(streams.file.encode()) > 8 << 20
                        )
                    )
                ):
                    return failure
                out, err = len(streams.stdout.encode()), len(streams.stderr.encode())
                limit = scope.limits.output_bytes or 1 << 20
                if scope.limits.stderr_bytes is None:
                    if out + err > limit:
                        return failure
                elif out > limit or err > scope.limits.stderr_bytes:
                    return failure
                return replace(streams, file=None) if streams.exit_code else streams
            text = (
                data
                if isinstance(data, str)
                else json.dumps(
                    data, ensure_ascii=False, allow_nan=False, separators=(",", ":")
                )
                + "\n"
            )
            return CommandResult(stdout=text)
        return failure


@dataclass(frozen=True)
class CommandResult:
    """Output of a host command. A nonzero exit status indicates a command failure."""

    stdout: str = ""
    stderr: str = ""
    exit_code: int = 0
    file: str | None = None


@dataclass(frozen=True)
class SandboxResult:
    """Execution output with the session-local call ID and a separate timeout flag."""

    stdout: str = ""
    stderr: str = ""
    exit_code: int = 0
    timed_out: bool = False
    call_id: str = ""


class RuntimeExecutor(Protocol):
    """A session-bound callable for an application-owned handler. The host fixes the runtime and limits."""

    async def __call__(
        self,
        code: str,
        *,
        call_id: str | None = None,
        cancel_event: asyncio.Event | None = None,
    ) -> SandboxResult: ...


async def _value(x):
    return await x if inspect.isawaitable(x) else x


def _register(entries):
    registry = {}
    for cmd in entries:
        if not isinstance(cmd, Command):
            raise TypeError("Expected a Command instance")
        if cmd.name in registry:
            raise ValueError("Duplicate command")
        registry[cmd.name] = cmd
    return registry


class Sandbox:
    """Own the backend and shared capabilities for one identity. Close after all sessions have ended."""

    @classmethod
    def create(
        cls,
        *,
        identity: SandboxIdentity | str | None = None,
        runtimes: Sequence[str | BashRuntime | PythonRuntime | NodeRuntime] = (
            "bash",
            "python",
        ),
        env: Mapping[str, str] | None = None,
        mounts: VolumeMounts | None = None,
        vfs: VirtualFileSystem | None = None,
        plugins: Sequence[SandboxPlugin] = (),
        **kwargs,
    ):
        """Configure shared defaults without starting a worker or allocating a virtual machine."""
        return cls(
            identity=identity,
            runtimes=runtimes,
            env=env,
            mounts=mounts,
            vfs=vfs,
            plugins=plugins,
            **kwargs,
        )

    def __init__(
        self,
        *,
        identity: SandboxIdentity | str | None = None,
        runtimes: Sequence[str | BashRuntime | PythonRuntime | NodeRuntime] = (
            "bash",
            "python",
        ),
        env: Mapping[str, str] | None = None,
        backend=None,
        limits: ResourceLimits | None = None,
        workspace_mode: Literal["sync", "incremental"] = "sync",
        workspace_commit: Literal["success", "completed", "manual"] = "success",
        mounts: VolumeMounts | None = None,
        vfs: VirtualFileSystem | None = None,
        commands=(),
        services=None,
        permissions=None,
        plugins: Sequence[SandboxPlugin] = (),
    ):
        from .backends import local_backend

        self.identity = SandboxIdentity() if identity is None else _identity(identity)
        self._runtimes = _runtime_names(runtimes)
        self.env = _environment(env)
        self.backend = backend or local_backend()
        if workspace_mode not in ("sync", "incremental") or workspace_commit not in (
            "success",
            "completed",
            "manual",
        ):
            raise ValueError("Invalid workspace options")
        if workspace_mode == "incremental" and self.backend.name == "agentenv":
            raise NotImplementedError("AgentEnv cannot stream workspace blocks")
        if limits is not None and not isinstance(limits, ResourceLimits):
            raise TypeError("Expected ResourceLimits")
        self._limits = limits or ResourceLimits()
        self._mode = workspace_mode
        self._commit = workspace_commit
        self.permissions = permissions or SandboxPermissions()
        if vfs is not None:
            self.permissions = vfs._restrict(self.permissions)
        self.mounts = MappingProxyType(
            _merge_mounts(vfs._bindings() if vfs is not None else None, mounts)
        )
        if "/workspace" in self.mounts:
            raise ValueError("Workspace is private to spawn")
        self.commands = tuple(commands)
        _register(self.commands)
        self.services = dict(services or {})
        self._plugins = _prepare_plugins(plugins)
        self._active = {}

    @property
    def runtimes(self) -> tuple[Literal["bash", "python", "js", "ts"], ...]:
        """Enabled SDK entry points in host configuration order."""
        return self._runtimes

    def list(self):
        """Return metadata for the currently open sessions."""
        return [s.inspect() for s in self._active.values()]

    def get(self, sandbox_id):
        """Inspect one active session by its sandbox ID."""
        s = self._active.get(sandbox_id)
        return s.inspect() if s else None

    @asynccontextmanager
    async def spawn(
        self,
        session_id: str | None = None,
        *,
        execution_id: str | None = None,
        env: Mapping[str, str] | None = None,
        mounts: VolumeMounts | None = None,
        vfs: VirtualFileSystem | None = None,
        commands=(),
        services=None,
        permissions=None,
        defer_compute=True,
    ):
        """Open a fresh handle. Reusing session_id keeps the workspace key and opens a new default volume.

        Compute starts on the first command by default.
        """
        scope = SessionScope(
            self.identity,
            _id() if session_id is None else _valid(session_id),
            _id() if execution_id is None else _valid(execution_id),
            self.permissions.intersect(permissions),
            env=_environment(self.env, env),
            limits=self._limits,
        )
        if vfs is not None:
            scope = replace(scope, permissions=vfs._restrict(scope.permissions))
        session = SandboxSession(
            self,
            scope,
            _merge_mounts(
                self.mounts, vfs._bindings() if vfs is not None else None, mounts
            ),
            _register((*self.commands, *commands)),
            {**self.services, **(services or {})},
        )
        self._active[scope.sandbox_id] = session
        _dispatch(self._plugins, SessionOpenEvent(scope.sandbox_id, self.backend.name))
        try:
            if not defer_compute:
                await session._start()
            yield session
        finally:
            try:
                await session.close()
            finally:
                self._active.pop(scope.sandbox_id, None)
                _dispatch(
                    self._plugins,
                    SessionCloseEvent(scope.sandbox_id, self.backend.name),
                )

    async def close(self):
        """Release retained backend resources after all session handles have been closed."""
        if self._active:
            raise RuntimeError("Close active sessions first")
        await self.backend.close()


class SandboxSession:
    """A private workspace and a serial queue of executions. Host file and service calls can run independently."""

    def __init__(self, owner, scope, mounts: VolumeMounts, commands, services):
        self.owner, self.scope = owner, scope
        self.commands, self.services = commands, services
        self._lock = asyncio.Lock()
        self._jobs = {}
        self._states = {}
        self._handle = None
        self._http = {}
        self._chunk = None
        self._resources = set()
        self._pending = None
        self._token = _id() if owner._mode == "incremental" else None
        self._closed = False
        self.vfs = VirtualFileSystem(mounts, permissions=scope.permissions)
        if "/workspace" not in mounts:
            self.vfs.mount(
                "/workspace", MemoryVolume(capabilities=VolumeCapabilities.read_write())
            )
        self.mounts = self.vfs._bind(self._ensure)
        self._directory_binds()
        if scope.permissions.network != "deny" and not owner.backend.supports_network:
            raise NotImplementedError("Backend only supports offline execution")
        if commands and not owner.backend.supports_commands:
            raise NotImplementedError("Host commands unavailable")

    def _directory_binds(self):
        from .backends import DockerSandboxBackend, LinuxSandboxBackend

        permissions = self.scope.permissions
        result = {}
        for target, volume in self.mounts.items():
            if not isinstance(volume, DirectoryVolume) or volume.mode != "bind":
                continue
            if type(self.owner.backend) not in (
                LinuxSandboxBackend,
                DockerSandboxBackend,
            ):
                raise ValueError("bind requires a local Linux or Docker backend")
            if target == "/workspace":
                raise ValueError("bind is unavailable for /workspace")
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
            if (
                volume.capabilities.writable
                and not permissions.denies(target, True)
                and self.owner._commit == "manual"
            ):
                raise ValueError("Writable bind cannot use manual commit")
            for other, source in self.mounts.items():
                if (
                    other != target
                    and isinstance(source, DirectoryVolume)
                    and (
                        volume.root.is_relative_to(source.root)
                        or source.root.is_relative_to(volume.root)
                    )
                ):
                    raise ValueError("Overlapping bind directories")
            result[target[1:]] = str(volume.root)
        return result

    @property
    def runtimes(self) -> tuple[Literal["bash", "python", "js", "ts"], ...]:
        """The immutable runtime list selected by the sandbox owner."""
        return self.owner.runtimes

    @property
    def sandbox_id(self):
        return self.scope.sandbox_id

    @property
    def instance_id(self):
        return getattr(self._handle, "instance_id", None)

    def inspect(self):
        """Return execution states and mount names without exposing script text or file data."""
        return {
            "sandboxId": self.sandbox_id,
            "instanceId": self.instance_id,
            "mounts": list(self.mounts),
            "executions": dict(self._states),
        }

    def _ensure(self):
        if self._closed:
            raise RuntimeError("Session closed")

    async def _start(self):
        self._ensure()
        if not self._handle:
            self._handle = await self.owner.backend.open(self.scope)
            _dispatch(
                self.owner._plugins,
                InstanceOpenEvent(
                    self.sandbox_id, self.owner.backend.name, self.instance_id
                ),
            )
        return self._handle

    async def listdir(self, path: str) -> list[VolumeEntry]:
        """List the visible children of a logical directory, excluding denied paths."""
        return await self.vfs.listdir(path)

    async def download(self, path, *, max_bytes=VOLUME_MAX_BYTES):
        """Read a logical file as bytes, rejecting content above the supplied byte limit."""
        return await self.vfs.download(path, max_bytes=max_bytes)

    async def read_file(self, path):
        """Decode a logical file as UTF-8."""
        return await self.vfs.read_file(path)

    async def upload(self, path, data, *, exclusive=False):
        """Conditionally replace a file or create it. Exclusive mode always requests a new file."""
        return await self.vfs.upload(path, data, exclusive=exclusive)

    async def write_file(self, path, text, **kwargs):
        """Encode text as UTF-8 and apply the same version checks as a binary upload."""
        return await self.vfs.write_file(path, text, **kwargs)

    async def mkdir(self, path):
        return await self.vfs.mkdir(path)

    async def remove(self, path, *, directory=False):
        return await self.vfs.remove(path, directory=directory)

    async def rename(self, path, target):
        """Move an entry within a single volume after checking both paths."""
        return await self.vfs.rename(path, target)

    async def archive(self) -> bytes:
        """Immediately export the visible workspace as a ZIP, without waiting for queued scripts."""
        return await self.vfs.snapshot()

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

        return await asyncio.create_task(run())

    async def call(self, name, input):
        """Invoke a trusted host service without booting compute or registering a shell command."""
        self._ensure()
        if name not in self.services:
            raise PermissionError("Unknown service")
        return await _value(self.services[name](self.scope, input))

    async def _dispatch(self, frame, scope, directories):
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
                name not in self.commands
                or not isinstance(args, list)
                or len(args) > 256
                or not all(isinstance(a, str) and len(a) <= 8192 for a in args)
            ):
                raise PermissionError("Invalid command")
            file = None
            if "file" in frame:
                data = base64.b64decode(frame["file"], validate=True)
                if len(data) > 2 << 20:
                    raise ValueError("File exceeds limit")
                file = data.decode()
            directories.clear()
            r = await self.commands[name]._dispatch(scope, args, file)
            result = {"stdout": r.stdout, "stderr": r.stderr, "exitCode": r.exit_code}
            if r.file is not None:
                result["file"] = r.file
            # One ordered byte stream keeps UTF-8 boundaries and file data independent.
            parts = [
                result[k].encode() for k in ("stdout", "stderr", "file") if k in result
            ]
            sizes = [len(part) for part in parts]
            if self.commands[name].result_mode == "value" and sizes[0] > 8 << 20:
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
                self._http.get("/" + path.split("/")[1]),
            )
        if op in ("stat", "read"):
            if op == "stat":
                parent, _, name = path.rpartition("/")
                _, index = await directories.get(parent)
                child = index.get(name)
                if child is None:
                    raise FileNotFoundError(path)
                if child.type == "directory":
                    return {"dir": True}
            v, p = self.vfs._resolve(path, "read")
            v = self._http.get("/" + path.split("/")[1], v)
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
            if type(v) is MemoryVolume:
                # Slice immutable source bytes without materializing a fallback copy.
                data = v._data(p)[offset : offset + length]
            elif type(v).read_range is Volume.read_range:
                whole = await directories.whole(path, v, p)
                data = whole[offset : offset + length]
            else:
                data = await v.read_range(p, offset, length)
            if len(data) > length:
                budget.fail("Oversized volume read")
            return base64.b64encode(data).decode()
        if op == "create":
            return await self.upload(path, b"", exclusive=True)
        if op in ("truncate", "write"):
            v, p = self.vfs._resolve(path, "read")
            old = await directories.whole(path, v, p)
            offset = frame.get("offset", frame.get("size"))
            if not 0 <= offset <= VOLUME_MAX_BYTES:
                raise ValueError("Invalid offset")
            extra = base64.b64decode(frame.get("data", ""))
            if len(extra) > budget.chunk or offset + len(extra) > budget.fallback:
                budget.fail("Volume write exceeds whole-file fallback limit")
            return await self.upload(
                path,
                old[:offset].ljust(offset, b"\0")
                + extra
                + (old[offset + len(extra) :] if op == "write" else b""),
            )
        if op == "mkdir":
            return await self.mkdir(path)
        if op in ("unlink", "rmdir"):
            return await self.remove(path, directory=op == "rmdir")
        if op == "rename":
            return await self.rename(path, frame["to"])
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
            self.vfs._resource(target, source)
            if source is None:
                self._resources.remove(target)
            else:
                self._resources.add(target)

        await self._workspace_job(update)

    async def commit(self) -> None:
        """Apply pending staged changes after checking the original versions."""

        async def apply():
            if self._pending is None:
                raise RuntimeError("No pending changes")
            await self.vfs._publish(*self._pending)
            self._pending = None

        await self._workspace_job(apply)

    async def discard(self) -> None:
        """Drop a pending staged result without writing any files."""

        async def drop():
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
    ):
        """Keep private workspaces staged. Serve eligible service volumes on demand."""
        if self._pending is not None:
            raise RuntimeError("Commit or discard pending changes first")
        limits = self.scope.limits
        transfer = (
            Transfer(
                self.vfs,
                min(limits.file_bytes or VOLUME_MAX_BYTES, VOLUME_MAX_BYTES),
                limits.workspace_bytes or 256 << 20,
                limits.files or 4096,
            )
            if self._token
            else None
        )
        backend = self.owner.backend
        binds = self._directory_binds()
        self._live = set()
        read_only_live = backend.volume_mode in ("webdav", "projfs")
        directories = DirectoryCache(self.vfs, budget)
        trees = {}
        original = {}
        writable = []
        for k, v in self.mounts.items():
            name = k[1:]
            if v.capabilities.writable and not self.scope.permissions.denies(k, True):
                writable.append(name)
            if name in binds:
                trees[name] = {}
                continue
            if (
                (
                    backend.volume_mode == "fuse"
                    or (
                        read_only_live
                        and name not in writable
                        and v.capabilities.read
                        and v.capabilities.listdir
                    )
                )
                and k != "/workspace"
                and not isinstance(v, DirectoryVolume)
                and not self.scope.permissions.denies(k)
            ):
                if backend.name == "macos" and name in writable:
                    raise NotImplementedError("Writable service volumes require sync")
                if type(v) is HttpVolume:
                    self._http[k] = v._view(budget)
                self._live.add(k)
                trees[name] = {}
            else:
                original[name] = await self.vfs._tree(
                    k, transfer if name == "workspace" else None
                )
                trees[name] = dict(original[name][0])
        if cwd is not None:
            self.vfs._resolve(cwd, "listdir")
            mount = _file(cwd)[0]
            if "/" + mount in self._live:
                async with budget.io(budget.directory_bytes):
                    await directories.get(cwd)
            elif mount not in binds:
                await self.listdir(cwd)
        if entry is not None:
            root, rel = _file(entry)
            if root in binds:
                self.vfs._resolve(entry, "read")
            elif "/" + root in self._live:
                volume, name = self.vfs._resolve(entry, "read")
                volume = self._http.get("/" + root, volume)
                async with budget.io(budget.fallback):
                    if type(volume).stat is Volume.stat:
                        if await volume._metadata_size(name) is None:
                            await directories.whole(entry, volume, name)
                    elif (await volume.stat(name)).is_dir:
                        raise IsADirectoryError(entry)
            elif trees[root].get(rel) is None:
                raise FileNotFoundError(entry)
        handle = await self._start()

        async def dispatch(frame):
            if transfer and frame.get("op") == "phase":
                seconds = {
                    "execute": timeout + 10,
                    "collect": limits.transfer_seconds or 120,
                }[frame["stage"]]
                deadline.reschedule(asyncio.get_running_loop().time() + seconds)
                return True
            if transfer and frame.get("op") == "workspace":
                return await transfer.dispatch(frame)
            if frame.get("op") != "volume":
                return await self._dispatch(frame, scope, directories)
            method = frame.get("method")
            amount = 0
            if method in ("list", "stat"):
                amount = budget.directory_bytes
            elif method == "read":
                source, _ = self.vfs._resolve(frame["path"], "read")
                amount = budget.chunk
                if type(source) is HttpVolume or (
                    type(source) is not MemoryVolume
                    and type(source).read_range is Volume.read_range
                ):
                    amount = max(amount, budget.fallback)
            elif method in ("write", "truncate"):
                amount = budget.fallback
            async with budget.io(amount):
                return await self._dispatch(frame, scope, directories)

        r = await handle.run(
            {
                "protocol": 7,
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
                "commands": list(self.commands),
                "commandFiles": {
                    k: [c.file_input or "", c.file_output or ""]
                    for k, c in self.commands.items()
                    if c.file_input or c.file_output
                },
                "trees": trees,
                **({"binds": binds} if binds else {}),
                "live": [k[1:] for k in self._live],
                "writable": writable,
                "denyWrite": list(
                    self.scope.permissions.deny_write + self.scope.permissions.deny_read
                ),
            },
            dispatch,
        )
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
        if (
            (
                r["exitCode"] == 0
                or (r["exitCode"] > 0 and self.owner._commit != "success")
            )
            and (
                not r.get("timedOut")
                or (
                    self.owner._commit != "success"
                    and r["exitCode"] == 124
                    and "trees" in r
                )
            )
            and not r.get("outputLimited")
        ):
            updates = r.get("trees", {})
            if transfer and "workspace" in writable:
                transfer.verify(original["workspace"][0], updates.get("workspace"))
            if self.owner._commit == "manual":
                self._pending = (updates, original, transfer)
            else:
                await self.vfs._publish(updates, original, transfer)
        return SandboxResult(
            r.get("stdout", ""),
            r.get("stderr", ""),
            r["exitCode"],
            r.get("timedOut", False),
        )

    def bind_runtime(
        self,
        kind: Literal["bash", "python", "js", "ts"],
        *,
        timeout: float = 30,
        max_output_bytes: int = 65536,
    ) -> RuntimeExecutor:
        """Bind one enabled runtime to a callback without creating tools or changing the agent."""
        self._ensure()
        if kind not in self.runtimes:
            raise ValueError("Unknown or disabled runtime")
        if not 0 < timeout <= 3600 or not 0 < max_output_bytes <= 32 << 20:
            raise ValueError("Invalid execution limits")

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
        kind: Literal["bash", "python", "js", "ts"],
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
        self.vfs._resolve(path, "read")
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
        if (
            key in self._states
            or not 0 < timeout <= 3600
            or not 0 < max_output_bytes <= 32 << 20
        ):
            raise ValueError("Invalid call or limits")
        limits = self.scope.limits
        timeout = min(timeout, limits.timeout or 3600)
        max_output_bytes = min(max_output_bytes, limits.output_bytes or 32 << 20)
        self._states[key] = "queued"

        async def run():
            async with self._lock:
                self._ensure()
                self._states[key] = "running"
                transfer = limits.transfer_seconds or 120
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
                        )
                    finally:
                        volume_budget.close()
                        self._http.clear()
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

    async def close(self):
        """Cancel queued and running work, then release the execution handle."""
        if self._closed:
            return
        self._closed = True
        active = list(self._jobs.values())
        for job in active:
            job.cancel()
        await asyncio.gather(*active, return_exceptions=True)
        async with self._lock:
            self._pending = None
            if self._handle:
                try:
                    if self._token:
                        await _purge_cache(self._handle, self._token)
                finally:
                    await self._handle.close()


async def _purge_cache(handle, token):
    async def unexpected(_):
        raise RuntimeError("Unexpected callback during cache cleanup")

    async with asyncio.timeout(10):
        await handle.run(
            {
                "protocol": 7,
                "kind": "bash",
                "code": "",
                "timeout": 5,
                "maxOutput": 1,
                "trees": {},
                "commands": [],
                "writable": [],
                "live": [],
                "denyWrite": [],
                "workspaceCache": token,
                "purgeCache": True,
            },
            unexpected,
        )
