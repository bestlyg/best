"""Run a real agent with application-owned tools and audit middleware."""

import asyncio

from best_sandbox import Sandbox
from best_vfs import MemoryVolume, VolumeCapabilities
from langchain.agents import create_agent
from langchain.agents.middleware import AgentMiddleware
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import tool

PROMPT = "Preserve this instruction"


class OfflineModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        assert [t.name for t in tools] == ["bash"]
        assert set(tools[0].args) == {"command"}
        return self

    def _generate(self, messages, *args, **kwargs):
        assert messages[0].text == PROMPT
        return super()._generate(messages, *args, **kwargs)


def call(call_id: str, command: str) -> AIMessage:
    return AIMessage(
        content="",
        tool_calls=[{"id": call_id, "name": "bash", "args": {"command": command}}],
    )


async def main():
    model = OfflineModel(
        responses=[
            call("one", "echo 21 > workspace/value"),
            call("two", "echo $((2 * $(cat workspace/value)))"),
            AIMessage(content="Done"),
        ]
    )
    seen = []

    class Audit(AgentMiddleware):
        async def awrap_tool_call(self, request, handler):
            seen.append(request.tool_call["name"])
            return await handler(request)

    box = Sandbox.create()
    try:
        async with box.spawn(
            mounts={
                "/workspace": MemoryVolume(capabilities=VolumeCapabilities.read_write())
            }
        ) as session:
            execute = session.bind_runtime("bash", timeout=10)

            @tool
            async def bash(command: str) -> str:
                """Run a shell command and return its output."""
                result = await execute(command)
                if result.exit_code:
                    raise RuntimeError(result.stderr or f"Exit {result.exit_code}")
                return result.stdout

            agent = create_agent(
                model, tools=[bash], system_prompt=PROMPT, middleware=[Audit()]
            )
            result = await agent.ainvoke(
                {"messages": [{"role": "user", "content": "Double 21"}]}
            )
            outputs = [
                m.content for m in result["messages"] if isinstance(m, ToolMessage)
            ]
            assert seen == ["bash", "bash"]
            assert outputs == ["", "42\n"], outputs
            assert await session.vfs.read_file("/workspace/value") == "21\n"
            print("LangChain middleware", outputs[-1].strip())
    finally:
        await box.close()


asyncio.run(main())
