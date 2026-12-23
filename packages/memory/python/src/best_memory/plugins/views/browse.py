"""解析虚拟目录并遍历挂载树，对交给融合插件的条目执行范围校验。"""

from collections.abc import AsyncIterator, Mapping, Sequence

from ...engine import MemoryEngine
from ...models import ReadScope, Ref
from .contracts import (
    DirectoryMergeStrategy, DirectoryProvider, DirectoryRef, FileRef, NameConflictStrategy,
    ViewEntry, _name, _path,
)
from .merge import RecursiveUnion, SourceQualifiedName
from .sql_directory import SQLDirectoryProvider


class DirectoryBrowser:
    """每次请求的目录解析器，使用同一个范围和已经过筛选的挂载。"""

    def __init__(
        self, engine: MemoryEngine, access: ReadScope, providers: Mapping[str, DirectoryProvider],
        mounts: Mapping[str, Sequence[DirectoryRef]], allowed_refs: frozenset[Ref] | None,
        merge: DirectoryMergeStrategy, conflicts: NameConflictStrategy,
    ) -> None:
        self.engine = engine
        self.access = access
        self.providers = providers
        self.mounts = mounts
        self.allowed_refs = allowed_refs
        self.merge = merge
        self.conflicts = conflicts

    async def _entries(self, path: str, dirs: Sequence[DirectoryRef], query: str) -> Sequence[ViewEntry]:
        children = []
        entries = []
        prefix = path.rstrip("/") + "/"
        for mount_path in self.mounts:
            if mount_path.startswith(prefix) and mount_path != path:
                children.append(mount_path[len(prefix) :].split("/")[0])
        for directory in tuple(dict.fromkeys((*dirs, *self.mounts.get(path, ())))):
            if directory.space not in self.access.read_spaces:
                continue
            for entry in await self.providers[directory.provider_id].list_entries(
                directory, self.access.narrow((directory.space,))
            ):
                target = entry.target
                if target.space != directory.space or target.provider_id != directory.provider_id:
                    raise ValueError(
                        "Directory provider returned a target outside the supplied directory scope"
                    )
                # 在读取正文、生成索引和解决重名之前排除未获选文件。纯路径文件没有可供匹配的版本。
                if (isinstance(target, FileRef) and self.allowed_refs is not None
                        and target.memory_ref not in self.allowed_refs):
                    continue
                if (isinstance(target, FileRef) and target.memory_ref is not None
                        and target.space != target.memory_ref.space):
                    raise ValueError("File target scope mismatch")
                entries.append(entry)
        # 后一个提供方回读期间，先前文件可能已撤回。撤回的标题也不能影响别名或进入索引。
        refs = (e.target.memory_ref for e in entries if isinstance(e.target, FileRef) and e.target.memory_ref)
        visible = await self.engine.visible_refs(self.access, refs, query=query, allowed_refs=self.allowed_refs)
        entries = [e for e in entries if not isinstance(e.target, FileRef) or e.target.memory_ref is None
                   or e.target.memory_ref in visible]
        merged = self.merge.merge(entries, children, self.conflicts)
        allowed = {entry.target for entry in entries}
        names = set()
        for item in merged:
            name = _name(item.name)
            if name in names:
                raise ValueError("Duplicate view entry")
            names.add(name)
            if any(target not in allowed for target in item.directories) or (
                item.file is not None and item.file not in allowed
            ):
                raise ValueError("Merge strategy expanded the allowed directory")
            if (
                not item.synthetic
                and not item.directories
                and item.file is None
                and name not in children
            ):
                raise ValueError("Merge strategy returned an unknown directory")
        return merged

    async def directory(self, path: str, query: str = "") -> Sequence[ViewEntry]:
        path = _path(path)
        if not self.mounts:
            return ()
        current = "/"
        entries = await self._entries(current, (), query)
        for segment in path.strip("/").split("/") if path != "/" else ():
            entry = next(
                (e for e in entries if e.name == segment and not e.file and not e.synthetic), None
            )
            if entry is None:
                raise FileNotFoundError("Virtual directory not found")
            current = current.rstrip("/") + "/" + segment
            entries = await self._entries(current, entry.directories, query)
        return entries

    async def projected_refs(self, path: str) -> list[Ref] | None:
        """内置并集在完整 SQL 挂载点可直接投影。重叠、别名策略或外部提供方仍按目录遍历。"""
        path = _path(path)
        if (type(self.merge) is not RecursiveUnion or type(self.conflicts) is not SourceQualifiedName
                or path not in self.mounts):
            return None
        for other in self.mounts:
            if other != path and (other.startswith(path.rstrip("/") + "/") or path.startswith(other.rstrip("/") + "/")):
                return None
        roots = self.mounts[path]
        if any(type(self.providers[root.provider_id]) is not SQLDirectoryProvider for root in roots):
            return None
        refs = []
        for root in roots:
            provider = self.providers[root.provider_id]
            headers = await provider.store.memory_headers(
                self.access.narrow((root.space,)), layer=root.locator, allowed_refs=self.allowed_refs,
            )
            refs.extend(ref for ref, _, _ in headers if ref.space == root.space)
        return refs

    async def walk(self, path: str, query: str = "") -> AsyncIterator[tuple[str, FileRef]]:
        """允许同一来源在多个路径出现，阻断当前祖先中的循环挂载。"""

        async def visit(current: str, ancestors: frozenset[DirectoryRef]):
            for entry in await self.directory(current, query):
                full = current.rstrip("/") + "/" + entry.name
                if entry.synthetic:
                    continue
                if entry.file:
                    yield full, entry.file
                else:
                    targets = frozenset(entry.directories)
                    if targets & ancestors:
                        raise ValueError("Cyclic directory provider result")
                    async for item in visit(full, ancestors | targets):
                        yield item

        async for item in visit(_path(path), frozenset()):
            yield item
