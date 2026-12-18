"""Exercise a wheel installed without any extras in an isolated uv environment."""

import asyncio
from importlib.util import find_spec

from best_sandbox import (
    HttpVolume,
    LinuxSandboxBackend,
    MemoryVolume,
    VirtualFileSystem,
)
from best_sandbox.backends import diagnose_backend
from best_sandbox.testing import check_volume_contract


async def main():
    for package in ("httpx", "fsspec", "opendal", "opentelemetry", "e2b"):
        assert find_spec(package) is None, package
    report = diagnose_backend(LinuxSandboxBackend(volume_mode="sync"))
    assert "bwrap" in report["passed"] + report["missing"]
    await check_volume_contract(MemoryVolume({"sample.txt": "sample"}))
    vfs = VirtualFileSystem({"/src": MemoryVolume({"test": "ok"})})
    assert await vfs.read_file("/src/test") == "ok"
    data = HttpVolume({"test": "https://example.invalid/test"})
    assert (await data.listdir(""))[0].name == "test"
    try:
        await data.stat("test")
    except ImportError as exc:
        assert "uv add 'best-sandbox[http]'" in str(exc)
    else:
        raise AssertionError("Expected HttpVolume to require its HTTP extra")


if __name__ == "__main__":
    asyncio.run(main())
