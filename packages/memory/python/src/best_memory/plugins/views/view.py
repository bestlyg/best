"""目录视图的列表、正文读取及检索入口。"""

from collections.abc import Mapping, Sequence

from ...engine import MemoryEngine, WaitFor
from ...models import AccessContext, CommitReceipt, MemoryRef, ReadScope, Ref, Source, SourceRef, SpaceRef
from ...ports import RecallStrategy
from .browse import DirectoryBrowser
from .contracts import (
    DirectoryMergeStrategy, DirectoryProvider, IndexRenderer, NameConflictStrategy, ViewEntry,
    ViewPlan, _path,
)
from .index import MarkdownIndexRenderer
from .merge import RecursiveUnion, SourceQualifiedName
from .planning import directory_routes, mount_roots


class MemoryView:
    """在一次授权上下文内解析挂载、列目录和读文件，并在读取索引页时动态渲染。"""

    def __init__(
        self,
        engine: MemoryEngine,
        access: ReadScope,
        plan: ViewPlan,
        providers: Mapping[str, DirectoryProvider],
        *,
        task: str | None = None,
        allowed_refs: frozenset[Ref] | None = None,
        merge: DirectoryMergeStrategy | None = None,
        conflicts: NameConflictStrategy | None = None,
        renderer: IndexRenderer | None = None,
    ) -> None:
        self.engine = engine
        self.access = access.narrow(access.read_spaces)
        self.allowed_refs = None if allowed_refs is None else frozenset(
            ref for ref in allowed_refs if ref.space in access.read_spaces
        )
        spaces = access.read_spaces if self.allowed_refs is None else {ref.space for ref in self.allowed_refs}
        self.rules = plan.rules
        self.search_path, self._routes = directory_routes(plan, task)
        self._write_spaces = (access.write_spaces & access.read_spaces
                              if allowed_refs is None and isinstance(access, AccessContext) else frozenset())
        self.providers = dict(providers)
        self.renderer = renderer or MarkdownIndexRenderer()
        self._browser = DirectoryBrowser(
            engine, self.access, self.providers, mount_roots(plan, spaces, self.providers),
            self.allowed_refs, merge or RecursiveUnion(), conflicts or SourceQualifiedName(),
        )

    async def list(self, path: str = "/") -> Sequence[ViewEntry]:
        return await self._browser.directory(path)

    async def read(self, path: str) -> str:
        path = _path(path)
        parent, name = path.rsplit("/", 1)
        entries = await self._browser.directory(parent or "/")
        entry = next((e for e in entries if e.name == name), None)
        if not entry:
            raise FileNotFoundError("Virtual file not found")
        if entry.synthetic:
            # 自定义渲染器可以异步等待，已生成的任意格式页面不能靠替换文件名安全删改。
            refs = frozenset(e.file.memory_ref for e in entries if e.file and e.file.memory_ref)

            async def titles(remaining: int) -> list[str]:
                # 只向摘要渲染器交付本目录的标题，不传递引擎或可写的授权上下文。
                records = []
                selected = []
                for item in entries:
                    if not item.file or not isinstance(item.file.memory_ref, MemoryRef):
                        continue
                    record = await self.engine.store.record(item.file.memory_ref)
                    if record and record.title:
                        records.append(record)
                        selected.append(record.title[:remaining])
                        remaining -= len(selected[-1])
                        if not remaining:
                            break
                try:
                    await self.engine.check_model_inputs(self.access, records)
                except PermissionError:
                    return []
                return selected

            page = await self.renderer.render_scoped(parent or "/", tuple(entries), titles)
            if refs != await self.engine.visible_refs(self.access, refs, allowed_refs=self.allowed_refs):
                raise PermissionError("Directory changed during rendering")
            return page
        if entry.file:
            if entry.file.memory_ref:
                evidence = await self.engine.read_evidence(self.access, entry.file.memory_ref)
                if not evidence:
                    raise PermissionError("Memory no longer available")
                return f"# {evidence.title}\n\n{evidence.text}\n"
            scope = self.access.narrow((entry.file.space,))
            return await self.providers[entry.file.provider_id].read_file(entry.file, scope)
        raise IsADirectoryError("Virtual path is a directory")

    async def references(self, path: str = "/", *, query: str = "") -> frozenset[Ref]:
        refs = await self._browser.projected_refs(path)
        if refs is None:
            refs = [file.memory_ref async for _, file in self._browser.walk(path, query) if file.memory_ref]
        return await self.engine.visible_refs(self.access, refs, query=query, allowed_refs=self.allowed_refs)

    async def find(self, query: str, path: str = "/", *, limit: int = 50):
        """按虚拟文件路径查找，包括外部目录的文件；打开时仍按提供方回读。"""
        if limit < 1:
            raise ValueError("Find limit must be positive")
        results = []
        async for full, file in self._browser.walk(path):
            if query.casefold() in full.casefold():
                results.append((full, file))
                if len(results) >= limit:
                    break
        # 递归遍历的后续目录可能使先前的结果失效，交付前跨目录复核。
        refs = (file.memory_ref for _, file in results if file.memory_ref)
        visible = await self.engine.visible_refs(self.access, refs, allowed_refs=self.allowed_refs)
        return tuple((name, file) for name, file in results if file.memory_ref is None or file.memory_ref in visible)

    def write_target(self, path: str) -> SpaceRef:
        """只接受明确声明的挂载写目标，任务选路与目录父级都不能授予写权限。"""
        path = _path(path)
        route = self._routes.get(path)
        if (route is None or route.write_space not in self._write_spaces
                or not any(d.space == route.write_space and d.provider_id == "sql-memory"
                           for d in self._browser.mounts.get(path, ()))):
            raise PermissionError("No authorized write target for this directory")
        return route.write_space

    async def observe(self, path: str, events: Sequence[Source], *, wait_for: WaitFor = WaitFor.PUBLISHED,
                      expected_previous_versions: Mapping[SourceRef, str | None] | None = None) -> tuple[CommitReceipt, ...]:
        """按唯一目标提交原始版本，整批校验空间后仍走引擎的来源策略与处理器。"""
        target = self.write_target(path)
        events = tuple(events)
        if any(event.ref.space != target for event in events):
            raise PermissionError("Source outside the directory write target")
        scope = AccessContext(self.access.tenant_id, self.access.principal_id, {target}, {target})
        return await self.engine.observe(scope, target, events, wait_for=wait_for,
                                         expected_previous_versions=expected_previous_versions)

    def recall_strategy(self, path: str) -> RecallStrategy | None:
        """按最近的挂载策略检索，未指定策略时沿用实例的召回管道。"""
        path = _path(path)
        while True:
            route = self._routes.get(path)
            if route is not None and route.recall is not None:
                return route.recall
            if path == "/":
                return None
            path = path.rsplit("/", 1)[0] or "/"

    async def search(self, query: str, budget: int, path: str | None = None, *, limit: int = 40,
                     attributes: Mapping[str, str] | None = None):
        """显式路径优先。未传路径时使用本次任务的目录，精确版本范围仍由引擎复核。"""
        path = self.search_path if path is None else _path(path)
        return await self.engine.recall(
            self.access, query, budget, limit=limit, allowed_refs=await self.references(path, query=query),
            attributes=attributes, strategy=self.recall_strategy(path),
        )
