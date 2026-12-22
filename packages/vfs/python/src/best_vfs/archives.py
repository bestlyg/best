from __future__ import annotations

import asyncio
import os
import re
from collections.abc import AsyncIterator
from pathlib import Path

from ._snapshot import INLINE_LIMIT, read_entry, zip_index
from .views import _Index, _Stream
from .volumes import VOLUME_MAX_BYTES, VolumeEntry, VolumeFileStat


class _Indexed(_Stream):
    async def _index(self) -> _Index:
        raise NotImplementedError

    async def iterdir(self, path: str) -> AsyncIterator[VolumeEntry]:
        for entry in (await self._index()).children(path):
            yield entry

    async def stat(self, path: str) -> VolumeFileStat:
        index = await self._index()
        if path in index.dirs:
            return VolumeFileStat(is_dir=True)
        entry = index.file(path)
        return VolumeFileStat(size=entry.size, version=entry.version)


class ArchiveVolume(_Indexed):
    """Read a validated ZIP in memory without extracting paths on the host."""

    def __init__(self, data: bytes):
        if not isinstance(data, bytes) or len(data) > 2 * INLINE_LIMIT:
            raise ValueError("Expected a bounded ZIP")
        self._data = data
        self._ready = None
        self._lock = asyncio.Lock()

    async def _index(self):
        async with self._lock:
            if self._ready is None:
                z, files = await asyncio.to_thread(zip_index, self._data)
                index = _Index()
                for path, info in files.items():
                    if info is None:
                        index.add(path, True)
                    else:
                        index.add(path, False, info.file_size)
                self._files = files
                self._zip = z
                self._ready = index
                self._data = b""
            return self._ready

    async def read(self, path: str, *, max_bytes: int = VOLUME_MAX_BYTES) -> bytes:
        size = (await self._index()).file(path).size
        if size > max_bytes:
            raise ValueError("File exceeds limit")
        return await self.read_range(path, 0, size)

    async def read_range(self, path: str, offset: int, length: int) -> bytes:
        if (
            type(offset) is not int
            or type(length) is not int
            or offset < 0
            or not 0 <= length <= VOLUME_MAX_BYTES
        ):
            raise ValueError("Invalid range")
        (await self._index()).file(path)
        return await asyncio.to_thread(
            read_entry, self._zip, self._files[path], offset, length
        )


class GitVolume(_Indexed):
    """Read tracked regular files from a trusted local Git commit, never the working tree."""

    def __init__(self, repository: str | Path, commit_id: str):
        self._repository = Path(repository).resolve(strict=True)
        if not self._repository.is_dir() or not re.fullmatch(
            r"[a-f0-9]{40}(?:[a-f0-9]{24})?", commit_id
        ):
            raise ValueError("Expected a local repository and full commit ID")
        self._storage_paths = (self._repository,)
        self._commit = commit_id
        self._ready = None
        self._lock = asyncio.Lock()

    async def _git(self, limit, *args):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(
            GIT_NO_LAZY_FETCH="1",
            GIT_NO_REPLACE_OBJECTS="1",
            GIT_TERMINAL_PROMPT="0",
            GIT_CEILING_DIRECTORIES=str(self._repository.parent),
        )
        proc = await asyncio.create_subprocess_exec(
            "git",
            "-C",
            str(self._repository),
            "-c",
            "protocol.allow=never",
            *args,
            env=env,
            stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        try:
            async with asyncio.timeout(30):
                data = bytearray()
                while chunk := await proc.stdout.read(65536):
                    if len(data) + len(chunk) > limit:
                        raise ValueError("Git output exceeds limit")
                    data.extend(chunk)
                if await proc.wait():
                    raise ValueError("Cannot read local Git object")
                return bytes(data)
        finally:
            if proc.returncode is None:
                try:
                    proc.kill()
                except ProcessLookupError:
                    pass
                await proc.communicate()

    async def _index(self):
        async with self._lock:
            if self._ready is None:
                if (
                    await self._git(128, "cat-file", "-t", self._commit)
                ).strip() != b"commit":
                    raise ValueError("Expected a commit")
                listing = await self._git(
                    4 << 20, "ls-tree", "-rlz", "--full-tree", self._commit
                )
                index = _Index()
                for row in listing.split(b"\0"):
                    if not row:
                        continue
                    header, path = row.split(b"\t", 1)
                    mode, kind, oid, size = header.split()
                    if kind == b"blob" and mode in (b"100644", b"100755"):
                        index.add(path.decode(), False, int(size), oid.decode())
                self._ready = index
            return self._ready

    async def read(self, path: str, *, max_bytes: int = VOLUME_MAX_BYTES) -> bytes:
        info = await self.stat(path)
        if info.size > min(max_bytes, VOLUME_MAX_BYTES):
            raise ValueError("File exceeds limit")
        data = await self._git(info.size, "cat-file", "blob", info.version)
        if len(data) != info.size:
            raise ValueError("Invalid Git blob length")
        return data
