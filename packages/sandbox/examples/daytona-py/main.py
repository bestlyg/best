"""A single, fixed copy job. --live allocates a billable Daytona sandbox."""

import argparse
import asyncio
import os

from best_sandbox import (
    MemoryVolume,
    Sandbox,
    SyncBackend,
    SyncRequest,
    SyncResult,
    VolumeCapabilities,
)
from daytona import AsyncDaytona, DaytonaConfig

CODE = "cp /assets/orders.csv /workspace/report.csv"


async def copy_in_daytona(data: bytes, timeout: float) -> bytes:
    config = DaytonaConfig(api_key=os.environ["DAYTONA_API_KEY"])
    async with AsyncDaytona(config) as client:
        api = client.v2
        remote = await api.create(
            os.environ["BEST_DAYTONA_IMAGE"],
            network_policy={"block_all": True},
            wait_seconds=0,
        )
        try:
            await remote.wait(timeout=60)
            await remote.fs.write_bytes("/tmp/bs-orders.csv", data)
            result = await remote.exec(
                "cp /tmp/bs-orders.csv /tmp/bs-report.csv",
                execution_timeout=timeout,
                timeout=timeout + 5,
            )
            if result.exit_code != 0:
                raise RuntimeError("Daytona copy failed")
            return await remote.fs.read_bytes(
                "/tmp/bs-report.csv", max_response_bytes=1024
            )
        finally:
            await api.delete(remote)


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    live = parser.parse_args().live

    async def execute(job: SyncRequest) -> SyncResult:
        if (
            job.kind != "bash"
            or job.code != CODE
            or job.entry
            or job.argv
            or job.stdin
            or job.cwd
        ):
            raise ValueError("Unsupported job")
        data = job.files["/assets/orders.csv"]
        if data is None or len(data) > 1024:
            raise ValueError("Expected a small file")
        output = await copy_in_daytona(data, job.timeout) if live else data
        return SyncResult(exit_code=0, files={"/workspace/report.csv": output})

    box = Sandbox.create(
        backend=SyncBackend(execute),
        mounts={"/assets": MemoryVolume({"orders.csv": "orders,42"})},
        runtimes=["bash"],
    )
    try:
        async with box.spawn(
            mounts={
                "/workspace": MemoryVolume(capabilities=VolumeCapabilities.read_write())
            }
        ) as session:
            await session.bash(CODE, timeout=120)
            print(await session.vfs.read_file("/workspace/report.csv"))
    finally:
        await box.close()


if __name__ == "__main__":
    asyncio.run(main())
