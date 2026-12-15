"""Public lifecycle, policy enforcement and versioned volume transactions."""

from __future__ import annotations

import asyncio
import base64
import inspect
import io
import json
import re
import time
import zipfile
from collections.abc import Callable, Mapping, Sequence
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass, field, replace
from typing import Literal, Protocol
from uuid import uuid4

from .config import SandboxPermissions, _environment
from .runtimes import BashRuntime, NodeRuntime, PythonRuntime, _runtime_names
from .volumes import (
    LIMIT,
    DirectoryVolume,
    MemoryVolume,
    VolumeCapabilities,
    check,
    digest,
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
        return "sandboxes/" + digest(payload.encode())

    @property
    def shared(self):
        return self.root + "/shared"

    @property
    def session(self):
        return self.root + "/sessions/" + digest(self.session_id.encode())

    @property
    def workspace(self):
        return self.session + "/workspace"

    @property
    def snapshots(self):
        return self.session + "/snapshots/" + digest(self.execution_id.encode())


@dataclass(frozen=True)
class SessionScope:
    """Trusted context. Commands see the effective call environment, services see session defaults."""

    identity: SandboxIdentity
    session_id: str
    execution_id: str
    permissions: SandboxPermissions
    sandbox_id: str = field(default_factory=_id)
    env: Mapping[str, str] = field(default_factory=dict, repr=False, hash=False)

    def __post_init__(self):
        object.__setattr__(self, "env", _environment(self.env))

    @property
    def storage(self):
        """Derive stable keys for an external storage implementation."""
        return SandboxStorage(self.identity, self.session_id, self.execution_id)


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
class Command:
    """Expose a named host callback to scripts. Treat every argument as untrusted input."""

    name: str
    handler: Callable

    def __post_init__(self):
        if (
            not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", self.name)
            or self.name in _RESERVED_COMMANDS
            or not callable(self.handler)
        ):
            raise ValueError("Reserved or invalid command")


@dataclass(frozen=True)
class CommandResult:
    """Output of a host command. A nonzero exit status indicates a command failure."""

    stdout: str = ""
    stderr: str = ""
    exit_code: int = 0


@dataclass(frozen=True)
class SandboxResult(CommandResult):
    """Execution output with the session-local call ID and a separate timeout flag."""

    timed_out: bool = False
    call_id: str = ""


class Observer(Protocol):
    """Receive lifecycle metadata synchronously. Enqueue slow telemetry outside the execution path."""

    def record(self, event: dict) -> None: ...


class Logger(Protocol):
    """Accept a JSON event string. Do not put secrets in application-supplied IDs."""

    def info(self, message: str) -> None: ...


async def _value(x):
    return await x if inspect.isawaitable(x) else x


def _register(entries):
    registry = {}
    for cmd in entries:
        if cmd.name in registry:
            raise ValueError("Duplicate command")
        registry[cmd.name] = cmd.handler
    return registry


def _file(path):
    if not path.startswith("/"):
        raise ValueError("Use an absolute logical path")
    return check(path[1:]).split("/", 1)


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
        **kwargs,
    ):
        """Configure shared defaults without starting a worker or allocating a virtual machine."""
        return cls(identity=identity, runtimes=runtimes, env=env, **kwargs)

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
        mounts=(),
        commands=(),
        services=None,
        permissions=None,
        observer=None,
        logger=None,
        plugins=(),
    ):
        from .backends import local_backend

        self.identity = SandboxIdentity() if identity is None else _identity(identity)
        self._runtimes = _runtime_names(runtimes)
        self.env = _environment(env)
        self.backend = backend or local_backend()
        self.permissions = permissions or SandboxPermissions()
        self.mounts = tuple(mounts)
        if any(m.target == "/workspace" for m in mounts):
            raise ValueError("Workspace is private to spawn")
        self.commands = tuple(commands)
        _register(self.commands)
        self.services = dict(services or {})
        self._observers = ([observer] if observer else []) + list(plugins)
        self.logger = logger
        self._active = {}

    @property
    def runtimes(self) -> tuple[Literal["bash", "python", "js", "ts"], ...]:
        """Enabled SDK entry points in tool registration order."""
        return self._runtimes

    def _emit(self, op, scope, **fields):
        event = dict(
            op=op, sandboxId=scope.sandbox_id, backend=self.backend.name, **fields
        )
        # A failing telemetry sink must not interrupt a session or silence other sinks.
        for sink in self._observers:
            with suppress(Exception):
                sink.record(dict(event))
        if self.logger:
            with suppress(Exception):
                self.logger.info(json.dumps(event))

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
        mounts=(),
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
        )
        session = SandboxSession(
            self,
            scope,
            [*self.mounts, *mounts],
            _register((*self.commands, *commands)),
            {**self.services, **(services or {})},
        )
        self._active[scope.sandbox_id] = session
        self._emit("session.open", scope)
        try:
            if not defer_compute:
                await session._start()
            yield session
        finally:
            try:
                await session.close()
            finally:
                self._active.pop(scope.sandbox_id, None)
                self._emit("session.close", scope)

    async def close(self):
        """Release retained backend resources after all session handles have been closed."""
        if self._active:
            raise RuntimeError("Close active sessions first")
        await self.backend.close()


class SandboxSession:
    """A private workspace and a serial queue of executions. Host file and service calls can run independently."""

    def __init__(self, owner, scope, mounts, commands, services):
        self.owner, self.scope = owner, scope
        self.commands, self.services = commands, services
        self._lock = asyncio.Lock()
        self._jobs = {}
        self._states = {}
        self._handle = None
        self._closed = False
        self.mounts = {}
        for m in mounts:
            if m.target in self.mounts:
                raise ValueError("Duplicate mount")
            self.mounts[m.target] = m.source
        self.mounts.setdefault(
            "/workspace", MemoryVolume(capabilities=VolumeCapabilities.read_write())
        )
        for path in scope.permissions.deny_read + scope.permissions.deny_write:
            if "/" + path.split("/")[1] not in self.mounts:
                raise ValueError("Permission refers to unmounted volume")
        if scope.permissions.network != "deny" and not owner.backend.supports_network:
            raise NotImplementedError("Backend only supports offline execution")
        if commands and not owner.backend.supports_commands:
            raise NotImplementedError("Host commands unavailable")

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
            self.owner._emit("instance.open", self.scope, instanceId=self.instance_id)
        return self._handle

    def _resolve(self, path, op):
        """Check both permissions and provider capabilities before returning a volume-relative path."""
        self._ensure()
        parts = _file(path)
        volume = self.mounts.get("/" + parts[0])
        mutating = op not in ("listdir", "read")
        if (
            volume is None
            or not getattr(volume.capabilities, op)
            or self.scope.permissions.denies(path, mutating)
        ):
            raise PermissionError(path)
        if len(parts) == 1 and op != "listdir":
            raise ValueError("File path required")
        return volume, parts[1] if len(parts) == 2 else ""

    async def listdir(self, path):
        """List the visible children of a logical directory, excluding denied paths."""
        self._ensure()
        if path == "/":
            return [
                k[1:] + "/" for k in self.mounts if not self.scope.permissions.denies(k)
            ]
        v, p = self._resolve(path, "listdir")
        items = await v.listdir(p)
        for x in items:
            if "/" in check(x.removesuffix("/")):
                raise ValueError("Invalid directory entry")
        return [
            x
            for x in items
            if not self.scope.permissions.denies(path + "/" + x.removesuffix("/"))
        ]

    async def download(self, path, *, max_bytes=LIMIT):
        """Read a logical file as bytes, rejecting content above the supplied byte limit."""
        v, p = self._resolve(path, "read")
        data = await v.read(p, max_bytes=max_bytes)
        if len(data) > max_bytes:
            raise ValueError("File exceeds limit")
        return data

    async def read_file(self, path):
        """Decode a logical file as UTF-8."""
        return (await self.download(path)).decode()

    async def upload(self, path, data, *, exclusive=False):
        """Conditionally replace a file or create it. Exclusive mode always requests a new file."""
        if len(data) > LIMIT:
            raise ValueError("File exceeds limit")
        parts = _file(path)
        if len(parts) != 2:
            raise ValueError("Missing file")
        v = self.mounts.get("/" + parts[0])
        if v is None or self.scope.permissions.denies(path, True):
            raise PermissionError(path)
        token = None
        if not exclusive and v.capabilities.write:
            try:
                token = (await v.stat(parts[1])).version
                if token is None:
                    raise ValueError("Writable file requires version")
            except FileNotFoundError:
                pass
        v, p = self._resolve(path, "create" if token is None else "write")
        return await v.commit(p, bytes(data), version=token)

    async def write_file(self, path, text, **kwargs):
        """Encode text as UTF-8 and apply the same version checks as a binary upload."""
        return await self.upload(path, text.encode(), **kwargs)

    async def mkdir(self, path):
        v, p = self._resolve(path, "mkdir")
        await v.mkdir(p)

    async def remove(self, path, *, directory=False):
        v, p = self._resolve(path, "rmdir" if directory else "delete")
        if directory:
            await v.rmdir(p)
        else:
            await v.unlink(p)

    async def rename(self, path, target):
        """Move an entry within a single volume after checking both paths."""
        v, p = self._resolve(path, "rename")
        w, q = self._resolve(target, "rename")
        if w is not v or path.split("/")[1] != target.split("/")[1]:
            raise PermissionError("Cross-volume rename")
        await v.rename(p, q)

    async def call(self, name, input):
        """Invoke a trusted host service without booting compute or registering a shell command."""
        self._ensure()
        if name not in self.services:
            raise PermissionError("Unknown service")
        return await _value(self.services[name](self.scope, input))

    async def _dispatch(self, frame, scope):
        """Resolve runtime callbacks against the current session only."""
        if frame.get("op") == "command":
            name, args = frame["name"], frame["args"]
            if (
                name not in self.commands
                or not isinstance(args, list)
                or len(args) > 256
                or not all(isinstance(a, str) and len(a) <= 8192 for a in args)
            ):
                raise PermissionError("Invalid command")
            r = await _value(self.commands[name](scope, tuple(args)))
            if isinstance(r, str):
                r = CommandResult(r)
            return {"stdout": r.stdout, "stderr": r.stderr, "exitCode": r.exit_code}
        if frame.get("op") != "volume":
            raise ValueError("Invalid frame")
        op, path = frame["method"], frame["path"].removesuffix("/")
        if "/" + path.split("/")[1] not in self._live:
            raise PermissionError(path)
        if op == "list":
            return await self.listdir(path)
        if op == "stat":
            parent, _, name = path.rpartition("/")
            if name + "/" in await self.listdir(parent):
                return {"dir": True}
            v, p = self._resolve(path, "read")
            return {"size": (await v.stat(p)).size}
        if op == "read":
            v, p = self._resolve(path, "read")
            return base64.b64encode(
                await v.read_range(p, frame["offset"], frame["length"])
            ).decode()
        if op == "create":
            return await self.upload(path, b"", exclusive=True)
        if op in ("truncate", "write"):
            old = await self.download(path)
            offset = frame.get("offset", frame.get("size"))
            if not 0 <= offset <= LIMIT:
                raise ValueError("Invalid offset")
            extra = base64.b64decode(frame.get("data", ""))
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

    async def _tree(self, root):
        """Stage the permitted view and remember the versions needed for write-back."""
        v = self.mounts[root]
        tree = {}
        versions = {}
        size = 0

        async def visit(path):
            nonlocal size
            for name in await self.listdir(path):
                if len(tree) >= 4096:
                    raise ValueError("Too many entries")
                full = path + "/" + name.removesuffix("/")
                rel = full[len(root) + 1 :]
                if name.endswith("/"):
                    tree[rel] = None
                    await visit(full)
                else:
                    if v.capabilities.write:
                        versions[rel] = (await v.stat(rel)).version
                    data = await self.download(full, max_bytes=LIMIT - size)
                    size += len(data)
                    tree[rel] = base64.b64encode(data).decode()

        if not self.scope.permissions.denies(root):
            await visit(root)
        return tree, versions

    async def archive(self):
        """Build an in-memory ZIP of the visible workspace."""
        tree, _ = await self._tree("/workspace")
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for k, data in tree.items():
                z.writestr(
                    k + "/" if data is None else k,
                    b"" if data is None else base64.b64decode(data),
                )
        return buf.getvalue()

    async def _publish(self, changes, original):
        """Validate the staged diff before writing. Each commit is independent and failures can leave partial changes."""
        pending = []
        for name, after in changes.items():
            root = "/" + name
            before, versions = original[name]
            for rel in sorted(set(before) | set(after)):
                check(rel)
                if rel in before and rel in after and before[rel] == after[rel]:
                    continue
                if (
                    rel in before
                    and rel in after
                    and (before[rel] is None or after[rel] is None)
                ):
                    raise ValueError("Type change")
                op = (
                    ("rmdir" if before[rel] is None else "delete")
                    if rel not in after
                    else (
                        "mkdir"
                        if after[rel] is None
                        else ("write" if rel in before else "create")
                    )
                )
                v, p = self._resolve(root + "/" + rel, op)
                if op in ("write", "delete") and (
                    (await v.stat(p)).version != versions.get(rel)
                    or not versions.get(rel)
                ):
                    raise FileExistsError("Version conflict")
                data = (
                    base64.b64decode(after[rel], validate=True)
                    if op in ("write", "create")
                    else b""
                )
                if len(data) > LIMIT:
                    raise ValueError("File too large")
                pending.append((op, v, p, data, versions.get(rel)))
        for op, v, p, data, version in sorted(
            pending,
            key=lambda t: (
                {"mkdir": 0, "rmdir": 3, "delete": 2}.get(t[0], 1),
                len(t[2]) * (-1 if t[0] == "rmdir" else 1),
            ),
        ):
            if op == "mkdir":
                await v.mkdir(p)
            elif op == "rmdir":
                await v.rmdir(p)
            elif op == "delete":
                await v.unlink(p)
            else:
                await v.commit(p, data, version=version)

    async def _execute(self, kind, code, timeout, max_output_bytes, scope):
        """Keep private workspaces staged. Only eligible service volumes can stream through FUSE."""
        backend = self.owner.backend
        self._live = set()
        trees = {}
        original = {}
        writable = []
        for k, v in self.mounts.items():
            name = k[1:]
            if v.capabilities.writable and not self.scope.permissions.denies(k, True):
                writable.append(name)
            if (
                backend.volume_mode == "fuse"
                and k != "/workspace"
                and not isinstance(v, DirectoryVolume)
                and not self.scope.permissions.denies(k)
            ):
                if backend.name == "macos" and name in writable:
                    raise NotImplementedError("Writable service volumes require sync")
                self._live.add(k)
                trees[name] = {}
            else:
                original[name] = await self._tree(k)
                trees[name] = dict(original[name][0])
        handle = await self._start()
        r = await handle.run(
            {
                "protocol": {"js": 2, "ts": 3}.get(kind, 1),
                "env": dict(scope.env),
                "kind": kind,
                "code": code,
                "timeout": timeout,
                "maxOutput": max_output_bytes,
                "commands": list(self.commands),
                "trees": trees,
                "live": [k[1:] for k in self._live],
                "writable": writable,
                "denyWrite": list(
                    self.scope.permissions.deny_write + self.scope.permissions.deny_read
                ),
            },
            lambda frame: self._dispatch(frame, scope),
        )
        if r["exitCode"] == 0:
            await self._publish(r.get("trees", {}), original)
        return SandboxResult(
            r.get("stdout", ""),
            r.get("stderr", ""),
            r["exitCode"],
            r.get("timedOut", False),
        )

    async def run(
        self,
        kind: Literal["bash", "python", "js", "ts"],
        code: str,
        *,
        timeout=30,
        max_output_bytes=1048576,
        call_id=None,
        env: Mapping[str, str] | None = None,
    ) -> SandboxResult:
        """Serialize commands per session. The execution timeout excludes time spent waiting in the queue."""
        self._ensure()
        if kind not in self.runtimes:
            raise ValueError("Unknown or disabled runtime")
        scope = (
            self.scope
            if env is None
            else replace(self.scope, env=_environment(self.scope.env, env))
        )
        key = _id() if call_id is None else _valid(call_id)
        if (
            key in self._states
            or not 0 < timeout <= 3600
            or not 0 < max_output_bytes <= LIMIT
        ):
            raise ValueError("Invalid call or limits")
        self._states[key] = "queued"

        async def run():
            async with self._lock:
                self._ensure()
                self._states[key] = "running"
                async with asyncio.timeout(timeout):
                    return await self._execute(
                        kind, code, timeout, max_output_bytes, scope
                    )

        started = time.monotonic()
        self._jobs[key] = asyncio.create_task(run())
        self.owner._emit("execution.start", self.scope, callId=key, kind=kind)
        try:
            try:
                result = await self._jobs[key]
            except TimeoutError:
                result = SandboxResult("", "Timeout", 124, True)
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
            self.owner._emit(
                "execution.end",
                self.scope,
                callId=key,
                elapsedMs=round(1000 * (time.monotonic() - started)),
                status=self._states[key],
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
        if self._handle:
            await self._handle.close()
