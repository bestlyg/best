from __future__ import annotations

import asyncio
import inspect
import json
import re
from collections.abc import Awaitable, Callable, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Generic, Literal, Protocol, TypeVar
from uuid import uuid4

from ._command import command_parser as _command_parser
from .config import (
    ResourceLimits,
    SandboxPermissions,
    _environment,
)


def _id():
    return uuid4().hex


def _valid(name: str) -> str:
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Expected a nonblank identifier")
    # Reject lone surrogates before passing an ID to a callback.
    name.encode("utf-8")
    return name


@dataclass(frozen=True)
class SandboxIdentity:
    """Host-defined isolation key. Idle VM reuse requires the same key and version."""

    key: str = field(default_factory=_id)
    version: int = 1

    def __post_init__(self):
        _valid(self.key)
        if type(self.version) is not int or not 1 <= self.version <= 2**53 - 1:
            raise ValueError("Invalid version")


def _identity(value: SandboxIdentity | str) -> SandboxIdentity:
    if isinstance(value, SandboxIdentity):
        return value
    return SandboxIdentity(key=value)


@dataclass(frozen=True)
class SessionScope:
    """Trusted context. Commands see the effective call environment, services see session defaults."""

    identity: SandboxIdentity
    session_id: str
    execution_id: str
    permissions: SandboxPermissions
    sandbox_id: str = field(default_factory=_id)
    env: Mapping[str, str] = field(default_factory=dict, repr=False, hash=False)
    limits: ResourceLimits = field(default_factory=ResourceLimits)

    def __post_init__(self):
        object.__setattr__(self, "env", _environment(self.env))


if TYPE_CHECKING:
    from pydantic import BaseModel


_Input = TypeVar("_Input", bound="BaseModel")
_Output = TypeVar("_Output", bound="BaseModel")


_RESERVED_COMMANDS = frozenset(
    [
        "bash",
        "sh",
        "python",
        "python3",
        "node",
        "env",
        "exit",
        "cd",
        "eval",
        "exec",
        "cat",
        "ls",
        "rm",
        "cp",
        "mv",
        "chmod",
        "mkdir",
        "printf",
        "echo",
        "pwd",
        "true",
        "false",
        "test",
        "export",
    ]
)


@dataclass(frozen=True)
class Command(Generic[_Input, _Output]):
    """Expose a host callback with Pydantic input and output models."""

    name: str
    input: type[_Input]
    output: type[_Output]
    handler: Callable[[SessionScope, _Input], _Output | Awaitable[_Output]]
    positionals: Sequence[str] = ()
    file_input: str | None = None
    file_output: str | None = None
    result_mode: Literal["value", "streams"] = "value"
    _parse: Callable = field(init=False, repr=False, compare=False)

    def __post_init__(self):
        from pydantic import BaseModel

        if (
            not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", self.name)
            or self.name in _RESERVED_COMMANDS
            or not callable(self.handler)
        ):
            raise ValueError("Reserved or invalid command")
        if not all(
            isinstance(model, type)
            and issubclass(model, BaseModel)
            and model is not BaseModel
            for model in (self.input, self.output)
        ):
            raise TypeError("Expected Pydantic input and output model classes")
        if self.result_mode not in ("value", "streams") or (
            self.file_output and self.result_mode != "streams"
        ):
            raise ValueError("File output requires streams result mode")
        if isinstance(self.positionals, (str, bytes)):
            raise TypeError("Expected positional fields")
        object.__setattr__(self, "positionals", tuple(self.positionals))
        object.__setattr__(
            self,
            "_parse",
            _command_parser(
                self.name,
                self.input.model_json_schema(),
                self.positionals,
                self.file_input,
                self.file_output,
            ),
        )

    async def _dispatch(self, scope, args, file=None):
        try:
            data = self._parse(args, file)
        except (ValueError, RecursionError):
            return CommandResult(stderr="Invalid command input\n", exit_code=2)
        result = await self.invoke(scope, data)
        if not result.exit_code and (self.file_output in data) != (
            result.file is not None
        ):
            return CommandResult(stderr="Invalid command output\n", exit_code=1)
        return result

    async def invoke(
        self, scope: SessionScope, input: _Input | dict[str, object]
    ) -> CommandResult:
        """Validate a structured request, run the handler and emit the checked output."""
        from pydantic import BaseModel

        # Keep rejected values, validation details and host exceptions off the wire.
        failure = CommandResult(stderr="Invalid command input\n", exit_code=2)
        with suppress(Exception):
            if isinstance(input, self.input):
                data = input.model_dump(round_trip=True, warnings="error")
                request = self.input.model_validate(data, by_name=True)
            elif isinstance(input, dict):
                request = self.input.model_validate(input)
            else:
                return failure
            failure = CommandResult(stderr="Command failed\n", exit_code=1)
            result = await _value(self.handler(scope, request))
            failure = CommandResult(stderr="Invalid command output\n", exit_code=1)
            # Do not trust a mutated or constructed model instance.
            if isinstance(result, BaseModel):
                result = result.model_dump(round_trip=True, warnings="error")
            checked = self.output.model_validate(result, by_name=True)
            data = checked.model_dump(mode="json", warnings="error")
            if self.result_mode == "streams":
                streams = CommandResult(**data)
                if (
                    type(streams.exit_code) is not int
                    or not 0 <= streams.exit_code <= 255
                    or not isinstance(streams.stdout, str)
                    or not isinstance(streams.stderr, str)
                    or (
                        streams.file is not None
                        and (
                            not isinstance(streams.file, str)
                            or len(streams.file.encode()) > 8 << 20
                        )
                    )
                ):
                    return failure
                out, err = len(streams.stdout.encode()), len(streams.stderr.encode())
                limit = scope.limits.output_bytes or 1 << 20
                if scope.limits.stderr_bytes is None:
                    if out + err > limit:
                        return failure
                elif out > limit or err > scope.limits.stderr_bytes:
                    return failure
                return replace(streams, file=None) if streams.exit_code else streams
            text = (
                data
                if isinstance(data, str)
                else json.dumps(
                    data, ensure_ascii=False, allow_nan=False, separators=(",", ":")
                )
                + "\n"
            )
            return CommandResult(stdout=text)
        return failure


@dataclass(frozen=True)
class CommandResult:
    """Output of a host command. A nonzero exit status indicates a command failure."""

    stdout: str = ""
    stderr: str = ""
    exit_code: int = 0
    file: str | None = None


@dataclass(frozen=True, slots=True)
class WorkspaceSyncResult:
    """Last staged publication. Paths are logical, counts exclude live and bind writes."""

    status: Literal["pending", "committed", "discarded", "failed", "skipped"]
    written: tuple[str, ...] = ()
    deleted: tuple[str, ...] = ()
    pending: tuple[str, ...] = ()
    conflicts: tuple[str, ...] = ()
    sent_bytes: int = 0
    received_bytes: int = 0
    unknown: tuple[str, ...] = ()

    @property
    def complete(self) -> bool:
        return self.status == "committed"


@dataclass(frozen=True)
class SandboxResult:
    """Execution output with the call ID, timeout and output limit flags."""

    stdout: str = ""
    stderr: str = ""
    exit_code: int = 0
    timed_out: bool = False
    output_limited: bool = False
    call_id: str = ""


class RuntimeExecutor(Protocol):
    """A session-bound callable for an application-owned handler. The host fixes the runtime and limits."""

    async def __call__(
        self,
        code: str,
        *,
        call_id: str | None = None,
        cancel_event: asyncio.Event | None = None,
    ) -> SandboxResult: ...


async def _value(x):
    return await x if inspect.isawaitable(x) else x


def _register(entries):
    registry = {}
    for cmd in entries:
        if not isinstance(cmd, Command):
            raise TypeError("Expected a Command instance")
        if cmd.name in registry:
            raise ValueError("Duplicate command")
        registry[cmd.name] = cmd
    return registry
