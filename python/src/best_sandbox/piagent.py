"""Pi Agent Core tools scoped to one caller-owned session."""

import asyncio
import json
from contextlib import contextmanager
from typing import Literal

from pi_agent_core import (
    Agent,
    AgentTool,
    AgentToolResult,
    AgentToolSchema,
    TextContent,
)

from ._harness import execute
from .core import SandboxSession


def sandbox_tools(
    session: SandboxSession, *, timeout: float = 30, max_output_bytes: int = 65536
) -> list[AgentTool]:
    """Bind the enabled runtime tools to an existing session. Keep it open for the entire agent run."""

    def build(kind: Literal["bash", "python", "js", "ts"]) -> AgentTool:
        async def run(tool_call_id, params, cancel_event=None, on_update=None):
            if cancel_event is not None and cancel_event.is_set():
                raise asyncio.CancelledError
            job = asyncio.create_task(
                execute(
                    session,
                    kind,
                    params.get("code"),
                    timeout,
                    max_output_bytes,
                    tool_call_id,
                )
            )
            tasks = [job]
            try:
                if cancel_event is not None:
                    stop = asyncio.create_task(cancel_event.wait())
                    tasks.append(stop)
                    done, _ = await asyncio.wait(
                        tasks, return_when=asyncio.FIRST_COMPLETED
                    )
                    if stop in done and job not in done:
                        raise asyncio.CancelledError
                details = await job
            finally:
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
            text = json.dumps(details, ensure_ascii=False)
            if details["exit_code"]:
                raise RuntimeError(text)
            return AgentToolResult(content=[TextContent(text=text)], details=details)

        language = {
            "js": "Node.js ES module",
            "ts": "TypeScript with erasable types on Node.js",
        }.get(kind, kind)
        return AgentTool(
            name=f"sandbox_{kind}",
            label=f"Sandbox {kind}",
            description=f"Run {language} code in this session. Use relative paths under workspace/ for files.",
            parameters=AgentToolSchema(
                properties={"code": {"type": "string", "minLength": 1}},
                required=["code"],
            ),
            execute=run,
        )

    return [build(kind) for kind in session.runtimes]


@contextmanager
def attach_sandbox_tools(
    agent: Agent,
    session: SandboxSession,
    *,
    timeout: float = 30,
    max_output_bytes: int = 65536,
):
    """Temporarily extend a Pi agent, preserving unrelated tools on entry and exit."""
    tools = sandbox_tools(session, timeout=timeout, max_output_bytes=max_output_bytes)
    if {tool.name for tool in tools}.intersection(
        tool.name for tool in agent.state.tools
    ):
        raise ValueError("Sandbox tools already registered")
    agent.set_tools([*agent.state.tools, *tools])
    try:
        yield tools
    finally:
        agent.set_tools(
            [
                tool
                for tool in agent.state.tools
                if all(tool is not item for item in tools)
            ]
        )
