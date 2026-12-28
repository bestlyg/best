"""宿主视图示例：外部把项目身份转换成通用空间，核心无业务枚举。"""

from dataclasses import dataclass, replace
import asyncio
from pathlib import Path

from best_memory import (
    AccessContext,
    MemoryRef,
    ReadScope,
    Source,
    SourceRef,
    SpaceRef,
    builtin_registry,
    BestMemory,
    resolve_config,
)
from best_memory.ports import AccessResolver
from best_memory.runtime import EmptyConfig
from best_memory.runtime import PluginBinding, PluginSpec
from best_memory.plugins.views.contracts import DirectoryRef, Mount, ViewPlan
from best_memory.plugins.views.planning import ViewStrategy


@dataclass(frozen=True)
class ProjectSpaces:
    """在宿主侧将一个项目映射到用户项目私有空间和项目共享空间。"""

    private: SpaceRef
    shared: SpaceRef


@dataclass(frozen=True)
class WorkspaceRequest:
    """仅由可信入口构造。授权与各空间映射取自宿主，客户端只能提议项目 ID。"""

    grants: ReadScope
    personal: SpaceRef
    projects: tuple[ProjectSpaces, ...]


class WorkspaceAccess(AccessResolver):
    """项目入口必须明确选择项目。USER、USER_PROJECT、PROJECT 只在这里组合。"""

    async def resolve(self, request: object) -> ReadScope:
        if not isinstance(request, WorkspaceRequest) or not request.projects:
            raise PermissionError("Project context required")
        selected = {request.personal}
        for project in request.projects:
            selected.update((project.private, project.shared))
        return request.grants.narrow(selected)


class WorkspaceStrategy(ViewStrategy):
    """只将本次读取范围内的经历目录融合到 /reports。"""

    async def resolve(self, request: object, access: ReadScope) -> ViewPlan:
        refs = tuple(
            DirectoryRef("sql-memory", space, "episode")
            for space in sorted(access.read_spaces, key=lambda s: s.space_id)
        )
        return ViewPlan((Mount("/reports", refs),))


async def main():
    registry = builtin_registry()
    registry.register(
        PluginSpec("host.workspace", 1, "view", EmptyConfig), lambda cfg: WorkspaceStrategy()
    )
    registry.add("host.access", "access", EmptyConfig, lambda cfg: WorkspaceAccess())
    config = resolve_config(config_file=Path(__file__).resolve().parents[1] / "configs/default.toml", environ={})
    config = replace(
        config,
        bindings=config.bindings
        + (
            PluginBinding("scope", "host.access"),
            PluginBinding("directory", "sql.directory", dependencies={"store": "store"}),
            PluginBinding("workspace", "host.workspace"),
            PluginBinding("index", "markdown.index"),
            PluginBinding("view", "view.service", dependencies={"strategy": "workspace", "providers": ["directory"], "renderer": "index"}),
            PluginBinding("reviewer", "episode.review", dependencies={"store": "store"}),
            PluginBinding("review", "review.processor", dependencies={"reviewer": "reviewer"}),
        ),
        processors=("review",), eager_processors=("review",),
        access="scope", views={"workspace": "view"},
    )
    personal = SpaceRef("tenant", "user")
    a, b = (ProjectSpaces(SpaceRef("tenant", f"user-{p}"), SpaceRef("tenant", p)) for p in ("A", "B"))
    spaces = frozenset({personal, a.private, a.shared, b.private, b.shared})
    writer = AccessContext("tenant", "principal", spaces, spaces)
    grants = ReadScope("tenant", "principal", spaces)
    async with BestMemory(config, registry) as runtime:
        episodes = set()
        for space in spaces:
            source = Source(SourceRef(space, "inline", "one", "1"), {}, "principal", None, f"report {space.space_id}")
            receipts = await runtime.engine.observe(writer, space, [source])
            episodes.update(item.ref for item in receipts if isinstance(item.ref, MemoryRef))
        request = WorkspaceRequest(grants, personal, (a,))
        scope = await runtime.resolve_access(request)
        assert scope.read_spaces == {personal, a.private, a.shared}
        assert await runtime.engine.read_evidence(scope, SourceRef(b.shared, "inline", "one", "1")) is None
        hits = await runtime.engine.recall(scope, "report", 4000)
        assert {hit.ref.space for hit in hits} == scope.read_spaces

        # 普通读取已完成，只有需要目录的调用才打开视图。
        view = await runtime.open_view("workspace", scope, request)
        assert {ref.space for ref in await view.references("/reports")} == scope.read_spaces
        print(await view.read("/reports/index.md"))
        approved = frozenset(ref for ref in episodes if ref.space == a.shared)
        restricted = await runtime.open_view("workspace", scope, request, allowed_refs=approved)
        assert approved and await restricted.references("/reports") == approved
        combined = WorkspaceRequest(grants, personal, (a, b))
        both = await runtime.resolve_access(combined)
        merged = await runtime.open_view("workspace", both, combined)
        assert {ref.space for ref in await merged.references("/reports")} == spaces
        assert not await runtime.engine.recall(scope.narrow(()), "report", 4000)


if __name__ == "__main__":
    asyncio.run(main())
