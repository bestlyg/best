"""目录引用、挂载计划以及可替换组件的公共契约。"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass

from ...models import ReadScope, Ref, SpaceRef
from ...ports import RecallStrategy
from ..injection import InjectionRule


def _path(value: str) -> str:
    if (
        not value.startswith("/")
        or "\\" in value
        or any(part in (".", "..") for part in value.split("/"))
    ):
        raise ValueError("Invalid virtual path")
    return "/" + "/".join(part for part in value.split("/") if part)


def _name(value: str) -> str:
    if (
        not value
        or value in (".", "..")
        or "/" in value
        or "\\" in value
        or any(ord(c) < 32 for c in value)
    ):
        raise ValueError("Invalid directory entry name")
    return value


@dataclass(frozen=True, slots=True)
class DirectoryRef:
    """定位某个空间中由指定提供方解释的目录，locator 采用提供方自己的格式。"""

    provider_id: str
    space: SpaceRef
    locator: str = ""


@dataclass(frozen=True, slots=True)
class FileRef:
    """定位提供方的文件，可附带具体记忆或来源版本以走引擎的证据读取流程。"""

    provider_id: str
    space: SpaceRef
    locator: str
    memory_ref: Ref | None = None


@dataclass(frozen=True, slots=True)
class DirectoryEntry:
    """单个目录提供方列出的直接子项，保留原始名称、目标和说明。"""

    name: str
    target: DirectoryRef | FileRef
    description: str = ""


@dataclass(frozen=True, slots=True)
class Mount:
    """将一个或多个来源目录挂载到同一个虚拟绝对路径。"""

    path: str
    sources: tuple[DirectoryRef, ...]
    tasks: tuple[str, ...] = ()
    recall: RecallStrategy | None = None
    write_space: SpaceRef | None = None

    def __post_init__(self):
        _path(self.path)
        if self.write_space is not None and not any(
            source.space == self.write_space and source.provider_id == "sql-memory" for source in self.sources
        ):
            raise ValueError("Write target must be a mounted semantic space")
        if self.recall is not None and self.recall.consumer_ids:
            raise ValueError("Directory recall must use indexes maintained by the engine")


@dataclass(frozen=True, slots=True)
class ViewPlan:
    """描述一次请求的虚拟挂载集合，最终可见目录受读取权限约束。"""

    mounts: tuple[Mount, ...]
    rules: tuple[InjectionRule, ...] = ()


@dataclass(frozen=True, slots=True)
class ViewEntry:
    """合并后的虚拟子项，可代表目录集合、单个文件或动态生成的索引页。"""

    name: str
    directories: tuple[DirectoryRef, ...] = ()
    file: FileRef | None = None
    description: str = ""
    synthetic: bool = False


class DirectoryProvider(ABC):
    """在给定访问权限下列出来源目录，可选择支持回读外部文件。"""

    provider_id: str

    @abstractmethod
    async def list_entries(
        self, directory: DirectoryRef, access: ReadScope
    ) -> Sequence[DirectoryEntry]:
        """返回当前授权目录的直接子项，所有目标须属于同一提供方和空间。"""

    async def read_file(self, file: FileRef, access: ReadScope) -> str:
        """非记忆引用的文件由提供方回读。"""
        raise NotImplementedError("Provider does not expose external files")


class NameConflictStrategy(ABC):
    """为同名文件或占用保留名称的文件生成可区分的别名。"""

    @abstractmethod
    def resolve(self, name: str, file: FileRef, occupied: set[str]) -> str:
        """返回合法且未被 occupied 使用的单个文件名，以区分冲突目标。"""


class DirectoryMergeStrategy(ABC):
    """定义不同来源的直接子项以及挂载路径中的虚拟子目录如何合并。"""

    @abstractmethod
    def merge(
        self,
        entries: Sequence[DirectoryEntry],
        synthetic_dirs: Sequence[str],
        conflicts: NameConflictStrategy,
    ) -> Sequence[ViewEntry]:
        """合并直接子项和虚拟子目录，返回名称唯一且目标来自输入的视图条目。"""


class IndexRenderer(ABC):
    """将当前可见的直接子项渲染为虚拟目录的索引页。"""

    @abstractmethod
    async def render(self, path: str, entries: Sequence[ViewEntry]) -> str:
        """根据当前虚拟路径和可见条目生成目录介绍正文，供读取 index.md 时使用。"""

    async def render_scoped(
        self, path: str, entries: Sequence[ViewEntry], titles: Callable[[int], Awaitable[list[str]]],
    ) -> str:
        """需要入模的渲染器可在本次读取范围内复核来源。"""
        return await self.render(path, entries)
