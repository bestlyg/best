"""默认的进程内正文及语义存储。"""

from best_vfs import MemoryVolume, VolumeCapabilities

from .files import VolumeMemoryFileStore
from .sqlite import SQLiteSemanticStore


class InMemorySemanticStore(SQLiteSemanticStore):
    """使用 SQLite 内存数据库，保持与持久化 SQLite 同一事务及查询契约。"""

    def __init__(self) -> None:
        super().__init__(":memory:")


class InMemoryFileStore(VolumeMemoryFileStore):
    """在专用内存卷中保存不可变正文。"""

    def __init__(self) -> None:
        super().__init__(MemoryVolume(capabilities=VolumeCapabilities(create=True)))
