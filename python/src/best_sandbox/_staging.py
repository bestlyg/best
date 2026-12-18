"""SDK-side snapshots and validation at the execution backend boundary."""

from __future__ import annotations

from collections.abc import Mapping

from ._snapshot import INLINE_LIMIT
from ._workspace import WORKSPACE_NAME, Transfer, encoded_size
from .config import ResourceLimits
from .models import WorkspaceSyncResult
from .volumes import VOLUME_MAX_BYTES, validate_volume_path


class InlineBudget:
    """Count directories and unencoded bytes. Bound each read before allocating."""

    def __init__(self, limits: ResourceLimits | None = None, *, input_only=False):
        limits = limits or ResourceLimits()
        self.remaining = min(limits.workspace_bytes or INLINE_LIMIT, INLINE_LIMIT)
        self.files = limits.files or 4096
        self.max_file = (
            INLINE_LIMIT if input_only else limits.file_bytes or INLINE_LIMIT
        )

    def allowance(self, size=0):
        limit = min(self.remaining, self.max_file)
        if self.files <= 0 or size > limit:
            raise ValueError("Sync transfer exceeds limit")
        return limit

    def charge(self, size):
        self.allowance(size)
        self.files -= 1
        self.remaining -= size


def execution_result(reply, max_output, stderr_bytes):
    if not isinstance(reply, Mapping):
        raise TypeError("Invalid backend reply")
    exit_code = reply.get("exitCode")
    stdout = reply.get("stdout", "")
    stderr = reply.get("stderr", "")
    timed_out = reply.get("timedOut", False)
    limited = reply.get("outputLimited", False)
    if (
        type(exit_code) is not int
        or abs(exit_code) > 2**53 - 1
        or not isinstance(stdout, str)
        or not isinstance(stderr, str)
        or type(timed_out) is not bool
        or type(limited) is not bool
        or (timed_out and exit_code != 124)
        or (limited and not exit_code)
    ):
        raise ValueError("Invalid backend reply")
    # Fixed worker diagnostics replace stderr and are not script output.
    diagnostic = (timed_out and stderr == "Timeout") or (
        limited and stderr == "Output limit exceeded"
    )
    out = len(stdout.encode())
    if out > max_output or (
        not diagnostic and len(stderr.encode()) > (stderr_bytes or max_output - out)
    ):
        raise ValueError("Output exceeds limit")
    return {
        "exit_code": exit_code,
        "stdout": stdout,
        "stderr": stderr,
        "timed_out": timed_out,
        "output_limited": limited,
    }


def validate_parents(tree):
    for path in tree:
        parent = path.rpartition("/")[0]
        if parent and (parent not in tree or tree[parent] is not None):
            raise ValueError("Missing parent directory")


class StagedFiles:
    """One execution owns the writable baseline and the accepted result until commit."""

    def __init__(self, vfs, limits, incremental, shared):
        self.vfs = vfs
        self.limits = limits
        self.shared = shared
        self.transfer = (
            Transfer(
                vfs,
                min(limits.file_bytes or VOLUME_MAX_BYTES, VOLUME_MAX_BYTES),
                limits.workspace_bytes or 256 << 20,
                limits.files or 4096,
            )
            if incremental
            else None
        )
        self.written = []
        self.deleted = []
        self.pending = {}
        self.conflicts = []
        self.original = {}
        self.updates = {}

    async def prepare(self, mounts):
        shared = InlineBudget(self.limits) if self.shared else None
        remaining = self.limits.sync_input_bytes or INLINE_LIMIT
        live = set()
        for name, mount in mounts.items():
            root = "/" + name
            if mount["mode"] == "sync":
                budget = shared or InlineBudget(self.limits, input_only=True)
                budget.remaining = min(budget.remaining, remaining)
                before = budget.remaining
                snapshot = await self.vfs._tree(
                    root, self.transfer if name == WORKSPACE_NAME else None, budget
                )
                remaining -= before - budget.remaining
                if mount["writable"]:
                    self.original[name] = snapshot
                    mount["files"] = dict(snapshot[0])
                else:
                    mount["files"] = snapshot[0]
            elif mount["mode"] != "bind":
                live.add(root)
        return live

    def accept(self, trees):
        if not isinstance(trees, Mapping):
            raise TypeError("Invalid backend trees")
        delta = InlineBudget(self.limits) if self.shared else None
        for name, tree in trees.items():
            if name not in self.original or not isinstance(tree, Mapping):
                raise ValueError("Expected a writable synchronized mount")
            # Shared inputs have an independent output delta, including deletions.
            incremental = self.transfer is not None and name == WORKSPACE_NAME
            if incremental and len(tree) > self.transfer.max_files:
                raise ValueError("Invalid workspace manifest")
            budget = InlineBudget() if self.shared else InlineBudget(self.limits)
            after = {}
            for path, value in tree.items():
                validate_volume_path(path)
                if value is not None and not isinstance(value, str):
                    raise ValueError("Invalid file value")
                if not incremental:
                    budget.charge(0 if value is None else encoded_size(value))
                after[path] = value
            if delta is not None and not incremental:
                before = self.original[name][0]
                for path in before.keys() | after.keys():
                    if path not in after:
                        delta.charge(0)
                    elif path not in before or before[path] != after[path]:
                        delta.charge(
                            0 if after[path] is None else encoded_size(after[path])
                        )
            validate_parents(after)
            self.updates[name] = after
            before = self.original[name][0]
            for path in sorted(before.keys() | after.keys()):
                if (
                    path not in before
                    or path not in after
                    or before[path] != after[path]
                ):
                    self.pending["/" + name + "/" + path] = path in after
        if self.transfer and WORKSPACE_NAME in self.original:
            self.transfer.verify(
                self.original[WORKSPACE_NAME][0], self.updates.get(WORKSPACE_NAME)
            )

    def report(self, status):
        return WorkspaceSyncResult(
            status,
            tuple(self.written),
            tuple(self.deleted),
            tuple(self.pending),
            tuple(self.conflicts),
            self.transfer.sent_bytes if self.transfer else 0,
            self.transfer.received_bytes if self.transfer else 0,
        )

    def progress(self, path, operation):
        if operation == "conflict":
            self.conflicts.append(path)
        elif operation in ("delete", "rmdir"):
            self.deleted.append(path)
            if not self.pending[path]:
                self.pending.pop(path)
        else:
            self.written.append(path)
            self.pending.pop(path)

    async def commit(self):
        await self.vfs._publish(
            self.updates, self.original, self.transfer, self.progress
        )
