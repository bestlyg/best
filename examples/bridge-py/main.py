import asyncio

from best_sandbox import (
    MemoryVolume,
    Sandbox,
    SyncBackend,
    SyncRequest,
    SyncResult,
    VolumeCapabilities,
)


async def execute(job: SyncRequest) -> SyncResult:
    # A fixed test double for an isolated job service. Never eval arbitrary input here.
    if job.kind != "bash" or job.code != "cp /assets/orders.csv /workspace/report.csv":
        raise ValueError("Unsupported job")
    data = job.files["/assets/orders.csv"]
    return SyncResult(exit_code=0, files={"/workspace/report.csv": data})


async def main():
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
            await session.bash("cp /assets/orders.csv /workspace/report.csv")
            print(await session.vfs.read_file("/workspace/report.csv"))
    finally:
        await box.close()


if __name__ == "__main__":
    asyncio.run(main())
