"""Only the trusted host receives these callbacks. All paths are relative."""

from __future__ import annotations

import asyncio
import os
import re
import stat
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from abc import ABC, abstractmethod
from collections import OrderedDict
from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path, PurePosixPath
from typing import TypeAlias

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
    """Operations the volume permits before session restrictions. The default permits only reading and listing."""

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


class Volume(ABC):
    """Host-side file provider. Paths are relative, the root is empty and directory entries end in a slash."""

    capabilities = VolumeCapabilities()

    @abstractmethod
    async def listdir(self, path: str) -> list[str]: ...
    @abstractmethod
    async def read(self, path: str, *, max_bytes: int = VOLUME_MAX_BYTES) -> bytes: ...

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

    def __init__(
        self,
        files: Mapping[str, str | bytes] | None = None,
        *,
        capabilities: VolumeCapabilities = VolumeCapabilities(),
    ):
        self.capabilities = capabilities
        self._files = {
            validate_volume_path(k): v.encode() if isinstance(v, str) else bytes(v)
            for k, v in (files or {}).items()
        }
        self._dirs = {
            str(p)
            for name in self._files
            for p in PurePosixPath(name).parents
            if str(p) != "."
        }
        if self._dirs.intersection(self._files):
            raise ValueError("File conflicts with directory")

    async def listdir(self, path):
        if path and path not in self._dirs:
            raise FileNotFoundError(path)
        prefix = path + "/" if path else ""
        return sorted(
            [
                n[len(prefix) :] + suffix
                for items, suffix in [(self._files, ""), (self._dirs, "/")]
                for n in items
                if n.startswith(prefix) and "/" not in n[len(prefix) :]
            ]
        )

    async def _metadata_size(self, path):
        return len(self._files[path])

    async def read(self, path, *, max_bytes=VOLUME_MAX_BYTES):
        if path not in self._files:
            raise FileNotFoundError(path)
        if len(self._files[path]) > max_bytes:
            raise ValueError("File exceeds limit")
        return self._files[path]

    async def commit(self, path, content, *, version):
        validate_volume_path(path)
        if path in self._dirs:
            raise IsADirectoryError(path)
        if "/" in path and path.rpartition("/")[0] not in self._dirs:
            raise FileNotFoundError(path)
        if (
            sha256_digest(self._files[path]) if path in self._files else None
        ) != version:
            raise FileExistsError("Version conflict")
        self._files[path] = bytes(content)
        return sha256_digest(content)

    async def unlink(self, path):
        del self._files[path]

    async def rename(self, source, target):
        if target in self._files or target in self._dirs:
            raise FileExistsError(target)
        await self.commit(target, self._files[source], version=None)
        del self._files[source]

    async def mkdir(self, path):
        if path in self._dirs or path in self._files:
            raise FileExistsError(path)
        parent = path.rpartition("/")[0]
        if parent and parent not in self._dirs:
            raise FileNotFoundError(parent)
        self._dirs.add(validate_volume_path(path))

    async def rmdir(self, path):
        if await self.listdir(path):
            raise OSError("Directory not empty")
        self._dirs.remove(path)


def _windows_component(part: str) -> None:
    stem = part.partition(".")[0].rstrip().upper()
    if (
        re.search(r'[<>:"|?*]', part)
        or part.endswith((".", " "))
        or re.fullmatch(r"CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|(?:COM|LPT)[0-9¹²³]", stem)
    ):
        raise PermissionError("Invalid Windows path component")


class DirectoryVolume(Volume):
    """Project a private host directory. Other processes must not replace its entries during execution."""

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

    async def listdir(self, path):
        def ls():
            result = []
            for p in (self._path(path) if path else self.root).iterdir():
                if p.is_symlink() or not (p.is_dir() or p.is_file()):
                    raise PermissionError("Unsupported filesystem entry")
                result.append(p.name + ("/" if p.is_dir() else ""))
            return sorted(result)

        return await asyncio.to_thread(ls)

    def _read(self, path, limit):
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
            data = f.read(limit + 1)
        if len(data) > limit:
            raise ValueError("File exceeds limit")
        return data

    async def read(self, path, *, max_bytes=VOLUME_MAX_BYTES):
        return await asyncio.to_thread(self._read, path, max_bytes)

    async def commit(self, path, content, *, version):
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
        await asyncio.to_thread(self._path(path).unlink)

    async def mkdir(self, path):
        await asyncio.to_thread(self._path(path).mkdir)

    async def rmdir(self, path):
        await asyncio.to_thread(self._path(path).rmdir)

    async def rename(self, source, target):
        a, b = self._path(source), self._path(target)
        await asyncio.to_thread(os.link, a, b)
        await asyncio.to_thread(a.unlink)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class HttpVolume(Volume):
    """Read authorized HTTP resources via HEAD and bounded, versioned Range requests."""

    _block = 256 << 10
    _budget = 8 << 20

    def __init__(
        self, files: Mapping[str, str], *, headers: Mapping[str, str] | None = None
    ):
        self._index = MemoryVolume({k: "" for k in files})
        if any(
            urllib.parse.urlsplit(v).scheme not in ("http", "https")
            for v in files.values()
        ):
            raise ValueError("Expected HTTP(S) URL")
        self._urls = dict(files)
        self._headers = {
            k: v
            for k, v in (headers or {}).items()
            if k.lower() not in {"range", "if-match", "if-range", "accept-encoding"}
        }
        self._headers["Accept-Encoding"] = "identity"
        self._pinned = False
        self._stats = {}
        self._blocks = OrderedDict()
        self._bytes = 0
        self._inflight = {}

    def _view(self):
        view = HttpVolume(self._urls, headers=self._headers)
        view._pinned = True
        return view

    async def listdir(self, path):
        return await self._index.listdir(path)

    def _request(self, path, method="GET", headers=None):
        if path not in self._urls:
            raise FileNotFoundError(path)
        req = urllib.request.Request(
            self._urls[path],
            headers={**self._headers, **(headers or {})},
            method=method,
        )
        r = urllib.request.build_opener(_NoRedirect()).open(
            req, timeout=5 if method == "HEAD" else 20
        )
        if r.headers.get("Content-Encoding", "identity").lower() != "identity":
            r.close()
            raise ValueError("Encoded response")
        return r

    async def _once(self, key, fn):
        if key not in self._inflight:
            job = asyncio.create_task(fn())
            self._inflight[key] = job
            job.add_done_callback(lambda _: self._inflight.pop(key, None))
        return await asyncio.shield(self._inflight[key])

    async def _head(self, path):
        if path in self._stats:
            return self._stats[path]

        def head():
            try:
                with self._request(path, "HEAD") as r:
                    n = r.headers.get("Content-Length", "")
                    tag = r.headers.get("ETag", "")
                    if r.status == 200 and n.isdecimal():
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
            info = await asyncio.to_thread(head)
            if self._pinned:
                self._stats[path] = info
            return info

        return await self._once(("head", path), load)

    async def _metadata_size(self, path):
        info = await self._head(path)
        return info.size if info else None

    def _remember(self, key, data):
        if len(data) > self._budget or not self._pinned and not key[1]:
            return
        self._bytes -= len(self._blocks.pop(key, b""))
        while self._bytes + len(data) > self._budget:
            self._bytes -= len(self._blocks.popitem(last=False)[1])
        self._blocks[key] = data
        self._bytes += len(data)

    async def stat(self, path: str) -> VolumeFileStat:
        info = await self._head(path)
        if info:
            return info
        data = await self.read(path)
        self._remember((path, None, -1), data)
        info = VolumeFileStat(size=len(data))
        if self._pinned:
            self._stats[path] = info
        return info

    async def read(self, path, *, max_bytes=VOLUME_MAX_BYTES):
        def fetch():
            with self._request(path) as r:
                if r.status != 200:
                    raise ValueError("Expected complete response")
                data = r.read(max_bytes + 1)
                if len(data) > max_bytes or int(
                    r.headers.get("Content-Length", len(data))
                ) != len(data):
                    raise ValueError("Invalid file size")
                return data

        return await asyncio.to_thread(fetch)

    async def _part(self, path, info, start):
        end = min(start + self._block, info.size)
        key = (path, info.version, start)
        full = (path, info.version, -1)
        for k in (full, key):
            if k in self._blocks:
                self._blocks.move_to_end(k)
                data = self._blocks[k]
                return data[start:end] if k == full else data

        def fetch():
            headers = {"Range": f"bytes={start}-{end - 1}"}
            if info.version:
                headers["If-Match"] = info.version
            with self._request(path, headers=headers) as r:
                if info.version and r.headers.get("ETag") != info.version:
                    raise ValueError("HTTP version changed")
                whole = r.status == 200
                if whole:
                    if info.size > self._budget:
                        raise ValueError("Large HTTP files require Range support")
                elif (
                    r.status != 206
                    or r.headers.get("Content-Range")
                    != f"bytes {start}-{end - 1}/{info.size}"
                ):
                    raise ValueError("Invalid Content-Range")
                expected = info.size if whole else end - start
                data = r.read(expected + 1)
                if len(data) != expected:
                    raise ValueError("Incomplete HTTP body")
                return whole, data

        async def load():
            whole, data = await asyncio.to_thread(fetch)
            self._remember(full if whole else key, data)
            return data[start:end] if whole else data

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
        info = await self.stat(path)
        end = min(info.size, offset + length)
        result = bytearray()
        while offset < end:
            start = offset // self._block * self._block
            part = await self._part(path, info, start)
            result.extend(part[offset - start : end - start])
            offset = start + len(part)
        return bytes(result)


VolumeMounts: TypeAlias = Mapping[str, Volume]
