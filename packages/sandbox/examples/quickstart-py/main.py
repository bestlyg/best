import asyncio

from best_sandbox import (
    Command,
    MemoryVolume,
    Sandbox,
    VolumeCapabilities,
    local_backend,
)
from pydantic import BaseModel, RootModel

Text = RootModel[str]


class NoArgs(BaseModel, extra="forbid"):
    pass


async def main():
    box = Sandbox.create(
        backend=local_backend(volume_mode="sync"),
        mounts={"/input": MemoryVolume({"numbers.txt": "2\n3\n5\n"})},
        commands=[
            Command(
                "job_label",
                input=NoArgs,
                output=Text,
                handler=lambda scope, _: Text(scope.execution_id + "\n"),
            )
        ],
    )
    async with box.spawn(
        mounts={
            "/workspace": MemoryVolume(capabilities=VolumeCapabilities.read_write())
        },
        execution_id="report-1",
    ) as session:
        result = await session.bash("job_label > workspace/report.txt")
        if result.exit_code:
            raise RuntimeError(result.stderr)
        result = await session.python("""
total = sum(int(line) for line in open('input/numbers.txt'))
with open('workspace/report.txt', 'a') as f:
    print(total, file=f)
""")
        if result.exit_code:
            raise RuntimeError(result.stderr)
        print(await session.vfs.read_file("/workspace/report.txt"), end="")
    await box.close()


asyncio.run(main())
