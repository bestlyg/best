"""Host-wide admission for live volume data. Cache keys never cross executions."""

from __future__ import annotations

import asyncio
import threading
import time
from collections import OrderedDict
from contextlib import asynccontextmanager


class VolumeLimitError(RuntimeError):
    pass


class _Pool:
    def __init__(self):
        self.lock = threading.RLock()
        self.active = set()
        self.lru = OrderedDict()
        self.bytes = self.busy = self.requests = 0
        self.configure()

    def configure(self):
        self.capacity = min((b.process for b in self.active), default=128 << 20)
        self.inflight = min((b.inflight for b in self.active), default=32 << 20)
        self.concurrency = min((b.concurrency for b in self.active), default=8)

    def evict(self, amount):
        while self.bytes + amount > self.capacity and self.lru:
            owner, key = next(iter(self.lru))
            owner._drop(key)
        return self.bytes + amount <= self.capacity


_pool = _Pool()


class Budget:
    """Single execution, shared across mounts. Call close even after cancellation."""

    def __init__(self, limits=None):
        self.process = getattr(limits, "process_cache_bytes", None) or 128 << 20
        self.capacity = getattr(limits, "execution_cache_bytes", None) or 16 << 20
        self.inflight = getattr(limits, "io_inflight_bytes", None) or 32 << 20
        self.concurrency = getattr(limits, "io_concurrency", None) or 8
        self.chunk = min(
            self.inflight, getattr(limits, "io_chunk_bytes", None) or 256 << 10
        )
        self.fallback = min(
            self.inflight, getattr(limits, "volume_fallback_bytes", None) or 8 << 20
        )
        self.directory_bytes = min(
            self.inflight, max(4 << 20, self.fallback, self.chunk)
        )
        self.ttl = (getattr(limits, "cache_ttl_ms", None) or 2000) / 1000
        self.page = getattr(limits, "directory_page_entries", None) or 256
        self.entries = getattr(limits, "volume_entries", None) or 100000
        self.operations = getattr(limits, "volume_operations", None) or 100000
        self.error = None
        self.closed = False
        self.bytes = 0
        self._items = {}
        self._lru = OrderedDict()
        if limits is not None:
            with _pool.lock:
                _pool.active.add(self)
                _pool.configure()
                if not _pool.evict(0):
                    self.close()
                    raise VolumeLimitError("Process cache occupied by pinned versions")

    def _drop(self, key):
        if key in self._items:
            cost = self._items.pop(key)[1]
            self.bytes -= cost
            _pool.bytes -= cost
            self._lru.pop(key, None)
            _pool.lru.pop((self, key), None)

    def get(self, key):
        with _pool.lock:
            item = self._items.get(key)
            if item is None:
                return None
            if item[2] is not None:
                if item[2] <= time.monotonic():
                    self._drop(key)
                    return None
                self._lru.move_to_end(key)
                _pool.lru.move_to_end((self, key))
            return item[0]

    def put(self, key, value, cost, *, ttl=None, pin=False):
        with _pool.lock:
            if self.closed:
                return False
            self._drop(key)
            if cost <= min(self.capacity, _pool.capacity):
                while self.bytes + cost > self.capacity and self._lru:
                    self._drop(next(iter(self._lru)))
                if self.bytes + cost <= self.capacity and _pool.evict(cost):
                    expiry = None
                    if not pin:
                        expiry = time.monotonic() + min(self.ttl, ttl or self.ttl)
                        self._lru[key] = _pool.lru[(self, key)] = None
                    self._items[key] = (value, cost, expiry)
                    self.bytes += cost
                    _pool.bytes += cost
                    return True
            if pin:
                self.fail("Insufficient cache for HTTP version")
            return False

    def close(self):
        with _pool.lock:
            self.closed = True
            for key in list(self._items):
                self._drop(key)
            _pool.active.discard(self)
            _pool.configure()
            _pool.evict(0)

    def fail(self, message):
        self.error = self.error or VolumeLimitError(message)
        raise VolumeLimitError(str(self.error))

    @asynccontextmanager
    async def io(self, amount, *, count=True):
        if self.error:
            raise VolumeLimitError(str(self.error))
        if count:
            if self.operations <= 0:
                self.fail("Volume operation limit exceeded")
            self.operations -= 1
        while True:
            with _pool.lock:
                if self.error:
                    raise VolumeLimitError(str(self.error))
                if self.closed or amount < 0 or amount > _pool.inflight:
                    self.fail("Volume in-flight byte limit exceeded")
                if (
                    _pool.requests < _pool.concurrency
                    and _pool.busy + amount <= _pool.inflight
                ):
                    _pool.requests += 1
                    _pool.busy += amount
                    break
            await asyncio.sleep(0.005)
        try:
            yield
        finally:
            with _pool.lock:
                _pool.requests -= 1
                _pool.busy -= amount
