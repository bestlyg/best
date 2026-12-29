# Resolve host-side projections only after the VFS has checked the visible path.
from __future__ import annotations

import asyncio
import hashlib
import inspect
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping
from uuid import uuid4

from .volumes import (
    VOLUME_MAX_BYTES,
    DirectoryVolume,
    MemoryVolume,
    Volume,
    VolumeCapabilities,
    VolumeEntry,
    VolumeFileStat,
    validate_volume_path,
)


def _source(volume: Volume, *, listing=True) -> Volume:
    if not isinstance(volume, Volume):
        raise TypeError("Expected a Volume")
    if not volume.composable:
        raise ValueError("Volume requires a top-level mount")
    if not volume.capabilities.read or (listing and not volume.capabilities.listdir):
        raise PermissionError("Source volume is not readable or listable")
    return volume


def _limit(value):
    if type(value) is not int or not 0 < value <= VOLUME_MAX_BYTES:
        raise ValueError("Invalid volume byte limit")
    return value


class _Index:
    """Direct children only, with implicit parents and no file/directory collisions."""

    def __init__(self):
        self.dirs = {"": {}}

    def add(self, path, directory=False, size=None, version=None):
        parent, _, name = validate_volume_path(path).rpartition("/")
        if path.count("/") >= 256 or len(path.encode()) > 4096:
            raise ValueError("Indexed path exceeds limit")
        keys = []
        current = path if directory else parent
        while current not in self.dirs:
            keys.append(current)
            current = current.rpartition("/")[0]
        for key in reversed(keys):
            previous, _, child = key.rpartition("/")
            if child in self.dirs[previous]:
                raise ValueError("File conflicts with directory")
            self.dirs[previous][child] = VolumeEntry(child, "directory")
            self.dirs[key] = {}
        if not directory:
            if name in self.dirs[parent] or path in self.dirs:
                raise ValueError("File conflicts with directory")
            self.dirs[parent][name] = VolumeEntry(name, "file", size, version)

    def file(self, path):
        parent, _, name = validate_volume_path(path).rpartition("/")
        item = self.dirs.get(parent, {}).get(name)
        if not item or item.type != "file":
            raise FileNotFoundError(path)
        return item

    def children(self, path):
        if path not in self.dirs:
            raise FileNotFoundError(path)
        return self.dirs[path].values()


class _Stream(Volume):
    """供适配器继承的卷基类。实现 iterdir 或 listdir，并用 _storage_paths 声明专用存储路径，_sources 声明底层卷。"""

    _storage_paths = ()
    _sources: tuple[Volume, ...] = ()

    async def listdir(self, path: str) -> list[VolumeEntry]:
        return [child async for child in self.iterdir(path)]


async def _children(source, path):
    entries = (
        source._children(path) if type(source) is MemoryVolume else source.iterdir(path)
    )
    async for child in entries:
        yield child


class _Projection(_Stream):
    def _route(self, path) -> tuple[Volume, str]:
        raise NotImplementedError

    async def stat(self, path: str) -> VolumeFileStat:
        source, key = self._route(path)
        return await source.stat(key)

    async def read(self, path: str, *, max_bytes: int = VOLUME_MAX_BYTES) -> bytes:
        source, key = self._route(path)
        data = await source.read(key, max_bytes=max_bytes)
        if len(data) > max_bytes:
            raise ValueError("File exceeds limit")
        return data

    async def read_range(self, path: str, offset: int, length: int) -> bytes:
        source, key = self._route(path)
        return await source.read_range(key, offset, length)


def _storage_paths(volume):
    # A raw bind must not expose the backing store of a filtered view.
    pending = [volume]
    seen = set()
    while pending:
        current = pending.pop()
        if id(current) in seen:
            continue
        seen.add(id(current))
        if isinstance(current, DirectoryVolume):
            yield current.root
        elif isinstance(current, _Stream):
            yield from current._storage_paths
            pending.extend(current._sources)


def _reader(volume, path):
    while isinstance(volume, _Projection):
        child, path = volume._route(path)
        if child is volume:
            break
        volume = child
    return volume, path


class ManifestVolume(_Projection):
    """Expose only explicitly mapped files, under host-selected names."""

    def __init__(self, files: Mapping[str, tuple[Volume, str]]):
        self._index = _Index()
        self._files = {}
        for path, (source, key) in files.items():
            self._index.add(path)
            self._files[path] = (
                _source(source, listing=False),
                validate_volume_path(key),
            )
        self._sources = tuple(source for source, _ in self._files.values())

    def _route(self, path):
        if validate_volume_path(path) not in self._files:
            raise FileNotFoundError(path)
        return self._files[path]

    async def stat(self, path: str) -> VolumeFileStat:
        if path in self._index.dirs:
            return VolumeFileStat(is_dir=True)
        return await super().stat(path)

    async def iterdir(self, path: str) -> AsyncIterator[VolumeEntry]:
        for child in self._index.children(path):
            yield child


class SubVolume(_Projection):
    """Expose a single relative directory of a source as a read-only root."""

    def __init__(self, source: Volume, prefix: str):
        self._sources = (_source(source),)
        self._prefix = validate_volume_path(prefix)

    def _route(self, path):
        return self._sources[0], self._prefix + "/" + validate_volume_path(path)

    def search_candidates(self, path: str, glob: str, pattern: str | None, limit: int):
        source = self._sources[0]
        key = self._route(path)[1] if path else self._prefix
        return source.search_candidates(key, glob, pattern, limit)

    async def iterdir(self, path: str) -> AsyncIterator[VolumeEntry]:
        key = self._route(path)[1] if path else self._prefix
        async for child in _children(self._sources[0], key):
            yield child


class CompositeVolume(_Projection):
    """Present multiple sources as disjoint read-only child directories."""

    def __init__(self, children: Mapping[str, Volume]):
        self._children = {}
        for name, child in children.items():
            if "/" in validate_volume_path(name):
                raise ValueError("Expected a single directory name")
            self._children[name] = _source(child)
        self._sources = tuple(self._children.values())

    def _split(self, path):
        name, _, key = validate_volume_path(path).partition("/")
        if name not in self._children:
            raise FileNotFoundError(path)
        return self._children[name], key

    async def stat(self, path: str) -> VolumeFileStat:
        source, key = self._split(path)
        return await source.stat(key) if key else VolumeFileStat(is_dir=True)

    def _route(self, path):
        source, key = self._split(path)
        if not key:
            raise IsADirectoryError(path)
        return source, key

    def search_candidates(self, path: str, glob: str, pattern: str | None, limit: int):
        if not path:
            return None
        source, key = self._split(path)
        return source.search_candidates(key, glob, pattern, limit)

    async def iterdir(self, path: str) -> AsyncIterator[VolumeEntry]:
        if not path:
            for name in self._children:
                yield VolumeEntry(name, "directory")
        else:
            async for child in _children(*self._split(path)):
                yield child


class GeneratedVolume(_Stream):
    """Render a fixed list of host callbacks on demand, once per successful file."""

    def __init__(
        self,
        files: Mapping[str, Callable[[], str | bytes | Awaitable[str | bytes]]],
        *,
        max_bytes: int = 8 << 20,
    ):
        self._remaining = _limit(max_bytes)
        self._index = _Index()
        self._files = dict(files)
        for name, fn in self._files.items():
            self._index.add(name)
            if not callable(fn):
                raise TypeError("Expected a file generator")
        self._values: dict[str, bytes] = {}
        self._lock = asyncio.Lock()

    async def stat(self, path: str) -> VolumeFileStat:
        if path in self._index.dirs:
            return VolumeFileStat(is_dir=True)
        return await super().stat(path)

    async def iterdir(self, path: str) -> AsyncIterator[VolumeEntry]:
        for entry in self._index.children(path):
            yield entry

    async def read(self, path: str, *, max_bytes: int = VOLUME_MAX_BYTES) -> bytes:
        if validate_volume_path(path) not in self._files:
            raise FileNotFoundError(path)
        async with self._lock:
            if path not in self._values:
                value = self._files[path]()
                if inspect.isawaitable(value):
                    value = await value
                if isinstance(value, str):
                    value = value.encode()
                if not isinstance(value, bytes):
                    raise TypeError("Expected text or bytes")
                if len(value) > min(self._remaining, max_bytes):
                    raise ValueError("Generated file exceeds limit")
                self._remaining -= len(value)
                self._values[path] = value
            data = self._values[path]
            if len(data) > max_bytes:
                raise ValueError("File exceeds limit")
            return data

    async def read_range(self, path: str, offset: int, length: int) -> bytes:
        return (await self.read(path))[offset : offset + length]


class OverlayVolume(_Projection):
    """Keep bounded, private file edits and deletions over a stable lower tree."""

    capabilities = VolumeCapabilities(write=True, create=True, delete=True)

    def __init__(self, lower: Volume, *, max_bytes: int = 8 << 20):
        self._sources = (_source(lower),)
        self._remaining = _limit(max_bytes)
        self._upper: dict[str, bytes] = {}
        self._changes: dict[str, str | None] = {}
        self._lock = asyncio.Lock()

    def _route(self, path):
        validate_volume_path(path)
        if path not in self._changes:
            return self._sources[0], path
        if self._changes[path] is None:
            raise FileNotFoundError(path)
        return self, path

    async def stat(self, path: str) -> VolumeFileStat:
        source, key = self._route(path)
        if source is self:
            return VolumeFileStat(
                size=len(self._upper[key]), version=self._changes[key]
            )
        info = await source.stat(key)
        if info.is_dir or info.version or (info.size or 0) > VOLUME_MAX_BYTES:
            return info
        data = await self.read(path, max_bytes=VOLUME_MAX_BYTES)
        return VolumeFileStat(size=len(data), version=hashlib.sha256(data).hexdigest())

    async def iterdir(self, path: str) -> AsyncIterator[VolumeEntry]:
        prefix = validate_volume_path(path) + "/" if path else ""
        async for entry in _children(self._sources[0], path):
            if prefix + entry.name not in self._changes:
                yield entry
        for key, version in self._changes.items():
            if version is not None and key.rpartition("/")[0] == path:
                yield VolumeEntry(
                    key.rpartition("/")[2], "file", len(self._upper[key]), version
                )

    async def read(self, path: str, *, max_bytes: int = VOLUME_MAX_BYTES) -> bytes:
        if self._route(path)[0] is not self:
            return await super().read(path, max_bytes=max_bytes)
        data = self._upper[path]
        if len(data) > max_bytes:
            raise ValueError("File exceeds limit")
        return data

    async def read_range(self, path: str, offset: int, length: int) -> bytes:
        if self._route(path)[0] is not self:
            return await super().read_range(path, offset, length)
        return self._upper[path][offset : offset + length]

    def _change(self, path, content):
        previous = len(self._upper[path]) if self._changes.get(path) else 0
        cost = (len(content) if content is not None else 0) - previous
        if path not in self._changes:
            cost += 192 + len(path.encode())
        if cost > self._remaining:
            raise ValueError("Overlay exceeds limit")
        self._remaining -= cost
        if content is None:
            self._upper.pop(path, None)
            self._changes[path] = None
        else:
            self._upper[path] = bytes(content)
            self._changes[path] = uuid4().hex
        return self._changes[path]

    async def commit(self, path: str, content: bytes, *, version: str | None) -> str:
        async with self._lock:
            if version is None:
                parent, _, name = validate_volume_path(path).rpartition("/")
                async for entry in self.iterdir(parent):
                    if entry.name == name:
                        raise FileExistsError(path)
            else:
                current = await self.stat(path)
                if current.is_dir or current.version != version:
                    raise FileExistsError("Version conflict")
            return self._change(path, content)

    async def unlink(self, path: str):
        async with self._lock:
            if (await self.stat(path)).is_dir:
                raise IsADirectoryError(path)
            self._change(path, None)
