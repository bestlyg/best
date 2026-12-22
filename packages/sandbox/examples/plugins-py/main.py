"""Combine an ordinary JSON logger and a lifecycle-specific metrics hook."""

import asyncio
import io
import json
import logging
from collections import Counter

from best_sandbox import (
    ExecutionEndEvent,
    ExecutionResources,
    MemoryVolume,
    Sandbox,
    SandboxPlugin,
    logger_plugin,
)


async def main():
    stream = io.StringIO()
    log = logging.getLogger("sandbox")
    log.setLevel(logging.INFO)
    log.addHandler(logging.StreamHandler(stream))
    counts: Counter[str] = Counter()

    def count(event: ExecutionEndEvent) -> None:
        counts[event.status] += 1

    async def prepare(scope):
        return ExecutionResources(
            mounts={"/input": MemoryVolume({"value.txt": "42"})},
            env={"SOURCE": "input/value.txt"},
        )

    box = Sandbox.create(
        plugins=[
            SandboxPlugin(on_before_execute=prepare),
            logger_plugin(log),
            SandboxPlugin(name="metrics", on_execution_end=count),
        ]
    )
    try:
        async with box.spawn() as session:
            result = await session.bash('cat "$SOURCE"', call_id="demo")
            assert session.last_sync.complete
            assert result.stdout.strip() == "42"
    finally:
        await box.close()

    logs = [json.loads(line) for line in stream.getvalue().splitlines()]
    assert logs[-1]["op"] == "session.close"
    end = next(e for e in logs if e["op"] == "execution.end")
    assert end["callId"] == "demo" and end["elapsedMs"] >= 0
    print("plugins", counts["succeeded"], end["status"])


asyncio.run(main())
