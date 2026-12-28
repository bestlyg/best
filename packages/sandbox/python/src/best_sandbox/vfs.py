from __future__ import annotations

import base64
import re
from collections.abc import Mapping
from contextlib import aclosing
from functools import wraps
from types import MappingProxyType

from best_vfs import (
    DirectoryVolume as LocalDirectory,
    VirtualFileSystem as BaseFileSystem,
    VfsPermissions,
)
from ._staging import InlineBudget
from .config import SandboxPermissions
from best_vfs import (
    VOLUME_MAX_BYTES,
    Volume,
    VolumeEntry,
    VolumeFileStat,
    VolumeMounts,
    sha256_digest,
    validate_volume_path,
)

_RESERVED_ROOTS = frozenset(
    [
        "etc",
        "bin",
        "sbin",
        "usr",
        "lib",
        "lib64",
        "var",
        "dev",
        "tmp",
        "proc",
        "home",
        "root",
        "opt",
        "sys",
        "run",
    ]
)


def _add_mount(table: dict[str, Volume], target: str, source: Volume) -> None:
    if (
        not isinstance(target, str)
        or not re.fullmatch(r"/[a-z][a-z0-9_-]{0,254}", target)
        or re.fullmatch(r"/(?:con|prn|aux|nul|com[0-9]|lpt[0-9])", target)
        or target[1:] in _RESERVED_ROOTS
    ):
        raise ValueError("Invalid mount")
    if not isinstance(source, Volume):
        raise TypeError("Expected Volume")
    if target in table:
        raise ValueError(f"Duplicate mount: {target}")
    table[target] = source


def _merge_mounts(*layers: VolumeMounts | None) -> dict[str, Volume]:
    """Snapshot each mapping and reject collisions before any volume is used."""
    table = {}
    for layer in layers:
        if layer is None:
            continue
        if not isinstance(layer, Mapping):
            raise TypeError("Expected mounts to map absolute paths to Volume instances")
        for target, source in layer.items():
            _add_mount(table, target, source)
    return table


def _file(path):
    if not path.startswith("/"):
        raise ValueError("Use an absolute logical path")
    return validate_volume_path(path[1:]).split("/", 1)


def _tracked(fn):
    @wraps(fn)
    async def run(self, *args, **kwargs):
        self._ensure()
        if self._activity is None:
            return await fn(self, *args, **kwargs)
        with self._activity():
            return await fn(self, *args, **kwargs)

    return run


class VirtualFileSystem(BaseFileSystem):
    """Route absolute paths to host volumes without allocating compute. Session views have fixed mounts."""

    def __init__(
        self,
        mounts: VolumeMounts | None = None,
        *,
        permissions: SandboxPermissions | None = None,
    ):
        policy = permissions or SandboxPermissions()
        super().__init__(
            _merge_mounts(mounts),
            permissions=VfsPermissions(policy.deny_read, policy.deny_write),
        )
        self._guard = None
        self._activity = None
        self._generation = 0
        self._fallback = 8 << 20

    def _ensure(self):
        if self._guard:
            self._guard()

    def mount(self, target: str, source: Volume) -> None:
        """Add a top-level mount to a standalone view. Existing session views stay unchanged."""
        if self._guard:
            raise RuntimeError("Session mounts are fixed")
        _add_mount(self._volumes, target, source)
        self._mark_mount_changed(target)

    def _resource(self, target, source, validate):
        self._ensure()
        if source is None:
            del self._volumes[target]
        else:
            table = {}
            _add_mount(table, target, source)
            if source.capabilities.writable or self._permissions.denies(target):
                raise PermissionError("Expected an authorized read-only resource")
            validate({**self._volumes, **table})
            self._volumes.update(table)
        self._mark_mount_changed(target)

    def _bindings(self) -> VolumeMounts:
        self._ensure()
        return MappingProxyType(self._volumes)

    def unmount(self, target: str) -> None:
        if self._guard:
            raise RuntimeError("Session mounts are fixed")
        super().unmount(target)

    def _detach(self):
        # Drop session references without modifying the caller's volumes.
        for path in list(self._volumes):
            del self._volumes[path]
            self._mark_mount_changed(path)

    def _bind(self, guard, activity):
        for path in self._permissions.deny_read + self._permissions.deny_write:
            if "/" + _file(path)[0] not in self._volumes:
                raise ValueError("Permission refers to unmounted volume")
        self._guard = guard
        self._activity = activity
        return MappingProxyType(self._volumes)

    def _resolve(self, path, op):
        self._ensure()
        return super()._resolve(path, op)

    async def iterdir(self, path: str):
        self._ensure()
        async with aclosing(super().iterdir(path)) as entries:
            async for entry in entries:
                self._ensure()
                yield entry

    @_tracked
    async def listdir(self, path: str, limit: int = 100000) -> list[VolumeEntry]:
        return await super().listdir(path, limit)

    @_tracked
    async def read_range(self, path: str, offset: int, length: int) -> bytes:
        return await super().read_range(path, offset, length)

    @_tracked
    async def stat(self, path: str) -> VolumeFileStat:
        if path != "/" and len(_file(path)) == 2:
            volume, relative = self._resolve(path, "read")
            if isinstance(volume, LocalDirectory):
                return await volume.stat(relative, include_version=False)
        return await super().stat(path)

    @_tracked
    async def find(
        self,
        path: str,
        glob: str = "**/*",
        pattern: str | None = None,
        limit: int = 4096,
    ) -> list[str]:
        """Return candidates for the host search tool, which checks the final match."""
        return await super().find(path, glob, pattern, limit)

    @_tracked
    async def search_candidates(
        self,
        path: str,
        glob: str = "**/*",
        pattern: str | None = None,
        limit: int = 4096,
    ) -> list[str]:
        return await super().search_candidates(path, glob, pattern, limit)

    @_tracked
    async def download(self, path, *, max_bytes=VOLUME_MAX_BYTES):
        return await super().download(path, max_bytes=max_bytes)

    async def read_file(self, path: str) -> str:
        """Read a UTF-8 text file through the session's authorized view."""
        return await super().read_file(path)

    async def write_file(self, path: str, text: str, *, exclusive: bool = False) -> str:
        """Write a UTF-8 text file using the session's version checks."""
        return await super().write_file(path, text, exclusive=exclusive)

    @_tracked
    async def commit(self, path: str, data: bytes, *, version: str | None) -> str:
        result = await super().commit(path, data, version=version)
        self._generation += 1
        return result

    @_tracked
    async def upload(self, path, data, *, exclusive=False):
        return await super().upload(path, data, exclusive=exclusive)

    @_tracked
    async def mkdir(self, path):
        await super().mkdir(path)
        self._generation += 1

    @_tracked
    async def remove(self, path, *, directory=False):
        await super().remove(path, directory=directory)
        self._generation += 1

    @_tracked
    async def rename(self, path, target):
        await super().rename(path, target)
        self._generation += 1

    async def _tree(self, root, transfer=None, budget=None):
        """Stage the permitted view and remember the versions needed for write-back."""
        self._ensure()
        if root not in self._volumes:
            raise ValueError("Unknown mount")
        v = self._volumes[root]
        needs_version = v.capabilities.write or v.capabilities.delete
        tree = {}
        versions = {}
        budget = budget or InlineBudget()
        guard = self._pin_mount(root)

        async def visit(path):
            guard()
            async for entry in self._entries(path):
                if transfer:
                    transfer.entries += 1
                    if transfer.entries > transfer.max_files:
                        raise ValueError("Too many entries")
                full = path + "/" + entry.name
                rel = full[len(root) + 1 :]
                if entry.type == "directory":
                    if not transfer:
                        budget.charge(0)
                    tree[rel] = None
                    await visit(full)
                elif transfer:
                    tree[rel], version = await transfer.describe(full[1:])
                    guard()
                    if needs_version:
                        versions[rel] = version
                else:
                    limit = budget.allowance(entry.size or 0)
                    version = entry.version
                    if (
                        needs_version
                        and not version
                        and type(v).stat is not Volume.stat
                    ):
                        info = await v.stat(rel)
                        budget.allowance(info.size or 0)
                        version = info.version
                    guard()
                    data = await self.download(full, max_bytes=limit)
                    guard()
                    budget.charge(len(data))
                    if needs_version:
                        versions[rel] = (
                            sha256_digest(data)
                            if not version and type(v).stat is Volume.stat
                            else version
                        )
                    tree[rel] = base64.b64encode(data).decode()

        if not self._permissions.denies(root):
            await visit(root)
        guard()
        return tree, versions

    @_tracked
    async def snapshot(self, mount: str) -> bytes:
        return await super().snapshot(mount)

    async def _publish(
        self, changes, original, transfer=None, progress=None, checkpoint=None
    ):
        await self._apply_diff(
            changes,
            original,
            load=(lambda path: bytes(transfer.received.get(path[1:], b"")))
            if transfer
            else None,
            progress=progress,
            checkpoint=checkpoint,
            check=self._ensure,
        )

    @_tracked
    async def restore(self, data: bytes, *, mount: str, replace: bool = False) -> None:
        try:
            await super().restore(data, mount=mount, replace=replace)
        finally:
            self._generation += 1
