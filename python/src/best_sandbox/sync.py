from __future__ import annotations

import base64
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from types import MappingProxyType

from ._snapshot import INLINE_LIMIT
from .backends import BackendExecution, SandboxBackend
from .core import SessionScope
from .runtimes import RuntimeKind
from .vfs import _file


@dataclass(frozen=True)
class SyncRequest:
    """One authorized file snapshot and invocation for a trusted execution service."""

    scope: SessionScope
    kind: RuntimeKind
    code: str
    entry: str | None
    argv: tuple[str, ...]
    cwd: str | None
    stdin: str | None
    timeout: float
    max_output_bytes: int
    files: Mapping[str, bytes | None] = field(repr=False)
    writable_mounts: tuple[str, ...]


@dataclass(frozen=True)
class SyncResult:
    """Return only changed files and explicit deletions. Omitted paths stay intact."""

    exit_code: int
    stdout: str = ""
    stderr: str = ""
    timed_out: bool = False
    files: Mapping[str, bytes | None] = field(default_factory=dict, repr=False)
    removed: Sequence[str] = ()


class SyncBackend(SandboxBackend):
    """Bridge a trusted isolated job API using absolute paths and bytes, without a local execution process."""

    name = "sync"
    supports_commands = False
    supports_incremental = False

    def __init__(self, execute: Callable[[SyncRequest], Awaitable[SyncResult]]):
        if not callable(execute):
            raise TypeError("Expected an async execution callback")
        self._execute = execute

    async def open(self, scope: SessionScope) -> BackendExecution:
        limits = scope.limits
        if (
            limits.cpu_seconds
            or limits.memory_bytes
            or limits.processes
            or limits.scratch_bytes
        ):
            raise NotImplementedError("SyncBackend cannot enforce OS limits")

        async def run(frame, dispatch):
            files = {}
            writable = []
            check = _budget(scope)
            for name, mount in frame["mounts"].items():
                root = "/" + name
                if mount["mode"] != "sync":
                    raise ValueError("Expected a synchronized mount")
                if scope.permissions.denies(root):
                    continue
                files[root] = None
                if mount["writable"]:
                    writable.append(root)
                for rel, value in mount["files"].items():
                    data = (
                        None
                        if value is None
                        else base64.b64decode(value, validate=True)
                    )
                    check(data)
                    files[root + "/" + rel] = data
            request = SyncRequest(
                scope=replace(scope, env=frame["env"]),
                kind=frame["kind"],
                code=frame["code"],
                entry=frame.get("entry"),
                argv=tuple(frame["argv"]),
                cwd=frame.get("cwd"),
                stdin=frame.get("stdin"),
                timeout=frame["timeout"],
                max_output_bytes=frame["maxOutput"],
                files=MappingProxyType(files),
                writable_mounts=tuple(writable),
            )
            result = await self._execute(request)
            if (
                not isinstance(result, SyncResult)
                or type(result.exit_code) is not int
                or not 0 <= result.exit_code <= 255
                or type(result.timed_out) is not bool
                or (result.timed_out and result.exit_code != 124)
                or not isinstance(result.stdout, str)
                or not isinstance(result.stderr, str)
                or not isinstance(result.files, Mapping)
                or isinstance(result.removed, (str, bytes))
                or not isinstance(result.removed, Sequence)
            ):
                raise ValueError("Invalid SyncResult")
            out = len(result.stdout.encode())
            err = len(result.stderr.encode())
            if out > request.max_output_bytes or err > (
                scope.limits.stderr_bytes or request.max_output_bytes - out
            ):
                raise ValueError("Output exceeds limit")
            return {
                "exitCode": result.exit_code,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "timedOut": result.timed_out,
                "trees": _updates(frame["mounts"], request, result),
            }

        return BackendExecution.create(run)


def _budget(scope):
    limits = scope.limits
    remaining = min(limits.workspace_bytes or INLINE_LIMIT, INLINE_LIMIT)
    count = limits.files or 4096

    def check(data):
        nonlocal remaining, count
        count -= 1
        if data is not None and not isinstance(data, bytes):
            raise TypeError("Expected bytes or a directory")
        size = len(data) if data is not None else 0
        remaining -= size
        if count < 0 or remaining < 0 or size > (limits.file_bytes or INLINE_LIMIT):
            raise ValueError("Sync transfer exceeds limit")

    return check


def _updates(mounts, request, result):
    # Keep the original snapshot private. The VFS rechecks each operation and version.
    trees = {}
    check = _budget(request.scope)

    def target(path):
        name, rel = _file(path)
        if (
            "/" + name not in request.writable_mounts
            or request.scope.permissions.denies(path, True)
        ):
            raise PermissionError("Cannot modify path")
        if name not in trees:
            trees[name] = dict(mounts[name]["files"])
        return trees[name], rel

    for path in result.removed:
        check(None)
        tree, rel = target(path)
        if path in result.files or rel not in tree:
            raise ValueError("Invalid removal")
        del tree[rel]
    for path, data in result.files.items():
        check(data)
        tree, rel = target(path)
        tree[rel] = None if data is None else base64.b64encode(data).decode()
    for tree in trees.values():
        for rel in tree:
            parent = rel.rpartition("/")[0]
            if parent and (parent not in tree or tree[parent] is not None):
                raise ValueError("Missing parent directory")
    return trees
