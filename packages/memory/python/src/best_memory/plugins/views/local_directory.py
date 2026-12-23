"""将外部配置的真实目录投影到通用文件视图。"""

from collections.abc import Mapping
from contextlib import contextmanager
from pathlib import Path, PurePosixPath
import os
import stat

from ...models import ReadScope, SpaceRef
from .contracts import DirectoryEntry, DirectoryProvider, DirectoryRef, FileRef


class LocalDirectoryProvider(DirectoryProvider):
    """将宿主指定的空间根目录映射为只读目录，限制文件大小并拒绝跟随符号链接。"""

    provider_id = "local-directory"

    def __init__(self, roots: Mapping[SpaceRef, Path], *, max_bytes: int = 1024 * 1024):
        self.roots = {scope: path.resolve(strict=True) for scope, path in roots.items()}
        if max_bytes <= 0 or any(not root.is_dir() for root in self.roots.values()):
            raise ValueError("Invalid local directory configuration")
        if not hasattr(os, "O_NOFOLLOW"):
            raise RuntimeError("Local directory provider requires no-follow directory handles")
        self.max_bytes = max_bytes

    def _parts(self, space: SpaceRef, locator: str, access: ReadScope) -> tuple[str, ...]:
        if space not in access.read_spaces or space not in self.roots:
            raise PermissionError("Directory is not accessible")
        relative = PurePosixPath(locator)
        if relative.is_absolute() or ".." in relative.parts or "\\" in locator:
            raise ValueError("Invalid relative directory locator")
        return relative.parts

    @contextmanager
    def _directory_handle(self, space: SpaceRef, parts: tuple[str, ...]):
        flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        fd = os.open(self.roots[space], flags)
        try:
            for part in parts:
                child = os.open(part, flags, dir_fd=fd)
                os.close(fd)
                fd = child
            yield fd
        finally:
            os.close(fd)

    async def list_entries(self, directory: DirectoryRef, access: ReadScope):
        if directory.provider_id != self.provider_id:
            raise ValueError("Unexpected directory provider")
        parts = self._parts(directory.space, directory.locator, access)
        result = []
        with self._directory_handle(directory.space, parts) as fd:
            with os.scandir(fd) as children:
                for child in children:
                    locator = PurePosixPath(*parts, child.name).as_posix()
                    target: DirectoryRef | FileRef
                    if child.is_dir(follow_symlinks=False):
                        target = DirectoryRef(self.provider_id, directory.space, locator)
                    elif child.is_file(follow_symlinks=False):
                        target = FileRef(self.provider_id, directory.space, locator)
                    else:
                        continue
                    result.append(DirectoryEntry(child.name, target))
        return tuple(sorted(result, key=lambda entry: entry.name))

    async def read_file(self, file: FileRef, access: ReadScope) -> str:
        if file.provider_id != self.provider_id:
            raise ValueError("Unexpected file provider")
        parts = self._parts(file.space, file.locator, access)
        if not parts:
            raise IsADirectoryError("Empty file locator")
        with self._directory_handle(file.space, parts[:-1]) as directory:
            fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
            with os.fdopen(fd, "rb") as stream:
                if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                    raise ValueError("Directory provider exposes regular files only")
                data = stream.read(self.max_bytes + 1)
        if len(data) > self.max_bytes:
            raise ValueError("File exceeds configured read limit")
        return data.decode("utf-8")
