"""Per-execution authorized metadata, paging and whole-file fallback."""

import json

from ._budget import Budget
from .vfs import VirtualFileSystem
from .volumes import HttpVolume, Volume


class DirectoryCache:
    def __init__(self, vfs: VirtualFileSystem, budget: Budget):
        self.vfs = vfs
        self.budget = budget
        self.generation = 0

    def clear(self):
        self.generation += 1

    def key(self, kind, path):
        return kind, self.generation, self.vfs._generation, path

    async def get(self, path):
        volume, _ = self.vfs._resolve(path, "listdir")
        key = self.key("directory", path)
        cached = self.budget.get(key)
        if cached is not None:
            return cached
        entries = []
        index = {}
        cost = 256 + len(path.encode())

        def charge(child):
            nonlocal cost
            self.budget.entries -= 1
            if self.budget.entries < 0:
                self.budget.fail("Volume entry limit exceeded")
            cost += 192 + len(child.name.encode()) + len((child.version or "").encode())
            if cost > self.budget.directory_bytes:
                self.budget.fail("Volume directory exceeds in-flight byte limit")

        async for child in self.vfs._entries(path, charge):
            entries.append(child)
            index[child.name] = child
        result = entries, index
        ttl = 0.25 if volume.capabilities.writable else None
        self.budget.put(key, result, cost, ttl=ttl)
        return result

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
        if type(v) is not HttpVolume:
            self.budget.put(
                key,
                size,
                128 + len(path.encode()),
                ttl=0.25 if v.capabilities.writable else None,
            )
        return size

    async def page(self, path, offset, details, http):
        entries, _ = await self.get(path)
        if type(offset) is not int or not 0 <= offset <= len(entries):
            raise ValueError("Invalid directory offset")
        page = []
        remaining = min(1 << 20, self.budget.inflight)
        for child in entries[offset : offset + self.budget.page]:
            item = {"name": child.name, "type": child.type}
            size = child.size
            if details and child.type == "file" and size is None:
                volume, p = self.vfs._resolve(f"{path}/{child.name}", "read")
                try:
                    size = await self.size(
                        f"{path}/{child.name}", http or volume, p, listing=True
                    )
                except (OSError, KeyError, ValueError):
                    pass  # Unknown size is distinct from an empty file.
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
        if end < len(entries) and self.budget.get(self.key("directory", path)) is None:
            self.budget.fail("Insufficient cache or TTL for directory pagination")
        return {"entries": page, "next": end if end < len(entries) else None}

    async def whole(self, path, v: Volume, p):
        key = self.key("whole", path)
        data = self.budget.get(key)
        if data is not None:
            return data
        ceiling = self.budget.fallback
        parent, _, name = path.rpartition("/")
        listing = self.budget.get(self.key("directory", parent))
        if listing and (getattr(listing[1].get(name), "size", None) or 0) > ceiling:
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
