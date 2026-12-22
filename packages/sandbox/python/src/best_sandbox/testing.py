from __future__ import annotations

import asyncio

from .backends import SandboxBackend
from .core import Sandbox
from .vfs import VirtualFileSystem
from .volumes import MemoryVolume, Volume, VolumeCapabilities


def _check(ok, message):
    if not ok:
        raise AssertionError(message)


async def check_volume_contract(volume: Volume, *, writable: bool = False) -> None:
    """Check a disposable volume containing only sample.txt with the six bytes sample."""
    fs = VirtualFileSystem({"/input": volume})
    entries = await fs.listdir("/input")
    _check(
        [(e.name, e.type) for e in entries] == [("sample.txt", "file")],
        "Expected only sample.txt",
    )
    name = "sample.txt"
    _check(entries[0].size in (None, 6), "Wrong listing size")
    _check(await fs.read_file("/input/sample.txt") == "sample", "Wrong content")
    _check((await volume.stat(name)).size == 6, "Wrong stat size")
    _check(await volume.read_range(name, 1, 3) == b"amp", "Wrong range")
    try:
        await volume.read(name, max_bytes=5)
    except (OSError, ValueError):
        pass
    else:
        raise AssertionError("Missing read limit")
    if not writable:
        return
    first = await volume.commit("probe", b"0", version=None)
    _check(bool(first), "Missing version")
    try:
        results = await asyncio.gather(
            *(volume.commit("probe", data, version=first) for data in (b"a", b"b")),
            return_exceptions=True,
        )
        versions = [r for r in results if isinstance(r, str)]
        _check(
            len(versions) == 1 and versions[0] == (await volume.stat("probe")).version,
            "Expected one versioned update",
        )
        _check(
            await volume.read("probe", max_bytes=1) in (b"a", b"b"),
            "Wrong committed content",
        )
    finally:
        await volume.unlink("probe")


async def check_backend_contract(backend: SandboxBackend) -> None:
    """Run two Bash calls against a disposable backend, then close it."""
    box = Sandbox.create(backend=backend, runtimes=["bash"])
    try:
        async with box.spawn(
            mounts={
                "/output": MemoryVolume(capabilities=VolumeCapabilities.read_write())
            }
        ) as session:
            path = "/output/contract.txt"
            result = await session.bash('printf ok > "output/contract.txt"')
            _check(
                result.exit_code == 0 and await session.vfs.read_file(path) == "ok",
                "Missing successful write",
            )
            failed = await session.bash('printf bad > "output/contract.txt"; exit 7')
            _check(
                failed.exit_code == 7 and await session.vfs.read_file(path) == "ok",
                "Expected failed writes to remain staged",
            )
        _check(not box.list(), "Session not released")
    finally:
        await box.close()
