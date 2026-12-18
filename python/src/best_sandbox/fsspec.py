from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from typing import TYPE_CHECKING

from .views import _Stream
from .volumes import VOLUME_MAX_BYTES, VolumeEntry, VolumeFileStat, validate_volume_path

if TYPE_CHECKING:
    from fsspec import AbstractFileSystem


class FsspecVolume(_Stream):
    """Read a trusted fsspec filesystem through a fixed, nonempty POSIX prefix."""

    def __init__(self, filesystem: AbstractFileSystem, root: str):
        try:
            from fsspec import AbstractFileSystem
        except ImportError:
            raise ImportError("Install with uv add 'best-sandbox[fsspec]'") from None
        if not isinstance(filesystem, AbstractFileSystem) or getattr(
            filesystem, "asynchronous", False
        ):
            raise TypeError(
                "Expected an fsspec filesystem with its synchronous interface enabled"
            )
        if getattr(filesystem, "local_file", False):
            raise ValueError("Use DirectoryVolume for local files")
        if not isinstance(root, str) or ":" in root or root.startswith("//"):
            raise ValueError("Use a trusted POSIX prefix without a protocol")
        self._fs = filesystem
        self._root = root.rstrip("/")
        validate_volume_path(self._root.removeprefix("/"))

    def _key(self, path):
        return self._root + "/" + validate_volume_path(path) if path else self._root

    async def _call(self, fn, key, **kwargs):
        try:
            return await asyncio.to_thread(fn, key, **kwargs)
        except FileNotFoundError:
            raise FileNotFoundError("File unavailable") from None
        except Exception:  # noqa: BLE001 - provider errors may contain secrets
            raise OSError("fsspec operation failed") from None

    @staticmethod
    def _entry(info):
        if info.get("islink") or info.get("type") not in ("directory", "file"):
            raise ValueError("Unsupported fsspec entry")
        if info["type"] == "directory":
            return VolumeFileStat(is_dir=True)
        size = info.get("size")
        if type(size) is not int or not 0 <= size <= 2**53 - 1:
            raise ValueError("Missing or invalid file size")
        return VolumeFileStat(size=size)

    async def iterdir(self, path: str) -> AsyncIterator[VolumeEntry]:
        parent = self._key(path)
        prefix = parent.removeprefix("/") + "/"
        for info in await self._call(self._fs.ls, parent, detail=True):
            name = info["name"].removeprefix("/").removesuffix("/")
            if not name.startswith(prefix):
                raise ValueError("Entry outside the selected prefix")
            item = self._entry(info)
            yield VolumeEntry(
                name[len(prefix) :], "directory" if item.is_dir else "file", item.size
            )

    async def stat(self, path: str) -> VolumeFileStat:
        return self._entry(await self._call(self._fs.info, self._key(path)))

    async def _read(self, path, offset, length, whole):
        if (
            type(offset) is not int
            or offset < 0
            or type(length) is not int
            or not 0 <= length <= VOLUME_MAX_BYTES
        ):
            raise ValueError("Invalid read range")
        size = (await self.stat(path)).size
        if size is None:
            raise IsADirectoryError(path)
        if whole and size > length:
            raise ValueError("File exceeds limit")
        end = min(size, offset + length)
        if end <= offset:
            return b""
        data = await self._call(
            self._fs.cat_file, self._key(path), start=offset, end=end
        )
        if not isinstance(data, bytes) or len(data) != end - offset:
            raise ValueError("Invalid fsspec response length")
        return data

    async def read(self, path: str, *, max_bytes: int = VOLUME_MAX_BYTES) -> bytes:
        return await self._read(path, 0, max_bytes, True)

    async def read_range(self, path: str, offset: int, length: int) -> bytes:
        return await self._read(path, offset, length, False)
