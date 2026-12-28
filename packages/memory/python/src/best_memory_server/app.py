"""可独立运行的 HTTP 传输层，记忆、授权解析及调度由 SDK 装配。"""

from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import asdict
import logging
from typing import TypeVar
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request, Response, Security
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from best_memory import AccessContext, BestMemory, ReadScope, RecallTrace, SpaceRef
from best_memory.engine import MemoryEngine, RuntimeState
from best_memory.models import Evidence
from best_memory.ports import AccessResolver, VersionConflict
from best_memory.plugins.consolidation import Consolidator
from best_memory.plugins.experience.completion import ExecutionMemory
from best_memory.plugins.experience.feedback import FeedbackRecorder, MemoryUsage
from best_memory.plugins.views.view import MemoryView

from .auth import BearerRequest, local_access
from .contracts import (
    ContextBody, EvidenceBatchBody, EvidenceBody, ExecutionBody, FeedbackBody, ObserveBody, ProcessorBody,
    ProgressBody, RecallBody, SummaryBody, ViewObserve, ViewPath, ViewSearch, ViewSelection,
    evidence_payload, receipt_payload, ref_payload,
)


_BEARER = HTTPBearer(auto_error=False)
_LOG = logging.getLogger(__name__)
_Port = TypeVar("_Port")


def active_engine(request: Request) -> MemoryEngine:
    """只允许服务就绪期间调用记忆引擎。"""
    engine = request.app.state.memory.engine
    if engine is None or engine.state != RuntimeState.READY:
        raise HTTPException(503, "Memory service is not ready")
    return engine


async def authenticate(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Security(_BEARER)],
) -> ReadScope:
    """每次独立解析主体，凭据及请求参数均不能直接成为 ACL。"""
    active_engine(request)
    if credentials is not None and credentials.credentials:
        try:
            access = await request.app.state.resolve_access(BearerRequest(credentials.credentials))
        except PermissionError:
            pass
        else:
            if not isinstance(access, ReadScope):
                raise TypeError("Access resolver must return a trusted scope")
            return access
    raise HTTPException(401, "Invalid bearer credentials", headers={"WWW-Authenticate": "Bearer"})


Engine = Annotated[MemoryEngine, Depends(active_engine)]
Principal = Annotated[ReadScope, Depends(authenticate)]


def write_scope(access: ReadScope, key: str) -> tuple[AccessContext, SpaceRef]:
    """写入及其派生任务仅继承本次写入目标的授权。"""
    space = SpaceRef(access.tenant_id, key)
    if not isinstance(access, AccessContext) or space not in access.write_spaces:
        raise HTTPException(403, "Requested space is outside the write grant")
    return AccessContext(access.tenant_id, access.principal_id,
                         access.read_spaces.intersection((space,)), frozenset((space,))), space


def timestamped_line_overhead(item: Evidence, _: int) -> int:
    """为时间、说话人、冒号和换行预留字符，正文仍按 SDK 的预算裁剪。"""
    return len(item.occurred_at.isoformat() if item.occurred_at else "") + len(item.speaker) + 4


def create_app(memory: BestMemory, *, access_resolver: AccessResolver | None = None) -> FastAPI:
    """把一个由服务持有的 SDK 运行时挂到 ASGI 生命周期。"""
    if access_resolver is not None and memory.config.access:
        raise ValueError("Configure one HTTP access resolver")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if memory.config.access:
            resolve = memory.resolve_access
        else:
            resolve = (access_resolver or local_access()).resolve
        async with memory:
            app.state.resolve_access = resolve
            yield

    app = FastAPI(title="BestMemory", lifespan=lifespan)
    app.state.memory = memory

    @app.middleware("http")
    async def protect_response(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        try:
            response = await call_next(request)
        except Exception as error:
            _LOG.error("Memory HTTP request failed: %s", type(error).__name__)
            response = JSONResponse(status_code=500, content={"detail": "Memory operation failed"})
        # 动态结果和普通证据都可能包含用户私有数据。
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError):
        # 框架默认会回显无效字段的原始内容，正文与参数不进入错误响应。
        errors = [{"loc": error["loc"], "type": error["type"]} for error in exc.errors()]
        return JSONResponse(status_code=422, content={"detail": errors})

    @app.exception_handler(PermissionError)
    async def forbidden(_: Request, exc: PermissionError):
        return JSONResponse(status_code=403, content={"detail": "Operation is outside the authorized scope"})

    @app.exception_handler(ValueError)
    async def bad_input(_: Request, exc: ValueError):
        return JSONResponse(status_code=400, content={"detail": "Operation violates the memory contract"})

    @app.exception_handler(VersionConflict)
    async def conflict(_: Request, exc: VersionConflict):
        return JSONResponse(status_code=409, content={"detail": "The supplied version conflicts with the stored state"})

    async def open_view(name: str, body: ViewSelection, access: ReadScope) -> MemoryView:
        if name not in memory.config.views:
            raise HTTPException(404, "View is unavailable")
        scope = body.scope(access)
        if isinstance(body, ViewObserve) and isinstance(access, AccessContext):
            scope = AccessContext(scope.tenant_id, scope.principal_id, scope.read_spaces,
                                  access.write_spaces & scope.read_spaces)
        return await memory.open_view(name, scope, body.request(), allowed_refs=body.refs(scope))

    def service_plugin(port: str, contract: type[_Port]) -> _Port:
        names = memory.runtime.ports.get(port, ())
        if len(names) != 1:
            raise HTTPException(404, "Operation requires one configured service plugin")
        return memory.runtime.get(names[0], contract)

    @app.get("/healthz")
    async def health(engine: Engine):
        return {"status": engine.state}

    @app.get("/v1/status")
    async def status(engine: Engine, access: Principal):
        info = memory.describe()
        return {
            "preset": info["preset"], "preset_version": info["version"],
            "state": engine.state, "tenant_id": access.tenant_id, "principal_id": access.principal_id,
            "read_spaces": sorted(space.space_id for space in access.read_spaces),
            "write_spaces": sorted(space.space_id for space in access.write_spaces)
            if isinstance(access, AccessContext) else [],
        }

    @app.post("/v1/observations")
    async def observe(body: ObserveBody, engine: Engine, access: Principal):
        scoped, space = write_scope(access, body.space_id)
        sources, expectations = body.resolve_batch(space)
        receipts = await engine.observe(
            scoped, space, sources, wait_for=body.wait_for, expected_previous_versions=expectations,
        )
        return {"receipts": [receipt_payload(receipt) for receipt in receipts]}

    @app.post("/v1/recall")
    async def recall(body: RecallBody, engine: Engine, access: Principal):
        scope = body.scope(access)
        trace = (
            RecallTrace(composition=body.include_composition, timing=body.include_trace)
            if body.include_trace or body.include_composition else None
        )
        items = await engine.recall(
            scope, body.query, body.budget, limit=body.limit, at=body.at, historical=body.historical,
            allowed_refs=body.refs(scope), source_queries=tuple(query.resolve(scope) for query in body.source_queries),
            overhead=timestamped_line_overhead if body.layout == "timestamped_lines" else None, trace=trace,
            attributes=body.attributes,
        )
        result = {"evidence": [evidence_payload(item) for item in items]}
        if trace is not None:
            if body.include_trace:
                result["trace"] = trace.stages
                result["timings_ms"] = trace.timings_ms
            if trace.composition is not None:
                result["composition_decisions"] = (
                    None if trace.has_request_only_candidates else [asdict(decision) for decision in trace.composition]
                )
        return result

    @app.post("/v1/evidence")
    async def evidence(body: EvidenceBody, engine: Engine, access: Principal):
        scope = body.scope(access)
        item = await engine.read_evidence(
            scope, body.ref.resolve(scope.tenant_id), query=body.query,
            at=body.at, historical=body.historical, allowed_refs=body.refs(scope),
        )
        if item is None:
            raise HTTPException(404, "Evidence is unavailable")
        return evidence_payload(item)

    @app.post("/v1/evidence/batch")
    async def evidence_batch(body: EvidenceBatchBody, engine: Engine, access: Principal):
        """在同一次授权与版本复核中，按宿主提供的顺序交付可读证据。"""
        scope = body.scope(access)
        items = await engine.read_evidence_batch(
            scope, (ref.resolve(scope.tenant_id) for ref in body.ordered_refs),
            query=body.query, allowed_refs=body.refs(scope),
        )
        return {"evidence": [evidence_payload(item) for item in items]}

    @app.post("/v1/summaries/compact")
    async def compact_summary(body: SummaryBody, engine: Engine, access: Principal):
        """由后台调用方触发已装配的摘要插件，返回有序版本。"""
        scoped, space = write_scope(access, body.ordered_refs[0].space_id)
        refs = tuple(ref.resolve(scoped.tenant_id) for ref in body.ordered_refs)
        if space not in scoped.read_spaces or any(ref.space != space for ref in refs):
            raise HTTPException(403, "Summary requires one readable and writable space")
        consolidator = service_plugin("consolidator", Consolidator)
        frontier = await consolidator.compact(
            engine, scoped, refs, subject=body.subject, limit=body.limit, budget=body.budget,
        )
        return {"refs": [ref_payload(ref) for ref in frontier]}

    @app.post("/v1/context")
    async def context(body: ContextBody, access: Principal):
        profile = body.profile or body.view or "default"
        if profile not in memory._injections:
            raise HTTPException(404, "Injection profile is unavailable")
        if body.view is not None and body.view not in memory.config.views:
            raise HTTPException(404, "View is unavailable")
        scope = body.scope(access)
        trace = RecallTrace(timing=True) if body.include_trace else None
        context = await memory.resolve_context(
            scope, body.request(), body.budget,
            profile=profile, view=body.view, allowed_refs=body.refs(scope), trace=trace,
        )
        result = {
            "items": [{"key": item.key, "text": item.text,
                       "evidence": evidence_payload(item.evidence) if item.evidence else None}
                      for item in context.items],
            "missing": [asdict(item) for item in context.missing],
        }
        if trace is not None:
            result["timings_ms"] = trace.timings_ms
        return result

    @app.post("/v1/views/{name}/search")
    async def search_view(name: str, body: ViewSearch, access: Principal):
        view = await open_view(name, body, access)
        try:
            items = await view.search(body.query, body.budget, body.path, limit=body.limit, attributes=body.attributes)
        except FileNotFoundError:
            raise HTTPException(404, "Virtual directory is unavailable") from None
        return {"evidence": [evidence_payload(item) for item in items]}

    @app.post("/v1/views/{name}/observations")
    async def observe_view(name: str, body: ViewObserve, access: Principal):
        view = await open_view(name, body, access)
        sources, expectations = body.resolve_batch(view.write_target(body.path))
        receipts = await view.observe(body.path, sources, wait_for=body.wait_for, expected_previous_versions=expectations)
        return {"receipts": [receipt_payload(receipt) for receipt in receipts]}

    @app.post("/v1/views/{name}/list")
    async def list_view(name: str, body: ViewPath, access: Principal):
        view = await open_view(name, body, access)
        entries = await view.list(body.path)
        return {"entries": [
            {"name": entry.name, "description": entry.description,
             "kind": "index" if entry.synthetic else "directory" if entry.directories else "file",
             "ref": ref_payload(entry.file.memory_ref) if entry.file and entry.file.memory_ref else None}
            for entry in entries
        ]}

    @app.post("/v1/views/{name}/file", response_class=PlainTextResponse)
    async def read_view(name: str, body: ViewPath, access: Principal):
        view = await open_view(name, body, access)
        try:
            return await view.read(body.path)
        except (FileNotFoundError, IsADirectoryError):
            raise HTTPException(404, "Virtual file is unavailable") from None

    @app.post("/v1/processors/run")
    async def run_processor(body: ProcessorBody, engine: Engine, access: Principal):
        scoped, space = write_scope(access, body.space_id)
        if body.processor not in engine.processors:
            raise HTTPException(404, "Processor is unavailable")
        receipts = await engine.run_processor(scoped, space, body.processor)
        return {"receipts": [receipt_payload(receipt) for receipt in receipts]}

    @app.post("/v1/operations/status")
    async def operation_status(body: ProgressBody, engine: Engine, access: Principal):
        scope = body.scope(access)
        space = SpaceRef(scope.tenant_id, body.space_id)
        if space not in scope.read_spaces:
            raise HTTPException(403, "Requested space is outside the read scope")
        read_access = AccessContext(scope.tenant_id, scope.principal_id, frozenset((space,)))
        progress = await engine.status(read_access, space, body.operation_id)
        if progress is None or not scope.permits(progress.receipt.ref, body.refs(scope)):
            raise HTTPException(404, "Operation is unavailable")
        return {"receipt": receipt_payload(progress.receipt), "consumer_offsets": progress.consumer_offsets}

    @app.post("/v1/feedback")
    async def record_feedback(body: FeedbackBody, engine: Engine, access: Principal):
        scoped, _ = write_scope(access, body.target.space_id)
        recorder = service_plugin("feedback", FeedbackRecorder)
        usage = MemoryUsage(body.target.resolve(scoped.tenant_id), body.stage)
        receipt = await recorder.record(engine, scoped, usage, body.outcome(scoped.tenant_id))
        return {"receipt": receipt_payload(receipt)}

    @app.post("/v1/executions")
    async def record_execution(body: ExecutionBody, engine: Engine, access: Principal):
        scoped, _ = write_scope(access, body.messages[0].space_id)
        execution = service_plugin("execution_memory", ExecutionMemory)
        messages = tuple(ref.resolve(scoped.tenant_id) for ref in body.messages)
        receipt = await execution.complete(
            engine, scoped, messages, body.outcome(scoped.tenant_id), task_intent=body.task_intent,
            execution_receipts=tuple(ref.resolve(scoped.tenant_id) for ref in body.execution_receipts),
        )
        return {"receipt": receipt_payload(receipt) if receipt else None}

    return app
