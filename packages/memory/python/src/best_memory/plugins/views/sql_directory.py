"""将结构化语义库投影成按层浏览的目录。"""

from dataclasses import replace
import hashlib

from ...models import Layer
from ...ports import SemanticStore
from .contracts import DirectoryEntry, DirectoryProvider, FileRef


class SQLDirectoryProvider(DirectoryProvider):
    """按记忆层级将语义存储中的当前记忆投影为目录和 Markdown 文件。"""

    provider_id = "sql-memory"

    def __init__(self, store: SemanticStore) -> None:
        self.store = store

    async def list_entries(self, directory, access):
        if directory.space not in access.read_spaces:
            return ()
        rows = await self.store.memory_headers(access.narrow((directory.space,)), layer=directory.locator)
        if not directory.locator:
            layers = set(Layer).union(layer for _, layer, _ in rows)
            return tuple(DirectoryEntry(str(layer), replace(directory, locator=str(layer)))
                         for layer in sorted(layers))
        entries = []
        for ref, _, title in rows:
            name = hashlib.sha256(ref.memory_id.encode()).hexdigest()[:16] + ".md"
            entries.append(DirectoryEntry(name, FileRef(self.provider_id, ref.space, "", ref), title))
        return entries
