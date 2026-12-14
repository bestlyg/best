"""Run against the backend selected in an explicit local, trusted TOML file."""

import asyncio
import sys

from best_sandbox import MemoryVolume, Mount, SandboxConfig


async def main():
    box = SandboxConfig.from_file(sys.argv[1]).create(
        mounts=[Mount("/input", MemoryVolume({"value": "21"}))]
    )
    try:
        async with box.spawn() as s:
            assert s.instance_id is None
            r = await s.bash("cat input/value > workspace/x")
            if r.exit_code:
                raise RuntimeError(r.stderr)
            result = await s.python("print(2*int(open('workspace/x').read()))")
            assert result.exit_code == 0 and result.stdout.strip() == "42", result
        async with box.spawn() as s:
            assert s.instance_id is None
            assert "x" not in await s.listdir("/workspace")
        print(box.backend.name, "ok")
    finally:
        await box.close()


asyncio.run(main())
