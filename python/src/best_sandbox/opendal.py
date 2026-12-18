from __future__ import annotations

from collections.abc import AsyncIterator, Mapping
from contextlib import contextmanager

from .volumes import (
    VOLUME_MAX_BYTES,
    Volume,
    VolumeCapabilities,
    VolumeEntry,
    VolumeFileStat,
    sha256_digest,
    validate_volume_path,
)


def _key(path: str):
    validate_volume_path(path)
    if path.strip() != path:
        raise ValueError("Ambiguous OpenDAL path")
    return path


@contextmanager
def _request(path):
    # Keep provider diagnostics and connection settings out of SDK errors.
    from opendal import exceptions

    try:
        yield
    except exceptions.NotFound:
        raise FileNotFoundError(path) from None
    except (exceptions.ConditionNotMatch, exceptions.AlreadyExists):
        raise FileExistsError("Version conflict") from None
    except (
        exceptions.Error,
        exceptions.Unexpected,
        exceptions.PermissionDenied,
        exceptions.Unsupported,
        exceptions.ConfigInvalid,
        exceptions.RateLimited,
        exceptions.IsADirectory,
        exceptions.NotADirectory,
        exceptions.RangeNotSatisfied,
        exceptions.ChecksumMismatch,
        exceptions.Conflict,
        exceptions.IsSameFile,
    ):
        raise OSError("OpenDAL operation failed") from None


class OpenDALVolume(Volume):
    """Optional host-side Apache OpenDAL adapter. The default is read-only."""

    def __init__(
        self,
        scheme: str,
        options: Mapping[str, str] | None = None,
        *,
        capabilities: VolumeCapabilities = Volume.capabilities,
    ):
        try:
            from opendal import AsyncOperator, exceptions
        except ImportError:
            raise ImportError("Install with uv add 'best-sandbox[opendal]'") from None
        settings = dict(options or {})
        if scheme.lower() == "fs" and settings.get("root", "") in ("", "/"):
            raise ValueError("Use a dedicated OpenDAL root")
        try:
            self._operator = AsyncOperator(scheme, **settings)
        except (
            exceptions.ConfigInvalid,
            exceptions.Unsupported,
            exceptions.Unexpected,
            exceptions.Error,
            ValueError,
            TypeError,
        ):
            raise ValueError("Invalid OpenDAL configuration") from None
        caps = self._operator.capability()
        if (
            not caps.stat
            or (capabilities.read and not caps.read)
            or (capabilities.listdir and not caps.list)
            or (
                capabilities.write
                and not (caps.write_with_if_match and caps.read_with_if_match)
            )
            or (capabilities.create and not caps.write_with_if_not_exists)
            or (capabilities.mkdir and not caps.create_dir)
            or capabilities.delete
            or capabilities.rename
            or capabilities.rmdir
        ):
            raise ValueError("Unsupported OpenDAL capabilities")
        self.capabilities = capabilities

    async def listdir(self, path: str) -> list[VolumeEntry]:
        return sorted([e async for e in self.iterdir(path)], key=lambda e: e.name)

    async def iterdir(self, path: str) -> AsyncIterator[VolumeEntry]:
        prefix = _key(path) + "/" if path else ""
        with _request(path):
            async for entry in await self._operator.list(prefix):
                full = entry.path
                if full == prefix or (not prefix and full == "/"):
                    continue
                name = full.removeprefix(prefix)
                if not full.startswith(prefix) or "/" in _key(name.removesuffix("/")):
                    raise ValueError("Invalid directory entry")
                if name.endswith("/"):
                    yield VolumeEntry(name[:-1], "directory")
                else:
                    meta = entry.metadata
                    yield VolumeEntry(name, "file", meta.content_length, meta.etag)

    async def stat(self, path: str) -> VolumeFileStat:
        _key(path)
        with _request(path):
            meta = await self._operator.stat(path)
        if meta.is_dir:
            return VolumeFileStat(is_dir=True)
        if meta.content_length is None:
            raise ValueError("Missing OpenDAL size")
        return VolumeFileStat(size=meta.content_length, version=meta.etag)

    async def _bytes(self, path, offset, length, whole):
        if offset < 0 or not 0 <= length <= VOLUME_MAX_BYTES:
            raise ValueError("Invalid read range")
        meta = await self.stat(path)
        if meta.size is None:
            raise IsADirectoryError(path)
        if whole and meta.size > length:
            raise ValueError("File exceeds limit")
        count = min(length, meta.size - offset)
        if count <= 0:
            return b""
        condition = (
            meta.version if self._operator.capability().read_with_if_match else None
        )
        with _request(path):
            data = await self._operator.read(
                path, offset=offset, size=count, if_match=condition
            )
        if len(data) != count:
            raise ValueError("Invalid OpenDAL read length")
        return data

    async def read(self, path: str, *, max_bytes: int = VOLUME_MAX_BYTES) -> bytes:
        return await self._bytes(path, 0, max_bytes, True)

    async def read_range(self, path: str, offset: int, length: int) -> bytes:
        return await self._bytes(path, offset, length, False)

    async def commit(self, path: str, content: bytes, *, version: str | None) -> str:
        _key(path)
        if len(content) > VOLUME_MAX_BYTES or not (
            self.capabilities.create
            if version is None
            else self.capabilities.write and version
        ):
            raise PermissionError(path)
        condition = (
            {"if_not_exists": True} if version is None else {"if_match": version}
        )
        with _request(path):
            await self._operator.write(path, content, **condition)
        if not self.capabilities.write:
            return sha256_digest(content)
        # The Python binding returns None on write. Verify the new ETag still
        # identifies our bytes before handing it to a caller for another edit.
        current = await self.stat(path)
        if not current.version or current.size != len(content):
            raise FileExistsError("Cannot confirm OpenDAL write")
        with _request(path):
            saved = await self._operator.read(
                path, if_match=current.version, limit=VOLUME_MAX_BYTES
            )
        if saved != content:
            raise FileExistsError("Version conflict")
        return current.version

    async def mkdir(self, path: str) -> None:
        _key(path)
        if not self.capabilities.mkdir:
            raise PermissionError(path)
        with _request(path):
            await self._operator.create_dir(path + "/")
