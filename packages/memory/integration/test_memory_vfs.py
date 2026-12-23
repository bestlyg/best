import asyncio
import json
from dataclasses import replace
from pathlib import Path

import pytest
from best_memory import (
    AccessContext,
    BestMemory,
    MemoryRecord,
    MemoryRef,
    MemoryViewVolume,
    Revision,
    Source,
    SourceRef,
    SpaceRef,
    VolumeMemoryFileStore,
)
from best_memory.plugins.views.contracts import DirectoryRef, Mount, ViewPlan
from best_memory.plugins.views.planning import StaticViewStrategy
from best_memory.ports import VersionConflict
from best_vfs import MemoryVolume, VirtualFileSystem, VolumeCapabilities

case = json.loads((Path(__file__).parents[1] / "contracts/lifecycle.json").read_text())
space = SpaceRef(case["tenant"], case["space"])
grant = AccessContext(space.tenant_id, case["principal"], {space}, {space})
event = Source(
    SourceRef(space, "inline", case["sourceId"], "1"), {}, "user", None, case["text"]
)
ref = MemoryRef(space, case["memoryId"], 1)
record = MemoryRecord(
    ref,
    "fact",
    case["title"],
    "project",
    "user",
    None,
    case["content"],
    sources=(event.ref,),
)
plan = StaticViewStrategy(
    ViewPlan((Mount("/notes", (DirectoryRef("sql-memory", space, "fact"),)),))
)


@pytest.mark.asyncio
async def test_lifecycle():
    files = VolumeMemoryFileStore(
        MemoryVolume(capabilities=VolumeCapabilities.read_write())
    )
    async with BestMemory(environ={}, views={"docs": plan}, files=files) as app:
        engine = app.engine
        receipt = await engine.observe(grant, space, [event])
        assert await engine.observe(grant, space, [event]) == receipt
        await engine.publish(grant, Revision(record, 0, "create"))
        assert (await engine.store.record(ref)).content is None
        assert not await engine.recall(grant.narrow([]), case["query"], 512)
        assert not await engine.recall(
            grant, case["query"], 512, allowed_refs=frozenset()
        )
        found = await engine.recall(grant, case["query"], 512)
        assert sorted(
            "source" if isinstance(e.ref, SourceRef) else "memory" for e in found
        ) == sorted(case["expectedBeforeWithdrawal"])
        view = MemoryViewVolume(await app.open_view("docs", grant, None))
        fs = VirtualFileSystem({"/knowledge": view})
        index = "/knowledge/notes/index.md"
        page = await fs.read_file(index)
        assert case["title"] in page
        [file] = [
            e.name for e in await fs.listdir("/knowledge/notes") if e.name != "index.md"
        ]
        assert await fs.read_file("/knowledge/notes/" + file) == case["expectedBody"]
        with pytest.raises(PermissionError):
            await view.commit("notes/x", b"x", version=None)
        with pytest.raises(ValueError):
            await view.read("notes/../x")
        with pytest.raises(ValueError):
            await view.read("notes/" + file, max_bytes=1)
        withdrawn = replace(
            event, ref=replace(event.ref, source_version="2"), text=None, withdrawn=True
        )
        with pytest.raises(VersionConflict):
            await engine.observe(
                grant,
                space,
                [withdrawn],
                expected_previous_versions={withdrawn.ref: "wrong"},
            )
        await engine.observe(
            grant, space, [withdrawn], expected_previous_versions={withdrawn.ref: "1"}
        )
        assert (
            list(await engine.recall(grant, case["query"], 512))
            == case["expectedAfterWithdrawal"]
        )
        assert case["title"] not in await fs.read_file(index)
        with pytest.raises(FileNotFoundError):
            await view.read("notes/" + file)


@pytest.mark.asyncio
async def test_content_addressed_body_integrity():
    volume = MemoryVolume(capabilities=VolumeCapabilities.read_write())
    store = VolumeMemoryFileStore(volume, max_bytes=4)
    a, b = await asyncio.gather(store.put_immutable("文"), store.put_immutable("文"))
    assert a == b
    assert await store.read(*a) == "文"
    with pytest.raises(ValueError):
        await store.put_immutable("中文")
    with pytest.raises(ValueError):
        await store.read("../" + a[0], a[1])
    await volume.commit(a[0], b"x", version=(await volume.stat(a[0])).version)
    with pytest.raises(ValueError, match="digest"):
        await store.put_immutable("文")


@pytest.mark.asyncio
async def test_native_engines_exchange_bodies_and_derive_the_same_identity(tmp_path):
    from best_memory import create_memory
    from best_vfs import DirectoryVolume

    files = VolumeMemoryFileStore(
        DirectoryVolume(tmp_path, capabilities=VolumeCapabilities(create=True))
    )
    body = "\ufeffPython → Node 🧭\r\n" + case["content"]
    key, digest = await files.put_immutable(body)
    child = await asyncio.create_subprocess_exec(
        "node",
        str(Path(__file__).with_name("exchange.mjs")),
        str(tmp_path),
        key,
        digest,
        json.dumps(case),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    out, err = await asyncio.wait_for(child.communicate(), timeout=30)
    assert child.returncode == 0, err.decode()
    actual = json.loads(out)
    assert actual.pop("duplicate") == [key, digest]
    assert await files.read(*actual.pop("nodeBody")) == "Node → Python\n" + body
    async with create_memory(formation=True) as engine:
        receipt, episode = await engine.observe(grant, space, [event])
        item = await engine.read_evidence(grant, episode.ref)
        assert actual == {
            "sourceOp": receipt.operation_id,
            "sourceSeq": receipt.seq,
            "episodeId": episode.ref.memory_id,
            "episodeSeq": episode.seq,
            "episodeText": item.text,
        }


@pytest.mark.asyncio
async def test_shared_toml_precedence():
    path = Path(__file__).parents[1] / "contracts/offline.toml"
    env = {
        "BEST_MEMORY_CONFIG": '{"connections":{"inline":{"policy":{"index_content":false}}}}'
    }
    config = {"connections": {"inline": {"policy": {"index_content": True}}}}
    async with BestMemory(config, config_file=path, environ=env) as app:
        assert app.config.connections[0].policy.index_content
        assert isinstance(app.engine.files, VolumeMemoryFileStore)
        receipts = await app.engine.observe(grant, space, [event])
        assert len(receipts) == 2
        assert (await app.engine.read_evidence(grant, receipts[-1].ref)).text == case[
            "text"
        ]
    async with BestMemory(config_file=path, environ=env) as app:
        assert not app.config.connections[0].policy.index_content
