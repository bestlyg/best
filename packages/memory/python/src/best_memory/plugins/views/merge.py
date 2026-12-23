"""合并同名目录，为重名文件生成稳定的别名。"""

from collections import defaultdict
import hashlib
from pathlib import PurePosixPath

from .contracts import (
    DirectoryEntry, DirectoryMergeStrategy, DirectoryRef, FileRef, NameConflictStrategy,
    ViewEntry, _name,
)


class SourceQualifiedName(NameConflictStrategy):
    """从文件引用生成稳定的摘要后缀，扩展后缀长度以避开已占用名称。"""

    def resolve(self, name: str, file: FileRef, occupied: set[str]) -> str:
        path = PurePosixPath(name)
        suffix = hashlib.sha256(repr(file).encode()).hexdigest()
        for size in (8, 16, 32, 64):
            proposed = f"{path.stem}@{suffix[:size]}{path.suffix}"
            if proposed not in occupied:
                return proposed
        raise ValueError("File alias collision")


class RecursiveUnion(DirectoryMergeStrategy):
    """合并同名目录并保留其来源，对冲突文件分配别名，同时生成 index.md 条目。"""

    def merge(self, entries, synthetic_dirs, conflicts):
        folders: dict[str, list[DirectoryRef]] = defaultdict(list)
        files: dict[str, dict[FileRef, DirectoryEntry]] = defaultdict(dict)
        for name in synthetic_dirs:
            folders[name]
        for entry in entries:
            name = _name(entry.name)
            if isinstance(entry.target, DirectoryRef):
                if entry.target not in folders[name]:
                    folders[name].append(entry.target)
            else:
                files[name][entry.target] = entry
        occupied = set(folders) | set(files) | {"index.md"}
        result = [ViewEntry(name, tuple(refs)) for name, refs in folders.items()]
        for name, targets in sorted(files.items()):
            for file, entry in sorted(targets.items(), key=lambda pair: repr(pair[0])):
                alias = name
                if name in folders or name == "index.md" or len(targets) > 1:
                    alias = _name(conflicts.resolve(name, file, occupied))
                    if alias in occupied:
                        raise ValueError("Name conflict strategy returned an occupied name")
                occupied.add(alias)
                result.append(ViewEntry(alias, file=file, description=entry.description))
        result.append(ViewEntry("index.md", synthetic=True))
        return sorted(result, key=lambda e: (not bool(e.directories or e.name in folders), e.name))
