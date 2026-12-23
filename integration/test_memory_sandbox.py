"""An application can compose the packages without adding a dependency between siblings."""

import json
from pathlib import Path

import pytest

from best_memory import (
    AccessContext,
    BestMemory,
    MemoryViewVolume,
    Source,
    SourceRef,
    SpaceRef,
)
from best_memory.plugins.views.contracts import DirectoryRef, Mount, ViewPlan
from best_memory.plugins.views.planning import StaticViewStrategy
from best_sandbox import Sandbox
from best_vfs import MemoryVolume, UnionVolume, VirtualFileSystem


@pytest.mark.asyncio
async def test_sandbox_reads_current_granted_memory_through_a_regular_volume():
    space, other = SpaceRef("t", "private"), SpaceRef("t", "team")
    writer = AccessContext("t", "author", {space, other}, {space, other})
    plan = StaticViewStrategy(
        ViewPlan(
            (
                Mount(
                    "/notes",
                    tuple(
                        DirectoryRef("sql-memory", s, "episode") for s in (space, other)
                    ),
                ),
            )
        )
    )
    async with BestMemory(preset="advanced", views={"docs": plan}, environ={}) as app:
        for target in (space, other):
            source = Source(
                SourceRef(target, "inline", "x", "1"), {}, "user", None, target.space_id
            )
            await app.engine.observe(writer, target, [source], processors=["episodes"])
        view = await app.open_view("docs", writer.narrow({space}), None)
        files = UnionVolume(
            {
                "notes": MemoryViewVolume(view),
                "guide": MemoryVolume({"guide.md": "Host guide"}),
            }
        )
        box = Sandbox.create(vfs=VirtualFileSystem({"/context": files}))
        try:
            async with box.spawn() as session:
                assert await session.vfs.read_file("/context/guide.md") == "Host guide"
                [entry] = [
                    item
                    for item in await session.vfs.listdir("/context/notes")
                    if item.name != "index.md"
                ]
                path = "/context/notes/" + entry.name
                assert (await session.vfs.read_file(path)).endswith("\nprivate\n")
                with pytest.raises(PermissionError):
                    await session.vfs.write_file(path, "override")
                await app.engine.observe(
                    writer,
                    space,
                    [
                        Source(
                            SourceRef(space, "inline", "x", "2"),
                            {},
                            "user",
                            None,
                            withdrawn=True,
                        )
                    ],
                )
                assert [
                    item.name for item in await session.vfs.listdir("/context/notes")
                ] == ["index.md"]
        finally:
            await box.close()


def test_memory_sdks_depend_on_vfs_without_importing_sandbox():
    import tomllib

    root = Path(__file__).resolve().parents[1] / "packages/memory"
    node = json.loads((root / "typescript/package.json").read_text())
    python = tomllib.loads((root / "python/pyproject.toml").read_text())
    assert "best-vfs" in node["dependencies"]
    assert any(dep.startswith("best-vfs") for dep in python["project"]["dependencies"])
    for directory, suffix in [("typescript/src", ".mts"), ("python/src", ".py")]:
        for path in (root / directory).rglob("*" + suffix):
            source = path.read_text()
            assert "best_sandbox" not in source and "best-sandbox" not in source, path
