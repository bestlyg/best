"""Only the trusted host receives these callbacks. All paths are relative."""

from __future__ import annotations

import asyncio
import os
import re
import stat
import tempfile
import urllib.error
import urllib.parse
from abc import ABC, abstractmethod
from bisect import bisect_left
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from copy import copy
from dataclasses import dataclass
from hashlib import sha256
from itertools import islice
from pathlib import Path, PurePosixPath
from typing import Literal, TypeAlias

from ._budget import Budget

VOLUME_MAX_BYTES = 64 * 1024 * 1024


def validate_volume_path(path: str) -> str:
    """Validate a nonempty, relative POSIX path within a volume."""
    if (
        not isinstance(path, str)
        or any(x in ("", ".", "..") for x in path.split("/"))
        or re.search(r"[\x00-\x1f\\]", path)
    ):
        raise ValueError("Expected a relative POSIX path")
    return path


def sha256_digest(data: bytes) -> str:
    """Return a lowercase SHA-256 hex digest of the supplied bytes."""
    return sha256(data).hexdigest()


@dataclass(frozen=True)
class VolumeCapabilities:
    """Operations the volume permits before path restrictions. The default permits only reading and listing."""

    read: bool = True
    listdir: bool = True
    write: bool = False
    create: bool = False
    delete: bool = False
    rename: bool = False
    mkdir: bool = False
    rmdir: bool = False

    def __post_init__(self):
        if not all(type(v) is bool for v in vars(self).values()):
            raise TypeError("Expected boolean capabilities")

    @classmethod
    def read_write(cls):
        return cls(True, True, True, True, True, True, True, True)

    @classmethod
    def read_only(cls):
        return cls()

    @property
    def writable(self):
        return any(
            (self.write, self.create, self.delete, self.rename, self.mkdir, self.rmdir)
        )


@dataclass(frozen=True)
class VolumeFileStat:
    """Optional byte size and version token used for range reads and conditional updates."""

    is_dir: bool = False
    size: int | None = None
    version: str | None = None


@dataclass(frozen=True)
class VolumeEntry:
    """One immediate child. A missing byte size means unknown, never zero."""

    name: str
    type: Literal["file", "directory"]
    size: int | None = None
    version: str | None = None

    def __post_init__(self):
        if (
            "/" in validate_volume_path(self.name)
            or self.type not in ("file", "directory")
            or (
                self.size is not None
                and (
                    self.type != "file"
                    or type(self.size) is not int
                    or not 0 <= self.size <= 2**53 - 1
                )
            )
            or (self.version is not None and not isinstance(self.version, str))
        ):
            raise ValueError("Invalid directory entry")


class Volume(ABC):
    """Host-side file provider. Paths are relative. List the root with an empty string."""

    capabilities = VolumeCapabilities()
    composable = True

    @property
    def sync_only(self) -> bool:
        """True if a consumer must stage this volume for execution."""
        return False

    @property
    def range_mode(self) -> Literal["whole", "range", "adaptive"]:
        """Use bounded fallback, native ranges, or ranges with possible full responses."""
        return "whole" if type(self).read_range is Volume.read_range else "range"

    def execution_view(self) -> Volume:
        """Return the read provider shared by this source's live callbacks in one execution."""
        return self

    async def list_tree(
        self, path: str, max_entries: int, max_bytes: int
    ) -> Mapping[str, list[VolumeEntry]] | None:
        """Return complete listings for the requested directory ('') and optional immediate subdirectories. Decline oversized batches with None."""
        return None

    async def metadata_sizes(self, paths: list[str]) -> list[int | None] | None:
        """Return aligned byte sizes for authorized relative files, or None for individual lookup."""
        return None

    _pinned = False

    def _view(self, budget):
        return self

    @abstractmethod
    async def listdir(self, path: str) -> list[VolumeEntry]: ...

    async def iterdir(self, path: str) -> AsyncIterator[VolumeEntry]:
        """Stream children to the VFS. Paged providers can override this method."""
        for entry in await self.listdir(path):
            yield entry

    @abstractmethod
    async def read(self, path: str, *, max_bytes: int = VOLUME_MAX_BYTES) -> bytes: ...

    def search_candidates(self, path: str, glob: str, pattern: str | None, limit: int):
        """Optionally return an async iterable of paths relative to the search directory."""
        return

    async def _metadata_size(self, path: str) -> int | None:
        # Never run the default stat (a full read) on every directory entry.
        if type(self).stat is not Volume.stat:
            return (await self.stat(path)).size
        return None

    async def stat(self, path: str) -> VolumeFileStat:
        data = await self.read(path, max_bytes=VOLUME_MAX_BYTES)
        return VolumeFileStat(size=len(data), version=sha256_digest(data))

    async def read_range(self, path: str, offset: int, length: int) -> bytes:
        return (await self.read(path, max_bytes=VOLUME_MAX_BYTES))[
            offset : offset + length
        ]

    async def commit(self, path: str, content: bytes, *, version: str | None) -> str:
        """Compare the supplied version before replacing data. A missing version requests creation only."""
        raise PermissionError(path)

    async def unlink(self, path: str):
        raise PermissionError(path)

    async def rename(self, source: str, target: str):
        raise PermissionError(source)

    async def mkdir(self, path: str):
        raise PermissionError(path)

    async def rmdir(self, path: str):
        raise PermissionError(path)


class MemoryVolume(Volume):
    """An in-memory file tree with content-based versions. Share an instance only within one trust domain."""

    @property
    def sync_only(self) -> bool:
        """True if a consumer must stage this volume for execution."""
        return self.capabilities.writable

    def __init__(
        self,
        files: Mapping[str, str | bytes] | None = None,
        *,
        capabilities: VolumeCapabilities = VolumeCapabilities(),
    ):
        self.capabilities = capabilities
        # Group the original contents by parent so a walk never rescans siblings'
        # entire subtrees. None represents a directory, b"" is an empty file.
        self._dirs: dict[str, dict[str, bytes | None]] = {"": {}}
        for path, data in (files or {}).items():
            parent, _, name = validate_volume_path(path).rpartition("/")
            current = parent
            while current and current not in self._dirs:
                self._dirs[current] = {}
                current = current.rpartition("/")[0]
            self._dirs[parent][name] = (
                data.encode() if isinstance(data, str) else bytes(data)
            )
        for path in self._dirs:
            if path:
                parent, _, name = path.rpartition("/")
                if name in self._dirs[parent]:
                    raise ValueError("File conflicts with directory")
                self._dirs[parent][name] = None

    def _parent(self, path):
        parent, _, name = validate_volume_path(path).rpartition("/")
        if parent not in self._dirs:
            raise FileNotFoundError(parent)
        return self._dirs[parent], name

    async def stat(self, path: str) -> VolumeFileStat:
        if path in self._dirs:
            return VolumeFileStat(is_dir=True)
        data = self._data(path)
        return VolumeFileStat(size=len(data), version=sha256_digest(data))

    async def _metadata_size(self, path):
        return len(self._data(path))

    async def _children(self, path):
        if path not in self._dirs:
            raise FileNotFoundError(path)
        for name, data in self._dirs[path].items():
            yield (
                VolumeEntry(name, "directory")
                if data is None
                else VolumeEntry(name, "file", len(data))
            )

    async def listdir(self, path: str) -> list[VolumeEntry]:
        return sorted(
            [entry async for entry in self._children(path)], key=lambda e: e.name
        )

    def _data(self, path):
        parent, name = self._parent(path)
        data = parent.get(name)
        if data is None:
            raise FileNotFoundError(path)
        return data

    async def read(self, path, *, max_bytes=VOLUME_MAX_BYTES):
        data = self._data(path)
        if len(data) > max_bytes:
            raise ValueError("File exceeds limit")
        return data

    async def read_range(self, path: str, offset: int, length: int) -> bytes:
        if type(self).read is not MemoryVolume.read:
            return await super().read_range(path, offset, length)
        return self._data(path)[offset : offset + length]

    @property
    def range_mode(self) -> Literal["whole", "range", "adaptive"]:
        if (
            type(self).read is not MemoryVolume.read
            and type(self).read_range is MemoryVolume.read_range
        ):
            return "whole"
        return "range"

    async def commit(self, path, content, *, version):
        if not (
            self.capabilities.create if version is None else self.capabilities.write
        ):
            raise PermissionError(path)
        parent, name = self._parent(path)
        if path in self._dirs:
            raise IsADirectoryError(path)
        if (sha256_digest(parent[name]) if name in parent else None) != version:
            raise FileExistsError("Version conflict")
        parent[name] = bytes(content)
        return sha256_digest(content)

    async def unlink_if_version(self, path, version):
        """Compare and remove a file in one in-process operation."""
        if not self.capabilities.delete:
            raise PermissionError(path)
        parent, name = self._parent(path)
        data = parent.get(name)
        if data is None or sha256_digest(data) != version:
            raise FileExistsError("Version conflict")
        del parent[name]

    async def unlink(self, path):
        if not self.capabilities.delete:
            raise PermissionError(path)
        parent, name = self._parent(path)
        if parent.get(name) is None:
            raise FileNotFoundError(path)
        del parent[name]

    async def rename(self, source, target):
        if not self.capabilities.rename:
            raise PermissionError(source)
        src, old = self._parent(source)
        dst, new = self._parent(target)
        data = self._data(source)
        if new in dst:
            raise FileExistsError(target)
        dst[new] = data
        del src[old]

    async def mkdir(self, path):
        if not self.capabilities.mkdir:
            raise PermissionError(path)
        parent, name = self._parent(path)
        if name in parent:
            raise FileExistsError(path)
        self._dirs[path] = {}
        parent[name] = None

    async def rmdir(self, path):
        if not self.capabilities.rmdir:
            raise PermissionError(path)
        parent, name = self._parent(path)
        if path not in self._dirs:
            raise FileNotFoundError(path)
        if self._dirs[path]:
            raise OSError("Directory not empty")
        del self._dirs[path]
        del parent[name]


def _windows_component(part: str) -> None:
    stem = part.partition(".")[0].rstrip().upper()
    if (
        re.search(r'[<>:"|?*]', part)
        or part.endswith((".", " "))
        or re.fullmatch(r"CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|(?:COM|LPT)[0-9¹²³]", stem)
    ):
        raise PermissionError("Invalid Windows path component")


class DirectoryVolume(Volume):
    """Project a private host directory. Other processes must not replace its entries while in use."""

    @property
    def sync_only(self) -> bool:
        """True if a consumer must stage this volume for execution."""
        return True

    def __init__(
        self,
        root: str | Path,
        *,
        capabilities: VolumeCapabilities = VolumeCapabilities(),
    ):
        self.root = Path(root).resolve(strict=True)
        if not self.root.is_dir() or self.root.parent == self.root:
            raise ValueError("Expected a non-root directory")
        self.capabilities = capabilities
        self._lock = asyncio.Lock()

    def _path(self, name):
        if self.root.resolve(strict=True) != self.root:
            raise PermissionError("Expected canonical directory")
        p = self.root
        for part in validate_volume_path(name).split("/"):
            if os.name == "nt":
                _windows_component(part)
            p = p / part
            if os.name == "nt":
                try:
                    attrs = p.lstat().st_file_attributes
                except FileNotFoundError:
                    continue
                if (
                    attrs & stat.FILE_ATTRIBUTE_REPARSE_POINT
                    or p.resolve(strict=True).name != part
                ):
                    raise PermissionError("Unsupported Windows alias")
            if p.is_symlink():
                raise PermissionError("Symlinks are not supported")
        return p

    async def listdir(self, path: str) -> list[VolumeEntry]:
        return sorted([e async for e in self.iterdir(path)], key=lambda e: e.name)

    async def iterdir(self, path: str) -> AsyncIterator[VolumeEntry]:
        def children():
            if self.root.resolve(strict=True) != self.root:
                raise PermissionError("Expected canonical directory")
            with os.scandir(self._path(path) if path else self.root) as directory:
                for item in directory:
                    info = item.stat(follow_symlinks=False)
                    if stat.S_ISDIR(info.st_mode):
                        yield VolumeEntry(item.name, "directory")
                    elif stat.S_ISREG(info.st_mode):
                        yield VolumeEntry(item.name, "file", info.st_size)
                    else:
                        raise PermissionError("Unsupported filesystem entry")

        cursor = children()

        def finish(job):
            if not job.cancelled():
                job.exception()
            cursor.close()

        job = None
        try:
            while True:
                job = asyncio.create_task(asyncio.to_thread(list, islice(cursor, 64)))
                batch = await asyncio.shield(job)
                for item in batch:
                    yield item
                if len(batch) < 64:
                    break
        finally:
            if job is not None and not job.done():
                # A cancelled caller must not close scandir during a threaded next().
                job.add_done_callback(finish)
            else:
                cursor.close()

    async def stat(self, path: str, *, include_version: bool = True) -> VolumeFileStat:
        def inspect():
            info = self._path(path).stat()
            if stat.S_ISDIR(info.st_mode):
                return VolumeFileStat(is_dir=True)
            if not stat.S_ISREG(info.st_mode):
                raise PermissionError("Expected a regular file")
            return VolumeFileStat(size=info.st_size)

        info = await asyncio.to_thread(inspect)
        if (
            not include_version
            or info.is_dir
            or not self.capabilities.write
            or info.size > VOLUME_MAX_BYTES
        ):
            return info
        return await super().stat(path)

    def _read(self, path, limit, offset=None):
        p = self._path(path)
        if not stat.S_ISREG(p.stat().st_mode):
            raise PermissionError("Expected file")
        with open(
            p,
            "rb",
            opener=lambda path, flags: os.open(
                path, flags | getattr(os, "O_NOFOLLOW", 0)
            ),
        ) as f:
            if offset is not None:
                f.seek(offset)
                return f.read(limit)
            data = f.read(limit + 1)
        if len(data) > limit:
            raise ValueError("File exceeds limit")
        return data

    async def read(self, path, *, max_bytes=VOLUME_MAX_BYTES):
        return await asyncio.to_thread(self._read, path, max_bytes)

    @property
    def range_mode(self) -> Literal["whole", "range", "adaptive"]:
        if (
            type(self).read is not DirectoryVolume.read
            and type(self).read_range is DirectoryVolume.read_range
        ):
            return "whole"
        return "range"

    async def read_range(self, path: str, offset: int, length: int) -> bytes:
        if (
            type(offset) is not int
            or offset < 0
            or type(length) is not int
            or not 0 <= length <= VOLUME_MAX_BYTES
        ):
            raise ValueError("Invalid byte range")
        if type(self).read is not DirectoryVolume.read:
            return await super().read_range(path, offset, length)
        return await asyncio.to_thread(self._read, path, length, offset)

    async def commit(self, path, content, *, version):
        if not (
            self.capabilities.create if version is None else self.capabilities.write
        ):
            raise PermissionError(path)

        def store():
            p = self._path(path)
            with tempfile.NamedTemporaryFile(dir=p.parent, delete=False) as tmp:
                tmp.write(content)
            try:
                if version is None:
                    os.link(tmp.name, p)
                else:
                    if sha256_digest(self._read(path, VOLUME_MAX_BYTES)) != version:
                        raise FileExistsError("Version conflict")
                    os.replace(tmp.name, p)
            finally:
                Path(tmp.name).unlink(missing_ok=True)
            return sha256_digest(content)

        async with self._lock:
            return await asyncio.to_thread(store)

    async def unlink(self, path):
        if not self.capabilities.delete:
            raise PermissionError(path)
        await asyncio.to_thread(self._path(path).unlink)

    async def mkdir(self, path):
        if not self.capabilities.mkdir:
            raise PermissionError(path)
        await asyncio.to_thread(self._path(path).mkdir)

    async def rmdir(self, path):
        if not self.capabilities.rmdir:
            raise PermissionError(path)
        await asyncio.to_thread(self._path(path).rmdir)

    async def rename(self, source, target):
        if not self.capabilities.rename:
            raise PermissionError(source)
        a, b = self._path(source), self._path(target)
        await asyncio.to_thread(os.link, a, b)
        await asyncio.to_thread(a.unlink)


class _Connections:
    """One cookie-free connection pool per volume."""

    def __init__(self):
        self.transport = None
        self.active = 0
        self.timer = None

    def _expire(self):
        transport, self.transport = self.transport, None
        self.timer = None
        asyncio.create_task(transport.aclose())

    async def close(self):
        if self.active:
            raise RuntimeError("HTTP reads still active")
        if self.timer:
            self.timer.cancel()
            self.timer = None
        if self.transport:
            if self.loop.is_closed():
                self.transport = None
                return
            if self.loop is not asyncio.get_running_loop():
                raise RuntimeError("Close the HTTP volume on its owning event loop")
            transport, self.transport = self.transport, None
            await transport.aclose()

    @asynccontextmanager
    async def request(self, req):
        import httpx

        loop = asyncio.get_running_loop()
        if self.transport is not None and self.loop is not loop:
            if self.active or not self.loop.is_closed():
                raise RuntimeError("Close the HTTP volume before switching event loops")
            self.transport = None
        self.loop = loop
        if self.timer:
            self.timer.cancel()
            self.timer = None
        if self.transport is None:
            self.transport = httpx.AsyncHTTPTransport(
                limits=httpx.Limits(max_keepalive_connections=8, keepalive_expiry=5)
            )
        self.active += 1
        try:
            async with asyncio.timeout(5 if req.method == "HEAD" else 20):
                response = await self.transport.handle_async_request(req)
                try:
                    # HTTPX returns a connection to the pool after EndOfMessage.
                    if req.method == "HEAD":
                        async for _ in response.aiter_raw():
                            raise ValueError("Unexpected response body")
                    if (
                        response.headers.get("Content-Encoding", "identity").lower()
                        != "identity"
                    ):
                        raise ValueError("Encoded response")
                    if response.status_code >= 300:
                        raise urllib.error.HTTPError(
                            "", response.status_code, "HTTP request failed", {}, None
                        )
                    yield response
                finally:
                    await response.aclose()
        except httpx.HTTPError:
            raise OSError("HTTP request failed") from None
        finally:
            self.active -= 1
            if self.active == 0:
                self.timer = asyncio.get_running_loop().call_later(5, self._expire)


async def _body(response, limit):
    data = bytearray()
    async for chunk in response.aiter_raw():
        if len(data) + len(chunk) > limit:
            raise ValueError("File exceeds limit")
        data.extend(chunk)
    if int(response.headers.get("Content-Length", len(data))) != len(data):
        raise ValueError("Invalid file size")
    return bytes(data)


class HttpVolume(Volume):
    """Read authorized HTTP resources via HEAD and bounded, versioned Range requests."""

    def __init__(
        self, files: Mapping[str, str], *, headers: Mapping[str, str] | None = None
    ):
        self._paths = sorted(validate_volume_path(k) for k in files)
        for path in self._paths:
            if any(str(p) in files for p in PurePosixPath(path).parents):
                raise ValueError("File conflicts with directory")
        if any(
            url.scheme not in ("http", "https")
            or not url.hostname
            or url.username
            or url.password
            for url in map(urllib.parse.urlsplit, files.values())
        ):
            raise ValueError("Expected HTTP(S) URL")
        self._connections = _Connections()
        self._urls = dict(files)
        self._headers = {
            k: v
            for k, v in (headers or {}).items()
            if k.lower() not in {"range", "if-match", "if-range", "accept-encoding"}
        }
        self._headers["Accept-Encoding"] = "identity"
        self._budget = Budget()
        self._scope = object()
        self._pinned = False
        self._inflight = {}

    @property
    def range_mode(self) -> Literal["whole", "range", "adaptive"]:
        return "adaptive"

    def _view(self, budget):
        # Share the immutable URL and directory index, never the user data cache.
        view = copy(self)
        view._scope = object()
        view._budget = budget
        view._inflight = {}
        view._pinned = True
        return view

    async def listdir(self, path: str) -> list[VolumeEntry]:
        return sorted([e async for e in self.iterdir(path)], key=lambda e: e.name)

    async def iterdir(self, path: str) -> AsyncIterator[VolumeEntry]:
        prefix = validate_volume_path(path) + "/" if path else ""
        i = bisect_left(self._paths, prefix)
        if path and (i == len(self._paths) or not self._paths[i].startswith(prefix)):
            raise FileNotFoundError(path)
        while i < len(self._paths) and self._paths[i].startswith(prefix):
            child, sep, _ = self._paths[i][len(prefix) :].partition("/")
            yield VolumeEntry(child, "directory" if sep else "file")
            # Skip every descendant of this child. ASCII '0' follows '/'.
            i = bisect_left(self._paths, prefix + child + "0", i + 1) if sep else i + 1

    def _request(self, path, method="GET", headers=None):
        if path not in self._urls:
            raise FileNotFoundError(path)
        try:
            import httpx
        except ModuleNotFoundError as exc:
            if exc.name != "httpx":
                raise
            raise ImportError("Install with uv add 'best-vfs[http]'") from exc

        req = httpx.Request(
            method, self._urls[path], headers={**self._headers, **(headers or {})}
        )
        return self._connections.request(req)

    async def aclose(self) -> None:
        """Release idle HTTP connections after the last read."""
        if not self._pinned:
            self._budget.clear()
        await self._connections.close()

    async def _once(self, key, fn):
        while (
            key not in self._inflight
            and len(self._inflight) >= self._budget.concurrency
        ):
            await asyncio.wait(
                tuple(self._inflight.values()), return_when=asyncio.FIRST_COMPLETED
            )
        if key not in self._inflight:

            async def run():
                if self._pinned:
                    return await fn()
                amount = (
                    0
                    if key[0] == "head" and len(key) == 2
                    else max(self._budget.fallback, self._budget.chunk)
                )
                async with self._budget.io(amount, count=False):
                    return await fn()

            job = asyncio.create_task(run())
            self._inflight[key] = job
            job.add_done_callback(lambda _: self._inflight.pop(key, None))
        job = self._inflight[key]
        try:
            return await asyncio.shield(job)
        except asyncio.CancelledError:
            # A worker thread may still own the live I/O reservation.
            if self._pinned:
                await asyncio.gather(job, return_exceptions=True)
            raise

    async def _head(self, path):
        cached = self._budget.get((self._scope, "head", path))
        if cached is not None:
            return cached

        async def head():
            try:
                async with self._request(path, "HEAD") as r:
                    n = r.headers.get("Content-Length", "")
                    tag = r.headers.get("ETag", "")
                    if r.status_code == 200 and n.isdecimal():
                        return VolumeFileStat(
                            size=int(n),
                            version=tag
                            if tag.startswith('"') and tag.endswith('"')
                            else None,
                        )
            except urllib.error.HTTPError as e:
                if e.code not in (405, 501):
                    raise
            return None

        async def load():
            info = await head()
            if self._pinned and info is not None:
                self._pin(path, info)
            return info

        return await self._once(("head", path), load)

    async def _metadata_size(self, path):
        info = await self._head(path)
        return info.size if info else None

    def _pin(self, path, info):
        cost = 192 + len(path.encode()) + len((info.version or "").encode())
        self._budget.put((self._scope, "head", path), info, cost, pin=True)

    def _remember(self, key, data):
        if self._pinned or key[1]:
            cost = len(data) + 128 + len(key[0].encode()) + len((key[1] or "").encode())
            self._budget.put((self._scope, "block", key), data, cost)

    async def stat(self, path: str) -> VolumeFileStat:
        if path not in self._urls:
            prefix = validate_volume_path(path) + "/"
            i = bisect_left(self._paths, prefix)
            if i < len(self._paths) and self._paths[i].startswith(prefix):
                return VolumeFileStat(is_dir=True)
            raise FileNotFoundError(path)
        info = await self._head(path)
        if info:
            return info
        return VolumeFileStat(size=len(await self._fallback(path)))

    async def _fallback(self, path):
        return await self._once(("full", path), lambda: self._download_full(path))

    async def _download_full(self, path):
        try:
            data = await self.read(path, max_bytes=self._budget.fallback)
        except ValueError:
            if self._pinned:
                self._budget.fail(
                    "HTTP whole-file fallback failed or exceeded byte limit"
                )
            raise
        self._remember((path, None, -1), data)
        if self._pinned:
            self._pin(path, VolumeFileStat(size=len(data)))
        return data

    async def read(self, path, *, max_bytes=VOLUME_MAX_BYTES):
        async with self._request(path) as r:
            if r.status_code != 200:
                raise ValueError("Expected complete response")
            return await _body(r, max_bytes)

    async def _part(self, path, info, start):
        end = min(start + self._budget.chunk, info.size)
        key = (path, info.version, start)
        full = (path, info.version, -1)
        for k in (full, key):
            data = self._budget.get((self._scope, "block", k))
            if data is not None:
                return k == full, data

        async def fetch():
            headers = {"Range": f"bytes={start}-{end - 1}"}
            if info.version:
                headers["If-Match"] = info.version
            async with self._request(path, headers=headers) as r:
                if info.version and r.headers.get("ETag") != info.version:
                    raise ValueError("HTTP version changed")
                whole = r.status_code == 200
                if whole:
                    if info.size > self._budget.fallback:
                        if not self._pinned:
                            raise ValueError("Large HTTP files require Range support")
                        self._budget.fail("Large HTTP files require Range support")
                elif (
                    r.status_code != 206
                    or r.headers.get("Content-Range")
                    != f"bytes {start}-{end - 1}/{info.size}"
                ):
                    raise ValueError("Invalid Content-Range")
                expected = info.size if whole else end - start
                data = await _body(r, expected)
                if len(data) != expected:
                    raise ValueError("Incomplete HTTP body")
                return whole, data

        async def load():
            whole, data = await fetch()
            self._remember(full if whole else key, data)
            return whole, data

        return await self._once(key, load)

    async def read_range(self, path: str, offset: int, length: int) -> bytes:
        if (
            type(offset) is not int
            or type(length) is not int
            or offset < 0
            or not 0 <= length <= VOLUME_MAX_BYTES
        ):
            raise ValueError("Invalid range")
        if not length:
            return b""
        info = await self._head(path)
        if info is None:
            return (await self._fallback(path))[offset : offset + length]
        end = min(info.size, offset + length)
        result = bytearray()
        while offset < end:
            start = offset // self._budget.chunk * self._budget.chunk
            whole, part = await self._part(path, info, start)
            if whole:
                result.extend(part[offset:end])
                break
            result.extend(part[offset - start : end - start])
            offset = start + len(part)
        return bytes(result)


VolumeMounts: TypeAlias = Mapping[str, Volume]
