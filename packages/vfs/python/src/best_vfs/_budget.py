"""Bound retained data across volume instances. Keys are private to one owner."""

import asyncio
import threading
import time
from collections import OrderedDict
from contextlib import asynccontextmanager

_LOCK = threading.RLock()
_LRU = OrderedDict()
_CAPACITY = 128 << 20
_bytes = 0
_waiters = set()
_busy = _requests = 0


class Budget:
    concurrency = 8
    fallback = 8 << 20
    chunk = 256 << 10

    def __init__(self, max_bytes=16 << 20, ttl_ms=2000):
        if type(max_bytes) is not int or not 0 < max_bytes <= _CAPACITY:
            raise ValueError("Invalid cache size")
        if type(ttl_ms) is not int or not 0 < ttl_ms <= 86400000:
            raise ValueError("Invalid cache TTL")
        self.capacity = max_bytes
        self.ttl = ttl_ms / 1000
        self._items = OrderedDict()
        self.bytes = 0

    def _drop(self, key):
        global _bytes
        _, cost, _ = self._items.pop(key)
        del _LRU[self, key]
        self.bytes -= cost
        _bytes -= cost

    def clear(self):
        with _LOCK:
            while self._items:
                self._drop(next(iter(self._items)))

    def get(self, key):
        with _LOCK:
            if key not in self._items:
                return None
            data, _, expiry = self._items[key]
            if expiry <= time.monotonic():
                self._drop(key)
                return None
            self._items.move_to_end(key)
            _LRU.move_to_end((self, key))
            return data

    def put(self, key, data, cost):
        global _bytes
        with _LOCK:
            if key in self._items:
                self._drop(key)
            if cost > self.capacity:
                return
            while self.bytes + cost > self.capacity:
                self._drop(next(iter(self._items)))
            while _bytes + cost > _CAPACITY:
                owner, victim = next(iter(_LRU))
                owner._drop(victim)
            self._items[key] = (data, cost, time.monotonic() + self.ttl)
            _LRU[self, key] = None
            self.bytes += cost
            _bytes += cost

    @asynccontextmanager
    async def io(self, amount):
        """Share HTTP range and fallback admission across event loops."""
        global _busy, _requests
        while True:
            with _LOCK:
                if _requests < self.concurrency and _busy + amount <= 32 << 20:
                    _requests += 1
                    _busy += amount
                    break
                event = asyncio.Event()
                waiter = (event, asyncio.get_running_loop())
                _waiters.add(waiter)
            try:
                await event.wait()
            finally:
                with _LOCK:
                    _waiters.discard(waiter)
        try:
            yield
        finally:
            with _LOCK:
                _busy -= amount
                _requests -= 1
                for event, loop in _waiters:
                    if not loop.is_closed():
                        loop.call_soon_threadsafe(event.set)
                _waiters.clear()
