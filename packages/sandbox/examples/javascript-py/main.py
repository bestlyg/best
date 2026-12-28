"""Pass a file from Bash through Node.js to Python in one session."""

import asyncio

from best_sandbox import Sandbox
from best_vfs import MemoryVolume, VolumeCapabilities


async def main():
    box = Sandbox.create(runtimes=["bash", "python", "js"])
    try:
        async with box.spawn(
            mounts={
                "/workspace": MemoryVolume(capabilities=VolumeCapabilities.read_write())
            }
        ) as s:
            first = await s.bash("echo 15 > workspace/value")
            if first.exit_code:
                raise RuntimeError(first.stderr)
            result = await s.js(
                """
                import { readFile, writeFile } from "node:fs/promises"
                const n = Number(await readFile("workspace/value", "utf8"))
                await writeFile("workspace/total", String(n * Number(process.env.FACTOR)))
                """,
                env={"FACTOR": "2"},
            )
            if result.exit_code:
                raise RuntimeError(result.stderr)
            last = await s.run("python", "print(open('workspace/total').read())")
            if last.exit_code:
                raise RuntimeError(last.stderr)
            print(last.stdout.strip())
    finally:
        await box.close()


asyncio.run(main())
