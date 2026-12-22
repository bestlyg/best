"""Exercise FreeHand's synchronous bash dispatch without a model or credentials."""

import argparse
import asyncio
import time
from contextlib import AsyncExitStack
from pathlib import Path
from tempfile import TemporaryDirectory

from best_sandbox import (
    DirectoryVolume,
    DockerSandboxBackend,
    MemoryVolume,
    Sandbox,
    SandboxSession,
    VolumeCapabilities,
    local_backend,
)
from freehand.runtime.agent import Agent


class SandboxAgent(Agent):
    def __init__(self, home: Path, loop: asyncio.Runner, session: SandboxSession):
        super().__init__(home)
        self.loop = loop
        self.session = session

    async def _execute(self, command, timeout, k):
        task = asyncio.create_task(
            self.session.bash(
                command,
                cwd="/workspace",
                timeout=timeout,
                call_id=f"bash-{self.meta['turn']}-{k}",
            )
        )
        try:
            while not task.done():
                self._check_cancel()
                await asyncio.wait([task], timeout=0.1)
            return task.result()
        finally:
            if not task.done():
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)

    def tool_bash(self, args, k):
        command = args.get("command")
        timeout = args.get("timeout_s", self.cfg.get("bash_timeout_s") or 120)
        if (
            not isinstance(command, str)
            or type(timeout) is not int
            or not 1 <= timeout <= 3600
        ):
            return "bash: expected command and timeout_s in 1..3600"
        while self.tools_gate is not None and not self.tools_gate.wait(0.1):
            self._check_cancel()
        self._check_cancel()
        if self.pre_bash_hook and (reason := self.pre_bash_hook(command)):
            return f"bash: blocked by hook: {reason}"
        start = time.monotonic()
        result = self.loop.run(self._execute(command, timeout, k))
        self._check_cancel()
        elapsed = time.monotonic() - start
        if self.post_bash_hook:
            self.post_bash_hook(command, result.exit_code, elapsed)
        self.meta["bash_calls"] += 1
        self.journal(
            "tool_result",
            tool="bash",
            exit_code=result.exit_code,
            killed=result.timed_out,
            duration_s=elapsed,
        )
        status = "timeout" if result.timed_out else f"exit {result.exit_code}"
        return f"{result.stdout}{result.stderr}[{status}]"


def main(docker: bool):
    with TemporaryDirectory(dir=Path.home()) as tmp, asyncio.Runner() as loop:
        root = Path(tmp)
        cache = root / "cache"
        cache.mkdir(mode=0o700)
        box = Sandbox.create(
            backend=(
                DockerSandboxBackend("python:3.12-slim", lifecycle="session")
                if docker
                else local_backend(volume_mode="sync")
            ),
            mounts={
                "/cache": DirectoryVolume(
                    cache,
                    mode="bind" if docker else "sync",
                    capabilities=VolumeCapabilities.read_write(),
                )
            },
        )
        stack = AsyncExitStack()
        stack.push_async_callback(box.close)
        try:
            session = loop.run(
                stack.enter_async_context(
                    box.spawn(
                        mounts={
                            "/workspace": MemoryVolume(
                                capabilities=VolumeCapabilities.read_write()
                            )
                        }
                    )
                )
            )
            agent = SandboxAgent(root / "agent", loop, session)
            agent.pre_bash_hook = lambda cmd: "denied" if cmd == "blocked" else None
            assert "blocked by hook" in agent.tool_bash({"command": "blocked"}, 1)
            first = agent.tool_bash(
                {"command": "echo 42 > result; cp result ../cache/value"}, 2
            )
            if first != "[exit 0]":
                raise RuntimeError(first)
            print(
                agent.tool_bash({"command": "cat ../cache/value", "timeout_s": 10}, 3)
            )
        finally:
            loop.run(stack.aclose())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--docker", action="store_true")
    main(parser.parse_args().docker)
