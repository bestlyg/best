import asyncio
import json
import time
from dataclasses import FrozenInstanceError

import best_sandbox as b
import pytest


class Handle:
    instance_id = "provider-1"

    async def run(self, frame, dispatch):
        if frame["code"] == "timeout":
            await asyncio.sleep(frame["timeout"])
            return {"exitCode": 124, "timedOut": True}
        if frame["code"] == "slow":
            await asyncio.sleep(10)
        return {
            "exitCode": 7 if frame["code"] == "fail" else 0,
            "stdout": "private output",
        }

    async def close(self):
        pass


async def open_backend(scope):
    return Handle()


@pytest.mark.asyncio
async def test_plugin_order_event_types_and_log_contract():
    trace, events, lines, visibility = [], [], [], []

    def broken(event):
        trace.append("first")
        if event.op == "execution.start":
            raise asyncio.CancelledError()
        raise ValueError()

    def specific(event):
        trace.append(event.op)
        events.append(event)
        visibility.append(box.get(event.sandbox_id) is not None)
        event.backend = "changed"

    class Log:
        def info(self, message):
            trace.append("last")
            lines.append(json.loads(message))

    plugins = [
        b.SandboxPlugin(
            on_event=broken,
            on_session_open=specific,
            on_execution_start=specific,
            on_instance_open=specific,
            on_execution_end=specific,
            on_session_close=specific,
        ),
        b.logger_plugin(Log()),
    ]
    box = b.Sandbox.create(
        backend=b.SandboxBackend.create(name="custom", open=open_backend),
        plugins=plugins,
    )
    plugins.clear()
    async with box.spawn() as s:
        result = await s.bash("private input", call_id="one", env={"SECRET": "hidden"})
        assert result.exit_code == 0
    await box.close()
    assert [type(e) for e in events] == [
        b.SessionOpenEvent,
        b.ExecutionStartEvent,
        b.InstanceOpenEvent,
        b.ExecutionEndEvent,
        b.SessionCloseEvent,
    ]
    assert trace == [item for e in events for item in ("first", e.op, "last")]
    assert visibility == [True, True, True, True, False]
    assert [line["op"] for line in lines] == [
        "session.open",
        "execution.start",
        "instance.open",
        "execution.end",
        "session.close",
    ]
    assert all(
        line["sandboxId"] == s.sandbox_id and line["backend"] == "custom"
        for line in lines
    )
    assert lines[1]["kind"] == "bash" and lines[1]["callId"] == "one"
    assert lines[2]["instanceId"] == "provider-1"
    assert lines[3]["status"] == "succeeded" and lines[3]["elapsedMs"] >= 0
    assert not any(secret in str(lines) for secret in ("private", "hidden", "SECRET"))
    with pytest.raises(FrozenInstanceError):
        events[0].backend = "changed"


@pytest.mark.asyncio
async def test_plugin_terminal_states_and_start_hook_time():
    events = []

    def delay(event):
        if event.call_id == "slow-hook":
            time.sleep(0.025)

    box = b.Sandbox.create(
        backend=b.SandboxBackend.create(name="custom", open=open_backend),
        plugins=[b.SandboxPlugin(on_event=events.append, on_execution_start=delay)],
    )
    async with box.spawn(defer_compute=False) as s:
        await s.bash("fail", call_id="slow-hook")
        await s.bash("timeout", timeout=0.02, call_id="timeout")
        pending = asyncio.create_task(s.bash("slow", call_id="stop"))
        await asyncio.sleep(0)
        assert await s.cancel("stop")
        with pytest.raises(asyncio.CancelledError):
            await pending
    async with box.spawn() as other:
        await other.vfs.listdir("/")
    await box.close()
    ends = [e for e in events if e.op == "execution.end"]
    assert [(e.call_id, e.status) for e in ends] == [
        ("slow-hook", "failed"),
        ("timeout", "timed_out"),
        ("stop", "cancelled"),
    ]
    assert ends[0].elapsed_ms >= 20
    assert [e.op for e in events[:2]] == ["session.open", "instance.open"]
    assert [e.op for e in events if e.sandbox_id == other.sandbox_id] == [
        "session.open",
        "session.close",
    ]


@pytest.mark.asyncio
async def test_plugin_cleanup_on_failed_open():
    async def fail(scope):
        raise RuntimeError("cannot open")

    events = []
    box = b.Sandbox.create(
        backend=b.SandboxBackend.create(name="custom", open=fail),
        plugins=[b.SandboxPlugin(on_event=events.append)],
    )
    with pytest.raises(RuntimeError, match="cannot open"):
        async with box.spawn(defer_compute=False):
            pytest.fail("unexpected session")
    assert [e.op for e in events] == ["session.open", "session.close"]
    assert not box.list()
    await box.close()


def test_invalid_plugins():
    class AsyncLog:
        async def info(self, message):
            pass

    for invalid in (object(), AsyncLog()):
        with pytest.raises(TypeError, match="logger.info"):
            b.logger_plugin(invalid)
    for invalid in (
        object(),
        b.SandboxPlugin(name="empty"),
        b.SandboxPlugin(on_event=42),
        b.SandboxPlugin(on_event=open_backend),
    ):
        with pytest.raises(TypeError):
            b.Sandbox.create(plugins=[invalid])
