"""Volume contracts from BestVFS and the local directory transport selection."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from best_vfs import (
    DirectoryVolume as VfsDirectoryVolume,
    Volume,
    VolumeEntry,
    VolumeFileStat,
    VolumeCapabilities,
    VolumeMounts,
    MemoryVolume,
    HttpVolume,
    VOLUME_MAX_BYTES,
    sha256_digest,
    validate_volume_path,
)
from best_vfs.volumes import _NoRedirect, _windows_component


class DirectoryVolume(VfsDirectoryVolume):
    """Choose a staged copy or an explicit direct mount for a local directory."""

    def __init__(
        self,
        root: str | Path,
        *,
        capabilities: VolumeCapabilities = VolumeCapabilities(),
        mode: Literal["sync", "bind"] = "sync",
    ):
        if mode not in ("sync", "bind"):
            raise ValueError("Unknown directory mode")
        super().__init__(root, capabilities=capabilities)
        self.mode = mode

    @property
    def composable(self):
        return self.mode != "bind"
