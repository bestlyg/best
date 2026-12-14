"""Pi Agent Core tools scoped to one caller-owned session."""

import asyncio
import json
from typing import Literal

from pi_agent_core import AgentTool, AgentToolResult, AgentToolSchema, TextContent

from ._harness import execute
from .core import SandboxSession


def sandbox_tools(
    session: SandboxSession, *, timeout: float = 30, max_output_bytes: int = 65536
) -> list[AgentTool]:
    """Bind Bash and Python tools to an existing session. Keep it open for the entire agent run."""

    def build(kind: Literal["bash", "python"]) -> AgentTool:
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

        return AgentTool(
            name=f"sandbox_{kind}",
            label=f"Sandbox {kind}",
            description=f"Run {kind} code in this session. Use relative paths under workspace/ for files.",
            parameters=AgentToolSchema(
                properties={"code": {"type": "string", "minLength": 1}},
                required=["code"],
            ),
            execute=run,
        )

    return [build("bash"), build("python")]
