"""解析一次可信请求并组装该请求的目录视图。"""

from collections.abc import Sequence

from ...engine import MemoryEngine
from ...events import Notification
from ...models import ReadScope, Ref
from ..injection import ContextRequest
from .contracts import DirectoryMergeStrategy, DirectoryProvider, IndexRenderer, NameConflictStrategy
from .planning import ViewStrategy
from .view import MemoryView


async def open_view(
    engine: MemoryEngine,
    access: ReadScope,
    request: object,
    strategy: ViewStrategy,
    providers: Sequence[DirectoryProvider],
    **options,
) -> MemoryView:
    async with engine.request():
        scope = access.narrow(access.read_spaces)
        plan = await strategy.resolve(request, scope)
        registry = {p.provider_id: p for p in providers}
        if len(registry) != len(providers):
            raise ValueError("Duplicate directory provider")
        task = request.task if isinstance(request, ContextRequest) else None
        view = MemoryView(engine, access, plan, registry, task=task, **options)
        await engine.events.emit(Notification("view.resolved"))
        return view


class ViewService:
    """装配可选视图策略及目录组件，保持核心引擎独立于目录业务。"""

    def __init__(
        self, strategy: ViewStrategy, providers: Sequence[DirectoryProvider], *,
        merge: DirectoryMergeStrategy | None = None,
        conflicts: NameConflictStrategy | None = None,
        renderer: IndexRenderer | None = None,
    ) -> None:
        self.strategy = strategy
        self.providers = tuple(providers)
        self.merge = merge
        self.conflicts = conflicts
        self.renderer = renderer

    async def open(
        self, engine: MemoryEngine, access: ReadScope, request: object, *, allowed_refs: frozenset[Ref] | None = None,
    ) -> MemoryView:
        return await open_view(
            engine, access, request, self.strategy, self.providers, allowed_refs=allowed_refs,
            merge=self.merge, conflicts=self.conflicts, renderer=self.renderer,
        )
