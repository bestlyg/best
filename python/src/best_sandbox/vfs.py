from __future__ import annotations

import base64
import io
import re
import zipfile
from collections.abc import Mapping
from functools import wraps
from types import MappingProxyType

from ._snapshot import unpack
from ._staging import InlineBudget
from ._workspace import WORKSPACE, WORKSPACE_NAME
from .config import SandboxPermissions
from .volumes import (
    VOLUME_MAX_BYTES,
    MemoryVolume,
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
        if self._activity is None:
            return await fn(self, *args, **kwargs)
        with self._activity():
            return await fn(self, *args, **kwargs)

    return run


class VirtualFileSystem:
    """Route absolute paths to host volumes without allocating compute. Session views have fixed mounts."""

    def __init__(
        self,
        mounts: VolumeMounts | None = None,
        *,
        permissions: SandboxPermissions | None = None,
    ):
        self._permissions = permissions or SandboxPermissions()
        self._volumes = _merge_mounts(mounts)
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

    def _bindings(self) -> VolumeMounts:
        self._ensure()
        return MappingProxyType(self._volumes)

    def _restrict(self, policy):
        self._ensure()
        return policy.intersect(
            SandboxPermissions(
                self._permissions.deny_read,
                self._permissions.deny_write,
                network="allow",
            )
        )

    def _detach(self):
        # Drop session references without modifying the caller's volumes.
        self._volumes.clear()

    def _bind(self, guard, activity):
        for path in self._permissions.deny_read + self._permissions.deny_write:
            if "/" + _file(path)[0] not in self._volumes:
                raise ValueError("Permission refers to unmounted volume")
        self._guard = guard
        self._activity = activity
        return MappingProxyType(self._volumes)

    def _resolve(self, path, op):
        """Check both permissions and provider capabilities before returning a volume-relative path."""
        self._ensure()
        parts = _file(path)
        volume = self._volumes.get("/" + parts[0])
        mutating = op not in ("listdir", "read")
        if (
            volume is None
            or not getattr(volume.capabilities, op)
            or self._permissions.denies(path, mutating)
        ):
            raise PermissionError(path)
        if len(parts) == 1 and op != "listdir":
            raise ValueError("File path required")
        return volume, parts[1] if len(parts) == 2 else ""

    @_tracked
    async def listdir(self, path: str, limit: int = 2**53 - 1) -> list[VolumeEntry]:
        """List authorized direct children without exposing hidden paths."""
        self._ensure()
        if path == "/":
            return [
                VolumeEntry(k[1:], "directory")
                for k in self._volumes
                if not self._permissions.denies(k)
            ]
        if type(limit) is not int or limit < 1:
            raise ValueError("Invalid directory limit")

        def charge(entry):
            nonlocal limit
            limit -= 1
            if limit < 0:
                raise ValueError("Directory limit exceeded")

        return sorted(
            [entry async for entry in self._entries(path, charge)], key=lambda e: e.name
        )

    async def _entries(self, path, charge=None, batch=None):
        v, p = self._resolve(path, "listdir")
        seen = set()

        async def supplied():
            for item in batch:
                yield item

        entries = (
            supplied()
            if batch is not None
            else v._children(p)
            if charge and type(v) is MemoryVolume
            else v.iterdir(p)
        )
        try:
            async for entry in entries:
                if not isinstance(entry, VolumeEntry) or entry.name in seen:
                    raise ValueError("Invalid directory entry")
                if charge:
                    charge(entry)
                seen.add(entry.name)
                if not self._permissions.denies(path + "/" + entry.name):
                    yield (
                        entry
                        if v.capabilities.read
                        else VolumeEntry(entry.name, entry.type)
                    )
        finally:
            close = getattr(entries, "aclose", None)
            if close is not None:
                await close()

    @_tracked
    async def read_range(self, path: str, offset: int, length: int) -> bytes:
        v, p = self._resolve(path, "read")
        if (
            type(offset) is not int
            or type(length) is not int
            or offset < 0
            or not 0 <= length <= VOLUME_MAX_BYTES
            or offset + length >= 2**53
        ):
            raise ValueError("Invalid byte range")
        if length and v.range_mode == "whole":
            data = await v.read(p, max_bytes=self._fallback)
            if not isinstance(data, bytes) or len(data) > self._fallback:
                raise ValueError("File exceeds range fallback budget")
            return data[offset : offset + length]
        data = await v.read_range(p, offset, length) if length else b""
        if not isinstance(data, bytes) or len(data) > length:
            raise ValueError("Invalid range response")
        return data

    @_tracked
    async def stat(self, path: str) -> VolumeFileStat:
        if path == "/":
            self._ensure()
            return VolumeFileStat(is_dir=True)
        if len(_file(path)) == 1:
            self._resolve(path, "listdir")
            return VolumeFileStat(is_dir=True)
        v, p = self._resolve(path, "read")
        if type(v).stat is not Volume.stat:
            return await v.stat(p)
        if isinstance(v, MemoryVolume):
            if p in v._dirs:
                return VolumeFileStat(is_dir=True)
            data = v._data(p)
            return VolumeFileStat(size=len(data), version=sha256_digest(data))
        parent, _, name = path.rpartition("/")
        async for e in self._entries(parent):
            if e.name == name:
                return VolumeFileStat(e.type == "directory", e.size, e.version)
        raise FileNotFoundError(path)

    @_tracked
    async def find(
        self,
        path: str,
        glob: str = "**/*",
        pattern: str | None = None,
        limit: int = 4096,
    ) -> list[str]:
        """Return visible candidates. The caller verifies the pattern and actual content."""
        if type(limit) is not int or not 1 <= limit <= 100000:
            raise ValueError("Invalid search limit")
        remaining, budget = limit, 4 << 20
        files = []

        def charge(name):
            nonlocal remaining, budget
            remaining -= 1
            budget -= len(name.encode()) + 64
            if remaining < 0 or budget < 0:
                raise ValueError("Search budget exceeded")

        queue = [path]
        while queue:
            directory = queue.pop()
            v, p = self._resolve(directory, "listdir")
            # A composite's children may have independent indexes. The original
            # glob is relative to the search root, not to the child directory.
            indexed = v.search_candidates(
                p, glob if directory == path else "**/*", pattern, max(1, remaining)
            )
            if indexed is not None:
                try:
                    async for candidate in indexed:
                        full = directory + "/" + validate_volume_path(candidate)
                        charge(full)
                        if not self._permissions.denies(full):
                            files.append(full)
                finally:
                    close = getattr(indexed, "aclose", None)
                    if close is not None:
                        await close()
                continue
            async for e in self._entries(
                directory,
                lambda item, parent=directory: charge(parent + "/" + item.name),
            ):
                full = directory + "/" + e.name
                (queue if e.type == "directory" else files).append(full)
        return files

    @_tracked
    async def download(self, path, *, max_bytes=VOLUME_MAX_BYTES):
        """Read a logical file as bytes, rejecting content above the supplied byte limit."""
        v, p = self._resolve(path, "read")
        data = await v.read(p, max_bytes=max_bytes)
        if len(data) > max_bytes:
            raise ValueError("File exceeds limit")
        return data

    async def read_file(self, path):
        """Decode a logical file as UTF-8."""
        return (await self.download(path)).decode()

    @_tracked
    async def upload(self, path, data, *, exclusive=False):
        """Conditionally replace a file or create it. Exclusive mode always requests a new file."""
        self._ensure()
        if len(data) > VOLUME_MAX_BYTES:
            raise ValueError("File exceeds limit")
        parts = _file(path)
        if len(parts) != 2:
            raise ValueError("Missing file")
        v = self._volumes.get("/" + parts[0])
        if v is None or self._permissions.denies(path, True):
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
        result = await v.commit(p, bytes(data), version=token)
        self._generation += 1
        return result

    async def write_file(self, path, text, **kwargs):
        """Encode text as UTF-8 and apply the same version checks as a binary upload."""
        return await self.upload(path, text.encode(), **kwargs)

    @_tracked
    async def mkdir(self, path):
        v, p = self._resolve(path, "mkdir")
        await v.mkdir(p)
        self._generation += 1

    @_tracked
    async def remove(self, path, *, directory=False):
        v, p = self._resolve(path, "rmdir" if directory else "delete")
        if directory:
            await v.rmdir(p)
        else:
            await v.unlink(p)
        self._generation += 1

    @_tracked
    async def rename(self, path, target):
        """Move an entry within a single volume after checking both paths."""
        v, p = self._resolve(path, "rename")
        w, q = self._resolve(target, "rename")
        if w is not v or path.split("/")[1] != target.split("/")[1]:
            raise PermissionError("Cross-volume rename")
        await v.rename(p, q)
        self._generation += 1

    async def _tree(self, root, transfer=None, budget=None):
        """Stage the permitted view and remember the versions needed for write-back."""
        self._ensure()
        if root not in self._volumes:
            raise ValueError("Missing workspace mount")
        v = self._volumes[root]
        tree = {}
        versions = {}
        budget = budget or InlineBudget()

        async def visit(path):
            async for entry in self._entries(path):
                if transfer and len(tree) >= transfer.max_files:
                    raise ValueError("Too many entries")
                full = path + "/" + entry.name
                rel = full[len(root) + 1 :]
                if entry.type == "directory":
                    if not transfer:
                        budget.charge(0)
                    tree[rel] = None
                    await visit(full)
                elif transfer:
                    tree[rel], version = await transfer.describe(rel)
                    if v.capabilities.write:
                        versions[rel] = version
                else:
                    limit = budget.allowance(entry.size or 0)
                    version = entry.version
                    if (
                        v.capabilities.write
                        and not version
                        and type(v).stat is not Volume.stat
                    ):
                        info = await v.stat(rel)
                        budget.allowance(info.size or 0)
                        version = info.version
                    data = await self.download(full, max_bytes=limit)
                    budget.charge(len(data))
                    if v.capabilities.write:
                        versions[rel] = (
                            sha256_digest(data)
                            if not version and type(v).stat is Volume.stat
                            else version
                        )
                    tree[rel] = base64.b64encode(data).decode()

        if not self._permissions.denies(root):
            await visit(root)
        return tree, versions

    @_tracked
    async def snapshot(self) -> bytes:
        """Build an in-memory ZIP of the visible workspace."""
        tree, _ = await self._tree(WORKSPACE)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for k, data in tree.items():
                z.writestr(
                    k + "/" if data is None else k,
                    b"" if data is None else base64.b64decode(data),
                )
        return buf.getvalue()

    async def _publish(self, changes, original, transfer=None, progress=None):
        """Validate the staged diff before writing. Each commit is independent and failures can leave partial changes."""
        pending = []
        for name, after in changes.items():
            root = "/" + name
            before, versions = original[name]
            for rel in sorted(set(before) | set(after)):
                validate_volume_path(rel)
                if rel in before and rel in after and before[rel] == after[rel]:
                    continue
                logical = root + "/" + rel
                replacing = (
                    rel in before
                    and rel in after
                    and (before[rel] is None or after[rel] is None)
                )
                if replacing:
                    remove = "rmdir" if before[rel] is None else "delete"
                    v, p = self._resolve(root + "/" + rel, remove)
                    if remove == "delete" and (
                        not versions.get(rel)
                        or (await v.stat(p)).version != versions[rel]
                    ):
                        if progress:
                            progress(logical, "conflict")
                        raise FileExistsError("Version conflict")
                    pending.append((remove, v, p, b"", None, logical))
                op = (
                    ("rmdir" if before[rel] is None else "delete")
                    if rel not in after
                    else (
                        "mkdir"
                        if after[rel] is None
                        else ("write" if rel in before and not replacing else "create")
                    )
                )
                v, p = self._resolve(root + "/" + rel, op)
                if op in ("write", "delete") and (
                    (await v.stat(p)).version != versions.get(rel)
                    or not versions.get(rel)
                ):
                    if progress:
                        progress(logical, "conflict")
                    raise FileExistsError("Version conflict")
                data = (
                    (
                        bytes(transfer.received.get(rel, b""))
                        if transfer and name == WORKSPACE_NAME
                        else base64.b64decode(after[rel], validate=True)
                    )
                    if op in ("write", "create")
                    else b""
                )
                self._ensure()
                if len(data) > VOLUME_MAX_BYTES:
                    raise ValueError("File too large")
                pending.append(
                    (op, v, p, data, None if replacing else versions.get(rel), logical)
                )
        for op, v, p, data, version, logical in sorted(
            pending,
            key=lambda t: (
                {"delete": 0, "rmdir": 1, "mkdir": 2}.get(t[0], 3),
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
            if progress:
                progress(logical, op)

    @_tracked
    async def restore(self, data: bytes, *, replace: bool = False) -> None:
        """Restore a validated ZIP to an empty workspace, or explicitly replace its visible contents."""
        self._ensure()
        if self._permissions.denies(WORKSPACE, True):
            raise PermissionError(WORKSPACE)
        tree = unpack(data)
        previous = await self._tree(WORKSPACE)
        if previous[0] and replace is not True:
            raise FileExistsError("Workspace is not empty")
        await self._publish({WORKSPACE_NAME: tree}, {WORKSPACE_NAME: previous})
