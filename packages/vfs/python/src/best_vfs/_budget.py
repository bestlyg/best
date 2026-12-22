"""Host-wide admission for live volume data. Cache keys never cross executions."""

from __future__ import annotations

import asyncio
import threading
import time
from collections import OrderedDict
from contextlib import asynccontextmanager, contextmanager

_DEFAULT_LIMITS = {
    "process_cache_bytes": 134217728,
    "execution_cache_bytes": 16777216,
    "cache_ttl_ms": 2000,
    "io_concurrency": 8,
    "io_inflight_bytes": 33554432,
    "io_chunk_bytes": 262144,
    "volume_fallback_bytes": 8388608,
    "directory_prefetch_entries": 16384,
    "directory_page_entries": 256,
    "volume_operations": 100000,
    "volume_entries": 100000,
}


class VolumeLimitError(RuntimeError):
    pass


class _Pool:
    def __init__(self):
        self.lock = threading.RLock()
        self.active = set()
        self.lru = OrderedDict()
        self.waiters = set()
        self.bytes = self.busy = self.requests = 0
        self.configure()

    def notify(self):
        # The shared pool may have waiters on other threads' event loops.
        for event, loop in self.waiters:
            try:
                loop.call_soon_threadsafe(event.set)
            except RuntimeError:
                if not loop.is_closed():
                    raise
        self.waiters.clear()

    def configure(self):
        self.notify()
        self.capacity = min(
            (b.process for b in self.active),
            default=_DEFAULT_LIMITS["process_cache_bytes"],
        )
        self.inflight = min(
            (b.inflight for b in self.active),
            default=_DEFAULT_LIMITS["io_inflight_bytes"],
        )
        self.concurrency = min(
            (b.concurrency for b in self.active),
            default=_DEFAULT_LIMITS["io_concurrency"],
        )

    def evict(self, amount):
        while self.bytes + amount > self.capacity and self.lru:
            owner, key = next(iter(self.lru))
            owner._drop(key)
        return self.bytes + amount <= self.capacity


_pool = _Pool()


class Budget:
    """Single execution, shared across mounts. Call close even after cancellation."""

    def __init__(self, limits=None):
        def value(key: str) -> int:
            return getattr(limits, key, None) or _DEFAULT_LIMITS[key]

        self.process = value("process_cache_bytes")
        self.capacity = value("execution_cache_bytes")
        self.inflight = value("io_inflight_bytes")
        self.concurrency = value("io_concurrency")
        self.chunk = min(self.inflight, value("io_chunk_bytes"))
        self.fallback = min(self.inflight, value("volume_fallback_bytes"))
        self.directory_bytes = min(
            self.inflight, max(4 << 20, self.fallback, self.chunk)
        )
        self.ttl = value("cache_ttl_ms") / 1000
        self.prefetch = value("directory_prefetch_entries")
        self.page = value("directory_page_entries")
        self.entries = value("volume_entries")
        self.operations = value("volume_operations")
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

    def _drop(self, key, replacement=None):
        if key in self._items:
            value, cost, _, dispose = self._items.pop(key)
            if dispose and value is not replacement:
                dispose()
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

    @contextmanager
    def hold(self, key, ttl=None):
        """Keep a resident cursor charged and pause expiry during one page."""
        with _pool.lock:
            item = self._items.get(key)
            if item is not None:
                self._lru.pop(key, None)
                _pool.lru.pop((self, key), None)
                self._items[key] = held = (*item[:2], None, item[3])
        try:
            yield
        finally:
            with _pool.lock:
                if item is not None and self._items.get(key) is held:
                    expiry = time.monotonic() + min(self.ttl, ttl or self.ttl)
                    self._items[key] = (*item[:2], expiry, item[3])
                    self._lru[key] = _pool.lru[(self, key)] = None

    async def metadata(self, items, load):
        """Borrow only free slots. The enclosing page already owns one slot."""
        if not items:
            return
        with _pool.lock:
            extra = min(
                len(items) - 1,
                self.concurrency - 1,
                max(0, _pool.concurrency - _pool.requests),
            )
            _pool.requests += extra
        queue = iter(items)

        async def worker():
            for item in queue:
                await load(item)

        try:
            tasks = [asyncio.create_task(worker()) for _ in range(1 + extra)]
            try:
                await asyncio.gather(*tasks)
            finally:
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
        finally:
            with _pool.lock:
                _pool.requests -= extra
                _pool.notify()

    def take(self, key):
        with _pool.lock:
            item = self.get(key)
            self._drop(key, item)
            return item

    def put(self, key, value, cost, *, ttl=None, pin=False, dispose=None):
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
                    self._items[key] = (value, cost, expiry, dispose)
                    self.bytes += cost
                    _pool.bytes += cost
                    return True
            if pin:
                self.fail("Insufficient cache for HTTP version")
            return False

    def clear(self):
        with _pool.lock:
            for key in list(self._items):
                self._drop(key)

    def close(self):
        with _pool.lock:
            self.closed = True
            self.clear()
            _pool.active.discard(self)
            _pool.configure()
            _pool.evict(0)

    def fail(self, message):
        with _pool.lock:
            self.error = self.error or VolumeLimitError(message)
            _pool.notify()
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
                event = asyncio.Event()
                waiter = (event, asyncio.get_running_loop())
                _pool.waiters.add(waiter)
            try:
                await event.wait()
            finally:
                with _pool.lock:
                    _pool.waiters.discard(waiter)
        try:
            yield
        finally:
            with _pool.lock:
                _pool.requests -= 1
                _pool.busy -= amount
                _pool.notify()
