from __future__ import annotations

import asyncio
import inspect
import json
import logging
from collections.abc import Awaitable, Callable, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass, field, fields
from typing import Literal, TypeAlias

from .models import Command, SessionScope
from .volumes import VolumeMounts


@dataclass(frozen=True, slots=True, kw_only=True)
class ExecutionResources:
    """Read-only inputs, commands and script-visible variables for one invocation."""

    mounts: VolumeMounts = field(default_factory=dict)
    env: Mapping[str, str] = field(default_factory=dict)
    commands: Sequence[Command] = ()


@dataclass(frozen=True, slots=True)
class SessionInvalidatedEvent:
    """A session is retiring. Previously issued handles must be dropped."""

    sandbox_id: str
    backend: str
    reason: Literal[
        "identity_changed",
        "configuration_changed",
        "permission_revoked",
        "instance_expired",
        "instance_reclaimed",
        "connection_lost",
    ]
    op: Literal["session.invalidated"] = field(
        init=False, default="session.invalidated"
    )


@dataclass(frozen=True, slots=True)
class SessionOpenEvent:
    """The host has registered a new session, possibly before allocating compute."""

    sandbox_id: str
    backend: str
    op: Literal["session.open"] = field(init=False, default="session.open")


@dataclass(frozen=True, slots=True)
class SessionCloseEvent:
    """The session has left the active registry, including after a failed start."""

    sandbox_id: str
    backend: str
    op: Literal["session.close"] = field(init=False, default="session.close")


@dataclass(frozen=True, slots=True)
class InstanceOpenEvent:
    """The backend has opened an execution handle. A provider ID is optional."""

    sandbox_id: str
    backend: str
    instance_id: str | None
    op: Literal["instance.open"] = field(init=False, default="instance.open")


@dataclass(frozen=True, slots=True)
class ExecutionStartEvent:
    """An enabled execution has entered the queue. Script contents are excluded."""

    sandbox_id: str
    backend: str
    call_id: str
    kind: Literal["bash", "python", "js", "ts"]
    op: Literal["execution.start"] = field(init=False, default="execution.start")


@dataclass(frozen=True, slots=True)
class ExecutionEndEvent:
    """Final status and elapsed milliseconds since submission, including queue time."""

    sandbox_id: str
    backend: str
    call_id: str
    status: Literal["succeeded", "failed", "timed_out", "cancelled"]
    elapsed_ms: int
    op: Literal["execution.end"] = field(init=False, default="execution.end")


@dataclass(frozen=True, slots=True)
class WorkspaceTransferEvent:
    """Raw incremental file bytes transferred for one completed worker request."""

    sandbox_id: str
    backend: str
    sent_bytes: int
    received_bytes: int
    op: Literal["workspace.transfer"] = field(init=False, default="workspace.transfer")


@dataclass(frozen=True, slots=True)
class InstancePoolEvent:
    """Lease or provider lifecycle observation from the manager process."""

    instance_id: str | None
    backend: str
    action: str
    leases: int
    op: Literal["instance.pool"] = field(init=False, default="instance.pool")


SandboxEvent: TypeAlias = (
    WorkspaceTransferEvent
    | InstancePoolEvent
    | SessionInvalidatedEvent
    | SessionOpenEvent
    | SessionCloseEvent
    | InstanceOpenEvent
    | ExecutionStartEvent
    | ExecutionEndEvent
)


@dataclass(frozen=True, slots=True, kw_only=True)
class SandboxPlugin:
    """Await preparation before each call. Lifecycle notifications are synchronous and isolated."""

    name: str | None = None
    on_before_execute: (
        Callable[[SessionScope], Awaitable[ExecutionResources] | ExecutionResources]
        | None
    ) = None
    on_session_invalidated: Callable[[SessionInvalidatedEvent], None] | None = None
    on_event: Callable[[SandboxEvent], None] | None = None
    on_session_open: Callable[[SessionOpenEvent], None] | None = None
    on_session_close: Callable[[SessionCloseEvent], None] | None = None
    on_instance_open: Callable[[InstanceOpenEvent], None] | None = None
    on_execution_start: Callable[[ExecutionStartEvent], None] | None = None
    on_workspace_transfer: Callable[[WorkspaceTransferEvent], None] | None = None
    on_instance_pool: Callable[[InstancePoolEvent], None] | None = None
    on_execution_end: Callable[[ExecutionEndEvent], None] | None = None


_HOOKS = {
    "workspace.transfer": "on_workspace_transfer",
    "instance.pool": "on_instance_pool",
    "session.invalidated": "on_session_invalidated",
    "session.open": "on_session_open",
    "session.close": "on_session_close",
    "instance.open": "on_instance_open",
    "execution.start": "on_execution_start",
    "execution.end": "on_execution_end",
}


def _check_callback(name: str, hook: object) -> None:
    if (
        not callable(hook)
        or inspect.iscoroutinefunction(hook)
        or inspect.iscoroutinefunction(hook.__call__)
    ):
        raise TypeError(f"{name} must be a synchronous callback")


def _prepare_plugins(plugins: Sequence[SandboxPlugin]) -> tuple[SandboxPlugin, ...]:
    result = tuple(plugins)
    for plugin in result:
        if not isinstance(plugin, SandboxPlugin):
            raise TypeError("Expected SandboxPlugin in plugins")
        has_hook = plugin.on_before_execute is not None
        if has_hook and not callable(plugin.on_before_execute):
            raise TypeError("Expected a preparation callback")
        for name in ("on_event", *_HOOKS.values()):
            hook = getattr(plugin, name)
            if hook is not None:
                _check_callback(name, hook)
                has_hook = True
        if not has_hook:
            raise TypeError("Expected a SandboxPlugin with at least one lifecycle hook")
    return result


def _dispatch(plugins: tuple[SandboxPlugin, ...], event: SandboxEvent) -> None:
    specific = _HOOKS[event.op]
    for plugin in plugins:
        for hook in (plugin.on_event, getattr(plugin, specific)):
            if hook is not None:
                with suppress(Exception, asyncio.CancelledError):
                    hook(event)


_JSON_KEYS = {
    "sent_bytes": "sentBytes",
    "received_bytes": "receivedBytes",
    "sandbox_id": "sandboxId",
    "instance_id": "instanceId",
    "call_id": "callId",
    "elapsed_ms": "elapsedMs",
}


def logger_plugin(logger: logging.Logger) -> SandboxPlugin:
    """Send one JSON line per event to logger.info, preserving the cross-SDK field names."""

    _check_callback("logger.info", getattr(logger, "info", None))

    def write(event: SandboxEvent) -> None:
        payload = {
            _JSON_KEYS.get(f.name, f.name): getattr(event, f.name)
            for f in fields(event)
        }
        logger.info(json.dumps(payload))

    return SandboxPlugin(name="logger", on_event=write)


def opentelemetry_plugin() -> SandboxPlugin:
    """Record execution spans, duration and workspace bytes with the host's OpenTelemetry providers."""
    try:
        from opentelemetry import metrics, trace
    except ImportError:
        raise ImportError("Install with uv add 'best-sandbox[telemetry]'") from None
    tracer = trace.get_tracer("best-sandbox")
    meter = metrics.get_meter("best-sandbox")
    duration = meter.create_histogram("best_sandbox.execution.duration", unit="ms")
    transfer = meter.create_counter("best_sandbox.workspace.transfer", unit="By")
    spans = {}

    def start(event):
        spans[event.sandbox_id, event.call_id] = tracer.start_span(
            "best_sandbox.execute",
            attributes={
                "sandbox.backend": event.backend,
                "sandbox.runtime": event.kind,
            },
        )

    def end(event):
        span = spans.pop((event.sandbox_id, event.call_id), None)
        if span is not None:
            try:
                span.set_attribute("sandbox.status", event.status)
                if event.status in ("failed", "timed_out"):
                    span.set_status(trace.StatusCode.ERROR)
            finally:
                span.end()
        duration.record(
            event.elapsed_ms,
            {"sandbox.backend": event.backend, "sandbox.status": event.status},
        )

    def exchange(event):
        for direction, size in (
            ("sent", event.sent_bytes),
            ("received", event.received_bytes),
        ):
            transfer.add(
                size, {"sandbox.backend": event.backend, "sandbox.direction": direction}
            )

    return SandboxPlugin(
        name="opentelemetry",
        on_execution_start=start,
        on_execution_end=end,
        on_workspace_transfer=exchange,
    )
