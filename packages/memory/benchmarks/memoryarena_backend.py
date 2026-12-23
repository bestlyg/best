"""MemoryArena 原生 MemoryClient 的本地评估适配器，Agent 和环境仍由官方 runner 执行。"""

import argparse
from contextlib import AsyncExitStack, asynccontextmanager, nullcontext
from datetime import UTC, datetime, timedelta
import json
from pathlib import Path
from time import monotonic
from unittest.mock import patch

import configured_candidate as candidate
from auxiliary_models import open_shared_auxiliary
from local_evaluation import RecallArchive, history_directory, save_history, save_question, write_json
from product_baseline import (
    BUDGET, LIMIT, TRAVEL_ROLES, TRAVEL_ROLE_LABELS, fingerprint, product_memory, selection_digest,
)

from best_memory import AccessContext, Source, SourceRef, SpaceRef, WaitFor, create_memory
from best_memory.plugins.retrieval.composition import EvidenceMeter, MeasuredBudget, MeasuredComposer
from best_memory.plugins.retrieval.chunking import ContextualChunker, SlidingTextChunker
from best_memory.plugins.retrieval.pipeline import IndexProcessor
from best_memory.runtime import IntervalScheduler, IntervalSchedulerConfig, ProcessingSchedule
from onnx_embedding import LocalE5


MEMORY_CONTEXT_OPEN = "<memory_context>\n"
MEMORY_QUERY_SEPARATOR = "\n</memory_context>\nUser: "
TRAJECTORY_EPOCH = datetime(2000, 1, 1, tzinfo=UTC)


def trajectory_timestamp(ordinal):
    """用固定的事件序号重建评估轨迹中来源的时间和顺序。"""
    return TRAJECTORY_EPOCH + timedelta(seconds=ordinal)


def ordered_context(evidence):
    """渲染提交给原生环境的时间序正文，测量与实际输出共用相同次序和分隔符。"""
    return "\n".join(item.text for item in sorted(evidence, key=lambda e: int(e.ref.source_id)))


class ArenaTokenMeter(EvidenceMeter):
    """按原生适配器的分词器与时间序列格式计量上下文。"""

    def __init__(self):
        import tiktoken

        self.tokenizer = tiktoken.encoding_for_model("gpt-4o-mini")

    def item_cost(self, item):
        return len(self.tokenizer.encode(item.text, disallowed_special=())) + 1

    def total_cost(self, items):
        return len(self.tokenizer.encode(ordered_context(items), disallowed_special=()))


class ArenaMemory:
    """每个任务轨迹独立保存官方 runner 交付的观察和行动。"""

    def __init__(self, user_id, embedding, budget, limit, vector_project_matches=True, token_budget=None, *,
                 max_chunks_per_ref=1, logical_timestamps=False, delivery_filters=(), product=False, timings=None,
                 session_order=False, deliveries=None, overflow=None, evidence_plugin=None, assembly=None,
                 allow_host_reservation=False, archive_attempt=None, background=False):
        self.space = SpaceRef("memoryarena", user_id)
        self.access = AccessContext("memoryarena", user_id, frozenset({self.space}), frozenset({self.space}))
        self.timings = [] if timings is None else timings
        self.deliveries = deliveries
        self.history_sha = None
        self.product_context = None
        self.configured_context = None
        self.configured_assembly = None
        self.model = None
        self.archive_directory = None
        self.archive = None
        self.archive_step = 0
        self.formation_calls = 0
        self.background = background
        self.scheduler = None
        self.last_input = None
        self.last_write_ms = None
        self.allow_host_reservation = allow_host_reservation
        self.source_labels = {} if evidence_plugin == TRAVEL_ROLES else None
        if background and (assembly is None or not assembly[1].get("storage")):
            raise ValueError("Background evaluation requires an archived SDK candidate")
        if assembly is not None:
            args, selection, client = assembly
            self.archive_directory = history_directory(args, [user_id, archive_attempt] if archive_attempt else user_id)
            self.configured_context = candidate.open_candidate(args, selection, embedding, client,
                                                                storage_root=self.archive_directory)
            self.token_budget = token_budget
            self.meter = ArenaTokenMeter() if token_budget is not None else None
        elif product:
            if (budget, limit) != (BUDGET, LIMIT) or delivery_filters or max_chunks_per_ref != 1 or vector_project_matches:
                raise ValueError("Product adapter cannot override SDK selection or delivery")
            self.product_context = product_memory(embedding, session_order=session_order, overflow=overflow,
                                                  evidence_plugin=evidence_plugin,
                                                  allow_host_reservation=allow_host_reservation)
            self.token_budget = token_budget
            self.meter = ArenaTokenMeter() if token_budget is not None else None
        else:
            self.engine = create_memory(embedding=embedding, vector_project_matches=vector_project_matches,
                                        max_chunks_per_ref=max_chunks_per_ref)
            self.engine.recall_strategy.chunker = ContextualChunker(SlidingTextChunker(max_chars=800, overlap=160))
            self.engine.recall_strategy.delivery_filters = tuple(delivery_filters)
        self.vectors = embedding is not None
        self.budget = budget
        self.limit = limit
        self.logical_timestamps = logical_timestamps
        self.transport = None
        if not product and assembly is None and token_budget is not None:
            strategy = self.engine.recall_strategy
            self.transport = MeasuredComposer(MeasuredBudget(token_budget), strategy.composer, ArenaTokenMeter())
            strategy.composer = self.transport
        self.ordinal = 0

    async def start(self):
        if self.configured_context is not None:
            app, self.model, self.configured_assembly = await self.configured_context.__aenter__()
            self.engine = app.engine
            if self.archive_directory:
                self.archive = RecallArchive(self.engine.recall_strategy)
            if self.background:
                try:
                    await self.start_background(app)
                except BaseException:
                    await self.configured_context.__aexit__(None, None, None)
                    raise
        elif self.product_context is not None:
            self.engine = await self.product_context.__aenter__()
        else:
            await self.engine.start()

    async def start_background(self, app):
        indexes = [name for name, plugin in self.engine.processors.items() if isinstance(plugin, IndexProcessor)]
        if app.config.schedules or len(indexes) != 1:
            raise ValueError("Background evaluation requires one index processor and host-owned schedules")
        names = tuple(dict.fromkeys((*indexes, *self.engine.eager_processors)))
        schedules = tuple(ProcessingSchedule(self.space, name, 15, "on_change") for name in names)

        async def authorize(space):
            if space != self.space:
                raise PermissionError("Unexpected background history")
            return self.access

        settings = IntervalSchedulerConfig(max_concurrent_runs=2, cancel_on_close=True)
        self.scheduler = IntervalScheduler(self.engine, schedules, authorize, settings)
        # ContextVar 随调度任务传播，在线召回的模型计数不包含同时运行的后台模型。
        phase = candidate.background_generation.set(True)
        try:
            await self.scheduler.start()
        finally:
            candidate.background_generation.reset(phase)
        self.configured_assembly["scheduled_processors"] = list(names)
        self.configured_assembly["host_lifecycle"] = {
            "write_wait": "accepted", "trigger": "on_change", "retry_interval_seconds": 15,
            "max_concurrent_runs": settings.max_concurrent_runs, "shutdown": "cancel_pending",
        }

    async def background_progress(self):
        progress = await self.engine.status(self.access, self.space, self.last_input.operation_id)
        offsets = progress.consumer_offsets
        return {
            "source_seq": progress.receipt.seq, "write_ms": self.last_write_ms,
            "consumers": {
                schedule.processor: {
                    "offset": offsets[self.engine.processors[schedule.processor].consumer_id(schedule.processor)],
                    "state": self.scheduler.states.get(schedule, "queued"),
                }
                for schedule in self.scheduler.schedules
            },
            "model_attempts": self.model.background_calls, "model_received": self.model.background_received,
        }

    async def add(self, chunk):
        await self.add_many((chunk,))

    async def add_many(self, chunks):
        """按原生顺序提交一个已经完成的交互批次，共用一次形成与索引同步。"""
        sources, labels = [], {}
        for ordinal, chunk in enumerate(chunks, self.ordinal):
            ref = SourceRef(self.space, "inline", str(ordinal), "1")
            if self.source_labels is not None:
                # 起始来源由宿主原生交互标记。历史版本沿用原样，不看评分或请求匹配。
                marker = json.loads(chunk).get("is_base_person", False)
                if marker is not (ordinal == 0):
                    raise ValueError("Unexpected baseline source marker")
                labels[ref] = TRAVEL_ROLE_LABELS["baseline" if marker else "variant"]
            at = trajectory_timestamp(ordinal) if self.logical_timestamps else datetime.now(UTC)
            sources.append(Source(ref, {"session": "trajectory", "ordinal": ordinal}, "agent", at, chunk))
        if not sources:
            return
        before = self.model.calls if self.model else 0
        started = monotonic()
        wait = WaitFor.ACCEPTED if self.background or not self.vectors else WaitFor.INDEXED
        receipts = await self.engine.observe(self.access, self.space, sources, wait_for=wait)
        if self.background:
            self.last_input = receipts[-1]
            self.last_write_ms = (monotonic() - started) * 1000
        elif self.model:
            self.formation_calls += self.model.calls - before
        if self.deliveries is not None:
            # 逐条串联实际写入内容。按批提交和逐条提交共享同一原始轨迹摘要。
            for source in sources:
                self.history_sha = fingerprint([self.history_sha, source.text])
        if self.source_labels is not None:
            self.source_labels.update(labels)
        self.ordinal += len(sources)

    async def wrap_user_prompt(self, question, *, context_budget=None, reserved=(), reservation_ms=0.0):
        budget = self.budget if context_budget is None else min(self.budget, context_budget)
        if self.product_context is not None and context_budget is not None:
            raise ValueError("Use native transport limits after product recall")
        if reserved and not self.allow_host_reservation:
            raise ValueError("Host reservation requires an explicit development assembly")
        budget -= sum(len(item.text) + 1 for item in reserved)
        start = monotonic()
        labels = self.source_labels or {}
        background = await self.background_progress() if self.background and self.last_input else None
        before = self.model.calls - self.model.background_calls if self.model else 0
        with (self.archive.capture() if self.archive else nullcontext((None, {}))) as (trace, recall_state):
            evidence = await self.engine.recall(
                self.access, question, budget, limit=self.limit - len(reserved), trace=trace,
                overhead=lambda item, _: 1 + len(labels.get(item.ref, "")),
            )
        # MemoryArena 的官方 long-context backend 使用同一个包装协议。
        self.timings.append(reservation_ms + (monotonic() - start) * 1000)
        if self.product_context is not None or self.configured_context is not None:
            # SDK 的顺序就是交付顺序。原生传输上限只做校验，不重新选材。
            rendered = [*(item.text for item in reserved), *(labels.get(item.ref, "") + item.text for item in evidence)]
            context = "\n".join(rendered)
            if self.meter and len(self.meter.tokenizer.encode(context, disallowed_special=())) > self.token_budget:
                raise ValueError("Product memory exceeds the native transport limit")
            if self.deliveries is not None:
                record = {
                    "question_sha256": fingerprint(question), "history_sha256": self.history_sha,
                    "history_size": self.ordinal, "selection_sha256": selection_digest([*reserved, *evidence]),
                    "context_sha256": fingerprint(context or "None"),
                    "chars": sum(len(text) + 1 for text in rendered),
                }
                if self.model:
                    record.update(order=[candidate.reference(item.ref) for item in (*reserved, *evidence)],
                                  formation_calls=self.formation_calls,
                                  recall_calls=self.model.calls - self.model.background_calls - before)
                    if background is not None:
                        record["background_before_recall"] = background
                    self.formation_calls = 0
                else:
                    record.update(order=[int(item.ref.source_id) for item in evidence],
                                  ranges=[[item.ref.source_id, span.start_char, span.end_char]
                                          for item in evidence for span in item.spans])
                self.deliveries.append(record)
        else:
            context = ordered_context(evidence)
        # 切片分隔符可能改变分词。此时不能再单独删除保留了共享状态的另一条记录。
        if self.transport and not self.transport.fits(evidence):
            raise ValueError("Filtered memory exceeds the native token budget")
        prompt = f"{MEMORY_CONTEXT_OPEN}{context or 'None'}{MEMORY_QUERY_SEPARATOR}{question}"
        if self.archive_directory:
            self.archive_step += 1
            results = {"history_size": self.ordinal, "context_sha256": fingerprint(context or "None"),
                       "recall_ms": self.timings[-1]}
            if background is not None:
                results["background_before_recall"] = background
            if self.allow_host_reservation:
                results.update(injected_count=len(reserved), injection_ms=reservation_ms)
            save_question(self.archive_directory, self.archive_step, question={"text": question},
                          context=context, selected=(*reserved, *evidence), recall=recall_state,
                          requests={"memory_prompt": prompt}, results=results)
        return prompt

    async def close(self):
        if self.configured_context is not None:
            try:
                if self.scheduler is not None:
                    try:
                        if self.last_input is not None:
                            write_json(self.archive_directory / "background-before-close.json",
                                       await self.background_progress())
                    finally:
                        await self.scheduler.close()
                if self.archive_directory:
                    await save_history(self.archive_directory, self.space.space_id, self.engine, self.access)
            finally:
                await self.configured_context.__aexit__(None, None, None)
        elif self.product_context is not None:
            await self.product_context.__aexit__(None, None, None)
        else:
            await self.engine.close()


def make_app(*, embedding=None, budget=48000, limit=160, vector_project_matches=True, token_budget=None,
             logical_timestamps=False, delivery_filters=(), product=False, timings=None, session_order=False,
             deliveries=None, evidence_plugin=None, on_delivery=None, configured=None, method=None, auxiliary_manifest=None,
             auxiliary_retry_transport=False, generation_gate=None, background=False):
    """仅绑定本机评估客户端，复用官方三项 HTTP 操作契约。"""
    from fastapi import FastAPI, HTTPException
    from pydantic import BaseModel, Field

    class Request(BaseModel):
        """官方任务标识与当前方法。"""

        user_id: str = Field(min_length=1)
        memory_system_name: str

    class AddRequest(Request):
        chunk: str

    class QueryRequest(Request):
        question: str

    if token_budget is not None and (type(token_budget) is not int or token_budget < 1):
        raise ValueError("Token budget must be a positive integer")
    if on_delivery is not None and (not (product or configured) or deliveries is None):
        raise ValueError("Delivery checkpoint requires product delivery capture")
    memories = {}
    assembly = None

    @asynccontextmanager
    async def lifespan(app):
        nonlocal assembly, embedding
        async with AsyncExitStack() as stack:
            if configured:
                from openai import AsyncOpenAI

                args, selection, secret = configured
                client = await stack.enter_async_context(
                    AsyncOpenAI(base_url=args.base_url, api_key=secret, timeout=180, max_retries=0),
                )
                if generation_gate:
                    create = client.chat.completions.create

                    async def gated_create(**kwargs):
                        async with generation_gate.request_async():
                            return await create(**kwargs)

                    stack.enter_context(patch.object(client.chat.completions, "create", gated_create))
                assembly = args, selection, client
            if auxiliary_manifest is not None:
                embedding = await stack.enter_async_context(
                    open_shared_auxiliary(auxiliary_manifest, retry_transport=auxiliary_retry_transport),
                )
                app.state.auxiliary_audit = embedding.audit
            try:
                yield
            finally:
                for memory in memories.values():
                    await memory.close()

    app = FastAPI(lifespan=lifespan)
    app.state.candidate_assembly = None
    app.state.auxiliary_audit = []
    method = method or ("best-memory-hybrid" if embedding or auxiliary_manifest else "best-memory-lexical")

    def check(req):
        if req.memory_system_name != method:
            raise HTTPException(400, "Mismatched memory method")

    def get(req):
        check(req)
        if req.user_id not in memories:
            raise HTTPException(404, "User not initialized")
        return memories[req.user_id]

    @app.post("/memory/initialize")
    async def initialize(req: Request):
        check(req)
        if req.user_id in memories:
            raise HTTPException(409, "User already initialized")
        memory = ArenaMemory(req.user_id, embedding, budget, limit, vector_project_matches, token_budget,
                             logical_timestamps=logical_timestamps, delivery_filters=delivery_filters,
                             product=product, timings=timings, session_order=session_order,
                             evidence_plugin=evidence_plugin, assembly=assembly, background=background,
                             deliveries=deliveries.setdefault(req.user_id, []) if deliveries is not None else None)
        await memory.start()
        memories[req.user_id] = memory
        if configured:
            manifests = app.state.candidate_assembly
            if manifests is not None and fingerprint(manifests) != fingerprint(memory.configured_assembly):
                raise ValueError("Candidate assembly differs across trajectories")
            app.state.candidate_assembly = memory.configured_assembly
        return {"status": "ok", "user_id": req.user_id, "memory_system_name": method}

    @app.post("/memory/add")
    async def add(req: AddRequest):
        await get(req).add(req.chunk)
        return {"status": "ok", "user_id": req.user_id, "response": None}

    @app.post("/memory/wrap_user_prompt")
    async def wrap(req: QueryRequest):
        prompt = await get(req).wrap_user_prompt(req.question)
        if on_delivery is not None:
            on_delivery()
        return {"status": "ok", "user_id": req.user_id, "prompt": prompt}

    return app


def main():
    import uvicorn

    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=18080)
    parser.add_argument("--budget", type=int, default=48000)
    parser.add_argument("--limit", type=int, default=160)
    parser.add_argument("--embedding-dir", type=Path)
    parser.add_argument("--full-source", action="store_true")
    parser.add_argument("--token-budget", type=int)
    args = parser.parse_args()
    embedding = LocalE5(args.embedding_dir) if args.embedding_dir else None
    uvicorn.run(make_app(embedding=embedding, budget=args.budget, limit=args.limit,
                         vector_project_matches=not args.full_source, token_budget=args.token_budget),
                host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
