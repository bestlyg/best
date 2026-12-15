"""LangChain tools scoped to one caller-owned session."""

import json

from langchain.agents.middleware import AgentMiddleware, ModelRequest
from langchain_core.messages import SystemMessage
from langchain_core.tools import BaseTool, tool

from ._harness import execute
from .core import SandboxSession


def sandbox_tools(
    session: SandboxSession, *, timeout: float = 30, max_output_bytes: int = 65536
) -> list[BaseTool]:
    """Bind the enabled runtime tools to an existing session. Keep it open for the entire agent run."""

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

    @tool
    async def sandbox_js(code: str) -> str:
        """Run a Node.js ES module in the sandbox. Use workspace/ for files and check exit_code."""
        return json.dumps(
            await execute(session, "js", code, timeout, max_output_bytes),
            ensure_ascii=False,
        )

    @tool
    async def sandbox_ts(code: str) -> str:
        """Run TypeScript with erasable types on Node.js in the sandbox. Use workspace/ for files and check exit_code."""
        return json.dumps(
            await execute(session, "ts", code, timeout, max_output_bytes),
            ensure_ascii=False,
        )

    tools = {
        "bash": sandbox_bash,
        "python": sandbox_python,
        "js": sandbox_js,
        "ts": sandbox_ts,
    }
    return [tools[kind] for kind in session.runtimes]


class SandboxMiddleware(AgentMiddleware):
    """Provide session-bound tools and workspace guidance to a LangChain agent.

    Create one middleware per agent session. The caller owns session lifetime,
    including cleanup when graph execution is interrupted or raises.
    """

    def __init__(
        self,
        session: SandboxSession,
        *,
        timeout: float = 30,
        max_output_bytes: int = 65536,
    ):
        self.tools = sandbox_tools(
            session, timeout=timeout, max_output_bytes=max_output_bytes
        )

    async def awrap_model_call(self, request: ModelRequest, handler):
        """Keep existing instructions and append guidance only for this model request."""
        names = {getattr(tool, "name", None) for tool in request.tools}
        if not names.intersection(t.name for t in self.tools):
            return await handler(request)
        guidance = (
            "Use the sandbox tools for code execution. Keep files under workspace/ "
            "and check exit_code before using command output."
        )
        original = request.system_message
        if original is None:
            message = SystemMessage(content=guidance)
        else:
            content = original.content
            updated = (
                content + "\n\n" + guidance
                if isinstance(content, str)
                else [*content, {"type": "text", "text": guidance}]
            )
            message = original.model_copy(update={"content": updated})
        return await handler(request.override(system_message=message))
