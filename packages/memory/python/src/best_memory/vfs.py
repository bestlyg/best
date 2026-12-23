"""Read-only view of authorized memory in BestVFS."""

from best_vfs import VOLUME_MAX_BYTES, Volume, VolumeEntry, validate_volume_path

from .plugins.views.view import MemoryView
from .storage.files import VolumeMemoryFileStore

__all__ = ["MemoryViewVolume", "VolumeMemoryFileStore"]


class MemoryViewVolume(Volume):
    """Read-only projection of a single authorized view. Never reuse across requests."""

    def __init__(self, view: MemoryView):
        self._view = view

    async def listdir(self, path: str) -> list[VolumeEntry]:
        entries = await self._view.list("/" + validate_volume_path(path) if path else "/")
        return [
            VolumeEntry(e.name, "file" if e.file or e.synthetic else "directory")
            for e in entries
        ]

    async def read(self, path: str, *, max_bytes: int = VOLUME_MAX_BYTES) -> bytes:
        data = (await self._view.read("/" + validate_volume_path(path))).encode("utf-8")
        if len(data) > max_bytes:
            raise ValueError("File exceeds limit")
        return data
