"""Keep the application's Pi tool contract while replacing its execution backend."""

import asyncio
from dataclasses import asdict

from best_sandbox import RuntimeExecutor, Sandbox
from best_vfs import MemoryVolume, VolumeCapabilities
from pi_agent_core import (
    Agent,
    AgentTool,
    AgentToolResult,
    AgentToolSchema,
    TextContent,
)


def bash_tool(execute: RuntimeExecutor) -> AgentTool:
    async def run(tool_call_id, params, cancel_event=None, on_update=None):
        result = await execute(
            params["command"], call_id=tool_call_id, cancel_event=cancel_event
        )
        if result.exit_code:
            raise RuntimeError(result.stderr or f"Exit {result.exit_code}")
        return AgentToolResult(
            content=[TextContent(text=result.stdout)], details=asdict(result)
        )

    return AgentTool(
        name="bash",
        label="Bash",
        description="Run a shell command and return its output.",
        parameters=AgentToolSchema(
            properties={"command": {"type": "string", "minLength": 1}},
            required=["command"],
        ),
        execute=run,
    )


async def main():
    box = Sandbox.create()
    try:
        async with box.spawn(
            mounts={
                "/workspace": MemoryVolume(capabilities=VolumeCapabilities.read_write())
            }
        ) as session:
            agent = Agent()
            agent.set_tools([bash_tool(session.bind_runtime("bash", timeout=10))])
            assert [t.name for t in agent.state.tools] == ["bash"]
            bash = agent.state.tools[0]
            await bash.execute("one", {"command": "echo 21 > workspace/value"})
            result = await bash.execute(
                "two", {"command": "echo $((2 * $(cat workspace/value)))"}
            )
            assert result.details["call_id"] == "two"
            assert result.content[0].text.strip() == "42"
            assert await session.vfs.read_file("/workspace/value") == "21\n"
            print("Pi Agent", result.content[0].text.strip())
    finally:
        await box.close()


asyncio.run(main())
