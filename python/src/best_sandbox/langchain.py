"""LangChain tools scoped to one caller-owned session."""

import json

from langchain_core.tools import BaseTool, tool

from ._harness import execute
from .core import SandboxSession


def sandbox_tools(
    session: SandboxSession, *, timeout: float = 30, max_output_bytes: int = 65536
) -> list[BaseTool]:
    """Bind Bash and Python tools to an existing session. Keep it open for the entire agent run."""

    @tool
    async def sandbox_bash(code: str) -> str:
        """Run Bash in the sandbox. Write files under workspace/ and check exit_code."""
        return json.dumps(
            await execute(session, "bash", code, timeout, max_output_bytes),
            ensure_ascii=False,
        )

    @tool
    async def sandbox_python(code: str) -> str:
        """Run Python in the sandbox. Use relative paths under workspace/ and check exit_code."""
        return json.dumps(
            await execute(session, "python", code, timeout, max_output_bytes),
            ensure_ascii=False,
        )

    return [sandbox_bash, sandbox_python]
