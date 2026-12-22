"""The host owns the RxPY subject, subscription and cleanup."""

import asyncio

from best_sandbox import ExecutionEndEvent, Sandbox, SandboxEvent, SandboxPlugin
from reactivex import operators as ops
from reactivex.subject import Subject


async def main():
    events: Subject[SandboxEvent] = Subject()
    failures: list[ExecutionEndEvent] = []
    subscription = events.pipe(
        ops.filter(lambda e: isinstance(e, ExecutionEndEvent) and e.status == "failed")
    ).subscribe(failures.append)
    box = Sandbox.create(plugins=[SandboxPlugin(name="rxpy", on_event=events.on_next)])
    try:
        async with box.spawn() as session:
            await session.bash("true", call_id="ok")
            await session.bash("exit 7", call_id="bad")
    finally:
        await box.close()
        events.on_completed()
        subscription.dispose()
        events.dispose()
    assert [event.call_id for event in failures] == ["bad"]
    print("reactive", len(failures), failures[0].status)


asyncio.run(main())
