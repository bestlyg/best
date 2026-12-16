"""Provision a native Runner on a trusted Linux guest before accepting user code."""

import asyncio
import base64
import gzip
import hashlib
import platform
import shlex
import sys
from collections.abc import Awaitable, Callable
from importlib.metadata import version
from pathlib import Path

_NAME = "best-sandbox-runner"
_PACKAGE = Path(__file__).resolve().parent
_Exchange = Callable[[str, str], Awaitable[str]]


def _binary(target: str) -> bytes:
    # Wheels include both compressed Linux targets, regardless of the host OS.
    name = target + ".gz"
    archive = _PACKAGE / "_runtime" / name
    project = _PACKAGE.parents[1]
    if (
        not archive.is_file()
        and _PACKAGE == project / "src/best_sandbox"
        and (project / "hatch_build.py").is_file()
    ):
        archive = project / "guest-runners" / name
    if archive.is_file():
        data = gzip.decompress(archive.read_bytes())
    elif (
        sys.platform == "linux"
        and platform.machine()
        == {"linux-x64": "x86_64", "linux-arm64": "aarch64"}[target]
    ):
        from .backends import _runner

        data = _runner().read_bytes()
    else:
        raise RuntimeError(
            f"Missing {target} Runner. Stage the guest binaries or preinstall {_NAME} on the guest"
        )
    machine = 62 if target == "linux-x64" else 183
    if data[:6] != b"\x7fELF\x02\x01" or data[18:20] != bytes([machine, 0]):
        raise RuntimeError(f"Invalid {target} Runner")
    return data


async def prepare(exchange: _Exchange) -> str:
    """Exchange small status tokens. Never execute paths returned by a VM."""
    script = (_PACKAGE / "_guest.sh").read_text(encoding="utf-8")
    release = version("best-sandbox")

    async def request(action, *args, payload=""):
        command = shlex.join(
            ["/bin/sh", "-c", script, "best-sandbox-prepare", action, release, *args]
        )
        reply = (await exchange(command, payload)).strip()
        if reply.startswith("error:") and reply[6:].isalnum() and len(reply) < 32:
            raise RuntimeError("Guest Runner preparation failed: " + reply[6:])
        return reply

    async with asyncio.timeout(120):
        target = await request("probe")
        if target == "preinstalled":
            return _NAME
        if target not in ("linux-x64", "linux-arm64"):
            raise RuntimeError("Invalid guest Runner probe")
        data = await asyncio.to_thread(_binary, target)
        digest = hashlib.sha256(data).hexdigest()
        status = await request("check", digest)
        if status == "upload":
            payload = base64.b64encode(data).decode("ascii")
            if (
                await request("install", digest, str(len(payload)), payload=payload)
                != "installed"
            ):
                raise RuntimeError("Guest Runner installation failed")
        elif status != "cached":
            raise RuntimeError("Invalid guest Runner cache response")
        return f'"$HOME/.best-sandbox-runners/{digest}"'
