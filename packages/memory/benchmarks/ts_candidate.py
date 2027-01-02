"""Python 异步桥接层：把 Python 评估框架的候选记忆引擎路由到真实 TypeScript (Node 24) BestMemory。"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
import json
import os
from pathlib import Path
import shutil
import subprocess
import threading
from types import SimpleNamespace

from best_memory import RecallTrace, WaitFor
from best_memory.models import (
    AccessContext,
    CommitReceipt,
    Evidence,
    MemoryRef,
    ReadScope,
    SourceConnection,
    SourcePolicy,
    SourceRef,
    SourceSelector,
    SpaceRef,
    TextSpan,
)
from best_memory.ports import PairScorer
from best_memory.recall_session import CompositionDecision

from local_evaluation import ArchiveRecallTrace

_BUILD_LOCK = threading.Lock()
_BUILT_ROOTS: set[Path] = set()


def _parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _serialize_space(space: SpaceRef) -> dict[str, str]:
    return {"tenant_id": space.tenant_id, "space_id": space.space_id}


def _serialize_ref(ref: SourceRef | MemoryRef) -> dict[str, object]:
    if isinstance(ref, SourceRef):
        return {
            "space": _serialize_space(ref.space),
            "connection_id": ref.connection_id,
            "source_id": ref.source_id,
            "source_version": ref.source_version,
        }
    return {
        "space": _serialize_space(ref.space),
        "memory_id": ref.memory_id,
        "version": ref.version,
    }


def _deserialize_ref(raw: dict[str, object]) -> SourceRef | MemoryRef:
    space_raw = raw["space"]
    assert isinstance(space_raw, dict)
    space = SpaceRef(str(space_raw["tenant_id"]), str(space_raw["space_id"]))
    if raw.get("kind") == "source" or "source_id" in raw:
        return SourceRef(
            space,
            str(raw["connection_id"]),
            str(raw["source_id"]),
            str(raw["source_version"]),
        )
    return MemoryRef(space, str(raw["memory_id"]), int(raw["version"]))


def _serialize_scope(scope: ReadScope) -> dict[str, object]:
    is_access = isinstance(scope, AccessContext)
    return {
        "tenant_id": scope.tenant_id,
        "principal_id": scope.principal_id,
        "read_spaces": [_serialize_space(s) for s in scope.read_spaces],
        "write_spaces": [_serialize_space(s) for s in scope.write_spaces] if is_access else [],
        "is_access_context": is_access,
    }


def _serialize_source(source) -> dict[str, object]:
    occurred = source.occurred_at.isoformat() if source.occurred_at is not None else None
    return {
        "ref": _serialize_ref(source.ref),
        "speaker": source.speaker,
        "text": source.text,
        "occurred_at": occurred,
        "locator": dict(source.locator) if source.locator else {},
        "withdrawn": bool(source.withdrawn),
    }


def _deserialize_evidence(raw: dict[str, object]) -> Evidence:
    spans = tuple(
        TextSpan(int(s["start_char"]), int(s["end_char"]))
        for s in (raw.get("spans") or ())
    )
    selectors = tuple(
        SourceSelector(_deserialize_ref(sel["source"]), dict(sel.get("locator") or {}))
        for sel in (raw.get("source_selectors") or ())
    )
    return Evidence(
        ref=_deserialize_ref(raw["ref"]),
        layer=str(raw.get("layer") or "source"),
        title=str(raw.get("title") or ""),
        text=str(raw.get("text") or ""),
        subject=str(raw.get("subject") or ""),
        speaker=str(raw.get("speaker") or ""),
        occurred_at=_parse_iso(raw.get("occurred_at")),
        valid_from=_parse_iso(raw.get("valid_from")),
        valid_until=_parse_iso(raw.get("valid_until")),
        score=float(raw.get("score") or 0.0),
        sources=tuple(_deserialize_ref(r) for r in (raw.get("sources") or ())),
        spans=spans,
        delivery_group=tuple(_deserialize_ref(r) for r in (raw.get("delivery_group") or ())),
        source_selectors=selectors,
        request_only=bool(raw.get("request_only")),
    )


def _deserialize_receipt(raw: dict[str, object]) -> CommitReceipt:
    return CommitReceipt(
        ref=_deserialize_ref(raw["ref"]),
        operation_id=str(raw.get("operation_id") or ""),
        seq=int(raw.get("seq") or 0),
    )


def find_node_binary() -> str:
    candidates = [
        os.environ.get("BEST_MEMORY_NODE"),
        str(Path.home() / "best-memory-eval/node/bin/node"),
        shutil.which("node"),
    ]
    for path in candidates:
        if path and Path(path).is_file() and os.access(path, os.X_OK):
            return path
    raise RuntimeError(
        "Node.js >= 22 is required for TypeScript BestMemory evaluation. "
        "Set BEST_MEMORY_NODE or install Node 24 into ~/best-memory-eval/node."
    )


def _find_ts_deps_dir(repo_root: Path) -> Path | None:
    candidates = [
        os.environ.get("BEST_MEMORY_TS_DEPS"),
        str(Path.home() / "best-memory-eval/ts-env/node_modules"),
        str(repo_root / "node_modules"),
    ]
    for path in candidates:
        if path and Path(path).is_dir():
            return Path(path)
    return None


def _find_tsc_binary(repo_root: Path, ts_deps: Path | None) -> str | None:
    candidates = [
        str(ts_deps / ".bin/tsc") if ts_deps else None,
        str(repo_root / "node_modules/.bin/tsc"),
        str(Path.home() / "best-memory-eval/ts-env/node_modules/.bin/tsc"),
        shutil.which("tsc"),
    ]
    for path in candidates:
        if path and Path(path).is_file() and os.access(path, os.X_OK):
            return path
    return None


def ensure_ts_built(packages_root: Path) -> tuple[str, Path, Path, Path | None]:
    """确保 packages/vfs/typescript 与 packages/memory/typescript 已编译出 dist/*.mjs。"""
    node_bin = find_node_binary()
    repo_root = packages_root.parent
    ts_deps = _find_ts_deps_dir(repo_root)
    vfs_dir = packages_root / "vfs/typescript"
    mem_dir = packages_root / "memory/typescript"
    bridge = mem_dir / "dist/eval-bridge.mjs"
    vfs_dist = vfs_dir / "dist/index.mjs"
    loader = mem_dir / "eval-loader.mjs"
    with _BUILD_LOCK:
        if packages_root not in _BUILT_ROOTS:
            need_build = not bridge.is_file() or not vfs_dist.is_file()
            if not need_build:
                bridge_mtime = bridge.stat().st_mtime
                for src in (*mem_dir.glob("src/**/*.mts"), *vfs_dir.glob("src/**/*.mts")):
                    if src.stat().st_mtime > bridge_mtime:
                        need_build = True
                        break
            if need_build:
                tsc = _find_tsc_binary(repo_root, ts_deps)
                if not tsc:
                    raise RuntimeError(
                        "Cannot compile TypeScript BestMemory: tsc not found. "
                        "Install typescript in ~/best-memory-eval/ts-env or run pnpm run build:memory."
                    )
                node_dir = str(Path(node_bin).parent)
                env = dict(os.environ, PATH=node_dir + os.pathsep + os.environ.get("PATH", ""))
                # Ensure type resolution for best-vfs / smol-toml / zod when compiling in an isolated checkout
                if ts_deps and not (mem_dir / "node_modules").exists() and not (repo_root / "node_modules").exists():
                    nm = repo_root / "node_modules"
                    nm.mkdir(exist_ok=True)
                    for pkg in ("smol-toml", "zod", "@types"):
                        src_pkg = ts_deps / pkg
                        dst_pkg = nm / pkg
                        if src_pkg.exists() and not dst_pkg.exists():
                            dst_pkg.symlink_to(src_pkg, target_is_directory=True)
                    vfs_link = nm / "best-vfs"
                    if not vfs_link.exists():
                        vfs_link.symlink_to(vfs_dir, target_is_directory=True)
                subprocess.run(
                    [node_bin, tsc, "-p", str(vfs_dir / "tsconfig.json"), "--noEmitOnError", "false"],
                    check=False,
                    env=env,
                    stdout=subprocess.DEVNULL,
                )
                if not vfs_dist.is_file():
                    subprocess.run([node_bin, tsc, "-p", str(vfs_dir / "tsconfig.json")], check=True, env=env)
                subprocess.run(
                    [node_bin, tsc, "-p", str(mem_dir / "tsconfig.json"), "--skipLibCheck"],
                    check=True,
                    env=env,
                )
            _BUILT_ROOTS.add(packages_root)
    return node_bin, bridge, loader, ts_deps


class _TsEventBus:
    def __init__(self) -> None:
        self._listeners: dict[str, list[Callable]] = {}

    def subscribe(self, name: str, callback: Callable):
        bucket = self._listeners.setdefault(name, [])
        bucket.append(callback)

        def unsubscribe() -> None:
            if callback in bucket:
                bucket.remove(callback)

        return unsubscribe

    async def emit(self, event: dict[str, object]) -> None:
        name = str(event.get("name") or "")
        payload = SimpleNamespace(
            name=name,
            processor=event.get("processor"),
            refs=tuple(_deserialize_ref(r) for r in (event.get("refs") or ())),
        )
        for fn in list(self._listeners.get(name, ())):
            result = fn(payload)
            if asyncio.iscoroutine(result):
                await result


class _TsStoreProxy:
    def __init__(self, rpc: Callable) -> None:
        self._rpc = rpc

    async def candidates(self, scope: ReadScope):
        raw = await self._rpc("store.candidates", {"scope": _serialize_scope(scope)})
        return tuple(_deserialize_ref(r) for r in raw)

    async def source(self, ref: SourceRef):
        raw = await self._rpc("store.source", {"ref": _serialize_ref(ref)})
        if raw is None:
            return None
        return SimpleNamespace(
            ref=_deserialize_ref(raw["ref"]),
            speaker=raw.get("speaker") or "",
            occurred_at=_parse_iso(raw.get("occurred_at")),
            locator=raw.get("locator") or {},
            withdrawn=bool(raw.get("withdrawn")),
        )

    async def record(self, ref: MemoryRef):
        raw = await self._rpc("store.record", {"ref": _serialize_ref(ref)})
        if raw is None:
            return None
        return SimpleNamespace(
            ref=_deserialize_ref(raw["ref"]),
            layer=raw.get("layer") or "",
            title=raw.get("title") or "",
            subject=raw.get("subject") or "",
            speaker=raw.get("speaker") or "",
            sources=tuple(_deserialize_ref(r) for r in (raw.get("sources") or ())),
            parents=tuple(_deserialize_ref(r) for r in (raw.get("parents") or ())),
            file_key=raw.get("file_key"),
            withdrawn=bool(raw.get("withdrawn")),
        )


class _StubRecallStrategy:
    """让 RecallArchive 无需触碰内部管道即可兼容挂接。"""

    def __init__(self) -> None:
        async def _noop(*args, **kwargs):
            return ()

        self.fusion = SimpleNamespace(fuse_rounds=_noop)
        self.composer = SimpleNamespace(compose=_noop)
        self.recall = _noop


class TsExecutionMemory:
    def __init__(self, rpc: Callable) -> None:
        self._rpc = rpc

    async def complete(
        self,
        engine,
        access: AccessContext,
        messages,
        feedback=None,
        *,
        task_intent: str | None = None,
        execution_receipts=None,
        allowed_refs=None,
    ):
        fb = None
        if feedback is not None:
            fb = {
                "execution_id": feedback.execution_id,
                "succeeded": bool(feedback.succeeded),
                "observations": [_serialize_ref(r) for r in (feedback.observations or ())],
                "reward": feedback.reward,
                "environment_id": getattr(feedback, "environment_id", None),
            }
        raw = await self._rpc(
            "execution.complete",
            {
                "access": _serialize_scope(access),
                "messages": [_serialize_ref(r) for r in messages],
                "task_intent": task_intent,
                "feedback": fb,
                "execution_receipts": (
                    [_serialize_ref(r) for r in execution_receipts]
                    if execution_receipts is not None
                    else None
                ),
            },
        )
        return _deserialize_receipt(raw) if raw else None

    async def record_feedback(self, engine, access: AccessContext, usage, feedback):
        raw = await self._rpc(
            "execution.feedback",
            {
                "access": _serialize_scope(access),
                "usage": {"ref": _serialize_ref(usage.ref), "stage": str(usage.stage)},
                "feedback": {
                    "execution_id": feedback.execution_id,
                    "succeeded": bool(feedback.succeeded),
                    "observations": [_serialize_ref(r) for r in (feedback.observations or ())],
                    "reward": feedback.reward,
                    "environment_id": getattr(feedback, "environment_id", None),
                },
            },
        )
        return _deserialize_receipt(raw) if raw else None


class TsMemoryEngine:
    def __init__(self, rpc: Callable, events: _TsEventBus) -> None:
        self._rpc = rpc
        self.events = events
        self.store = _TsStoreProxy(rpc)
        self.recall_strategy = _StubRecallStrategy()
        self.processors: dict[str, object] = {}
        self.eager_processors: tuple[str, ...] = ()

    async def observe(
        self,
        access: AccessContext,
        space: SpaceRef,
        sources,
        *,
        wait_for: WaitFor = WaitFor.PUBLISHED,
    ):
        wf = wait_for.value if hasattr(wait_for, "value") else str(wait_for)
        raw = await self._rpc(
            "observe",
            {
                "access": _serialize_scope(access),
                "space": _serialize_space(space),
                "sources": [_serialize_source(s) for s in sources],
                "wait_for": wf,
            },
        )
        return tuple(_deserialize_receipt(r) for r in raw)

    async def recall(
        self,
        scope: ReadScope,
        query: str,
        budget: int,
        *,
        limit: int | None = None,
        allowed_refs=None,
        at: datetime | None = None,
        historical: bool = False,
        attributes=None,
        overhead=None,
        trace=None,
        **kwargs,
    ):
        item_overhead = 0
        separator_overhead = 0
        if callable(overhead):
            sample = Evidence(
                ref=SourceRef(SpaceRef("t", "s"), "inline", "probe", "1"),
                layer="source",
                title="t",
                text="x",
                subject="",
                speaker="user",
                occurred_at=None,
                score=1.0,
            )
            try:
                first_cost = int(overhead(sample, 0))
                second_cost = int(overhead(sample, 1))
                item_overhead = max(0, first_cost)
                separator_overhead = max(0, second_cost - first_cost)
            except Exception:
                pass
        if hasattr(self.recall_strategy, "recall") and callable(self.recall_strategy.recall):
            await self.recall_strategy.recall(
                SimpleNamespace(request=SimpleNamespace(query=query))
            )
        analytics = isinstance(trace, RecallTrace)
        archive = isinstance(trace, ArchiveRecallTrace)
        raw = await self._rpc(
            "recall",
            {
                "scope": _serialize_scope(scope),
                "query": query,
                "budget": int(budget),
                **({"limit": int(limit)} if limit is not None else {}),
                **(
                    {"allowed_refs": [_serialize_ref(r) for r in allowed_refs]}
                    if allowed_refs is not None
                    else {}
                ),
                **({"at": at.isoformat()} if at is not None else {}),
                "historical": bool(historical),
                **({"attributes": dict(attributes)} if attributes else {}),
                "item_overhead": item_overhead,
                "separator_overhead": separator_overhead,
                **({"trace": True, "trace_composition": trace.composition is not None} if analytics else {}),
                **({"archive_evidence_stages": True} if archive else {}),
            },
        )
        items = tuple(_deserialize_evidence(e) for e in raw["evidence"])
        if trace is not None:
            timings = raw.get("timings_ms") or {}
            if hasattr(trace, "timings_ms") and isinstance(trace.timings_ms, dict):
                trace.timings_ms.update(timings)
        if analytics and (diagnostics := raw.get("trace")) is not None:
            trace.stages.extend(tuple(row) for row in diagnostics["stages"])
            trace.has_request_only_candidates |= diagnostics["has_request_only_candidates"]
            if trace.composition is not None:
                trace.composition.extend(CompositionDecision(**decision) for decision in diagnostics["composition"])
            if archive and not trace.has_request_only_candidates:
                trace.typescript = {
                    "channels": diagnostics.get("channels", {}),
                    "evidence_stages": diagnostics.get("evidence_stages"),
                }
        return items

    async def sync_index(self, access: AccessContext, space: SpaceRef):
        await self._rpc(
            "sync_index",
            {"access": _serialize_scope(access), "space": _serialize_space(space)},
        )

    async def run_processor(self, access: AccessContext, space: SpaceRef, name: str):
        raw = await self._rpc(
            "run_processor",
            {
                "access": _serialize_scope(access),
                "space": _serialize_space(space),
                "name": name,
            },
        )
        return tuple(_deserialize_receipt(r) for r in raw)

    async def compact_frontier(
        self, access: AccessContext, refs, *, generation, fanout, max_input_chars, limit, max_chars,
        group_by_character_budget=False,
    ):
        raw = await self._rpc(
            "compact_frontier",
            {
                "access": _serialize_scope(access),
                "refs": [_serialize_ref(ref) for ref in refs],
                "generation": generation,
                "fanout": fanout,
                "max_input_chars": max_input_chars,
                "limit": limit,
                "max_chars": max_chars,
                "group_by_character_budget": group_by_character_budget,
            },
        )
        return tuple(_deserialize_evidence(item) for item in raw)

    async def read_evidence(self, scope: ReadScope, ref: SourceRef | MemoryRef, *, query: str | None = None):
        raw = await self._rpc(
            "read_evidence",
            {"scope": _serialize_scope(scope), "ref": _serialize_ref(ref), "query": query},
        )
        return _deserialize_evidence(raw) if raw is not None else None

    async def read_evidence_batch(self, scope: ReadScope, refs, *, query: str | None = None):
        raw = await self._rpc(
            "read_evidence_batch",
            {
                "scope": _serialize_scope(scope),
                "refs": [_serialize_ref(r) for r in refs],
                "query": query,
            },
        )
        return tuple(_deserialize_evidence(e) for e in raw)


class _TsRuntimeProxy:
    def __init__(self, execution: TsExecutionMemory | None) -> None:
        self._execution = execution
        self.ports: dict[str, list[str]] = (
            {"execution_memory": ["execution"]} if execution is not None else {}
        )
        self.plan: list = []
        self.instances: dict[str, object] = (
            {"execution": execution} if execution is not None else {}
        )

    def unique(self, port: str, _cls=None):
        if port == "execution_memory" and self._execution is not None:
            return self._execution
        raise KeyError(f"TS runtime bridge has no unique binding for port {port}")


@dataclass
class _TsConfigProxy:
    storage: str = "store"
    recall: str = "recall"
    processors: tuple[str, ...] = ()
    eager_processors: tuple[str, ...] = ()
    schedules: tuple = ()
    connections: tuple[SourceConnection, ...] = field(
        default_factory=lambda: (
            SourceConnection("inline", "inline", {}, SourcePolicy()),
        )
    )


class TsBridgeError(RuntimeError):
    """A bridge failure with request provenance for evaluation receipts."""

    def __init__(self, message: str, operation: str, stage: str, *,
                 error_type: object = None, host_operation: object = None) -> None:
        super().__init__(message)
        self.details = {"operation": operation, "stage": stage}
        if isinstance(error_type, str) and error_type.isidentifier():
            self.details["error_type"] = error_type
        if isinstance(host_operation, str) and all(part.isidentifier() for part in host_operation.split(".")):
            self.details["host_operation"] = host_operation


class TsBestMemoryApp:
    """兼容 Python BestMemory async context manager 的 TypeScript 引擎代理。"""

    def __init__(
        self,
        *,
        packages_root: Path,
        preset: str = "qwen38-27b",
        embedding=None,
        model=None,
        scorer=None,
        host_ranker: bool = False,
        storage_root: Path | None = None,
        config_file: Path | None = None,
    ) -> None:
        self._packages_root = packages_root
        self._preset = preset
        self._embedding = embedding
        self._model = model
        self._scorer = scorer or (embedding if isinstance(embedding, PairScorer) else None)
        self._host_ranker = host_ranker
        self._storage_root = storage_root
        self._config_file = config_file

        self._proc: asyncio.subprocess.Process | None = None
        self._reader_task: asyncio.Task | None = None
        self._stderr_task: asyncio.Task | None = None
        self._stderr_tail = b""
        self._reader_error: str | None = None
        self._write_lock = asyncio.Lock()
        self._next_id = 1
        self._pending: dict[int, tuple[str, asyncio.Future]] = {}
        self._events = _TsEventBus()
        self.engine = TsMemoryEngine(self._rpc, self._events)
        self.config = _TsConfigProxy()
        self.runtime = _TsRuntimeProxy(None)
        self.assembly: dict[str, object] = {}
        self._meta: dict[str, object] = {}

    async def __aenter__(self) -> TsBestMemoryApp:
        node_bin, bridge, loader, ts_deps = ensure_ts_built(self._packages_root)
        env = dict(os.environ)
        if ts_deps is not None:
            env["BEST_MEMORY_TS_DEPS"] = str(ts_deps)
        self._proc = await asyncio.create_subprocess_exec(
            node_bin,
            "--no-warnings",
            "--import",
            str(loader),
            str(bridge),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            limit=64 * 1024 * 1024,
            env=env,
        )
        self._reader_error = None
        self._stderr_tail = b""
        assert self._proc.stderr is not None
        self._stderr_task = asyncio.create_task(self._drain_stderr(self._proc.stderr))
        self._reader_task = asyncio.create_task(self._read_loop())
        try:
            meta = await self._rpc(
                "init",
                {
                    "preset": self._preset,
                    "has_embedding": self._embedding is not None,
                    "has_model": self._model is not None,
                    "has_scorer": self._scorer is not None,
                    "host_ranker": self._host_ranker,
                    "storage_root": str(self._storage_root) if self._storage_root else None,
                    "config_file": str(self._config_file) if self._config_file else None,
                },
            )
        except BaseException:
            await self.close()
            raise
        self._meta = meta
        self.config = _TsConfigProxy(
            storage=str(meta.get("storage") or "store"),
            recall=str(meta.get("recall") or "recall"),
            processors=tuple(meta.get("processors") or ()),
            eager_processors=tuple(meta.get("eager_processors") or ()),
        )
        self.engine.eager_processors = self.config.eager_processors
        self.runtime = _TsRuntimeProxy(
            TsExecutionMemory(self._rpc) if meta.get("has_execution") else None
        )
        self.assembly = {
            "engine_runtime": "typescript",
            "node_version": meta.get("node_version"),
            "factory_sha256": None,
            "settings_sha256": meta["settings_sha256"],
            "storage": self.config.storage,
            "recall": self.config.recall,
            "processors": list(self.config.processors),
            "eager_processors": list(self.config.eager_processors),
            "scheduled_processors": [],
            "bindings": meta.get("bindings") or [],
            "preset": meta.get("preset"),
            "preset_version": meta.get("preset_version"),
        }
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.close()

    def describe(self) -> dict[str, object]:
        return {
            "preset": self._meta.get("preset", self._preset),
            "version": self._meta.get("preset_version"),
            "target_model": self._meta.get("target_model"),
            "engine_runtime": "typescript",
            "node_version": self._meta.get("node_version"),
        }

    async def close(self) -> None:
        proc = self._proc
        if proc is None:
            return
        self._proc = None
        try:
            if proc.returncode is None and self._reader_error is None:
                await asyncio.wait_for(self._rpc("close", {}, proc=proc), timeout=5.0)
        except Exception:
            pass
        try:
            if proc.stdin is not None:
                proc.stdin.close()
        except Exception:
            pass
        try:
            await asyncio.wait_for(proc.wait(), timeout=5.0)
        except Exception:
            proc.kill()
            await proc.wait()
        for task in (self._reader_task, self._stderr_task):
            if task is not None:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
        self._reader_task = self._stderr_task = None

    async def _drain_stderr(self, stream: asyncio.StreamReader) -> None:
        try:
            while chunk := await stream.read(8192):
                self._stderr_tail = (self._stderr_tail + chunk)[-400:]
        except OSError:
            pass

    async def _send(self, payload: dict[str, object], *, proc=None) -> None:
        proc = proc or self._proc
        if proc is None or proc.stdin is None:
            raise RuntimeError("TS BestMemory bridge process is not running")
        # Node readline treats literal U+2028 and U+2029 as frame boundaries.
        message = json.dumps(payload, ensure_ascii=False)
        message = message.replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
        line = (message + "\n").encode("utf-8")
        async with self._write_lock:
            proc.stdin.write(line)
            await proc.stdin.drain()

    async def _rpc(self, method: str, params: dict[str, object], *, proc=None):
        if self._reader_error is not None:
            raise TsBridgeError(self._reader_error, method, "transport")
        req_id = self._next_id
        self._next_id += 1
        loop = asyncio.get_running_loop()
        fut: asyncio.Future = loop.create_future()
        self._pending[req_id] = (method, fut)
        try:
            await self._send({"id": req_id, "method": method, "params": params}, proc=proc)
            return await fut
        finally:
            self._pending.pop(req_id, None)

    async def _handle_host_call(
        self, call_id: int, method: str, params: dict[str, object], *, proc: asyncio.subprocess.Process,
    ) -> None:
        try:
            if method == "embedding.embed":
                vectors = await self._embedding.embed(list(params["texts"]))
                result = [[float(x) for x in vec] for vec in vectors]
            elif method == "embedding.embed_query":
                if hasattr(self._embedding, "embed_query"):
                    vec = await self._embedding.embed_query(str(params["query"]))
                else:
                    vec = (await self._embedding.embed([str(params["query"])]))[0]
                result = [float(x) for x in vec]
            elif method == "scorer.score":
                scores = await self._scorer.score(str(params["query"]), list(params["texts"]))
                result = [float(x) for x in scores]
            elif method == "model.complete":
                result = await self._model.complete(str(params["system"]), str(params["prompt"]))
            elif method == "model.complete_json":
                result = await self._model.complete_json(
                    str(params["system"]),
                    str(params["prompt"]),
                    schema=dict(params["schema"]),
                )
            elif method == "model.generate":
                result = await self._model.generate(str(params["task"]), params["input"])
            else:
                raise ValueError(f"Unsupported host callback: {method}")
            await self._send({"host_result": call_id, "result": result}, proc=proc)
        except Exception as err:
            await self._send(
                {"host_result": call_id, "error": {"type": type(err).__name__, "message": str(err)}},
                proc=proc,
            )

    def _fail_pending(self, message: str) -> None:
        if self._reader_error is None:
            self._reader_error = message
        for method, future in self._pending.values():
            if not future.done():
                future.set_exception(TsBridgeError(self._reader_error, method, "transport"))
        self._pending.clear()

    async def _read_loop(self) -> None:
        proc = self._proc
        assert proc is not None and proc.stdout is not None
        callbacks: set[asyncio.Task[None]] = set()

        def callback_finished(task: asyncio.Task[None]) -> None:
            callbacks.discard(task)
            if not task.cancelled() and (error := task.exception()) is not None:
                self._fail_pending(f"TS BestMemory bridge host callback reply failed ({type(error).__name__})")

        message = "TS BestMemory bridge exited unexpectedly"
        try:
            while True:
                raw_line = await proc.stdout.readline()
                if not raw_line:
                    break
                text = raw_line.decode("utf-8", errors="replace").strip()
                if not text:
                    continue
                msg = json.loads(text)
                if not isinstance(msg, dict):
                    raise ValueError("expected a bridge message object")
                if "host_call" in msg:
                    callback = asyncio.create_task(
                        self._handle_host_call(
                            int(msg["host_call"]), str(msg["method"]), dict(msg.get("params") or {}), proc=proc,
                        )
                    )
                    callbacks.add(callback)
                    callback.add_done_callback(callback_finished)
                elif "event" in msg:
                    asyncio.create_task(self._events.emit(dict(msg["event"])))
                elif "id" in msg:
                    request_id = int(msg["id"])
                    if request_id == 0:
                        message = "TS BestMemory bridge rejected a request frame"
                        break
                    pending = self._pending.get(request_id)
                    if pending is None:
                        continue
                    method, future = pending
                    if future.done():
                        continue
                    if error := msg.get("error"):
                        error_type, host_operation = error.get("type"), error.get("host_operation")
                        stage = "host_callback" if host_operation is not None else "engine"
                        future.set_exception(TsBridgeError(
                            f"TS BestMemory error ({error_type}): {error.get('message')}",
                            method, stage, error_type=error_type, host_operation=host_operation,
                        ))
                    else:
                        future.set_result(msg.get("result"))
                else:
                    raise ValueError("unrecognized bridge message")
        except Exception as error:
            message = f"TS BestMemory bridge reader failed ({type(error).__name__})"
        finally:
            # Fail callers before waiting for subprocess shutdown or stderr EOF.
            stderr_text = self._stderr_tail.decode("utf-8", errors="replace").strip()
            if stderr_text:
                message += f": {stderr_text}"
            self._fail_pending(message)
            # Release host model and embedding work owned by this bridge.
            for callback in callbacks:
                callback.cancel()
            if callbacks:
                await asyncio.gather(*callbacks, return_exceptions=True)
