"""Shared validation and host-controlled limits for optional integrations."""

from dataclasses import asdict
from typing import Literal

from .core import SandboxSession


async def execute(
    session: SandboxSession,
    kind: Literal["bash", "python", "js", "ts"],
    code: str,
    timeout: float,
    max_output_bytes: int,
    call_id: str | None = None,
) -> dict[str, str | int | bool]:
    if not isinstance(code, str) or not code.strip():
        raise ValueError("Expected nonempty code")
    return asdict(
        await session.run(
            kind,
            code,
            timeout=timeout,
            max_output_bytes=max_output_bytes,
            call_id=call_id,
        )
    )
