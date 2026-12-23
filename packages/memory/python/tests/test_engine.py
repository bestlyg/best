import asyncio
import tempfile
import unittest
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from best_memory import (
    AccessContext,
    Claim,
    Layer,
    MemoryEngine,
    MemoryRecord,
    MemoryRef,
    ReadStatus,
    RecallTrace,
    Revision,
    Source,
    SourceConnection,
    SourcePolicy,
    SourceReadResult,
    SourceQuery,
    SourceRef,
    SpaceRef,
    TextSpan,
    WaitFor,
)
from best_memory.models import ClaimQuery, SourceSelector, utcnow
from best_memory.ports import EmbeddingModel, QueryableSourceProvider
from best_memory.plugins.formation.reviewers import EpisodeReviewer
from best_memory.plugins.formation.processors import ReviewProcessor, CurateProcessor
from best_memory.plugins.retrieval.vectors import InMemoryVectorIndex
from best_memory.plugins.retrieval.retrievers import VectorRetriever
from best_memory.plugins.retrieval.pipeline import RecallPipeline
from best_memory.text import terms
from best_memory.sources import InlineSourceProvider
from best_memory.storage import LocalMemoryFileStore, SQLiteSemanticStore
from best_memory.storage.sqlite import VersionConflict
from best_memory.plugins.views.contracts import DirectoryRef, Mount, ViewPlan
from best_memory.plugins.views.planning import StaticViewStrategy
from best_memory.plugins.views.service import open_view
from best_memory.plugins.views.sql_directory import SQLDirectoryProvider
from best_memory.runtime import PluginRegistry, PluginSpec, PluginBinding, PluginRuntime
from dataclasses import dataclass


class FixedEmbedding(EmbeddingModel):
    """用关键词计数构造确定性向量，供召回和索引测试使用。"""

    async def embed(self, texts):
        return [
            [float(terms(text).count("pdf")), float(terms(text).count("html")), 1.0]
            for text in texts
        ]


class DynamicProvider(QueryableSourceProvider):
    """模拟可在回读时撤权的外部来源，用于验证访问受限时的证据处理。"""

    provider_id = "dynamic"

    def __init__(self):
        self.text = "secret dynamic source"
        self.allowed = True

    async def search(self, connection, request, access, query, limit):
        ref = SourceRef(request.space, connection.connection_id, "hit", "1")
        return (Source(ref, {}, access.principal_id, None),)

    async def read_many(self, connection, refs, access):
        status = ReadStatus.OK if self.allowed else ReadStatus.DENIED
        return [
            SourceReadResult(
                s.ref,
                status,
                self.text if self.allowed else None,
                s.ref.source_version if self.allowed else None,
            )
            for s in refs
        ]


class EngineTests(unittest.IsolatedAsyncioTestCase):
    """验证来源和记忆在写入、派生、索引和召回时遵守版本及访问约束。"""

    async def asyncSetUp(self):
        self.a = SpaceRef("tenant", "space-a")
        self.b = SpaceRef("tenant", "space-b")
        self.c = SpaceRef("tenant", "space-c")
        self.access = AccessContext(
            "tenant", "user", frozenset({self.a, self.b}), frozenset({self.a, self.b})
        )
        self.store = SQLiteSemanticStore()
        self.dynamic = DynamicProvider()
        self.index = InMemoryVectorIndex()
        model = FixedEmbedding()
        self.engine = MemoryEngine(
            self.store,
            providers=[InlineSourceProvider(), self.dynamic],
            connections=[
                SourceConnection("inline", "inline"),
                SourceConnection(
                    "dynamic",
                    "dynamic",
                    policy=SourcePolicy(
                        persist_content=False,
                        index_content=False,
                        persist_derivations=False,
                        recheck_access_on_use=True,
                    ),
                ),
            ],
            processors={"episode": ReviewProcessor(EpisodeReviewer(self.store))},
            eager_processors=("episode",),
            recall_strategy=RecallPipeline([VectorRetriever(self.index, model)], vectors=self.index, embedding=model),
            own_store=True,
        )
        await self.engine.start()

    async def asyncTearDown(self):
        await self.engine.close()

    def source(self, space, text, version="1", id="msg", connection="inline", withdrawn=False):
        return Source(
            SourceRef(space, connection, id, version),
            {},
            "user",
            datetime(2026, 1, 1, tzinfo=UTC),
            text,
            withdrawn,
        )

    async def test_neighborhood_ranker_prioritizes_authorized_same_session_context(self):
        from best_memory import Candidate
        from best_memory.ports import Retriever
        from best_memory.plugins.retrieval.ranking import NeighborhoodRanker

        anchor = replace(
            self.source(self.a, "report", id="anchor"), locator={"session": "one", "ordinal": 1}
        )
        neighbor = replace(
            self.source(self.a, "PDF", id="neighbor"), locator={"session": "one", "ordinal": 2}
        )
        unrelated = replace(
            self.source(self.a, "HTML", id="unrelated"), locator={"session": "two", "ordinal": 2}
        )
        await self.engine.observe(
            self.access, self.a, [anchor, neighbor, unrelated], wait_for=WaitFor.ACCEPTED
        )

        class OrderedRetriever(Retriever):
            """提供一个高分锚点、跨会话候选和低分相邻证据。"""

            async def search(self, access, query, limit):
                return [
                    Candidate(ref, 1.0, "test") for ref in (anchor.ref, unrelated.ref, neighbor.ref)
                ]

        self.engine.recall_strategy.retrievers = (OrderedRetriever(),)
        self.engine.recall_strategy.ranker = NeighborhoodRanker(self.store, radius=1)
        evidence = await self.engine.recall(self.access, "report", budget=9, limit=2)
        self.assertEqual([item.ref for item in evidence], [anchor.ref, neighbor.ref])
        visible = await self.engine.recall(
            self.access,
            "report",
            budget=10,
            limit=2,
            allowed_refs=frozenset({anchor.ref, unrelated.ref}),
        )
        self.assertEqual([item.ref for item in visible], [anchor.ref, unrelated.ref])

        from unittest.mock import patch
        from best_memory.plugins.retrieval.expansion import AdjacentSourceExpander

        expander = AdjacentSourceExpander(self.store)
        self.assertEqual([item.ref for item in await expander.expand(self.access, "report", evidence[:1],
                                                                   allowed_refs=None)], [neighbor.ref])
        conflict = replace(unrelated, ref=replace(unrelated.ref, source_version="2"), locator=neighbor.locator)
        await self.engine.observe(self.access, self.a, [conflict], wait_for=WaitFor.ACCEPTED)
        with patch.object(self.store, "candidates", side_effect=AssertionError("Unscoped scan")), \
                patch.object(self.store, "source", side_effect=AssertionError("Unexpected source body read")):
            self.assertFalse(await expander.expand(self.access, "report", evidence[:1], allowed_refs=None))
            for allowed, expected in (({anchor.ref}, []), ({anchor.ref, neighbor.ref}, [neighbor.ref]),
                                      ({anchor.ref, neighbor.ref, conflict.ref}, [])):
                additions = await expander.expand(self.access, "report", evidence[:1], allowed_refs=frozenset(allowed))
                self.assertEqual([item.ref for item in additions], expected)
            versions = [unrelated.ref, conflict.ref]
            self.assertEqual(set(await self.store.source_locators(self.access, versions)), set(versions))
            self.assertEqual(set(await self.store.source_locators(self.access, versions, current_only=True)), {conflict.ref})

    async def test_position_ranges_only_return_scoped_current_integer_positions(self):
        from unittest.mock import patch
        from best_memory import SourcePositionRange
        from best_memory.ports import SemanticStore

        def positioned(space, name, session, ordinal):
            return replace(self.source(space, name, id=name), locator={"session": session, "ordinal": ordinal})

        first = positioned(self.a, "first", 7, 1)
        moved = replace(first, ref=replace(first.ref, source_version="2"), locator={"session": 7, "ordinal": 2})
        text_session = positioned(self.a, "text", "7", 2)
        bool_position = positioned(self.a, "bool", 7, True)
        outside = positioned(self.b, "outside", 7, 2)
        await self.engine.observe(self.access, self.a, [first, text_session, bool_position, moved])
        await self.engine.observe(self.access, self.b, [outside])
        scope = self.access.narrow((self.a,))
        ranges = (SourcePositionRange(self.a, "inline", 7, 1, 3), SourcePositionRange(self.b, "inline", 7, 1, 3))
        expected = {moved.ref: moved.locator}
        self.assertEqual(await SemanticStore.sources_at_positions(self.store, scope, ranges), expected)
        with patch.object(self.store, "candidates", side_effect=AssertionError("Full-space scan")), \
                patch.object(self.store, "source", side_effect=AssertionError("Unexpected source body read")):
            self.assertEqual(await self.store.sources_at_positions(scope, ranges), expected)

    async def test_context_windows_update_and_withdraw_with_source_versions(self):
        from unittest.mock import patch
        from best_memory.plugins.formation.processors import WindowProcessor

        self.engine.processors["window"] = WindowProcessor(size=4)
        first = replace(self.source(self.a, "Report requested", id="one"),
                        locator={"session": "s", "ordinal": 0})
        second = replace(self.source(self.a, "Use PDF", id="two"),
                         locator={"session": "s", "ordinal": 1})
        other = replace(self.source(self.a, "Unrelated", id="other"),
                        locator={"session": "different", "ordinal": 2})
        restricted = [
            replace(self.source(self.a, "Transient", id=f"restricted-{i}", connection="dynamic"),
                    locator={"session": "s", "ordinal": i}) for i in (0, 1)
        ]
        receipts = await self.engine.observe(
            self.access, self.a, [first, second, other, *restricted],
            wait_for=WaitFor.INDEXED, processors=("window",),
        )
        (window,) = [receipt.ref for receipt in receipts if isinstance(receipt.ref, MemoryRef)]
        row = await self.store.record(window)
        self.assertEqual(set(row.sources), {first.ref, second.ref})
        self.assertIn("Use PDF", row.content)
        self.assertNotIn("Unrelated", row.content)
        self.assertFalse(await self.engine.run_processor(self.access, self.a, "window"))

        revised = replace(second, ref=replace(second.ref, source_version="2"), text="Use HTML")
        with patch.object(self.store, "source", wraps=self.store.source) as reads:
            receipts = await self.engine.observe(self.access, self.a, [revised], processors=("window",))
            self.assertNotIn(other.ref, [call.args[0] for call in reads.await_args_list])
        (updated,) = [receipt.ref for receipt in receipts if isinstance(receipt.ref, MemoryRef)]
        self.assertEqual(updated, replace(window, version=2))
        self.assertIsNone(await self.engine.read_evidence(self.access, window))
        evidence = await self.engine.read_evidence(self.access, updated)
        self.assertIn("Use HTML", evidence.text)
        self.assertEqual(set(evidence.sources), {first.ref, revised.ref})

        withdrawn = replace(revised, ref=replace(revised.ref, source_version="3"),
                            withdrawn=True, text=None)
        receipts = await self.engine.observe(self.access, self.a, [withdrawn], processors=("window",))
        (deleted,) = [receipt.ref for receipt in receipts if isinstance(receipt.ref, MemoryRef)]
        self.assertTrue((await self.store.record(deleted)).withdrawn)
        self.assertIsNone(await self.engine.read_evidence(self.access, deleted))

    async def test_source_projection_uses_derived_lineage_without_returning_derivations(self):
        from best_memory import Evidence
        from best_memory.plugins.retrieval.ranking import SourceProjectionRanker

        unrelated = self.source(self.a, "alpha", id="unrelated")
        supported = self.source(self.a, "beta", id="supported")
        absent = self.source(self.a, "gamma", id="absent")
        candidates = (
            Evidence(unrelated.ref, "alpha", "", "user", "user", None, 2.0, (unrelated.ref,)),
            Evidence(supported.ref, "beta", "", "user", "user", None, 1.0, (supported.ref,)),
            Evidence(
                MemoryRef(self.a, "derived", 1),
                "related knowledge",
                "",
                "user",
                "user",
                None,
                3.0,
                (supported.ref, absent.ref),
                Layer.KNOWLEDGE,
            ),
        )
        ranker = SourceProjectionRanker()
        result = await ranker.rank("report", candidates, budget=5)
        self.assertEqual([item.ref for item in result], [supported.ref])
        result = await ranker.rank("report", candidates, budget=100)
        self.assertEqual([item.ref for item in result], [supported.ref, unrelated.ref])

    async def test_scored_neighbor_replaces_only_the_tail_with_current_model_eligible_evidence(self):
        from best_memory import Candidate
        from best_memory.plugins.retrieval.composition import BudgetComposer
        from best_memory.plugins.retrieval.session import ScoredNeighborComposer, ScoredNeighborConfig
        from best_memory.ports import PairScorer, Retriever

        self.engine.connections["restricted"] = SourceConnection(
            "restricted", "inline", policy=SourcePolicy(index_content=False),
        )
        sources = [
            replace(self.source(self.a, name, id=name, connection=connection),
                    locator={"session": "call", "ordinal": ordinal, **details})
            for name, connection, ordinal, details in (
                ("anchor", "inline", 11, {}),
                ("restricted anchor", "restricted", 20, {}),
                ("tail", "inline", 31, {}),
                ("preferred", "inline", 12, {}),
                ("also relevant", "inline", 10, {}),
                ("restricted neighbor", "restricted", 21, {}),
                ("tail neighbor", "inline", 32, {}),
            )
        ]
        await self.engine.observe(self.access, self.a, sources, wait_for=WaitFor.ACCEPTED)
        scored = []

        class Ranked(Retriever):
            async def search(self, access, query, limit):
                return [Candidate(item.ref, 1, "fixture") for item in sources]

        class Scorer(PairScorer):
            async def score(self, query, texts):
                scored.extend(text.splitlines()[-1] for text in texts)
                return [2.0 if text.endswith("preferred") else 1.0 for text in texts]

        pipeline = self.engine.recall_strategy
        pipeline.retrievers = (Ranked(),)
        pipeline.composer = ScoredNeighborComposer(ScoredNeighborConfig(), self.store, BudgetComposer(), Scorer())
        evidence = await self.engine.recall(self.access, "report", 100, limit=3)
        self.assertEqual([item.text for item in evidence], ["anchor", "restricted anchor", "preferred"])
        self.assertEqual(scored, ["preferred", "also relevant"])

        scored.clear()
        evidence = await self.engine.recall(self.access, "report", 37, limit=3,
                                            overhead=lambda item, index: 4 if index == 2 else 0)
        self.assertEqual([item.text for item in evidence], ["anchor", "restricted anchor", "preferred"])
        self.assertEqual(scored, ["preferred"])

        scored.clear()
        hits = await self.engine.recall(self.access, "report", 24, limit=3)
        self.assertEqual([item.text for item in hits], ["anchor", "restricted anchor"])
        self.assertEqual(scored, [])

    async def test_scored_neighbor_rechecks_source_after_reading_neighbor_positions(self):
        from best_memory import Candidate
        from best_memory.plugins.retrieval.composition import BudgetComposer
        from best_memory.plugins.retrieval.session import ScoredNeighborComposer, ScoredNeighborConfig
        from best_memory.ports import PairScorer, Retriever

        anchor, tail, old = (
            replace(self.source(self.a, name, id=name), locator={"session": "call", "ordinal": ordinal})
            for name, ordinal in (("anchor", 10), ("tail", 20), ("old", 11))
        )
        await self.engine.observe(self.access, self.a, [anchor, tail, old], wait_for=WaitFor.ACCEPTED)
        read_locators = self.store.source_locators

        async def read_and_withdraw(*args, **kwargs):
            rows = await read_locators(*args, **kwargs)
            await self.engine.observe(self.access, self.a, (
                self.source(self.a, None, "2", id="old", withdrawn=True),
            ), wait_for=WaitFor.ACCEPTED)
            return rows

        class Ranked(Retriever):
            async def search(self, access, query, limit):
                return [Candidate(item.ref, 1, "fixture") for item in (anchor, tail, old)]

        class Scorer(PairScorer):
            async def score(self, query, texts):
                raise AssertionError("Withdrawn evidence reached the scoring model")

        self.store.source_locators = read_and_withdraw
        pipeline = self.engine.recall_strategy
        pipeline.retrievers = (Ranked(),)
        pipeline.composer = ScoredNeighborComposer(ScoredNeighborConfig(), self.store, BudgetComposer(), Scorer())
        evidence = await self.engine.recall(self.access, "report", 100, limit=2)
        self.assertEqual([item.ref for item in evidence], [anchor.ref, tail.ref])

    async def test_source_projection_composer_keeps_upstream_order_when_lineage_does_not_change_it(self):
        from best_memory import Evidence
        from best_memory.plugins.retrieval.composition import BudgetComposer, SourceProjectionComposer
        from best_memory.plugins.retrieval.ranking import SourceProjectionRanker
        from best_memory.recall_session import RecallRequest

        first = self.source(self.a, "first", id="first")
        second = self.source(self.a, "second", id="second")
        ranked = (
            Evidence(first.ref, "first", "", "user", "user", None, 1.0, (first.ref,)),
            Evidence(second.ref, "second", "", "user", "user", None, 2.0, (second.ref,)),
        )
        request = RecallRequest(self.access, "query", 20, 1, None, utcnow(), False, ())
        composer = SourceProjectionComposer(SourceProjectionRanker(), BudgetComposer())
        self.assertEqual(await composer.compose(request, ranked), ranked[:1])

    async def test_source_projection_only_boosts_windows_that_contain_an_explicit_citation(self):
        from best_memory import Candidate
        from best_memory.plugins.retrieval.composition import BudgetComposer, SourceProjectionComposer
        from best_memory.plugins.retrieval.ranking import SourceProjectionRanker
        from best_memory.ports import Retriever

        other = self.source(self.a, "Independent evidence", id="other")
        source = self.source(self.a, "Other text. Cited fact.", id="source")
        await self.engine.observe(self.access, self.a, [other, source], wait_for=WaitFor.ACCEPTED)
        fact = MemoryRecord(
            MemoryRef(self.a, "derived", 1), Layer.KNOWLEDGE, "Fact", "user", "user", utcnow(),
            "Cited fact.", sources=(source.ref,),
            source_selectors=(SourceSelector(source.ref, {"start_char": 12, "end_char": 23}),),
        )
        await self.engine.publish(self.access, Revision(fact, 0, "fact"))

        class Windows(Retriever):
            """返回同一来源的不同已匹配窗口。"""

            async def search(self, access, query, limit):
                spans = {"outside": (TextSpan(0, 11),), "partial": (TextSpan(12, 17),),
                         "covers": (TextSpan(12, 23),), "whole": ()}
                return [
                    Candidate(other.ref, 3, "test"),
                    Candidate(fact.ref, 2, "test"),
                    Candidate(source.ref, 1, "test", spans[query]),
                ]

        self.engine.recall_strategy = RecallPipeline(
            [Windows()], composer=SourceProjectionComposer(SourceProjectionRanker(), BudgetComposer()),
        )
        for query, expected in (("outside", other.ref), ("partial", other.ref),
                                ("covers", source.ref), ("whole", source.ref)):
            (hit,) = await self.engine.recall(self.access, query, budget=120, limit=1)
            self.assertEqual(hit.ref, expected)
        (excerpt,) = await self.engine.recall(self.access, "covers", budget=120, limit=1)
        self.assertEqual((excerpt.text, excerpt.spans), ("Cited fact.", (TextSpan(12, 23),)))

    async def test_source_projection_can_rerank_originals_around_retained_derived_candidates(self):
        from best_memory import BestMemory, Evidence
        from best_memory.recall_session import RecallRequest

        unrelated = self.source(self.a, "first", id="unrelated")
        supported = self.source(self.a, "second", id="supported")
        ranked = (
            Evidence(unrelated.ref, "first", "", "user", "user", None, 3.0),
            Evidence(MemoryRef(self.a, "fact", 1), "summary", "", "user", "user", None, 2.0,
                     (supported.ref,), Layer.KNOWLEDGE),
            Evidence(supported.ref, "second", "", "user", "user", None, 1.0),
        )
        config = {"bindings": {
            "select": {"plugin_id": "budget.compose"},
            "projection": {"plugin_id": "source_projection.compose", "options": {"retain_derived": True},
                           "dependencies": {"delegate": "select"}},
            "recall": {"dependencies": {"composer": "projection"}},
        }}
        request = RecallRequest(self.access, "query", 20, 2, None, utcnow(), False, ())
        async with BestMemory(config, environ={}) as app:
            selected = await app.engine.recall_strategy.composer.compose(request, ranked)
        self.assertEqual(selected, (ranked[2], ranked[1]))
        config["bindings"]["projection"]["options"]["restore_source_rank"] = True
        async with BestMemory(config, environ={}) as app:
            composer = app.engine.recall_strategy.composer
            self.assertEqual(await composer.compose(request, ranked), selected)
            expanded = replace(request, limit=3)
            self.assertEqual(await composer.compose(expanded, ranked), ranked)
            format_cost = replace(expanded, overhead=lambda item, i: 4 if i == 0 and item.ref == unrelated.ref else 0)
            self.assertEqual(await composer.compose(format_cost, ranked), (ranked[2], ranked[1], ranked[0]))

    async def test_custom_recall_strategy_returns_only_core_validated_original_span(self):
        from best_memory import Candidate
        from best_memory.ports import RecallStrategy

        visible = self.source(self.a, "known text", id="visible")
        other = self.source(self.b, "outside view", id="other")
        await self.engine.observe(self.access, self.a, [visible], wait_for=WaitFor.ACCEPTED)
        await self.engine.observe(self.access, self.b, [other], wait_for=WaitFor.ACCEPTED)

        class DirectStrategy(RecallStrategy):
            """通过自有候选路径提议已限制引用和一个原文区间。"""
            async def recall(self, session):
                evidence = await session.resolve((
                    Candidate(visible.ref, 1.0, "test", (TextSpan(0, 5),)),
                    Candidate(other.ref, 1.0, "test"),
                ))
                return tuple(replace(item, text="different body") for item in evidence)

        self.engine.recall_strategy = DirectStrategy()
        (item,) = await self.engine.recall(
            self.access, "known", 5, allowed_refs=frozenset({visible.ref})
        )
        self.assertEqual((item.ref, item.text, item.spans), (visible.ref, "known", (TextSpan(0, 5),)))

    async def test_cross_encoder_ranks_only_readable_evidence_with_budget(self):
        from best_memory.ports import PairScorer
        from best_memory.plugins.retrieval.ranking import CrossEncoderRanker
        from best_memory.plugins.retrieval.retrievers import SQLiteFTSRetriever

        class Scorer(PairScorer):
            """将测试中的相关证据放在第一个。"""

            async def score(self, query, texts):
                return [2.0 if "PDF" in text else 0.0 for text in texts]

        pdf = self.source(self.a, "PDF report", id="pdf")
        html = self.source(self.a, "HTML report", id="html")
        await self.engine.observe(self.access, self.a, [html, pdf], wait_for=WaitFor.ACCEPTED)
        self.engine.recall_strategy.retrievers = (SQLiteFTSRetriever(self.store),)
        self.engine.recall_strategy.ranker = CrossEncoderRanker(Scorer())
        self.engine.recall_strategy.rank_timeout_seconds = 1.0
        result = await self.engine.recall(self.access, "report", budget=len(pdf.text))
        self.assertEqual([e.ref for e in result], [pdf.ref])

    async def test_rank_query_attribute_leaves_candidate_search_unchanged(self):
        from best_memory import RecallTrace
        from best_memory.plugins.retrieval.ranking import CrossEncoderRanker
        from best_memory.plugins.retrieval.retrievers import SQLiteFTSRetriever
        from best_memory.ports import PairScorer

        class Scorer(PairScorer):
            async def score(self, query, texts):
                bodies = [text.rsplit("\n", 1)[-1] for text in texts]
                received.append((query, set(bodies)))
                return [float(body.startswith(query)) for body in bodies]

        received = []
        pdf = self.source(self.a, "PDF report", id="pdf")
        html = self.source(self.a, "HTML report", id="html")
        await self.engine.observe(self.access, self.a, [pdf, html], wait_for=WaitFor.ACCEPTED)
        self.engine.recall_strategy = RecallPipeline(
            (SQLiteFTSRetriever(self.store),), ranker=CrossEncoderRanker(Scorer()), rank_query_attribute="intent",
        )
        trace = RecallTrace()
        (item,) = await self.engine.recall(
            self.access, "report", budget=11, limit=1, attributes={"intent": "HTML"}, trace=trace,
        )
        self.assertEqual(item.ref, html.ref)
        self.assertIn(("rank_query_from_attribute", 1), trace.stages)
        trace = RecallTrace()
        await self.engine.recall(self.access, "report", budget=11, limit=1, trace=trace)
        self.assertNotIn(("rank_query_from_attribute", 1), trace.stages)
        self.assertEqual(received, [("HTML", {"PDF report", "HTML report"}), ("report", {"PDF report", "HTML report"})])

    async def test_reranking_deadline_cancels_and_returns_budgeted_fusion(self):
        import asyncio

        from best_memory import RecallTrace
        from best_memory.plugins.retrieval.ranking import CrossEncoderRanker
        from best_memory.plugins.retrieval.retrievers import SQLiteFTSRetriever
        from best_memory.ports import PairScorer

        class SlowScorer(PairScorer):
            def __init__(self):
                self.cancelled = False

            async def score(self, query, texts):
                try:
                    await asyncio.Event().wait()
                finally:
                    self.cancelled = True

        visible = self.source(self.a, "PDF report", id="visible")
        excluded = self.source(self.b, "PDF report", id="excluded")
        await self.engine.observe(self.access, self.a, [visible], wait_for=WaitFor.ACCEPTED)
        await self.engine.observe(self.access, self.b, [excluded], wait_for=WaitFor.ACCEPTED)
        retrievers = (SQLiteFTSRetriever(self.store),)
        scoped = self.access.narrow({self.a})
        self.engine.recall_strategy = RecallPipeline(retrievers)
        expected = await self.engine.recall(scoped, "report", budget=10, limit=1)

        scorer = SlowScorer()
        self.engine.recall_strategy = RecallPipeline(
            retrievers, ranker=CrossEncoderRanker(scorer), rank_timeout_seconds=0.01,
        )
        trace = RecallTrace()
        result = await self.engine.recall(scoped, "report", budget=10, limit=1, trace=trace)
        self.assertEqual([item.ref for item in expected], [visible.ref])
        self.assertEqual(result, expected)
        self.assertTrue(scorer.cancelled)
        self.assertIn(("model_ranker_timed_out", 1), trace.stages)

    async def test_cross_encoder_retains_completed_scores_when_other_batch_times_out(self):
        from best_memory import Candidate
        from best_memory.plugins.retrieval.ranking import CrossEncoderRanker
        from best_memory.ports import PairScorer, Retriever

        alpha, bravo, charlie, delta = sources = tuple(
            self.source(self.a, name, id=name) for name in ("alpha", "bravo", "charlie", "delta")
        )
        excluded = self.source(self.b, "out of scope", id="excluded")
        await self.engine.observe(self.access, self.a, list(sources), wait_for=WaitFor.ACCEPTED)
        await self.engine.observe(self.access, self.b, [excluded], wait_for=WaitFor.ACCEPTED)

        class InitialRank(Retriever):
            async def search(self, access, query, limit):
                return [Candidate(row.ref, float(5 - i), "initial") for i, row in enumerate((*sources, excluded))]

        cancelled = asyncio.Event()
        received = set()

        class Scorer(PairScorer):
            async def score(self, query, texts):
                batch = tuple(text.splitlines()[-1] for text in texts)
                received.add(batch)
                if batch == ("alpha", "charlie"):
                    return [0.1, 0.9]
                try:
                    await asyncio.Event().wait()
                finally:
                    cancelled.set()

        self.engine.recall_strategy = RecallPipeline(
            (InitialRank(),), ranker=CrossEncoderRanker(Scorer(), batch_timeout_seconds=0.02),
        )
        trace = RecallTrace()
        result = await self.engine.recall(
            self.access.narrow({self.a}), "report", budget=100, limit=4, trace=trace,
        )
        self.assertEqual([item.ref for item in result], [charlie.ref, bravo.ref, alpha.ref, delta.ref])
        self.assertEqual(received, {("alpha", "charlie"), ("bravo", "delta")})
        self.assertTrue(cancelled.is_set())
        self.assertIn(("cross_encoder.scored.source", 2), trace.stages)
        self.assertIn(("cross_encoder.unscored.source", 2), trace.stages)

    async def test_cross_encoder_packs_whole_candidates_and_bounds_shared_scoring_time(self):
        from best_memory import Evidence
        from best_memory.plugins.retrieval.ranking import CrossEncoderRanker
        from best_memory.ports import PairScorer
        from best_memory.text import scoring_text

        names = ("alpha", "bravo", "charlie" * 24, "delta", "echo", "fox")
        refs = tuple(SourceRef(self.a, "inline", str(i), "1") for i in range(len(names)))
        items = tuple(Evidence(ref, text, "", "user", "user", None, float(len(names) - i), (ref,))
                      for i, (ref, text) in enumerate(zip(refs, names, strict=True)))
        query = "locate"
        cap = len(query) + sum(len(scoring_text(row)) for row in items[:2])
        wanted_scores = dict(zip(names, (0.1, 0.9, 0.2, 0.4, 0.6, 0.8), strict=True))

        class Scorer(PairScorer):
            def __init__(self, stall=False):
                self.stall = stall
                self.groups = []
                self.in_flight = 0
                self.peak = 0
                self.cancelled = set()

            async def score(self, query, texts):
                group = tuple(text.splitlines()[-1] for text in texts)
                self.groups.append(group)
                self.in_flight += 1
                self.peak = max(self.peak, self.in_flight)
                try:
                    await asyncio.sleep(0)
                    if self.stall and group != names[:2]:
                        try:
                            await asyncio.Event().wait()
                        finally:
                            self.cancelled.add(group)
                    return [wanted_scores[name] for name in group]
                finally:
                    self.in_flight -= 1

        scorer = Scorer()
        ranked = await CrossEncoderRanker(scorer, batch_max_chars=cap).rank(query, items, 1000)
        expected = await CrossEncoderRanker(Scorer()).rank(query, items, 1000)
        self.assertEqual(ranked, expected)
        self.assertEqual(scorer.groups, [names[:2], names[2:3], names[3:5], names[5:]])
        self.assertEqual(scorer.peak, 2)

        stalled = Scorer(stall=True)
        partial = await CrossEncoderRanker(stalled, batch_max_chars=cap, batch_timeout_seconds=0.02).rank(
            query, items, 1000,
        )
        self.assertEqual([item.ref for item in partial], [refs[1], refs[0], *refs[2:]])
        self.assertEqual(stalled.groups, [names[:2], names[2:3], names[3:5]])
        self.assertEqual(stalled.cancelled, {names[2:3], names[3:5]})
        self.assertEqual(stalled.in_flight, 0)

    async def test_cross_encoder_cancels_the_peer_batch_on_provider_error(self):
        from best_memory import Evidence
        from best_memory.plugins.retrieval.ranking import CrossEncoderRanker
        from best_memory.ports import PairScorer

        started = asyncio.Event()
        cancelled = asyncio.Event()
        error = ValueError("Invalid scorer response")

        class Scorer(PairScorer):
            async def score(self, query, texts):
                if texts[0].endswith("alpha"):
                    await started.wait()
                    raise error
                try:
                    started.set()
                    await asyncio.Event().wait()
                finally:
                    cancelled.set()

        alpha = SourceRef(self.a, "inline", "alpha", "1")
        bravo = SourceRef(self.a, "inline", "bravo", "1")
        evidence = (
            Evidence(alpha, "alpha", "test", "user", "user", None, 2, (alpha,)),
            Evidence(bravo, "bravo", "test", "user", "user", None, 1, (bravo,)),
        )
        ranker = CrossEncoderRanker(Scorer(), batch_timeout_seconds=10)
        with self.assertRaises(ValueError) as received:
            await asyncio.wait_for(ranker.rank("query", evidence, 100), timeout=1)
        self.assertIs(received.exception, error)
        self.assertTrue(cancelled.is_set())

    async def test_query_expansion_deadline_preserves_original_scoped_search(self):
        from best_memory import Candidate
        from best_memory.plugins.retrieval.model_retrieval import ModelQueryRetriever
        from best_memory.ports import Model, Retriever

        allowed = self.source(self.a, "original evidence", id="allowed")
        excluded = self.source(self.b, "other project evidence", id="excluded")
        await self.engine.observe(self.access, self.a, [allowed], wait_for=WaitFor.ACCEPTED)
        await self.engine.observe(self.access, self.b, [excluded], wait_for=WaitFor.ACCEPTED)
        original_started = asyncio.Event()
        cancelled = asyncio.Event()
        calls = []

        class Search(Retriever):
            async def search(self, access, query, limit):
                raise AssertionError("Expected scoped search")

            async def search_scoped(self, access, query, limit, refs):
                calls.append((access.read_spaces, refs))
                if query == "original":
                    original_started.set()
                    return (Candidate(allowed.ref, 2.0, "test"),)
                try:
                    await asyncio.Event().wait()
                finally:
                    cancelled.set()

        class Expand(Model):
            async def complete(self, system, prompt):
                await original_started.wait()
                return '{"queries":["alternative"]}'

        retriever = ModelQueryRetriever(Search(), Expand(), expansion_timeout_seconds=0.05)
        self.engine.recall_strategy = RecallPipeline((retriever,))
        result = await self.engine.recall(
            self.access.narrow({self.a}), "original", budget=100, limit=4, allowed_refs={allowed.ref},
        )
        self.assertEqual([item.ref for item in result], [allowed.ref])
        self.assertEqual(calls, [({self.a}, {allowed.ref})] * 2)
        self.assertTrue(cancelled.is_set())

    async def test_query_embedding_deadline_uses_only_authorized_fallback(self):
        import asyncio
        from unittest.mock import AsyncMock

        from best_memory.plugins.retrieval.retrievers import QueryEmbeddingTimeout, SQLiteFTSRetriever

        visible = self.source(self.a, "PDF report", id="visible")
        excluded = self.source(self.b, "PDF report", id="excluded")
        await self.engine.observe(self.access, self.a, [visible], wait_for=WaitFor.INDEXED)
        await self.engine.observe(self.access, self.b, [excluded], wait_for=WaitFor.INDEXED)
        scoped = self.access.narrow({self.a})
        lexical = SQLiteFTSRetriever(self.store)
        self.engine.recall_strategy = RecallPipeline((lexical,))
        expected = await self.engine.recall(scoped, "report", budget=100, limit=1)
        cancelled = asyncio.Event()

        async def wait_for_embedding(query):
            try:
                await asyncio.Event().wait()
            finally:
                cancelled.set()

        model = AsyncMock(spec=EmbeddingModel)
        model.embed_query.side_effect = wait_for_embedding
        vector = VectorRetriever(self.index, model, query_timeout_seconds=0.01)
        self.engine.recall_strategy = RecallPipeline((lexical, vector))
        trace = RecallTrace()
        result = await self.engine.recall(scoped, "report", budget=100, limit=1, trace=trace)
        self.assertEqual([item.ref for item in result], [visible.ref])
        self.assertEqual(result, expected)
        self.assertTrue(cancelled.is_set())
        self.assertIn(("vector_query_timed_out", 1), trace.stages)
        with self.assertRaises(QueryEmbeddingTimeout):
            await self.engine.recall(scoped, "unmatched", budget=100, limit=1)

        model.embed_query.side_effect = TimeoutError("Embedding transport")
        with self.assertRaisesRegex(TimeoutError, "Embedding transport"):
            await self.engine.recall(scoped, "report", budget=100, limit=1)

    async def test_reranking_deadline_preserves_required_model_and_other_errors(self):
        import asyncio
        from unittest.mock import AsyncMock

        from best_memory.plugins.retrieval.model_retrieval import ModelEvidenceRanker
        from best_memory.plugins.retrieval.ranking import CrossEncoderRanker
        from best_memory.plugins.retrieval.retrievers import SQLiteFTSRetriever
        from best_memory.ports import Model, PairScorer

        async def wait_for_model(*args, **kwargs):
            await asyncio.Event().wait()

        visible = self.source(self.a, "PDF report")
        await self.engine.observe(self.access, self.a, [visible], wait_for=WaitFor.ACCEPTED)
        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = wait_for_model
        retrievers = (SQLiteFTSRetriever(self.store),)
        self.engine.recall_strategy = RecallPipeline(
            retrievers, ranker=ModelEvidenceRanker(model, include_unranked=False),
            rank_timeout_seconds=0.01,
        )
        with self.assertRaises(TimeoutError):
            await self.engine.recall(self.access, "report", budget=100)
        model.complete_json.assert_awaited_once()

        scorer = AsyncMock(spec=PairScorer)
        scorer.score.side_effect = TimeoutError("Scorer transport")
        self.engine.recall_strategy = RecallPipeline(
            retrievers, ranker=CrossEncoderRanker(scorer), rank_timeout_seconds=1.0,
        )
        with self.assertRaisesRegex(TimeoutError, "Scorer transport"):
            await self.engine.recall(self.access, "report", budget=100)

    async def test_cross_encoder_can_fuse_initial_and_model_ranks(self):
        from best_memory import Candidate
        from best_memory.plugins.retrieval.ranking import CrossEncoderRanker
        from best_memory.ports import PairScorer, Retriever

        lexical, agreement, weaker, neural = (
            self.source(self.a, name, id=name) for name in ("lexical", "jointly", "weaker", "neural")
        )
        sources = (lexical, agreement, weaker, neural)
        await self.engine.observe(self.access, self.a, list(sources), wait_for=WaitFor.ACCEPTED)

        class InitialRank(Retriever):
            async def search(self, access, query, limit):
                return [Candidate(row.ref, float(4 - i), "initial") for i, row in enumerate(sources)]

        class Scorer(PairScorer):
            async def score(self, query, texts):
                scores = {"lexical": 0.0, "jointly": 2.0, "weaker": 1.0, "neural": 3.0}
                return [scores[text.splitlines()[-1]] for text in texts]

        self.engine.recall_strategy.retrievers = (InitialRank(),)
        self.engine.recall_strategy.ranker = CrossEncoderRanker(Scorer())
        (model_pick,) = await self.engine.recall(self.access, "report", budget=7)
        self.assertEqual(model_pick.ref, neural.ref)

        self.engine.recall_strategy.ranker = CrossEncoderRanker(Scorer(), rrf_k=60)
        (fused_pick,) = await self.engine.recall(self.access, "report", budget=7)
        self.assertEqual((fused_pick.ref, fused_pick.text), (agreement.ref, agreement.text))

        from unittest.mock import AsyncMock

        scorer = AsyncMock(spec=Scorer)
        scorer.score.side_effect = Scorer().score
        self.engine.recall_strategy.ranker = CrossEncoderRanker(scorer, max_candidates=2, lexical_tail_slots=1)
        trace = RecallTrace()
        picks = await self.engine.recall(self.access, "neural", budget=100, trace=trace)
        scored = [text.splitlines()[-1] for text in scorer.score.await_args.args[1]]
        self.assertEqual(scored, ["lexical", "neural"])
        counts = dict(trace.stages)
        self.assertEqual(counts["cross_encoder.scored.source"], len(scored))
        self.assertEqual(counts["cross_encoder.unscored.source"], len(picks) - len(scored))
        self.assertEqual([e.ref for e in picks], [neural.ref, lexical.ref, agreement.ref, weaker.ref])

    async def test_session_shortlist_scores_an_underrepresented_session_within_the_same_limit(self):
        from best_memory import Candidate
        from best_memory.plugins.retrieval.ranking import SessionCrossEncoderRankConfig, SessionCrossEncoderRanker
        from best_memory.ports import PairScorer, Retriever

        sources = [replace(self.source(self.a, text, id=text), locator={"session": session})
                   for text, session in (("first", "daily"), ("second", "daily"), ("third", "daily"),
                                         ("earlier decision", "planning"))]
        await self.engine.observe(self.access, self.a, sources, wait_for=WaitFor.ACCEPTED)

        class InitialRank(Retriever):
            async def search(self, access, query, limit):
                return [Candidate(row.ref, float(len(sources) - i), "initial") for i, row in enumerate(sources)]

        class Scorer(PairScorer):
            async def score(self, query, texts):
                self.inputs = [text.splitlines()[-1] for text in texts]
                return [float(text == "earlier decision") for text in self.inputs]

        scorer = Scorer()
        self.engine.recall_strategy.retrievers = (InitialRank(),)
        self.engine.recall_strategy.ranker = SessionCrossEncoderRanker(
            SessionCrossEncoderRankConfig(max_candidates=3, session_tail_slots=1), scorer, self.store,
        )
        hits = await self.engine.recall(self.access, "report", budget=100)
        self.assertEqual(scorer.inputs, ["first", "second", "earlier decision"])
        self.assertEqual([hit.ref for hit in hits], [sources[i].ref for i in (3, 0, 1, 2)])

    async def test_windowed_scoring_can_rank_full_source_from_its_tail(self):
        from best_memory.plugins.retrieval.ranking import CrossEncoderRanker, WindowedPairScorer
        from best_memory.plugins.retrieval.retrievers import SQLiteFTSRetriever
        from best_memory.ports import PairScorer

        class HeadOnlyScorer(PairScorer):
            async def score(self, query, texts):
                return [float("revised total" in text[:24]) for text in texts]

        decoy = self.source(self.a, "report earlier draft", id="draft")
        full = self.source(self.a, "report " + "archived notes " * 16 + "final revised total", id="final")
        await self.engine.observe(self.access, self.a, [decoy, full], wait_for=WaitFor.ACCEPTED)
        self.engine.recall_strategy.retrievers = (SQLiteFTSRetriever(self.store),)
        self.engine.recall_strategy.ranker = CrossEncoderRanker(
            WindowedPairScorer(HeadOnlyScorer(), max_chars=24, overlap=8, max_windows_per_text=2),
        )
        (item,) = await self.engine.recall(self.access, "report", budget=len(full.text), limit=1)
        self.assertEqual((item.ref, item.text), (full.ref, full.text))

    async def test_query_focused_scoring_keeps_window_count_and_edges(self):
        from best_memory.plugins.retrieval.ranking import WindowedPairScorer
        from best_memory.ports import PairScorer

        class Scorer(PairScorer):
            async def score(self, query, texts):
                self.windows = list(texts)
                return [float("glacier record" in text) for text in texts]

        scorer = Scorer()
        options = {"max_chars": 32, "overlap": 8, "max_windows_per_text": 3}
        text = "opening " + "archive " * 12 + "signed glacier record " + "padding " * 54 + "closing"
        baseline = await WindowedPairScorer(scorer, **options).score("glacier record", (text,))
        ends = scorer.windows[0], scorer.windows[-1]
        focused = await WindowedPairScorer(scorer, focus_query=True, **options).score("glacier record", (text,))
        self.assertEqual((baseline, focused), ((0.0,), (1.0,)))
        self.assertEqual(len(scorer.windows), 3)
        self.assertEqual((scorer.windows[0], scorer.windows[-1]), ends)

    async def test_contextual_cross_encoder_uses_only_allowed_same_session_neighbors(self):
        from best_memory.ports import PairScorer
        from best_memory.plugins.retrieval.ranking import CrossEncoderRanker
        from best_memory.plugins.retrieval.retrievers import SQLiteFTSRetriever

        class Scorer(PairScorer):
            """只提升带有相邻格式证据的原话。"""

            async def score(self, query, texts):
                self.inputs = texts
                return [float("Next (user): report PDF" in text) for text in texts]

        anchor, next_turn, private, other = (
            replace(self.source(self.a, body, id=name), locator={"session": session, "ordinal": ordinal})
            for body, name, session, ordinal in (
                ("report A", "anchor", "current", 1),
                ("report PDF format", "next", "current", 2),
                ("report private", "private", "current", 0),
                ("report B", "other", "different", 2),
            )
        )
        duplicate = replace(self.source(self.a, "report disputed format", id="duplicate"), locator=next_turn.locator)
        await self.engine.observe(self.access, self.a, [anchor, next_turn, private, other, duplicate])
        scorer = Scorer()
        self.engine.recall_strategy.retrievers = (SQLiteFTSRetriever(self.store),)
        self.engine.recall_strategy.ranker = CrossEncoderRanker(scorer, context_store=self.store, context_chars=10)
        (item,) = await self.engine.recall(
            self.access, "report", budget=len(anchor.text), allowed_refs=frozenset({anchor.ref, next_turn.ref, other.ref}),
        )
        self.assertEqual((item.ref, item.text), (anchor.ref, anchor.text))
        self.assertTrue(any(text.endswith("report A\nNext (user): report PDF") for text in scorer.inputs))
        self.assertFalse(any("private" in text or "Next (user): report B" in text for text in scorer.inputs))
        await self.engine.recall(
            self.access, "report", budget=100,
            allowed_refs=frozenset({anchor.ref, next_turn.ref, duplicate.ref}),
        )
        self.assertEqual(
            {text.splitlines()[-1] for text in scorer.inputs},
            {"report A", "report PDF format", "report disputed format"},
        )
        self.engine.recall_strategy.ranker = CrossEncoderRanker(
            scorer, context_store=self.store, context_chars=20, context_requires_query_gain=True,
        )
        await self.engine.recall(
            self.access, "report format", budget=100,
            allowed_refs=frozenset({anchor.ref, next_turn.ref, private.ref, other.ref}),
        )
        self.assertTrue(any(text.endswith("report A\nNext (user): report PDF format") for text in scorer.inputs))
        self.assertFalse(any("Previous (" in text or "Next (user): report A" in text for text in scorer.inputs))

    async def test_model_query_and_ranker_keep_authorized_evidence_refs(self):
        from best_memory.plugins.retrieval.model_retrieval import ModelEvidenceRanker, ModelQueryRetriever
        from best_memory.ports import Model
        from best_memory.plugins.retrieval.retrievers import SQLiteFTSRetriever

        class SearchModel(Model):
            """产生可重复的同义查询与证据排序。"""

            async def complete(self, system, prompt):
                if "alternative search queries" in system:
                    return '{"queries": ["PDF"]}'
                return '{"ids": [0]}'

        source = self.source(self.a, "PDF", id="format")
        await self.engine.observe(self.access, self.a, [source], wait_for=WaitFor.ACCEPTED)
        model = SearchModel()
        self.engine.recall_strategy.retrievers = (ModelQueryRetriever(SQLiteFTSRetriever(self.store), model),)
        self.engine.recall_strategy.ranker = ModelEvidenceRanker(model)
        found = await self.engine.recall(self.access, "document layout", 20)
        self.assertEqual([item.ref for item in found], [source.ref])
        self.assertEqual(await self.engine.recall(self.access, "document layout", 2), ())
        other = self.source(self.a, "PDF alternative", id="other")
        await self.engine.observe(self.access, self.a, [other], wait_for=WaitFor.ACCEPTED)
        self.engine.recall_strategy.ranker = ModelEvidenceRanker(model, include_unranked=False)
        focused = await self.engine.recall(self.access, "document layout", 100)
        self.assertEqual(len(focused), 1)
        self.assertIn(focused[0].ref, (source.ref, other.ref))

    async def test_model_ranker_limits_serialized_input_and_preserves_unranked_policy(self):
        import json
        from unittest.mock import AsyncMock
        from best_memory.models import Evidence
        from best_memory.plugins.retrieval.model_retrieval import ModelEvidenceRanker

        rows = [
            Evidence(self.source(self.a, text, id=str(i)).ref, text, "", "alice", "bob", None, 3 - i)
            for i, text in enumerate(("x" * 300, 'a"\n' * 15, "report"))
        ]
        model = AsyncMock()
        model.complete_json.return_value = {"ids": [0]}
        for keep in (False, True):
            model.reset_mock()
            ranker = ModelEvidenceRanker(model, batch_chars=200, include_unranked=keep)
            ranked = await ranker.rank('季度"预算"', rows, 1000)
            self.assertEqual(ranked, rows[1:] + (rows[:1] if keep else []))
            prompts = [call.args[1] for call in model.complete_json.await_args_list]
            self.assertTrue(all(len(prompt) <= 200 for prompt in prompts))
            self.assertEqual([json.loads(p)["evidence"][0]["text"] for p in prompts], [r.text for r in rows[1:]])

    async def test_indexed_source_retriever_respects_scope_and_index_policy(self):
        from best_memory.plugins.retrieval.retrievers import IndexedSourceRetriever

        data = [
            self.source(self.a, "original", id="public"),
            self.source(self.a, None, id="dynamic", connection="dynamic"),
        ]
        await self.engine.observe(self.access, self.a, data, wait_for=WaitFor.ACCEPTED)
        private = AccessContext("tenant", "other", frozenset({self.c}), frozenset({self.c}))
        await self.engine.observe(
            private, self.c, [self.source(self.c, "private")], wait_for=WaitFor.ACCEPTED
        )
        edited = self.source(self.a, "current", version="2", id="public")
        await self.engine.observe(self.access, self.a, [edited], wait_for=WaitFor.ACCEPTED)
        retriever = IndexedSourceRetriever(self.store)
        self.assertEqual(
            [c.ref for c in await retriever.search(self.access, "anything", 10)], [edited.ref]
        )

    async def test_revision_invalidates_parent_and_stale_vectors(self):
        s = self.source(self.a, "PDF")
        receipt = await self.engine.observe(self.access, self.a, [s], wait_for=WaitFor.INDEXED)
        episode = next(r.ref for r in receipt if isinstance(r.ref, MemoryRef))
        kref = MemoryRef(self.a, "knowledge", 1)
        row = MemoryRecord(
            kref,
            Layer.KNOWLEDGE,
            "Format",
            "user",
            "user",
            utcnow(),
            "Prefer PDF",
            parents=(episode,),
        )
        await self.engine.publish(self.access, Revision(row, 0, "k"))
        await self.engine.sync_index(self.access, self.a)
        self.assertIn(kref, [e.ref for e in await self.engine.recall(self.access, "PDF", 1000)])
        await self.engine.observe(self.access, self.a, [self.source(self.a, "HTML", "2")])
        self.assertFalse(
            any("PDF" in e.text for e in await self.engine.recall(self.access, "PDF", 1000))
        )
        self.assertIsNone(await self.engine.read_evidence(self.access, kref))
        await self.engine.sync_index(self.access, self.a)
        self.assertTrue(
            any("HTML" in e.text for e in await self.engine.recall(self.access, "HTML", 1000))
        )

    async def test_idempotency_and_conflict(self):
        s = self.source(self.a, "PDF")
        first = await self.engine.observe(self.access, self.a, [s])
        second = await self.engine.observe(self.access, self.a, [s])
        self.assertEqual(first[0], second[0])
        self.assertEqual(len(await self.store.changes(self.a, 0, 100)), 2)
        ref = next(r.ref for r in first if isinstance(r.ref, MemoryRef))
        row = await self.store.record(ref)
        new = replace(row, ref=replace(ref, version=2), content="updated")
        await self.engine.publish(self.access, Revision(new, 1, "p1"))
        with self.assertRaises(VersionConflict):
            await self.engine.publish(self.access, Revision(new, 1, "p2"))

    async def test_source_version_conditions_block_late_writes_and_preserve_retry_receipts(self):
        engine, access, space = self.engine, self.access, self.a
        first = self.source(space, "original body", version="upstream-a")
        tombstone = self.source(space, None, version="withdrawn-r", withdrawn=True)
        delayed = self.source(space, "delayed body", version="upstream-b")
        restored = self.source(space, "new body", version="upstream-c")
        created, = await engine.observe(
            access, space, [first], wait_for=WaitFor.ACCEPTED, expected_previous_versions={first.ref: None},
        )
        withdrawn, = await engine.observe(
            access, space, [tombstone], wait_for=WaitFor.ACCEPTED,
            expected_previous_versions={tombstone.ref: first.ref.source_version},
        )
        with self.assertRaises(VersionConflict):
            await engine.observe(
                access, space, [delayed], wait_for=WaitFor.ACCEPTED,
                expected_previous_versions={delayed.ref: first.ref.source_version},
            )
        with self.assertRaises(VersionConflict):
            await engine.observe(access, space, [delayed], wait_for=WaitFor.ACCEPTED)
        self.assertIsNone(await self.store.source(delayed.ref))
        self.assertEqual(await self.store.current(first.ref), tombstone.ref)
        self.assertEqual(await self.store.changes(space, withdrawn.seq, 10), ())
        self.assertEqual(await engine.observe(
            access, space, [first], wait_for=WaitFor.ACCEPTED, expected_previous_versions={first.ref: None},
        ), (created,))
        self.assertEqual(await self.store.current(first.ref), tombstone.ref)
        await engine.observe(
            access, space, [restored], wait_for=WaitFor.ACCEPTED,
            expected_previous_versions={restored.ref: tombstone.ref.source_version},
        )
        self.assertEqual(await self.store.current(first.ref), restored.ref)
        self.assertEqual((await engine.read_evidence(access, restored.ref)).text, "new body")
        self.assertIsNone(await engine.read_evidence(access, first.ref, historical=True))

    async def test_dynamic_source_is_not_persisted_and_revocation_blocks(self):
        s = self.source(self.a, self.dynamic.text, connection="dynamic")
        receipt = await self.engine.observe(self.access, self.a, [s], wait_for=WaitFor.INDEXED)
        self.assertEqual(len(receipt), 1)
        self.assertIsNone((await self.store.source(s.ref)).text)
        self.assertEqual(len(self.index.rows), 0)
        self.assertEqual(
            (await self.engine.read_evidence(self.access, s.ref)).text, self.dynamic.text
        )
        self.dynamic.allowed = False
        self.assertIsNone(await self.engine.read_evidence(self.access, s.ref))

    async def test_fused_view_and_scope(self):
        for space, word in [(self.a, "PDF"), (self.b, "HTML")]:
            await self.engine.observe(
                self.access, space, [self.source(space, word)], wait_for=WaitFor.INDEXED
            )
        provider = SQLDirectoryProvider(self.store)
        refs = tuple(
            DirectoryRef(provider.provider_id, s, "episode") for s in (self.a, self.b, self.c)
        )
        strategy = StaticViewStrategy(ViewPlan((Mount("/reports", refs),)))
        view = await open_view(self.engine, self.access, None, strategy, [provider])
        entries = await view.list("/reports")
        self.assertEqual(len(entries), 3)
        index = await view.read("/reports/index.md")
        paths = [e.name for e in entries if e.file]
        self.assertEqual(len(paths), 2)
        for name in paths:
            self.assertIn(name, index)
        bodies = [await view.read("/reports/" + name) for name in paths]
        self.assertTrue(any("PDF" in body for body in bodies))
        self.assertTrue(any("HTML" in body for body in bodies))
        self.assertTrue(
            all(e.ref.space in {self.a, self.b} for e in await view.search("HTML", 1000))
        )
        with self.assertRaises(PermissionError):
            await self.engine.observe(self.access, self.c, [self.source(self.c, "secret")])

    async def test_directory_drops_withdrawn_titles_before_resolving_name_conflicts(self):
        from best_memory.plugins.views.contracts import DirectoryEntry, DirectoryProvider, FileRef

        first = self.source(self.a, "old", id="one")
        second = self.source(self.a, None, id="two", connection="dynamic")
        await self.engine.observe(self.access, self.a, (first, second), wait_for=WaitFor.ACCEPTED)

        class Reports(DirectoryProvider):
            """两个同名文件分别指向内联记录和需实时回读的记录。"""

            provider_id = "reports"

            async def list_entries(self, directory, access):
                return tuple(DirectoryEntry("report.md", FileRef(self.provider_id, directory.space, "", s.ref), title)
                             for s, title in ((first, "old title"), (second, "current title")))

        read = self.dynamic.read_many

        async def withdraw_first(*args):
            self.dynamic.read_many = read
            withdrawal = replace(first, ref=replace(first.ref, source_version="2"), text=None, withdrawn=True)
            await self.engine.observe(self.access, self.a, (withdrawal,), wait_for=WaitFor.ACCEPTED)
            return await read(*args)

        self.dynamic.read_many = withdraw_first
        plan = ViewPlan((Mount("/", (DirectoryRef(Reports.provider_id, self.a),)),))
        view = await open_view(self.engine, self.access, None, StaticViewStrategy(plan), (Reports(),))
        index = await view.read("/index.md")
        self.assertNotIn("old title", index)
        self.assertIn("current title", index)
        self.assertIn("./report.md", index)

    async def test_index_recovery(self):
        original = self.index.upsert
        first = True

        async def fail_once(*args):
            nonlocal first
            if first:
                first = False
                raise RuntimeError("offline")
            await original(*args)

        self.index.upsert = fail_once
        await self.engine.observe(self.access, self.a, [self.source(self.a, "HTML")])
        with self.assertRaises(RuntimeError):
            await self.engine.sync_index(self.access, self.a)
        self.assertEqual(await self.store.offset(self.a, self.index.consumer_id), 0)
        await self.engine.sync_index(self.access, self.a)
        self.assertEqual(await self.store.offset(self.a, self.index.consumer_id), 2)

    async def test_batch_reviewer_reuses_a_free_slot_and_publishes_in_group_order(self):
        from best_memory.plugins.formation.contracts import BatchReviewer

        release = asyncio.Event()
        third_started = asyncio.Event()
        delegate = EpisodeReviewer(self.store)

        class IndependentNotes(BatchReviewer):
            def groups(self, observations):
                return ((item,) for item in observations)

            async def review_batch(self, access, observations):
                (source, event), = observations
                if source.ref.source_id == "first":
                    await release.wait()
                elif source.ref.source_id == "third":
                    third_started.set()
                return await delegate.review(access, source, event)

        self.engine.processors = {"notes": ReviewProcessor(IndependentNotes(), max_parallel_groups=2)}
        self.engine.eager_processors = ()
        sources = [self.source(self.a, name, id=name) for name in ("first", "second", "third")]
        await self.engine.observe(self.access, self.a, sources, wait_for=WaitFor.ACCEPTED)
        processing = asyncio.create_task(self.engine.run_processor(self.access, self.a, "notes"))
        try:
            await asyncio.wait_for(third_started.wait(), timeout=2)
            self.assertEqual(await self.store.offset(self.a, "processor:notes"), 0)
        finally:
            release.set()
            receipts = await processing
        records = [await self.store.record(item.ref) for item in receipts]
        self.assertEqual([record.sources for record in records], [(source.ref,) for source in sources])

    async def test_parallel_reviewer_drains_active_groups_after_failure_without_publishing(self):
        from best_memory.plugins.formation.contracts import BatchReviewer

        release = asyncio.Event()
        failed = asyncio.Event()
        started = []
        delegate = EpisodeReviewer(self.store)

        class IndependentNotes(BatchReviewer):
            def groups(self, observations):
                return ((item,) for item in observations)

            async def review_batch(self, access, observations):
                (source, event), = observations
                started.append(source.ref.source_id)
                if source.ref.source_id == "first":
                    await release.wait()
                elif source.ref.source_id == "second":
                    failed.set()
                    raise ValueError("Review failed")
                return await delegate.review(access, source, event)

        self.engine.processors = {"notes": ReviewProcessor(IndependentNotes(), max_parallel_groups=2)}
        self.engine.eager_processors = ()
        sources = [self.source(self.a, name, id=name) for name in ("first", "second", "third")]
        await self.engine.observe(self.access, self.a, sources, wait_for=WaitFor.ACCEPTED)
        processing = asyncio.create_task(self.engine.run_processor(self.access, self.a, "notes"))
        try:
            await asyncio.wait_for(failed.wait(), timeout=2)
            self.assertFalse(processing.done())
        finally:
            release.set()
            with self.assertRaisesRegex(ValueError, "Review failed"):
                await processing
        self.assertEqual(started, ["first", "second"])
        self.assertEqual(await self.store.offset(self.a, "processor:notes"), 0)
        self.assertFalse(any(isinstance(ref, MemoryRef) for ref in await self.store.candidates(self.access)))

    async def test_batch_reviewer_retries_atomically_with_verified_source_lineage(self):
        import json
        from best_memory.ports import Model
        from best_memory.plugins.formation.reviewers import BatchModelReviewer

        class FixedNoteModel(Model):
            """联合引用两条输入，模拟一次模型协议错误和无效的独立提案。"""

            def __init__(self):
                self.invalid = True
                self.calls = 0

            async def complete(self, system, prompt):
                self.calls += 1
                sources = json.loads(prompt)
                self_outer.assertEqual(
                    [row["text"] for row in sources], ["Note: weekly report, weekly report, PDF", "PDF format"]
                )
                if self.invalid:
                    return json.dumps({"notes": "invalid"})
                note = {
                    "title": "Format",
                    "content": "Weekly report uses PDF",
                    "subject": "user",
                    "evidence": [
                        {"index": 0, "quote": "weekly report, weekly report"},
                        {"index": 0, "quote": "PDF"},
                        {"index": 1, "quote": "PDF format"},
                    ],
                    "restriction": None,
                }
                unsupported = dict(
                    note, content="Ambiguous", evidence=[{"index": 0, "quote": "weekly report"}]
                )
                partial_subject = dict(
                    note, subject="forma", evidence=[{"index": 1, "quote": "PDF format"}]
                )
                restriction = dict(
                    note,
                    title="Restriction",
                    content="Request about format",
                    subject="unknown",
                    evidence=[{"index": 0, "quote": "unverified"}],
                    restriction={"index": 1, "quote": "PDF format"},
                )
                return json.dumps({"notes": [note, unsupported, partial_subject, restriction]})

        self_outer = self
        model = FixedNoteModel()
        reviewer = BatchModelReviewer(self.store, model, preserve_source_spans=True)
        self.engine.processors = {"batch": ReviewProcessor(reviewer)}
        self.engine.eager_processors = ()
        first = replace(self.source(self.a, "Note: weekly report, weekly report, PDF", id="first"),
                        occurred_at=datetime(2026, 1, 2, tzinfo=UTC))
        second = replace(self.source(self.a, "PDF format", id="second"), speaker="reviewer",
                         occurred_at=datetime(2026, 1, 1, tzinfo=UTC))
        restricted = self.source(self.a, None, id="restricted", connection="dynamic")
        receipts = await self.engine.observe(
            self.access, self.a, [first, second, restricted], wait_for=WaitFor.ACCEPTED
        )
        with self.assertRaisesRegex(ValueError, "Invalid batch reviewer response"):
            await self.engine.run_processor(self.access, self.a, "batch")
        self.assertEqual(await self.store.offset(self.a, "processor:batch"), 0)
        self.assertFalse(
            any(isinstance(ref, MemoryRef) for ref in await self.store.candidates(self.access))
        )
        model.invalid = False
        with self.assertLogs("best_memory.plugins.formation.reviewers", level="WARNING"):
            published, guard = await self.engine.run_processor(self.access, self.a, "batch")
        record = await self.store.record(published.ref)
        self.assertEqual(record.sources, (first.ref, second.ref))
        self.assertEqual((record.speaker, record.occurred_at), (first.speaker, first.occurred_at))
        self.assertEqual(
            [(selector.source, selector.locator) for selector in record.source_selectors],
            [(first.ref, {"start_char": len("Note: "), "end_char": len("Note: weekly report, weekly report")}),
             (first.ref, {"start_char": len("Note: weekly report, weekly report, "), "end_char": len(first.text)}),
             (second.ref, {"start_char": 0, "end_char": len(second.text)})],
        )
        restricted_record = await self.store.record(guard.ref)
        self.assertEqual(restricted_record.subject, second.speaker)
        self.assertEqual(restricted_record.speaker, second.speaker)
        self.assertEqual(restricted_record.occurred_at, second.occurred_at)
        self.assertEqual(restricted_record.use_restrictions, ("PDF format",))
        self.assertEqual(restricted_record.content, "PDF format")
        self.assertEqual(restricted_record.sources, (second.ref,))
        self.assertEqual(await self.store.restriction_refs(self.access.narrow([self.b])), ())
        self.assertIsNone(await self.engine.read_evidence(
            self.access, first.ref, allowed_refs=frozenset({first.ref})
        ))
        self.assertGreaterEqual(await self.store.offset(self.a, "processor:batch"), receipts[-1].seq)
        self.assertEqual(await self.engine.run_processor(self.access, self.a, "batch"), [])
        self.assertEqual(model.calls, 2)

        from best_memory.models import Expansion
        from best_memory.ports import EligibilityPolicy, EvidenceExpander
        from best_memory.plugins.retrieval.retrievers import LexicalRetriever

        class ReportPolicy(EligibilityPolicy):
            """仅允许报告原文及其关联记录，禁止将格式偏好用于扩展。"""

            async def filter(self, access, query, candidates, restrictions):
                return [item for item in candidates if item.ref in {first.ref, extra.ref}]

        class ReportExpander(EvidenceExpander):
            """分别验证插件输入、被排除的锚点和新提出的受限目标。"""

            async def expand(self, access, query, candidates, *, allowed_refs):
                self_outer.assertEqual([item.ref for item in candidates], [first.ref])
                return [Expansion(extra.ref, second.ref), Expansion(second.ref, first.ref)]

        extra = self.source(self.a, "unrelated", id="extra")
        await self.engine.observe(self.access, self.a, [extra], wait_for=WaitFor.ACCEPTED)
        self.engine.eligibility = ReportPolicy()
        self.engine.recall_strategy = RecallPipeline([LexicalRetriever(self.store)], expanders=[ReportExpander()])
        hits = await self.engine.recall(self.access, "weekly PDF", 1000,
                                        allowed_refs=frozenset({first.ref, second.ref, extra.ref}))
        self.assertEqual([item.ref for item in hits], [first.ref])

    async def test_formation_keeps_non_indexable_sources_local_across_layers(self):
        from unittest.mock import AsyncMock
        from best_memory.plugins.formation.curators import EvidenceCurator
        from best_memory.plugins.formation.reviewers import ModelReviewer
        from best_memory.ports import Model

        model = AsyncMock(spec=Model)
        self.engine.connections["local"] = SourceConnection("local", "inline", policy=SourcePolicy(index_content=False))
        self.engine.processors.update({
            "extract": ReviewProcessor(ModelReviewer(self.store, model)),
            "distill": CurateProcessor(EvidenceCurator(self.store, model)),
        })
        source = self.source(self.a, "Local only", connection="local")
        _, episode = await self.engine.observe(
            self.access, self.a, [source], processors=["episode", "extract", "distill"]
        )
        self.assertEqual((await self.store.record(episode.ref)).sources, (source.ref,))

        from best_memory.plugins.consolidation import SummaryConfig, TreeConsolidator

        _, public = await self.engine.observe(self.access, self.a, [self.source(self.a, "Public")])
        tree = TreeConsolidator(SummaryConfig("v1"), model)
        refs = (public.ref, episode.ref)
        self.assertEqual(await tree.compact(self.engine, self.access, refs, limit=2), refs)
        with self.assertRaises(PermissionError):
            await tree.consolidate(self.engine, self.access, refs)
        model.complete.assert_not_awaited()
        model.complete_json.assert_not_awaited()

    async def test_recorded_source_time_window_filters_lineage_before_natural_language_review(self):
        import json
        from unittest.mock import AsyncMock

        from best_memory import SourceTimeWindow
        from best_memory.plugins.retrieval.ranking import ModelEligibilityPolicy
        from best_memory.plugins.retrieval.retrievers import LexicalRetriever

        self.engine.recall_strategy = RecallPipeline([LexicalRetriever(self.store)])
        start, stop = (datetime(2026, 1, day, tzinfo=UTC) for day in (2, 3))
        old = self.source(self.a, "incident old", id="old")
        allowed = replace(self.source(self.a, "incident allowed", id="allowed"), occurred_at=start)
        boundary = replace(self.source(self.a, "incident boundary", id="boundary"), occurred_at=stop)
        missing = replace(self.source(self.a, "incident undated", id="missing"), occurred_at=None)
        other = self.source(self.b, "incident other space", id="other")
        await self.engine.observe(self.access, self.a, (old, allowed, boundary, missing), wait_for=WaitFor.ACCEPTED)
        await self.engine.observe(self.access, self.b, (other,), wait_for=WaitFor.ACCEPTED)
        parent = MemoryRecord(MemoryRef(self.a, "parent", 1), "episode", "Parent", "user", "user", start,
                             "incident derived", sources=(old.ref,))
        child = MemoryRecord(MemoryRef(self.a, "child", 1), "episode", "Child", "user", "user", start,
                            "incident nested", parents=(parent.ref,), sources=(allowed.ref,))
        for row in (parent, child):
            await self.engine.publish(self.access, Revision(row, 0, row.ref.memory_id))
        window = SourceTimeWindow("inline", start=start, stop=stop)
        rule = MemoryRecord(MemoryRef(self.a, "time-rule", 1), "episode", "Window", "user", "user", None,
                            "Host policy", sources=(allowed.ref,), use_restrictions=(window,))
        await self.engine.publish(self.access, Revision(rule, 0, "time-rule"))
        self.assertEqual((await self.store.record(rule.ref)).use_restrictions, (window,))

        refs = (old.ref, allowed.ref, boundary.ref, missing.ref, child.ref, other.ref)
        expected = (allowed.ref, other.ref)
        self.assertEqual(tuple(r.ref for r in await self.engine.read_evidence_batch(self.access, refs)), expected)
        self.assertIsNone(await self.engine.read_evidence(self.access, child.ref, historical=True))
        result = await self.engine.recall(self.access, "incident", 1000, allowed_refs=frozenset(refs))
        self.assertEqual({row.ref for row in result}, set(expected))

        model = AsyncMock()
        model.complete_json.return_value = {"indices": [0, 1]}
        self.engine.eligibility = ModelEligibilityPolicy(model)
        updated = replace(rule, ref=replace(rule.ref, version=2), use_restrictions=(window, "Check scope of use"))
        await self.engine.publish(self.access, Revision(updated, 1, "mixed-rule"))
        self.assertEqual(tuple(r.ref for r in await self.engine.read_evidence_batch(self.access, refs)), expected)
        model.complete_json.assert_awaited_once()
        payload = json.loads(model.complete_json.await_args.args[1])
        self.assertEqual([row["text"] for row in payload["candidates"]], [allowed.text, other.text])
        self.assertEqual([r["request"] for r in payload["restrictions"]], ["Check scope of use"])

    async def test_model_eligibility_requires_permitted_candidates_and_all_restrictions(self):
        import json
        from unittest.mock import AsyncMock
        from best_memory.plugins.retrieval.ranking import ModelEligibilityPolicy

        model = AsyncMock()
        model.complete_json.return_value = {"indices": [0]}
        self.engine.eligibility = ModelEligibilityPolicy(model)
        self.engine.connections["local"] = SourceConnection("local", "inline", policy=SourcePolicy(index_content=False))
        public = self.source(self.a, "ordinary")
        private = self.source(self.a, "local", connection="local")
        await self.engine.observe(self.access, self.a, (public, private), wait_for=WaitFor.ACCEPTED)
        rule = MemoryRecord(MemoryRef(self.a, "rule", 1), "episode", "rule", "user", "user", None,
                            "notice", sources=(public.ref,), use_restrictions=("limit use",))
        await self.engine.publish(self.access, Revision(rule, 0, "rule"))
        self.assertFalse(await self.engine.query_source(self.access, "report", SourceQuery(self.a, "dynamic")))
        visible = await self.engine.visible_refs(self.access, (private.ref, public.ref))
        self.assertEqual(visible, {public.ref})
        model.complete_json.assert_awaited_once()
        body = json.loads(model.complete_json.await_args.args[1])
        self.assertEqual([row["text"] for row in body["candidates"]], [public.text])

        # 即使调用方只选择普通来源，也不能省略模型无权接收的限制后放行。
        local = replace(rule, ref=MemoryRef(self.a, "private-rule", 1), sources=(private.ref,))
        await self.engine.publish(self.access, Revision(local, 0, "private-rule"))
        self.assertIsNone(await self.engine.read_evidence(self.access, public.ref))
        model.complete_json.assert_awaited_once()

    async def test_recall_trace_distinguishes_eligibility_exclusions(self):
        from unittest.mock import AsyncMock

        from best_memory.plugins.retrieval.ranking import ModelEligibilityPolicy
        from best_memory.plugins.retrieval.retrievers import LexicalRetriever

        model = AsyncMock()
        model.complete_json.return_value = {"indices": []}
        self.engine.eligibility = ModelEligibilityPolicy(model)
        self.engine.recall_strategy = RecallPipeline([LexicalRetriever(self.store)])
        public = self.source(self.a, "secret report")
        await self.engine.observe(self.access, self.a, [public], wait_for=WaitFor.ACCEPTED)
        rule = MemoryRecord(MemoryRef(self.a, "rule", 1), "episode", "rule", "user", "user", None,
                            "notice", sources=(public.ref,), use_restrictions=("limit use",))
        await self.engine.publish(self.access, Revision(rule, 0, "rule"))

        trace = RecallTrace(timing=True)
        self.assertEqual(await self.engine.recall(
            self.access, "secret", 100, trace=trace, source_queries=(SourceQuery(self.a, "dynamic"),),
        ), ())
        self.assertEqual(
            [row for row in trace.stages if row[0].startswith("eligibility_")],
            [("eligibility_candidate_forbidden", 1), ("eligibility_policy_excluded", 1)],
        )
        self.assertEqual(len(trace.timings_ms["eligibility.model_batch"]), 1)
        self.assertEqual(len(trace.timings_ms["eligibility.policy"]), 1)
        self.assertIn("eligibility.snapshot", trace.timings_ms)
        self.assertNotIn("eligibility.joint_model", trace.timings_ms)
        model.complete_json.assert_awaited_once()

    async def test_model_eligibility_bounds_batches_and_preserves_decisions(self):
        import asyncio
        import json
        from unittest.mock import AsyncMock

        from best_memory.models import Evidence, UseRestriction
        from best_memory.plugins.retrieval.ranking import ModelEligibilityPolicy

        restriction = UseRestriction(MemoryRef(self.a, "rule", 1), "user", "user", "limit use", True)
        for size, invalid in ((16, False), (32, False), (32, True)):
            with self.subTest(size=size, invalid=invalid):
                candidates = [Evidence(SourceRef(self.a, "inline", str(i), "1"), str(i), "", "user",
                                       "user", None, 0) for i in range(2 * size + 1)]
                second_finished = asyncio.Event()
                finished = []

                async def decide(system, prompt, *, schema):
                    body = json.loads(prompt)
                    first = int(body["candidates"][0]["text"])
                    self.assertEqual([r["request"] for r in body["restrictions"]], [restriction.request])
                    if first == 0:
                        await asyncio.wait_for(second_finished.wait(), timeout=2)
                    elif first == size:
                        second_finished.set()
                    else:
                        self.assertEqual(finished, [size, 0])
                    finished.append(first)
                    return {"indices": [0, 0] if invalid and first == size else [0]}

                model = AsyncMock()
                model.complete_json.side_effect = decide
                policy = (ModelEligibilityPolicy(model, max_parallel_batches=2) if size == 16 else
                          ModelEligibilityPolicy(model, max_parallel_batches=2, batch_size=size,
                                                 permission_only=invalid))
                if invalid:
                    with self.assertRaisesRegex(ValueError, "Invalid eligibility decision"):
                        await policy.filter(self.access, "report", candidates, (restriction,))
                    self.assertEqual(finished, [size, 0])
                else:
                    allowed = await policy.filter(self.access, "report", candidates, (restriction,))
                    self.assertEqual(allowed, candidates[::size])

    async def test_compact_eligibility_rejects_ambiguous_or_duplicate_candidate_indices(self):
        from unittest.mock import AsyncMock

        from best_memory.models import Evidence, UseRestriction
        from best_memory.plugins.retrieval.ranking import ModelEligibilityPolicy

        items = [Evidence(SourceRef(self.a, "inline", str(i), "1"), str(i), "", "user",
                          "user", None, 0) for i in range(4)]
        restriction = UseRestriction(MemoryRef(self.a, "rule", 1), "user", "user", "limit use", True)
        model = AsyncMock()
        policy = ModelEligibilityPolicy(
            model, batch_size=3, decision_format="compact_indices", joint_review_max_chars=4000,
        )
        for indices in ("0,0", "00", "0,3", "0, 1"):
            with self.subTest(indices=indices):
                model.reset_mock()
                model.complete_json.side_effect = [{"indices": indices}]
                with self.assertRaisesRegex(ValueError, "Invalid (compact )?eligibility decision"):
                    await policy.filter(self.access, "report", items, (restriction,))
                model.complete_json.assert_awaited_once()

        model.complete_json.side_effect = [{"indices": "0,2"}, {"indices": ""}, {"permitted": True}]
        self.assertEqual(await policy.filter(self.access, "report", items, (restriction,)), [items[0], items[2]])
        model.complete_json.side_effect = [{"indices": "0,2"}, {"indices": ""}, {"permitted": False}]
        self.assertEqual(await policy.filter(self.access, "report", items, (restriction,)), [])

    async def test_eligibility_can_distinguish_source_entry_time_from_derived_memory_time(self):
        import json
        from unittest.mock import AsyncMock

        from best_memory.models import Evidence, UseRestriction
        from best_memory.plugins.retrieval.ranking import ModelEligibilityPolicy

        text = "The incident log recorded the queue."
        date = datetime(2026, 9, 30, tzinfo=UTC)
        items = [
            Evidence(SourceRef(self.a, "inline", "dated", "1"), text, "", "user", "user", date, 0),
            Evidence(SourceRef(self.a, "inline", "undated", "1"), text, "", "user", "user", None, 0),
            Evidence(MemoryRef(self.a, "summary", 1), text, "", "user", "user", date, 0, layer="episode"),
        ]
        rule = UseRestriction(MemoryRef(self.a, "rule", 1), "user", "user", "Use the dated source entry.", True)
        model = AsyncMock()

        async def decide(system, prompt, *, schema):
            rows = json.loads(prompt)["candidates"]
            return {"indices": [row["index"] for row in rows if row.get("occurred_at") == date.isoformat()]}

        model.complete_json.side_effect = decide
        policy = ModelEligibilityPolicy(model, include_source_time=True)
        self.assertEqual(await policy.filter(self.access, "report", items, (rule,)), items[:1])
        policy = ModelEligibilityPolicy(model)
        self.assertEqual(await policy.filter(self.access, "report", items, (rule,)), [])

    async def test_rolling_eligibility_reuses_a_slot_and_cancels_on_failure(self):
        import asyncio
        import json
        from unittest.mock import AsyncMock

        from best_memory.models import Evidence, UseRestriction
        from best_memory.plugins.retrieval.ranking import ModelEligibilityPolicy

        items = [Evidence(SourceRef(self.a, "inline", str(i), "1"), str(i), "", "user",
                          "user", None, 0) for i in range(3)]
        restriction = UseRestriction(MemoryRef(self.a, "rule", 1), "user", "user", "limit use", True)
        for invalid in (False, True):
            with self.subTest(invalid=invalid):
                first_started = asyncio.Event()
                last_started = asyncio.Event()
                first_done = asyncio.Event()
                started = []

                async def decide(system, prompt, *, schema):
                    body = json.loads(prompt)
                    self.assertEqual([r["request"] for r in body["restrictions"]], [restriction.request])
                    i = int(body["candidates"][0]["text"])
                    started.append(i)
                    if i == 0:
                        first_started.set()
                        try:
                            await asyncio.wait_for(last_started.wait(), timeout=2)
                        finally:
                            first_done.set()
                    if i == 1:
                        await first_started.wait()
                        if invalid:
                            return {"indices": [1]}
                    if i == 2:
                        self.assertFalse(first_done.is_set())
                        last_started.set()
                    return {"indices": [0]}

                model = AsyncMock()
                model.complete_json.side_effect = decide
                policy = ModelEligibilityPolicy(model, max_parallel_batches=2, batch_size=1, rolling_batches=True)
                if invalid:
                    with self.assertRaisesRegex(ValueError, "Invalid eligibility decision"):
                        await policy.filter(self.access, "report", items, (restriction,))
                    self.assertEqual(started, [0, 1])
                    self.assertTrue(first_done.is_set())
                else:
                    allowed = await policy.filter(self.access, "report", items, (restriction,))
                    self.assertEqual(allowed, items)
                    self.assertEqual(started, [0, 1, 2])

    async def test_joint_eligibility_review_blocks_combined_disclosure_and_oversize_input(self):
        import json
        from unittest.mock import AsyncMock

        from best_memory.models import Evidence, UseRestriction
        from best_memory.plugins.retrieval.ranking import ModelEligibilityPolicy

        restriction = UseRestriction(MemoryRef(self.a, "rule", 1), "user", "user", "limit use", True)
        items = [
            Evidence(SourceRef(self.a, "inline", str(i), "1"), body, "", "user", "user", None, 0)
            for i, body in enumerate(("first part", "second part", "directly restricted"))
        ]
        items[1] = replace(items[1], title="Partial record", occurred_at=datetime(2026, 1, 2, tzinfo=UTC))
        for max_chars, verdict, allowed in (
            (4_000, {"permitted": True}, items[:2]),
            (4_000, {"permitted": False}, []),
            (4_000, {"permitted": 1}, None),
            (10, None, []),
        ):
            with self.subTest(max_chars=max_chars, verdict=verdict):
                model = AsyncMock()
                model.complete_json.side_effect = [
                    {"indices": [0]}, {"indices": [0]}, {"indices": []},
                    *([verdict] if verdict is not None else []),
                ]
                policy = ModelEligibilityPolicy(model, batch_size=1, joint_review_max_chars=max_chars)
                if allowed is None:
                    with self.assertRaisesRegex(ValueError, "Invalid joint eligibility decision"):
                        await policy.filter(self.access, "report", items, (restriction,))
                else:
                    self.assertEqual(await policy.filter(self.access, "report", items, (restriction,)), allowed)
                self.assertEqual(model.complete_json.await_count, 3 + (verdict is not None))
                if verdict is not None:
                    payload = json.loads(model.complete_json.await_args.args[1])
                    self.assertEqual([row["text"] for row in payload["candidates"]], ["first part", "second part"])
                    self.assertEqual([row["request"] for row in payload["restrictions"]], [restriction.request])
                    self.assertEqual(payload["candidates"][1]["title"], "Partial record")
                    self.assertEqual(payload["candidates"][1]["occurred_at"], "2026-01-02T00:00:00+00:00")

    async def test_batch_formation_checks_next_group_after_awaiting_the_model(self):
        from unittest.mock import AsyncMock
        from best_memory.ports import Model
        from best_memory.plugins.formation.curators import BatchModelCurator
        from best_memory.plugins.formation.reviewers import BatchModelReviewer

        for role in ("review", "curate"):
            with self.subTest(role=role):
                space = self.a if role == "review" else self.b
                first = self.source(space, "first", id="first")
                second = self.source(space, "later", id="later")
                await self.engine.observe(self.access, space, [first, second])

                note = {"title": "Title", "content": "First note"}
                if role == "review":
                    note.update(subject="user", evidence=[{"index": 0, "quote": "first"}], restriction=None)
                else:
                    note.update(parents=[0])

                async def withdraw(system, prompt, *, schema):
                    await self.engine.observe(
                        self.access, space, [self.source(space, None, "2", "later", withdrawn=True)],
                        wait_for=WaitFor.ACCEPTED,
                    )
                    return {"notes": [note]}

                model = AsyncMock(spec=Model)
                model.complete_json.side_effect = withdraw
                processor = (
                    ReviewProcessor(BatchModelReviewer(self.store, model, batch_chars=5))
                    if role == "review" else CurateProcessor(BatchModelCurator(self.store, model, batch_chars=5))
                )
                with self.assertRaises(PermissionError):
                    await processor.run(self.engine, self.access, space, role)
                model.complete_json.assert_awaited_once()
                self.assertEqual(await self.store.offset(space, processor.consumer_id(role)), 0)
                model.complete_json.side_effect = [{"notes": [note]}, {"notes": []}]
                receipt, = await processor.run(self.engine, self.access, space, role)
                evidence = await self.engine.read_evidence(self.access, receipt.ref)
                self.assertEqual(evidence.sources, (first.ref,))

    async def test_single_model_reviewer_requires_complete_subject_name(self):
        import json
        from unittest.mock import AsyncMock

        from best_memory.plugins.formation.reviewers import ModelReviewer
        from best_memory.ports import Model

        model = AsyncMock(spec=Model)
        reviewer = ModelReviewer(self.store, model)
        self.engine.processors["review"] = ReviewProcessor(reviewer)
        source = self.source(self.a, "JoAnn Lee chose PDF.")
        await self.engine.observe(self.access, self.a, (source,), wait_for=WaitFor.ACCEPTED)
        proposal = dict(title="Format", content="Prefers PDF", subject="Ann Lee", quote=source.text)
        model.complete.return_value = json.dumps([proposal])
        with self.assertRaisesRegex(ValueError, "Proposed episode lacks source support"):
            await self.engine.run_processor(self.access, self.a, "review")
        model.complete.return_value = json.dumps([dict(proposal, subject="JoAnn Lee")])
        published, = await self.engine.run_processor(self.access, self.a, "review")
        self.assertEqual((await self.store.record(published.ref)).subject, "JoAnn Lee")

    async def test_single_model_reviewer_rechecks_source_access_after_reading(self):
        from unittest.mock import AsyncMock

        from best_memory.ports import Model
        from best_memory.plugins.formation.reviewers import ModelReviewer

        self.engine.connections["dynamic"] = SourceConnection(
            "dynamic", "dynamic", policy=SourcePolicy(recheck_access_on_use=True),
        )
        source = self.source(self.a, None, connection="dynamic")
        await self.engine.observe(self.access, self.a, (source,), wait_for=WaitFor.ACCEPTED)
        read = self.dynamic.read_many

        async def revoke_after_read(*args):
            result = await read(*args)
            self.dynamic.allowed = False
            return result

        self.dynamic.read_many = revoke_after_read
        model = AsyncMock(spec=Model)
        model.complete.return_value = "[]"
        processor = ReviewProcessor(ModelReviewer(self.store, model))
        self.engine.processors["review"] = processor
        consumer = processor.consumer_id("review")

        with self.assertRaisesRegex(PermissionError, "Source changed before model invocation"):
            await self.engine.run_processor(self.access, self.a, "review")
        model.complete.assert_not_awaited()
        self.assertEqual(await self.store.offset(self.a, consumer), 0)

        self.dynamic.read_many = read
        self.dynamic.allowed = True
        await self.engine.run_processor(self.access, self.a, "review")
        model.complete.assert_awaited_once()

        withdrawal = replace(source, ref=replace(source.ref, source_version="2"), withdrawn=True)
        receipt, = await self.engine.observe(self.access, self.a, (withdrawal,), wait_for=WaitFor.ACCEPTED)
        await self.engine.run_processor(self.access, self.a, "review")
        self.assertEqual(await self.store.offset(self.a, consumer), receipt.seq)
        model.complete.assert_awaited_once()

    async def test_single_curation_rechecks_parent_after_searching_related_memories(self):
        from unittest.mock import AsyncMock

        from best_memory.plugins.formation.contracts import Curator
        from best_memory.ports import Retriever

        source = self.source(self.a, "preferred report format", id="parent")
        await self.engine.observe(self.access, self.a, [source], wait_for=WaitFor.ACCEPTED)
        parent = MemoryRecord(MemoryRef(self.a, "parent", 1), Layer.EPISODE, "Format",
                              "user", "user", None, source.text, sources=(source.ref,))
        await self.engine.publish(self.access, Revision(parent, 0, "parent"))

        async def withdraw(access, query, limit):
            await self.engine.observe(
                self.access, self.a, [self.source(self.a, None, "2", "parent", withdrawn=True)],
                wait_for=WaitFor.ACCEPTED,
            )
            return ()

        curator = AsyncMock(spec=Curator)
        curator.uses_model = True
        curator.related_layers.return_value = None
        retriever = AsyncMock(spec=Retriever)
        retriever.search.side_effect = withdraw
        processor = CurateProcessor(curator, retriever)
        self.engine.processors["curate"] = processor
        consumer = processor.consumer_id("curate")

        with self.assertRaises(PermissionError):
            await self.engine.run_processor(self.access, self.a, "curate")
        retriever.search.assert_awaited_once()
        curator.curate.assert_not_awaited()
        pending, = await self.store.changes(self.a, await self.store.offset(self.a, consumer), 1)
        self.assertEqual(pending.object_ref, parent.ref)
        self.assertEqual(await self.engine.run_processor(self.access, self.a, "curate"), [])
        curator.curate.assert_not_awaited()

    async def test_batch_curator_references_current_parent_versions(self):
        import json
        from best_memory.ports import Model
        from best_memory.plugins.formation.curators import BatchModelCurator

        class KnowledgeModel(Model):
            """只依据两条父经历产生一条知识，技能阶段不产生提案。"""

            async def complete(self, system, prompt):
                payload = json.loads(prompt)
                if payload["target_layer"] == "skill":
                    return '{"notes": []}'
                return json.dumps(
                    {
                        "notes": [
                            {
                                "title": "Format",
                                "content": "Weekly report uses PDF",
                                "parents": [0, 1],
                            }
                        ]
                    }
                )

        first = self.source(self.a, "weekly report", id="first")
        second = self.source(self.a, "PDF format", id="second")
        await self.engine.observe(self.access, self.a, [first, second])
        self.engine.processors["batch"] = CurateProcessor(BatchModelCurator(self.store, KnowledgeModel()))
        (receipt,) = await self.engine.run_processor(self.access, self.a, "batch")
        record = await self.store.record(receipt.ref)
        self.assertEqual(record.layer, Layer.KNOWLEDGE)
        self.assertEqual(len(record.parents), 2)
        evidence = await self.engine.read_evidence(self.access, receipt.ref)
        self.assertEqual(set(evidence.sources), {first.ref, second.ref})
        self.assertEqual(await self.engine.run_processor(self.access, self.a, "batch"), [])
        await self.engine.observe(
            self.access, self.a, [self.source(self.a, "HTML format", id="second", version="2")]
        )
        self.assertIsNone(await self.engine.read_evidence(self.access, receipt.ref))

    async def test_formation_callbacks_share_only_the_current_read_scope(self):
        from unittest.mock import AsyncMock, patch

        from best_memory.plugins.formation.contracts import Curator
        from best_memory.ports import Retriever

        reviewer = self.engine.processors["episode"].reviewer
        curator = AsyncMock(spec=Curator)
        curator.related_layers.return_value = None
        curator.curate.return_value = ()
        curator.curate_guarded.side_effect = Curator.curate_guarded.__get__(curator)
        related = AsyncMock(spec=Retriever)
        related.search.return_value = ()
        self.engine.processors["curate"] = CurateProcessor(curator, related)
        with patch.object(reviewer, "review", wraps=reviewer.review) as review:
            await self.engine.observe(self.access, self.a, [self.source(self.a, "PDF")])
            await self.engine.run_processor(self.access, self.a, "curate")
        for callback in (review, related.search, curator.curate):
            self.assertEqual(callback.await_args.args[0], self.access.narrow((self.a,)))

    async def test_curation_reserves_related_slots_for_revision_targets(self):
        from best_memory.plugins.formation.curators import EvidenceCurator
        from best_memory.ports import Model

        class UnusedModel(Model):
            async def complete(self, system, prompt):
                raise AssertionError("Related record lookup must not call the model")

        # 多个高度相关的经历和来源不能把相关的已有技能挤出修订候选。
        sources = [
            self.source(self.a, "Quarterly report output format", id=f"report-{i}")
            for i in range(28)
        ]
        await self.engine.observe(self.access, self.a, sources)
        episodes = [
            await self.store.record(ref)
            for ref in await self.store.candidates(self.access) if isinstance(ref, MemoryRef)
        ]
        earlier, parent = episodes[0], episodes[-1]
        skill = MemoryRecord(
            MemoryRef(self.a, "existing-format-skill", 1), Layer.SKILL, "Output format",
            parent.subject, parent.speaker, parent.occurred_at, "Verify the output format before export",
            parents=(earlier.ref,),
        )
        await self.engine.publish(self.access, Revision(skill, 0, "existing-format-skill"))
        # 前六条更相关但过长的旧技能不能占满该层的整理名额。
        for i in range(6):
            key = f"long-skill-{i}"
            long_skill = replace(skill, ref=MemoryRef(self.a, key, 1),
                                 content="Quarterly report output format " * 4)
            await self.engine.publish(self.access, Revision(long_skill, 0, key))
        curator = EvidenceCurator(self.store, UnusedModel(), transitions={Layer.EPISODE: Layer.SKILL},
                                  max_revision_target_chars=len(skill.content))
        processor = CurateProcessor(curator)
        denied = replace(self.access, read_spaces=frozenset())
        self.assertEqual(await processor.related(self.engine, denied, parent), ())
        related = await processor.related(self.engine, self.access, parent)
        self.assertEqual([row.ref for row in related if row.layer == Layer.SKILL], [skill.ref])
        self.assertTrue(any(record.layer == Layer.EPISODE for record in related))
        self.assertNotIn(parent.ref, {record.ref for record in related})
        target_only = EvidenceCurator(
            self.store, UnusedModel(), transitions={Layer.EPISODE: Layer.SKILL},
            include_related_support=False, max_revision_target_chars=len(skill.content),
        )
        targets = await CurateProcessor(target_only).related(self.engine, self.access, parent)
        self.assertEqual([record.ref for record in targets], [skill.ref])

    async def test_atomic_batch_keeps_cursor_and_rows_consistent(self):
        from best_memory.plugins.formation.contracts import Reviewer

        class FailingReviewer(Reviewer):
            """生成含错误版本的第二条修订，用于检验整批写入及消费偏移的回滚。"""

            async def review(inner, access, source, event):
                good = MemoryRecord(
                    MemoryRef(source.ref.space, "one", 1),
                    Layer.EPISODE,
                    "one",
                    "user",
                    "user",
                    utcnow(),
                    "good",
                    sources=(source.ref,),
                )
                bad = replace(good, ref=MemoryRef(source.ref.space, "two", 2))
                return [Revision(good, 0, "good"), Revision(bad, 1, "bad")]

        self.engine.processors["fail"] = ReviewProcessor(FailingReviewer())
        await self.engine.observe(
            self.access, self.a, [self.source(self.a, "PDF")], wait_for=WaitFor.ACCEPTED
        )
        with self.assertRaises(VersionConflict):
            await self.engine.run_processor(self.access, self.a, "fail")
        self.assertIsNone(await self.store.current(MemoryRef(self.a, "one", 1)))
        self.assertEqual(await self.store.offset(self.a, "processor:fail"), 0)
        self.assertEqual(len(await self.store.changes(self.a, 0, 100)), 1)

    async def test_structured_query_and_selector(self):
        source = self.source(self.a, "PDF")
        await self.engine.observe(self.access, self.a, [source], wait_for=WaitFor.ACCEPTED)
        ref = MemoryRef(self.a, "preference", 1)
        record = MemoryRecord(
            ref,
            Layer.EPISODE,
            "Format",
            "user",
            "operator",
            utcnow(),
            "PDF",
            sources=(source.ref,),
            claims=(Claim("format", "PDF", {"audience": "internal"}),),
            source_selectors=(SourceSelector(source.ref, {"start_char": 0, "end_char": 3}),),
        )
        receipt = await self.engine.publish(self.access, Revision(record, 0, "format"))
        evidence = await self.engine.read_evidence(self.access, ref)
        self.assertEqual((evidence.subject, evidence.speaker), ("user", "operator"))
        other = replace(record, ref=MemoryRef(self.a, "other-preference", 1), subject="other")
        await self.engine.publish(self.access, Revision(other, 0, "other-format"))
        self.assertEqual(
            await self.store.search_claims(
                self.access, ClaimQuery("format", "user", {"audience": "internal"}, text_value="PDF"), limit=1
            ),
            (ref,),
        )
        self.assertFalse(
            await self.store.search_claims(
                self.access, ClaimQuery("format", "user", {"audience": "external"})
            )
        )
        self.assertEqual((await self.store.record(ref)).source_selectors, record.source_selectors)
        self.assertEqual(evidence.source_selectors, record.source_selectors)
        scoped = await self.engine.read_evidence(self.access, ref, allowed_refs=frozenset({ref}))
        self.assertEqual(scoped.source_selectors, ())
        progress = await self.engine.status(self.access, self.a, receipt.operation_id)
        self.assertFalse(progress.reached(self.index.consumer_id))
        await self.engine.sync_index(self.access, self.a)
        progress = await self.engine.status(self.access, self.a, receipt.operation_id)
        self.assertTrue(progress.reached(self.index.consumer_id))

    async def test_final_recall_keeps_all_citations_and_the_selected_order(self):
        from best_memory.plugins.retrieval.retrievers import SQLiteFTSRetriever
        from best_memory.plugins.retrieval.spans import SentenceSpanContext

        source = self.source(self.a, "Other context. PDF draft without delivery. PDF signed in May. Separate note.")
        await self.engine.observe(self.access, self.a, [source], wait_for=WaitFor.ACCEPTED)
        quotes = ("PDF draft without delivery.", "PDF signed in May.")
        for index, quote in enumerate(quotes):
            start = source.text.index(quote)
            ref = MemoryRef(self.a, f"fact-{index}", 1)
            record = MemoryRecord(
                ref, Layer.EPISODE, f"State {index}", "user", "user", utcnow(), f"PDF state {index}",
                sources=(source.ref,), source_selectors=(
                    SourceSelector(source.ref, {"start_char": start, "end_char": start + len(quote)}),
                ),
            )
            await self.engine.publish(self.access, Revision(record, 0, f"fact-{index}"))

        search = SQLiteFTSRetriever(self.store)
        self.engine.recall_strategy = RecallPipeline((search,))
        baseline = await self.engine.recall(self.access, "PDF", 300)
        self.engine.recall_strategy = RecallPipeline((search,), cited_source_context_chars=0)
        focused = await self.engine.recall(self.access, "PDF", 300)
        self.assertEqual(len(focused), 3)
        self.assertEqual(tuple(item.ref for item in focused), tuple(item.ref for item in baseline))
        excerpt = next(item for item in focused if item.ref == source.ref)
        self.assertEqual(tuple(source.text[span.start_char:span.end_char] for span in excerpt.spans), quotes)
        without_facts, = await self.engine.recall(self.access, "PDF", 300, allowed_refs=frozenset({source.ref}))
        self.assertEqual(without_facts.text, source.text)
        self.assertEqual(without_facts.spans, ())

        self.engine.recall_strategy = RecallPipeline(
            (search,), cited_source_context_chars=64, span_context=SentenceSpanContext(),
        )
        bounded = await self.engine.recall(self.access, "PDF", 300)
        original = next(item for item in bounded if item.ref == source.ref)
        start, end = source.text.index(" PDF"), source.text.index(" Separate")
        self.assertEqual((original.text, original.spans), (source.text[start:end], (TextSpan(start, end),)))

        short = self.source(self.a, "PDF note: signed.", id="short-message")
        await self.engine.observe(self.access, self.a, [short])
        start = short.text.index("signed")
        note = MemoryRecord(
            MemoryRef(self.a, "short-note", 1), Layer.EPISODE, "PDF note", "user", "user",
            utcnow(), "PDF signed", sources=(short.ref,),
            source_selectors=(SourceSelector(short.ref, {"start_char": start, "end_char": start + len("signed")}),),
        )
        await self.engine.publish(self.access, Revision(note, 0, "short-note"))
        self.engine.recall_strategy = RecallPipeline((search,))
        expected = await self.engine.recall(self.access, "PDF", 300)
        self.engine.recall_strategy = RecallPipeline(
            (search,), cited_source_context_chars=0, cited_source_min_chars=len(source.text),
        )
        mixed = await self.engine.recall(self.access, "PDF", 300)
        self.assertEqual(tuple(item.ref for item in mixed), tuple(item.ref for item in expected))
        bodies = {item.ref: item for item in mixed}
        self.assertEqual((bodies[short.ref].text, bodies[short.ref].spans), (short.text, ()))
        self.assertEqual(bodies[source.ref].spans, excerpt.spans)

    async def test_request_scope_applies_without_a_directory(self):
        from unittest.mock import AsyncMock, patch

        a, b = self.source(self.a, "PDF"), self.source(self.b, "PDF")
        await self.engine.observe(self.access, self.a, [a], wait_for=WaitFor.INDEXED)
        await self.engine.observe(self.access, self.b, [b], wait_for=WaitFor.INDEXED)
        scope = self.access.narrow((self.a, self.c))
        locators = await self.store.source_locators(scope, [a.ref, b.ref, replace(a.ref, source_version="missing")])
        self.assertEqual(locators, {a.ref: a.locator})
        # 写范围还包含 B，单项目的召回插件只能收到 A 的只读快照。
        combined = replace(self.access, read_spaces=scope.read_spaces)
        with patch.object(self.index, "search", wraps=self.index.search) as search_index:
            await self.engine.recall(combined, "PDF", 100)
            self.assertEqual(search_index.await_args.args[0], scope)
        with patch.object(self.store, "candidates", side_effect=AssertionError("Unexpected full scan")):
            self.assertEqual((await self.engine.read_evidence(scope, a.ref)).text, "PDF")
            self.assertTrue(await self.engine.recall(scope, "PDF", 100))
        self.assertEqual(scope.read_spaces, {self.a})
        self.assertIsNone(await self.engine.read_evidence(scope, b.ref, historical=True))
        self.assertIsNone(await self.engine.read_transient(scope, b))
        self.assertIsNone(await self.engine.read_evidence(scope, a.ref, allowed_refs=frozenset()))
        refs = frozenset({a.ref, b.ref})
        hits = await self.engine.recall(scope, "PDF", 100, allowed_refs=refs)
        self.assertEqual([item.ref for item in hits], [a.ref])
        both = self.access.narrow((self.a, self.b))
        self.assertEqual({h.ref for h in await self.engine.recall(both, "PDF", 100, allowed_refs=refs)}, refs)
        live = SourceQuery(self.a, "dynamic")
        with patch.object(self.dynamic, "search", AsyncMock(wraps=self.dynamic.search)) as search:
            other = SourceQuery(self.b, "dynamic")
            with self.assertRaises(PermissionError):
                await self.engine.query_source(scope, "PDF", other)
            with patch.object(self.engine.recall_strategy, "recall") as plugin:
                with self.assertRaises(PermissionError):
                    await self.engine.recall(scope, "PDF", 100, source_queries=(live, other))
                plugin.assert_not_awaited()
            self.assertEqual(await self.engine.query_source(scope, "PDF", live, allowed_refs=frozenset()), ())
            self.assertEqual(await self.engine.query_source(scope, "PDF", live, allowed_refs=refs), ())
            self.assertEqual(await self.engine.recall(scope.narrow(()), "PDF", 100, source_queries=(live,)), ())
            self.assertEqual(await self.engine.recall(scope, "PDF", 100, allowed_refs=frozenset(), source_queries=(live,)), ())
            search.assert_not_awaited()
            with patch.object(self.dynamic, "read_many", wraps=self.dynamic.read_many) as read:
                (hit,) = await self.engine.query_source(self.access, "PDF", live)
                self.assertEqual(hit.ref.space, self.a)
                self.assertEqual(search.await_args.args[2], scope)
                self.assertEqual([call.args[2] for call in read.await_args_list], [scope] * read.await_count)
                read.assert_awaited()

    async def test_transient_read_never_observes(self):
        source = self.source(self.a, "private current request")
        evidence = await self.engine.read_transient(self.access, source)
        self.assertEqual(evidence.text, "private current request")
        self.assertIsNone(await self.store.source(source.ref))
        self.assertFalse(await self.store.changes(self.a, 0, 100))

    async def test_transient_read_observes_withdrawal_during_provider_io(self):
        source = self.source(self.a, None, connection="dynamic")
        withdrawn = self.source(self.a, None, "2", connection="dynamic", withdrawn=True)
        read = self.dynamic.read_many

        async def withdraw_during_read(connection, refs, access):
            result = await read(connection, refs, access)
            await self.engine.observe(self.access, self.a, [withdrawn], wait_for=WaitFor.ACCEPTED)
            return result

        self.dynamic.read_many = withdraw_during_read
        self.assertIsNone(await self.engine.read_transient(self.access, source))

    async def test_live_result_cannot_mix_unregistered_and_recorded_provenance(self):
        from best_memory.ports import Ranker

        query = SourceQuery(self.a, "dynamic")
        stored = replace(self.source(self.a, None, id="hit", connection="dynamic"), speaker="recorded")
        engine, access = self.engine, self.access

        class Register(Ranker):
            """在临时结果完成资格判断后登记相同版本，正文不变，来源归属发生变化。"""

            async def rank(self, query, candidates, budget):
                await engine.observe(access, stored.ref.space, [stored], wait_for=WaitFor.ACCEPTED)
                return candidates

        engine.recall_strategy.ranker = Register()
        self.assertEqual(await engine.recall(access, "report", 100, source_queries=(query,)), ())
        current = await engine.read_evidence(access, stored.ref)
        hit, = await engine.query_source(access, "report", query)
        self.assertTrue(hit.request_only)
        self.assertEqual((hit.text, hit.speaker, hit.subject, hit.occurred_at),
                         (current.text, current.speaker, current.subject, current.occurred_at))

    async def test_later_provider_read_invalidates_earlier_live_results_in_one_snapshot(self):
        # 前两条分别已有版本头、从未登记。最后一条回读期间撤回前两条。
        sources = tuple(self.source(self.a, None, id=key, connection="dynamic")
                        for key in ("known", "temporary", "unrelated"))
        await self.engine.observe(self.access, self.a, sources[:1], wait_for=WaitFor.ACCEPTED)
        read = self.dynamic.read_many
        seen_last = False

        async def search(*args):
            return sources

        async def read_and_withdraw(connection, rows, access):
            nonlocal seen_last
            if rows[0].ref == sources[-1].ref:
                if seen_last:
                    withdrawals = [replace(s, ref=replace(s.ref, source_version="2"), withdrawn=True)
                                   for s in sources[:2]]
                    await self.engine.observe(self.access, self.a, withdrawals, wait_for=WaitFor.ACCEPTED)
                seen_last = True
            return await read(connection, rows, access)

        self.dynamic.search = search
        self.dynamic.read_many = read_and_withdraw
        hits = await self.engine.query_source(self.access, "report", SourceQuery(self.a, "dynamic"))
        self.assertEqual([hit.ref for hit in hits], [sources[-1].ref])
        self.assertIsNone(await self.store.current(sources[-1].ref))

    async def test_live_and_stored_evidence_share_recall_without_storing_or_notifying_live_refs(self):
        from best_memory.plugins.retrieval.retrievers import SQLiteFTSRetriever

        local = self.source(self.a, "report", id="persisted")
        await self.engine.observe(self.access, self.a, (local,), wait_for=WaitFor.ACCEPTED)
        self.engine.recall_strategy.retrievers = (SQLiteFTSRetriever(self.store),)
        events = []

        async def capture(event):
            events.append(event)

        self.engine.events.subscribe("recall.completed", capture)
        queries = (SourceQuery(self.a, "dynamic"),)
        found = await self.engine.recall(self.access, "report", 100, source_queries=queries)
        live, = (item for item in found if item.request_only)
        self.assertEqual(live.text, self.dynamic.text)
        self.assertEqual({item.ref for item in found}, {local.ref, live.ref})
        self.assertEqual(events[-1].refs, (local.ref,))
        self.assertIsNone(await self.store.source(live.ref))
        self.assertEqual(len(await self.store.changes(self.a, 0, 100)), 1)
        self.assertEqual(await self.engine.recall(self.access, "report", 100,
                                                 allowed_refs=frozenset(), source_queries=queries), ())
        with self.assertRaises(PermissionError):
            await self.engine.recall(self.access, "report", 100, source_queries=(SourceQuery(self.c, "dynamic"),))
        with self.assertRaises(ValueError):
            await self.engine.recall(self.access, "report", 100, historical=True, source_queries=queries)

    async def test_live_search_overlaps_stored_retrieval_and_is_cancelled_on_failure(self):
        from best_memory.plugins.retrieval.retrievers import SQLiteFTSRetriever

        live_started = asyncio.Event()
        live_ended = asyncio.Event()
        stored_started = asyncio.Event()
        search_live = self.dynamic.search

        async def live(*args):
            live_started.set()
            try:
                await stored_started.wait()
                return await search_live(*args)
            finally:
                live_ended.set()

        class Stored(SQLiteFTSRetriever):
            async def search_scoped(self, *args):
                await live_started.wait()
                stored_started.set()
                return await super().search_scoped(*args)

        self.dynamic.search = live
        self.engine.recall_strategy.retrievers = (Stored(self.store),)
        local = self.source(self.a, "report", id="persisted")
        await self.engine.observe(self.access, self.a, (local,), wait_for=WaitFor.ACCEPTED)
        query = SourceQuery(self.a, "dynamic")
        found = await asyncio.wait_for(self.engine.recall(self.access, "report", 100, source_queries=(query,)), 2)
        self.assertEqual([item.request_only for item in found], [False, True])

        class Failed(SQLiteFTSRetriever):
            async def search_scoped(self, *args):
                await live_started.wait()
                raise ValueError("Stored retrieval failed")

        live_started.clear()
        live_ended.clear()
        stored_started.clear()
        self.engine.recall_strategy.retrievers = (Failed(self.store),)
        with self.assertRaisesRegex(ValueError, "Stored retrieval failed"):
            await asyncio.wait_for(self.engine.recall(self.access, "report", 100, source_queries=(query,)), 2)
        self.assertTrue(live_ended.is_set())

    async def test_live_connections_overlap_and_deliver_in_request_order(self):
        first = self.engine.connections["dynamic"]
        self.engine.connections["other"] = replace(first, connection_id="other")
        other_done = asyncio.Event()
        completed = []

        async def search(connection, request, access, query, limit):
            self.assertEqual(access.read_spaces, frozenset({request.space}))
            if connection is first:
                await other_done.wait()
                if request.space == self.b:
                    self.assertIn((first.connection_id, self.a), completed)
            else:
                other_done.set()
            completed.append((connection.connection_id, request.space))
            ref = SourceRef(request.space, connection.connection_id, "hit", "1")
            return (Source(ref, {}, access.principal_id, None),)

        self.dynamic.search = search
        self.engine.recall_strategy.retrievers = ()
        queries = (SourceQuery(self.a, "dynamic"), SourceQuery(self.a, "other"), SourceQuery(self.b, "dynamic"))
        hits = await asyncio.wait_for(self.engine.recall(self.access, "report", 100, source_queries=queries), 2)
        self.assertEqual(completed, [("other", self.a), ("dynamic", self.a), ("dynamic", self.b)])
        self.assertEqual([(item.ref.connection_id, item.ref.space) for item in hits],
                         [("dynamic", self.a), ("other", self.a), ("dynamic", self.b)])
        self.assertTrue(all(item.request_only for item in hits))

    async def test_live_connection_failure_drains_concurrent_search(self):
        first = self.engine.connections["dynamic"]
        self.engine.connections["other"] = replace(first, connection_id="other")
        started = asyncio.Event()
        stopped = asyncio.Event()

        async def search(connection, request, access, query, limit):
            if connection is first:
                await started.wait()
                raise ValueError("Live source search failed")
            started.set()
            try:
                await asyncio.Future()
            finally:
                stopped.set()

        self.dynamic.search = search
        queries = (SourceQuery(self.a, "dynamic"), SourceQuery(self.a, "other"))
        with self.assertRaisesRegex(ValueError, "Live source search failed"):
            await asyncio.wait_for(self.engine.recall(self.access, "report", 100, source_queries=queries), 2)
        self.assertTrue(stopped.is_set())

    async def test_live_read_rechecks_persisted_candidates_before_model_rerank(self):
        from best_memory.plugins.retrieval.ranking import CrossEncoderRanker
        from best_memory.plugins.retrieval.retrievers import SQLiteFTSRetriever
        from best_memory.ports import PairScorer

        revoked = self.source(self.a, "report old detail", id="old")
        retained = self.source(self.a, "report current detail", id="current")
        await self.engine.observe(self.access, self.a, (revoked, retained), wait_for=WaitFor.ACCEPTED)
        previous_read = self.dynamic.read_many
        changed = False

        async def read_live(connection, refs, access):
            nonlocal changed
            if not changed:
                changed = True
                await self.engine.observe(self.access, self.a, (
                    self.source(self.a, None, "2", id="old", withdrawn=True),
                ), wait_for=WaitFor.ACCEPTED)
            return await previous_read(connection, refs, access)

        received = []

        class Scorer(PairScorer):
            async def score(self, query, texts):
                received.extend(texts)
                return (1.0,) * len(texts)

        self.dynamic.read_many = read_live
        self.engine.recall_strategy.retrievers = (SQLiteFTSRetriever(self.store),)
        self.engine.recall_strategy.ranker = CrossEncoderRanker(Scorer())
        self.engine.recall_strategy.rerank_eligible_subset = True
        hits = await self.engine.recall(self.access, "report", 200, source_queries=(SourceQuery(self.a, "dynamic"),))
        self.assertEqual([text.splitlines()[-1] for text in received], [retained.text])
        self.assertEqual({item.text for item in hits}, {retained.text, self.dynamic.text})

    async def test_live_result_loses_access_during_ranking(self):
        from best_memory.ports import Ranker

        provider = self.dynamic

        class Revoke(Ranker):
            """模拟数据源在候选读取后、响应交付前撤权。"""

            async def rank(self, query, candidates, budget):
                assert len(candidates) == 1 and candidates[0].request_only
                provider.allowed = False
                return candidates

        self.engine.recall_strategy.ranker = Revoke()
        self.assertEqual(await self.engine.recall(
            self.access, "report", 100, source_queries=(SourceQuery(self.a, "dynamic"),)
        ), ())

    async def test_skill_injection_follows_current_evidence_across_layers(self):
        from best_memory.plugins.injection import ContextRequest, CurrentMemory, InjectionRule, resolve_context

        manual = self.source(self.a, "manual v1", id="manual")
        incident = self.source(self.a, "incident", id="incident")
        receipts = await self.engine.observe(self.access, self.a, (incident,))
        await self.engine.observe(self.access, self.a, (manual,), wait_for=WaitFor.ACCEPTED)
        episode = next(r.ref for r in receipts if isinstance(r.ref, MemoryRef))
        skill = MemoryRecord(MemoryRef(self.a, "close", 1), Layer.SKILL, "Closing", "u", "u", None,
                             "step one", sources=(manual.ref,), parents=(episode,))
        await self.engine.publish(self.access, Revision(skill, 0, "skill-v1"))
        directory = SQLDirectoryProvider(self.store)
        target = CurrentMemory(self.a, "close")
        rule = InjectionRule("procedure", target, required=True)
        plan = ViewPlan((Mount("/", (DirectoryRef(directory.provider_id, self.a, "skill"),)),), (rule,))
        view = await open_view(self.engine, self.access, None, StaticViewStrategy(plan), (directory,))
        request = ContextRequest("r", "close")
        first = await resolve_context(view, request, 100)
        self.assertEqual([item.text for item in first.items], ["step one"])
        self.assertEqual(set(first.items[0].evidence.sources), {manual.ref, incident.ref})
        await self.engine.observe(self.access, self.a, (self.source(self.a, "v2", "2", id="manual"),),
                                  wait_for=WaitFor.ACCEPTED)
        self.assertEqual((await resolve_context(view, request, 100)).missing[0].reason, "unavailable")
        newer = replace(skill, ref=replace(skill.ref, version=2), sources=(replace(manual.ref, source_version="2"),),
                        parents=(), content="step two")
        await self.engine.publish(self.access, Revision(newer, 1, "skill-v2"))
        self.assertEqual((await resolve_context(view, request, 100)).items[0].evidence.ref, newer.ref)
        pinned = await open_view(self.engine, self.access, None, StaticViewStrategy(plan), (directory,),
                                 allowed_refs=frozenset({skill.ref}))
        self.assertFalse(await pinned.references())
        self.assertFalse((await resolve_context(pinned, request, 100)).items)
        from best_memory.plugins.injection import resolve_injections

        rules = (rule, InjectionRule("live", SourceQuery(self.a, "dynamic")))
        other = await resolve_injections(self.engine, self.access.narrow([self.b]), request, rules, 100)
        self.assertEqual(other.items, ())
        self.assertEqual({m.key for m in other.missing}, {"procedure", "live"})
        scoped = self.access.narrow([self.a])
        empty = await resolve_injections(self.engine, scoped, request, rules, 100, allowed_refs=frozenset())
        self.assertEqual(empty.items, ())
        direct = await resolve_injections(self.engine, scoped, request, rules, 100)
        self.assertEqual(direct.items[0].evidence.ref, newer.ref)
        self.assertTrue(direct.items[1].evidence.request_only)
        from best_memory.plugins.retrieval.retrievers import SQLiteFTSRetriever

        self.engine.recall_strategy.retrievers = (SQLiteFTSRetriever(self.store),)
        gated = replace(plan, rules=(replace(rule, on_recall_hit=True),))
        gated_view = await open_view(self.engine, self.access, None, StaticViewStrategy(gated), (directory,))
        self.assertEqual((await resolve_context(gated_view, ContextRequest("r", "step"), 100)).items[0].text,
                         "step two")
        self.assertEqual((await resolve_context(gated_view, ContextRequest("r", "unrelated"), 100)).items, ())
        from best_memory.plugins.dependencies import TypePolicy

        composed = replace(newer, ref=MemoryRef(self.a, "combined", 1), parents=(newer.ref,))
        self.engine.dependency_policy = TypePolicy({"skill": ["episode"], "episode": []})
        with self.assertRaisesRegex(ValueError, "forbidden dependency"):
            await self.engine.publish(self.access, Revision(composed, 0, "combined"))
        self.engine.dependency_policy = TypePolicy({"skill": ["skill", "episode"], "episode": []})
        await self.engine.publish(self.access, Revision(composed, 0, "combined"))
        self.assertIsNotNone(await self.engine.read_evidence(self.access, composed.ref))

    async def test_injection_projects_an_exact_source_version_before_budgeting(self):
        from best_memory.plugins.injection import ContextRequest, InjectionRule, resolve_injections

        raw = self.source(self.a, "header:订单完成\nother details")
        await self.engine.observe(self.access, self.a, (raw,))
        span = TextSpan(7, 11)
        rule = InjectionRule("receipt", raw.ref, required=True, source_spans=(span,))
        request = ContextRequest("r", "next step")

        context = await resolve_injections(self.engine, self.access, request, (rule,), 4)
        item, = context.items
        self.assertEqual((item.text, item.evidence.ref, item.evidence.spans), ("订单完成", raw.ref, (span,)))
        self.assertEqual(context.missing, ())
        context = await resolve_injections(self.engine, self.access, request, (rule,), 4,
                                           allowed_refs=frozenset())
        self.assertEqual([item.reason for item in context.missing], ["unavailable"])

        invalid = replace(rule, source_spans=(TextSpan(7, len(raw.text) + 1),))
        context = await resolve_injections(self.engine, self.access, request, (invalid,), 100)
        self.assertEqual(context.items, ())
        self.assertEqual([item.reason for item in context.missing], ["unavailable"])

        newer = replace(raw, ref=replace(raw.ref, source_version="2"), text="header:订单取消\nother details")
        await self.engine.observe(self.access, self.a, (newer,))
        context = await resolve_injections(self.engine, self.access, request, (rule,), 100)
        self.assertEqual(context.items, ())
        self.assertEqual([item.reason for item in context.missing], ["unavailable"])

    async def test_injection_rechecks_dependencies_before_allocating_budget(self):
        from best_memory.plugins.injection import ContextRequest, CurrentMemory, InjectionRule, resolve_injections

        source = self.source(self.a, "manual")
        receipts = await self.engine.observe(self.access, self.a, (source,))
        episode = next(r.ref for r in receipts if isinstance(r.ref, MemoryRef))
        skill = MemoryRecord(MemoryRef(self.a, "close", 1), Layer.SKILL, "Closing", "u", "u", None,
                             "step", parents=(episode,))
        await self.engine.publish(self.access, Revision(skill, 0, "close"))
        search = self.dynamic.search

        async def withdraw_while_reading(connection, request, access, query, limit):
            if request.space == self.b:
                withdrawn = (self.source(self.a, None, "2", withdrawn=True),
                             self.source(self.a, None, "2", "hit", "dynamic", withdrawn=True))
                await self.engine.observe(self.access, self.a, withdrawn, wait_for=WaitFor.ACCEPTED)
            return await search(connection, request, access, query, limit)

        self.dynamic.search = withdraw_while_reading
        rules = (InjectionRule("skill", CurrentMemory(self.a, "close"), required=True),
                 InjectionRule("excerpt", source.ref, required=True, source_spans=(TextSpan(0, 4),)),
                 InjectionRule("first", SourceQuery(self.a, "dynamic"), required=True),
                 InjectionRule("last", SourceQuery(self.b, "dynamic")))
        # 两条必需规则在各自回读时可用，但交付前已失效，不能挤占仍然合法的最后一条。
        trace = RecallTrace(timing=True)
        context = await resolve_injections(self.engine, self.access, ContextRequest("r", "close"),
                                           rules, len(self.dynamic.text), trace=trace)
        self.assertEqual([item.key for item in context.items], ["last"])
        self.assertEqual([(m.key, m.reason, m.required) for m in context.missing],
                         [("skill", "unavailable", True), ("excerpt", "unavailable", True),
                          ("first", "unavailable", True)])
        timings = trace.timings_ms
        self.assertEqual(set(timings), {"context.targets", "context.compose", "context.read_evidence"})
        self.assertGreaterEqual(timings["context.compose"][0], timings["context.read_evidence"][0])

    async def test_injection_scopes_conflict_and_required_budget(self):
        from best_memory.plugins.injection import ContextRequest, InjectionRule, Lifetime, resolve_context

        rules = (InjectionRule("intro", "optional"), InjectionRule("unit", "base", required=True),
                 InjectionRule("unit", "session", Lifetime.SESSION, "s", task="report", required=True),
                 InjectionRule("unit", "once", Lifetime.REQUEST, "r", required=True),
                 InjectionRule("expired", "unused", ends_at=utcnow()))
        view = await open_view(self.engine, self.access, None, StaticViewStrategy(ViewPlan((), rules)), ())
        for req, expected in ((ContextRequest("r", "", "s", "report"), "once"),
                              (ContextRequest("next", "", "s", "report"), "session"),
                              (ContextRequest("next", "", "s", "chat"), "base"),
                              (ContextRequest("next", "", "other", "report"), "base")):
            result = await resolve_context(view, req, len(expected))
            self.assertEqual([item.text for item in result.items], [expected])
            self.assertEqual([(m.key, m.reason) for m in result.missing], [("intro", "budget")])
        missing = await resolve_context(view, ContextRequest("r", ""), 0)
        self.assertTrue(next(m for m in missing.missing if m.key == "unit").required)
        duplicate = ViewPlan((), (InjectionRule("x", "a"), InjectionRule("x", "b")))
        conflict = await open_view(self.engine, self.access, None, StaticViewStrategy(duplicate), ())
        with self.assertRaises(ValueError):
            await resolve_context(conflict, ContextRequest("r", ""), 100)

    async def test_dynamic_rule_queries_only_its_source_and_never_caches_results(self):
        from best_memory.plugins.injection import ContextRequest, InjectionRule, resolve_context

        await self.engine.observe(self.access, self.a, (self.source(self.a, "report"),))
        rule = InjectionRule("live", SourceQuery(self.a, "dynamic"), required=True)
        view = await open_view(self.engine, self.access, None, StaticViewStrategy(ViewPlan((), (rule,))), ())
        request = ContextRequest("r", "report")
        from unittest.mock import patch

        with patch.object(self.dynamic, "search", side_effect=AssertionError("Unexpected live query")):
            empty = await open_view(self.engine, self.access, None, StaticViewStrategy(ViewPlan((), (rule,))), (),
                                    allowed_refs=frozenset())
            blocked = await resolve_context(empty, request, 50)
            self.assertFalse(blocked.items)
            self.assertTrue(blocked.missing[0].required)
        for text in ("one", "two"):
            self.dynamic.text = text
            context = await resolve_context(view, request, 50)
            self.assertEqual([item.text for item in context.items], [text])
            self.assertTrue(context.items[0].evidence.request_only)
        self.dynamic.allowed = False
        unavailable = await resolve_context(view, request, 50)
        self.assertEqual(unavailable.items, ())
        self.assertTrue(unavailable.missing[0].required)

    async def test_physical_directories_merge_and_find(self):
        from unittest.mock import patch
        from best_memory.plugins.views.local_directory import LocalDirectoryProvider

        with tempfile.TemporaryDirectory() as root:
            a, b = Path(root) / "a", Path(root) / "b"
            for path, text in [(a, "A"), (b, "B")]:
                (path / "archive").mkdir(parents=True)
                (path / "archive" / "report.md").write_text(text)
            (a / "alias").symlink_to(b)
            provider = LocalDirectoryProvider({self.a: a, self.b: b})
            refs = (
                DirectoryRef(provider.provider_id, self.a),
                DirectoryRef(provider.provider_id, self.b),
            )
            view = await open_view(
                self.engine, self.access,
                None,
                StaticViewStrategy(ViewPlan((Mount("/merged", refs),))),
                [provider],
            )
            self.assertEqual(view.access, self.access.narrow((self.a, self.b)))
            with patch.object(provider, "list_entries", wraps=provider.list_entries) as listing:
                entries = await view.list("/merged")
                for call in listing.await_args_list:
                    directory, scope = call.args
                    self.assertEqual(scope, self.access.narrow((directory.space,)))
            self.assertEqual({entry.name for entry in entries}, {"archive", "index.md"})
            files = await view.find("report", "/merged/archive")
            self.assertEqual(len(files), 2)
            with patch.object(provider, "read_file", wraps=provider.read_file) as read:
                self.assertEqual({await view.read(path) for path, _ in files}, {"A", "B"})
                for call in read.await_args_list:
                    file, scope = call.args
                    self.assertEqual(scope, self.access.narrow((file.space,)))

    async def test_custom_chunk_and_fusion_contract(self):
        from best_memory.models import TextChunk, Candidate
        from best_memory.ports import Chunker, CandidateFusion

        class Split(Chunker):
            """以第一个空格为界生成两块正文，用于验证宿主分块策略。"""

            async def chunks(inner, evidence):
                split = evidence.text.index(" ")
                return [
                    TextChunk(0, split, evidence.text[:split]),
                    TextChunk(split + 1, len(evidence.text), evidence.text[split + 1 :]),
                ]

        class SourceFirst(CandidateFusion):
            """只保留来源引用，用于验证注入的候选融合策略生效。"""

            async def fuse(inner, query, channels):
                return [
                    Candidate(ref, 1.0, "source_first")
                    for ref in dict.fromkeys(
                        item.ref
                        for group in channels
                        for item in group
                        if isinstance(item.ref, SourceRef)
                    )
                ]

        self.engine.recall_strategy.chunker = Split()
        self.engine.recall_strategy.fusion = SourceFirst()
        source = self.source(self.a, "PDF HTML")
        await self.engine.observe(self.access, self.a, [source], wait_for=WaitFor.INDEXED)
        chunks = [row for row in self.index.rows.values() if row.ref == source.ref]
        self.assertEqual([(row.start_char, row.end_char) for row in chunks], [(0, 3), (4, 8)])
        with self.assertRaisesRegex(ValueError, "unsupported candidate or span"):
            await self.engine.recall(self.access, "PDF", 1000)
        # 若融合器只传引用，必须由通道明确提供全文候选。
        self.engine.recall_strategy.retrievers = (
            VectorRetriever(self.index, self.engine.recall_strategy.embedding, project_matches=False),
        )
        evidence = await self.engine.recall(self.access, "PDF", 1000)
        self.assertEqual([(item.ref, item.text) for item in evidence], [(source.ref, source.text)])

    async def test_invalid_embedding_batch_is_retryable_before_replacing_index(self):
        from unittest.mock import AsyncMock

        original = self.source(self.a, "PDF")
        await self.engine.observe(self.access, self.a, [original], processors=(), wait_for=WaitFor.INDEXED)
        before = self.index.rows.copy()
        offset = await self.store.offset(self.a, self.index.consumer_id)
        # 最后一条在后续模型调用中返回，首条则涉及删除上一版本的向量。
        rows = [self.source(self.a, "HTML", version="2")]
        rows.extend(self.source(self.a, "PDF", id=str(i)) for i in range(31))
        rows.append(self.source(self.a, "fault", id="fault"))
        receipts = await self.engine.observe(self.access, self.a, rows, processors=())
        model = self.engine.recall_strategy.embedding
        broken = AsyncMock(spec=EmbeddingModel)
        self.engine.recall_strategy.embedding = broken
        for bad in ((float("nan"), 0, 1), (1e250, 0, 1), (), (1, 2)):
            with self.subTest(bad=bad):
                broken.embed.side_effect = lambda texts: [bad if s == "fault" else (0, 0, 1) for s in texts]
                with self.assertRaises(ValueError):
                    await self.engine.sync_index(self.access, self.a)
                self.assertEqual(self.index.rows, before)
                self.assertEqual(await self.store.offset(self.a, self.index.consumer_id), offset)

        self.engine.recall_strategy.embedding = model
        await self.engine.sync_index(self.access, self.a)
        self.assertEqual(await self.store.offset(self.a, self.index.consumer_id), receipts[-1].seq)
        self.assertEqual({ref for ref, _ in self.index.rows}, {row.ref for row in rows})
        hits = await self.engine.recall(self.access, "HTML", 1000)
        self.assertEqual(hits[0].ref, rows[0].ref)

    async def test_vector_query_starts_only_after_requested_space_is_indexed(self):
        from unittest.mock import patch
        from best_memory import BestMemory

        encoder = FixedEmbedding()
        with tempfile.TemporaryDirectory() as directory:
            for storage_root in (None, Path(directory)):
                with self.subTest(storage_root=storage_root):
                    async with BestMemory.recommended(encoder, storage_root=storage_root) as app:
                        raw = self.source(self.a, "PDF export", id="visible")
                        other = self.source(self.b, "HTML export", id="other-space")
                        await app.engine.observe(self.access, self.b, [other], wait_for=WaitFor.INDEXED)
                        await app.engine.observe(self.access, self.a, [raw], wait_for=WaitFor.ACCEPTED)
                        scoped = self.access.narrow((self.a,))
                        with patch.object(encoder, "embed_query", wraps=encoder.embed_query) as query:
                            initial = await app.engine.recall(scoped, "PDF", 100)
                            self.assertEqual([item.ref for item in initial], [raw.ref])
                            query.assert_not_awaited()

                            await app.engine.sync_index(self.access, self.a)
                            result = await app.engine.recall(scoped, "invoice", 100)
                            self.assertEqual([item.ref for item in result], [raw.ref])
                            query.assert_awaited_once_with("invoice")

    async def test_vector_view_filters_versions_before_top_k_and_embeds_once(self):
        from unittest.mock import AsyncMock
        from best_memory.models import VectorChunk

        ref = self.source(self.a, "HTML").ref
        other = replace(ref, space=self.c)
        for candidate in (replace(ref, source_version="2"), other, ref):
            vector = (0., 1.) if candidate == ref else (1., 0.)
            await self.index.upsert(VectorChunk(candidate, 0, 0, 4, vector))
        model = AsyncMock(spec=EmbeddingModel)
        model.embed_query.return_value = (1., 0.)
        search = VectorRetriever(self.index, model)
        visible = frozenset({ref, other})
        hits = await search.search_scoped(self.access, "PDF", 1, visible)
        self.assertEqual([item.ref for item in hits], [ref])
        self.assertEqual(await search.search_scoped(self.access, "PDF", 1, frozenset()), ())
        model.embed_query.assert_awaited_once_with("PDF")

    async def test_vector_span_survives_fusion_and_recall_budget(self):
        from best_memory.plugins.retrieval.chunking import SlidingTextChunker
        from best_memory.plugins.retrieval.retrievers import SQLiteFTSRetriever

        self.engine.processors.clear()
        self.engine.eager_processors = ()
        self.engine.recall_strategy.chunker = SlidingTextChunker(max_chars=5, overlap=0)
        self.engine.recall_strategy.retrievers = (SQLiteFTSRetriever(self.store), *self.engine.recall_strategy.retrievers)
        source = self.source(self.a, "HTML PDF")
        await self.engine.observe(self.access, self.a, [source], wait_for=WaitFor.INDEXED)
        (item,) = await self.engine.recall(self.access, "PDF", 3)
        self.assertEqual((item.ref, item.text, item.spans), (source.ref, "PDF", (TextSpan(5, 8),)))
        complete = await self.engine.read_evidence(self.access, source.ref)
        self.assertEqual(complete.text, source.text)
        self.engine.recall_strategy.retrievers = (
            SQLiteFTSRetriever(self.store),
            VectorRetriever(self.index, self.engine.recall_strategy.embedding, project_matches=False),
        )
        (whole,) = await self.engine.recall(self.access, "PDF", len(source.text))
        self.assertEqual((whole.ref, whole.text, whole.spans), (source.ref, source.text, ()))
        self.assertEqual(await self.engine.recall(self.access, "PDF", 3), ())

    async def test_multiple_vector_spans_share_one_evidence_and_budget(self):
        from best_memory.plugins.retrieval.chunking import SlidingTextChunker
        from best_memory.plugins.retrieval.retrievers import SQLiteFTSRetriever

        self.engine.processors.clear()
        self.engine.eager_processors = ()
        self.engine.recall_strategy.chunker = SlidingTextChunker(max_chars=5, overlap=0)
        self.index.max_chunks_per_ref = 2
        self.engine.recall_strategy.retrievers = (SQLiteFTSRetriever(self.store), *self.engine.recall_strategy.retrievers)
        source = self.source(self.a, "PDF  HTML PDF")
        await self.engine.observe(self.access, self.a, [source], wait_for=WaitFor.INDEXED)
        (item,) = await self.engine.recall(self.access, "PDF", 11, limit=1)
        self.assertEqual((item.ref, item.sources), (source.ref, (source.ref,)))
        self.assertEqual(item.spans, (TextSpan(0, 5), TextSpan(10, 13)))
        self.assertEqual(item.text, "PDF  \n…\nPDF")
        self.assertEqual(await self.engine.recall(self.access, "PDF", 10), ())

    async def test_span_budget_prioritizes_distinct_sources_and_validates_projection(self):
        from best_memory.ports import SpanSelector
        from best_memory.plugins.retrieval.spans import CoverageSpanSelector
        from best_memory.plugins.retrieval.chunking import SlidingTextChunker

        self.engine.processors.clear()
        self.engine.eager_processors = ()
        self.engine.recall_strategy.chunker = SlidingTextChunker(max_chars=5, overlap=0)
        self.index.max_chunks_per_ref = 3
        self.engine.recall_strategy.span_selector = CoverageSpanSelector()
        one = self.source(self.a, "PDF  HTML PDF", id="one")
        two = self.source(self.a, "PDF  other", id="two")
        await self.engine.observe(self.access, self.a, [one, two], wait_for=WaitFor.INDEXED)
        evidence = await self.engine.recall(self.access, "PDF", 10, limit=2)
        self.assertEqual({row.ref for row in evidence}, {one.ref, two.ref})
        self.assertEqual(sum(len(row.text) for row in evidence), 10)
        self.assertTrue(all(row.spans == (TextSpan(0, 5),) for row in evidence))
        expanded = await self.engine.recall(self.access, "PDF", 16, limit=2)
        self.assertEqual({row.ref for row in expanded}, {one.ref, two.ref})
        self.assertTrue(any(len(row.text) > 5 for row in expanded))

        class Reopen:
            """组装器不能把已经收窄的投影换成原文中的另一个窗口。"""

            async def compose(self, request, ranked):
                return (replace(ranked[0], spans=(TextSpan(5, 10),)),)

        self.engine.recall_strategy.composer = Reopen()
        with self.assertRaisesRegex(ValueError, "authorized evidence spans"):
            await self.engine.recall(self.access, "PDF", 10, limit=2)

        class InvalidSelector(SpanSelector):
            """尝试返回召回通道未提供的正文区间。"""

            async def select(self, query, candidates, matches, budget, limit, *, cost):
                return {ref: (TextSpan(0, 1),) for ref in matches}

        self.engine.recall_strategy.span_selector = InvalidSelector()
        with self.assertRaisesRegex(ValueError, "unsupported evidence spans"):
            await self.engine.recall(self.access, "PDF", 10, limit=2)

    async def test_budget_excerpt_stays_within_already_projected_source_spans(self):
        from best_memory import Candidate
        from best_memory.plugins.retrieval.composition import BudgetComposer, CompositionConfig
        from best_memory.ports import Retriever

        prefix = "noise and unoffered detail"
        paragraph = "prefix alpha confirmation suffix"
        raw = f"{prefix} {paragraph} extra hidden text"
        source = self.source(self.a, raw)
        await self.engine.observe(self.access, self.a, [source], wait_for=WaitFor.ACCEPTED)
        start = raw.index(paragraph)

        class TwoSpans(Retriever):
            async def search(self, access, query, limit):
                return [Candidate(source.ref, 1, "test", (TextSpan(0, 5), TextSpan(start, start + len(paragraph))))]

        self.engine.recall_strategy = RecallPipeline([TwoSpans()])
        self.assertEqual(await self.engine.recall(self.access, "alpha", 22), ())
        self.engine.recall_strategy.composer = BudgetComposer(CompositionConfig(fit_min_chars=12))
        (hit,) = await self.engine.recall(self.access, "alpha", 22)
        (span,) = hit.spans
        self.assertEqual(hit.text, raw[span.start_char:span.end_char])
        self.assertIn("alpha", hit.text)
        self.assertEqual(len(hit.text), 22)
        self.assertGreaterEqual(span.start_char, start)
        self.assertLessEqual(span.end_char, start + len(paragraph))

        class AcrossGap:
            async def compose(self, request, ranked):
                return (replace(ranked[0], spans=(TextSpan(4, start + 5),)),)

        self.engine.recall_strategy.composer = AcrossGap()
        with self.assertRaisesRegex(ValueError, "authorized evidence spans"):
            await self.engine.recall(self.access, "alpha", 42)

    async def test_passage_filter_cannot_bridge_unmatched_text(self):
        from best_memory import Candidate
        from best_memory.ports import PassageFilter, Retriever

        source = self.source(self.a, "redX---gap---Yblue")
        await self.engine.observe(self.access, self.a, [source], wait_for=WaitFor.ACCEPTED)

        class Ends(Retriever):
            """命中不连续的两个原文区间。"""

            async def search(self, access, query, limit):
                return [Candidate(source.ref, 1, "ends", (TextSpan(0, 3), TextSpan(14, 18)))]

        class Filter(PassageFilter):
            """一次只选择已提供的子区间。"""

            async def select(self, query, passages):
                assert [p.text for p in passages[source.ref]] == ["redX", "Yblue"]
                return {source.ref: (TextSpan(2, 16) if query == "gap" else TextSpan(14, 18),)}

        self.engine.recall_strategy = RecallPipeline([Ends()], passage_filters=[Filter()], span_context_chars=1)
        (hit,) = await self.engine.recall(self.access, "blue", 20)
        self.assertEqual((hit.text, hit.spans), ("blue", (TextSpan(14, 18),)))
        with self.assertRaisesRegex(ValueError, "unsupported evidence spans"):
            await self.engine.recall(self.access, "gap", 20)

    async def test_long_source_filter_preserves_short_evidence_with_precise_long_source_coordinates(self):
        from best_memory.plugins.retrieval.passages import (
            LinkedPassageConfig, LinkedPassageFilter, LongSourcePassageConfig, LongSourcePassageFilter,
        )
        from best_memory.plugins.retrieval.retrievers import LexicalRetriever

        first = "The report uses PDF."
        full = first + "\n" + "Unrelated appendix notes.\n" * 10
        short = self.source(self.a, "Mention the report to payroll.", id="short")
        long = self.source(self.a, full, id="long")
        await self.engine.observe(self.access, self.a, [short, long])
        linked = LinkedPassageFilter(LinkedPassageConfig(anchors=1, links=0))
        policy = LongSourcePassageFilter(LongSourcePassageConfig(100), linked)
        self.engine.recall_strategy = RecallPipeline([LexicalRetriever(self.engine.store)], passage_filters=[policy])
        evidence = {item.ref: item for item in await self.engine.recall(self.access, "report", 200)}
        self.assertEqual((evidence[short.ref].text, evidence[short.ref].spans), (short.text, ()))
        self.assertEqual((evidence[long.ref].text, evidence[long.ref].spans), (first, (TextSpan(0, len(first)),)))
        filtered = await self.engine.recall(self.access, "report", 200, allowed_refs=frozenset({short.ref}))
        self.assertEqual([item.ref for item in filtered], [short.ref])

        from best_memory.ports import PassageFilter

        class SelectWord(PassageFilter):
            async def select(self, query, passages):
                assert list(passages) == [long.ref]
                assert [part.text for part in passages[long.ref]] == [first]
                start = first.index("PDF")
                return {long.ref: (TextSpan(start, start + 3),)}

        probe = SelectWord()
        for basis, expected in (("available", first), ("source", "PDF")):
            refinement = LongSourcePassageFilter(LongSourcePassageConfig(100, length_basis=basis), probe)
            self.engine.recall_strategy = RecallPipeline(
                [LexicalRetriever(self.engine.store)], passage_filters=[policy, refinement],
            )
            evidence = {item.ref: item for item in await self.engine.recall(self.access, "report", 200)}
            self.assertEqual(evidence[short.ref].text, short.text)
            self.assertEqual(evidence[long.ref].text, expected)

    async def test_long_source_filter_preserves_leading_ranges_across_composition_filters(self):
        from best_memory.models import Candidate
        from best_memory.ports import Retriever
        from best_memory.plugins.retrieval.passages import (
            LinkedPassageConfig, LinkedPassageFilter, LongSourcePassageConfig, LongSourcePassageFilter,
        )

        leading = self.source(self.a, "hidden.\nReport scope.\nAdditional context.", id="leading")
        other = self.source(self.a, "Report format.\nUnrelated appendix.\n", id="other")
        tail = self.source(self.a, "Skip this.\nReport due next week.\nBackground notes.", id="tail")
        await self.engine.observe(self.access, self.a, [leading, other, tail])

        class Ordered(Retriever):
            async def search(self, access, query, limit):
                return (
                    Candidate(leading.ref, 2.0, "ordered", (TextSpan(8, len(leading.text)),)),
                    Candidate(other.ref, 1.0, "ordered"),
                    Candidate(tail.ref, 0.5, "ordered", (TextSpan(11, len(tail.text)),)),
                )

        delegate = LinkedPassageFilter(LinkedPassageConfig(anchors=1, links=0))
        policy = LongSourcePassageFilter(
            LongSourcePassageConfig(16, length_basis="source", preserve_leading=1, max_sources=1), delegate,
        )
        self.engine.recall_strategy = RecallPipeline([Ordered()], composition_filters=(policy, policy))
        hits = await self.engine.recall(self.access, "report", 200)
        self.assertEqual([(hit.ref, hit.text) for hit in hits], [
            (leading.ref, leading.text[8:]), (other.ref, "Report format."), (tail.ref, tail.text[11:]),
        ])

    async def test_composition_coverage_routes_within_one_engine_and_scope(self):
        from asyncio import gather
        from unittest.mock import AsyncMock

        from best_memory.plugins.retrieval.composition import BudgetComposer
        from best_memory.plugins.retrieval.composition_policy import CoverageCompositionConfig, CoverageCompositionPolicy
        from best_memory.plugins.retrieval.passages import (
            CrossEncoderPassageConfig, CrossEncoderPassageFilter, LinkedPassageConfig, LinkedPassageFilter,
        )
        from best_memory.plugins.retrieval.ranking import CrossEncoderRanker
        from best_memory.plugins.retrieval.retrievers import LexicalRetriever
        from best_memory.ports import PairScorer

        first = "The report uses PDF."
        full = first + "\n" + "Unrelated appendix notes.\n" * 10
        source = self.source(self.a, full, id="report")
        hidden = self.source(self.b, "The report includes private content. " * 10, id="other")
        await self.engine.observe(self.access, self.a, [source])
        await self.engine.observe(self.access, self.b, [hidden])
        scope = self.access.narrow({self.a})

        filters = (LinkedPassageFilter(LinkedPassageConfig(anchors=1, links=0)),)
        router = CoverageCompositionPolicy(CoverageCompositionConfig(min_source_chars=100), BudgetComposer(),
                                           filters=filters)
        self.engine.recall_strategy = RecallPipeline([LexicalRetriever(self.engine.store)], composition_policy=router)
        (broad,), (focused,) = await gather(
            self.engine.recall(scope, "report", 500, attributes={"evidence_coverage": "broad"}),
            self.engine.recall(scope, "report", 500, attributes={"evidence_coverage": "focused"}),
        )
        self.assertEqual((broad.ref, broad.text, broad.spans), (source.ref, full, ()))
        self.assertEqual((focused.ref, focused.text, focused.spans), (source.ref, first, (TextSpan(0, len(first)),)))
        self.assertEqual(await self.engine.recall(scope, "report", 500), (broad,))

        # 摘录已是流水线默认时，显式宽证据应覆盖其筛选链。
        router = CoverageCompositionPolicy(
            CoverageCompositionConfig(min_source_chars=100), BudgetComposer(),
            filters=filters, broad_composer=BudgetComposer(),
        )
        self.engine.recall_strategy = RecallPipeline(
            [LexicalRetriever(self.engine.store)], composition_policy=router, composition_filters=filters,
        )
        self.assertEqual(await self.engine.recall(scope, "report", 500), (focused,))
        self.assertEqual(await self.engine.recall(scope, "report", 500, attributes={"evidence_coverage": "broad"}),
                         (broad,))
        self.assertEqual(await self.engine.recall(
            scope, "report", 500, attributes={"evidence_coverage": "broad"}, allowed_refs=frozenset(),
        ), ())

        # 同范围补入第二个来源，让片段精排面对多个候选。
        short = self.source(self.a, "The report is published on Friday.", id="schedule")
        await self.engine.observe(self.access, self.a, [short])
        source_scores, passage_scores = (AsyncMock(spec=PairScorer) for _ in range(2))
        source_scores.score.side_effect = lambda query, texts: [1.0] * len(texts)
        passage_scores.score.side_effect = lambda query, texts: [1.0] * len(texts)
        ranker = CrossEncoderRanker(source_scores)
        passage_filter = CrossEncoderPassageFilter(CrossEncoderPassageConfig(max_passages=1), passage_scores)
        router = CoverageCompositionPolicy(
            CoverageCompositionConfig(min_source_chars=100, skip_source_rerank=True), BudgetComposer(),
            filters=(passage_filter,),
        )
        self.engine.recall_strategy = RecallPipeline(
            [LexicalRetriever(self.engine.store)], ranker=ranker, composition_policy=router,
        )
        trace = RecallTrace()
        await self.engine.recall(scope, "report", 500, attributes={"evidence_coverage": "focused"}, trace=trace)
        source_scores.score.assert_not_awaited()
        passage_scores.score.assert_awaited_once()
        self.assertIn(("model_ranker_skipped_for_composition", 1), trace.stages)
        await self.engine.recall(scope, "report", 500, attributes={"evidence_coverage": "broad"})
        source_scores.score.assert_awaited_once()
        passage_scores.score.assert_awaited_once()
        await self.engine.recall(
            scope, "report", 500, attributes={"evidence_coverage": "focused"}, allowed_refs=frozenset({short.ref}),
        )
        self.assertEqual(source_scores.score.await_count, 2)
        passage_scores.score.assert_awaited_once()
        ranker.include_unranked = False
        await self.engine.recall(scope, "report", 500, attributes={"evidence_coverage": "focused"})
        self.assertEqual(source_scores.score.await_count, 3)
        self.assertEqual(passage_scores.score.await_count, 2)

    async def test_linked_passage_keeps_configured_title_with_entity_without_joining_lines(self):
        from best_memory.plugins.retrieval.passages import LinkedPassageConfig, LinkedPassageFilter
        from best_memory.plugins.retrieval.retrievers import LexicalRetriever
        from best_memory.plugins.retrieval.spans import AllSpansSelector

        sentence = "Case reviewed by Dr. Alex Morgan."
        later = "Morgan signed the handover."
        body = f"{sentence}\nAssigned to Dr.\n{later}"
        source = self.source(self.a, body, id="handover")
        await self.engine.observe(self.access, self.a, [source], wait_for=WaitFor.ACCEPTED)
        linked = LinkedPassageFilter(
            LinkedPassageConfig(anchors=2, links=0, nonterminal_abbreviations=("dr",))
        )
        self.engine.recall_strategy = RecallPipeline(
            [LexicalRetriever(self.engine.store)], passage_filters=[linked], span_selector=AllSpansSelector(),
        )

        (hit,) = await self.engine.recall(self.access, "Alex Morgan handover", 160)
        start = body.index(later)
        self.assertEqual(hit.spans, (TextSpan(0, len(sentence)), TextSpan(start, len(body))))
        self.assertEqual(hit.text, sentence + "\n…\n" + later)

    async def test_linked_passage_anchor_diversity_keeps_a_distinct_query_term(self):
        from best_memory import TextChunk
        from best_memory.plugins.retrieval.passages import LinkedPassageConfig, LinkedPassageFilter

        notes = (
            "alpha first", "alpha second",
            "beta applies under this delivery option", "beta applies under this payment option",
        )
        refs = [SourceRef(self.a, "inline", str(i), "1") for i in range(len(notes))]
        passages = {ref: (TextChunk(0, len(note), note),) for ref, note in zip(refs, notes, strict=True)}
        ordinary = LinkedPassageFilter(LinkedPassageConfig(anchors=2, links=0))
        diverse = LinkedPassageFilter(LinkedPassageConfig(anchors=2, links=0, diversify_anchors=True))

        before = await ordinary.select("alpha beta", passages)
        after = await diverse.select("alpha beta", passages)
        self.assertEqual(list(before), refs[:2])
        self.assertEqual(list(after), [refs[0], refs[2]])
        self.assertEqual(after[refs[2]], (TextSpan(0, len(notes[2])),))

    async def test_linked_passage_line_context_respects_offered_window_and_length(self):
        from best_memory import TextChunk
        from best_memory.plugins.retrieval.passages import LinkedPassageConfig, LinkedPassageFilter

        line = "Trial accounts. Quartz allows exports."
        visible = f"{line}\nPermanent accounts follow another rule."
        ref = SourceRef(self.a, "inline", "policy", "1")
        offset = 14
        passages = {ref: (TextChunk(offset, offset + len(visible), visible),)}
        preserve = LinkedPassageFilter(LinkedPassageConfig(anchors=1, links=0, line_context_chars=len(line)))
        narrow = LinkedPassageFilter(LinkedPassageConfig(anchors=1, links=0, line_context_chars=len(line) - 1))

        self.assertEqual(await preserve.select("quartz", passages),
                         {ref: (TextSpan(offset, offset + len(line)),)})
        self.assertEqual(await narrow.select("quartz", passages),
                         {ref: (TextSpan(offset + line.index("Quartz"), offset + len(line)),)})

    async def test_linked_passage_combines_a_short_fragment_only_with_available_context(self):
        from best_memory import TextChunk
        from best_memory.plugins.retrieval.passages import LinkedPassageConfig, LinkedPassageFilter

        intro = "Confirmed!"
        followup = "The rehearsal starts at nine on Friday."
        body = intro + "\n" + followup
        offset = 14
        ref = SourceRef(self.a, "inline", "rehearsal", "v1")
        split = {ref: (TextChunk(offset, offset + len(intro), intro),
                       TextChunk(100, 100 + len(followup), followup))}
        contiguous = {ref: (TextChunk(offset, offset + len(body), body),)}
        shortlist = LinkedPassageFilter(LinkedPassageConfig(anchors=1, links=0, short_passage_chars=16))
        capped = LinkedPassageFilter(LinkedPassageConfig(
            anchors=1, links=0, short_passage_chars=16, short_context_max_chars=30,
        ))
        intro_only = {ref: (TextSpan(offset, offset + len(intro)),)}

        self.assertEqual(await shortlist.select("confirmed", contiguous),
                         {ref: (TextSpan(offset, offset + len(body)),)})
        self.assertEqual(await shortlist.select("confirmed", split), intro_only)
        self.assertEqual(await capped.select("confirmed", contiguous), intro_only)

    async def test_linked_passages_can_share_the_budget_across_query_origins(self):
        from best_memory import TextChunk
        from best_memory.plugins.retrieval.passages import LinkedPassageConfig, LinkedPassageFilter

        notes = (
            "alpha opal", "beta cedar", "opal cabinet", "opal drawer",
            "cedar supply storage floor winter rotation partner contract",
        )
        refs = [SourceRef(self.a, "inline", str(i), "1") for i in range(len(notes))]
        passages = {ref: (TextChunk(0, len(note), note),) for ref, note in zip(refs, notes, strict=True)}
        config = LinkedPassageConfig(anchors=2, links=2)
        ordinary = LinkedPassageFilter(config)
        diverse = LinkedPassageFilter(replace(config, diversify_link_origins=True))

        before = await ordinary.select("alpha beta", passages)
        after = await diverse.select("alpha beta", passages)
        self.assertEqual(list(before), refs[:4])
        self.assertEqual(list(after), [*refs[:3], refs[4]])
        self.assertEqual(after[refs[4]], (TextSpan(0, len(notes[4])),))

    async def test_linked_passage_path_scoring_keeps_intermediate_evidence_within_the_limit(self):
        from best_memory import TextChunk
        from best_memory.ports import PairScorer
        from best_memory.plugins.retrieval.passages import (
            CrossEncoderPassageConfig, CrossEncoderPassageFilter, LinkedPassageConfig, LinkedPassageFilter,
        )

        notes = ("harbor cedar", "cedar violet", "violet atlantic", "harbor plum", "plum forest")
        refs = [SourceRef(self.a, "inline", str(i), "1") for i in range(len(notes))]
        passages = {ref: (TextChunk(0, len(note), note),) for ref, note in zip(refs, notes, strict=True)}

        class Scorer(PairScorer):
            """把终点和另一条分支排在连接证据之前。"""

            async def score(self, query, texts):
                return [{"violet atlantic": 5.0, "plum forest": 4.0, "harbor plum": 3.0}.get(text, 0.0)
                        for text in texts]

        ordinary = CrossEncoderPassageFilter(CrossEncoderPassageConfig(max_passages=3), Scorer())
        self.assertEqual(list(await ordinary.select("harbor", passages)), refs[2:])
        config = LinkedPassageConfig(anchors=2, links=3, hops=2, max_path_passages=3)
        policy = LinkedPassageFilter(config, path_scorer=Scorer())
        self.assertEqual(list(await policy.select("harbor", passages)), refs[:3])

        class ContextScorer(Scorer):
            """只有看到上游原句时才提高另一条分支的相关度。"""

            async def score(self, query, texts):
                self.documents = texts
                standalone = await super().score(query, texts)
                return [8.0 if text == "harbor plum\nplum forest" else score
                        for text, score in zip(texts, standalone, strict=True)]

        context_scorer = ContextScorer()
        contextual = LinkedPassageFilter(replace(config, path_score_max_chars=80), path_scorer=context_scorer)
        selected = await contextual.select("harbor", passages)
        self.assertEqual(list(selected), [refs[0], refs[3], refs[4]])
        self.assertEqual(selected[refs[4]], (TextSpan(0, len(notes[4])),))
        self.assertIn("harbor cedar\ncedar violet\nviolet atlantic", context_scorer.documents)
        self.assertEqual(len(context_scorer.documents), len(notes))

        bounded = LinkedPassageFilter(replace(config, path_score_max_chars=12), path_scorer=context_scorer)
        self.assertEqual(list(await bounded.select("harbor", passages)), refs[:3])
        self.assertCountEqual(context_scorer.documents, notes)

    async def test_delivery_filters_cannot_restore_dropped_spans_or_sources(self):
        from best_memory import Candidate, RecallTrace
        from best_memory.ports import PassageFilter, Retriever
        from best_memory.plugins.retrieval.spans import CoverageSpanSelector

        source = self.source(self.a, "red---blue", id="both")
        other = self.source(self.a, "red", id="other")
        await self.engine.observe(self.access, self.a, [source, other], wait_for=WaitFor.ACCEPTED)

        class Ends(Retriever):
            """提供两个局部命中和一个后备来源。"""

            async def search(self, access, query, limit):
                return [Candidate(source.ref, 1, "ends", (TextSpan(6, 10), TextSpan(0, 3))),
                        Candidate(other.ref, 0.1, "ends")]

        class Narrow(PassageFilter):
            """只能从预算容纳的首个命中继续选择。"""

            async def select(self, query, passages):
                assert list(passages) == [source.ref]
                assert [p.text for p in passages[source.ref]] == ["blue"]
                return {source.ref: (TextSpan(0, 3) if query == "restore" else TextSpan(7, 10),)}

        self.engine.recall_strategy = RecallPipeline(
            [Ends()], span_selector=CoverageSpanSelector(), delivery_filters=[Narrow()],
        )
        trace = RecallTrace()
        hit, = await self.engine.recall(self.access, "blue", 4, limit=1, trace=trace)
        self.assertEqual((hit.text, hit.spans), ("lue", (TextSpan(7, 10),)))
        self.assertIn(("delivery_refs", 1), trace.stages)
        with self.assertRaisesRegex(ValueError, "unsupported evidence spans"):
            await self.engine.recall(self.access, "restore", 4, limit=1)

    async def test_delivery_discards_results_when_a_new_restriction_takes_effect(self):
        from best_memory import RecallTrace
        from best_memory.ports import PassageFilter
        from best_memory.plugins.retrieval.retrievers import LexicalRetriever

        source = self.source(self.a, "project brief")
        await self.engine.observe(self.access, self.a, [source], wait_for=WaitFor.ACCEPTED)
        guard = MemoryRecord(
            MemoryRef(self.a, "rule", 1), Layer.EPISODE, "rule", "user", "user", None,
            "project brief", sources=(source.ref,), use_restrictions=("project brief",),
        )
        engine, access = self.engine, self.access

        class PublishRestriction(PassageFilter):
            """在交付筛选等待期间发布新限制，限制本身不在调用方的引用白名单中。"""

            async def select(self, query, passages):
                await engine.publish(access, Revision(guard, 0, "rule"))
                return None

        engine.recall_strategy = RecallPipeline(
            [LexicalRetriever(self.store)], delivery_filters=[PublishRestriction()],
        )
        trace = RecallTrace(composition=True)
        hits = await engine.recall(access, "project", 100, allowed_refs=frozenset({source.ref}), trace=trace)
        self.assertEqual(await self.store.restriction_refs(access), (guard.ref,))
        self.assertEqual(hits, ())
        decision, = trace.composition
        self.assertEqual(decision.reason, "selected")
        self.assertIs(decision.delivered, False)

    async def test_model_passages_select_only_prior_spans_and_skip_live_sources(self):
        import json
        from unittest.mock import AsyncMock
        from best_memory import RecallTrace, SourceQuery
        from best_memory.plugins.retrieval.passages import (
            InvalidPassageID, LinkedPassageConfig, LinkedPassageFilter, ModelPassageConfig, ModelPassageFilter,
        )
        from best_memory.ports import Model

        self.engine.eager_processors = ()
        source = self.source(self.a, "hidden\natlas cobalt\ncobalt jade\nhidden")
        await self.engine.observe(self.access, self.a, [source], wait_for=WaitFor.INDEXED)
        model = AsyncMock(spec=Model)
        model.complete_json.return_value = {"ids": [1]}
        self.engine.recall_strategy.passage_filters = (
            LinkedPassageFilter(LinkedPassageConfig(anchors=1, links=1)),
            ModelPassageFilter(ModelPassageConfig(), model),
        )
        hit, = await self.engine.recall(self.access, "atlas", 100)
        self.assertEqual(hit.text, "cobalt jade")
        payload = json.loads(model.complete_json.await_args.args[1])
        self.assertEqual([p["text"] for p in payload["passages"]], ["atlas cobalt", "cobalt jade"])
        model.complete_json.return_value = {"ids": [-1]}
        with self.assertRaises(InvalidPassageID):
            await self.engine.recall(self.access, "atlas", 100)
        model.reset_mock()
        self.engine.recall_strategy.delivery_filters = (ModelPassageFilter(ModelPassageConfig(), model),)
        trace = RecallTrace()
        live = SourceQuery(self.a, "dynamic")
        hits = await self.engine.recall(self.access, "secret", 100, source_queries=(live,), trace=trace)
        self.assertTrue(any(hit.request_only for hit in hits))
        self.assertEqual(trace.stages.count(("model_filter_skipped", 1)), 2)
        model.complete_json.assert_not_awaited()
        self.engine.recall_strategy.delivery_filters = ()
        trace = RecallTrace()
        self.engine.recall_strategy.passage_filters = (
            LinkedPassageFilter(LinkedPassageConfig(), anchor_filter=ModelPassageFilter(ModelPassageConfig(), model)),
        )
        await self.engine.recall(self.access, "secret", 100, source_queries=(live,), trace=trace)
        self.assertIn(("model_filter_skipped", 1), trace.stages)
        trace = RecallTrace()
        self.engine.recall_strategy.passage_filters = (ModelPassageFilter(ModelPassageConfig(max_chars=1), model),)
        hits = await self.engine.recall(self.access, "atlas", 100, trace=trace)
        self.assertTrue(hits)
        self.assertIn(("passage_filter_abstained", 1), trace.stages)
        self.assertNotIn(("model_filter_skipped", 1), trace.stages)
        model.complete_json.assert_not_awaited()

    async def test_model_passage_deadline_keeps_the_previous_complete_selection(self):
        from asyncio import Event
        from unittest.mock import AsyncMock
        from best_memory.plugins.retrieval.passages import (
            LinkedPassageConfig, LinkedPassageFilter, ModelPassageConfig, ModelPassageFilter,
        )
        from best_memory.ports import Model

        self.engine.eager_processors = ()
        source = self.source(self.a, "hidden\natlas cobalt\ncobalt jade\nhidden")
        await self.engine.observe(self.access, self.a, [source], wait_for=WaitFor.INDEXED)
        linked = LinkedPassageFilter(LinkedPassageConfig(anchors=1, links=1))
        self.engine.recall_strategy.passage_filters = (linked,)
        (original,) = await self.engine.recall(self.access, "atlas", 100)
        self.assertEqual(original.text, "atlas cobalt\n…\ncobalt jade")

        model = AsyncMock(spec=Model)

        async def choose(system, prompt, *, schema):
            first = schema["properties"]["ids"]["items"]["minimum"]
            if first == 0:
                return {"ids": [0]}
            await Event().wait()

        model.complete_json.side_effect = choose
        selector = ModelPassageFilter(
            ModelPassageConfig(max_items_per_batch=1, max_batches=2, timeout_seconds=0.02), model,
        )
        self.engine.recall_strategy.passage_filters = (linked, selector)
        trace = RecallTrace()
        self.assertEqual(await self.engine.recall(self.access, "atlas", 100, trace=trace), (original,))
        self.assertEqual(model.complete_json.await_count, 2)
        self.assertIn(("passage_filter_abstained", 1), trace.stages)

        model.complete_json.side_effect = TimeoutError("Model transport timed out")
        with self.assertRaisesRegex(TimeoutError, "Model transport timed out"):
            await self.engine.recall(self.access, "atlas", 100)

    async def test_cross_encoder_shortlists_only_available_passages_within_its_scoring_capacity(self):
        from asyncio import Event
        from unittest.mock import AsyncMock

        from best_memory.models import TextChunk, TextSpan
        from best_memory.plugins.retrieval.passages import (
            CrossEncoderPassageConfig, CrossEncoderPassageFilter, LinkedPassageConfig, LinkedPassageFilter,
        )
        from best_memory.ports import PairScorer

        self.engine.eager_processors = ()
        source = self.source(self.a, "hidden\natlas cobalt\ncobalt jade\nhidden")
        await self.engine.observe(self.access, self.a, [source], wait_for=WaitFor.INDEXED)
        scorer = AsyncMock(spec=PairScorer)
        scorer.score.return_value = [0.2, 0.8]
        linked = LinkedPassageFilter(LinkedPassageConfig(anchors=1, links=1))
        self.engine.recall_strategy.passage_filters = (linked, CrossEncoderPassageFilter(
            CrossEncoderPassageConfig(max_pairs=2, max_passages=1), scorer,
        ))
        hit, = await self.engine.recall(self.access, "atlas", 100)
        self.assertEqual(hit.text, "cobalt jade")
        scorer.score.assert_awaited_once_with("atlas", ["atlas cobalt", "cobalt jade"])

        scorer.reset_mock()
        self.engine.recall_strategy.passage_filters = (linked,)
        baseline = await self.engine.recall(self.access, "atlas", 100)
        self.engine.recall_strategy.passage_filters = (linked, CrossEncoderPassageFilter(
            CrossEncoderPassageConfig(max_pairs=1, max_passages=1), scorer,
        ))
        self.assertEqual(await self.engine.recall(self.access, "atlas", 100), baseline)
        scorer.score.assert_not_awaited()

        limited = CrossEncoderPassageFilter(
            CrossEncoderPassageConfig(max_pairs=2, max_passages=1, overflow_prefilter=True), scorer,
        )
        passages = {source.ref: (TextChunk(0, 11, "cobalt jade"), TextChunk(12, 18, "hidden"),
                                 TextChunk(19, 31, "atlas cobalt"))}
        self.assertEqual(await limited.select("atlas", passages), {source.ref: (TextSpan(19, 31),)})
        scorer.score.assert_awaited_once_with("atlas", ["cobalt jade", "atlas cobalt"])

        cancelled = Event()

        async def slow_score(query, passages):
            try:
                await Event().wait()
            finally:
                cancelled.set()

        self.engine.recall_strategy.passage_filters = (linked, CrossEncoderPassageFilter(
            CrossEncoderPassageConfig(max_pairs=2, max_passages=1, timeout_seconds=0.01), scorer,
        ))
        scorer.score.side_effect = slow_score
        self.assertEqual(await self.engine.recall(self.access, "atlas", 100), baseline)
        self.assertTrue(cancelled.is_set())
        scorer.score.side_effect = TimeoutError("Scorer timeout")
        with self.assertRaisesRegex(TimeoutError, "Scorer timeout"):
            await self.engine.recall(self.access, "atlas", 100)

    async def test_live_source_blocks_model_ranking_and_span_scoring_only_in_its_own_request(self):
        from unittest.mock import AsyncMock
        from best_memory import RecallTrace, SourceQuery
        from best_memory.plugins.retrieval.model_retrieval import ModelEvidenceRanker
        from best_memory.plugins.retrieval.ranking import CrossEncoderRanker
        from best_memory.plugins.retrieval.spans import CrossEncoderSpanSelector
        from best_memory.plugins.retrieval.chunking import SlidingTextChunker
        from best_memory.ports import Model, PairScorer

        pipeline = self.engine.recall_strategy
        self.engine.eager_processors = ()
        self.index.max_chunks_per_ref = 3
        pipeline.chunker = SlidingTextChunker(max_chars=5, overlap=0)
        source = self.source(self.a, "PDF  HTML PDF")
        await self.engine.observe(self.access, self.a, [source], wait_for=WaitFor.INDEXED)
        scorer = AsyncMock(spec=PairScorer)
        scorer.score.side_effect = lambda query, texts: [1.0] * len(texts)
        pipeline.span_selector = CrossEncoderSpanSelector(scorer)
        pipeline.ranker = CrossEncoderRanker(scorer, context_store=self.store)
        trace = RecallTrace()
        live = (SourceQuery(self.a, "dynamic"),)
        hits = await self.engine.recall(self.access, "PDF", 100, source_queries=live, trace=trace)
        self.assertTrue(any(item.request_only for item in hits))
        self.assertIn(source.ref, {item.ref for item in hits})
        self.assertIn(("model_selector_skipped", 1), trace.stages)
        scorer.score.assert_not_awaited()
        await self.engine.recall(self.access, "PDF", 100)
        self.assertEqual(scorer.score.await_count, 2)

        model = AsyncMock(spec=Model)
        pipeline.rerank_eligible_subset = True
        pipeline.ranker = ModelEvidenceRanker(model, include_unranked=False)
        self.assertEqual(await self.engine.recall(self.access, "PDF", 100, source_queries=live), ())
        model.complete_json.assert_not_awaited()

    async def test_mixed_recall_reranks_only_model_eligible_slots(self):
        from unittest.mock import AsyncMock
        from best_memory import RecallTrace
        from best_memory.plugins.retrieval.composition_policy import CoverageCompositionConfig, CoverageCompositionPolicy
        from best_memory.plugins.retrieval.passages import CrossEncoderPassageConfig, CrossEncoderPassageFilter
        from best_memory.plugins.retrieval.ranking import CrossEncoderRanker
        from best_memory.ports import PairScorer

        pipeline = self.engine.recall_strategy
        self.engine.eager_processors = ()
        await self.engine.observe(self.access, self.a, [
            self.source(self.a, "PDF short", id="short"),
            self.source(self.a, "PDF PDF candidate", id="long"),
        ], wait_for=WaitFor.INDEXED)
        scorer = AsyncMock(spec=PairScorer)
        pipeline.ranker = CrossEncoderRanker(scorer, context_store=self.store)
        live = (SourceQuery(self.a, "dynamic"),)
        first = await self.engine.recall(self.access, "PDF", 100, source_queries=live)
        scorer.score.assert_not_awaited()
        protected, = (i for i, item in enumerate(first) if item.request_only)
        direct = [item.text for item in first if not item.request_only]
        self.assertEqual(len(direct), 2)
        scorer.score.side_effect = lambda query, texts: [float(text.endswith(direct[1])) for text in texts]
        pipeline.rerank_eligible_subset = True
        passage_scorer = AsyncMock(spec=PairScorer)
        pipeline.composition_policy = CoverageCompositionPolicy(
            CoverageCompositionConfig(min_source_chars=5, skip_source_rerank=True),
            pipeline.composer,
            filters=(CrossEncoderPassageFilter(CrossEncoderPassageConfig(), passage_scorer),),
        )
        focused = {"evidence_coverage": "focused"}
        trace = RecallTrace()
        hits = await self.engine.recall(self.access, "PDF", 100, source_queries=live, trace=trace, attributes=focused)
        scorer.score.assert_awaited_once()
        passage_scorer.score.assert_not_awaited()
        payload = scorer.score.await_args.args[1]
        self.assertEqual([text.splitlines()[-1] for text in payload], direct)
        self.assertEqual([item.text for item in hits if not item.request_only], direct[::-1])
        self.assertTrue(hits[protected].request_only)
        self.assertIn(("model_ranker_protected", 1), trace.stages)

        async def revoke_during_ranking(query, texts):
            self.dynamic.allowed = False
            return [1.0] * len(texts)

        scorer.score.side_effect = revoke_during_ranking
        verified = await self.engine.recall(self.access, "PDF", 100, source_queries=live)
        self.assertCountEqual([item.text for item in verified], direct)

    async def test_session_filter_keeps_other_positions_and_maps_ids_to_approved_slices(self):
        import json
        from unittest.mock import AsyncMock
        from best_memory.models import TextChunk
        from best_memory.plugins.retrieval.passages import ModelPassageConfig, ModelPassageFilter
        from best_memory.plugins.retrieval.session import SessionOrderedFilter
        from best_memory.ports import Model

        sources = [
            replace(self.source(self.a, "prefix " + name, id=name), locator=locator)
            for name, locator in [
                ("last", {"session": "s", "ordinal": 5}),
                ("other", {"session": "t", "ordinal": 0}),
                ("unknown", {}),
                ("first", {"session": "s", "ordinal": 1}),
            ]
        ]
        await self.engine.observe(self.access, self.a, sources)
        model = AsyncMock(spec=Model)
        model.complete_json.return_value = {"ids": [1]}
        policy = SessionOrderedFilter(self.engine.store, ModelPassageFilter(ModelPassageConfig(), model))
        self.assertTrue(policy.uses_model)
        passages = {s.ref: (TextChunk(7, len(s.text), s.text[7:]),) for s in sources}
        passages[sources[3].ref] += (TextChunk(0, 6, "prefix"),)
        chosen = await policy.select("query", passages)
        payload = json.loads(model.complete_json.await_args.args[1])
        self.assertEqual([p["text"] for p in payload["passages"]], ["prefix", "first", "other", "unknown", "last"])
        self.assertEqual(chosen, {sources[3].ref: (TextSpan(7, 12),)})

        # 只接收同一会话的直接后继。另一会话的 0、同会话但不连续的 5 均不相邻。
        neighbor = replace(self.source(self.a, "prefix next", id="next"), locator={"session": "s", "ordinal": 2})
        following = replace(self.source(self.a, "prefix more", id="more"), locator={"session": "s", "ordinal": 3})
        await self.engine.observe(self.access, self.a, [neighbor, following])
        passages[neighbor.ref] = (TextChunk(7, 11, "next"),)
        passages[following.ref] = (TextChunk(7, 11, "more"),)
        expanded = SessionOrderedFilter(self.engine.store, policy.delegate, context="neighbors")
        self.assertEqual(await expanded.select("query", passages), {**chosen, neighbor.ref: (TextSpan(7, 11),)})
        # 即使同名会话也不能把另一个空间的候选当作前后文。
        foreign = replace(self.source(self.b, "private", id="foreign"), locator={"session": "s", "ordinal": 4})
        await self.engine.observe(self.access, self.b, [foreign])
        passages[foreign.ref] = (TextChunk(0, 7, "private"),)
        session = SessionOrderedFilter(self.engine.store, policy.delegate, context="session")
        self.assertEqual(await session.select("query", passages), {
            **chosen, neighbor.ref: (TextSpan(7, 11),), following.ref: (TextSpan(7, 11),),
            sources[0].ref: (TextSpan(7, 11),),
        })
        model.complete_json.return_value = {"ids": []}
        self.assertEqual(await session.select("query", passages), {})
        model.complete_json.return_value = {"ids": [1, 4]}
        self.assertEqual(await expanded.select("query", passages), {
            **chosen, neighbor.ref: (TextSpan(7, 11),), following.ref: (TextSpan(7, 11),),
        })

    async def test_span_context_preserves_tight_budget_and_clips_to_authorized_source(self):
        from best_memory import Candidate
        from best_memory.plugins.retrieval.pipeline import RecallPipeline
        from best_memory.ports import Retriever

        self.engine.processors.clear()
        self.engine.eager_processors = ()
        leading = self.source(self.a, "PDF--middle", id="leading")
        trailing = self.source(self.a, "left--PDF", id="trailing")
        outside = self.source(self.b, "PDF outside", id="outside")
        await self.engine.observe(self.access, self.a, [leading, trailing], wait_for=WaitFor.ACCEPTED)
        await self.engine.observe(self.access, self.b, [outside], wait_for=WaitFor.ACCEPTED)

        class MatchedSpans(Retriever):
            async def search(self, access, query, limit):
                return [
                    Candidate(outside.ref, 3, "test", (TextSpan(0, 3),)),
                    Candidate(leading.ref, 2, "test", (TextSpan(0, 3),)),
                    Candidate(trailing.ref, 1, "test", (TextSpan(6, 9),)),
                ]

        self.engine.recall_strategy = RecallPipeline((MatchedSpans(),), span_context_chars=2)
        allowed = frozenset({leading.ref, trailing.ref})
        tight = await self.engine.recall(self.access, "PDF", 6, limit=2, allowed_refs=allowed)
        self.assertEqual([(item.ref, item.text) for item in tight], [(leading.ref, "PDF"), (trailing.ref, "PDF")])
        formatted = await self.engine.recall(
            self.access, "PDF", 9, limit=2, allowed_refs=allowed, overhead=lambda item, i: 1 + i,
        )
        self.assertEqual(formatted, tight)
        wider = await self.engine.recall(self.access, "PDF", 10, limit=2, allowed_refs=allowed)
        self.assertEqual([(item.ref, item.text, item.spans) for item in wider], [
            (leading.ref, "PDF--", (TextSpan(0, 5),)),
            (trailing.ref, "--PDF", (TextSpan(4, 9),)),
        ])

    async def test_span_context_limits_expansion_to_the_anchor_sentence(self):
        from best_memory import Candidate
        from best_memory.plugins.retrieval.spans import AllSpansSelector, SentenceSpanContext
        from best_memory.ports import Retriever, SpanContext

        source = self.source(self.a, "旧说明。 2. Store PDF today. Next note.")
        await self.engine.observe(self.access, self.a, [source])

        class LocatedPDF(Retriever):
            async def search(self, access, query, limit):
                start = source.text.index("PDF")
                return (Candidate(source.ref, 1, "test", (TextSpan(start, start + 3),)),)

        class InvalidContext(SpanContext):
            def narrow(self, window, anchor):
                return TextSpan(anchor.start_char + 1, anchor.end_char)

        self.engine.recall_strategy = RecallPipeline(
            (LocatedPDF(),), span_selector=AllSpansSelector(),
            span_context=SentenceSpanContext(), span_context_chars=64,
        )
        item, = await self.engine.recall(self.access, "PDF", 100)
        self.assertEqual(item.text, " 2. Store PDF today.")
        self.assertEqual(item.spans, (TextSpan(source.text.index(" 2."), source.text.index(" Next")),))
        self.engine.recall_strategy.span_context = InvalidContext()
        with self.assertRaisesRegex(ValueError, "unsupported range"):
            await self.engine.recall(self.access, "PDF", 100)

    def test_span_terms_require_complete_words_in_source_coordinates(self):
        text = "ßcat 茶 CAT catapult"
        self.assertEqual(terms(text, span=TextSpan(1, 14)), ["茶", "cat"])

    async def test_anchor_spans_preserve_revisions_without_double_counting_overlapping_windows(self):
        from best_memory import Candidate
        from best_memory.plugins.retrieval.spans import AnchorSpanSelector
        from best_memory.ports import Retriever

        source = self.source(self.a, "team team team / red old / red new")
        await self.engine.observe(self.access, self.a, [source], wait_for=WaitFor.ACCEPTED)

        class Matches(Retriever):
            """两个修订各自存在重叠窗口，不能使低频词变成高频词。"""

            async def search(self, access, query, limit):
                spans = (TextSpan(0, 14), TextSpan(17, 24), TextSpan(27, 34), TextSpan(16, 25), TextSpan(26, 34))
                return [Candidate(source.ref, 1, "dense", spans)]

        self.engine.recall_strategy = RecallPipeline((Matches(),), span_selector=AnchorSpanSelector())
        (hit,) = await self.engine.recall(self.access, "team red", 18, limit=1, overhead=lambda *_: 1)
        self.assertEqual(hit.text, "red old\n…\nred new")
        (semantic,) = await self.engine.recall(self.access, "color", 14, limit=1)
        self.assertEqual(semantic.text, "team team team")

    async def test_bm25_reuses_exact_indexed_terms_without_changing_source_ranking(self):
        from unittest.mock import patch

        from best_memory.plugins.retrieval.retrievers import LexicalRetriever

        indexed = self.source(self.a, "Straße 发票 发票。")
        unindexed = self.source(self.a, "STRASSE 发票和合规。", id="unindexed")
        outside = self.source(self.c, "发票 发票 发票。")
        for i, source in enumerate((indexed, unindexed, outside)):
            await self.store.observe(source, f"source-{i}", index_content=source != unindexed)
        lexical = LexicalRetriever(self.store)
        allowed = frozenset({indexed.ref, unindexed.ref, outside.ref})
        query = "STRASSE 发票"
        with patch.object(self.store, "indexed_source_terms", return_value={}):
            expected = await lexical.search_scoped(self.access, query, 10, allowed)
        self.assertEqual({item.ref for item in expected}, {indexed.ref, unindexed.ref})
        with patch.object(self.store, "source", wraps=self.store.source) as reads:
            self.assertEqual(await lexical.search_scoped(self.access, query, 10, allowed), expected)
            reads.assert_awaited_once_with(unindexed.ref)
        with patch.object(self.store, "source", wraps=self.store.source) as reads:
            self.assertEqual(await lexical.search(self.access, query, 10), expected)
            reads.assert_awaited_once_with(unindexed.ref)
        self.assertEqual(
            await self.store.indexed_source_terms(self.access, (indexed.ref, unindexed.ref, outside.ref)),
            {indexed.ref: " ".join(terms(indexed.text))},
        )
        revised = replace(indexed, ref=replace(indexed.ref, source_version="2"), text="已更正")
        await self.store.observe(revised, "revised")
        self.assertEqual(await self.store.indexed_source_terms(self.access, (indexed.ref,)), {})
        self.assertEqual(await self.store.indexed_source_terms(self.access, (revised.ref,)),
                         {revised.ref: " ".join(terms(revised.text))})
        self.assertEqual([item.ref for item in await lexical.search_scoped(self.access, query, 10, allowed)],
                         [unindexed.ref])

    async def test_scoped_candidates_keep_current_versions_in_storage_order(self):
        first = self.source(self.a, "earliest", id="a")
        later = self.source(self.a, "old version", id="z")
        updated = replace(later, ref=replace(later.ref, source_version="2"), text="updated")
        expired = self.source(self.b, "revoked", withdrawn=True)
        hidden = self.source(self.c, "outside")
        for i, item in enumerate((later, hidden, updated, expired, first)):
            await self.store.observe(item, f"source-{i}")
        note = MemoryRecord(MemoryRef(self.a, "summary", 1), "summary", "Note",
                            "user", "user", None, "known source", sources=(updated.ref,))
        await self.engine.publish(self.access, Revision(note, 0, "published"))

        wanted = frozenset({note.ref, later.ref, updated.ref, first.ref, hidden.ref, expired.ref})
        self.assertEqual(await self.store.candidates(self.access, allowed_refs=wanted),
                         (first.ref, updated.ref, note.ref))
        self.assertEqual(await self.store.candidates(self.access, allowed_refs=frozenset()), ())

    async def test_passage_scoring_localizes_a_rare_term_within_one_history(self):
        from best_memory.plugins.retrieval.retrievers import LexicalRetriever

        source = self.source(self.a, "team aa team bb team cc ruby dd ")
        await self.engine.observe(self.access, self.a, [source], wait_for=WaitFor.ACCEPTED)
        with self.assertRaises(ValueError):
            LexicalRetriever(self.store, scoring_unit="passage")
        for unit, start in (("document", 0), ("passage", 24)):
            lexical = LexicalRetriever(self.store, scoring_unit=unit, span_chars=8)
            self.engine.recall_strategy = RecallPipeline((lexical,))
            (hit,) = await self.engine.recall(self.access, "team ruby", 8, limit=1)
            self.assertEqual((hit.ref, hit.spans, hit.text),
                             (source.ref, (TextSpan(start, start + 8),), source.text[start:start + 8]))

    async def test_term_window_finds_a_word_across_grid_boundary_after_casefold(self):
        from best_memory.plugins.retrieval.localization import TermWindowLocator
        from best_memory.plugins.retrieval.retrievers import LexicalRetriever

        source = self.source(self.a, "ß....Saffron....")
        await self.engine.observe(self.access, self.a, [source], wait_for=WaitFor.ACCEPTED)
        lexical = LexicalRetriever(self.store, span_chars=9, locator=TermWindowLocator())
        self.engine.recall_strategy = RecallPipeline((lexical,))
        (hit,) = await self.engine.recall(self.access, "saffron", 9)
        self.assertEqual((hit.text, hit.spans), (".Saffron.", (TextSpan(4, 13),)))

    async def test_whole_first_falls_back_on_charged_size_without_widening_other_spans(self):
        from best_memory import Evidence
        from best_memory.plugins.retrieval.spans import WholeFirstSpanSelector
        from best_memory.text import project_spans

        sources = [self.source(self.a, text, id=str(i)) for i, text in enumerate(("abcde", "uvwxyz", "private"))]
        rows = [Evidence(s.ref, s.text, "", "", "", None, 3 - i) for i, s in enumerate(sources)]
        a, b, c = [item.ref for item in rows]
        windows = {a: (TextSpan(0, 2), TextSpan(0, 5)), b: (TextSpan(1, 3), TextSpan(0, 6)),
                   c: (TextSpan(0, 1), TextSpan(4, 5))}
        chosen = await WholeFirstSpanSelector().select(
            "", rows, windows, 11, 3, cost=lambda item, i: len(item.text) + int(i == 1),
        )
        self.assertEqual([project_spans(row, chosen[row.ref]).text for row in rows], ["abcde", "vw", "p"])

    async def test_extra_spans_count_only_new_complete_terms_across_retained_sources(self):
        from best_memory import Evidence
        from best_memory.plugins.retrieval.spans import SpanCoverageConfig, WholeFirstSpanSelector

        sources = [self.source(self.a, text, id=str(i)) for i, text in enumerate(
            ("red", "a...red", "b...bluebell", "blue", "blue"),
        )]
        rows = [Evidence(s.ref, s.text, "", "", "", None, 1) for s in sources]
        _, a, b, c, d = [item.ref for item in rows]
        first = TextSpan(0, 1)
        # 已交付的 red 不再重复。bluebell 的前缀不是独立命中，两个相邻窗口才能拼出 blue。
        windows = {a: (first, TextSpan(4, 7)), b: (first, TextSpan(4, 8)),
                   c: (first, TextSpan(1, 4)), d: (first, TextSpan(1, 4))}
        selector = WholeFirstSpanSelector(SpanCoverageConfig(require_new_terms=True))
        chosen = await selector.select("red blue", rows, windows, 20, 5, cost=lambda item, i: len(item.text))
        self.assertEqual(chosen, {a: (first,), b: (first,), c: windows[c], d: (first,)})

    async def test_compact_windows_require_a_real_budget_gain_and_never_expand_partial_only_hits(self):
        from best_memory import Evidence
        from best_memory.plugins.retrieval.spans import CompactSpanSelector

        sources = [self.source(self.a, text, id=str(i)) for i, text in enumerate(("abcdefg", "12", "34"))]
        rows = [Evidence(s.ref, s.text, "", "", "", None, 1) for s in sources]
        a, b, c = [item.ref for item in rows]
        window, full = TextSpan(1, 5), TextSpan(0, 7)
        options = {a: (window, full), b: (TextSpan(0, 2),)}
        selector = CompactSpanSelector()
        chosen = await selector.select("", rows, options, 4, 3, cost=lambda item, i: len(item.text))
        # 同分时按原序。前一项只留放不下的全文，预算组装器会跳过它。
        self.assertEqual(chosen[a], (full,))
        # 第二个位置需要额外格式字符，放弃窗口也无法增加交付条数。
        chosen = await selector.select("", rows, options, 4, 3, cost=lambda item, i: len(item.text) + i)
        self.assertEqual(chosen[a], (window,))
        options[c] = (TextSpan(1, 2),)
        chosen = await selector.select("", rows, options, 4, 3, cost=lambda item, i: len(item.text))
        self.assertEqual((chosen[a], chosen[c]), ((full,), options[c]))
        # 多交付两个片段却没有新增完整正文，保留原命中。
        options[b] = (TextSpan(0, 1),)
        chosen = await selector.select("", rows, options, 4, 3, cost=lambda item, i: len(item.text))
        self.assertEqual(chosen[a], (window,))

    async def test_term_window_keeps_distant_hits_that_fit_together(self):
        from best_memory.plugins.retrieval.localization import TermWindowLocator

        text = ".....cat...dog....."
        (span,) = TermWindowLocator().locate(text, {"cat": 1, "dog": 2}, width=9, overlap=0, limit=1)
        self.assertEqual(text[span.start_char:span.end_char], "cat...dog")

        # 大小写折叠可能扩展字符。跳过无关词后，仍按原文坐标返回完整命中。
        text = "other Straße suffix"
        spans = TermWindowLocator().locate(text, {"strasse": 1}, width=6, overlap=0, limit=1)
        self.assertEqual(spans, (TextSpan(6, 12),))

        # 首个重复词离开后第二次命中仍有效。文末窗口也能由词中心生成，同分时优先于仅贴边的窗口。
        first, last = TextSpan(4, 11), TextSpan(19, 26)
        for suffix, expected in (("", (last, first)), ("....", (first, last))):
            text = "cat cat dog ...... cat dog" + suffix
            spans = TermWindowLocator().locate(text, {"cat": 1, "dog": 2}, width=7, overlap=0, limit=2)
            self.assertEqual(spans, expected)

        # 第二个词的居中、贴边位置都与首窗冲突，但从剩余范围的第一格开始仍能完整覆盖它。
        for overlap in (0, 1):
            spans = TermWindowLocator().locate("...cat....dog............", {"cat": 2, "dog": 1},
                                               width=9, overlap=overlap, limit=2)
            self.assertEqual(spans, (TextSpan(0, 9), TextSpan(9 - overlap, 18 - overlap)))

    async def test_word_windows_keep_matches_and_respect_neighbor_overlap(self):
        from best_memory.plugins.retrieval.localization import WordWindowLocator

        # 初始窗口从前一个词内部开始。向右移动后仍须保留两个不同的查询词。
        text = "abcde cat  dog ..."
        locator = WordWindowLocator()
        (window,) = locator.locate(text, {"cat": 1, "dog": 1}, width=10, overlap=0, limit=1)
        self.assertEqual(text[window.start_char:window.end_char], " cat  dog ")
        # 单独提供第一段可右移一格，提供两段时不能超过一个字符的重叠量。
        text = ".cat ab cd dog..."
        spans = locator.locate(text, {"cat": 1, "dog": 1}, width=9, overlap=1, limit=2)
        self.assertEqual(spans, (TextSpan(0, 9), TextSpan(8, 17)))

    async def test_sentence_windows_keep_complete_matching_statements_within_width(self):
        from best_memory.plugins.retrieval.localization import SentenceWindowLocator

        text = "A historical note. The current shipping code is BLUE. Unrelated details follow."
        weights = {"blue": 1.0}
        locator = SentenceWindowLocator()
        (span,) = locator.locate(text, weights, width=38, overlap=0, limit=1)
        self.assertEqual(text[span.start_char:span.end_char].strip(), "The current shipping code is BLUE.")
        long_sentence = "abcde cat  dog waits near the building."
        (narrow,) = locator.locate(long_sentence, {"cat": 1, "dog": 1}, width=10, overlap=0, limit=1)
        self.assertEqual(long_sentence[narrow.start_char:narrow.end_char], " cat  dog ")

    async def test_lexical_windows_ignore_partial_terms_at_both_edges(self):
        from best_memory.plugins.retrieval.retrievers import LexicalRetriever

        source = self.source(self.a, ".....catapult...cat.....")
        await self.engine.observe(self.access, self.a, [source], wait_for=WaitFor.ACCEPTED)
        for unit in ("document", "passage"):
            lexical = LexicalRetriever(self.store, scoring_unit=unit, span_chars=8)
            (hit,) = await lexical.search(self.access, "cat", 1)
            self.assertEqual(hit.spans, (TextSpan(16, 24),))
            self.assertFalse(await lexical.search(self.access, "apult", 1))

    async def test_lexical_and_vector_hits_can_supply_distinct_intervals_from_one_source(self):
        from best_memory import Candidate
        from best_memory.plugins.retrieval.retrievers import LexicalRetriever
        from best_memory.plugins.retrieval.pipeline import RecallPipeline
        from best_memory.plugins.retrieval.fusion import ReciprocalRankFusion
        from best_memory.ports import Retriever

        self.engine.processors.clear()
        self.engine.eager_processors = ()
        source = self.source(self.a, "rare fox........knownowl")
        await self.engine.observe(self.access, self.a, [source], wait_for=WaitFor.ACCEPTED)

        class VectorMatch(Retriever):
            """返回词法查询没有直接命中的语义区间。"""

            async def search(self, access, query, limit):
                return [Candidate(source.ref, 1, "vector", (TextSpan(16, 24),))]

        self.engine.recall_strategy = RecallPipeline(
            (LexicalRetriever(self.engine.store, span_chars=8), VectorMatch()),
            fusion=ReciprocalRankFusion(merge_channel_spans=True),
        )
        (evidence,) = await self.engine.recall(self.access, "rare fox", 19, limit=1)
        self.assertEqual(evidence.ref, source.ref)
        self.assertEqual(evidence.spans, (TextSpan(0, 8), TextSpan(16, 24)))
        self.assertEqual(evidence.text, "rare fox\n…\nknownowl")

    async def test_whole_lexical_match_survives_vector_projection(self):
        from best_memory import Candidate
        from best_memory.plugins.retrieval.retrievers import SQLiteFTSRetriever
        from best_memory.ports import Retriever

        source = self.source(self.a, "quartz answer   unrelated second")
        await self.engine.observe(self.access, self.a, [source], wait_for=WaitFor.ACCEPTED)

        class Dense(Retriever):
            """语义首选片段不包含精确命中。"""

            async def search(self, access, query, limit):
                return [Candidate(source.ref, 1, "dense", (TextSpan(16, 32),))]

        self.engine.recall_strategy = RecallPipeline([SQLiteFTSRetriever(self.store), Dense()])
        (hit,) = await self.engine.recall(self.access, "quartz", 100)
        self.assertEqual(hit.text, source.text)
        (compact,) = await self.engine.recall(self.access, "quartz", len(source.text), overhead=lambda item, i: 4)
        self.assertEqual(compact.spans, (TextSpan(16, 32),))

        # 两条全文各自都能放下，合起来只能交付两条局部命中。
        from best_memory.plugins.retrieval.spans import CoverageSpanSelector

        other = self.source(self.a, "quartz companion", id="other")
        await self.engine.observe(self.access, self.a, [other], wait_for=WaitFor.ACCEPTED)
        self.engine.recall_strategy.span_selector = CoverageSpanSelector()
        hits = await self.engine.recall(self.access, "quartz", 32)
        self.assertEqual({hit.ref: hit.text for hit in hits}, {source.ref: "unrelated second", other.ref: other.text})

    async def test_span_reranking_selects_the_relevant_interval_within_the_same_budget(self):
        from best_memory import Candidate
        from best_memory.plugins.retrieval.spans import CrossEncoderSpanSelector
        from best_memory.plugins.retrieval.pipeline import RecallPipeline
        from best_memory.ports import PairScorer, Retriever

        self.engine.processors.clear()
        self.engine.eager_processors = ()
        source = self.source(self.a, "red cup--blue key")
        await self.engine.observe(self.access, self.a, [source], wait_for=WaitFor.ACCEPTED)

        class MatchedSpans(Retriever):
            async def search(self, access, query, limit):
                return [Candidate(source.ref, 1, "matched", (TextSpan(0, 7), TextSpan(9, 17)))]

        class KeyScorer(PairScorer):
            async def score(self, query, texts):
                return [float(query in text) for text in texts]

        self.engine.recall_strategy = RecallPipeline((MatchedSpans(),),
                                                     span_selector=CrossEncoderSpanSelector(KeyScorer()))
        (evidence,) = await self.engine.recall(self.access, "key", 8, limit=1)
        self.assertEqual(evidence.ref, source.ref)
        self.assertEqual(evidence.spans, (TextSpan(9, 17),))
        self.assertEqual(evidence.text, "blue key")
        (shorter,) = await self.engine.recall(self.access, "key", 10, limit=1, overhead=lambda item, i: 3)
        self.assertEqual(shorter.spans, (TextSpan(0, 7),))

    async def test_span_reranking_shares_pair_budget_across_sources(self):
        from best_memory import Candidate
        from best_memory.plugins.retrieval.spans import CrossEncoderSpanSelector
        from best_memory.plugins.retrieval.pipeline import RecallPipeline
        from best_memory.ports import PairScorer, Retriever

        first = self.source(self.a, "abcd", id="first")
        second = self.source(self.a, "xy", id="second")
        await self.engine.observe(self.access, self.a, [first, second], wait_for=WaitFor.ACCEPTED)

        class Letters(Retriever):
            """每个字符都代表一个可用的独立命中。"""

            async def search(self, access, query, limit):
                return [Candidate(s.ref, 1, "letters", tuple(TextSpan(i, i + 1) for i in range(len(s.text))))
                        for s in (first, second)]

        class Score(PairScorer):
            """记录实际消耗的打分对数。"""

            pairs = 0

            async def score(self, query, texts):
                self.pairs += len(texts)
                return [float(text in query) for text in texts]

        scorer = Score()
        self.engine.recall_strategy = RecallPipeline(
            (Letters(),), span_selector=CrossEncoderSpanSelector(scorer, max_pairs=4),
        )
        result = await self.engine.recall(self.access, "by", 2, limit=2)
        self.assertEqual({hit.ref: hit.text for hit in result}, {first.ref: "b", second.ref: "y"})
        self.assertLessEqual(scorer.pairs, 4)

    async def test_indexed_write_does_not_wait_for_later_accepted_sources(self):
        first = self.source(self.a, "PDF", id="first")
        later = self.source(self.a, "HTML", id="later")
        engine, access = self.engine, self.access
        late_receipts, encoded = [], []

        class ConcurrentWrite(FixedEmbedding):
            async def embed(self, texts):
                if not encoded:
                    late_receipts.extend(await engine.observe(access, later.ref.space, [later],
                                                              wait_for=WaitFor.ACCEPTED))
                encoded.extend(texts)
                return await super().embed(texts)

        engine.recall_strategy.embedding = ConcurrentWrite()
        receipt, = await engine.observe(access, self.a, [first], wait_for=WaitFor.INDEXED, processors=())
        first_progress = await engine.status(access, self.a, receipt.operation_id)
        late_progress = await engine.status(access, self.a, late_receipts[0].operation_id)
        self.assertTrue(first_progress.reached(self.index.consumer_id))
        self.assertFalse(late_progress.reached(self.index.consumer_id))
        self.assertEqual(encoded, ["PDF"])

        await engine.sync_index(access, self.a)
        late_progress = await engine.status(access, self.a, late_receipts[0].operation_id)
        self.assertTrue(late_progress.reached(self.index.consumer_id))
        self.assertEqual(encoded, ["PDF", "HTML"])

    async def test_contextual_chunker_indexes_metadata_without_changing_evidence(self):
        from best_memory.plugins.retrieval.chunking import ContextualChunker, SlidingTextChunker

        class RecordingEmbedding(FixedEmbedding):
            """记录索引编码器真正收到的文本。"""

            def __init__(self):
                self.inputs = []

            async def embed(self, texts):
                self.inputs.extend(texts)
                return await super().embed(texts)

        encoder = RecordingEmbedding()
        self.engine.recall_strategy.embedding = encoder
        self.engine.processors.clear()
        self.engine.eager_processors = ()
        self.engine.recall_strategy.chunker = ContextualChunker(SlidingTextChunker(max_chars=5, overlap=0))
        source = self.source(self.a, "HTML PDF")
        await self.engine.observe(self.access, self.a, [source], wait_for=WaitFor.INDEXED)
        self.assertEqual(
            encoder.inputs,
            [
                "Speaker: user\nTime: 2026-01-01T00:00:00+00:00\nHTML ",
                "Speaker: user\nTime: 2026-01-01T00:00:00+00:00\nPDF",
            ],
        )
        (item,) = await self.engine.recall(self.access, "PDF", 3)
        self.assertEqual((item.text, item.spans), ("PDF", (TextSpan(5, 8),)))

    async def test_persistent_restart_with_new_vector_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "memory.sqlite3"
            files = LocalMemoryFileStore(Path(tmp) / "files")
            model = FixedEmbedding()

            async def run_again(write):
                store = SQLiteSemanticStore(path)
                index = InMemoryVectorIndex()
                async with MemoryEngine(
                    store,
                    files=files,
                    providers=[InlineSourceProvider()],
                    connections=[SourceConnection("inline", "inline")],
                    processors={"episode": ReviewProcessor(EpisodeReviewer(store))},
                    eager_processors=("episode",),
                    recall_strategy=RecallPipeline([VectorRetriever(index, model)], vectors=index, embedding=model),
                    own_store=True,
                ) as engine:
                    if write:
                        await engine.observe(
                            self.access,
                            self.a,
                            [self.source(self.a, "PDF")],
                            wait_for=WaitFor.INDEXED,
                        )
                    else:
                        await engine.sync_index(self.access, self.a)
                    results = await engine.recall(self.access, "PDF", 1000)
                    self.assertTrue(any(result.text == "PDF" for result in results))
                    refs = [
                        ref
                        for ref in await store.candidates(self.access)
                        if isinstance(ref, MemoryRef)
                    ]
                    record = await store.record(refs[0])
                    self.assertIsNone(record.content)
                    self.assertIsNotNone(record.file_key)
                    self.assertEqual((await engine.read_evidence(self.access, refs[0])).text, "PDF")
                    from best_memory.plugins.retrieval.retrievers import LexicalRetriever

                    lexical = LexicalRetriever(store, files=engine.files, include_sources=False)
                    self.assertEqual([hit.ref for hit in await lexical.search(self.access, "PDF", 1)], refs)

            await run_again(True)
            await run_again(False)

    async def test_scene_repair_retries_when_a_retained_source_is_temporarily_unavailable(self):
        from unittest.mock import AsyncMock, patch

        from best_memory.plugins.formation.semantic_scenes import (
            SCENE, SCENE_ANCHOR, SemanticSceneRepairProcessor, scene_anchor,
        )

        engine, access, space = self.engine, self.access, self.a
        engine.connections["dynamic"] = SourceConnection(
            "dynamic", "dynamic", policy=SourcePolicy(recheck_access_on_use=True),
        )
        repair = SemanticSceneRepairProcessor()
        engine.processors["repair"] = repair
        sources = (
            self.source(space, self.dynamic.text, id="retained", connection="dynamic"),
            self.source(space, "outdated inline event", id="removed"),
        )
        await engine.observe(access, space, sources, wait_for=WaitFor.ACCEPTED)
        episodes = []
        for source in sources:
            event = MemoryRecord(MemoryRef(space, source.ref.source_id, 1), Layer.EPISODE,
                                 "Delivery", "user", "user", source.occurred_at, source.text, sources=(source.ref,))
            await engine.publish(access, Revision(event, 0, f"episode-{source.ref.source_id}"))
            episodes.append(event)
        scene = MemoryRecord(
            MemoryRef(space, "joint-scene", 1), SCENE, "Delivery", "user", "user", sources[0].occurred_at,
            "\n".join(row.content for row in episodes), parents=tuple(row.ref for row in episodes),
            claims=tuple(Claim(SCENE_ANCHOR, scene_anchor(ref)) for row in episodes for ref in (row.ref, *row.sources)),
        )
        await engine.publish(access, Revision(scene, 0, "combined-scene"))
        await engine.run_processor(access, space, "repair")
        previous = await self.store.offset(space, repair.consumer_id("repair"))
        removed = replace(sources[1], ref=replace(sources[1].ref, source_version="2"), text=None, withdrawn=True)
        await engine.observe(access, space, [removed], wait_for=WaitFor.ACCEPTED)

        unavailable = AsyncMock(return_value=[SourceReadResult(sources[0].ref, ReadStatus.UNAVAILABLE)])
        with patch.object(self.dynamic, "read_many", unavailable):
            self.assertIsNone(await engine.read_evidence(access, episodes[0].ref))
            with self.assertRaisesRegex(RuntimeError, "Source unavailable for processing"):
                await engine.run_processor(access, space, "repair")
            self.assertEqual(await self.store.offset(space, repair.consumer_id("repair")), previous)
            self.assertEqual(await self.store.current(scene.ref), scene.ref)

        repaired, = await engine.run_processor(access, space, "repair")
        saved = await self.store.record(repaired.ref)
        self.assertEqual(saved.parents, (episodes[0].ref,))
        self.assertEqual((await engine.read_evidence(access, saved.ref)).text, self.dynamic.text)
        self.assertFalse(await engine.run_processor(access, space, "repair"))

    async def test_dynamic_index_checks_live_permission(self):
        from best_memory import RecallTrace

        self.engine.connections["dynamic"] = SourceConnection(
            "dynamic",
            "dynamic",
            policy=SourcePolicy(
                persist_content=False,
                index_content=True,
                persist_derivations=False,
                recheck_access_on_use=True,
            ),
        )
        source = self.source(self.a, self.dynamic.text, connection="dynamic")
        await self.engine.observe(self.access, self.a, [source], wait_for=WaitFor.INDEXED)
        self.assertIsNone((await self.store.source(source.ref)).text)
        direct = await self.engine.read_evidence(self.access, source.ref)
        self.assertEqual((direct.ref, direct.text, direct.request_only), (source.ref, self.dynamic.text, True))
        trace = RecallTrace()
        hits = await self.engine.recall(self.access, "dynamic", 1000, trace=trace)
        matched, = (item for item in hits if item.ref == source.ref)
        self.assertTrue(matched.request_only)
        self.assertTrue(trace.has_request_only_candidates)
        self.dynamic.allowed = False
        self.assertFalse(await self.engine.recall(self.access, "dynamic", 1000))

    async def test_vector_index_retries_unavailable_external_sources_and_their_derivations(self):
        from unittest.mock import patch

        engine, access, space = self.engine, self.access, self.a
        index = self.index
        engine.connections["dynamic"] = SourceConnection(
            "dynamic", "dynamic", policy=SourcePolicy(persist_content=False, recheck_access_on_use=True),
        )
        engine.connections["unindexed"] = SourceConnection(
            "unindexed", "dynamic",
            policy=SourcePolicy(persist_content=False, index_content=False, recheck_access_on_use=True),
        )
        source = self.source(space, None, id="indexed", connection="dynamic")
        blocked = self.source(space, None, id="blocked", connection="unindexed")
        await engine.observe(access, space, (source, blocked), wait_for=WaitFor.ACCEPTED)
        episode = MemoryRecord(MemoryRef(space, "external-episode", 1), Layer.EPISODE, "External",
                               "user", "user", None, "PDF report template", sources=(source.ref,))
        await engine.publish(access, Revision(episode, 0, "external-episode"))
        private = MemoryRecord(MemoryRef(space, "mixed-episode", 1), Layer.EPISODE, "Mixed",
                               "user", "user", None, "HTML report template",
                               sources=(blocked.ref,), parents=(episode.ref,))
        last = await engine.publish(access, Revision(private, 0, "mixed-episode"))
        read = self.dynamic.read_many

        async def unavailable(connection, rows, scope):
            return [SourceReadResult(row.ref, ReadStatus.UNAVAILABLE) for row in rows]

        async def only_indexable_recovered(connection, rows, scope):
            self.assertEqual(connection.connection_id, "dynamic")
            return await read(connection, rows, scope)

        with patch.object(self.dynamic, "read_many", side_effect=unavailable):
            with self.assertRaisesRegex(RuntimeError, "Source unavailable for processing"):
                await engine.sync_index(access, space)
            self.assertEqual(await self.store.offset(space, index.consumer_id), 0)
            self.assertFalse(index.rows)
            self.assertIsNone(await engine.read_evidence(access, episode.ref))

        with patch.object(self.dynamic, "read_many", side_effect=only_indexable_recovered):
            await engine.sync_index(access, space)
        self.assertEqual(await self.store.offset(space, index.consumer_id), last.seq)
        self.assertEqual({ref for ref, _ in index.rows}, {source.ref, episode.ref})

        scene = MemoryRecord(MemoryRef(space, "external-scene", 1), "semantic_scene", "External",
                             "user", "user", None, "Report format is PDF", parents=(episode.ref,))
        next_receipt = await engine.publish(access, Revision(scene, 0, "external-scene"))
        before = index.rows.copy()
        with patch.object(self.dynamic, "read_many", side_effect=unavailable):
            with self.assertRaisesRegex(RuntimeError, "Source unavailable for processing"):
                await engine.sync_index(access, space)
            self.assertEqual(await self.store.offset(space, index.consumer_id), last.seq)
            self.assertEqual(index.rows, before)

        with patch.object(self.dynamic, "read_many", side_effect=only_indexable_recovered):
            await engine.sync_index(access, space)
        self.assertEqual(await self.store.offset(space, index.consumer_id), next_receipt.seq)
        self.assertEqual({ref for ref, _ in index.rows}, {source.ref, episode.ref, scene.ref})

        # 内联版本没有正文时，同一版本不会在后续重读中获得正文。
        metadata = self.source(space, None, id="metadata-only")
        metadata_receipt, = await engine.observe(access, space, (metadata,), wait_for=WaitFor.INDEXED)
        self.assertEqual(await self.store.offset(space, index.consumer_id), metadata_receipt.seq)
        self.assertNotIn((metadata.ref, 0), index.rows)

    async def test_source_rechecks_batch_without_mixing_scopes_or_versions(self):
        connection = self.engine.connections["dynamic"]
        self.engine.connections["other-dynamic"] = replace(connection, connection_id="other-dynamic")
        kept, denied, changed, removed = (
            self.source(self.a, None, id=name, connection="dynamic")
            for name in ("kept", "denied", "changed", "removed")
        )
        other_connection = self.source(self.a, None, connection="other-dynamic")
        other_space = self.source(self.b, None, connection="dynamic")
        initial = (kept, denied, changed, removed, other_connection, other_space)
        await self.engine.observe(self.access, self.a, initial[:-1], wait_for=WaitFor.ACCEPTED)
        await self.engine.observe(self.access, self.b, [other_space], wait_for=WaitFor.ACCEPTED)
        read = self.dynamic.read_many
        calls = []

        async def reread(connection, rows, access):
            refs = tuple(row.ref for row in rows)
            calls.append((connection.connection_id, access, refs))
            result = await read(connection, rows, access)
            if len(calls) > 3:
                if refs == (other_space.ref,):
                    withdrawn = replace(removed, ref=replace(removed.ref, source_version="2"), withdrawn=True)
                    await self.engine.observe(self.access, self.a, [withdrawn], wait_for=WaitFor.ACCEPTED)
                result = [
                    SourceReadResult(item.ref, ReadStatus.DENIED) if item.ref == denied.ref else
                    replace(item, actual_version="2") if item.ref == changed.ref else item
                    for item in reversed(result)
                ]
            return result

        self.dynamic.read_many = reread
        delivered = await self.engine.read_evidence_batch(self.access, [row.ref for row in initial])
        self.assertEqual([row.ref for row in delivered], [kept.ref, other_connection.ref, other_space.ref])
        expected_pass = [
            ("dynamic", self.access.narrow((self.a,)), tuple(row.ref for row in initial[:4])),
            ("other-dynamic", self.access.narrow((self.a,)), (other_connection.ref,)),
            ("dynamic", self.access.narrow((self.b,)), (other_space.ref,)),
        ]
        self.assertEqual(calls, expected_pass * 2)

    async def test_source_withdrawn_during_initial_batch_does_not_reach_ranker(self):
        from best_memory import Candidate
        from best_memory.ports import Ranker, Retriever

        removed = self.source(self.a, None, id="removed", connection="dynamic")
        retained = self.source(self.b, None, id="retained", connection="dynamic")
        for source in (removed, retained):
            await self.engine.observe(self.access, source.ref.space, [source], wait_for=WaitFor.ACCEPTED)
        engine, access = self.engine, self.access
        read = self.dynamic.read_many
        withdrawn = replace(removed, ref=replace(removed.ref, source_version="2"), withdrawn=True)
        changed = False
        ranked = []

        class FixedCandidates(Retriever):
            async def search(self, access, query, limit):
                return [Candidate(removed.ref, 1.0, "test"), Candidate(retained.ref, 0.5, "test")]

        class CheckInput(Ranker):
            async def rank(self, query, candidates, budget):
                ranked.extend(item.ref for item in candidates)
                return candidates

        async def withdraw_on_other_read(connection, rows, scope):
            nonlocal changed
            if rows[0].ref == retained.ref and not changed:
                changed = True
                await engine.observe(access, removed.ref.space, [withdrawn], wait_for=WaitFor.ACCEPTED)
            return await read(connection, rows, scope)

        self.dynamic.read_many = withdraw_on_other_read
        engine.recall_strategy = RecallPipeline([FixedCandidates()], ranker=CheckInput())
        delivered = await engine.recall(access, "dynamic", 1000)
        self.assertEqual(ranked, [retained.ref])
        self.assertEqual([item.ref for item in delivered], ranked)

    async def test_historical_recall_respects_withdrawal_during_ranking(self):
        from best_memory.ports import Ranker

        engine, access, space = self.engine, self.access, self.a
        source = self.source(space, "PDF")
        revised = self.source(space, "HTML", "2")
        withdrawn = self.source(space, None, "withdrawal", withdrawn=True)
        restored = self.source(space, "CSV", "new")
        await engine.observe(access, space, [source], wait_for=WaitFor.INDEXED)
        await engine.observe(access, space, [revised], wait_for=WaitFor.ACCEPTED)
        self.assertEqual((await self.store.resolve_active(access, (source.ref,), historical=True)), (source.ref,))
        self.assertEqual(await self.store.resolve_active(access, (source.ref,)), ())
        self.assertIsNone(await self.store.source(source.ref, current_only=True))
        self.assertEqual(await self.store.source(revised.ref, current_only=True), revised)
        self.assertEqual(await self.store.source(source.ref), source)

        old_episode, = (change.object_ref for change in await self.store.changes(space, 0, 20)
                        if isinstance(change.object_ref, MemoryRef))
        self.assertIsNotNone(await engine.read_evidence(access, old_episode, historical=True))

        class Withdraw(Ranker):
            """排序期间先撤回旧来源，再登记一个新的版本。"""

            async def rank(self, query, candidates, budget):
                assert {item.ref for item in candidates} == {old_episode, source.ref}
                await engine.observe(
                    access, space, [withdrawn, restored], wait_for=WaitFor.ACCEPTED,
                    expected_previous_versions={restored.ref: withdrawn.ref.source_version},
                )
                return candidates

        engine.recall_strategy.ranker = Withdraw()
        self.assertEqual(await engine.recall(access, "PDF", 1000, historical=True), ())
        self.assertIsNone(await self.store.source(withdrawn.ref, current_only=True))
        for ref in (source.ref, revised.ref, old_episode):
            self.assertIsNone(await engine.read_evidence(access, ref, historical=True))
        post_restore = self.source(space, "XML", "a-later-edit")
        await engine.observe(access, space, [post_restore], wait_for=WaitFor.ACCEPTED)
        restored_evidence = await engine.read_evidence(access, restored.ref, historical=True)
        self.assertEqual(restored_evidence.text, "CSV")

    async def test_active_resolution_across_batches_keeps_order_and_exact_versions(self):
        old = self.source(self.a, "PDF", version="01")
        current = self.source(self.a, "HTML", version="1")
        private = self.source(self.b, "PDF")
        transient = self.source(self.a, "Unregistered", id="temporary")
        for source in (old, current, private):
            await self.engine.observe(self.access, source.ref.space, [source], wait_for=WaitFor.ACCEPTED)
        record = MemoryRecord(
            MemoryRef(self.a, "working-note", 1), Layer.KNOWLEDGE, "Formats", "user", "user", None, "HTML",
            sources=(current.ref,),
        )
        await self.engine.publish(self.access, Revision(record, 0, "formats"))
        scope = self.access.narrow((self.a,))
        external = frozenset({transient.ref, current.ref})
        repeats = (old.ref,) * 129
        refs = (record.ref, private.ref, *repeats, transient.ref, current.ref, record.ref)
        self.assertEqual(await self.store.resolve_active(scope, refs, unregistered=external),
                         (record.ref, transient.ref, record.ref))
        self.assertEqual(await self.store.resolve_active(scope, refs, historical=True, unregistered=external),
                         (record.ref, *repeats, transient.ref, record.ref))
        withdrawn = replace(record, ref=replace(record.ref, version=2), withdrawn=True, content=None, sources=())
        await self.engine.publish(self.access, Revision(withdrawn, 1, "withdraw-formats"))
        self.assertEqual(await self.store.resolve_active(scope, refs, historical=True, unregistered=external),
                         (*repeats, transient.ref))
        republished = replace(record, ref=replace(record.ref, version=3), content="CSV")
        await self.engine.publish(self.access, Revision(republished, 2, "republish-formats"))
        self.assertEqual(await self.store.resolve_active(
            scope, (*refs, republished.ref), historical=True, unregistered=external,
        ), (*repeats, transient.ref, republished.ref))
        self.assertIsNone(await self.engine.read_evidence(self.access, record.ref, historical=True))
        self.assertEqual((await self.engine.read_evidence(self.access, republished.ref)).text, "CSV")

    async def test_stored_source_revoked_during_ranking(self):
        from best_memory.ports import Ranker

        provider = self.dynamic

        class Revoke(Ranker):
            """候选已回读，外部授权在排序期间失效。"""

            async def rank(self, query, candidates, budget):
                assert candidates
                provider.allowed = False
                return sorted(candidates, key=lambda item: item.ref != source.ref)

        self.engine.connections["dynamic"] = SourceConnection(
            "dynamic", "dynamic", policy=SourcePolicy(
                persist_content=False, persist_derivations=False, recheck_access_on_use=True,
            ),
        )
        source = self.source(self.a, None, connection="dynamic")
        await self.engine.observe(self.access, self.a, [source], wait_for=WaitFor.INDEXED)
        self.engine.recall_strategy.ranker = Revoke()
        self.assertEqual(await self.engine.recall(self.access, "dynamic", 1000), ())

        provider.allowed = True
        other = self.source(self.a, "abc", id="other")
        await self.engine.observe(self.access, self.a, [other], wait_for=WaitFor.INDEXED)
        # 另一条证据移到首位后需要单独展示标题，正文和标题合计超出预算。
        hits = await self.engine.recall(
            self.access, "dynamic", 30, allowed_refs=frozenset({source.ref, other.ref}),
            overhead=lambda item, index: 30 if item.ref == other.ref and index == 0 else 0,
        )
        self.assertEqual(hits, ())

    async def test_row_mapping_cannot_copy_fields_from_a_summary_only_connection(self):
        from best_memory.plugins.facts.row_review import RowFactConfig, RowFactReviewer
        from unittest.mock import patch

        self.engine.connections["dynamic"] = SourceConnection(
            "dynamic", "dynamic", policy=SourcePolicy(persist_content=False, index_content=False)
        )
        self.dynamic.text = '{"subject":"u","format":"PDF"}'
        config = RowFactConfig("dynamic", "subject", {"format": "format"})
        self.engine.processors["rows"] = ReviewProcessor(RowFactReviewer(config, self.store))
        source = self.source(self.a, None, connection="dynamic")
        receipt, = await self.engine.observe(self.access, self.a, [source], wait_for=WaitFor.ACCEPTED)
        with patch.object(self.dynamic, "read_many", wraps=self.dynamic.read_many) as read:
            self.assertFalse(await self.engine.run_processor(self.access, self.a, "rows"))
            read.assert_not_awaited()
        self.assertEqual(await self.store.offset(self.a, "processor:rows"), receipt.seq)

    async def test_action_trace_rejects_verbatim_fields_before_external_reads(self):
        from best_memory.plugins.experience.actions import ActionTraceRecorder
        from unittest.mock import patch

        self.engine.connections["dynamic"] = SourceConnection(
            "dynamic", "dynamic", policy=SourcePolicy(persist_content=False, index_content=False)
        )
        self.dynamic.text = '{"role":"user","content":"Export report"}'
        rows = [
            self.source(self.a, None, connection="dynamic"),
            self.source(self.a, '{"role":"assistant","tool_calls":[{"id":"a","function":'
                        '{"name":"export","arguments":"{}"}}]}', id="call"),
            self.source(self.a, '{"role":"tool","tool_call_id":"a","content":"done"}', id="result"),
        ]
        await self.engine.observe(self.access, self.a, rows, wait_for=WaitFor.ACCEPTED)
        with patch.object(self.dynamic, "read_many", wraps=self.dynamic.read_many) as read:
            with self.assertRaises(PermissionError):
                await ActionTraceRecorder().record(self.engine, self.access, [s.ref for s in rows])
            read.assert_not_awaited()

    async def test_restricted_raw_text_cannot_move_to_metadata_or_child_claims(self):
        self.engine.connections["dynamic"] = SourceConnection(
            "dynamic", "dynamic", policy=SourcePolicy(persist_content=False, index_content=False)
        )
        source = self.source(self.a, None, connection="dynamic")
        await self.engine.observe(self.access, self.a, [source], wait_for=WaitFor.ACCEPTED)
        episode = MemoryRecord(MemoryRef(self.a, "note", 1), Layer.EPISODE, "Note", "u",
                               "u", None, "summary", sources=(source.ref,))
        with self.assertRaises(PermissionError):
            await self.engine.publish(self.access, Revision(replace(episode, subject=self.dynamic.text), 0, "bad"))
        await self.engine.publish(self.access, Revision(episode, 0, "ok"))
        child = replace(episode, ref=MemoryRef(self.a, "fact", 1), layer=Layer.KNOWLEDGE,
                        sources=(), parents=(episode.ref,), claims=(Claim("data", {"raw": self.dynamic.text}),))
        with self.assertRaises(PermissionError):
            await self.engine.publish(self.access, Revision(child, 0, "child"))

    async def test_expanded_lexical_search_uses_only_view_term_statistics(self):
        from best_memory.plugins.retrieval.model_retrieval import ModelQueryRetriever
        from best_memory.plugins.retrieval.retrievers import LexicalRetriever
        from best_memory.ports import Model

        class ExpansionModel(Model):
            """扩展为视图内区分度不同的两个词。"""

            async def complete(self, system, prompt):
                return '{"queries": ["team ruby"]}'

        visible = self.source(self.a, "team aa team bb ruby dd ", id="visible")
        hidden = self.source(self.a, "ruby rr " * 8, id="other")
        await self.engine.observe(self.access, self.a, [visible, hidden], wait_for=WaitFor.ACCEPTED)
        lexical = LexicalRetriever(self.store, scoring_unit="passage", span_chars=8)
        self.engine.recall_strategy = RecallPipeline([ModelQueryRetriever(lexical, ExpansionModel())])
        (hit,) = await self.engine.recall(self.access, "color", 8, limit=1, allowed_refs=frozenset({visible.ref}))
        self.assertEqual((hit.ref, hit.spans), (visible.ref, (TextSpan(16, 24),)))

    async def test_view_limit_counts_only_visible_results(self):
        from best_memory.plugins.retrieval.retrievers import SQLiteFTSRetriever

        self.engine.recall_strategy = RecallPipeline([SQLiteFTSRetriever(self.store)])
        rows = [self.source(self.a, "quartz", id=str(i)) for i in range(6)]
        visible = self.source(self.a, "quartz with other terms")
        await self.engine.observe(self.access, self.a, [*rows, visible], wait_for=WaitFor.ACCEPTED)
        (found,) = await self.engine.recall(self.access, "quartz", 100, limit=1,
                                            allowed_refs=frozenset({visible.ref}))
        self.assertEqual(found.ref, visible.ref)

    async def test_scheduled_memory_becomes_searchable_without_new_writes(self):
        from datetime import timedelta

        source = self.source(self.a, "data")
        await self.engine.observe(self.access, self.a, [source], wait_for=WaitFor.ACCEPTED)
        start = utcnow() + timedelta(days=1)
        record = MemoryRecord(MemoryRef(self.a, "delayed", 1), Layer.KNOWLEDGE,
                              "note", "u", "u", None, "PDF", sources=(source.ref,), effective_from=start)
        await self.engine.publish(self.access, Revision(record, 0, "schedule"))
        await self.engine.sync_index(self.access, self.a)
        refs = frozenset({record.ref})
        self.assertFalse(await self.engine.recall(self.access, "PDF", 100, allowed_refs=refs))
        (hit,) = await self.engine.recall(self.access, "PDF", 100, allowed_refs=refs, at=start)
        self.assertEqual(hit.ref, record.ref)

    async def test_extension_keeps_prior_source_dependency(self):
        from best_memory.plugins.formation.curators import EvidenceCurator

        class Extend:
            """保留原有城市并追加楼层。"""

            async def complete_json(self, *args, **kwargs):
                return {"memories": [{"title": "Office", "content": "City A, Floor 3",
                                      "parents": [], "replace": 0, "operation": "extend"}]}

        city, floor = self.source(self.a, "City A"), self.source(self.a, "Floor 3", id="floor")
        await self.engine.observe(self.access, self.a, [city, floor], wait_for=WaitFor.ACCEPTED)
        old = MemoryRecord(MemoryRef(self.a, "office", 1), Layer.KNOWLEDGE, "Office", "user",
                           "user", None, "City A", sources=(city.ref,))
        await self.engine.publish(self.access, Revision(old, 0, "initial"))
        parent = replace(old, ref=MemoryRef(self.a, "floor", 1), layer=Layer.EPISODE,
                         content="Floor 3", sources=(floor.ref,))
        await self.engine.publish(self.access, Revision(parent, 0, "floor"))
        event = (await self.store.changes(self.a, 0, 100))[-1]
        independent = EvidenceCurator(self.store, Extend(), allow_revisions=False)
        with self.assertRaisesRegex(ValueError, "Invalid curator replacement"):
            await independent.curate(self.access, parent, event, [old])
        bounded = EvidenceCurator(self.store, Extend(), max_revision_target_chars=len(old.content))
        oversized = replace(old, ref=MemoryRef(self.a, "long", 1), content="Extended city history")
        with self.assertRaisesRegex(ValueError, "Invalid curator replacement"):
            await bounded.curate(self.access, parent, event, [oversized])
        (revision,) = await bounded.curate(self.access, parent, event, [oversized, old])
        self.assertEqual(revision.record.ref.memory_id, old.ref.memory_id)
        await self.engine.publish(self.access, revision)
        await self.engine.observe(self.access, self.a, [self.source(self.a, None, "2", withdrawn=True)])
        self.assertIsNone(await self.engine.read_evidence(self.access, revision.record.ref))

    async def test_nested_custom_types_reject_cycles_and_unknown_types(self):
        from best_memory.plugins.dependencies import TypePolicy

        self.engine.dependency_policy = TypePolicy({"summary": ["summary"]})
        source = self.source(self.a, "source")
        await self.engine.observe(self.access, self.a, [source], wait_for=WaitFor.ACCEPTED)
        child = MemoryRecord(MemoryRef(self.a, "chapter", 1), "summary", "Chapter", "u",
                             "u", None, "first", sources=(source.ref,))
        await self.engine.publish(self.access, Revision(child, 0, "chapter"))
        book = replace(child, ref=MemoryRef(self.a, "book", 1), sources=(), parents=(child.ref,))
        await self.engine.publish(self.access, Revision(book, 0, "book"))
        self.assertEqual((await self.engine.read_evidence(self.access, book.ref)).sources, (source.ref,))
        loop = replace(book, ref=MemoryRef(self.a, "chapter", 2), parents=(book.ref,))
        with self.assertRaisesRegex(ValueError, "Cyclic"):
            await self.engine.publish(self.access, Revision(loop, 1, "cycle"))
        with self.assertRaisesRegex(ValueError, "Unregistered"):
            await self.engine.publish(self.access, Revision(replace(loop, layer="other"), 1, "type"))

    async def test_file_store(self):
        with tempfile.TemporaryDirectory() as tmp:
            files = LocalMemoryFileStore(Path(tmp))
            key, digest = await files.put_immutable("text")
            self.assertEqual(await files.read(key, digest), "text")
            self.assertEqual(await files.put_immutable("text"), (key, digest))


class PluginTests(unittest.IsolatedAsyncioTestCase):
    """检查具名依赖注入和资源释放顺序。"""

    async def test_injection_and_resource_close(self):
        @dataclass
        class StoreConfig:
            """为测试用 SQLite 插件提供数据库路径。"""

            path: str

        @dataclass
        class Empty:
            """声明测试用 Reviewer 插件无需配置项。"""

        registry = PluginRegistry()
        registry.register(
            PluginSpec("sqlite", 1, "storage", StoreConfig),
            lambda cfg: SQLiteSemanticStore(cfg.path),
        )
        registry.register(
            PluginSpec("reviewer", 1, "reviewer", Empty, ("store",)),
            lambda cfg, store: EpisodeReviewer(store),
        )
        bindings = [
            PluginBinding("review", "reviewer", dependencies={"store": "db"}),
            PluginBinding("db", "sqlite", {"path": ":memory:"}),
        ]
        async with PluginRuntime(registry, bindings) as runtime:
            db = runtime.get("db", SQLiteSemanticStore)
            self.assertIs(runtime.get("review", EpisodeReviewer).store, db)
        with self.assertRaises(Exception):
            await db.offset(SpaceRef("t", "s"), "x")


if __name__ == "__main__":
    unittest.main()
