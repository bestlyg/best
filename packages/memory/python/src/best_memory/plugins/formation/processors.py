"""负责消费进度、模型输入复核和原子发布的形成任务适配器。"""

from __future__ import annotations

import asyncio
from collections import defaultdict
from dataclasses import replace
from itertools import islice
import json

from ...events import Notification
from ...models import Layer, MemoryRecord, MemoryRef, Revision, SourceRef, identity, utcnow
from ...ports import Retriever, SpaceProcessor
from ...recall_session import RecallSession
from ..routing import RoutingPolicy
from .contracts import BatchCurator, BatchReviewer, Curator, Reviewer, RevisionSelector
from .windows import affected_windows


class ReviewProcessor(SpaceProcessor):
    """把来源变更交给可选 Reviewer，由核心统一提交修订及进度。"""

    event_names = ("source.observed", "source.revised", "source.withdrawn")

    def __init__(
        self, reviewer: Reviewer, *, max_parallel_groups: int = 1, max_events_per_commit: int | None = None,
        routing: RoutingPolicy | None = None,
    ) -> None:
        if type(max_parallel_groups) is not int or max_parallel_groups < 1:
            raise ValueError("Expected a positive review group concurrency")
        if max_parallel_groups > 1 and not isinstance(reviewer, BatchReviewer):
            raise ValueError("Concurrent groups require a batch reviewer")
        if max_events_per_commit is not None and (type(max_events_per_commit) is not int or max_events_per_commit < 1):
            raise ValueError("Expected a positive review commit limit")
        self.reviewer = reviewer
        self.routing = routing
        self.max_parallel_groups = max_parallel_groups
        batch_size = reviewer.batch_size if isinstance(reviewer, BatchReviewer) else 1
        self.batch_size = min(batch_size, max_events_per_commit) if max_events_per_commit is not None else batch_size

    @property
    def consumes_layers(self) -> tuple[str, ...]:
        return tuple(getattr(self.reviewer, "consumes_layers", ("source",)))

    @property
    def produces_layers(self) -> tuple[str, ...]:
        return tuple(getattr(self.reviewer, "produces_layers", ()))

    async def run(self, engine, access, space, name):
        scope = access.narrow((space,))

        async def check_inputs(sources):
            await engine.check_model_inputs(scope, sources)

        async def handle(events):
            observations = []
            for event in events:
                if isinstance(event.object_ref, SourceRef):
                    source = await engine.read_source_for_derivation(
                        scope, event.object_ref, for_model=self.reviewer.uses_model,
                        copies_content=self.reviewer.copies_content,
                    )
                    if source is not None and (
                        source.withdrawn or self.routing is None or self.routing.review(source)
                    ):
                        observations.append((source, event))
            if not observations:
                return ()
            if isinstance(self.reviewer, BatchReviewer):
                reviewer = self.reviewer
                groups = iter(reviewer.groups(observations))
                revisions = []
                if self.max_parallel_groups == 1:
                    for group in groups:
                        revisions.extend(await reviewer.review_guarded(scope, group, check_inputs=check_inputs))
                    return revisions
                waiting = enumerate(groups)
                results = {}
                failed = False

                async def review_groups(entry):
                    nonlocal failed
                    while entry is not None:
                        position, group = entry
                        try:
                            results[position] = await reviewer.review_guarded(scope, group, check_inputs=check_inputs)
                            entry = None if failed else next(waiting, None)
                        except (Exception, asyncio.CancelledError) as error:
                            failed = True
                            results[position] = error
                            return

                # 空槽继续取组。遇到失败后停止派发，等已启动组结束，再按原顺序合并。
                first = tuple(islice(waiting, self.max_parallel_groups))
                await asyncio.gather(*(review_groups(entry) for entry in first))
                for position in sorted(results):
                    result = results[position]
                    if isinstance(result, BaseException):
                        raise result
                    revisions.extend(result)
                return revisions
            source, event = observations[0]
            if self.reviewer.uses_model and not source.withdrawn:
                await engine.check_model_inputs(scope, (source,))
            return await self.reviewer.review(scope, source, event)

        receipts = await engine.consume_changes(
            access, space, self.consumer_id(name), handle,
            batch_size=self.batch_size,
        )
        await engine.events.emit(Notification("reviewer.completed", space, tuple(r.ref for r in receipts)))
        return receipts


class WindowProcessor(SpaceProcessor):
    """将具备同一会话、稳定序号的相邻来源组成版本化经历，保留精确出处。"""

    event_names = ("source.observed", "source.revised", "source.withdrawn")
    consumes_layers = ("source",)
    produces_layers = ("episode",)

    def __init__(self, size: int = 4) -> None:
        if type(size) is not int or size < 2:
            raise ValueError("Context window size must be at least two")
        self.size = size

    async def run(self, engine, access, space, name):
        scope = access.narrow((space,))

        async def handle(events):
            revisions = []
            windows, _ = await affected_windows(engine.store, scope, events, self.size)
            for key in sorted(windows, key=repr):
                connection, session, bucket = key
                mid = identity("context-window", name, connection, json.dumps(session), str(bucket))
                ref = MemoryRef(space, mid, 1)
                prior_ref = await engine.store.current(ref)
                prior = await engine.store.record(prior_ref) if prior_ref else None
                version = prior_ref.version if prior_ref else 0
                members = []
                for _, source_ref in sorted(windows[key], key=lambda item: (item[0], item[1].source_id)):
                    source = await engine.read_source_for_derivation(scope, source_ref, copies_content=True)
                    if source is not None and not source.withdrawn and source.text:
                        members.append(source)
                refs = tuple(source.ref for source in members)
                if len(members) < 2:
                    if prior is None or prior.withdrawn:
                        continue
                    record = replace(prior, ref=MemoryRef(space, mid, version + 1),
                                     content=None, file_key=None, content_hash=None,
                                     sources=(), source_selectors=(), claims=(), use_restrictions=(), withdrawn=True)
                elif prior is not None and not prior.withdrawn and set(prior.sources) == set(refs):
                    continue
                else:
                    body = "\n".join(
                        f"{source.occurred_at.isoformat() + ' ' if source.occurred_at else ''}"
                        f"{source.speaker}: {source.text}"
                        for source in members
                    )
                    record = MemoryRecord(
                        MemoryRef(space, mid, version + 1), Layer.EPISODE, "Context window",
                        str(session), "", members[-1].occurred_at, body, sources=refs,
                    )
                revisions.append(Revision(
                    record, version, identity("window", name, mid, events[-1].event_id)
                ))
            return revisions

        return await engine.consume_changes(access, space, self.consumer_id(name), handle)


class CurateProcessor(SpaceProcessor):
    """把已核验的父记忆交给 Curator，按同一空间的游标持续消费。"""

    event_names = ("memory.published", "memory.withdrawn")

    def __init__(
        self, curator: Curator, related: Retriever | None = None, *,
        revision_selector: RevisionSelector | None = None,
    ) -> None:
        if revision_selector is not None and not isinstance(curator, BatchCurator):
            raise ValueError("Revision selection requires a batch curator")
        self.curator = curator
        self.related_retriever = related
        self.revision_selector = revision_selector

    @property
    def consumes_layers(self) -> tuple[str, ...]:
        return tuple(getattr(self.curator, "consumes_layers", ()))

    @property
    def produces_layers(self) -> tuple[str, ...]:
        return tuple(getattr(self.curator, "produces_layers", ()))

    async def related(self, engine, access, parent):
        if not access.permits(parent.ref):
            return ()
        layers = self.curator.related_layers(parent)
        if layers == ():
            return ()
        scope = access.narrow((parent.ref.space,))
        from ..retrieval.retrievers import LexicalRetriever

        query = f"{parent.title} {parent.content or ''}"
        # 默认检索按层分配候选预算，避免同层依据挤掉可修订的目标记录。
        buckets = layers if self.related_retriever is None and layers is not None else (None,)
        stratified = buckets != (None,)
        candidates = []
        for layer in buckets:
            retriever = self.related_retriever or LexicalRetriever(
                engine.store, files=engine.files, layers=(layer,) if layer is not None else None, include_sources=False,
            )
            candidates.extend(await retriever.search(scope, query, 24 // len(buckets)))
        # 整理时相同正文的经历和知识是不同修订目标，按版本引用保留，再应用使用限制。
        distinct = {c.ref: c for c in candidates if isinstance(c.ref, MemoryRef) and c.ref != parent.ref}
        session = RecallSession(engine, scope, query, 90000, 24, None, utcnow(), False)
        evidence = await session.resolve(tuple(distinct.values()))
        records = []
        counts: dict[str | None, int] = defaultdict(int)
        quota = 12 // len(buckets)
        for item in await session.eligible(evidence):
            if isinstance(item.ref, MemoryRef) and item.ref != parent.ref:
                row = await engine.read_record_for_derivation(scope, item.ref, for_model=self.curator.uses_model)
                if (row and not row.use_restrictions and self.curator.matches_related_subject(parent, row)
                        and (layers is None or row.layer in layers)
                        and self.curator.accepts_related(parent, row)):
                    bucket = row.layer if stratified else None
                    if counts[bucket] >= quota:
                        continue
                    records.append(row)
                    counts[bucket] += 1
                    if len(records) == 12:
                        break
        return tuple(records)

    async def run(self, engine, access, space, name):
        scope = access.narrow((space,))
        selector = self.revision_selector
        model_inputs = self.curator.uses_model or (selector is not None and selector.uses_model)

        async def handle(events):
            observations = []
            for event in events:
                if isinstance(event.object_ref, MemoryRef):
                    record = await engine.read_record_for_derivation(
                        scope, event.object_ref, for_model=model_inputs
                    )
                    if record is not None:
                        observations.append((record, event))
            if not observations:
                return ()
            if isinstance(self.curator, BatchCurator):
                if self.curator.lookback_events:
                    refs = await self.curator.history_refs(engine.store, scope, space, events[0].seq, observations)
                    for ref in refs:
                        previous = await engine.read_record_for_derivation(scope, ref, for_model=model_inputs)
                        if previous is not None:
                            observations.append((previous, None))
                revisions = []
                for group in self.curator.groups(observations):
                    if self.curator.uses_model:
                        await engine.check_model_inputs(scope, [row for row, _ in group])
                    proposals = await self.curator.curate_batch(scope, group)
                    if selector is not None and proposals:
                        by_ref = {row.ref: row for row, _ in group}
                        parents = tuple(dict.fromkeys(ref for p in proposals for ref in p.record.parents))
                        if (any(p.record.sources or not p.record.parents for p in proposals)
                                or any(ref not in by_ref for ref in parents)):
                            raise ValueError("Revision selection requires parents from the same batch")
                        selected_parents = tuple(by_ref[ref] for ref in parents)
                        if selector.uses_model:
                            await engine.check_model_inputs(scope, selected_parents)
                        kept = await selector.select(scope, selected_parents, proposals)
                        if not kept <= {p.record.ref for p in proposals}:
                            raise ValueError("Revision selector expanded the candidate set")
                        proposals = tuple(p for p in proposals if p.record.ref in kept)
                    revisions.extend(proposals)
                return revisions
            record, event = observations[0]
            related = await self.related(engine, scope, record)

            async def check_inputs(inputs):
                await engine.check_model_inputs(scope, inputs)

            if self.curator.uses_model:
                await check_inputs((record, *related))
            return await self.curator.curate_guarded(scope, record, event, related, check_inputs=check_inputs)

        receipts = await engine.consume_changes(
            access, space, self.consumer_id(name), handle,
            batch_size=100 if isinstance(self.curator, BatchCurator) else 1,
        )
        await engine.events.emit(Notification("curation.completed", space, tuple(r.ref for r in receipts)))
        return receipts
