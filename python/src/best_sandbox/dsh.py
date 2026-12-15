"""One DeepSeek Harness MCP stdio process owns one private session."""

import json
import sys
from collections.abc import Callable
from contextlib import asynccontextmanager

from mcp.server.fastmcp import Context, FastMCP

from ._harness import execute
from .core import Sandbox


def create_server(
    factory: Callable[[], Sandbox] = Sandbox.create,
    *,
    timeout: float = 30,
    max_output_bytes: int = 65536,
) -> FastMCP:
    """Build the sandbox once to register enabled tools. Open its session during the stdio lifespan."""
    box = factory()

    @asynccontextmanager
    async def lifespan(server: FastMCP):
        try:
            async with box.spawn() as session:
                yield session
        finally:
            await box.close()

    server = FastMCP("best-sandbox", lifespan=lifespan, log_level="WARNING")

    async def sandbox_bash(code: str, ctx: Context) -> dict[str, str | int | bool]:
        """Run Bash in the sandbox. Write files under workspace/ and check exit_code."""
        return await execute(
            ctx.request_context.lifespan_context,
            "bash",
            code,
            timeout,
            max_output_bytes,
        )

    async def sandbox_python(code: str, ctx: Context) -> dict[str, str | int | bool]:
        """Run Python in the sandbox. Use relative paths under workspace/ and check exit_code."""
        return await execute(
            ctx.request_context.lifespan_context,
            "python",
            code,
            timeout,
            max_output_bytes,
        )

    async def sandbox_js(code: str, ctx: Context) -> dict[str, str | int | bool]:
        """Run a Node.js ES module in the sandbox. Use workspace/ for files and check exit_code."""
        return await execute(
            ctx.request_context.lifespan_context, "js", code, timeout, max_output_bytes
        )

    async def sandbox_ts(code: str, ctx: Context) -> dict[str, str | int | bool]:
        """Run TypeScript with erasable types on Node.js in the sandbox. Use workspace/ for files and check exit_code."""
        return await execute(
            ctx.request_context.lifespan_context, "ts", code, timeout, max_output_bytes
        )

    tools = {
        "bash": sandbox_bash,
        "python": sandbox_python,
        "js": sandbox_js,
        "ts": sandbox_ts,
    }
    for kind in box.runtimes:
        server.add_tool(tools[kind])
    return server


def plugin_config(*, server_name: str = "best", python: str = sys.executable) -> dict:
    """Return a DSH plugin entry for an isolated Python stdio server."""
    if not (
        1 <= len(server_name) <= 32
        and all(c.isascii() and (c.isalnum() or c in "-_") for c in server_name)
    ):
        raise ValueError("Invalid MCP server name")
    return {
        "id": "mcp-" + server_name,
        "name": "@deepseek-ai/dsh-mcp-client",
        "config": {
            "serverName": server_name,
            "transport": "stdio",
            "command": python,
            "args": ["-m", "best_sandbox.dsh"],
            "failOnStartupError": True,
        },
    }


if __name__ == "__main__":
    if sys.argv[1:] == ["--plugin-config"]:
        print(json.dumps(plugin_config(), indent=2))
    else:
        create_server().run(transport="stdio")
