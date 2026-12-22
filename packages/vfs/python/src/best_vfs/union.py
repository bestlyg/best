"""Merge logical trees without granting write access to lower layers."""

from __future__ import annotations

from collections.abc import AsyncIterator, Mapping
from dataclasses import replace
from typing import Literal

from .views import _children, _reader, _source, _Stream
from .volumes import (
    VOLUME_MAX_BYTES,
    MemoryVolume,
    Volume,
    VolumeEntry,
    VolumeFileStat,
    validate_volume_path,
)

UnionConflict = Literal["error", "first", "last"]


class UnionVolume(_Stream):
    """Merge equal directories recursively. Writes require an explicit source name."""

    @property
    def sync_only(self) -> bool:
        """True if a consumer must stage this volume for execution."""
        return True

    def __init__(
        self,
        sources: Mapping[str, Volume],
        *,
        conflict: UnionConflict = "error",
        write_target: str | None = None,
        max_entries: int = 100000,
    ):
        if (
            not isinstance(sources, Mapping)
            or not sources
            or conflict not in ("error", "first", "last")
        ):
            raise ValueError("Expected named sources and a valid conflict policy")
        if type(max_entries) is not int or not 1 <= max_entries <= 1000000:
            raise ValueError("Invalid union scan limit")
        self._layers = {}
        for name, volume in sources.items():
            if "/" in validate_volume_path(name) or ":" in name or name.isdecimal():
                raise ValueError("Expected a non-numeric source name without / or :")
            self._layers[name] = _source(volume)
        self._sources = tuple(self._layers.values())
        self._order = list(self._layers)
        if conflict == "last":
            self._order.reverse()
        self._strict = conflict == "error"
        self._limit = max_entries
        self._target = write_target
        if write_target is not None:
            if write_target not in self._layers:
                raise ValueError("Unknown write target")
            caps = self._layers[write_target].capabilities
            if not (
                caps.write or caps.create or caps.delete or caps.mkdir or caps.rmdir
            ):
                raise PermissionError("Write target is read-only")
            self.capabilities = replace(caps, rename=False)

    async def _entries(self, volume, parent, only):
        # Avoid re-scanning every sibling for each path in an in-memory tree.
        if only is not None and type(volume) is MemoryVolume:
            children = volume._dirs.get(parent, {})
            if only in children:
                data = children[only]
                yield (
                    VolumeEntry(only, "directory")
                    if data is None
                    else VolumeEntry(only, "file", len(data))
                )
            return
        async for entry in _children(volume, parent):
            yield entry

    async def _scan(self, parent, layers, only=None):
        # A path lookup retains only matches. A directory listing has to buffer
        # one level so a later conflict cannot expose a partial listing.
        groups = {}
        remaining = self._limit
        for name in layers:
            async for entry in self._entries(self._layers[name], parent, only):
                remaining -= 1
                if remaining < 0:
                    raise ValueError("Union scan limit exceeded")
                if not isinstance(entry, VolumeEntry):
                    raise TypeError("Invalid directory entry")
                if only is not None and entry.name != only:
                    continue
                if entry.name not in groups:
                    groups[entry.name] = (entry, [name])
                else:
                    first, matches = groups[entry.name]
                    if (
                        matches[-1] == name
                        or entry.type != first.type
                        or (self._strict and entry.type == "file")
                    ):
                        raise FileExistsError(
                            f"Union conflict at {parent}/{entry.name}"
                        )
                    matches.append(name)
                if only is not None:
                    break
        return groups

    async def _lookup(self, path, *, missing=False):
        layers = self._order
        parent = ""
        parts = validate_volume_path(path).split("/")
        for i, part in enumerate(parts):
            group = (await self._scan(parent, layers, part)).get(part)
            if group is None:
                if missing and i == len(parts) - 1:
                    return None, []
                raise FileNotFoundError(path)
            entry, layers = group
            if i < len(parts) - 1 and entry.type != "directory":
                raise NotADirectoryError(part)
            parent = f"{parent}/{part}" if parent else part
        return entry, layers

    async def origins(self, path: str) -> tuple[str, ...]:
        """Return the contributing source names in precedence order, including shadowed files."""
        return tuple((await self._lookup(path))[1] if path else self._order)

    async def iterdir(self, path: str) -> AsyncIterator[VolumeEntry]:
        layers = self._order
        if path:
            entry, layers = await self._lookup(path)
            if entry.type != "directory":
                raise NotADirectoryError(path)
        for entry, names in (await self._scan(path, layers)).values():
            if entry.version is not None:
                entry = replace(
                    entry,
                    version=names[0] + ":" + entry.version
                    if entry.type == "file"
                    else None,
                )
            yield entry

    async def _file(self, path):
        entry, names = await self._lookup(path)
        if entry.type != "file":
            raise IsADirectoryError(path)
        return self._layers[names[0]]

    async def stat(self, path: str) -> VolumeFileStat:
        entry, names = await self._lookup(path)
        if entry.type == "directory":
            return VolumeFileStat(is_dir=True)
        info = await self._layers[names[0]].stat(path)
        return replace(
            info,
            version=names[0] + ":" + info.version if info.version is not None else None,
        )

    async def read(self, path: str, *, max_bytes: int = VOLUME_MAX_BYTES) -> bytes:
        return await (await self._file(path)).read(path, max_bytes=max_bytes)

    async def read_range(self, path: str, offset: int, length: int) -> bytes:
        v, p = _reader(await self._file(path), path)
        if v.range_mode == "whole":
            return (await v.read(p, max_bytes=8 << 20))[offset : offset + length]
        return await v.read_range(p, offset, length)

    async def _writable(self, path, op, *, create=False):
        if self._target is None or not getattr(self.capabilities, op):
            raise PermissionError(path)
        entry, names = await self._lookup(path, missing=create)
        if create and entry:
            raise FileExistsError(path)
        if names and (
            names[0] != self._target or (op in ("delete", "rmdir") and len(names) > 1)
        ):
            raise PermissionError(
                "Cannot change another source or reveal a hidden file"
            )
        return self._layers[self._target]

    async def commit(self, path: str, content: bytes, *, version: str | None) -> str:
        v = await self._writable(
            path, "create" if version is None else "write", create=version is None
        )
        prefix = self._target + ":"
        if version is not None and not version.startswith(prefix):
            raise FileExistsError("Version conflict")
        token = await v.commit(
            path,
            content,
            version=version[len(prefix) :] if version is not None else None,
        )
        return prefix + token

    async def mkdir(self, path: str):
        await (await self._writable(path, "mkdir", create=True)).mkdir(path)

    async def rmdir(self, path: str):
        await (await self._writable(path, "rmdir")).rmdir(path)

    async def unlink(self, path: str):
        await (await self._writable(path, "delete")).unlink(path)
