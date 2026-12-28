from __future__ import annotations

import json
import re
from collections.abc import AsyncIterator
from hashlib import sha256
from typing import TYPE_CHECKING

from ._workspace import BLOCK, Transfer
from best_vfs.archives import _Indexed
from best_vfs.extension import IndexedVolume as _Index
from best_vfs import VOLUME_MAX_BYTES, Volume, sha256_digest, validate_volume_path

if TYPE_CHECKING:
    from .core import SandboxSession

_MANIFEST = 4 << 20


def _id(key):
    if not isinstance(key, str) or not re.fullmatch("[a-f0-9]{64}", key):
        raise ValueError("Invalid history digest")
    return key


class WorkspaceHistory:
    """Capture immutable versions in a dedicated host volume outside the guest view."""

    def __init__(self, store: Volume):
        if not isinstance(store, Volume) or not store.capabilities.read:
            raise TypeError("Expected readable history volume")
        self._store = store

    async def _get(self, key, limit):
        data = await self._store.read(_id(key), max_bytes=limit)
        if len(data) > limit or sha256_digest(data) != key:
            raise ValueError("History digest mismatch")
        return data

    async def _put(self, data, limit):
        if len(data) > limit:
            raise ValueError("History object too large")
        key = sha256_digest(data)
        try:
            await self._get(key, limit)
        except FileNotFoundError:
            if not self._store.capabilities.create:
                raise PermissionError("Read-only history")
            try:
                await self._store.commit(key, data, version=None)
            except FileExistsError:
                await self._get(key, limit)
        return key

    async def capture(self, session: SandboxSession, mount: str) -> str:
        """Queue a capture. Return the SHA-256 of the canonical UTF-8 manifest."""

        async def save():
            if session._pending is not None:
                raise RuntimeError("Commit or discard pending changes first")
            transfer = Transfer(session.vfs)
            tree, _ = await session.vfs._tree(mount, transfer)
            rows = []
            for path, key in sorted(tree.items()):
                parts = []
                if key:
                    v, p = session.vfs._resolve(mount + "/" + path, "read")
                    n = transfer.source[mount[1:] + "/" + path]
                    whole = (
                        await v.read(p, max_bytes=n)
                        if type(v).read_range is Volume.read_range
                        else None
                    )
                    digest = sha256()
                    for offset in range(0, n, BLOCK):
                        size = min(BLOCK, n - offset)
                        data = (
                            whole[offset : offset + size]
                            if whole is not None
                            else await v.read_range(p, offset, size)
                        )
                        if len(data) != size:
                            raise ValueError("Incomplete file")
                        digest.update(data)
                        parts.append(await self._put(data, BLOCK))
                    if key != f"{n}-{digest.hexdigest()}":
                        raise ValueError("Workspace changed")
                rows.append([path, key, parts])
            return await self._put(
                json.dumps(rows, ensure_ascii=False, separators=(",", ":")).encode(),
                _MANIFEST,
            )

        return await session._workspace_job(save)

    async def _manifest(self, version):
        rows = json.loads((await self._get(version, _MANIFEST)).decode())
        if not isinstance(rows, list) or len(rows) > 4096:
            raise ValueError("Invalid history")
        out = {}
        total = 0
        for path, key, parts in rows:
            validate_volume_path(path)
            if (
                path in out
                or not isinstance(parts, list)
                or ("/" in path and out.get(path.rpartition("/")[0]) != (None, []))
            ):
                raise ValueError("Invalid history path")
            if key is None:
                if parts:
                    raise ValueError("Invalid directory")
            else:
                size, _, digest = key.partition("-")
                _id(digest)
                if (
                    not re.fullmatch("0|[1-9][0-9]{0,7}", size)
                    or int(size) > VOLUME_MAX_BYTES
                    or len(parts) != (int(size) + BLOCK - 1) // BLOCK
                ):
                    raise ValueError("Invalid history file")
                total += int(size)
                if total > 256 << 20:
                    raise ValueError("History too large")
                for part in parts:
                    _id(part)
            out[path] = (key, parts)
        return out

    async def open(self, version: str) -> Volume:
        """Mount an immutable manifest without restoring or reading all its blocks."""
        return _HistoryVolume(self, await self._manifest(version))

    async def diff(self, before: str, after: str) -> dict[str, list[str]]:
        """List added, changed and removed relative paths without loading file bodies."""
        a, b = await self._manifest(before), await self._manifest(after)
        return {
            "added": sorted(b.keys() - a.keys()),
            "removed": sorted(a.keys() - b.keys()),
            "changed": sorted(p for p in a.keys() & b.keys() if a[p] != b[p]),
        }

    async def _blocks(self, entry):
        key, parts = entry
        if key is None:
            raise IsADirectoryError("Expected a file")
        digest = sha256()
        size = 0
        for part in parts:
            data = await self._get(part, BLOCK)
            if len(data) != min(BLOCK, int(key.split("-")[0]) - size):
                raise ValueError("Incomplete history block")
            size += len(data)
            digest.update(data)
            yield data
        if key != f"{size}-{digest.hexdigest()}":
            raise ValueError("File digest mismatch")

    async def read(self, version: str, path: str) -> AsyncIterator[bytes]:
        """Stream verified file blocks without starting a session."""
        manifest = await self._manifest(version)
        if validate_volume_path(path) not in manifest:
            raise FileNotFoundError(path)
        async for block in self._blocks(manifest[path]):
            yield block

    async def restore(
        self,
        session: SandboxSession,
        version: str,
        *,
        mount: str,
        path: str | None = None,
        replace: bool = False,
    ) -> None:
        """Restore one relative file or the full version. Overwriting existing data requires replace=True."""

        async def apply():
            if session._pending is not None:
                raise RuntimeError("Commit or discard pending changes first")
            manifest = await self._manifest(version)
            transfer = Transfer(session.vfs)
            original = await session.vfs._tree(mount, transfer)
            before = original[0]
            if path is None:
                after = {p: item[0] for p, item in manifest.items()}
                exists = bool(before)
            else:
                if validate_volume_path(path) not in manifest:
                    raise FileNotFoundError(path)
                if manifest[path][0] is None or (
                    path in before and before[path] is None
                ):
                    raise IsADirectoryError(path)
                after = dict(before)
                parts = path.split("/")
                for i in range(1, len(parts)):
                    parent = "/".join(parts[:i])
                    if before.get(parent) is not None:
                        raise NotADirectoryError(parent)
                    after[parent] = None
                after[path] = manifest[path][0]
                exists = path in before
            if exists and replace is not True:
                raise FileExistsError("Workspace is not empty")
            for rel, key in after.items():
                if key is not None and before.get(rel) != key:
                    data = transfer.received[mount[1:] + "/" + rel] = bytearray()
                    async for block in self._blocks(manifest[rel]):
                        data.extend(block)
            originals = {mount[1:]: original}
            changes = {mount[1:]: after}
            transfer.verify(originals, changes)
            await session.vfs._publish(changes, originals, transfer)

        await session._workspace_job(apply)


class _HistoryVolume(_Indexed):
    def __init__(self, history, manifest):
        self._sources = (history._store,)
        self._history = history
        self._manifest = manifest
        self._tree = _Index()
        for path, (key, _) in manifest.items():
            if key is None:
                self._tree.add(path, True)
            else:
                self._tree.add(path, False, int(key.split("-")[0]), key)

    async def _index(self):
        return self._tree

    async def read(self, path, *, max_bytes=VOLUME_MAX_BYTES):
        if self._tree.file(path).size > max_bytes:
            raise ValueError("File exceeds limit")
        return b"".join(
            [block async for block in self._history._blocks(self._manifest[path])]
        )

    async def read_range(self, path, offset, length):
        size = self._tree.file(path).size
        if offset < 0 or length < 0:
            raise ValueError("Invalid range")
        end = min(size, offset + length)
        if end <= offset:
            return b""
        parts = self._manifest[path][1]
        data = bytearray()
        for i in range(offset // BLOCK, (end - 1) // BLOCK + 1):
            block = await self._history._get(parts[i], BLOCK)
            start = i * BLOCK
            if len(block) != min(BLOCK, size - start):
                raise ValueError("Incomplete history block")
            data.extend(block[max(0, offset - start) : end - start])
        return bytes(data)
