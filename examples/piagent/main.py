import asyncio

from best_sandbox import Sandbox
from best_sandbox.piagent import attach_sandbox_tools
from pi_agent_core import Agent


async def main():
    box = Sandbox.create()
    try:
        async with box.spawn() as session:
            agent = Agent()
            with attach_sandbox_tools(agent, session, timeout=10):
                bash, python = agent.state.tools
                await bash.execute("one", {"code": "echo 21 > workspace/value"})
                result = await python.execute(
                    "two", {"code": "print(2 * int(open('workspace/value').read()))"}
                )
                assert result.details["call_id"] == "two"
                assert result.details["stdout"].strip() == "42", result
                print("Pi Agent", result.details["stdout"].strip())
            assert not agent.state.tools
    finally:
        await box.close()


asyncio.run(main())
