from __future__ import annotations

import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Literal

from ._catalog import Catalog
from ._objects import DiskBlobs, S3Blobs, encode, links, split


class StoreConflict(RuntimeError):
    """引用已移动或合并存在冲突。paths 列出冲突路径，引用冲突时为空。"""

    def __init__(self, message: str, paths: list[str] | None = None):
        super().__init__(message)
        self.paths = paths or []


def _ref(name):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,199}", name) or any(
        p in ("", ".", "..") for p in name.split("/")
    ):
        raise ValueError("Invalid reference")
    return name


def _parts(path):
    parts = path.split("/")
    if len(parts) > 128 or any(
        p in ("", ".", "..")
        or "\\" in p
        or re.search(r"[\x00-\x1f]", p)
        or len(p.encode()) > 255
        for p in parts
    ):
        raise ValueError("Invalid relative path")
    return parts


def _entry(name, value):
    kind, key, size = value
    return {
        "name": name,
        "type": "file" if kind == "f" else "directory",
        "version": key,
        "size": size,
    }


class BestStore:
    """一个目录历史库。写入时必须提供观察到的分支版本。"""

    def __init__(self, catalog: Catalog):
        self._db = catalog

    @classmethod
    async def open(
        cls,
        path: str | Path = ":memory:",
        *,
        postgres: Any = None,
        blobs: DiskBlobs | S3Blobs | None = None,
    ) -> BestStore:
        """打开 SQLite 或宿主提供的 PostgreSQL 异步连接，默认使用内存数据库。"""
        db = Catalog(path, postgres, blobs)
        try:
            await db.init()
        except BaseException:
            await db.close()
            raise
        return cls(db)

    async def close(self) -> None:
        """关闭本地库。宿主负责关闭传入的客户端。"""
        await self._db.close()

    async def _head(self, branch):
        rows = await self._db.sql(
            "SELECT id FROM best_refs WHERE name=?", "b/" + _ref(branch)
        )
        if not rows:
            raise KeyError(branch)
        return rows[0][0]

    async def head(self, branch: str = "main") -> str:
        """返回分支当前提交 ID。"""
        async with self._db.transaction():
            return await self._head(branch)

    async def _check(self, branch, expected):
        if await self._head(branch) != expected:
            raise StoreConflict("Branch moved")

    async def _reference(self, prefix, name, version, remove=False):
        ref = prefix + _ref(name)
        async with self._db.transaction():
            current = await self._db.sql("SELECT id FROM best_refs WHERE name=?", ref)
            if remove:
                if not current or current[0][0] != version:
                    raise StoreConflict("Reference moved")
                await self._db.sql("DELETE FROM best_refs WHERE name=?", ref)
            else:
                if current:
                    raise StoreConflict("Reference exists")
                await self._db.fields(version, b"C")
                await self._db.sql("INSERT INTO best_refs VALUES(?,?)", ref, version)

    async def fork(self, name: str, version: str) -> None:
        """从已知提交建立新分支，复用全部对象。"""
        await self._reference("b/", name, version)

    async def delete_branch(self, name: str, expected: str) -> None:
        """删除仍指向 expected 的非主分支。"""
        if name == "main":
            raise ValueError("Cannot delete main")
        await self._reference("b/", name, expected, True)

    async def pin(self, name: str, version: str) -> None:
        """添加具名保留点，保护提交及其依赖。"""
        await self._reference("p/", name, version)

    async def unpin(self, name: str, expected: str) -> None:
        """释放具名保留点。"""
        await self._reference("p/", name, expected, True)

    async def describe(self, version: str) -> dict:
        """读取提交的根树、父版本列表和说明。"""
        async with self._db.transaction():
            root, parents, message = await self._db.fields(version, b"C")
            return {"root": root, "parents": parents, "message": message}

    async def _tree(self, key):
        return {name: v for name, *v in await self._db.fields(key, b"T")} if key else {}

    async def _save(self, tree):
        return await self._db.put(
            encode(b"T", [[name, *tree[name]] for name in sorted(tree)])
        )

    async def _lookup(self, root, path):
        value = ["d", root, None]
        for name in _parts(path) if path else []:
            if value[0] != "d":
                raise NotADirectoryError(path)
            value = (await self._tree(value[1])).get(name)
            if value is None:
                raise FileNotFoundError(path)
        return value

    async def _root(self, version):
        return (await self._db.fields(version, b"C"))[0]

    async def stat(self, version: str, path: str) -> dict:
        """返回文件或目录的对象 ID、类型和大小。"""
        async with self._db.transaction():
            return _entry(
                path.rpartition("/")[2],
                await self._lookup(await self._root(version), path),
            )

    async def list(self, version: str, path: str = "") -> list[dict]:
        """按 UTF-8 顺序列出直接子项。空路径代表根目录。"""
        async with self._db.transaction():
            kind, key, _ = await self._lookup(await self._root(version), path)
            if kind != "d":
                raise NotADirectoryError(path)
            return [
                _entry(name, value) for name, value in (await self._tree(key)).items()
            ]

    async def read(
        self, version: str, path: str, offset: int = 0, length: int | None = None
    ) -> bytes:
        """读取指定字节区间，只取回相交的块。"""
        if any(
            type(i) is not int or not 0 <= i <= 2**53 - 1
            for i in (offset, 0 if length is None else length)
        ):
            raise ValueError("Invalid range")
        async with self._db.transaction():
            kind, key, size = await self._lookup(await self._root(version), path)
            if kind != "f":
                raise IsADirectoryError(path)
            _, chunks = await self._db.fields(key, b"F")
            end = size if length is None else min(size, offset + length)
            out = bytearray()
            pos = 0
            for chunk, n in chunks:
                if pos >= end or end <= offset:
                    break
                if pos + n > offset:
                    raw = await self._db.get(chunk)
                    if raw[:1] != b"B" or len(raw) != n + 1:
                        raise ValueError("Invalid block")
                    out.extend(raw[1 + max(0, offset - pos) : 1 + min(n, end - pos)])
                pos += n
            return bytes(out)

    async def _file(self, data, prior):
        if isinstance(data, str):
            data = data.encode()
        if not isinstance(data, bytes):
            raise TypeError("Expected bytes or str")
        old = (await self._db.fields(prior[1], b"F"))[1] if prior else []
        chunks = []
        for i, chunk in enumerate(split(data)):
            key = await self._db.put(b"B" + chunk, old[i][0] if i < len(old) else None)
            chunks.append([key, len(chunk)])
        return ["f", await self._db.put(encode(b"F", [len(data), chunks])), len(data)]

    async def _edit(self, root, edits):
        # Group by parent so one batch saves each touched directory only once.
        tree = await self._tree(root)
        nested = {}
        for parts, action, data in edits:
            name = parts[0]
            if len(parts) > 1:
                nested.setdefault(name, []).append((parts[1:], action, data))
                continue
            old = tree.get(name)
            if action in ("mkdir", "move"):
                if old:
                    raise FileExistsError(name)
                tree[name] = (
                    data if action == "move" else ["d", await self._save({}), None]
                )
            elif action == "write":
                if old and old[0] == "d":
                    raise IsADirectoryError(name)
                tree[name] = await self._file(data, old)
            else:
                if not old:
                    raise FileNotFoundError(name)
                if action == "unlink" and old[0] == "d":
                    raise IsADirectoryError(name)
                if action == "rmdir" and (old[0] != "d" or await self._tree(old[1])):
                    raise OSError("Expected empty directory")
                del tree[name]
        for name, children in nested.items():
            old = tree.get(name)
            if old and old[0] != "d":
                raise NotADirectoryError(name)
            if not old and any(op != "write" for _, op, _ in children):
                raise FileNotFoundError(name)
            subtree = await self._edit(old and old[1], children)
            tree[name] = ["d", subtree, None]
        return await self._save(tree)

    async def _publish(self, branch, root, parents, message):
        if not isinstance(message, str):
            raise TypeError("Expected text message")
        key = await self._db.put(encode(b"C", [root, parents, message]))
        await self._advance(branch, key)
        return key

    async def _advance(self, branch, key):
        await self._db.sql("UPDATE best_refs SET id=? WHERE name=?", key, "b/" + branch)

    async def commit(
        self,
        branch: str,
        expected: str,
        changes: Mapping[str, bytes | str | None],
        message: str = "",
    ) -> str:
        """一次发布多文件变更。自动创建父目录，None 删除文件。"""
        async with self._db.transaction():
            await self._check(branch, expected)
            edits = [
                (_parts(path), "unlink" if data is None else "write", data)
                for path, data in sorted(changes.items())
            ]
            root = await self._edit(await self._root(expected), edits)
            return await self._publish(branch, root, [expected], message)

    async def mkdir(self, branch: str, expected: str, path: str) -> str:
        """创建一个空目录，要求父目录已存在。"""
        return await self._directory(branch, expected, path, "mkdir")

    async def rmdir(self, branch: str, expected: str, path: str) -> str:
        """移除空目录。"""
        return await self._directory(branch, expected, path, "rmdir")

    async def _directory(self, branch, expected, path, action):
        async with self._db.transaction():
            await self._check(branch, expected)
            root = await self._edit(
                await self._root(expected), [(_parts(path), action, None)]
            )
            return await self._publish(branch, root, [expected], action)

    async def rename(self, branch: str, expected: str, source: str, target: str) -> str:
        """原子移动整个子树或文件，拒绝覆盖目标。"""
        async with self._db.transaction():
            await self._check(branch, expected)
            root = await self._root(expected)
            value = await self._lookup(root, source)
            if source == target or target.startswith(source + "/"):
                raise ValueError("Invalid move")
            root = await self._edit(
                root,
                [(_parts(source), "detach", None), (_parts(target), "move", value)],
            )
            return await self._publish(branch, root, [expected], "rename")

    async def diff(self, before: str, after: str) -> dict[str, list[str]]:
        """跳过相同子树，返回新增、移除和修改路径。"""
        result = {"added": [], "removed": [], "changed": []}

        async def walk(prefix, left, right):
            if left == right:
                return
            a, b = await self._tree(left), await self._tree(right)
            for name in sorted(a.keys() | b.keys()):
                x, y = a.get(name), b.get(name)
                if x == y:
                    continue
                path = prefix + name
                l = x[1] if x and x[0] == "d" else None
                r = y[1] if y and y[0] == "d" else None
                if not (l and r):
                    result[
                        "added" if not x else "removed" if not y else "changed"
                    ].append(path)
                await walk(path + "/", l, r)

        async with self._db.transaction():
            await walk("", await self._root(before), await self._root(after))
        return result

    async def _ancestors(self, version):
        graph = {}
        todo = [version]
        while todo:
            key = todo.pop()
            if key not in graph:
                graph[key] = (await self._db.fields(key, b"C"))[1]
                todo.extend(graph[key])
        return graph

    async def merge(
        self,
        branch: str,
        expected: str,
        source: str,
        resolutions: Mapping[str, Literal["ours", "theirs"]] | None = None,
        message: str = "merge",
    ) -> str:
        """按路径三方合并。冲突未全部解决时整个事务回滚。"""
        choices = dict(resolutions or {})
        conflicts = []

        async def combine(prefix, base, left, right):
            a, b, c = (
                await self._tree(base),
                await self._tree(left),
                await self._tree(right),
            )
            out = {}
            for name in sorted(a.keys() | b.keys() | c.keys()):
                path = prefix + name
                old, x, y = a.get(name), b.get(name), c.get(name)
                if x == y or y == old:
                    value = x
                elif x == old:
                    value = y
                elif x and y and x[0] == y[0] == "d" and (not old or old[0] == "d"):
                    value = [
                        "d",
                        await combine(path + "/", old and old[1], x[1], y[1]),
                        None,
                    ]
                else:
                    choice = choices.pop(path, None)
                    if choice not in ("ours", "theirs"):
                        conflicts.append(path)
                    value = x if choice == "ours" else y
                if value:
                    out[name] = value
            return await self._save(out)

        async with self._db.transaction():
            await self._check(branch, expected)
            left = await self._ancestors(expected)
            right = await self._ancestors(source)
            common = left.keys() & right.keys()
            bases = common - {p for k in common for p in left[k]}
            if len(bases) != 1:
                raise StoreConflict("No unique merge base")
            base = bases.pop()
            if base in (source, expected):
                if choices:
                    raise ValueError("Unused resolution")
                tip = expected if base == source else source
                await self._advance(branch, tip)
                return tip
            root = await combine(
                "",
                await self._root(base),
                await self._root(expected),
                await self._root(source),
            )
            if conflicts:
                raise StoreConflict("Merge conflict", conflicts)
            if choices:
                raise ValueError("Unused resolution")
            return await self._publish(branch, root, [expected, source], message)

    async def sync_to(
        self, destination: BestStore, version: str, branch: str, expected: str
    ) -> int:
        """向目标分支增量复制并快进。返回传输的逻辑对象数。"""
        target = destination._db
        async with target.transaction():
            await destination._check(branch, expected)
            known = {key for (key,) in await target.sql("SELECT id FROM best_objects")}
        # Never hold two database locks. Recheck the frontier after the transfer.
        payload = {}
        frontier = set()
        async with self._db.transaction():
            if expected not in await self._ancestors(version):
                raise StoreConflict("Non fast-forward")
            todo = [version]
            while todo:
                key = todo.pop()
                if key in known:
                    frontier.add(key)
                elif key not in payload:
                    payload[key] = await self._db.get(key)
                    todo.extend(links(payload[key]))
        async with target.transaction():
            await destination._check(branch, expected)
            for key in frontier:
                if not await target.row(key):
                    raise StoreConflict("Destination collected objects, retry")
            for raw in payload.values():
                await target.put(raw)
            await destination._advance(branch, version)
        return len(payload)

    async def gc(self) -> int:
        """从全部分支与保留点追溯，回收不可达对象，返回删除的元数据行数。"""
        return await self._db.collect()

    async def stats(self) -> dict[str, int]:
        """统计目录库中的对象、差量对象和引用数量。"""
        async with self._db.transaction():
            objects, deltas = (
                await self._db.sql("SELECT count(*),count(base) FROM best_objects")
            )[0]
            refs = (await self._db.sql("SELECT count(*) FROM best_refs"))[0][0]
            return {"objects": objects, "deltas": deltas, "refs": refs}
