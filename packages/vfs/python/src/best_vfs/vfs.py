from __future__ import annotations

import base64
import io
import zipfile
from collections.abc import Mapping

from ._glob import matches
from ._snapshot import INLINE_LIMIT, unpack
from .policy import VfsPermissions
from .views import _reader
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


class SnapshotBudget:
    def __init__(self):
        self.remaining = INLINE_LIMIT
        self.entries = 4096

    def allowance(self, size=0):
        if self.entries <= 0 or size > self.remaining:
            raise ValueError("Snapshot exceeds limit")
        return self.remaining

    def charge(self, size):
        self.allowance(size)
        self.entries -= 1
        self.remaining -= size


def _add_mount(table: dict[str, Volume], target: str, source: Volume) -> None:
    if (
        not isinstance(target, str)
        or not target.startswith("/")
        or "/" in validate_volume_path(target[1:])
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


class VirtualFileSystem:
    """Route absolute paths through a capability and path filter to explicit mounts."""

    def __init__(
        self,
        mounts: VolumeMounts | None = None,
        *,
        permissions: VfsPermissions | None = None,
    ):
        if permissions is not None and not isinstance(permissions, VfsPermissions):
            raise TypeError("Expected VfsPermissions")
        self._permissions = permissions or VfsPermissions()
        self._volumes = _merge_mounts(mounts)
        self._fallback = 8 << 20

    def _bindings(self) -> VolumeMounts:
        return dict(self._volumes)

    def mount(self, target: str, source: Volume) -> None:
        _add_mount(self._volumes, target, source)

    def unmount(self, target: str) -> None:
        """Remove the binding. The owner remains responsible for the volume."""
        if target not in self._volumes:
            raise ValueError("Unknown mount")
        del self._volumes[target]

    def _resolve(self, path, op):
        """Check both permissions and provider capabilities before returning a volume-relative path."""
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

    async def listdir(self, path: str, limit: int = 100000) -> list[VolumeEntry]:
        """List authorized direct children without exposing hidden paths."""
        if type(limit) is not int or limit < 1:
            raise ValueError("Invalid directory limit")
        if path == "/":
            roots = [
                VolumeEntry(k[1:], "directory")
                for k, v in self._volumes.items()
                if v.capabilities.listdir and not self._permissions.denies(k)
            ]
            if len(roots) > limit:
                raise ValueError("Directory limit exceeded")
            return sorted(roots, key=lambda e: e.name)

        def charge(entry):
            nonlocal limit
            limit -= 1
            if limit < 0:
                raise ValueError("Directory limit exceeded")

        return sorted(
            [entry async for entry in self._entries(path, charge)], key=lambda e: e.name
        )

    async def iterdir(self, path: str):
        """Stream visible children in provider order."""
        if path == "/":
            for item in await self.listdir(path):
                yield item
            return
        async for entry in self._entries(path):
            yield entry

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
        v, p = _reader(v, p)
        if length and v.range_mode == "whole":
            data = await v.read(p, max_bytes=self._fallback)
            if not isinstance(data, bytes) or len(data) > self._fallback:
                raise ValueError("File exceeds range fallback budget")
            return data[offset : offset + length]
        data = await v.read_range(p, offset, length) if length else b""
        if not isinstance(data, bytes) or len(data) > length:
            raise ValueError("Invalid range response")
        return data

    async def stat(self, path: str) -> VolumeFileStat:
        if path == "/":
            return VolumeFileStat(is_dir=True)
        if len(_file(path)) == 1:
            self._resolve(path, "listdir")
            return VolumeFileStat(is_dir=True)
        v, p = self._resolve(path, "read")
        if type(v).stat is not Volume.stat:
            return await v.stat(p)
        parent, _, name = path.rpartition("/")
        async for e in self._entries(parent):
            if e.name == name:
                return VolumeFileStat(e.type == "directory", e.size, e.version)
        raise FileNotFoundError(path)

    async def find(
        self,
        path: str,
        glob: str = "**/*",
        pattern: str | None = None,
        limit: int = 4096,
    ) -> list[str]:
        """Match paths relative to the starting directory. Pattern is a provider hint only."""
        validate_volume_path(glob)
        if len(glob) > 512:
            raise ValueError("Glob is too long")
        files = await self._candidates(path, glob, pattern, limit)
        prefix = path.rstrip("/") + "/"
        return sorted(f for f in files if matches(f[len(prefix) :], glob))

    async def _candidates(self, path, glob, pattern, limit):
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

        queue = (
            [path]
            if path != "/"
            else ["/" + e.name for e in await self.listdir("/", limit)]
        )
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

    async def download(self, path, *, max_bytes=VOLUME_MAX_BYTES):
        """Read a logical file as bytes, rejecting content above the supplied byte limit."""
        v, p = self._resolve(path, "read")
        if type(max_bytes) is not int or not 0 <= max_bytes <= VOLUME_MAX_BYTES:
            raise ValueError("Invalid byte limit")
        data = await v.read(p, max_bytes=max_bytes)
        if not isinstance(data, bytes) or len(data) > max_bytes:
            raise ValueError("File exceeds limit")
        return data

    async def iter_bytes(self, path: str, *, chunk_bytes: int = 256 << 10):
        """Stream a stable source in bounded reads. A provider returns empty bytes at EOF."""
        if type(chunk_bytes) is not int or not 1 <= chunk_bytes <= VOLUME_MAX_BYTES:
            raise ValueError("Invalid chunk size")
        v, _ = _reader(*self._resolve(path, "read"))
        if v.range_mode == "whole":
            data = await self.download(path, max_bytes=self._fallback)
            for offset in range(0, len(data), chunk_bytes):
                yield data[offset : offset + chunk_bytes]
            return
        offset = 0
        while data := await self.read_range(path, offset, chunk_bytes):
            yield data
            offset += len(data)

    async def read_file(self, path):
        """Decode a logical file as UTF-8."""
        return (await self.download(path)).decode()

    async def commit(self, path: str, data: bytes, *, version: str | None) -> str:
        """Create with None, or update only if the observed version still matches."""
        if not isinstance(data, bytes) or len(data) > VOLUME_MAX_BYTES:
            raise ValueError("Invalid file")
        v, p = self._resolve(path, "create" if version is None else "write")
        return await v.commit(p, data, version=version)

    async def upload(self, path, data, *, exclusive=False):
        """Conditionally replace a file or create it. Exclusive mode always requests a new file."""
        if not isinstance(data, bytes) or len(data) > VOLUME_MAX_BYTES:
            raise ValueError("Invalid file")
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
        return await self.commit(path, data, version=token)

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
        if any(
            key.startswith((path + "/", target + "/"))
            for key in self._permissions.deny_read + self._permissions.deny_write
        ):
            raise PermissionError("Cannot rename across a restricted subtree")
        await v.rename(p, q)

    async def _snapshot_tree(self, root):
        """Stage the permitted view and remember the versions needed for write-back."""
        if root not in self._volumes:
            raise ValueError("Unknown mount")
        v = self._volumes[root]
        tree = {}
        versions = {}
        budget = SnapshotBudget()

        async def visit(path):
            async for entry in self._entries(path):
                full = path + "/" + entry.name
                rel = full[len(root) + 1 :]
                if entry.type == "directory":
                    budget.charge(0)
                    tree[rel] = None
                    await visit(full)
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

        await visit(root)
        return tree, versions

    async def snapshot(self, mount: str) -> bytes:
        """Build a ZIP of the visible files under one mount."""
        tree, _ = await self._snapshot_tree(mount)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for k, data in tree.items():
                z.writestr(
                    k + "/" if data is None else k,
                    b"" if data is None else base64.b64decode(data),
                )
        return buf.getvalue()

    async def _restore_tree(self, changes, original):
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
                    raise FileExistsError("Version conflict")
                data = (
                    base64.b64decode(after[rel], validate=True)
                    if op in ("write", "create")
                    else b""
                )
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

    async def restore(self, data: bytes, *, mount: str, replace: bool = False) -> None:
        """Restore a validated ZIP to one mount, optionally replacing its visible contents."""
        if self._permissions.denies(mount, True):
            raise PermissionError(mount)
        tree = unpack(data)
        previous = await self._snapshot_tree(mount)
        if previous[0] and replace is not True:
            raise FileExistsError("Mount is not empty")
        await self._restore_tree({mount[1:]: tree}, {mount[1:]: previous})
