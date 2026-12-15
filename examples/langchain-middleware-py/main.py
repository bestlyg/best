"""Run a real LangChain agent graph with deterministic model responses."""

import asyncio
import json

from best_sandbox import Sandbox
from best_sandbox.langchain import SandboxMiddleware
from langchain.agents import create_agent
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, ToolMessage


class OfflineModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        assert {t.name for t in tools} == {"sandbox_bash", "sandbox_python"}
        return self

    def _generate(self, messages, *args, **kwargs):
        assert "Preserve this instruction" in messages[0].text
        assert "workspace/" in messages[0].text
        return super()._generate(messages, *args, **kwargs)


def call(name: str, code: str) -> AIMessage:
    return AIMessage(
        content="", tool_calls=[{"id": name, "name": name, "args": {"code": code}}]
    )


async def main():
    model = OfflineModel(
        responses=[
            call("sandbox_bash", "echo 21 > workspace/value"),
            call("sandbox_python", "print(2 * int(open('workspace/value').read()))"),
            AIMessage(content="Done"),
        ]
    )
    box = Sandbox.create()
    try:
        async with box.spawn() as session:
            agent = create_agent(
                model,
                system_prompt="Preserve this instruction",
                middleware=[SandboxMiddleware(session, timeout=10)],
            )
            result = await agent.ainvoke(
                {"messages": [{"role": "user", "content": "Double 21"}]}
            )
            outputs = [
                json.loads(m.content)
                for m in result["messages"]
                if isinstance(m, ToolMessage)
            ]
            assert len(outputs) == 2 and all(o["exit_code"] == 0 for o in outputs), (
                outputs
            )
            assert outputs[-1]["stdout"].strip() == "42"
            print("LangChain middleware", outputs[-1]["stdout"].strip())
    finally:
        await box.close()


asyncio.run(main())
