"""Optional BestVFS adapter."""

from best_vfs import (
    VOLUME_MAX_BYTES,
    VolumeCapabilities,
    VolumeEntry,
    VolumeFileStat,
)
from best_vfs.extension import StreamVolume

from ._store import BestStore, StoreConflict

__all__ = ["VersionedVolume"]


class VersionedVolume(StreamVolume):
    """只读分支、固定版本、可写工作区或只允许创建文件的专用卷。"""

    def __init__(
        self,
        store: BestStore,
        branch: str = "main",
        *,
        version: str | None = None,
        writable: bool = False,
        create_only: bool = False,
    ):
        if (
            writable
            and create_only
            or version is not None
            and (writable or create_only)
        ):
            raise ValueError("Incompatible volume mode")
        self._storage_paths = tuple(store._db.storage_paths)
        self.store = store
        self.branch = branch
        self.version = version
        self.capabilities = (
            VolumeCapabilities.read_write()
            if writable
            else VolumeCapabilities(create=create_only)
        )

    @property
    def sync_only(self):
        return self.capabilities.writable

    async def _tip(self, action="read"):
        if not getattr(self.capabilities, action):
            raise PermissionError(action)
        return (
            self.version
            if self.version is not None
            else await self.store.head(self.branch)
        )

    async def listdir(self, path: str) -> list[VolumeEntry]:
        return [
            VolumeEntry(**e) for e in await self.store.list(await self._tip(), path)
        ]

    async def stat(self, path: str) -> VolumeFileStat:
        item = await self.store.stat(await self._tip(), path)
        return VolumeFileStat(
            is_dir=item["type"] == "directory",
            size=item["size"],
            version=item["version"],
        )

    async def read(self, path: str, *, max_bytes: int = VOLUME_MAX_BYTES) -> bytes:
        tip = await self._tip()
        size = (await self.store.stat(tip, path))["size"]
        if size is not None and size > max_bytes:
            raise ValueError("File exceeds byte limit")
        return await self.store.read(tip, path)

    async def read_range(self, path: str, offset: int, length: int) -> bytes:
        return await self.store.read(await self._tip(), path, offset, length)

    async def _match(self, tip, path, version):
        try:
            current = (await self.store.stat(tip, path))["version"]
        except FileNotFoundError:
            current = None
        if current != version:
            raise FileExistsError("Version conflict")

    async def commit(self, path: str, content: bytes, *, version: str | None) -> str:
        tip = await self._tip("create" if version is None else "write")
        await self._match(tip, path, version)
        if "/" in path:
            await self.store.stat(tip, path.rpartition("/")[0])
        try:
            new = await self.store.commit(self.branch, tip, {path: bytes(content)})
        except StoreConflict as e:
            raise FileExistsError("Version conflict") from e
        return (await self.store.stat(new, path))["version"]

    async def unlink_if_version(self, path: str, version: str) -> None:
        """校验文件和分支版本后移除。"""
        tip = await self._tip("delete")
        await self._match(tip, path, version)
        await self.store.commit(self.branch, tip, {path: None})

    async def unlink(self, path: str) -> None:
        await self.store.commit(self.branch, await self._tip("delete"), {path: None})

    async def mkdir(self, path: str) -> None:
        await self.store.mkdir(self.branch, await self._tip("mkdir"), path)

    async def rmdir(self, path: str) -> None:
        await self.store.rmdir(self.branch, await self._tip("rmdir"), path)

    async def rename(self, source: str, target: str) -> None:
        await self.store.rename(self.branch, await self._tip("rename"), source, target)
