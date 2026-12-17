"""Stage this SDK's Python execution module in a trusted Linux guest."""

import asyncio
import base64
import hashlib
import shlex
from collections.abc import Awaitable, Callable
from pathlib import Path

_PACKAGE = Path(__file__).resolve().parent
_Exchange = Callable[[str, str], Awaitable[str]]


async def prepare(exchange: _Exchange) -> str:
    """Exchange small status tokens. Never execute paths returned by a VM."""
    script = (_PACKAGE / "_guest.sh").read_text(encoding="utf-8")
    data = (_PACKAGE / "_execution.py").read_bytes()
    digest = hashlib.sha256(data).hexdigest()

    async def request(action, *args, payload=""):
        command = shlex.join(
            [
                "/bin/sh",
                "-c",
                script,
                "best-sandbox-prepare",
                action,
                "py",
                digest,
                *args,
            ]
        )
        reply = (await exchange(command, payload)).strip()
        if reply.startswith("error:") and reply[6:].isalnum() and len(reply) < 32:
            raise RuntimeError("Guest Python module preparation failed: " + reply[6:])
        return reply

    async with asyncio.timeout(120):
        status = await request("probe")
        if status == "upload":
            payload = base64.b64encode(data).decode("ascii")
            if (
                await request("install", str(len(payload)), payload=payload)
                != "installed"
            ):
                raise RuntimeError("Guest Python module installation failed")
        elif status != "cached":
            raise RuntimeError("Invalid guest Python module cache response")
        return f'python3 -IB "$HOME/.best-sandbox-exec/{digest}.py"'
