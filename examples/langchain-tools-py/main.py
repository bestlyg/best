"""Call LangChain tools directly, without a model or an API key."""

import asyncio
import json

from best_sandbox import Sandbox
from best_sandbox.langchain import sandbox_tools


async def main():
    box = Sandbox.create()
    try:
        async with box.spawn() as session:
            bash, python = sandbox_tools(session, timeout=10)
            first = json.loads(
                await bash.ainvoke({"code": "echo 21 > workspace/value"})
            )
            assert first["exit_code"] == 0, first
            result = json.loads(
                await python.ainvoke(
                    {"code": "print(2 * int(open('workspace/value').read()))"}
                )
            )
            assert result["exit_code"] == 0 and result["stdout"].strip() == "42", result
            print("LangChain", result["stdout"].strip())
    finally:
        await box.close()


asyncio.run(main())
