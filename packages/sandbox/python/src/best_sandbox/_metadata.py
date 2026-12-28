"""Per-execution authorized metadata, paging and whole-file fallback."""

import asyncio
import json
from weakref import WeakValueDictionary

from ._budget import Budget
from .vfs import VirtualFileSystem
from best_vfs.extension import reader as _reader
from best_vfs import Volume


class DirectoryCache:
    def __init__(self, vfs: VirtualFileSystem, budget: Budget):
        self.vfs = vfs
        self.budget = budget
        self.generation = 0
        self._locks = WeakValueDictionary()
        self._readers = {}

    def reader(self, volume, key):
        source, p = _reader(volume, key)
        view = self._readers.get(id(source))
        if view is None:
            view = source.execution_view()
            if not isinstance(view, Volume) or not view.capabilities.read:
                raise TypeError("Expected a readable execution view")
            view = view._view(self.budget)
            if view.range_mode not in ("whole", "range", "adaptive") or (
                view.range_mode != "whole"
                and type(view).read_range is Volume.read_range
            ):
                raise ValueError("Invalid volume range mode")
            self._readers[id(source)] = view
        return view, p

    def clear(self):
        self.generation += 1

    def key(self, kind, path):
        return kind, self.generation, self.vfs._generation, path

    async def get(self, path, name=None, *, limit=None):
        async with self._locks.setdefault(path, asyncio.Lock()):
            entries, index, _ = await self._advance(path, name=name, limit=limit)
            return entries, index

    async def _batch(self, path, volume, relative):
        budget = self.budget
        ceiling = min(budget.capacity, budget.directory_bytes // 2, budget.process)
        limit = min(budget.prefetch, budget.entries, ceiling // 256)
        if (
            limit < 2
            or volume.capabilities.writable
            or not volume.capabilities.read
            or type(volume).list_tree is Volume.list_tree
            or any(p.startswith(path + "/") for p in self.vfs._permissions.deny_read)
        ):
            return None
        generation = self.key("directory", path)
        batch = await volume.list_tree(relative, limit, ceiling)
        if batch is None:
            return None
        if "" not in batch or len(batch) > limit + 1:
            raise ValueError("Invalid directory batch")
        states = {}
        for name in ("", *(n for n in batch if n != "")):
            if name != "" and (
                name not in states[path].index
                or states[path].index[name].type != "directory"
            ):
                raise ValueError("Invalid directory batch parent")
            full = path + "/" + name if name else path
            entries = batch[name]
            if not isinstance(entries, (tuple, list)) or len(entries) > limit:
                raise ValueError("Directory batch exceeds limit")
            limit -= len(entries)
            state = _Listing(self.vfs, full, budget, entries)
            async for entry in state.cursor:
                state.entries.append(entry)
                state.index[entry.name] = entry
            state.done = True
            ceiling -= state.cost
            if ceiling < 0:
                budget.fail("Directory batch exceeds byte limit")
            states[full] = state
        if generation != self.key("directory", path):
            budget.fail("Directory changed during batch")
        for full, state in states.items():
            key = self.key("directory", full)
            if full != path and not budget.get(key) and full not in self._locks:
                budget.put(key, state, state.cost)
        return states[path]

    async def _advance(self, path, *, offset=0, limit=None, name=None):
        # One authorized iterator serves forward pages, rewinds and point lookups.
        volume, relative = self.vfs._resolve(path, "listdir")
        key = self.key("directory", path)
        state = self.budget.get(key)
        if state is not None:
            if offset > len(state.entries):
                raise ValueError("Invalid directory offset")
            if (
                state.done
                or (name is not None and name in state.index)
                or (limit is not None and len(state.entries) >= limit)
            ):
                return state.entries, state.index, state.done
            state = self.budget.take(key)
        if state is None:
            if offset:
                self.budget.fail("Directory pagination expired")
            state = await self._batch(path, volume, relative) or _Listing(
                self.vfs, path, self.budget
            )
        if offset > len(state.entries):
            raise ValueError("Invalid directory offset")
        try:
            while not state.done and (limit is None or len(state.entries) < limit):
                if name is not None and name in state.index:
                    break
                child = await anext(state.cursor, None)
                if child is None:
                    state.done = True
                    break
                state.entries.append(child)
                state.index[child.name] = child
            if key != self.key("directory", path):
                self.budget.fail("Directory changed during pagination")
            if (
                not self.budget.put(
                    key,
                    state,
                    state.cost,
                    ttl=0.25 if volume.capabilities.writable else None,
                    dispose=None if state.done else state.dispose,
                )
                and not state.done
            ):
                await state.cursor.aclose()
            return state.entries, state.index, state.done
        except BaseException:
            self.clear()
            await state.cursor.aclose()
            raise

    async def size(self, path, v, p, *, listing=False):
        """Enrich unknown lengths without triggering a whole read while listing."""
        key = self.key("size", path)
        size = self.budget.get(key)
        if size is not None:
            return size
        if listing or type(v).stat is Volume.stat:
            size = await v._metadata_size(p)
            if size is None and not listing:
                return len(await self.whole(path, v, p))
        else:
            size = (await v.stat(p)).size
        if size is None and listing:
            return None
        if type(size) is not int or not 0 <= size <= 2**53 - 1:
            raise ValueError("Missing or invalid file size")
        # HTTP already accounts for a pinned size and version together.
        if not v._pinned:
            self.budget.put(
                key,
                size,
                128 + len(path.encode()),
                ttl=0.25 if v.capabilities.writable else None,
            )
        return size

    async def page(self, path, offset, details):
        # Hold through metadata enrichment: another cursor advance temporarily
        # removes this listing from the LRU while it is in flight.
        async with self._locks.setdefault(path, asyncio.Lock()):
            return await self._page(path, offset, details)

    async def _details(self, path, children):
        sizes = {}

        groups = {}
        for child in children:
            if child.type != "file" or child.size is not None:
                continue
            full = f"{path}/{child.name}"
            volume, p = self.reader(*self.vfs._resolve(full, "read"))
            cached = self.budget.get(self.key("size", full))
            if cached is not None:
                sizes[child.name] = cached
            else:
                groups.setdefault(id(volume), (volume, []))[1].append(
                    (child.name, full, p)
                )

        for volume, group in groups.values():
            values = await volume.metadata_sizes([p for _, _, p in group])
            if values is None:

                async def load(item, v=volume):
                    name, full, p = item
                    try:
                        sizes[name] = await self.size(full, v, p, listing=True)
                    except (OSError, KeyError, ValueError):
                        pass

                await self.budget.metadata(group, load)
                continue
            if not isinstance(values, list) or len(values) != len(group):
                raise ValueError("Invalid batch metadata")
            for (name, full, _), size in zip(group, values):
                if size is not None:
                    if type(size) is not int or not 0 <= size <= 2**53 - 1:
                        raise ValueError("Invalid batch metadata")
                    sizes[name] = size
                    self.budget.put(
                        self.key("size", full),
                        size,
                        128 + len(full.encode()),
                        ttl=0.25 if volume.capabilities.writable else None,
                    )
        return sizes

    async def _page(self, path, offset, details):
        if type(offset) is not int or offset < 0:
            raise ValueError("Invalid directory offset")
        entries, _, done = await self._advance(
            path, offset=offset, limit=offset + self.budget.page
        )
        page = []
        remaining = min(1 << 20, self.budget.inflight)
        children = entries[offset : offset + self.budget.page]
        sizes = {}
        if details:
            volume, _ = self.vfs._resolve(path, "listdir")
            key = self.key("directory", path)
            with self.budget.hold(key, 0.25 if volume.capabilities.writable else None):
                sizes = await self._details(path, children)
            if key != self.key("directory", path):
                self.budget.fail("Directory changed during pagination")
        for child in children:
            item = {"name": child.name, "type": child.type}
            size = sizes.get(child.name, child.size)
            if size is not None:
                item["size"] = size
            remaining -= (
                len(
                    json.dumps(item, ensure_ascii=False, separators=(",", ":")).encode()
                )
                + 1
            )
            if remaining < 0:
                if not page:
                    self.budget.fail("Volume entry exceeds page byte limit")
                break
            page.append(item)
        end = offset + len(page)
        more = not done or end < len(entries)
        if more and self.budget.get(self.key("directory", path)) is None:
            self.budget.fail("Insufficient cache or TTL for directory pagination")
        return {"entries": page, "next": end if more else None}

    async def whole(self, path, v: Volume, p):
        key = self.key("whole", path)
        data = self.budget.get(key)
        if data is not None:
            return data
        ceiling = self.budget.fallback
        parent, _, name = path.rpartition("/")
        listing = self.budget.get(self.key("directory", parent))
        if listing and (getattr(listing.index.get(name), "size", None) or 0) > ceiling:
            self.budget.fail("Volume whole-file fallback exceeds byte limit")
        try:
            data = await v.read(p, max_bytes=ceiling)
        except ValueError:
            self.budget.fail("Volume whole-file fallback failed or exceeded byte limit")
        if len(data) > ceiling:
            self.budget.fail("Volume whole-file fallback exceeds byte limit")
        if not v.capabilities.writable:
            self.budget.put(key, data, len(data) + len(path.encode()) + 128)
        return data


class _Listing:
    def __init__(self, vfs, path, budget, batch=None):
        self.cost = 256 + len(path.encode())
        self.entries = []
        self.index = {}
        self.done = False

        def charge(child):
            budget.entries -= 1
            if budget.entries < 0:
                budget.fail("Volume entry limit exceeded")
            self.cost += (
                192 + len(child.name.encode()) + len((child.version or "").encode())
            )
            if self.cost > budget.directory_bytes:
                budget.fail("Volume directory exceeds in-flight byte limit")

        self.cursor = vfs._entries(path, charge, batch)
        self.loop = asyncio.get_running_loop()

    def dispose(self):
        # Another execution can evict us from a different worker thread.
        if not self.loop.is_closed():
            self.loop.call_soon_threadsafe(self._close)

    def _close(self):
        self.loop.create_task(self.cursor.aclose())
