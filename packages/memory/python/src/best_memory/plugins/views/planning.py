"""从宿主请求构建挂载计划，并收窄到当前可读空间。"""

from abc import ABC, abstractmethod
from collections import defaultdict
from collections.abc import Mapping

from ...models import ReadScope, SpaceRef
from .contracts import DirectoryProvider, DirectoryRef, Mount, ViewPlan, _path


class ViewStrategy(ABC):
    """解释宿主的视图请求并生成挂载计划，业务空间含义由实现定义。"""

    @abstractmethod
    async def resolve(self, request: object, access: ReadScope) -> ViewPlan:
        """按请求与可读范围生成虚拟路径到来源目录的挂载计划。"""


class StaticViewStrategy(ViewStrategy):
    """每次返回预设挂载计划，适合目录布局固定的宿主。"""

    def __init__(self, plan: ViewPlan) -> None:
        self.plan = plan

    async def resolve(self, request, access):
        return self.plan


def mount_roots(
    plan: ViewPlan, spaces: set[SpaceRef] | frozenset[SpaceRef],
    providers: Mapping[str, DirectoryProvider],
) -> dict[str, list[DirectoryRef]]:
    """按虚拟路径聚合同组的去重来源，只保留本次可读且能解析的目录。"""
    grouped: dict[str, list[DirectoryRef]] = defaultdict(list)
    for mount in plan.mounts:
        for source in mount.sources:
            if source.space in spaces and source.provider_id in providers:
                roots = grouped[_path(mount.path)]
                if source not in roots:
                    roots.append(source)
    return grouped


def directory_routes(plan: ViewPlan, task: str | None) -> tuple[str, dict[str, Mount]]:
    """业务任务只能选择宿主声明的检索入口。命中不可见路径时也不扩大到根目录。"""
    routes = {}
    tasks = {}
    for mount in plan.mounts:
        path = _path(mount.path)
        for key in mount.tasks:
            if not key or tasks.setdefault(key, path) != path:
                raise ValueError("Ambiguous task directory")
        if mount.recall is not None or mount.write_space is not None:
            if path in routes:
                raise ValueError("Conflicting directory policies")
            routes[path] = mount
    return tasks.get(task, "/"), routes
