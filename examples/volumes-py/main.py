import asyncio

from best_sandbox import (
    CompositeVolume,
    GeneratedVolume,
    ManifestVolume,
    MemoryVolume,
    OverlayVolume,
    Sandbox,
    SubVolume,
    local_backend,
)


async def main():
    source = MemoryVolume({"approved/amount": "21", "private": "hidden"})
    base = CompositeVolume(
        {
            "data": SubVolume(source, "approved"),
            "output": ManifestVolume({"report": (source, "approved/amount")}),
            "params": GeneratedVolume({"factor": lambda: "2"}),
        }
    )
    view = OverlayVolume(base)
    box = Sandbox.create(
        backend=local_backend(volume_mode="sync"), mounts={"/task": view}
    )
    try:
        async with box.spawn() as session:
            await session.bash(
                "echo $(( $(cat task/data/amount) * $(cat task/params/factor) )) > task/output/report"
            )
            print((await source.read("approved/amount")).decode())
            print((await session.vfs.read_file("/task/output/report")).strip())
    finally:
        await box.close()


asyncio.run(main())
