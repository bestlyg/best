"""A fixed file-copy service. No shell or model-provided command runs on the host."""

import asyncio
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from best_sandbox import (
    BackendExecution,
    MemoryVolume,
    Sandbox,
    SandboxBackend,
    SessionScope,
    VolumeCapabilities,
)
from best_sandbox.backends import collect_files, stage_files

COPY = "cp workspace/input.txt workspace/report.txt"


class CopyExecution(BackendExecution):
    def __init__(self, scope: SessionScope):
        super().__init__(scope.sandbox_id)
        self.limits = scope.limits
        self.directory = TemporaryDirectory()

    async def run(self, frame, dispatch):
        mount = frame["mounts"]["workspace"]
        if (
            frame["kind"] != "bash"
            or frame["code"] != COPY
            or mount["mode"] != "sync"
            or not mount["writable"]
        ):
            raise ValueError("Unsupported job")
        with TemporaryDirectory(dir=self.directory.name) as temp:
            root = Path(temp)
            await stage_files(root, mount["files"], self.limits)
            copyfile(root / "input.txt", root / "report.txt")
            files = await collect_files(root, self.limits)
        return {
            "exitCode": 0,
            "stdout": "",
            "stderr": "",
            "trees": {"workspace": files},
        }

    async def close(self):
        self.directory.cleanup()


class CopyBackend(SandboxBackend):
    name = "copy"

    async def open(self, scope: SessionScope) -> BackendExecution:
        return CopyExecution(scope)


async def main():
    box = Sandbox.create(backend=CopyBackend(), runtimes=["bash"])
    try:
        async with box.spawn(
            mounts={
                "/workspace": MemoryVolume(capabilities=VolumeCapabilities.read_write())
            }
        ) as session:
            await session.vfs.write_file("/workspace/input.txt", "report,42")
            await session.bash(COPY)
            print(await session.vfs.read_file("/workspace/report.txt"))
    finally:
        await box.close()


if __name__ == "__main__":
    asyncio.run(main())
