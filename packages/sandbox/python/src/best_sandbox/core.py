"""Public lifecycle, policy enforcement and versioned volume transactions."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Mapping, Sequence
from contextlib import asynccontextmanager
from dataclasses import replace
from types import MappingProxyType
from typing import TYPE_CHECKING, Literal

from .config import (
    ResourceLimits,
    SandboxLifecycle,
    SandboxPermissions,
    _environment,
)
from .models import (
    Command,
    CommandResult,
    RuntimeExecutor,
    SandboxIdentity,
    SandboxResult,
    SessionScope,
    _id,
    _identity,
    _register,
    _valid,
)
from .plugins import (
    SandboxPlugin,
    SessionCloseEvent,
    SessionOpenEvent,
    _dispatch,
    _prepare_plugins,
)
from .runtimes import RuntimeKind, _runtime_names
from .session import SandboxSession, _check_cleanup
from best_vfs import VirtualFileSystem
from .vfs import _merge_mounts
from .volumes import (
    VolumeMounts,
)

if TYPE_CHECKING:
    from .backends import SandboxBackend


__all__ = [
    "Command",
    "CommandResult",
    "RuntimeExecutor",
    "Sandbox",
    "SandboxIdentity",
    "SandboxResult",
    "SandboxSession",
    "SessionScope",
]


def _restrict(vfs: VirtualFileSystem, policy: SandboxPermissions) -> SandboxPermissions:
    paths = vfs._permissions
    return policy.intersect(
        SandboxPermissions(paths.deny_read, paths.deny_write, network="allow")
    )


class Sandbox:
    """Own the backend and shared capabilities for one identity. Closing also closes all active sessions."""

    @classmethod
    def create(
        cls,
        *,
        identity: SandboxIdentity | str | None = None,
        runtimes: Sequence[RuntimeKind] = (
            "bash",
            "python",
        ),
        env: Mapping[str, str] | None = None,
        mounts: VolumeMounts | None = None,
        vfs: VirtualFileSystem | None = None,
        plugins: Sequence[SandboxPlugin] = (),
        **kwargs,
    ):
        """Configure shared defaults without starting a worker or allocating a virtual machine."""
        return cls(
            identity=identity,
            runtimes=runtimes,
            env=env,
            mounts=mounts,
            vfs=vfs,
            plugins=plugins,
            **kwargs,
        )

    def __init__(
        self,
        *,
        identity: SandboxIdentity | str | None = None,
        runtimes: Sequence[RuntimeKind] = (
            "bash",
            "python",
        ),
        env: Mapping[str, str] | None = None,
        backend: SandboxBackend | None = None,
        limits: ResourceLimits | None = None,
        lifecycle: SandboxLifecycle | None = None,
        workspace_mode: Literal["sync", "incremental"] = "sync",
        workspace_commit: Literal["success", "completed", "manual"] = "success",
        mounts: VolumeMounts | None = None,
        vfs: VirtualFileSystem | None = None,
        commands=(),
        services=None,
        permissions=None,
        plugins: Sequence[SandboxPlugin] = (),
    ):
        from .backends import local_backend

        self.identity = SandboxIdentity() if identity is None else _identity(identity)
        self._runtimes = _runtime_names(runtimes)
        self.env = _environment(env)
        self.backend = backend or local_backend()
        if workspace_mode not in ("sync", "incremental") or workspace_commit not in (
            "success",
            "completed",
            "manual",
        ):
            raise ValueError("Invalid workspace options")
        if (
            workspace_mode == "incremental"
            and self.backend.supports_incremental is not True
        ):
            raise NotImplementedError("Backend cannot stream workspace blocks")
        if limits is not None and not isinstance(limits, ResourceLimits):
            raise TypeError("Expected ResourceLimits")
        if lifecycle is not None and not isinstance(lifecycle, SandboxLifecycle):
            raise TypeError("Expected SandboxLifecycle")
        self._lifecycle = lifecycle or SandboxLifecycle()
        self._timer = None
        self._closing = None
        self._limits = limits or ResourceLimits()
        self._mode = workspace_mode
        self._commit = workspace_commit
        if permissions is not None and not isinstance(permissions, SandboxPermissions):
            raise TypeError("Expected SandboxPermissions")
        self.permissions = permissions or SandboxPermissions()
        if vfs is not None:
            self.permissions = _restrict(vfs, self.permissions)
        self.mounts = MappingProxyType(
            _merge_mounts(vfs._bindings() if vfs is not None else None, mounts)
        )
        self.commands = tuple(commands)
        _register(self.commands)
        self.services = dict(services or {})
        self._plugins = _prepare_plugins(plugins)
        self._active = {}

    @property
    def runtimes(self) -> tuple[RuntimeKind, ...]:
        """Enabled SDK entry points in host configuration order."""
        return self._runtimes

    def list(self):
        """Return metadata for the currently open sessions."""
        return [s.inspect() for s in self._active.values()]

    def get(self, sandbox_id):
        """Inspect one active session by its sandbox ID."""
        s = self._active.get(sandbox_id)
        return s.inspect() if s else None

    @asynccontextmanager
    async def spawn(
        self,
        session_id: str | None = None,
        *,
        execution_id: str | None = None,
        env: Mapping[str, str] | None = None,
        mounts: VolumeMounts | None = None,
        vfs: VirtualFileSystem | None = None,
        commands=(),
        services=None,
        permissions=None,
        defer_compute=True,
    ):
        """Open a fresh handle. Only explicitly configured volumes are mounted.

        Compute starts on the first command by default.
        """
        if self._closing is not None:
            raise RuntimeError("Sandbox closed")
        scope = SessionScope(
            self.identity,
            _id() if session_id is None else _valid(session_id),
            _id() if execution_id is None else _valid(execution_id),
            self.permissions.intersect(permissions),
            env=_environment(self.env, env),
            limits=self._limits,
        )
        if vfs is not None:
            scope = replace(scope, permissions=_restrict(vfs, scope.permissions))
        session = SandboxSession(
            self,
            scope,
            _merge_mounts(
                self.mounts, vfs._bindings() if vfs is not None else None, mounts
            ),
            _register((*self.commands, *commands)),
            {**self.services, **(services or {})},
        )
        self._active[scope.sandbox_id] = session
        self._schedule()
        _dispatch(self._plugins, SessionOpenEvent(scope.sandbox_id, self.backend.name))
        try:
            if not defer_compute:
                await session._preallocate()
            yield session
        finally:
            await session.close()

    def _schedule(self, delay=None):
        policy = self._lifecycle
        if self._timer or self._closing or not self._active:
            return
        if not (policy.session_idle_seconds or policy.session_max_seconds):
            return
        # One timer per Sandbox, never one task per waiting session.
        tick = min(v for v in vars(policy).values() if v)
        self._timer = asyncio.get_running_loop().call_later(
            min(tick, delay) if delay is not None else tick, self._sweep
        )

    def _sweep(self):
        self._timer = None
        now = time.monotonic()
        delay = self._lifecycle.cleanup_interval_seconds
        for session in tuple(self._active.values()):
            remaining = session._remaining(now)
            if remaining <= 0:
                session._begin_close("instance_expired").add_done_callback(
                    _check_cleanup
                )
            else:
                delay = min(delay, remaining)
        self._schedule(delay)

    def _forget(self, session):
        if self._active.pop(session.sandbox_id, None) is not None:
            if not self._active and self._timer:
                self._timer.cancel()
                self._timer = None
            _dispatch(
                self._plugins, SessionCloseEvent(session.sandbox_id, self.backend.name)
            )

    async def close(self):
        """Stop accepting sessions, close every session, then release backend resources."""
        if self._closing is None:
            if self._timer:
                self._timer.cancel()
                self._timer = None
            tasks = [s._begin_close() for s in self._active.values()]
            self._closing = asyncio.create_task(self._shutdown(tasks))
        await asyncio.shield(self._closing)

    async def _shutdown(self, tasks):
        results = await asyncio.gather(*tasks, return_exceptions=True)
        await self.backend.close()
        for result in results:
            if isinstance(result, BaseException):
                raise result
