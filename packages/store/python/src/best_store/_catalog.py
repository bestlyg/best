"""Metadata transactions and immutable representations shared by both SDKs."""

import asyncio
import json
import sqlite3
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from ._objects import KEY, DiskBlobs, digest, encode, links, pack, unpack

SCHEMA = (
    "CREATE TABLE IF NOT EXISTS best_settings (name TEXT PRIMARY KEY, value TEXT NOT NULL)",
    "CREATE TABLE IF NOT EXISTS best_objects (id TEXT PRIMARY KEY, body BYTEA, locator TEXT, base TEXT)",
    "CREATE TABLE IF NOT EXISTS best_refs (name TEXT PRIMARY KEY, id TEXT NOT NULL)",
)


class Catalog:
    def __init__(self, path, postgres, blobs):
        if postgres is not None and (path != ":memory:" or not postgres.autocommit):
            raise ValueError(
                "Pass a dedicated autocommit connection without a SQLite path"
            )
        self.pg = postgres
        self.sqlite = (
            None
            if postgres is not None
            else sqlite3.connect(path, isolation_level=None, timeout=0)
        )
        self.storage_paths = []
        if postgres is None and str(path) != ":memory:":
            self.storage_paths.append(Path(path).resolve())
        if isinstance(blobs, DiskBlobs):
            self.storage_paths.append(blobs.root)
        self.lock = asyncio.Lock()
        self.blobs = blobs
        self.closed = False

    async def sql(self, statement, *args):
        if self.sqlite is not None:
            return self.sqlite.execute(statement, args).fetchall()
        cur = await self.pg.execute(statement.replace("?", "%s"), args)
        return await cur.fetchall() if cur.description else []

    @asynccontextmanager
    async def transaction(self):
        async with self.lock:
            if self.closed:
                raise RuntimeError("Store closed")
            if self.sqlite is not None:
                deadline = time.monotonic() + 10
                while True:
                    try:
                        await self.sql("BEGIN IMMEDIATE")
                        break
                    except sqlite3.OperationalError as e:
                        if (
                            e.sqlite_errorcode != sqlite3.SQLITE_BUSY
                            or time.monotonic() >= deadline
                        ):
                            raise
                        await asyncio.sleep(0.01)
            else:
                await self.sql("BEGIN")
            try:
                if self.pg is not None:
                    # One catalog per schema. The same lock also fences external blob collection.
                    await self.sql(
                        "SELECT pg_advisory_xact_lock(1146377043, hashtext(current_schema()))"
                    )
                yield
                await self.sql("COMMIT")
            except BaseException:
                if self.sqlite is None or self.sqlite.in_transaction:
                    await self.sql("ROLLBACK")
                raise

    async def init(self):
        async with self.transaction():
            for ddl in SCHEMA:
                await self.sql(ddl)
            settings = dict(await self.sql("SELECT name,value FROM best_settings"))
            mode = "external" if self.blobs is not None else "inline"
            if not settings:
                settings = {"format": "1", "mode": mode, "prefix": uuid.uuid4().hex}
                for name, value in settings.items():
                    await self.sql("INSERT INTO best_settings VALUES(?,?)", name, value)
                tree = await self.put(b"T[]")
                initial = await self.put(encode(b"C", [tree, [], ""]))
                await self.sql("INSERT INTO best_refs VALUES('b/main',?)", initial)
            if settings["format"] != "1" or settings["mode"] != mode:
                raise ValueError("Incompatible BestStore format or blob mode")
            self.prefix = uuid.UUID(hex=settings["prefix"]).hex + "/"

    async def row(self, key):
        if not KEY.fullmatch(key):
            raise ValueError("Invalid object id")
        rows = await self.sql(
            "SELECT body,locator,base FROM best_objects WHERE id=?", key
        )
        return rows[0] if rows else None

    async def get(self, key, *, independent=False):
        row = await self.row(key)
        if row is None:
            raise KeyError(key)
        body, locator, base = row
        if independent and base is not None:
            raise ValueError("Nested delta")
        if locator is not None:
            if not KEY.fullmatch(locator):
                raise ValueError("Invalid locator")
            body = await self.blobs.read(self.prefix + locator)
        old = await self.get(base, independent=True) if base is not None else None
        raw = unpack(bytes(body), old)
        if digest(raw) != key:
            raise ValueError("Object digest mismatch")
        return raw

    async def fields(self, key, tag):
        raw = await self.get(key)
        if raw[:1] != tag:
            raise ValueError("Unexpected object kind")
        return json.loads(raw[1:])

    async def put(self, raw, previous=None):
        key = digest(raw)
        if await self.row(key):
            return key
        prior = None
        if previous:
            row = await self.row(previous)
            if row and row[2] is None:
                prior = (previous, await self.get(previous))
        data, base = pack(raw, prior)
        locator = None
        if self.blobs is not None and raw[:1] == b"B":
            locator = digest(data)
            await self.blobs.write(self.prefix + locator, data)
            data = None
        await self.sql(
            "INSERT INTO best_objects VALUES(?,?,?,?)", key, data, locator, base
        )
        return key

    async def collect(self):
        async with self.transaction():
            todo = [row[0] for row in await self.sql("SELECT id FROM best_refs")]
            live = set()
            while todo:
                key = todo.pop()
                if key in live:
                    continue
                live.add(key)
                row = await self.row(key)
                if not row:
                    raise ValueError("Missing reachable object")
                if row[2]:
                    todo.append(row[2])
                if row[1] is None:
                    todo.extend(links(await self.get(key)))
            dead = [
                key
                for (key,) in await self.sql("SELECT id FROM best_objects")
                if key not in live
            ]
            for key in dead:
                await self.sql("DELETE FROM best_objects WHERE id=?", key)
        # Only delete after the catalog commit. A failed sweep is safe to retry.
        if self.blobs is not None:
            async with self.transaction():
                keep = {
                    self.prefix + key
                    for (key,) in await self.sql(
                        "SELECT locator FROM best_objects WHERE locator IS NOT NULL"
                    )
                }
                async for key in self.blobs.keys(self.prefix):
                    if (
                        key.startswith(self.prefix)
                        and KEY.fullmatch(key[len(self.prefix) :])
                        and key not in keep
                    ):
                        await self.blobs.delete(key)
        return len(dead)

    async def close(self):
        async with self.lock:
            if not self.closed and self.sqlite is not None:
                self.sqlite.close()
            self.closed = True
