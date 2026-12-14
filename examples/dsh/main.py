"""Check the MCP stdio server used by DeepSeek Harness, without a model."""

import asyncio
import os
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    server = StdioServerParameters(
        command=sys.executable,
        args=["-m", "best_sandbox.dsh"],
        env={"PYTHONPATH": os.environ.get("PYTHONPATH", "")},
    )
    async with stdio_client(server) as (reader, writer):
        async with ClientSession(reader, writer) as client:
            await client.initialize()
            tools = await client.list_tools()
            assert {t.name for t in tools.tools} == {"sandbox_bash", "sandbox_python"}
            first = await client.call_tool(
                "sandbox_bash", {"code": "echo 21 > workspace/value"}
            )
            assert not first.isError and first.structuredContent["exit_code"] == 0, (
                first
            )
            result = await client.call_tool(
                "sandbox_python",
                {"code": "print(2 * int(open('workspace/value').read()))"},
            )
            assert not result.isError, result
            data = result.structuredContent
            assert data["exit_code"] == 0 and data["stdout"].strip() == "42", data
            print("DSH MCP", data["stdout"].strip())


asyncio.run(main())
