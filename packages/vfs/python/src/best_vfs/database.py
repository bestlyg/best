from __future__ import annotations

import asyncio
import sqlite3
from collections.abc import AsyncIterator
from contextlib import closing
from pathlib import Path
from uuid import uuid4

from .views import _Stream
from .volumes import (
    VOLUME_MAX_BYTES,
    VolumeCapabilities,
    VolumeEntry,
    VolumeFileStat,
    validate_volume_path,
)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS vfs_files (
 namespace TEXT NOT NULL, path TEXT NOT NULL, parent TEXT NOT NULL, name TEXT NOT NULL,
 version TEXT NOT NULL, content BLOB, PRIMARY KEY(namespace,path)
);
CREATE INDEX IF NOT EXISTS vfs_children ON vfs_files(namespace,parent,name);
CREATE TABLE IF NOT EXISTS vfs_revisions(namespace TEXT PRIMARY KEY, revision TEXT NOT NULL);
"""


class DatabaseVolume(_Stream):
    """Store files as SQLite blobs in a dedicated database and namespace."""

    def __init__(
        self,
        database: str | Path,
        namespace: str,
        *,
        capabilities: VolumeCapabilities | None = None,
    ):
        if (
            not Path(database).is_absolute()
            or not isinstance(namespace, str)
            or not namespace
            or "\0" in namespace
        ):
            raise ValueError("Expected absolute SQLite path and nonempty namespace")
        self._storage_paths = (Path(database).resolve(),)
        self._uri = self._storage_paths[0].as_uri()
        self._ns = namespace
        self.capabilities = capabilities or VolumeCapabilities()
        self._ready = False

    async def _run(self, operation, permission=None):
        if permission and not getattr(self.capabilities, permission):
            raise PermissionError(permission)

        def execute():
            mode = "rwc" if self.capabilities.writable else "ro"
            with closing(sqlite3.connect(self._uri + "?mode=" + mode, uri=True)) as db:
                if not self._ready and self.capabilities.writable:
                    db.executescript(_SCHEMA)
                    self._ready = True
                db.execute("BEGIN IMMEDIATE" if permission else "BEGIN")
                result = operation(db)
                if permission:
                    db.execute(
                        "INSERT OR REPLACE INTO vfs_revisions VALUES(?,?)",
                        (self._ns, uuid4().hex),
                    )
                    db.commit()
                return result

        return await asyncio.to_thread(execute)

    def _info(self, db, path):
        row = db.execute(
            "SELECT length(content),version FROM vfs_files WHERE namespace=? AND path=?",
            (self._ns, validate_volume_path(path)),
        ).fetchone()
        if row is None:
            raise FileNotFoundError(path)
        return VolumeFileStat(is_dir=row[0] is None, size=row[0], version=row[1])

    def _directory(self, db, path):
        if path and not self._info(db, path).is_dir:
            raise NotADirectoryError(path)

    async def list_tree(
        self, path: str, max_entries: int, max_bytes: int
    ) -> dict[str, list[VolumeEntry]] | None:
        if not self.capabilities.listdir or not self.capabilities.read:
            raise PermissionError(path)
        if any(type(n) is not int or n <= 0 for n in (max_entries, max_bytes)):
            raise ValueError("Invalid directory limits")
        limit = min(100000, max_entries)

        def read(db):
            self._directory(db, path)
            output = {"": []}
            cost = 512 + len(path.encode())
            for i, (parent, name, size, version) in enumerate(
                db.execute(
                    "SELECT parent,name,length(content) AS size,version FROM vfs_files WHERE namespace=? AND parent IN (SELECT ? UNION ALL SELECT path FROM vfs_files WHERE namespace=? AND parent=? AND content IS NULL LIMIT ?) ORDER BY parent,name LIMIT ?",
                    (self._ns, path, self._ns, path, limit + 1, limit + 1),
                )
            ):
                cost += (
                    256
                    + (256 if size is None else 0)
                    + len(parent.encode())
                    + 2 * len(name.encode())
                    + len(version.encode())
                )
                if i >= limit or cost > max_bytes:
                    return None
                key = "" if parent == path else parent.rsplit("/", 1)[-1]
                output.setdefault(key, []).append(
                    VolumeEntry(
                        name, "directory" if size is None else "file", size, version
                    )
                )
                if not key and size is None:
                    output.setdefault(name, [])
            return output

        return await self._run(read)

    async def iterdir(self, path: str) -> AsyncIterator[VolumeEntry]:
        if not self.capabilities.listdir:
            raise PermissionError(path)
        after = ""
        revision = None

        def page(db):
            self._directory(db, path)
            current = db.execute(
                "SELECT revision FROM vfs_revisions WHERE namespace=?", (self._ns,)
            ).fetchone()
            if after and current != revision:
                raise ValueError("Directory changed during pagination")
            return current, db.execute(
                "SELECT name,length(content),version FROM vfs_files WHERE namespace=? AND parent=? AND name>? ORDER BY name LIMIT 128",
                (self._ns, path, after),
            ).fetchall()

        while True:
            revision, rows = await self._run(page)
            for name, size, version in rows:
                after = name
                yield VolumeEntry(
                    name, "directory" if size is None else "file", size, version
                )
            if len(rows) < 128:
                break

    async def stat(self, path: str) -> VolumeFileStat:
        return await self._run(lambda db: self._info(db, path))

    async def _read(self, path, offset, length, whole):
        if not self.capabilities.read:
            raise PermissionError(path)
        if any(type(v) is not int or v < 0 or v > 2**53 - 1 for v in (offset, length)):
            raise ValueError("Invalid range")

        def fetch(db):
            info = self._info(db, path)
            if info.is_dir:
                raise IsADirectoryError(path)
            if whole and info.size > length:
                raise ValueError("File exceeds limit")
            return (
                db.execute(
                    "SELECT substr(content,?,?) FROM vfs_files WHERE namespace=? AND path=?",
                    (offset + 1, min(length, VOLUME_MAX_BYTES), self._ns, path),
                ).fetchone()[0]
                or b""
            )

        return await self._run(fetch)

    async def read(self, path: str, *, max_bytes: int = VOLUME_MAX_BYTES) -> bytes:
        return await self._read(path, 0, min(max_bytes, VOLUME_MAX_BYTES), True)

    async def read_range(self, path: str, offset: int, length: int) -> bytes:
        return await self._read(path, offset, length, False)

    async def _save(self, path, data, version, permission):
        parent, _, name = validate_volume_path(path).rpartition("/")
        token = uuid4().hex

        def write(db):
            if version is None:
                self._directory(db, parent)
                try:
                    db.execute(
                        "INSERT INTO vfs_files VALUES(?,?,?,?,?,?)",
                        (self._ns, path, parent, name, token, data),
                    )
                except sqlite3.IntegrityError as e:
                    raise FileExistsError(path) from e
            elif not db.execute(
                "UPDATE vfs_files SET content=?,version=? WHERE namespace=? AND path=? AND content IS NOT NULL AND version=?",
                (data, token, self._ns, path, version),
            ).rowcount:
                raise FileExistsError("Version conflict")
            return token

        return await self._run(write, permission)

    async def commit(self, path: str, content: bytes, *, version: str | None) -> str:
        if len(content) > VOLUME_MAX_BYTES:
            raise ValueError("File exceeds limit")
        return await self._save(
            path, bytes(content), version, "create" if version is None else "write"
        )

    async def mkdir(self, path: str):
        await self._save(path, None, None, "mkdir")

    async def _delete(self, path, directory, version=None):
        def delete(db):
            info = self._info(db, path)
            if info.is_dir != directory:
                raise ValueError("Wrong entry type")
            if version is not None and info.version != version:
                raise FileExistsError("Version conflict")
            if (
                directory
                and db.execute(
                    "SELECT 1 FROM vfs_files WHERE namespace=? AND parent=? LIMIT 1",
                    (self._ns, path),
                ).fetchone()
            ):
                raise OSError("Directory not empty")
            db.execute(
                "DELETE FROM vfs_files WHERE namespace=? AND path=?",
                (self._ns, path),
            )

        await self._run(delete, "rmdir" if directory else "delete")

    async def unlink(self, path: str):
        await self._delete(path, False)

    async def unlink_if_version(self, path: str, version: str):
        await self._delete(path, False, version)

    async def rmdir(self, path: str):
        await self._delete(path, True)

    async def rename(self, source: str, target: str):
        parent, _, name = validate_volume_path(target).rpartition("/")

        def move(db):
            self._directory(db, parent)
            if self._info(db, source).is_dir:
                raise IsADirectoryError(source)
            try:
                db.execute(
                    "UPDATE vfs_files SET path=?,parent=?,name=?,version=? WHERE namespace=? AND path=?",
                    (target, parent, name, uuid4().hex, self._ns, source),
                )
            except sqlite3.IntegrityError as e:
                raise FileExistsError(target) from e

        await self._run(move, "rename")
