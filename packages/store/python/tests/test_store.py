import asyncio
import hashlib
import json
from pathlib import Path

import pytest
from best_store import BestStore, DiskBlobs, StoreConflict
from best_store._objects import split

pytestmark = pytest.mark.asyncio


async def test_portable_blocks_and_incremental_sync(tmp_path):
    fixture = json.loads((Path(__file__).parents[2] / "contracts/v1.json").read_text())
    data = b"".join(hashlib.sha256(str(i).encode()).digest() for i in range(6000))
    assert [len(x) for x in split(data)] == fixture["chunks"]
    store = await BestStore.open(tmp_path / "db", blobs=DiskBlobs(tmp_path / "blocks"))
    dest = await BestStore.open()
    try:
        root = await store.head()
        assert root == fixture["initial"]
        base = await store.commit(
            "main",
            root,
            {"🤖/a": data, "目录/\ue000": "书", "目录/𐀀": "📚", "empty": b""},
            "初稿",
        )
        assert base == fixture["base"]
        first = await store.sync_to(dest, base, "main", root)
        new = await store.commit("main", base, {"🤖/a": b"!" + data[1:]}, "edit")
        assert new == fixture["changed"]
        assert (await store.stats())["deltas"] == 1
        assert await store.read(new, "🤖/a", 15420, 40) == data[15420:15460]
        assert await store.read(new, "🤖/a", 999999, 10) == b""
        assert 0 < await store.sync_to(dest, new, "main", base) < first
        assert await store.sync_to(dest, new, "main", new) == 0
        assert await dest.read(new, "🤖/a") == b"!" + data[1:]
        with pytest.raises(StoreConflict):
            await store.sync_to(dest, base, "main", new)
        assert await dest.head() == new
        await store.gc()
        assert await store.read(base, "🤖/a") == data
        assert await store.read(new, "empty") == b""
    finally:
        await store.close()
        await dest.close()


async def test_concurrency_and_merge(tmp_path):
    s = await BestStore.open(tmp_path / "db")
    peer = await BestStore.open(tmp_path / "db")
    try:
        root = await s.head()
        results = await asyncio.gather(
            *(
                db.commit("main", root, {"a": val})
                for db, val in [(s, "left"), (peer, "right")]
            ),
            return_exceptions=True,
        )
        assert sum(isinstance(e, StoreConflict) for e in results) == 1
        base = await s.head()
        await s.fork("agent/1", base)
        current = await s.commit("main", base, {"a": None, "b/ours": "b"})
        other = await peer.commit("agent/1", base, {"a": "new", "b/theirs": "c"})
        before = await s.stats()
        with pytest.raises(StoreConflict) as error:
            await s.merge("main", current, other)
        assert error.value.paths == ["a"]
        assert await s.stats() == before
        assert await s.head() == current
        tip = await s.merge("main", current, other, {"a": "ours"})
        assert (await s.describe(tip))["parents"] == [current, other]
        assert (await s.diff(current, tip)) == {
            "added": ["b/theirs"],
            "removed": [],
            "changed": [],
        }
        assert await s.merge("main", tip, other) == tip
        assert await s.merge("agent/1", other, tip) == tip
        for bad in ("../p", "/root", "a//b", "a\\b", "x\0"):
            with pytest.raises(ValueError):
                await s.commit("main", tip, {"0": "first", bad: "bad"})
        assert await s.head() == tip
    finally:
        await s.close()
        await peer.close()


async def test_blobs_pins_and_corruption(tmp_path):
    blobs = DiskBlobs(tmp_path / "blocks")
    s = await BestStore.open(tmp_path / "db", blobs=blobs)
    root = await s.head()
    await s.fork("tmp", root)
    old = await s.commit("tmp", root, {"file": "hello"})
    await s.pin("audit", old)
    await s.delete_branch("tmp", old)
    assert await s.gc() == 0
    assert await s.read(old, "file") == b"hello"
    obj = next((tmp_path / "blocks").glob("*/*"))
    obj.write_bytes(b"rBbroken")
    with pytest.raises(ValueError, match="digest"):
        await s.read(old, "file")
    with pytest.raises(StoreConflict):
        await s.unpin("audit", root)
    await s.unpin("audit", old)
    assert await s.gc() == 4
    assert not obj.exists()
    with pytest.raises(KeyError):
        await s.read(old, "file")
    await s.close()
    with pytest.raises(ValueError):
        await BestStore.open(tmp_path / "db")
    with pytest.raises(ValueError):
        await blobs.read("../other")


async def test_batch_sharing_and_failure_before_publish(tmp_path):
    class FailAfterWrite(DiskBlobs):
        failing = False

        async def write(self, key, data):
            await super().write(key, data)
            if self.failing:
                raise OSError("Simulated interruption")

    blocks = FailAfterWrite(tmp_path / "blocks")
    store = await BestStore.open(tmp_path / "db", blobs=blocks)
    try:
        files = {f"reports/{i}": "shared" for i in range(1000)}
        tip = await store.commit("main", await store.head(), files)
        # Empty tree and initial commit, then one block, file, child tree, root and commit.
        assert (await store.stats())["objects"] == 7
        assert len(await store.list(tip, "reports")) == 1000
        assert len(list(blocks.root.glob("*/*"))) == 1
        blocks.failing = True
        with pytest.raises(OSError, match="Simulated"):
            await store.commit("main", tip, {"reports/0": "changed"})
        assert await store.head() == tip
        assert await store.read(tip, "reports/0") == b"shared"
        assert len(list(blocks.root.glob("*/*"))) == 2
        assert await store.gc() == 0
        assert len(list(blocks.root.glob("*/*"))) == 1
    finally:
        await store.close()
