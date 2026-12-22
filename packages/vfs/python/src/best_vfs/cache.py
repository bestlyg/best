"""Read-through caches deliberately scoped to a single source and trust domain."""

from __future__ import annotations

from collections.abc import AsyncIterator

from ._budget import Budget
from .views import _children, _reader, _source, _Stream
from .volumes import (
    VOLUME_MAX_BYTES,
    Volume,
    VolumeEntry,
    VolumeFileStat,
    validate_volume_path,
)


class CachedVolume(_Stream):
    """Read-only view. Invalidate after external changes or permission revocation."""

    @property
    def sync_only(self) -> bool:
        """True if a consumer must stage this volume for execution."""
        return True

    def __init__(
        self, source: Volume, *, max_bytes: int = 16 << 20, ttl_ms: int = 2000
    ):
        self._source = _source(source)
        if type(max_bytes) is not int or not 0 < max_bytes <= 128 << 20:
            raise ValueError("Invalid cache size")
        if type(ttl_ms) is not int or not 0 < ttl_ms <= 86400000:
            raise ValueError("Invalid cache TTL")
        self._sources = (self._source,)
        self._budget = Budget()
        self._budget.capacity = max_bytes
        self._budget.ttl = ttl_ms / 1000
        self._epoch = 0

    @property
    def cached_bytes(self) -> int:
        return self._budget.bytes

    def invalidate(self) -> None:
        """Do not let an older in-flight request repopulate this cache."""
        self._epoch += 1
        self._budget.clear()

    async def iterdir(self, path: str) -> AsyncIterator[VolumeEntry]:
        key = ("dir", validate_volume_path(path) if path else "")
        hit = self._budget.get(key)
        if hit is not None:
            for item in hit:
                yield item
            return
        epoch = self._epoch
        cost = 128 + len(path.encode())
        entries = []
        async for item in _children(self._source, path):
            cost += 128 + len(item.name.encode()) + len((item.version or "").encode())
            if cost <= self._budget.capacity:
                entries.append(item)
            else:
                entries.clear()
            yield item
        # An interrupted iteration must never turn a prefix into a full directory.
        if epoch == self._epoch and cost <= self._budget.capacity:
            self._budget.put(key, tuple(entries), cost)

    async def stat(self, path: str) -> VolumeFileStat:
        key = ("stat", validate_volume_path(path))
        hit = self._budget.get(key)
        if hit is not None:
            return hit
        epoch = self._epoch
        info = await self._source.stat(path)
        if epoch == self._epoch:
            self._budget.put(
                key, info, 192 + len(path.encode()) + len((info.version or "").encode())
            )
        return info

    async def read(self, path: str, *, max_bytes: int = VOLUME_MAX_BYTES) -> bytes:
        key = ("read", validate_volume_path(path))
        epoch = self._epoch
        data = self._budget.get(key)
        if data is None:
            data = await self._source.read(path, max_bytes=max_bytes)
            if (
                epoch == self._epoch
                and isinstance(data, bytes)
                and len(data) <= max_bytes
            ):
                self._budget.put(key, data, 128 + len(path.encode()) + len(data))
        if not isinstance(data, bytes) or len(data) > max_bytes:
            raise ValueError("File exceeds limit")
        return data

    async def read_range(self, path: str, offset: int, length: int) -> bytes:
        key = ("range", validate_volume_path(path), offset, length)
        data = self._budget.get(key)
        if data is None:
            epoch = self._epoch
            v, p = _reader(self._source, path)
            if v.range_mode == "whole":
                return (await self.read(path, max_bytes=self._budget.fallback))[
                    offset : offset + length
                ]
            data = await v.read_range(p, offset, length)
            if not isinstance(data, bytes) or len(data) > length:
                raise ValueError("Invalid range response")
            if epoch == self._epoch:
                self._budget.put(key, data, 160 + len(path.encode()) + len(data))
        return data
