"""Private execution process for the DSH example. One process owns one session."""

import asyncio
import json
import sys
from dataclasses import asdict

from best_sandbox import Sandbox
from best_vfs import MemoryVolume, VolumeCapabilities


async def main():
    box = Sandbox.create()
    try:
        async with box.spawn(
            mounts={
                "/workspace": MemoryVolume(capabilities=VolumeCapabilities.read_write())
            }
        ) as session:
            execute = session.bind_runtime("bash", timeout=10)
            if sys.argv[1:] == ["--stdio"]:
                for line in sys.stdin:
                    request = json.loads(line)
                    result = await execute(
                        request["command"], call_id=request["callId"]
                    )
                    print(json.dumps(asdict(result)), flush=True)
                return

            first = await execute("echo 21 > workspace/value", call_id="one")
            assert first.exit_code == 0, first
            second = await execute(
                "echo $((2 * $(cat workspace/value)))", call_id="two"
            )
            assert second.exit_code == 0 and second.stdout.strip() == "42", second
            print("DSH Python", second.stdout.strip())
    finally:
        await box.close()


asyncio.run(main())
