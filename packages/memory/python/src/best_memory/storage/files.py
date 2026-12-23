"""Bridge immutable bodies and request-scoped memory views to BestVFS."""

import hashlib
import re

from pathlib import Path

from best_vfs import VOLUME_MAX_BYTES, DirectoryVolume, Volume, VolumeCapabilities

from ..ports import MemoryFileStore


class VolumeMemoryFileStore(MemoryFileStore):
    """Store bodies on a dedicated volume with conditional creation and digest checks."""

    def __init__(self, volume: Volume, *, max_bytes: int = VOLUME_MAX_BYTES):
        if not volume.capabilities.create or not volume.capabilities.read:
            raise ValueError("Memory body volume requires read and create")
        if type(max_bytes) is not int or max_bytes < 1:
            raise ValueError("Invalid body limit")
        self.volume = volume
        self.max_bytes = max_bytes

    async def put_immutable(self, content: str) -> tuple[str, str]:
        data = content.encode("utf-8")
        if len(data) > self.max_bytes:
            raise ValueError("Memory body exceeds limit")
        digest = hashlib.sha256(data).hexdigest()
        key = digest + ".md"
        try:
            await self.volume.commit(key, data, version=None)
        except FileExistsError:
            await self.read(key, digest)
        return key, digest

    async def read(self, key: str, digest: str) -> str:
        if not re.fullmatch(r"[a-f0-9]{64}", digest) or key != digest + ".md":
            raise ValueError("Invalid immutable file key")
        data = await self.volume.read(key, max_bytes=self.max_bytes)
        if len(data) > self.max_bytes or hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("Memory body digest mismatch")
        return data.decode("utf-8")


class LocalMemoryFileStore(VolumeMemoryFileStore):
    """在专用目录卷中创建按摘要命名的不可变正文。"""

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        super().__init__(DirectoryVolume(self.root, capabilities=VolumeCapabilities(create=True)))
