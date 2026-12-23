"""唯一业务编排入口，宿主身份由调用者在可信边界注入。"""

from __future__ import annotations

import asyncio
from collections import defaultdict
from collections.abc import Awaitable, Callable, Iterable, Mapping, Sequence
from contextlib import asynccontextmanager
from dataclasses import asdict, replace
from enum import StrEnum
from itertools import takewhile
from typing import cast
from uuid import uuid4
from datetime import datetime

from .events import EventBus, Notification
from .models import (
    AccessContext,
    Candidate,
    ReadScope,
    VectorChunk,
    TextChunk,
    ChangeEvent,
    CommitReceipt,
    Evidence,
    MemoryRecord,
    MemoryRef,
    OperationProgress,
    ReadStatus,
    Ref,
    Revision,
    Source,
    SourceConnection,
    SourceRef,
    SourceQuery,
    SourceTimeWindow,
    SourceWriteCondition,
    SpaceRef,
    UseRestriction,
    utcnow,
)
from .ports import (
    Chunker,
    DependencyPolicy,
    EligibilityPolicy,
    EmbeddingModel,
    MemoryFileStore,
    SpaceProcessor,
    RecallStrategy,
    SemanticStore,
    SourceProvider,
    VectorIndex,
)
from .models import identity
from .recall_session import SOURCE_QUERY_LIMIT, RecallSession, RecallTrace
from .sources import TextSelector


def _contains_raw(value: object, text: str) -> bool:
    """检查结构化字段中的完整原文，包含嵌套对象的键和值。"""
    if isinstance(value, str):
        return text in value
    if isinstance(value, Mapping):
        return any(_contains_raw(k, text) or _contains_raw(v, text) for k, v in value.items())
    if isinstance(value, (tuple, list)):
        return any(_contains_raw(v, text) for v in value)
    return False


class RuntimeState(StrEnum):
    """标记引擎从初始化、接收请求到排空和关闭的阶段。"""

    NEW = "new"
    STARTING = "starting"
    READY = "ready"
    DRAINING = "draining"
    CLOSED = "closed"


class WaitFor(StrEnum):
    """指定写入调用返回前需要完成的阶段，可等待提交、派生处理或索引同步。"""

    ACCEPTED = "accepted"
    PUBLISHED = "published"
    INDEXED = "indexed"


class MemoryEngine:
    """在宿主授予的空间内协调来源观察、版本发布、证据回读和多通道召回。"""

    def __init__(
        self,
        store: SemanticStore,
        *,
        connections: Sequence[SourceConnection] = (),
        providers: Sequence[SourceProvider] = (),
        files: MemoryFileStore | None = None,
        recall_strategy: RecallStrategy | None = None,
        eligibility: EligibilityPolicy | None = None,
        processors: Mapping[str, SpaceProcessor] | None = None,
        eager_processors: Sequence[str] = (),
        events: EventBus | None = None,
        own_store: bool = False,
        dependency_policy: DependencyPolicy | None = None,
    ) -> None:
        self.store = store
        self.connections = {c.connection_id: c for c in connections}
        self.providers = {p.provider_id: p for p in providers}
        if len(self.connections) != len(connections) or len(self.providers) != len(providers):
            raise ValueError("Duplicate source connection or provider")
        for connection in connections:
            provider = self.providers.get(connection.provider_id)
            if provider is None:
                raise ValueError("Source connection provider is missing")
            provider.validate_connection(dict(connection.config))
        self.files = files
        self.recall_strategy = recall_strategy
        self.eligibility = eligibility
        self.processors = dict(processors or {})
        self.eager_processors = tuple(eager_processors)
        if not set(self.eager_processors) <= self.processors.keys():
            raise ValueError("Unknown eager processor")
        consumers = [processor.consumer_id(name) for name, processor in self.processors.items()]
        if len(consumers) != len(set(consumers)):
            raise ValueError("Processor consumer identities must be unique")
        self.events = events or EventBus()
        self.own_store = own_store
        self.dependency_policy = dependency_policy
        self.state = RuntimeState.NEW
        self._inflight = 0
        self._drained = asyncio.Event()
        self._drained.set()
        self._locks: dict[tuple[SpaceRef, str], asyncio.Lock] = {}

    async def start(self, *, notify_ready: bool = True) -> None:
        if self.state != RuntimeState.NEW:
            raise RuntimeError("Engine has already been started")
        self.state = RuntimeState.STARTING
        self.state = RuntimeState.READY
        if notify_ready:
            await self.events.emit(Notification("runtime.ready"))

    async def close(self) -> None:
        if self.state == RuntimeState.CLOSED:
            return
        self.state = RuntimeState.DRAINING
        await self.events.emit(Notification("runtime.closing"))
        await self._drained.wait()
        try:
            if self.own_store:
                await self.store.close()
        finally:
            self.state = RuntimeState.CLOSED

    async def __aenter__(self) -> MemoryEngine:
        await self.start()
        return self

    async def __aexit__(self, *exc) -> None:
        await self.close()

    @asynccontextmanager
    async def request(self):
        if self.state != RuntimeState.READY:
            raise RuntimeError("Memory engine is not ready")
        self._inflight += 1
        self._drained.clear()
        try:
            yield
        finally:
            self._inflight -= 1
            if self._inflight == 0:
                self._drained.set()

    def _connection(self, ref: SourceRef) -> SourceConnection:
        try:
            return self.connections[ref.connection_id]
        except KeyError:
            raise ValueError("Unknown source connection") from None

    @staticmethod
    def _write(access: AccessContext, space: SpaceRef) -> None:
        if space not in access.write_spaces:
            raise PermissionError("Space is not writable")

    async def read_transient(
        self, access: ReadScope, source: Source, *, allowed_refs: frozenset[Ref] | None = None,
    ) -> Evidence | None:
        """使用仅本次请求授权的原始数据。不会写入数据库、索引或观察 hook。"""
        async with self.request():
            return await RecallSession.read_one(self, access, source, allowed_refs=allowed_refs)

    def _response_evidence(self, item: Evidence) -> Evidence:
        """禁止保留定位信息时，对调用方只暴露本次响应内的引用。"""
        if not item.request_only or not isinstance(item.ref, SourceRef):
            return item
        if self._connection(item.ref).policy.persist_reference:
            return item
        citation = SourceRef(item.ref.space, item.ref.connection_id, uuid4().hex, "request")
        return replace(item, ref=citation, sources=())

    async def _provider_texts(
        self, access: ReadScope, connection: SourceConnection, sources: Sequence[Source], *,
        fail_if_unavailable: bool = False,
    ) -> dict[SourceRef, str | None]:
        """同一批只使用一个连接和一个只读空间，按请求引用核验每项的真实版本。"""
        scope = access.narrow((sources[0].ref.space,))
        provider = self.providers[connection.provider_id]
        results = await provider.read_many(connection, sources, scope)
        by_ref = {item.ref: item for item in results}
        if len(results) != len(sources) or by_ref.keys() != {source.ref for source in sources}:
            raise ValueError("Source provider returned an invalid result")
        if fail_if_unavailable and any(item.status == ReadStatus.UNAVAILABLE for item in results):
            # 暂时不可用的派生依据应由处理器重试，不能当成已消费的空结果。
            raise RuntimeError("Source unavailable for processing")
        return {
            ref: item.text if item.status == ReadStatus.OK and item.actual_version == ref.source_version else None
            for ref, item in by_ref.items()
        }

    async def _provider_text(
        self, access: ReadScope, connection: SourceConnection, source: Source, *, fail_if_unavailable: bool = False
    ) -> str | None:
        return (await self._provider_texts(
            access, connection, (source,), fail_if_unavailable=fail_if_unavailable,
        ))[source.ref]

    @staticmethod
    def _can_read_local(row: Source, connection: SourceConnection) -> bool:
        """本地存有正文且连接允许直接使用时，无需再次向提供方读取。"""
        return row.text is not None and connection.policy.persist_content and not connection.policy.recheck_access_on_use

    async def _read_sources(
        self, access: ReadScope, active: Sequence[SourceRef], *, historical: bool, fail_if_unavailable: bool = False,
    ) -> dict[SourceRef, Source]:
        """读取调用方已核验的登记版本。各外部批次完成后统一复核快照。"""
        ready: dict[SourceRef, Source] = {}
        groups: dict[tuple[SpaceRef, str], list[Source]] = defaultdict(list)
        for ref in active:
            if ref.space not in access.read_spaces:
                continue
            row = await self.store.source(ref, current_only=not historical)
            if row is None or row.withdrawn:
                continue
            if self._can_read_local(row, self._connection(ref)):
                ready[ref] = row
            else:
                groups[ref.space, ref.connection_id].append(row)
        for (_, connection_id), sources in groups.items():
            texts = await self._provider_texts(
                access, self.connections[connection_id], sources, fail_if_unavailable=fail_if_unavailable,
            )
            for row in sources:
                if (text := texts[row.ref]) is not None:
                    ready[row.ref] = replace(row, text=text)
        if groups or historical:
            still_active = await self.store.resolve_active(access, tuple(ready), historical=historical)
            ready = {ref: ready[ref] for ref in still_active}
        return ready

    async def _read_source(
        self, access: ReadScope, ref: SourceRef, *, historical: bool = False, fail_if_unavailable: bool = False
    ) -> Source | None:
        """同一条版本记录提供正文和出处。历史读取复用存储的版本和撤回复核。"""
        if ref.space not in access.read_spaces:
            return None
        if historical and not await self.store.resolve_active(access, (ref,), historical=True):
            return None
        row = await self.store.source(ref, current_only=not historical)
        if not row or row.withdrawn:
            return None
        return await self._materialize_source(
            access, row, historical=historical, fail_if_unavailable=fail_if_unavailable,
        )

    async def _materialize_source(
        self, access: ReadScope, row: Source, *, historical: bool = False, fail_if_unavailable: bool = False
    ) -> Source | None:
        """按连接策略填充已核验版本的正文。外部 I/O 完成后重新检查可用性。"""
        connection = self._connection(row.ref)
        if self._can_read_local(row, connection):
            return row
        text = await self._provider_text(access, connection, row, fail_if_unavailable=fail_if_unavailable)
        if text is None or not await self.store.resolve_active(access, (row.ref,), historical=historical):
            return None
        return replace(row, text=text)

    async def _lineage(
        self,
        access: ReadScope,
        ref: MemoryRef,
        at: datetime,
        cache: dict[MemoryRef, tuple[MemoryRecord, tuple[SourceRef, ...]] | None],
        *,
        historical: bool = False,
        fail_if_unavailable: bool = False,
        verify_sources: bool = True,
    ):
        if ref in cache:
            return cache[ref]
        cache[ref] = None
        if ref.space not in access.read_spaces:
            return None
        head = await self.store.current(ref)
        if not head or (head != ref and (
            not historical or not await self.store.resolve_active(access, (ref,), historical=True)
        )):
            return None
        record = await self.store.record(ref)
        if not record or not record.effective(at):
            return None
        sources = list(record.sources)
        for parent in record.parents:
            resolved = await self._lineage(
                access, parent, at, cache, historical=historical, fail_if_unavailable=fail_if_unavailable,
                verify_sources=verify_sources,
            )
            if resolved is None:
                return None
            sources.extend(resolved[1])
        for source in record.sources:
            policy = self._connection(source).policy
            if not policy.persist_derivations:
                return None
            if verify_sources and await self._read_source(
                access, source, historical=historical, fail_if_unavailable=fail_if_unavailable,
            ) is None:
                return None
        cache[ref] = (record, tuple(dict.fromkeys(sources)))
        return cache[ref]

    async def _body(self, record: MemoryRecord) -> str:
        if record.content is not None:
            return record.content
        if not self.files or not record.file_key or not record.content_hash:
            raise ValueError("Memory body provider is missing")
        return await self.files.read(record.file_key, record.content_hash)

    def _source_evidence(self, row: Source, score: float) -> Evidence | None:
        """将已回读的版本转为证据，保留来源留存限制。"""
        if row.text is None:
            return None
        ref = row.ref
        policy = self._connection(ref).policy
        return Evidence(
            ref, row.text, "Source", row.speaker, row.speaker, row.occurred_at, score, (ref,),
            request_only=not (policy.persist_reference and policy.persist_content),
        )

    async def _evidence(
        self,
        access: ReadScope,
        ref: Ref,
        score: float,
        at: datetime,
        cache: dict,
        *,
        historical: bool = False,
        for_index: bool = False,
    ) -> Evidence | None:
        if isinstance(ref, SourceRef):
            if for_index and not self._connection(ref).policy.index_content:
                return None
            row = await self._read_source(access, ref, historical=historical, fail_if_unavailable=for_index)
            return self._source_evidence(row, score) if row is not None else None
        resolved = await self._lineage(access, ref, at, cache, historical=historical, verify_sources=not for_index)
        if not resolved:
            return None
        record, sources = resolved
        if for_index:
            # 先检查整条派生链的索引权限，再回读外部正文。短暂不可用必须保留消费游标。
            if any(not self._connection(source).policy.index_content for source in sources):
                return None
            materialized = await self._read_sources(access, sources, historical=historical, fail_if_unavailable=True)
            if len(materialized) != len(sources):
                return None
        return Evidence(
            ref,
            await self._body(record),
            record.title,
            record.subject,
            record.speaker,
            record.occurred_at,
            score,
            sources,
            record.layer,
            valid_from=record.effective_from,
            valid_until=record.effective_until,
        )

    async def _prepare_revision(self, access: AccessContext, revision: Revision):
        """发布文件前校验证据，SQL 再验证最终引用和预期版本。"""
        record = revision.record
        self._write(access, record.ref.space)
        if any(isinstance(rule, SourceTimeWindow) and rule.connection_id not in self.connections
               for rule in record.use_restrictions):
            raise ValueError("Source time window references an unknown connection")
        index_allowed = not record.withdrawn
        text_ends: dict[SourceRef, int] = {}
        for selector in record.source_selectors:
            connection = self._connection(selector.source)
            provider = self.providers[connection.provider_id]
            provider.validate_selector(dict(selector.locator))
            if provider.selector_model is not None and issubclass(provider.selector_model, TextSelector):
                end = cast(int, selector.locator["end_char"])
                text_ends[selector.source] = max(end, text_ends.get(selector.source, 0))
        if not record.withdrawn:
            parents = []
            dependencies = set(record.sources)
            for parent in record.parents:
                resolved = await self._lineage(access, parent, utcnow(), {})
                if resolved is None:
                    raise PermissionError("Parent is not eligible")
                parents.append(resolved[0])
                dependencies.update(resolved[1])
            if self.dependency_policy:
                self.dependency_policy.validate(record, parents)
            for source in dependencies:
                policy = self._connection(source).policy
                index_allowed &= policy.index_content
                if source not in record.sources and policy.persist_content:
                    continue
                row = await self._read_source(access, source)
                if not policy.persist_derivations or row is None or row.text is None:
                    raise PermissionError("Source is not eligible for durable derivation")
                if text_ends.get(source, 0) > len(row.text):
                    raise ValueError("Source selector exceeds the cited version")
                if not policy.persist_content and (
                    record.use_restrictions or record.file_key or _contains_raw(asdict(record), row.text)
                ):
                    raise PermissionError("Source policy forbids retaining raw content")
        index_text = (
            " ".join((record.title, record.subject, record.content or ""))
            if index_allowed
            else None
        )
        if self.files and record.content is not None:
            key, digest = await self.files.put_immutable(record.content)
            record = replace(record, content=None, file_key=key, content_hash=digest)
            revision = replace(revision, record=record)
        return revision, index_text

    async def _notify_publish(self, revision: Revision, receipt: CommitReceipt) -> None:
        record = revision.record
        await self.events.emit(
            Notification(
                "memory.withdrawn" if record.withdrawn else "memory.published",
                record.ref.space,
                (record.ref,),
                receipt.seq,
            )
        )

    async def _publish(
        self, access: AccessContext, revision: Revision, cause=None
    ) -> CommitReceipt:
        revision, index_text = await self._prepare_revision(access, revision)
        receipt = await self.store.publish(revision, cause=cause, index_text=index_text)
        await self._notify_publish(revision, receipt)
        return receipt

    async def publish(self, access: AccessContext, revision: Revision) -> CommitReceipt:
        async with self.request():
            return await self._publish(access, revision)

    async def observe(
        self,
        access: AccessContext,
        target_space: SpaceRef,
        events: Sequence[Source],
        *,
        wait_for: WaitFor = WaitFor.PUBLISHED,
        processors: Sequence[str] | None = None,
        expected_previous_versions: Mapping[SourceRef, str | None] | None = None,
    ) -> tuple[CommitReceipt, ...]:
        """逐项观察来源，可用传入版本的引用声明其预期的前一版本。"""
        async with self.request():
            self._write(access, target_space)
            events = tuple(events)
            conditions = {
                ref: SourceWriteCondition(version) for ref, version in (expected_previous_versions or {}).items()
            }
            if not conditions.keys() <= {source.ref for source in events}:
                raise ValueError("Expected source versions must refer to submitted sources")
            names = self.eager_processors if processors is None else tuple(processors)
            if wait_for != WaitFor.ACCEPTED:
                if not set(names) <= self.processors.keys():
                    raise ValueError("Unknown requested processor")
                if names and target_space not in access.read_spaces:
                    raise PermissionError("Processor requires readable source scope")
            receipts = []
            for source in events:
                if source.ref.space != target_space:
                    raise ValueError("Source does not belong to write target")
                connection = self._connection(source.ref)
                self.providers[connection.provider_id].validate_locator(dict(source.locator))
                if not connection.policy.persist_reference:
                    raise PermissionError("Source policy forbids durable observation")
                if not connection.policy.persist_content or source.withdrawn:
                    source = replace(source, text=None)
                prior = await self.store.current(source.ref)
                op = identity(
                    "source",
                    source.ref.connection_id,
                    source.ref.source_id,
                    source.ref.source_version,
                )
                prior_receipt = await self.store.receipt(target_space, op)
                receipt = await self.store.observe(
                    source, op, index_content=connection.policy.index_content, condition=conditions.get(source.ref),
                )
                receipts.append(receipt)
                if prior_receipt is None:
                    event_name = (
                        "source.withdrawn"
                        if source.withdrawn
                        else ("source.revised" if prior else "source.observed")
                    )
                    await self.events.emit(
                        Notification(event_name, target_space, (source.ref,), receipt.seq)
                    )
            if wait_for != WaitFor.ACCEPTED:
                for name in names:
                    receipts.extend(await self._run_processor(access, target_space, name))
            if wait_for == WaitFor.INDEXED:
                through_seq = max((receipt.seq for receipt in receipts), default=None)
                await self._sync_index(access, target_space, through_seq=through_seq)
            return tuple(receipts)

    async def read_source_for_derivation(
        self, access: ReadScope, ref: SourceRef, *, for_model: bool = False, copies_content: bool = False
    ) -> Source | None:
        """按来源策略和当前版本读取可用于派生的来源；撤回事件仍可被处理。"""
        if ref.space not in access.read_spaces or await self.store.current(ref) != ref:
            return None
        source = await self.store.source(ref)
        if source is None or source.withdrawn:
            return source
        policy = self._connection(ref).policy
        if not policy.persist_derivations or (copies_content and not policy.allows_content_copy):
            return None
        if for_model and not self._model_eligible((ref,)):
            return None
        return await self._materialize_source(access, source, fail_if_unavailable=True)

    async def read_record_for_derivation(
        self, access: ReadScope, ref: MemoryRef, *, for_model: bool = False
    ) -> MemoryRecord | None:
        """模型整理必须覆盖所有间接来源，避免通过非模型处理器绕开来源限制。"""
        resolved = await self._lineage(access, ref, utcnow(), {}, fail_if_unavailable=True)
        if not resolved or (for_model and not self._model_eligible(resolved[1])):
            return None
        record = resolved[0]
        if record.content is None:
            record = replace(record, content=await self._body(record), file_key=None, content_hash=None)
        return record

    async def check_model_inputs(
        self, access: ReadScope, inputs: Sequence[Source | MemoryRecord],
    ) -> None:
        """逐组复核派生输入，外部回读结束后再用同一快照检查全部依赖版本。"""
        at = utcnow()
        lineage: dict[MemoryRef, tuple[MemoryRecord, tuple[SourceRef, ...]] | None] = {}
        sources: set[SourceRef] = set()
        for item in inputs:
            if isinstance(item, Source):
                if await self._read_source(access, item.ref) != item:
                    raise PermissionError("Source changed before model invocation")
                sources.add(item.ref)
            else:
                resolved = await self._lineage(access, item.ref, at, lineage)
                if not resolved:
                    raise PermissionError("Parent changed before model invocation")
                sources.update(resolved[1])
        refs: list[Ref] = [*lineage, *sources]
        if not self._model_eligible(tuple(sources)) or len(await self.store.resolve_active(access, refs)) != len(refs):
            raise PermissionError("Ineligible model input")

    async def consume_changes(
        self, access: AccessContext, space: SpaceRef, consumer: str,
        handler: Callable[[Sequence[ChangeEvent]], Awaitable[Sequence[Revision]]],
        *, batch_size: int = 100,
    ) -> list[CommitReceipt]:
        """原子提交同一空间的修订和消费进度，失败后从上次提交位置重试。"""
        self._write(access, space)
        if space not in access.read_spaces:
            raise PermissionError("Processor requires readable source scope")
        if not consumer or batch_size < 1:
            raise ValueError("Invalid consumer configuration")
        receipts: list[CommitReceipt] = []
        async with self._locks.setdefault((space, consumer), asyncio.Lock()):
            while True:
                expected = await self.store.offset(space, consumer)
                batch = await self.store.changes(space, expected, batch_size)
                if not batch:
                    break
                proposals = await handler(batch)
                prepared = []
                for revision in proposals:
                    if revision.record.ref.space != space:
                        raise PermissionError("Processor cannot change target space")
                    prepared.append(await self._prepare_revision(access, revision))
                committed = await self.store.publish_batch(
                    prepared, cause=batch[-1], consumer_id=consumer, expected_offset=expected
                )
                receipts.extend(committed)
                for (revision, _), receipt in zip(prepared, committed, strict=True):
                    await self._notify_publish(revision, receipt)
        return receipts

    async def _run_processor(self, access, space, name):
        self._write(access, space)
        if space not in access.read_spaces:
            raise PermissionError("Processor requires readable source scope")
        receipts = list(await self.processors[name].run(self, access, space, name))
        await self.events.emit(Notification("processor.completed", space, tuple(r.ref for r in receipts),
                                            processor=name))
        return receipts

    async def run_processor(self, access: AccessContext, space: SpaceRef, name: str):
        """立即执行指定的空间任务。"""
        async with self.request():
            return await self._run_processor(access, space, name)

    async def index_changes(
        self, access: AccessContext, space: SpaceRef, vectors: VectorIndex,
        embedding: EmbeddingModel, chunker: Chunker, *, through_seq: int | None = None,
    ) -> None:
        """按授权及来源策略消费变更。指定序号时只需处理到该条事件。"""
        self._write(access, space)
        if space not in access.read_spaces:
            raise PermissionError("Index requires readable scope")
        consumer = vectors.consumer_id
        if through_seq is not None and await self.store.offset(space, consumer) >= through_seq:
            return
        async with self._locks.setdefault((space, consumer), asyncio.Lock()):
            while True:
                offset = await self.store.offset(space, consumer)
                if through_seq is not None and offset >= through_seq:
                    break
                batch = await self.store.changes(space, offset, 100)
                if through_seq is not None:
                    batch = tuple(takewhile(lambda event: event.seq <= through_seq, batch))
                if not batch:
                    break
                prepared: list[tuple[ChangeEvent, Sequence[TextChunk]]] = []
                for event in batch:
                    # 一次性游标不会在未来自动重放。提前建立索引，交付时仍按请求时间核验。
                    at = utcnow()
                    if isinstance(event.object_ref, MemoryRef):
                        record = await self.store.record(event.object_ref)
                        if record and record.effective_from:
                            at = max(at, record.effective_from)
                    evidence = await self._evidence(access, event.object_ref, 0, at, {}, for_index=True)
                    chunks: Sequence[TextChunk] = ()
                    if evidence:
                        chunks = await chunker.chunks(evidence)
                        if any(
                            not 0 <= part.start_char < part.end_char <= len(evidence.text)
                            or evidence.text[part.start_char : part.end_char] != part.text
                            or not isinstance(part.embedding_context, str)
                            for part in chunks
                        ):
                            raise ValueError("Chunker returned unsupported text span")
                    prepared.append((event, chunks))
                texts = [part.embedding_text for _, chunks in prepared for part in chunks]
                encoded_vectors: list[tuple[float, ...]] = []
                for start in range(0, len(texts), 32):
                    batch_text = texts[start : start + 32]
                    encoded = await embedding.embed(batch_text)
                    if len(encoded) != len(batch_text):
                        raise ValueError("Embedding result count mismatch")
                    encoded_vectors.extend(tuple(vector) for vector in encoded)
                # 同一批变更可能跨多次模型调用。全部通过后才允许删旧块、写新块和推进游标。
                dimension = vectors.dimension
                vector_iter = iter(encoded_vectors)
                writes: list[tuple[ChangeEvent, list[VectorChunk]]] = []
                for event, chunks in prepared:
                    blocks = []
                    for i, part in enumerate(chunks):
                        vector = next(vector_iter)
                        if dimension is None:
                            dimension = len(vector)
                        if len(vector) != dimension:
                            raise ValueError("Vector dimension mismatch")
                        blocks.append(VectorChunk(event.object_ref, i, part.start_char, part.end_char, vector))
                    writes.append((event, blocks))
                for event, blocks in writes:
                    await vectors.apply_change(event.previous_ref, blocks)
                    old = await self.store.offset(space, consumer)
                    await self.store.advance(space, consumer, old, event.seq)
                    await self.events.emit(Notification("index.advanced", space, (), event.seq))

    async def status(
        self, access: AccessContext, space: SpaceRef, operation_id: str
    ) -> OperationProgress | None:
        async with self.request():
            if space not in access.read_spaces:
                raise PermissionError("Space is not readable")
            receipt = await self.store.receipt(space, operation_id)
            if receipt is None:
                return None
            consumers = [processor.consumer_id(name) for name, processor in self.processors.items()]
            if self.recall_strategy:
                consumers.extend(self.recall_strategy.consumer_ids)
            return OperationProgress(
                receipt, {name: await self.store.offset(space, name) for name in consumers}
            )

    async def _sync_index(self, access: AccessContext, space: SpaceRef, *, through_seq: int | None = None) -> None:
        if self.recall_strategy is not None:
            await self.recall_strategy.sync_index(self, access, space, through_seq=through_seq)

    async def sync_index(self, access: AccessContext, space: SpaceRef) -> None:
        async with self.request():
            await self._sync_index(access, space)

    def _model_eligible(self, sources: Sequence[SourceRef]) -> bool:
        """限制文本和候选正文共用相同的来源约束，包括经父记忆传递的来源。"""
        for source in sources:
            policy = self._connection(source).policy
            if not (policy.allows_content_copy and policy.index_content):
                return False
        return True

    async def _restrictions(
        self, access: ReadScope, at: datetime
    ) -> tuple[UseRestriction, ...]:
        restrictions: list[UseRestriction] = []
        cache: dict[MemoryRef, tuple[MemoryRecord, tuple[SourceRef, ...]] | None] = {}
        for ref in await self.store.restriction_refs(access):
            resolved = await self._lineage(access, ref, at, cache)
            if resolved:
                row, sources = resolved
                model_eligible = self._model_eligible(sources)
                restrictions.extend(
                    UseRestriction(ref, row.speaker, row.subject, text, model_eligible)
                    for text in row.use_restrictions
                )
        return tuple(restrictions)

    async def recall(
        self,
        access: ReadScope,
        query: str,
        budget: int,
        *,
        limit: int = 40,
        allowed_refs: frozenset[Ref] | None = None,
        at: datetime | None = None,
        historical: bool = False,
        source_queries: Sequence[SourceQuery] = (),
        overhead: Callable[[Evidence, int], int] | None = None,
        trace: RecallTrace | None = None,
        attributes: Mapping[str, str] | None = None,
        strategy: RecallStrategy | None = None,
    ) -> tuple[Evidence, ...]:
        """将召回交给策略，任何输出仍由核心证据会话校验。"""
        async with self.request():
            if budget < 1 or limit < 1:
                raise ValueError("Recall budget and limit must be positive")
            if source_queries and (historical or at is not None):
                raise ValueError("Live source queries require a current recall")
            strategy = self.recall_strategy if strategy is None else strategy
            if source_queries and strategy is None:
                raise ValueError("Live source queries require a recall strategy")
            at = at or utcnow()
            if at.utcoffset() is None:
                raise ValueError("Recall time must have a timezone")
            result: tuple[Evidence, ...] = ()
            if allowed_refs is not None:
                allowed_refs = frozenset(ref for ref in allowed_refs if ref.space in access.read_spaces)
            if strategy is not None and access.read_spaces and allowed_refs != frozenset():
                session = RecallSession(self, access, query, budget, limit, allowed_refs, at, historical,
                                        tuple(source_queries), overhead, trace, attributes=attributes)
                with session.measure("strategy"):
                    proposed = await strategy.recall(session)
                with session.measure("finalize"):
                    result = await session.finalize(proposed)
                session.complete_trace(result)
                session.count("delivered", len(result))
            await self.events.emit(Notification("recall.completed", refs=tuple(e.ref for e in result if not e.request_only)))
            return tuple(self._response_evidence(item) for item in result)

    async def query_source(
        self, access: ReadScope, query: str, source: SourceQuery, *, limit: int = SOURCE_QUERY_LIMIT,
        allowed_refs: frozenset[Ref] | None = None,
    ) -> tuple[Evidence, ...]:
        """仅解析指定来源的请求内结果，沿用召回的版本、使用限制和留存校验。"""
        from sys import maxsize

        if limit < 1:
            raise ValueError("Source limit must be positive")
        async with self.request():
            if not access.read_spaces or allowed_refs == frozenset():
                return ()
            session = RecallSession(self, access, query, maxsize, limit, allowed_refs, utcnow(), False, (source,))
            checked = await session.read_direct()
            return tuple(self._response_evidence(item) for item in checked)

    async def visible_refs(
        self, access: ReadScope, refs: Iterable[Ref], *, query: str = "",
        allowed_refs: frozenset[Ref] | None = None,
    ) -> frozenset[Ref]:
        """批量检查精确版本，只返回仍可交付的引用。"""
        checked = await self.read_evidence_batch(access, refs, query=query, allowed_refs=allowed_refs)
        return frozenset(item.ref for item in checked)

    async def read_evidence_batch(
        self, access: ReadScope, refs: Iterable[Ref], *, query: str = "",
        allowed_refs: frozenset[Ref] | None = None,
    ) -> tuple[Evidence, ...]:
        """按首次出现顺序回读当前版本。整批复核后省略不可交付项，不可缺项的调用方需核对引用。"""
        from sys import maxsize

        candidates = tuple(Candidate(ref, 0.0, "direct") for ref in dict.fromkeys(refs)
                           if access.permits(ref, allowed_refs))
        if not candidates:
            return ()
        async with self.request():
            session = RecallSession(self, access, query, maxsize, len(candidates), allowed_refs, utcnow(), False)
            evidence = await session.resolve(candidates)
            return await session.finalize(await session.eligible(evidence))

    async def read_evidence(
        self,
        access: ReadScope,
        ref: Ref,
        *,
        historical: bool = False,
        at: datetime | None = None,
        query: str = "",
        allowed_refs: frozenset[Ref] | None = None,
    ) -> Evidence | None:
        async with self.request():
            return await RecallSession.read_one(
                self, access, ref, query=query, at=at, historical=historical, allowed_refs=allowed_refs
            )
