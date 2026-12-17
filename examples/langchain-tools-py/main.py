"""The application owns the bash tool and chooses its execution dependency."""

import asyncio

from best_sandbox import RuntimeExecutor, Sandbox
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
    box = Sandbox.create()
    try:
        async with box.spawn() as session:
            bash = bash_tool(session.bind_runtime("bash", timeout=10))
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
