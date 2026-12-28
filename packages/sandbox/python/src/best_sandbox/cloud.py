from __future__ import annotations

import asyncio
import contextlib
import json
import re
from typing import TYPE_CHECKING
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from ._limit_values import _DEFAULT_LIMITS

if TYPE_CHECKING:
    from .core import SessionScope

from ._transport import BackendExecution, SandboxBackend, _reply, _wire, prepare_guest


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


async def _destroy(delete):
    """Only retry an idempotent provider delete. Never repeat a script."""
    for attempt in range(3):
        try:
            await delete()
            return
        except Exception as error:
            status = getattr(error, "status_code", None) or getattr(
                getattr(error, "response", None), "status_code", None
            )
            if status == 404 or type(error).__name__ == "SandboxNotFoundException":
                return
            transient = status in (502, 503, 504) or (
                not status
                and (
                    isinstance(error, (TimeoutError, ConnectionError))
                    or type(error).__name__
                    in (
                        "ConnectError",
                        "ReadTimeout",
                        "ConnectTimeout",
                        "TimeoutException",
                    )
                )
            )
            if not transient or attempt == 2:
                raise
            await asyncio.sleep(0.1 * 2**attempt)


async def _wait_for_cube(vm):
    """Probe only the authenticated guest route. Never retry a command."""
    import httpx

    try:
        async with asyncio.timeout(10):
            while True:
                try:
                    response = await vm._envd_api.get("/health", timeout=2)
                except httpx.TransportError:
                    pass
                else:
                    if 200 <= response.status_code < 300:
                        return
                    if response.status_code not in {502, 503, 504}:
                        raise RuntimeError("Cube guest health check rejected")
                await asyncio.sleep(0.25)
    except TimeoutError as exc:
        raise RuntimeError("Cube guest readiness timed out") from exc


async def _cloud_prepare(vm):
    async def exchange(command, payload):
        output = ""

        async def receive(chunk):
            nonlocal output
            if len(output) + len(chunk) > 1024:
                raise RuntimeError("Invalid guest module preparation response")
            output += chunk

        proc = await vm.commands.run(
            command,
            background=True,
            stdin=True,
            user="root",
            retain_output=False,
            timeout=120,
            on_stdout=receive,
        )
        try:
            for start in range(0, len(payload), 32768):
                await proc.send_stdin(payload[start : start + 32768])
            await proc.wait()
            return output
        except BaseException:
            with contextlib.suppress(Exception):
                async with asyncio.timeout(3):
                    await proc.kill()
            with contextlib.suppress(Exception):
                async with asyncio.timeout(3):
                    await proc.disconnect()
            raise

    return await prepare_guest(exchange)


class E2BSandboxBackend(SandboxBackend):
    """Lease one cloud VM per session. Idle reuse is opt-in and keyed by the identity namespace."""

    name = "e2b"
    supports_process = True
    supports_commands = True
    supports_incremental = True

    def __init__(
        self,
        template,
        *,
        api_key,
        volume_mode="sync",
        max_instances=4,
        idle_seconds=0,
        failure_retention_seconds=0,
        provider=None,
    ):
        if (
            not template
            or not api_key
            or type(failure_retention_seconds) is not int
            or not 0 <= failure_retention_seconds <= 600
            or type(idle_seconds) is not int
            or not 0 <= idle_seconds <= 600
            or type(max_instances) is not int
            or not 1 <= max_instances <= 128
        ):
            raise ValueError("Invalid cloud configuration")
        if volume_mode not in ("sync", "fuse"):
            raise ValueError("Invalid volume mode")
        self.volume_mode = volume_mode
        self._options = {
            "template": template,
            "api_key": api_key,
            "secure": True,
            "allow_internet_access": False,
            "timeout": 300,
        }
        self._provider = provider
        self._capacity = max_instances
        self._slots = asyncio.Semaphore(max_instances)
        self._idle = {}
        self._ttl = idle_seconds
        self._retention = failure_retention_seconds
        self._failed_deletes = {}

    async def _allocate(self, owner=None):
        options = (
            self._options
            if owner is None
            else {**self._options, "metadata": {"best_sandbox_owner": owner}}
        )
        if self._provider:
            return await self._provider(**options)
        from e2b import AsyncSandbox

        if isinstance(self, CubeSandboxBackend):
            from e2b.connection_config import ConnectionConfig

            class Guest(AsyncSandbox):
                def __init__(self, **kw):
                    token = kw.get("traffic_access_token")
                    if token:
                        # get_api_params() omits guest headers. Preserve envd's access
                        # token and routing information without exposing the API key.
                        config = kw["connection_config"]
                        kw["connection_config"] = ConnectionConfig(
                            **config.get_api_params(),
                            extra_sandbox_headers={
                                **config.sandbox_headers,
                                "e2b-traffic-access-token": token,
                            },
                        )
                    super().__init__(**kw)

            vm = await Guest.create(**options)
            if not vm.traffic_access_token:
                # Allocation already succeeded. Reject before executing guest RPCs
                # but keep the handle long enough to release the remote resource.
                await self._delete(vm)
                raise RuntimeError("Cube traffic authentication required")
            return vm
        return await AsyncSandbox.create(**options)

    async def _reconcile(self, owner):
        if self._provider:
            await self._provider.reconcile(owner)
            return
        from e2b import AsyncSandbox, SandboxQuery

        opts = {
            k: self._options[k] for k in ("api_key", "api_url") if k in self._options
        }
        if isinstance(self, CubeSandboxBackend):
            # Only the ID and ownership tag are needed. Cube does not expose
            # every billing and retention field in E2B's SandboxInfo model.
            owned = await asyncio.to_thread(_cube_owned, opts, owner)
        else:
            paginator = AsyncSandbox.list(
                query=SandboxQuery(metadata={"best_sandbox_owner": owner}), **opts
            )
            owned = []
            while paginator.has_next:
                for vm in await paginator.next_items():
                    if (vm.metadata or {}).get("best_sandbox_owner") == owner:
                        owned.append(vm.sandbox_id)
        for sandbox_id in owned:
            await _destroy(lambda sid=sandbox_id: AsyncSandbox.kill(sid, **opts))

    async def open(self, scope: SessionScope) -> BackendExecution:
        return await self._open(scope)

    async def open_existing(
        self, scope: SessionScope, instance_id: str
    ) -> BackendExecution:
        """Claim only an idle lease of this exact identity and ID. Never allocate."""
        pair = self._idle.get(scope.identity)
        if not instance_id or not pair or pair[0].sandbox_id != instance_id:
            raise RuntimeError("Instance unavailable")
        return await self._open(scope)

    async def _delete(self, vm):
        try:
            await _destroy(vm.kill)
        except BaseException:
            self._failed_deletes[vm.sandbox_id] = vm
            raise
        self._failed_deletes.pop(vm.sandbox_id, None)

    async def _open(self, scope, owner=None):
        key = scope.identity
        pair = self._idle.pop(key, None)
        if pair:
            vm, timer = pair
            timer.cancel()
        else:
            if self._slots.locked() and self._idle:
                await self._discard(next(iter(self._idle)))
            if self._failed_deletes:
                raise RuntimeError(
                    "Cloud cleanup pending. Close the backend before allocating more instances"
                )
            if self._slots.locked():
                raise RuntimeError("Instance capacity exhausted")
            await self._slots.acquire()
            allocation = asyncio.create_task(self._allocate(owner))
            try:
                vm = await asyncio.shield(allocation)
                if isinstance(self, CubeSandboxBackend) and self._provider is None:
                    await _wait_for_cube(vm)
            except BaseException:
                try:
                    if not allocation.cancelled():
                        with contextlib.suppress(Exception):
                            await self._delete(await allocation)
                finally:
                    self._slots.release()
                raise
        try:
            if pair:
                # A reused VM may have only a few seconds left on its idle lease.
                await vm.set_timeout(180)
            worker = await _cloud_prepare(vm)
        except BaseException:
            try:
                await self._delete(vm)
            finally:
                self._slots.release()
            raise
        usable = True
        failed = False

        def retire():
            nonlocal usable
            usable = False

        async def run(cfg, dispatch):
            nonlocal usable, failed
            if not usable:
                if cfg.get("purgeCache"):
                    # Direct cloud handles destroy the whole VM after an unknown result.
                    return {}
                raise RuntimeError("Instance retired")
            result = None
            buffer = bytearray()

            async def receive(chunk):
                nonlocal result
                start = 0
                while start < len(chunk):
                    if result is not None:
                        raise RuntimeError("Unexpected data after cloud result")
                    end = chunk.find("\n", start)
                    part = chunk[start:] if end < 0 else chunk[start:end]
                    data = part.encode("utf-8")
                    if len(buffer) + len(data) > 64 * 1024 * 1024:
                        raise ValueError("Response exceeds limit")
                    buffer.extend(data)
                    if end < 0:
                        return
                    try:
                        frame = json.loads(buffer)
                    except ValueError:
                        raise RuntimeError("Invalid cloud frame") from None
                    buffer.clear()
                    start = end + 1
                    if not isinstance(frame, dict) or not frame:
                        raise RuntimeError("Invalid cloud frame")
                    if "result" in frame:
                        if len(frame) != 1 or not isinstance(frame["result"], dict):
                            raise RuntimeError("Invalid cloud result")
                        result = frame["result"]
                    elif isinstance(frame.get("op"), str):
                        await proc.send_stdin(await _reply(dispatch, frame))
                    else:
                        raise RuntimeError("Invalid cloud callback")

            proc = None
            try:
                budget = (
                    cfg["timeout"]
                    + 2
                    * cfg.get("limits", {}).get(
                        "transferSeconds", _DEFAULT_LIMITS["transfer_seconds"]
                    )
                    + 10
                )
                if owner is None:
                    await vm.set_timeout(int(budget) + 60)
                proc = await vm.commands.run(
                    worker,
                    background=True,
                    stdin=True,
                    on_stdout=receive,
                    retain_output=False,
                    timeout=budget,
                    user="root",
                )
                await proc.send_stdin(_wire({**cfg, "backend": "linux"}))
                await proc.wait()
                if result is None:
                    raise RuntimeError("No runtime result")
                if not cfg.get("purgeCache"):
                    failed = bool(result.get("exitCode"))
                return result
            except BaseException:
                # The manager retires the VM once its other leases drain.
                if owner is None:
                    usable = False
                if proc is not None:
                    with contextlib.suppress(Exception):
                        async with asyncio.timeout(3):
                            await proc.kill()
                    with contextlib.suppress(Exception):
                        async with asyncio.timeout(3):
                            await proc.disconnect()
                raise

        async def expire(slot, seconds):
            await asyncio.sleep(seconds)
            with contextlib.suppress(Exception):
                await self._discard(slot)

        async def release():
            retained = False
            try:
                debug = failed and self._retention
                seconds = self._retention if debug else self._ttl
                slot = object() if debug else key
                if seconds and usable and slot not in self._idle:
                    # A failed renewal retires the VM. A concurrent release may
                    # have occupied the identity's slot while we awaited the API.
                    with contextlib.suppress(Exception):
                        await vm.set_timeout(seconds)
                        if usable and slot not in self._idle:
                            self._idle[slot] = (
                                vm,
                                asyncio.create_task(expire(slot, seconds)),
                            )
                            retained = True
            finally:
                if not retained:
                    try:
                        await self._delete(vm)
                    finally:
                        self._slots.release()

        handle = BackendExecution.create(run, instance_id=vm.sandbox_id, close=release)
        handle._retire = retire
        handle._renew = vm.set_timeout
        return handle

    async def _discard(self, key):
        pair = self._idle.pop(key, None)
        if pair:
            vm, timer = pair
            if timer != asyncio.current_task():
                timer.cancel()
            try:
                await self._delete(vm)
            finally:
                self._slots.release()

    async def close(self):
        results = await asyncio.gather(
            *(self._delete(vm) for vm in list(self._failed_deletes.values())),
            *(self._discard(k) for k in list(self._idle)),
            return_exceptions=True,
        )
        for result in results:
            if isinstance(result, BaseException):
                raise result


def _cube_owned(opts, owner):
    params = {"metadata": urlencode({"best_sandbox_owner": owner})}
    base = opts["api_url"].rstrip("/") + "/v2/sandboxes?"
    owned = []
    seen = set()
    while True:
        req = Request(base + urlencode(params), headers={"X-API-Key": opts["api_key"]})
        with build_opener(_NoRedirect()).open(req, timeout=10) as response:
            rows = json.loads(response.read(4 << 20))
            token = response.headers.get("X-Next-Token")
        for row in rows:
            if (row.get("metadata") or {}).get("best_sandbox_owner") == owner:
                ident = row["sandboxID"]
                if not re.fullmatch("[a-zA-Z0-9_-]+", ident):
                    raise ValueError("Invalid owned instance ID")
                owned.append(ident)
        if not token:
            return owned
        if token in seen:
            raise ValueError("Repeated pagination token")
        seen.add(token)
        params["nextToken"] = token


class CubeSandboxBackend(E2BSandboxBackend):
    """Use an E2B-compatible control plane and a separately authenticated guest endpoint."""

    name = "cube"

    def __init__(
        self, template, *, endpoint, sandbox_url=None, volume_mode="fuse", **kwargs
    ):
        super().__init__(template, volume_mode=volume_mode, **kwargs)
        for value in (endpoint, sandbox_url):
            parsed = urlsplit(value or "")
            if (
                parsed.scheme not in {"https", "http"}
                or not parsed.hostname
                or parsed.username is not None
                or parsed.password is not None
                or parsed.query
                or parsed.fragment
            ):
                raise ValueError("Expected Cube API and guest endpoints")
        # Guest ingress is independent of outbound internet access. Private
        # ingress is required for Cube to issue a traffic access token.
        self._options.update(
            api_url=endpoint,
            sandbox_url=sandbox_url,
            network={"allow_public_traffic": False},
        )
