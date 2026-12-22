"""The application owns the bash tool and chooses its execution dependency."""

import asyncio

from best_sandbox import (
    MemoryVolume,
    ResourceLimits,
    RuntimeExecutor,
    Sandbox,
    SandboxManager,
    VolumeCapabilities,
)
from langchain_core.tools import tool


def bash_tool(execute: RuntimeExecutor):
    @tool
    async def bash(command: str) -> str:
        """Run a shell command and return its output."""
        result = await execute(command)
        if result.exit_code:
            raise RuntimeError(result.stderr or f"Exit {result.exit_code}")
        return result.stdout

    return bash


async def main():
    # This conversation may choose only two limits, before we open the instance.
    manager = SandboxManager(
        ResourceLimits(timeout=30, output_bytes=65536), ResourceLimits(timeout=5)
    )

    @tool(args_schema=manager.parameters())
    def sandbox_manager(**request) -> dict:
        """Inspect, preview, update or reset the next sandbox's limits."""
        return manager.handle(request)

    result = await sandbox_manager.ainvoke(
        {"action": "update", "limits": {"timeout": 10}}
    )
    assert result["changed"]
    box = Sandbox.create(limits=manager.limits)
    try:
        async with box.spawn(
            mounts={
                "/workspace": MemoryVolume(capabilities=VolumeCapabilities.read_write())
            }
        ) as session:
            assert session.scope.limits.timeout == 10
            bash = bash_tool(session.bind_runtime("bash"))
            assert bash.name == "bash" and set(bash.args) == {"command"}
            await bash.ainvoke({"command": "echo 21 > workspace/value"})
            output = await bash.ainvoke(
                {"command": "echo $((2 * $(cat workspace/value)))"}
            )
            assert output.strip() == "42"
            assert await session.vfs.read_file("/workspace/value") == "21\n"
            print("LangChain", output.strip())
    finally:
        await box.close()


asyncio.run(main())
