"""覆盖跨插件执行、独立事实和证据复核的业务契约。"""

import unittest
from dataclasses import replace
from datetime import UTC, datetime

from best_memory import AccessContext, BestMemory, MemoryRef, RecallTrace, Source, SourceRef, SpaceRef
from best_memory.plugins.facts.contracts import FactHop, FactLink, MemoryAtom, Relation
from best_memory.plugins.facts.reader import FactReader


class EvolutionTests(unittest.IsolatedAsyncioTestCase):
    """经由公开配置和引擎入口验证记忆演化。"""

    async def asyncSetUp(self):
        self.space = SpaceRef("tenant", "project")
        spaces = frozenset({self.space})
        self.access = AccessContext("tenant", "u", spaces, spaces)

    def source(self, key, text):
        return Source(SourceRef(self.space, "inline", key, "1"), {}, "u", None, text)

    async def test_projected_json_fields_keep_original_coordinates_and_share_budget(self):
        import json
        from best_memory import Candidate, TextSpan
        from best_memory.ports import Retriever
        from best_memory.text import SPAN_SEPARATOR

        fields = {"query": "What is the format?", "result": "Report \"A\".\nPDF", "owner": "Mira"}
        encoded = [json.dumps(k) + ": " + json.dumps(v) for k, v in fields.items()]
        annotation = '"trace": ' + json.dumps({"result": "False nested answer", "log": "x" * 300})
        body = "{" + ", ".join((encoded[0], annotation, *encoded[1:])) + "}"
        row = self.source("object", body)
        ambiguous = self.source("unknown", '{"query":"x","result":1,"result":2}')
        mixed = self.source("mixed", body + "\nThe JSON above was an example.")
        empty = self.source("empty", "")
        prefix_span = TextSpan(0, len(body))

        class PrefixChannel(Retriever):
            """来源检索可能同时返回空正文和恰好以 JSON 对象结尾的前缀。"""

            async def search(self, access, query, limit):
                return [Candidate(empty.ref, 2, "metadata"),
                        Candidate(mixed.ref, 1, "prefix", (prefix_span,))]

        bindings = {
            "detail": {"plugin_id": "json.fields", "options": {"fields": ["query", "result"], "optional": ["owner"]}},
            "atomic": {"plugin_id": "all.spans"},
            "recall": {"dependencies": {"passage_filters": ["detail"], "span_selector": "atomic"}},
        }
        async with BestMemory({"bindings": bindings}, environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [row, ambiguous, mixed, empty])
            visible = frozenset({row.ref})
            rendered = SPAN_SEPARATOR.join(encoded)
            hits = await engine.recall(self.access, "format", len(rendered), allowed_refs=visible)
            hit, = hits
            self.assertEqual(hit.text, rendered)
            self.assertEqual(hit.spans, tuple(TextSpan(body.index(v), body.index(v) + len(v)) for v in encoded))
            self.assertFalse(await engine.recall(self.access, "format", len(rendered) - 1, allowed_refs=visible))
            self.assertEqual((await engine.read_evidence(self.access, row.ref)).text, body)
            untouched, = await engine.recall(self.access, "result", 100, allowed_refs=frozenset({ambiguous.ref}))
            self.assertEqual(untouched.text, ambiguous.text)

            engine.recall_strategy.retrievers = (PrefixChannel(),)
            prefix, = await engine.recall(self.access, "format", len(body))
            self.assertEqual((prefix.text, prefix.spans), (body, (prefix_span,)))
            self.assertEqual((await engine.read_evidence(self.access, empty.ref)).text, "")


    async def test_structured_record_delivery_reserves_fields_and_adds_whole_items(self):
        from best_memory import TextSpan
        from best_memory.text import SPAN_SEPARATOR

        request = '"request":"Atlas approval"'
        alternate_request = '"request":"Atlas status"'
        small_record = '{"action":"check Atlas","result":"Ready, reviewed"}'
        large_record = '{"action":"Atlas approval","result":"' + 'x' * 300 + '"}'
        artifact = self.source("artifact", '{' + request + ',"events":[ ' + large_record + ', ' + small_record + ' ]}')
        alternate = self.source("alternate", '{' + alternate_request + ',"events":[]}')
        expected = SPAN_SEPARATOR.join((request, small_record))
        budget = len(expected) + len(alternate_request)
        config = {"bindings": {
            "records": {"plugin_id": "json.records.compose", "options": {
                "fields": ["request"], "records_field": "events", "max_records_per_source": 2,
            }},
            "recall": {"dependencies": {"composer": "records"}},
        }}
        async with BestMemory(config, environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [artifact, alternate])
            hits = {item.ref: item for item in await engine.recall(self.access, "Atlas approval", budget)}
            self.assertEqual(hits[alternate.ref].text, alternate_request)
            self.assertEqual(hits[artifact.ref].text, expected)
            self.assertEqual(hits[artifact.ref].spans, tuple(
                TextSpan(artifact.text.index(part), artifact.text.index(part) + len(part))
                for part in (request, small_record)
            ))
            self.assertEqual((await engine.read_evidence(self.access, artifact.ref)).text, artifact.text)

    async def test_json_projection_applies_only_to_configured_source_connections(self):
        from best_memory import TextSpan
        from best_memory.text import SPAN_SEPARATOR

        config = {
            "connections": [
                {"connection_id": "inline", "provider_id": "inline"},
                {"connection_id": "notes", "provider_id": "inline"},
            ],
            "bindings": {
                "fields": {"plugin_id": "json.fields",
                           "options": {"fields": ["request", "result"], "connection_ids": ["inline"]}},
                "group": {"plugin_id": "all.spans"},
                "recall": {"dependencies": {"passage_filters": ["fields"], "span_selector": "group"}},
            },
        }
        request = '"request":"Atlas"'
        result = '"result":"Export complete"'
        body = "{" + request + ',"log":"Build took two minutes",' + result + "}"
        artifact = self.source("artifact", body)
        note = self.source("note", '{"request":"Atlas","log":"User prefers PDF","result":"Confirmed"}')
        note = replace(note, ref=replace(note.ref, connection_id="notes"))
        async with BestMemory(config, environ={}) as app:
            await app.engine.observe(self.access, self.space, [artifact, note])
            hits = {hit.ref: hit for hit in await app.engine.recall(self.access, "Atlas", 500)}
            self.assertEqual(hits[artifact.ref].text, SPAN_SEPARATOR.join((request, result)))
            self.assertEqual(hits[artifact.ref].spans, tuple(
                TextSpan(body.index(field), body.index(field) + len(field)) for field in (request, result)
            ))
            self.assertEqual((hits[note.ref].text, hits[note.ref].spans), (note.text, ()))

    async def test_delivery_omits_trailer_without_rewriting_original(self):
        from best_memory import TextSpan

        config = {"bindings": {
            "body": {"plugin_id": "before.section", "options": {"heading": "## Trace"}},
            "recall": {"dependencies": {"delivery_filters": ["body"]}},
        }}
        body = "Atlas mentions ## Trace inline.\n"
        source = self.source("run", body + "## Trace\nprevious request")
        trace = self.source("trace", "## Trace\nAtlas")
        async with BestMemory(config, environ={}) as app:
            await app.engine.observe(self.access, self.space, [source, trace])
            hit, = await app.engine.recall(self.access, "Atlas", 500)
            self.assertEqual((hit.ref, hit.text, hit.spans), (source.ref, body, (TextSpan(0, len(body)),)))
            self.assertEqual((await app.engine.read_evidence(self.access, hit.ref)).text, source.text)

    async def test_composition_filter_fits_verified_spans_before_budget(self):
        from best_memory import Candidate, TextSpan
        from best_memory.ports import Retriever

        excluded = self.source("excluded", "Atlas summary")
        body = "Atlas identifier is abc. " + "unrelated log " * 30
        document = self.source("doc", body + "Atlas identifier is a conflicting value.")
        bound = TextSpan(0, len(body))
        other = self.source("other", "Atlas owner is Erin.")

        class FixedChannel(Retriever):
            async def search(self, access, query, limit):
                return [Candidate(document.ref, 4, "fixed", (bound,)),
                        Candidate(other.ref, 3, "fixed"), Candidate(excluded.ref, 2, "fixed")]

        config = {"bindings": {
            "head": {"plugin_id": "linked.passages", "options": {"anchors": 1, "links": 0}},
            "long": {"plugin_id": "long_source.passages", "options": {"min_chars": 140},
                     "dependencies": {"delegate": "head"}},
            "recall": {"dependencies": {"composition_filters": ["long"]}},
        }}
        async with BestMemory(config, environ={}) as app:
            engine = app.engine
            engine.recall_strategy.retrievers = (FixedChannel(),)
            await engine.observe(self.access, self.space, [document, other, excluded])
            permitted = {document.ref, other.ref}
            hits = await engine.recall(self.access, "Atlas identifier", 80, allowed_refs=permitted)
            self.assertEqual([hit.ref for hit in hits], [document.ref, other.ref])
            self.assertEqual(hits[0].text, "Atlas identifier is abc.")
            self.assertEqual(hits[0].spans, (TextSpan(0, len(hits[0].text)),))
            self.assertEqual((await engine.read_evidence(self.access, document.ref)).text, document.text)

    async def test_composition_uses_followup_terms_within_the_same_source_version(self):
        from best_memory import builtin_registry
        from best_memory.plugins.retrieval.planning import QueryPlanner
        from best_memory.runtime import EmptyConfig
        from best_memory.text import SPAN_SEPARATOR

        class Bridge(QueryPlanner):
            async def next_query(self, queries, graph):
                return "Delta"

        registry = builtin_registry()
        registry.add("bridge", "planner", EmptyConfig, lambda cfg: Bridge())
        source = self.source("doc", "Atlas was approved.\n" + "Other work.\n" * 10 + "Delta owner is Mira.")
        hidden = self.source("hidden", "Atlas Delta owner is Alex.")
        for enabled in (False, True):
            with self.subTest(composition_use_followups=enabled):
                config = {"bindings": {
                    "plan": {"plugin_id": "bridge"},
                    "locator": {"plugin_id": "word.window"},
                    "windows": {"plugin_id": "lexical_window.passages",
                                "options": {"max_chars": 32, "max_windows": 2},
                                "dependencies": {"locator": "locator"}},
                    "recall": {"options": {"max_rounds": 2, "composition_use_followups": enabled},
                               "dependencies": {"planner": "plan", "composition_filters": ["windows"]}},
                }}
                async with BestMemory(config, registry, environ={}) as app:
                    await app.engine.observe(self.access, self.space, (source, hidden))
                    trace = RecallTrace()
                    hit, = await app.engine.recall(self.access, "Atlas", 80, allowed_refs={source.ref}, trace=trace)
                    self.assertEqual(hit.ref, source.ref)
                    self.assertIn("Atlas was approved.", hit.text)
                    self.assertEqual("Delta owner is Mira" in hit.text, enabled)
                    self.assertEqual(hit.text, SPAN_SEPARATOR.join(
                        source.text[span.start_char:span.end_char] for span in hit.spans
                    ))
                    self.assertEqual(("composition_followup_queries", 1) in trace.stages, enabled)

    async def test_long_source_filter_selects_sources_by_verified_speaker(self):
        config = {"bindings": {
            "locator": {"plugin_id": "word.window"},
            "window": {"plugin_id": "lexical_window.passages", "options": {"max_chars": 48},
                       "dependencies": {"locator": "locator"}},
            "long": {"plugin_id": "long_source.passages",
                     "options": {"min_chars": 120, "source_speakers": ["assistant"]},
                     "dependencies": {"delegate": "window"}},
            "recall": {"dependencies": {"composition_filters": ["long"]}},
        }}
        assistant = replace(self.source("answer", "Atlas supports CSV. " + "old guidance " * 16),
                            speaker="assistant")
        user = replace(self.source("request", "Atlas requires PDF. " + "specific requirements " * 16),
                       speaker="user")
        async with BestMemory(config, environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [assistant, user])
            hits = {hit.ref: hit for hit in await engine.recall(self.access, "Atlas", 1_000)}
            self.assertEqual((hits[user.ref].text, hits[user.ref].spans), (user.text, ()))
            span, = hits[assistant.ref].spans
            self.assertEqual(hits[assistant.ref].text, assistant.text[span.start_char:span.end_char])
            self.assertLess(span.end_char - span.start_char, len(assistant.text))

    async def test_lexical_window_only_shortens_already_selected_complete_sources(self):
        from best_memory import Candidate, TextSpan
        from best_memory.ports import Retriever

        document = self.source("doc", "unrelated details " * 30 + "Atlas checksum is ab123. "
                               + "old logs " * 30 + "The throughput limit is 100.")
        context = self.source("context", "Unrelated notes " * 10)
        section = self.source("section", "prefix " * 30 + "Atlas " + "after " * 30)
        excluded = self.source("backup", "Other Atlas summary")
        start = section.text.index("Atlas")
        selected_section = TextSpan(start, start + 96)

        class FixedChannel(Retriever):
            async def search(self, access, query, limit):
                return [Candidate(document.ref, 4, "fixed"), Candidate(context.ref, 3, "fixed"),
                        Candidate(section.ref, 2, "fixed", (selected_section,)), Candidate(excluded.ref, 1, "fixed")]

        config = {"bindings": {
            "term": {"plugin_id": "term.window"},
            "window": {"plugin_id": "lexical_window.passages", "options": {"max_chars": 48},
                       "dependencies": {"locator": "term"}},
            "recall": {"dependencies": {"delivery_filters": ["window"]}},
        }}
        async with BestMemory(config, environ={}) as app:
            engine = app.engine
            engine.recall_strategy.retrievers = (FixedChannel(),)
            await engine.observe(self.access, self.space, [document, context, section, excluded])
            budget = len(document.text) + len(context.text) + 96
            hits = await engine.recall(self.access, "Atlas checksum ab123", budget)
            self.assertEqual([hit.ref for hit in hits], [document.ref, context.ref, section.ref])
            narrowed, untouched, partial = hits
            span, = narrowed.spans
            self.assertEqual(narrowed.text, document.text[span.start_char:span.end_char])
            self.assertIn("Atlas checksum is ab123.", narrowed.text)
            self.assertEqual((untouched.text, untouched.spans), (context.text, ()))
            self.assertEqual(partial.spans, (selected_section,))
            self.assertEqual((await engine.read_evidence(self.access, document.ref)).text, document.text)

        config["bindings"]["window"]["options"] = {"max_chars": 48, "max_windows": 2}
        async with BestMemory(config, environ={}) as app:
            engine = app.engine
            engine.recall_strategy.retrievers = (FixedChannel(),)
            await engine.observe(self.access, self.space, [document, context, section, excluded])
            hits = await engine.recall(self.access, "Atlas checksum ab123 throughput", budget)
            self.assertEqual([hit.ref for hit in hits], [document.ref, context.ref, section.ref])
            first, last = hits[0].spans
            self.assertLess(first.end_char, last.start_char)
            self.assertIn("Atlas checksum is ab123.", document.text[first.start_char:first.end_char])
            self.assertIn("throughput limit", document.text[last.start_char:last.end_char])
            self.assertEqual(hits[1].text, context.text)
            self.assertEqual(hits[2].spans, (selected_section,))

    async def test_section_delivery_selects_the_original_matching_section(self):
        from best_memory import TextSpan

        config = {
            "connections": [
                {"connection_id": "inline", "provider_id": "inline"},
                {"connection_id": "notes", "provider_id": "inline"},
            ],
            "bindings": {
                "segment": {"plugin_id": "relevant.section",
                            "options": {"heading": "Entry [", "connection_ids": ["inline"]}},
                "recall": {"dependencies": {"delivery_filters": ["segment"]}},
            },
        }
        first = "Entry [a]\nOperator: Atlas export began. This mentions Entry [x] inline.\n"
        relevant = "Entry [b]\nOperator: Atlas export finished. Digest prefix is abc123.\n"
        later = "Entry [c]\nOperator: Atlas export restarted.\n"
        archive = self.source("runs", first + relevant + later)
        ordinary = self.source("plain", "Operator: Atlas digest is independently recorded.")
        # 即使另一连接碰巧使用同样的标题，也按原正文交付。
        notes = replace(archive, ref=replace(archive.ref, connection_id="notes"))
        async with BestMemory(config, environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [archive, ordinary, notes])
            hits = await engine.recall(self.access, "Operator Atlas export digest abc123", 1000)
            result = {hit.ref: hit for hit in hits}
            self.assertEqual(result[archive.ref].text, relevant)
            self.assertEqual(result[archive.ref].spans, (TextSpan(len(first), len(first + relevant)),))
            self.assertEqual(result[ordinary.ref].text, ordinary.text)
            self.assertEqual((result[notes.ref].text, result[notes.ref].spans), (notes.text, ()))
            self.assertEqual((await engine.read_evidence(self.access, archive.ref)).text, archive.text)

    async def test_archive_can_offer_two_nonadjacent_sections_within_the_budget(self):
        from best_memory import TextSpan
        from best_memory.text import SPAN_SEPARATOR

        config = {"bindings": {
            "section": {"plugin_id": "relevant.section", "options": {"heading": "Entry [", "max_sections": 2}},
            "recall": {"dependencies": {"passage_filters": ["section"]}},
        }}
        first = "Entry [a]\nAtlas digest exported.\n"
        unrelated = "Entry [b]\nBudget review.\n"
        second = "Entry [c]\nAtlas restore succeeded.\n"
        archive = self.source("archive", first + unrelated + second)
        expected = first + SPAN_SEPARATOR + second
        async with BestMemory(config, environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [archive])
            query = "Atlas digest restore"
            hit, = await engine.recall(self.access, query, len(expected))
            self.assertEqual(hit.text, expected)
            self.assertEqual(hit.spans, (TextSpan(0, len(first)), TextSpan(len(first + unrelated), len(archive.text))))
            limited, = await engine.recall(self.access, query, len(expected) - 1)
            self.assertEqual((limited.text, limited.spans), (first, (TextSpan(0, len(first)),)))

    async def test_delivery_overlap_requires_the_next_visible_transition(self):
        from best_memory import TextSpan

        config = {"bindings": {
            "overlap": {"plugin_id": "transition.overlap", "dependencies": {"store": "store"},
                        "options": {"input_heading": "Input: ", "action_heading": "Run: ",
                                    "output_heading": "Output: ", "status_heading": "State: "}},
            "recall": {"dependencies": {"delivery_filters": ["overlap"]}},
        }}
        prefix = "Input: Atlas\nRun: export\n"
        status = "State: pending"
        first = replace(self.source("first", prefix + "Output: two\nrows\n" + status),
                        locator={"session": "a", "ordinal": 0})
        body = "Input: two\nrows\nRun: Atlas\nOutput: ok\nState: done"
        second = replace(self.source("second", body), locator={"session": "a", "ordinal": 1})
        other = replace(self.source("other", body), locator={"session": "b", "ordinal": 1})
        async with BestMemory(config, environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [first, second, other])
            hits = await engine.recall(self.access, "Atlas", 1000, allowed_refs=frozenset({first.ref, second.ref}))
            by_ref = {hit.ref: hit for hit in hits}
            self.assertEqual(by_ref[first.ref].spans, (TextSpan(0, len(prefix)),
                             TextSpan(len(first.text) - len(status), len(first.text))))
            self.assertEqual(by_ref[second.ref].text, body)
            hits = await engine.recall(self.access, "Atlas", 1000, allowed_refs=frozenset({first.ref, other.ref}))
            self.assertEqual(next(hit.text for hit in hits if hit.ref == first.ref), first.text)

    async def test_chunk_meter_charges_context_and_keeps_original_offsets(self):
        from best_memory import Evidence, builtin_registry
        from best_memory.plugins.retrieval.chunking import PassageMeter
        from best_memory.runtime import EmptyConfig

        class Bytes(PassageMeter):
            """模拟宿主对前缀、上下文和正文合计收费的编码器。"""

            def fits(self, text):
                return len(("p:" + text).encode()) <= 17

        registry = builtin_registry()
        registry.add("host.bytes", "passage_meter", EmptyConfig, lambda cfg: Bytes())
        config = {"bindings": {
            "bytes": {"plugin_id": "host.bytes"},
            "inner": {"plugin_id": "sliding_text.chunk", "options": {"max_chars": 4, "overlap": 1}},
            "context": {"plugin_id": "contextual.chunk", "dependencies": {"chunker": "inner"}},
            "bounded": {"plugin_id": "measured.chunk", "dependencies": {"delegate": "context", "meter": "bytes"}},
        }}
        source = self.source("msg", "abcd中文")
        item = Evidence(source.ref, source.text, "", "u", "u", None, 1)
        async with BestMemory(config, registry, environ={}) as app:
            chunker = app.runtime.instances["bounded"]
            parts = await chunker.chunks(item)
            self.assertEqual([(p.start_char, p.end_char, p.text) for p in parts],
                             [(0, 4, "abcd"), (3, 4, "d"), (4, 5, "中"), (5, 6, "文")])
            self.assertTrue(all(p.embedding_text == "Speaker: u\n" + p.text for p in parts))
            with self.assertRaises(ValueError):
                await chunker.chunks(replace(item, subject="too long"))

    async def test_query_meter_preserves_short_vectors_and_charges_all_suffixes_before_encoding(self):
        from best_memory import builtin_registry
        from best_memory.plugins.retrieval.chunking import PassageMeter
        from best_memory.ports import EmbeddingModel
        from best_memory.runtime import EmptyConfig

        class Meter(PassageMeter):
            """计入查询专用前缀，最多容纳三个字符。"""

            def fits(self, text):
                return len("q:" + text) <= 5

        calls = []

        class Encoder(EmbeddingModel):
            """查询方向由片段决定，正文走独立入口。"""

            async def embed(self, texts):
                return [(0, 0) for _ in texts]

            async def embed_query(self, text):
                calls.append(text)
                return (9, 0) if text == "ab" else (0, 2)

        registry = builtin_registry()
        registry.add("host.encoder", "embedding", EmptyConfig, lambda cfg: Encoder())
        registry.add("host.meter", "passage_meter", EmptyConfig, lambda cfg: Meter())
        config = {"bindings": {
            "encoder": {"plugin_id": "host.encoder"},
            "meter": {"plugin_id": "host.meter"},
            "bounded": {"plugin_id": "measured.query", "options": {"max_parts": 2},
                        "dependencies": {"embedding": "encoder", "meter": "meter"}},
        }}
        async with BestMemory(config, registry, environ={}) as app:
            model = app.runtime.get("bounded", EmbeddingModel)
            self.assertEqual(await model.embed(["abcde"]), [(0, 0)])
            self.assertEqual(await model.embed_query("ab"), (9, 0))
            x, y = await model.embed_query("abcde")
            self.assertAlmostEqual(x / y, 2 / 3)
            self.assertAlmostEqual(x * x + y * y, 1)
            with self.assertRaises(ValueError):
                await model.embed_query("abcdefg")
            self.assertEqual(calls, ["ab", "ab", "cde"])

    async def test_measured_query_retriever_merges_scoped_original_matches(self):
        from best_memory import Candidate, TextSpan, builtin_registry
        from best_memory.plugins.retrieval.chunking import PassageMeter
        from best_memory.ports import Retriever
        from best_memory.runtime import EmptyConfig

        both = self.source("matched", "ab--cde")
        hidden = self.source("hidden", "private")
        allowed = frozenset({both.ref})
        calls = []

        class Meter(PassageMeter):
            """短查询一次可完整编码，长查询按原文偏移分两段。"""

            def fits(self, text):
                return len(text) <= 3

        class Fixture(Retriever):
            """以同一原文中两个真实区间模拟两次下游查询。"""

            async def search(self, access, query, limit):
                raise AssertionError("Expected scoped retrieval")

            async def search_scoped(self, access, query, limit, allowed):
                calls.append((query, allowed))
                span = TextSpan(0, 2) if query == "ab" else TextSpan(4, 7)
                rows = (Candidate(both.ref, 0.7, "fixture", (span,)), Candidate(hidden.ref, 0.5, "fixture"))
                return tuple(c for c in rows if allowed is None or c.ref in allowed)[:limit]

        registry = builtin_registry()
        registry.add("fixture.search", "retriever", EmptyConfig, lambda cfg: Fixture())
        registry.add("fixture.meter", "passage_meter", EmptyConfig, lambda cfg: Meter())
        config = {"bindings": {
            "search": {"plugin_id": "fixture.search"},
            "meter": {"plugin_id": "fixture.meter"},
            "measured": {"plugin_id": "measured_query.search", "options": {"max_parts": 2},
                         "dependencies": {"retriever": "search", "meter": "meter"}},
            "recall": {"dependencies": {"retrievers": ["measured"]}},
        }}
        async with BestMemory(config, registry, environ={}) as app:
            await app.engine.observe(self.access, self.space, [both, hidden])
            scoped = app.runtime.get("measured", Retriever)
            short, = await scoped.search_scoped(self.access, "ab", 1, allowed)
            self.assertEqual(short, Candidate(both.ref, 0.7, "fixture", (TextSpan(0, 2),)))
            (result,) = await app.engine.recall(self.access, "abcde", budget=30, allowed_refs=allowed)
            self.assertEqual((result.ref, result.spans), (both.ref, (TextSpan(0, 2), TextSpan(4, 7))))
            with self.assertRaises(ValueError):
                await scoped.search_scoped(self.access, "abcdefgh", 1, allowed)
            self.assertEqual(await scoped.search_scoped(self.access, "abcde", 1, frozenset()), ())
            self.assertEqual(calls, [("ab", allowed), ("ab", allowed), ("cde", allowed)])

    async def test_meter_applies_to_whole_batch_before_overlap_filter(self):
        from best_memory import builtin_registry
        from best_memory.plugins.retrieval.composition import EvidenceMeter
        from best_memory.runtime import EmptyConfig

        class Bytes(EvidenceMeter):
            """按 UTF-8 编码，最终传输还需要两字节的换行。"""

            def item_cost(self, item):
                return len(item.text.encode())

            def total_cost(self, items):
                return len("\r\n".join(item.text for item in items).encode())

        registry = builtin_registry()
        registry.add("host.bytes", "meter", EmptyConfig, lambda cfg: Bytes())
        first = replace(self.source("one", "I Atlas Atlas\nA export\nO 结果\nS done"),
                        locator={"session": "a", "ordinal": 0})
        second = replace(self.source("two", "I 结果\nA Atlas\nO ok\nS done"),
                         locator={"session": "a", "ordinal": 1})
        config = {"bindings": {
            "bytes": {"plugin_id": "host.bytes"},
            "select": {"plugin_id": "budget.compose"},
            "wire": {"plugin_id": "measured.compose", "dependencies": {"delegate": "select", "meter": "bytes"},
                     "options": {"max_units": len((first.text + second.text).encode())}},
            "dedup": {"plugin_id": "transition.overlap", "dependencies": {"store": "store"},
                      "options": {"input_heading": "I ", "action_heading": "A ",
                                  "output_heading": "O ", "status_heading": "S "}},
            "recall": {"dependencies": {"composer": "wire", "delivery_filters": ["dedup"]}},
        }}
        async with BestMemory(config, registry, environ={}) as app:
            await app.engine.observe(self.access, self.space, [first, second])
            item, = await app.engine.recall(self.access, "Atlas", 1000)
            self.assertEqual((item.ref, item.text), (first.ref, first.text))

    async def test_host_budget_skips_an_oversize_pair_before_charging_later_evidence(self):
        from best_memory import builtin_registry
        from best_memory.plugins.retrieval.composition import EvidenceMeter
        from best_memory.runtime import EmptyConfig

        class Bytes(EvidenceMeter):
            """计量宿主实际发送的 UTF-8 正文。"""

            def item_cost(self, item):
                return len(item.text.encode())

            def total_cost(self, items):
                return len("\n".join(item.text for item in items).encode())

        registry = builtin_registry()
        registry.add("host.bytes", "meter", EmptyConfig, lambda cfg: Bytes())
        config = {"bindings": {
            "bytes": {"plugin_id": "host.bytes"},
            "pairs": {"plugin_id": "pair.compose", "dependencies": {"store": "store"}},
            "wire": {"plugin_id": "measured.compose", "options": {"max_units": 10},
                     "dependencies": {"delegate": "pairs", "meter": "bytes"}},
            "recall": {"dependencies": {"composer": "wire"}},
        }}
        request = replace(self.source("ask", "cat cat"), locator={
            "session": "run", "ordinal": 0, "pair_id": "find", "pair_role": "request",
        })
        response = replace(self.source("result", "cat cat cat cat"), locator={
            "session": "run", "ordinal": 1, "pair_id": "find", "pair_role": "response",
        })
        other = self.source("fact", "cat later")
        async with BestMemory(config, registry, environ={}) as app:
            await app.engine.observe(self.access, self.space, [request, response, other])
            hits = await app.engine.recall(self.access, "cat", 500)
            self.assertEqual([h.ref for h in hits], [other.ref])

    async def test_recall_can_follow_a_chain_of_explicit_corrections_within_scope(self):
        from best_memory import Candidate, builtin_registry
        from best_memory.ports import EligibilityPolicy, Retriever
        from best_memory.runtime import EmptyConfig

        earlier = datetime(2025, 1, 1, tzinfo=UTC)
        later = datetime(2025, 3, 1, tzinfo=UTC)
        old_source = self.source("record", "Alex owns Atlas.")
        new_source = self.source("correction", "Atlas now belongs to Sam instead of Alex.")
        handover_source = self.source("handover", "Atlas now belongs to Lee instead of Sam.")
        final_source = self.source("final", "Atlas now belongs to Pat instead of Lee.")
        note_source = self.source("note", "Taylor also owns Atlas.")
        old = MemoryAtom(MemoryRef(self.space, "old", 1), "Atlas", "managed by", "Alex", (old_source.ref,),
                         valid_from=earlier)
        corrected = MemoryAtom(MemoryRef(self.space, "corrected", 1), "Atlas", "owner", "Sam", (new_source.ref,),
                               valid_from=later, corrects_value="Alex")
        handover = MemoryAtom(MemoryRef(self.space, "handover", 1), "Atlas", "project owner", "Lee",
                              (handover_source.ref,), valid_from=datetime(2025, 4, 1, tzinfo=UTC),
                              corrects_value="Sam")
        final = MemoryAtom(MemoryRef(self.space, "final", 1), "Atlas", "owner", "Pat",
                           (final_source.ref,), valid_from=datetime(2025, 5, 1, tzinfo=UTC),
                           corrects_value="Lee")
        note = MemoryAtom(MemoryRef(self.space, "note", 1), "Atlas", "owner", "Taylor", (note_source.ref,),
                          valid_from=later)
        initial_ref = old.ref

        class OldFactChannel(Retriever):
            """模拟首轮只命中旧事实或其原话的精确词面查询。"""

            async def search(self, access, query, limit):
                return (Candidate(initial_ref, 1.0, "lexical"),)

        class HideHandover(EligibilityPolicy):
            """拒绝向当前请求交付第二次交接。"""

            async def filter(self, access, query, candidates, restrictions):
                return tuple(item for item in candidates if item.ref != handover.ref)

        registry = builtin_registry()
        registry.add("host.old_fact", "retriever", EmptyConfig, lambda _: OldFactChannel())
        config = {"bindings": {
            "search": {"plugin_id": "host.old_fact"},
            "predicates": {"plugin_id": "fact.predicates", "options": {
                "aliases": {"managed by": "owner", "project owner": "owner"},
            }},
            "corrections": {"plugin_id": "fact.corrections.expand", "options": {"max_hops": 3, "source_anchors": 1},
                            "dependencies": {"store": "store", "predicates": "predicates"}},
            "resolver": {"plugin_id": "fact.corrections"},
            "budget": {"plugin_id": "budget.compose"},
            "resolve": {"plugin_id": "fact.resolve.compose",
                        "dependencies": {"store": "store", "resolver": "resolver", "delegate": "budget",
                                         "predicates": "predicates"}},
            "recall": {"dependencies": {"composer": "resolve", "expanders": ["corrections"]}},
        }}
        async with BestMemory(config, registry, environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [old_source, new_source, handover_source, final_source, note_source])
            for atom in (old, final, handover, corrected, note):
                await engine.publish(self.access, atom.revision(atom.ref.memory_id))

            current, = await engine.recall(self.access, "Atlas owner Alex", 1000)
            self.assertEqual((current.ref, current.sources), (final.ref, (final_source.ref,)))
            mid_view, = await engine.recall(self.access, "Atlas owner Alex", 1000,
                                            at=datetime(2025, 4, 15, tzinfo=UTC))
            self.assertEqual(mid_view.ref, handover.ref)
            earlier_view, = await engine.recall(self.access, "Atlas owner Alex", 1000,
                                                at=datetime(2025, 2, 1, tzinfo=UTC))
            self.assertEqual(earlier_view.ref, old.ref)
            restricted, = await engine.recall(self.access, "Atlas owner Alex", 1000,
                                              allowed_refs=frozenset({old.ref, corrected.ref, final.ref}))
            self.assertEqual(restricted.ref, corrected.ref)
            rule = MemoryAtom(MemoryRef(self.space, "rules", 1), "Atlas", "note", "Internal use only",
                              (note_source.ref,)).revision("rules")
            await engine.publish(self.access, replace(
                rule, record=replace(rule.record, use_restrictions=("Check clearance before using a handover.",)),
            ))
            engine.eligibility = HideHandover()
            allowed, = await engine.recall(self.access, "Atlas owner Alex", 1000)
            self.assertEqual(allowed.ref, corrected.ref)

            initial_ref = old_source.ref
            from_source = await engine.recall(self.access, "Atlas owner Alex", 1000)
            self.assertEqual({item.ref for item in from_source}, {old_source.ref, corrected.ref})
            allowed_refs = frozenset({old_source.ref, corrected.ref, final.ref})
            no_proof = await engine.recall(self.access, "Atlas owner Alex", 1000, allowed_refs=allowed_refs)
            self.assertEqual([item.ref for item in no_proof], [old_source.ref])
            earlier = await engine.recall(self.access, "Atlas owner Alex", 1000,
                                          at=datetime(2025, 2, 1, tzinfo=UTC))
            self.assertEqual([item.ref for item in earlier], [old_source.ref])

            await engine.observe(self.access, self.space, [replace(
                new_source, ref=replace(new_source.ref, source_version="2"), withdrawn=True,
            )])
            after_source_withdrawal, = await engine.recall(self.access, "Atlas owner Alex", 1000)
            self.assertEqual(after_source_withdrawal.ref, old_source.ref)
            initial_ref = old.ref
            after_withdrawal, = await engine.recall(self.access, "Atlas owner Alex", 1000)
            self.assertEqual(after_withdrawal.ref, old.ref)

    async def test_recall_fact_resolution_uses_only_current_authorized_versions_in_each_scope(self):
        other_space = SpaceRef("tenant", "other")
        access = AccessContext("tenant", "u", {self.space, other_space}, {self.space, other_space})
        config = {"bindings": {
            "resolver": {"plugin_id": "fact.latest",
                         "options": {"predicates": ["owner"], "prefer_specific": True}},
            "budget": {"plugin_id": "budget.compose"},
            "resolve": {"plugin_id": "fact.resolve.compose",
                        "dependencies": {"store": "store", "resolver": "resolver", "delegate": "budget"}},
            "recall": {"dependencies": {"composer": "resolve"}},
        }}
        earlier = datetime(2025, 1, 1, tzinfo=UTC)
        later = datetime(2025, 3, 1, tzinfo=UTC)
        old_source = self.source("first-record", "Intake memo on Atlas owner: Alex.")
        current_source = self.source("second-record", "Signed Atlas owner record: Sam.")
        old = MemoryAtom(MemoryRef(self.space, "former", 1), "Atlas", "owner", "Alex",
                         (old_source.ref,), valid_from=earlier)
        current = MemoryAtom(MemoryRef(self.space, "current", 1), "Atlas", "owner", "Sam",
                             (current_source.ref,), valid_from=later)
        scoped = MemoryAtom(MemoryRef(self.space, "shift", 1), "Atlas", "owner", "Dana",
                            (old_source.ref,), valid_from=earlier, conditions={"shift": "night"})
        other_source = Source(SourceRef(other_space, "inline", "separate-project", "1"), {}, "u", None,
                              "Atlas owner in the other project: Morgan.")
        outside = MemoryAtom(MemoryRef(other_space, "project-owner", 1), "Atlas", "owner", "Morgan",
                             (other_source.ref,), valid_from=later)
        async with BestMemory(config, environ={}) as app:
            engine = app.engine
            await engine.observe(access, self.space, [old_source, current_source])
            await engine.observe(access, other_space, [other_source])
            for atom in (current, old, scoped, outside):
                await engine.publish(access, atom.revision(atom.ref.memory_id))

            trace = RecallTrace(composition=True)
            now = await engine.recall(access, "Atlas owner", 1000, trace=trace)
            self.assertEqual({item.ref for item in now}, {current.ref, scoped.ref, outside.ref,
                                                          old_source.ref, current_source.ref, other_source.ref})
            self.assertEqual(sum(d.reason == "fact_version" for d in trace.composition), 1)
            self.assertTrue(await engine.read_evidence(access, old.ref))

            narrow = access.narrow({self.space})
            shift = await engine.recall(narrow, "Atlas owner", 1000, attributes={"shift": "night"})
            self.assertEqual({item.ref for item in shift}, {scoped.ref, old_source.ref, current_source.ref})
            daytime = RecallTrace(composition=True)
            rest = await engine.recall(narrow, "Atlas owner", 1000, attributes={}, trace=daytime)
            self.assertEqual({item.ref for item in rest}, {current.ref, old_source.ref, current_source.ref})
            self.assertEqual(sum(d.reason == "fact_condition" for d in daytime.composition), 1)
            only_scoped = await engine.recall(narrow, "Atlas owner", 1000, attributes={"shift": "day"},
                                              allowed_refs=frozenset({scoped.ref}))
            self.assertEqual(only_scoped, ())
            in_february = {item.ref for item in await engine.recall(
                access, "Atlas owner", 1000, at=datetime(2025, 2, 1, tzinfo=UTC),
            )}
            self.assertIn(old.ref, in_february)
            self.assertNotIn(current.ref, in_february)

            legacy, = await engine.recall(access, "Atlas owner", 1000, allowed_refs=frozenset({old.ref}))
            self.assertEqual(legacy.ref, old.ref)
            await engine.observe(access, self.space, [
                replace(current_source, ref=replace(current_source.ref, source_version="2"), text=None, withdrawn=True)
            ])
            after = {item.ref for item in await engine.recall(access, "Atlas owner", 1000)}
            self.assertIn(old.ref, after)
            self.assertNotIn(current.ref, after)

    async def test_fact_query_separates_effective_and_recording_time(self):
        config = {"bindings": {
            "resolver": {"plugin_id": "fact.corrections"},
            "facts": {"plugin_id": "fact.reader", "dependencies": {"resolver": "resolver"}},
        }}
        async with BestMemory(config, environ={}) as runtime:
            engine = runtime.engine
            reader = runtime.runtime.get("facts", FactReader)
            a, b = self.source("a", "City A"), self.source("b", "City B")
            await engine.observe(self.access, self.space, [a, b])
            first = MemoryAtom(MemoryRef(self.space, "old", 1), "u", "city", "A", (a.ref,))
            await engine.publish(self.access, first.revision("old"))
            known = (await engine.store.changes(self.space, 0, 10))[-1].occurred_at
            second = MemoryAtom(MemoryRef(self.space, "new", 1), "u", "city", "B", (b.ref,),
                                valid_from=datetime(2024, 1, 1, tzinfo=UTC),
                                links=(FactLink(Relation.CORRECTS, first.ref),))
            await engine.publish(self.access, second.revision("new"))

            async def refs(**kwargs):
                return [hit.ref for hit in await reader.query(engine, self.access, "u", "city", **kwargs)]

            self.assertEqual(await refs(known_at=known), [first.ref])
            from unittest.mock import patch

            with patch.object(engine.store, "changes", side_effect=AssertionError("Unexpected history replay")):
                self.assertEqual(await refs(valid_at=datetime(2023, 1, 1, tzinfo=UTC)), [first.ref])
                self.assertEqual(await refs(), [second.ref])
                self.assertEqual(await refs(allowed_refs=frozenset({first.ref})), [first.ref])
                self.assertEqual(await refs(allowed_refs=frozenset(), known_at=known), [])
            await engine.observe(self.access, self.space, [
                replace(a, ref=replace(a.ref, source_version="2"), text=None, withdrawn=True)
            ])
            self.assertEqual(await refs(known_at=known), [])
            self.assertEqual(await refs(), [second.ref])

    async def test_fact_reader_preserves_circular_corrections_until_a_source_is_withdrawn(self):
        config = {"bindings": {
            "resolver": {"plugin_id": "fact.corrections"},
            "facts": {"plugin_id": "fact.reader", "dependencies": {"resolver": "resolver"}},
        }}
        sources = [self.source(value, f"Reviewed Atlas owner statement: {value}.")
                   for value in ("Alex", "Sam", "Morgan", "former-owner")]
        alex, sam, morgan, former = [MemoryRef(self.space, source.ref.source_id, 1) for source in sources]
        async with BestMemory(config, environ={}) as app:
            engine = app.engine
            reader = app.runtime.get("facts", FactReader)
            await engine.observe(self.access, self.space, sources)
            for ref, source, replaced in zip(
                (alex, sam, morgan, former), sources, ((sam,), (morgan,), (alex, former), ()), strict=True,
            ):
                atom = MemoryAtom(
                    ref, "Atlas", "owner", source.ref.source_id, (source.ref,),
                    links=tuple(FactLink(Relation.CORRECTS, target) for target in replaced),
                )
                await engine.publish(self.access, atom.revision(ref.memory_id))

            hits = await reader.query(engine, self.access, "Atlas", "owner")
            self.assertEqual({hit.ref for hit in hits}, {alex, sam, morgan})
            withdrawn = replace(sources[0], ref=replace(sources[0].ref, source_version="2"),
                                text=None, withdrawn=True)
            await engine.observe(self.access, self.space, [withdrawn])
            remaining, = await reader.query(engine, self.access, "Atlas", "owner")
            self.assertEqual(remaining.ref, sam)

    async def test_fact_set_rechecks_earlier_evidence_after_later_reads(self):
        from unittest.mock import patch
        from best_memory.plugins.facts.resolution import ExplicitCorrections

        async with BestMemory(environ={}) as app:
            engine = app.engine
            a, b = self.source("a", "A"), self.source("b", "B")
            await engine.observe(self.access, self.space, [a, b])
            for key, src in [("a", a), ("b", b)]:
                atom = MemoryAtom(MemoryRef(self.space, key, 1), "u", "city", key, (src.ref,))
                await engine.publish(self.access, atom.revision(key))
            body = engine._body

            async def withdraw_during_read(row):
                if row.ref == atom.ref:
                    await engine.observe(self.access, self.space, [
                        replace(a, ref=replace(a.ref, source_version="2"), text=None, withdrawn=True)
                    ])
                return await body(row)

            with patch.object(engine, "_body", withdraw_during_read):
                hits = await FactReader(ExplicitCorrections()).query(engine, self.access, "u", "city")
                self.assertEqual([hit.ref for hit in hits], [atom.ref])

    async def test_fact_path_requires_every_visible_edge_in_one_space(self):
        from best_memory import SourceSelector
        from best_memory.plugins.facts.resolution import ExplicitCorrections

        other = SpaceRef("tenant", "other")
        spaces = frozenset({self.space, other})
        access = AccessContext("tenant", "u", spaces, spaces)
        async with BestMemory(environ={}) as app:
            engine = app.engine
            reader = FactReader(ExplicitCorrections())
            refs = []
            for key, space, subject, predicate, value in [
                ("owner", self.space, "atlas", "owner", "mira"),
                ("other", other, "mira", "office", "north"),
                ("actual", self.space, "mira", "office", "west"),
            ]:
                src = self.source(key, value)
                src = replace(src, ref=replace(src.ref, space=space))
                await engine.observe(access, space, [src])
                selector = SourceSelector(src.ref, {"start_char": 0, "end_char": len(value)})
                atom = MemoryAtom(MemoryRef(space, key, 1), subject, predicate, value, (src.ref,),
                                  source_selectors=(selector,))
                await engine.publish(access, atom.revision(key))
                refs.append(atom.ref)
            known = (await engine.store.changes(self.space, 0, 10))[-1].occurred_at

            async def paths(**options):
                return await reader.paths(engine, access, "atlas", ("owner", "office"), **options)

            for cutoff in (None, known):
                path, = await paths(known_at=cutoff)
                self.assertEqual([hit.ref for hit in path], [refs[0], refs[2]])
                self.assertEqual([hit.source_selectors[0].source.source_id for hit in path], ["owner", "actual"])
                self.assertEqual(await paths(known_at=cutoff, allowed_refs=frozenset(refs[1:])), ())
                self.assertEqual(await paths(known_at=cutoff, allowed_refs=frozenset(refs[:2])), ())

    async def test_reverse_fact_hop_applies_corrections_before_following_edges(self):
        from best_memory.plugins.facts.resolution import ExplicitCorrections
        from best_memory.plugins.facts.contracts import FactHop

        async with BestMemory(environ={}) as app:
            engine = app.engine
            reader = FactReader(ExplicitCorrections())
            sources = [self.source(str(i), text) for i, text in enumerate(("Mira", "Rome", "Lee"))]
            await engine.observe(self.access, self.space, sources)
            owner, city, newer = (MemoryRef(self.space, key, 1) for key in ("owner", "city", "update"))
            for atom in (
                MemoryAtom(owner, "Atlas", "owner", "Mira", (sources[0].ref,)),
                MemoryAtom(city, "Atlas", "office", "Rome", (sources[1].ref,)),
            ):
                await engine.publish(self.access, atom.revision(atom.ref.memory_id))
            known = (await engine.store.changes(self.space, 0, 10))[-1].occurred_at

            async def read(name, **kwargs):
                return await reader.paths(
                    engine, self.access, name, (FactHop("owner", reverse=True), "office"), **kwargs,
                )

            previous, = await read("Mira")
            self.assertEqual([hit.ref for hit in previous], [owner, city])
            correction = MemoryAtom(newer, "Atlas", "owner", "Lee", (sources[2].ref,),
                                    links=(FactLink(Relation.CORRECTS, owner),))
            await engine.publish(self.access, correction.revision("correction"))
            self.assertEqual(await read("Mira"), ())
            current, = await read("Lee")
            self.assertEqual([hit.ref for hit in current], [newer, city])
            self.assertEqual(await read("Mira", known_at=known), (previous,))
            self.assertEqual(await read("Lee", allowed_refs=frozenset({newer})), ())

    async def test_text_chain_validates_each_bridge_against_authorized_original_ranges(self):
        import json
        from unittest.mock import AsyncMock
        from best_memory import TextSpan
        from best_memory.plugins.facts.evidence_chain import ChainConfig, EvidenceChainReader
        from best_memory.ports import Model

        model = AsyncMock(spec=Model)
        reader = EvidenceChainReader(ChainConfig(), model)
        link = {"id": 1, "via": "Mira"}
        model.complete_json.return_value = {"chain": [{"id": 0, "via": "Atlas"}, link]}
        async with BestMemory(environ={}) as app:
            engine = app.engine
            first = self.source("a", "Hidden. Atlas is managed by Mira.")
            second = self.source("b", "Mira works in Rome.")
            await engine.observe(self.access, self.space, [first, second])
            a, b = await engine.read_evidence_batch(self.access, [first.ref, second.ref])
            inputs = (replace(a, text="forged", spans=(TextSpan(8, len(a.text)),)), b)
            result = await reader.read(engine, self.access, "Where is Atlas managed?", inputs)
            self.assertEqual([step.evidence.text for step in result], [first.text[8:], second.text])
            payload = json.loads(model.complete_json.await_args.args[1])
            self.assertEqual([p["text"] for p in payload["passages"]], [first.text[8:], second.text])
            extra = self.source("c", "Atlas has a Paris office.")
            await engine.observe(self.access, self.space, [extra])
            alternative = await engine.read_evidence(self.access, extra.ref)
            model.complete_json.return_value = {"chain": [{"id": 2, "via": "Atlas"}, link]}
            ordered = await reader.order_refs(engine, self.access, "Atlas", (alternative, b, inputs[0]))
            self.assertEqual(ordered, (a.ref, b.ref, extra.ref))
            model.complete_json.return_value = {"chain": [{"id": 0, "via": "Atlas"}, link]}
            link["via"] = "Mir"
            self.assertFalse(await reader.read(engine, self.access, "Atlas", inputs))
            self.assertFalse(await reader.read(engine, self.access, "Atlas", inputs,
                                               allowed_refs=frozenset({a.ref})))
            self.assertEqual(model.complete_json.await_count, 3)

    async def test_text_chain_drops_all_steps_on_withdrawal_during_inference(self):
        from unittest.mock import AsyncMock
        from best_memory.plugins.facts.evidence_chain import ChainConfig, EvidenceChainReader
        from best_memory.ports import Model

        async with BestMemory(environ={}) as app:
            engine = app.engine
            source = self.source("a", "Mira works in Rome.")
            await engine.observe(self.access, self.space, [source])
            inputs = await engine.read_evidence_batch(self.access, [source.ref])

            async def withdraw(*args, **kwargs):
                await engine.observe(self.access, self.space, [
                    replace(source, ref=replace(source.ref, source_version="2"), text=None, withdrawn=True)
                ])
                return {"chain": [{"id": 0, "via": "Mira"}]}

            model = AsyncMock(spec=Model)
            model.complete_json.side_effect = withdraw
            reader = EvidenceChainReader(ChainConfig(), model)
            self.assertEqual(await reader.read(engine, self.access, "Mira", inputs), ())
            model.complete_json.assert_awaited_once()

    async def test_text_chain_skips_oversized_passages_without_cutting_shorter_originals(self):
        import json
        from unittest.mock import AsyncMock
        from best_memory.plugins.facts.evidence_chain import ChainConfig, EvidenceChainReader
        from best_memory.ports import Model

        query = 'Where did "Mira" work?'
        longer = self.source("long", "History. " * 100)
        first = self.source("first", 'Mira worked at "Atlas".')
        second = self.source("second", "Atlas is in Rome.\n")
        expected = {"query": query, "passages": [
            {"id": 0, "text": first.text}, {"id": 1, "text": second.text},
        ]}
        budget = len(json.dumps(expected, ensure_ascii=False, separators=(",", ":")))
        model = AsyncMock(spec=Model)
        model.complete_json.return_value = {"chain": [{"id": 0, "via": "Mira"}, {"id": 1, "via": "Atlas"}]}
        reader = EvidenceChainReader(ChainConfig(max_chars=budget), model)
        refs = longer.ref, first.ref, second.ref
        async with BestMemory(environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [longer, first, second])
            candidates = await engine.read_evidence_batch(self.access, refs)
            self.assertEqual(await reader.order_refs(engine, self.access, query, candidates),
                             (first.ref, second.ref, longer.ref))
            sent = model.complete_json.await_args.args[1]
            self.assertEqual((len(sent), json.loads(sent)), (budget, expected))

    async def test_text_facts_bind_to_a_unique_quote_and_exact_source_version(self):
        from unittest.mock import AsyncMock
        from best_memory import builtin_registry
        from best_memory.ports import Model
        from best_memory.runtime import EmptyConfig

        model = AsyncMock(spec=Model)
        registry = builtin_registry()
        registry.add("host.chat", "model", EmptyConfig, lambda cfg: model)
        config = {"bindings": {
            "chat": {"plugin_id": "host.chat"},
            "extract": {"plugin_id": "fact.model.review", "dependencies": {"model": "chat"},
                        "options": {"connection_id": "inline", "predicates": ["owner"], "use_occurred_at": True}},
            "review": {"plugin_id": "review.processor", "dependencies": {"reviewer": "extract"}},
        }, "processors": ["review"], "eager_processors": ["review"]}
        async with BestMemory(config, registry, environ={}) as app:
            engine = app.engine
            quote = "Atlas 的负责人是林"
            src = replace(self.source("note", f"Neo{quote}。更新📍{quote}。Mira 管理 Beta。Mira 管理 Beta。"),
                          occurred_at=datetime(2024, 1, 1, tzinfo=UTC))
            fact = dict(subject="Atlas", predicate="owner", value="林", quote=quote)
            model.complete_json.return_value = {"facts": [
                fact, fact, dict(fact, value="Mira"), dict(fact, predicate="member"),
                dict(fact, subject="Beta", value="Mira", quote="Mira 管理 Beta"),
            ]}
            with self.assertLogs("best_memory.plugins.facts.model_review", level="WARNING"):
                _, receipt = await engine.observe(self.access, self.space, [src])
            from best_memory.plugins.facts.resolution import ExplicitCorrections

            hit, = await FactReader(ExplicitCorrections()).query(engine, self.access, "Atlas", "owner")
            selector, = hit.source_selectors
            self.assertEqual((hit.subject, hit.speaker, hit.occurred_at), ("Atlas", "u", src.occurred_at))
            self.assertEqual(selector.source, src.ref)
            self.assertEqual(selector.locator["start_char"], src.text.rindex(quote))
            self.assertEqual(src.text[selector.locator["start_char"]:selector.locator["end_char"]], quote)
            self.assertFalse(await engine.run_processor(self.access, self.space, "review"))
            model.complete_json.return_value = {"facts": []}
            revised = replace(src, ref=replace(src.ref, source_version="2"), text="Pending")
            await engine.observe(self.access, self.space, [revised])
            self.assertIsNone(await engine.read_evidence(self.access, receipt.ref))
            self.assertEqual(model.complete_json.await_count, 2)

    async def test_unattributed_document_facts_are_grounded_and_queryable_as_directed_relations(self):
        from unittest.mock import AsyncMock
        from best_memory import builtin_registry
        from best_memory.plugins.facts.contracts import FactHop
        from best_memory.plugins.facts.resolution import ExplicitCorrections
        from best_memory.ports import Model
        from best_memory.runtime import EmptyConfig

        model = AsyncMock(spec=Model)
        manages = "Lina manages Atlas"
        location = "Lina works in Oslo"
        source = replace(self.source("directory", f"{manages}. {location}. Lina owns a bicycle."), speaker="",
                         occurred_at=datetime(2025, 5, 1, tzinfo=UTC))
        model.complete_json.return_value = {"facts": [
            dict(subject="Lina", predicate="manages", value="Atlas", quote=manages),
            dict(subject="Lina", predicate="works in", value="Oslo", quote=location),
            dict(subject="Lina", predicate="owns", value="Atlas", quote=manages),
            dict(subject="Lina", predicate="manage", value="Atlas", quote=manages),
        ]}
        registry = builtin_registry()
        registry.add("host.chat", "model", EmptyConfig, lambda _: model)
        config = {"bindings": {
            "chat": {"plugin_id": "host.chat"},
            "extract": {"plugin_id": "fact.model.review", "dependencies": {"model": "chat"},
                        "options": {"connection_id": "inline", "quote_predicate": True}},
            "review": {"plugin_id": "review.processor", "dependencies": {"reviewer": "extract"}},
        }, "processors": ["review"], "eager_processors": ["review"]}
        async with BestMemory(config, registry, environ={}) as app:
            engine = app.engine
            with self.assertLogs("best_memory.plugins.facts.model_review", level="WARNING"):
                await engine.observe(self.access, self.space, [source])
            reader = FactReader(ExplicitCorrections())
            path, = await reader.paths(engine, self.access, "Atlas", (FactHop("manages", reverse=True), "works in"),
                                       valid_at=datetime(2025, 4, 1, tzinfo=UTC))
            self.assertEqual([(fact.predicate, fact.value) for fact in path],
                             [("manages", "Atlas"), ("works in", "Oslo")])
            for fact, quote in zip(path, (manages, location), strict=True):
                selector, = fact.source_selectors
                self.assertEqual(selector.source, source.ref)
                self.assertEqual(source.text[selector.locator["start_char"]:selector.locator["end_char"]], quote)
                self.assertEqual(fact.speaker, "")
                self.assertEqual((fact.occurred_at, fact.valid_from), (source.occurred_at, None))
            self.assertFalse(await reader.query(engine, self.access, "Lina", "owns"))
            self.assertFalse(await reader.query(engine, self.access, "Lina", "manage"))

    async def test_fact_grounding_confirmation_cannot_publish_a_negated_proposal(self):
        import json
        from unittest.mock import AsyncMock

        from best_memory import builtin_registry
        from best_memory.plugins.facts.resolution import ExplicitCorrections
        from best_memory.ports import Model
        from best_memory.runtime import EmptyConfig

        positive = "Lina manages Atlas."
        negative = "Lina manages Boreal"
        source = self.source("directory", f"{positive} It is false that {negative}.")
        model = AsyncMock(spec=Model)
        proposals = {"facts": [
            {"subject": "Lina", "predicate": "manages", "value": "Atlas", "quote": positive},
            {"subject": "Lina", "predicate": "manages", "value": "Boreal", "quote": negative},
        ]}
        model.complete_json.side_effect = [proposals, {"accepted": [0, 2]}, proposals, {"accepted": [0]}]
        registry = builtin_registry()
        registry.add("host.chat", "model", EmptyConfig, lambda _: model)
        config = {"bindings": {
            "chat": {"plugin_id": "host.chat"},
            "extract": {"plugin_id": "fact.model.review", "dependencies": {"model": "chat"},
                        "options": {"connection_id": "inline", "predicates": ["manages"], "confirm_grounding": True}},
            "review": {"plugin_id": "review.processor", "dependencies": {"reviewer": "extract"}},
        }, "processors": ["review"]}
        async with BestMemory(config, registry=registry, environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [source])
            reader = FactReader(ExplicitCorrections())
            with self.assertRaisesRegex(ValueError, "Invalid fact grounding confirmation"):
                await engine.run_processor(self.access, self.space, "review")
            self.assertFalse(await reader.query(engine, self.access, "Lina", "manages"))

            await engine.run_processor(self.access, self.space, "review")
            _, negated = json.loads(model.complete_json.await_args.args[1])
            self.assertTrue(negated["before"].endswith("It is false that "))
            self.assertEqual(negated["quote"], negative)
            fact, = await reader.query(engine, self.access, "Lina", "manages")
            selector, = fact.source_selectors
            self.assertEqual(fact.value, "Atlas")
            self.assertEqual(selector.source, source.ref)
            self.assertEqual(source.text[selector.locator["start_char"]:selector.locator["end_char"]], positive)

    async def test_fact_predicate_descriptions_reach_extraction_and_directional_grounding(self):
        import json
        from unittest.mock import AsyncMock

        from best_memory import builtin_registry
        from best_memory.ports import Model
        from best_memory.runtime import EmptyConfig

        source = self.source("registry", "Meridian is looked after by Rowan.")
        direction = {"custodian": "Subject is the system. Value is its custodian."}
        model = AsyncMock(spec=Model)

        def complete(_, payload, **options):
            request = json.loads(payload)
            if isinstance(request, dict):
                self.assertEqual(request["predicates"], direction)
                return {"facts": [
                    {"subject": subject, "predicate": "custodian", "value": value, "quote": source.text}
                    for subject, value in (("Rowan", "Meridian"), ("Meridian", "Rowan"))
                ]}
            self.assertEqual([item["predicate_description"] for item in request], [direction["custodian"]] * 2)
            return {"accepted": [i for i, item in enumerate(request) if item["statement"]["subject"] == "Meridian"]}

        model.complete_json.side_effect = complete
        registry = builtin_registry()
        registry.add("host.chat", "model", EmptyConfig, lambda _: model)
        config = {"bindings": {
            "model": {"plugin_id": "host.chat"},
            "extract": {"plugin_id": "fact.model.review", "dependencies": {"model": "model"}, "options": {
                "connection_id": "inline", "predicates": direction, "confirm_grounding": True,
            }},
            "review": {"plugin_id": "review.processor", "dependencies": {"reviewer": "extract"}},
            "resolver": {"plugin_id": "fact.corrections"},
            "facts": {"plugin_id": "fact.reader", "dependencies": {"resolver": "resolver"}},
        }, "processors": ["review"], "eager_processors": ["review"]}
        async with BestMemory(config, registry, environ={}) as app:
            await app.engine.observe(self.access, self.space, [source])
            reader = app.runtime.get("facts", FactReader)
            hit, = await reader.query(app.engine, self.access, "Meridian", "custodian")
            self.assertEqual((hit.value, hit.sources), ("Rowan", (source.ref,)))
            self.assertEqual(await reader.query(app.engine, self.access, "Rowan", "custodian"), ())

    async def test_batch_facts_use_only_the_indexed_message_and_its_speaker(self):
        from unittest.mock import AsyncMock
        from best_memory.ports import Model
        from best_memory.plugins.formation.processors import ReviewProcessor
        from best_memory.plugins.facts.model_review import (
            ModelFactConfig, ModelFactReviewer, SpeakerSubjectConfig, SpeakerSubjects,
        )

        model = AsyncMock(spec=Model)
        reviewer = ModelFactReviewer(
            ModelFactConfig("inline", ("format",), batch_chars=24), model,
            SpeakerSubjects(SpeakerSubjectConfig(("I",))),
        )
        first = self.source("first", "I prefer PDF")
        second = self.source("second", "I prefer CSV")
        third = replace(self.source("third", first.text), speaker="v")
        pdf = dict(subject="I", predicate="format", value="PDF", quote=first.text)
        csv = dict(pdf, value="CSV", quote=second.text)
        async with BestMemory(environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [first, second, third])
            processor = ReviewProcessor(reviewer)
            model.complete_json.return_value = {"facts": [dict(pdf, index=True)]}
            with self.assertRaisesRegex(ValueError, "source index"):
                await processor.run(engine, self.access, self.space, "fact")
            model.complete_json.side_effect = [
                {"facts": [dict(csv, index=1), dict(pdf, index=1), dict(pdf, index=0)]},
                {"facts": [dict(pdf, subject="i")]},
            ]
            with self.assertLogs("best_memory.plugins.facts.model_review", level="WARNING"):
                receipts = await processor.run(engine, self.access, self.space, "fact")
            records = [await engine.store.record(r.ref) for r in receipts]
            self.assertCountEqual(
                [(r.subject, r.sources, r.claims[0].value) for r in records],
                [("u", (first.ref,), "PDF"), ("u", (second.ref,), "CSV"), ("v", (third.ref,), "PDF")],
            )

    async def test_numbered_fact_citations_bind_repeated_text_to_the_chosen_source_segment(self):
        from unittest.mock import AsyncMock

        from best_memory.plugins.facts.model_review import ModelFactConfig, ModelFactReviewer
        from best_memory.plugins.formation.processors import ReviewProcessor
        from best_memory.ports import Model

        first = self.source("first", "Atlas uses PDF.\nAtlas uses PDF.")
        cited_person = "A. Mina Chen reports to J. R. Lowe."
        second = self.source("second", cited_person + " Atlas uses HTML.")
        atlas = dict(subject="Atlas", predicate="uses", value="PDF", index=0, evidence_index=1)
        person = dict(subject="A. Mina Chen", predicate="reports to", value="J. R. Lowe", index=1, evidence_index=0)
        model = AsyncMock(spec=Model)
        model.complete_json.return_value = {"facts": [atlas, person, dict(atlas, index=1),
                                                     dict(person, evidence_index=3)]}
        config = ModelFactConfig("inline", quote_predicate=True, batch_chars=100, citation_mode="segment")
        async with BestMemory(environ={}) as app:
            await app.engine.observe(self.access, self.space, [first, second])
            reviewer = ReviewProcessor(ModelFactReviewer(config, model))
            with self.assertLogs("best_memory.plugins.facts.model_review", level="WARNING"):
                receipts = await reviewer.run(app.engine, self.access, self.space, "relations")
            records = [await app.engine.store.record(receipt.ref) for receipt in receipts]
            self.assertEqual([(record.subject, record.claims[0].value) for record in records],
                             [("Atlas", "PDF"), ("A. Mina Chen", "J. R. Lowe")])
            models = [(first, "Atlas uses PDF."), (second, cited_person)]
            for record, (source, cited) in zip(records, models, strict=True):
                selector, = record.source_selectors
                start, end = selector.locator["start_char"], selector.locator["end_char"]
                self.assertEqual((selector.source, source.text[start:end]), (source.ref, cited))
                self.assertEqual(start, source.text.rfind(cited))

    async def test_long_source_fact_window_keeps_an_initialled_subject_with_its_citation(self):
        import json
        from unittest.mock import AsyncMock

        from best_memory.plugins.facts.model_review import ModelFactConfig, ModelFactReviewer
        from best_memory.plugins.formation.processors import ReviewProcessor
        from best_memory.ports import Model

        quote = "A. Mina Chen reports to J. R. Lowe."
        source = self.source("long", "Log: " + "ordinary " * 4 + "Done. " + quote)
        model = AsyncMock(spec=Model)

        def extract(_system, prompt, **_):
            segments = json.loads(prompt)["evidence"]
            assert sum(map(len, segments)) <= 64
            return {"facts": [
                dict(subject="A. Mina Chen", predicate="reports to", value="J. R. Lowe", evidence_index=i)
                for i, segment in enumerate(segments) if segment.strip() == quote
            ]}

        model.complete_json.side_effect = extract
        config = ModelFactConfig("inline", quote_predicate=True, source_window_chars=64, citation_mode="segment")
        async with BestMemory(environ={}) as app:
            await app.engine.observe(self.access, self.space, [source])
            reviewer = ReviewProcessor(ModelFactReviewer(config, model))
            receipt, = await reviewer.run(app.engine, self.access, self.space, "relations")
            record = await app.engine.store.record(receipt.ref)
            self.assertEqual((record.subject, record.claims[0].value), ("A. Mina Chen", "J. R. Lowe"))
            selector, = record.source_selectors
            start, end = selector.locator["start_char"], selector.locator["end_char"]
            self.assertEqual((selector.source, source.text[start:end].strip()), (source.ref, quote))

    async def test_numbered_source_keeps_list_markers_with_fact_citations(self):
        import json
        from unittest.mock import AsyncMock

        from best_memory.plugins.facts.model_review import ModelFactConfig, ModelFactReviewer
        from best_memory.plugins.formation.processors import ReviewProcessor
        from best_memory.ports import Model

        quotes = ("12. Nora operates Arden.", "13. Veda operates Oriel.")
        source = self.source("register", f"The register is current. {quotes[0]} {quotes[1]}")
        width = source.text.index(" Veda")
        model = AsyncMock(spec=Model)

        def extract(_system, prompt, **_):
            passages = json.loads(prompt)["evidence"]
            return {"facts": [
                dict(subject=subject, predicate="operates", value=value, evidence_index=i)
                for i, passage in enumerate(passages)
                for quote, subject, value in zip(quotes, ("Nora", "Veda"), ("Arden", "Oriel"), strict=True)
                if passage.strip() == quote
            ]}

        model.complete_json.side_effect = extract
        config = ModelFactConfig("inline", quote_predicate=True, source_window_chars=width, citation_mode="segment")
        async with BestMemory(environ={}) as app:
            await app.engine.observe(self.access, self.space, [source])
            processor = ReviewProcessor(ModelFactReviewer(config, model))
            receipts = await processor.run(app.engine, self.access, self.space, "relations")
            cited = []
            for receipt in receipts:
                record = await app.engine.store.record(receipt.ref)
                selector, = record.source_selectors
                self.assertEqual(selector.source, source.ref)
                start, end = (selector.locator[key] for key in ("start_char", "end_char"))
                cited.append(source.text[start:end].strip())
            self.assertEqual(cited, list(quotes))

    async def test_named_facts_can_batch_across_speakers_without_moving_citations(self):
        from unittest.mock import AsyncMock

        from best_memory.plugins.facts.model_review import ModelFactConfig, ModelFactReviewer
        from best_memory.plugins.formation.processors import ReviewProcessor
        from best_memory.ports import Model

        first = self.source("first", "Atlas uses PDF")
        second = replace(self.source("second", "Beacon uses CSV"), speaker="v")
        atlas = dict(subject="Atlas", predicate="format", value="PDF", quote=first.text)
        beacon = dict(subject="Beacon", predicate="format", value="CSV", quote=second.text)
        model = AsyncMock(spec=Model)
        model.complete_json.return_value = {"facts": [
            dict(atlas, index=0), dict(beacon, index=0), dict(beacon, index=1),
        ]}
        config = ModelFactConfig("inline", ("format",), batch_chars=100, batch_across_speakers=True)
        processor = ReviewProcessor(ModelFactReviewer(config, model))
        async with BestMemory(environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [first, second])
            with self.assertLogs("best_memory.plugins.facts.model_review", level="WARNING"):
                receipts = await processor.run(engine, self.access, self.space, "fact")
            records = [await engine.store.record(receipt.ref) for receipt in receipts]
        model.complete_json.assert_awaited_once()
        self.assertCountEqual(
            [(row.subject, row.speaker, row.source_selectors[0].source) for row in records],
            [("Atlas", first.speaker, first.ref), ("Beacon", second.speaker, second.ref)],
        )

    async def test_windowed_facts_keep_source_coordinates_and_consolidate_duplicates(self):
        import json
        from unittest.mock import AsyncMock

        from best_memory.plugins.facts.model_review import ModelFactConfig, ModelFactReviewer
        from best_memory.plugins.formation.processors import ReviewProcessor
        from best_memory.ports import Model

        sections = (
            "🧭 The project Atlas uses PDF.\n",
            "The project Atlas uses PDF.\n",
            "For the audit, Beacon uses CSV.\n",
        )
        source = self.source("document", "".join(sections))
        atlas = dict(subject="Atlas", predicate="format", value="PDF", quote="Atlas uses PDF")
        beacon = dict(subject="Beacon", predicate="format", value="CSV", quote="Beacon uses CSV")
        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = [
            {"facts": [atlas, beacon]},  # Beacon 的引文存在于文档，却未出现在本次请求中。
            {"facts": [atlas]},
            {"facts": [beacon]},
        ]
        reviewer = ModelFactReviewer(ModelFactConfig("inline", ("format",), source_window_chars=44), model)
        async with BestMemory(environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [source])
            with self.assertLogs("best_memory.plugins.facts.model_review", level="WARNING"):
                receipts = await ReviewProcessor(reviewer).run(engine, self.access, self.space, "fact")
            records = [await engine.store.record(receipt.ref) for receipt in receipts]
            sent = [json.loads(call.args[1])["source"] for call in model.complete_json.await_args_list]
            self.assertEqual(sent, list(sections))
            self.assertEqual([record.subject for record in records], ["Atlas", "Beacon"])
            for record, proposal in zip(records, (atlas, beacon), strict=True):
                selector, = record.source_selectors
                start = source.text.index(proposal["quote"])
                self.assertEqual(selector.source, source.ref)
                self.assertEqual(dict(selector.locator),
                                 {"start_char": start, "end_char": start + len(proposal["quote"])})

    async def test_parallel_fact_windows_keep_the_first_quote_when_later_window_finishes_first(self):
        import asyncio
        import json
        from unittest.mock import AsyncMock

        from best_memory.plugins.facts.model_review import ModelFactConfig, ModelFactReviewer
        from best_memory.plugins.formation.processors import ReviewProcessor
        from best_memory.ports import Model

        first, second = "Atlas uses PDF for invoices.", "Atlas uses PDF for drafts."
        source = self.source("manual", first + "\n" + second)
        second_finished = asyncio.Event()
        completed = []

        async def extract(_system, prompt, *, schema):
            window = json.loads(prompt)["source"].strip()
            if window == first:
                await asyncio.wait_for(second_finished.wait(), timeout=2)
            else:
                second_finished.set()
            completed.append(window)
            return {"facts": [dict(subject="Atlas", predicate="format", value="PDF", quote=window)]}

        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = extract
        config = ModelFactConfig("inline", ("format",), source_window_chars=len(first) + 1, max_parallel_windows=2)
        processor = ReviewProcessor(ModelFactReviewer(config, model))
        async with BestMemory(environ={}) as app:
            await app.engine.observe(self.access, self.space, [source])
            receipt, = await processor.run(app.engine, self.access, self.space, "fact")
            record = await app.engine.store.record(receipt.ref)
            selector, = record.source_selectors
            self.assertEqual(completed, [second, first])
            self.assertEqual(selector.source, source.ref)
            self.assertEqual(dict(selector.locator), {"start_char": 0, "end_char": len(first)})

    async def test_windowed_facts_stop_before_sending_a_revised_source(self):
        from unittest.mock import AsyncMock

        from best_memory import WaitFor
        from best_memory.plugins.facts.model_review import ModelFactConfig, ModelFactReviewer
        from best_memory.plugins.formation.processors import ReviewProcessor
        from best_memory.ports import Model

        source = self.source("doc", "The project Atlas uses PDF.\nThe project Beacon uses CSV.")
        model = AsyncMock(spec=Model)
        reviewer = ModelFactReviewer(ModelFactConfig("inline", ("format",), source_window_chars=36), model)
        processor = ReviewProcessor(reviewer)
        async with BestMemory(environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [source])

            async def revise(*args, **kwargs):
                revised = replace(source, ref=replace(source.ref, source_version="2"), text="Document under review.")
                await engine.observe(self.access, self.space, [revised], wait_for=WaitFor.ACCEPTED)
                return {"facts": [dict(subject="Atlas", predicate="format", value="PDF", quote="Atlas uses PDF")]}

            model.complete_json.side_effect = revise
            with self.assertRaisesRegex(PermissionError, "Source changed before model invocation"):
                await processor.run(engine, self.access, self.space, "fact")
            model.complete_json.assert_awaited_once()
            self.assertEqual(await engine.store.offset(self.space, processor.consumer_id("fact")), 0)
            changes = await engine.store.changes(self.space, 0, 10)
            self.assertTrue(all(isinstance(change.object_ref, SourceRef) for change in changes))

    async def test_fact_review_commit_limit_resumes_after_reopening_storage(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import AsyncMock

        from best_memory import WaitFor, builtin_registry
        from best_memory.plugins.facts.resolution import ExplicitCorrections
        from best_memory.ports import Model
        from best_memory.runtime import EmptyConfig

        atlas = self.source("first", "Atlas uses PDF")
        beacon = self.source("second", "Beacon uses CSV")
        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = [
            {"facts": [dict(subject="Atlas", predicate="format", value="PDF", quote=atlas.text)]},
            TimeoutError("Formation timed out"),
            {"facts": [dict(subject="Beacon", predicate="format", value="CSV", quote=beacon.text)]},
        ]
        registry = builtin_registry()
        registry.add("host.chat", "model", EmptyConfig, lambda _: model)
        reader = FactReader(ExplicitCorrections())
        with TemporaryDirectory() as directory:
            config = {"bindings": {
                "store": {"plugin_id": "sqlite.store", "options": {"path": str(Path(directory) / "memory.sqlite3")}},
                "chat": {"plugin_id": "host.chat"},
                "relations": {"plugin_id": "fact.model.review", "dependencies": {"model": "chat"},
                              "options": {"connection_id": "inline", "predicates": ["format"], "batch_chars": 16000}},
                "review": {"plugin_id": "review.processor", "dependencies": {"reviewer": "relations"},
                           "options": {"max_events_per_commit": 1}},
            }, "processors": ["review"]}
            async with BestMemory(config, registry, environ={}) as app:
                engine = app.engine
                first, _ = await engine.observe(self.access, self.space, [atlas, beacon], wait_for=WaitFor.ACCEPTED)
                consumer = engine.processors["review"].consumer_id("review")
                with self.assertRaisesRegex(TimeoutError, "Formation timed out"):
                    await engine.run_processor(self.access, self.space, "review")
                self.assertEqual(await engine.store.offset(self.space, consumer), first.seq)
                committed, = await reader.query(engine, self.access, "Atlas", "format")
                self.assertEqual(committed.value, "PDF")
                self.assertFalse(await reader.query(engine, self.access, "Beacon", "format"))
            async with BestMemory(config, registry, environ={}) as app:
                receipt, = await app.engine.run_processor(self.access, self.space, "review")
                resumed, = await reader.query(app.engine, self.access, "Beacon", "format")
                self.assertEqual(resumed.ref, receipt.ref)
                self.assertEqual(resumed.value, "CSV")
                self.assertEqual(await reader.query(app.engine, self.access, "Atlas", "format"), (committed,))
                self.assertFalse(await app.engine.run_processor(self.access, self.space, "review"))
        self.assertEqual(model.complete_json.await_count, 3)

    async def test_profile_confirmation_rechecks_a_revised_source(self):
        from unittest.mock import AsyncMock

        from best_memory import WaitFor
        from best_memory.plugins.facts.profile import ProfileConfig, ProfileReviewer
        from best_memory.plugins.formation.processors import ReviewProcessor
        from best_memory.ports import Model

        source = self.source("preference", "I prefer PDF for invoices.")
        model = AsyncMock(spec=Model)
        reviewer = ProfileReviewer(ProfileConfig("inline", None, ("preference",), confirm_self_reports=True), model)
        processor = ReviewProcessor(reviewer)
        async with BestMemory(environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [source])

            async def revise(*args, **kwargs):
                changed = replace(source, ref=replace(source.ref, source_version="2"), text="I prefer CSV now.")
                await engine.observe(self.access, self.space, [changed], wait_for=WaitFor.ACCEPTED)
                return {"reports": [{"index": 0, "predicate": "preference"}]}

            model.complete_json.side_effect = revise
            with self.assertRaisesRegex(PermissionError, "Source changed before model invocation"):
                await processor.run(engine, self.access, self.space, "profile")
            model.complete_json.assert_awaited_once()
            self.assertEqual(await engine.store.offset(self.space, processor.consumer_id("profile")), 0)

    async def test_profile_recheck_binds_recognized_omissions_to_their_own_source_versions(self):
        import json
        from unittest.mock import AsyncMock

        from best_memory.plugins.facts.profile import ProfileConfig, ProfileReviewer
        from best_memory.plugins.formation.processors import ReviewProcessor
        from best_memory.ports import Model

        first = self.source("format", "I prefer PDF for invoices.")
        question = self.source("question", "Could you send the invoice?")
        recovered = self.source("draft", "Thanks. For drafts I use CSV.")
        quote = "For drafts I use CSV."
        model = AsyncMock(spec=Model)
        config = ProfileConfig("inline", None, ("preference",), review_unselected_reports=True)
        model.complete_json.side_effect = [
            {"reports": [{"index": 0, "predicate": "preference", "quote": first.text}]},
            {"reports": {
                "message_0": {"predicate": None, "quote": ""},
                "message_1": {"predicate": "preference", "quote": quote},
            }},
        ]
        processor = ReviewProcessor(ProfileReviewer(config, model, extract_spans=True))
        async with BestMemory(environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [first, question, recovered])
            receipts = await processor.run(engine, self.access, self.space, "profile")
            records = [await engine.store.record(receipt.ref) for receipt in receipts]

        self.assertEqual([(record.claims[0].value, record.sources) for record in records],
                         [(first.text, (first.ref,)), (quote, (recovered.ref,))])
        selector, = records[1].source_selectors
        self.assertEqual(recovered.text[selector.locator["start_char"]:selector.locator["end_char"]], quote)
        calls = model.complete_json.await_args_list
        self.assertEqual(len(calls), 2)
        revisited = json.loads(calls[1].args[1])["messages"]
        self.assertEqual([message["text"] for message in revisited], [question.text, recovered.text])

    async def test_profile_quote_repair_requires_the_declared_condition_in_the_final_quote(self):
        from unittest.mock import AsyncMock

        from best_memory.plugins.facts.profile import ProfileConfig, ProfileReviewer
        from best_memory.plugins.formation.processors import ReviewProcessor
        from best_memory.ports import Model

        restored = self.source("restored", "For draft reports only. I use CSV.")
        incomplete = self.source("incomplete", "For draft reports only. I use Markdown.")
        unsupported = self.source("unsupported", "I use XML.")
        condition = {"context": "For draft reports only"}
        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = [
            {"reports": []},
            {"reports": {
                "message_0": {"predicate": "preference", "quote": "I use CSV.", "conditions": condition},
                "message_1": {"predicate": "preference", "quote": "I use Markdown.", "conditions": condition},
                "message_2": {"predicate": "preference", "quote": "I use XML.", "conditions": condition},
            }},
            {"confirmed": [{"index": 0, "quote": restored.text}, {"index": 1, "quote": "I use Markdown."}]},
        ]
        config = ProfileConfig(
            "inline", None, ("preference",), review_unselected_reports=True, confirm_self_reports=True,
            repair_self_report_quotes=True, condition_keys=("context",),
        )
        processor = ReviewProcessor(ProfileReviewer(config, model, extract_spans=True))
        async with BestMemory(environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [restored, incomplete, unsupported])
            receipt, = await processor.run(engine, self.access, self.space, "profile")
            record = await engine.store.record(receipt.ref)

        claim, = record.claims
        self.assertEqual(claim.value, restored.text)
        self.assertEqual(claim.qualifiers["conditions"], condition)
        selector, = record.source_selectors
        self.assertEqual(selector.source, restored.ref)
        self.assertEqual(selector.locator, {"start_char": 0, "end_char": len(restored.text)})

    async def test_profile_recovery_cannot_publish_an_excerpt_rejected_by_confirmation(self):
        import json
        from unittest.mock import AsyncMock

        from best_memory.plugins.facts.profile import ProfileConfig, ProfileReviewer
        from best_memory.plugins.formation.processors import ReviewProcessor
        from best_memory.ports import Model

        first = self.source("drafts", "Could you use XML? For drafts I prefer CSV.")
        second = self.source("invoices", "Could you use JSON? For invoices I prefer PDF.")
        empty = self.source("outline", "Could you sketch the outline?")
        quote = "For drafts I prefer CSV."
        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = [
            {"reports": [{"index": 0, "predicate": "preference", "quote": "Could you use XML?"},
                         {"index": 1, "predicate": "preference", "quote": "Could you use JSON?"},
                         {"index": 2, "predicate": "preference", "quote": empty.text}]},
            {"confirmed": []},
            {"reports": {"message_0": {"predicate": "preference", "quote": quote},
                         "message_1": {"predicate": "preference", "quote": "For invoices I prefer PDF."},
                         "message_2": {"predicate": "preference", "quote": ""}}},
            {"confirmed": [{"index": 0, "quote": quote}, {"index": 1, "quote": second.text}]},
        ]
        config = ProfileConfig("inline", None, ("preference",), confirm_self_reports=True,
                               repair_self_report_quotes=True, review_distinct_after_confirmation=True)
        processor = ReviewProcessor(ProfileReviewer(config, model, extract_spans=True))
        async with BestMemory(environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [first, second, empty])
            receipt, = await processor.run(engine, self.access, self.space, "profile")
            record = await engine.store.record(receipt.ref)

        self.assertEqual((record.claims[0].value, record.sources), (quote, (first.ref,)))
        selector, = record.source_selectors
        self.assertEqual(first.text[selector.locator["start_char"]:selector.locator["end_char"]], quote)
        retry = json.loads(model.complete_json.await_args_list[2].args[1])["messages"]
        self.assertEqual([row["excluded_quotes"] for row in retry],
                         [["Could you use XML?"], ["Could you use JSON?"], [empty.text]])

    async def test_profile_quote_repair_keeps_the_original_claim_and_source_range(self):
        from unittest.mock import AsyncMock

        from best_memory.plugins.facts.profile import ProfileConfig, ProfileReviewer
        from best_memory.plugins.formation.processors import ReviewProcessor
        from best_memory.ports import Model

        qualified = "For signed invoices I prefer PDF, except for drafts."
        first = self.source("invoice", f"Thank you. {qualified} The client is waiting.")
        second = self.source("draft", "I prefer CSV for drafts. My teammate prefers PDF for drafts.")
        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = [
            {"reports": [{"index": 0, "predicate": "preference", "quote": "I prefer PDF"},
                         {"index": 1, "predicate": "preference", "quote": "I prefer CSV"}]},
            {"confirmed": [{"index": 0, "quote": qualified},
                           {"index": 1, "quote": "My teammate prefers PDF for drafts."}]},
        ]
        config = ProfileConfig("inline", None, ("preference",), confirm_self_reports=True,
                               repair_self_report_quotes=True)
        processor = ReviewProcessor(ProfileReviewer(config, model, extract_spans=True))
        async with BestMemory(environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [first, second])
            receipt, = await processor.run(engine, self.access, self.space, "profile")
            record = await engine.store.record(receipt.ref)
        self.assertEqual(record.claims[0].value, qualified)
        self.assertEqual(record.sources, (first.ref,))
        selector, = record.source_selectors
        self.assertEqual(first.text[selector.locator["start_char"]:selector.locator["end_char"]], qualified)

    async def test_scoped_self_reports_use_only_conditions_in_their_own_quote(self):
        import json
        from unittest.mock import AsyncMock

        from best_memory import builtin_registry
        from best_memory.ports import Model
        from best_memory.runtime import EmptyConfig

        night = "On night shifts I prefer PDF for invoices."
        day = "On day shifts I prefer CSV for invoices."
        general = "I prefer a brief explanation on invoices."
        forged = "I prefer paper invoices."
        source = self.source("invoice", f"{night} {day} {general} {forged}")
        model = AsyncMock(spec=Model)

        async def review(_system, prompt, *, schema):
            data = json.loads(prompt)
            if "confirmed" in schema["properties"]:
                self.assertEqual([r["conditions"] for r in data["reports"]],
                                 [{"shift": "night shifts"}, {"shift": "day shifts"}, {}])
                return {"confirmed": [0, 1, 2]}
            return {"reports": [
                {"index": 0, "predicate": "preference", "quote": quote, "conditions": {"shift": shift}}
                for quote, shift in ((night, "night shifts"), (day, "day shifts"),
                                     (general, None), (forged, "night shifts"))
            ]}

        model.complete_json.side_effect = review
        registry = builtin_registry()
        registry.add("host.chat", "model", EmptyConfig, lambda cfg: model)
        config = {"bindings": {
            "chat": {"plugin_id": "host.chat"},
            "extract": {"plugin_id": "profile.span.review", "dependencies": {"model": "chat"},
                        "options": {"connection_id": "inline", "speaker": "u", "predicates": ["preference"],
                                    "condition_keys": ["shift"], "confirm_self_reports": True}},
            "review": {"plugin_id": "review.processor", "dependencies": {"reviewer": "extract"}},
            "resolver": {"plugin_id": "fact.corrections"},
            "facts": {"plugin_id": "fact.reader", "dependencies": {"resolver": "resolver"}},
            "budget": {"plugin_id": "budget.compose"},
            "resolve": {"plugin_id": "fact.resolve.compose",
                        "dependencies": {"store": "store", "resolver": "resolver", "delegate": "budget"}},
            "recall": {"dependencies": {"composer": "resolve"}},
        }, "processors": ["review"], "eager_processors": ["review"]}

        async with BestMemory(config, registry, environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [source])
            facts = app.runtime.get("facts", FactReader)
            hits = await facts.query(engine, self.access, "u", "preference")
            self.assertEqual({hit.value for hit in hits}, {night, day, general})
            for hit in hits:
                selector, = hit.source_selectors
                self.assertEqual(selector.source, source.ref)
                start, end = selector.locator["start_char"], selector.locator["end_char"]
                self.assertEqual(source.text[start:end], hit.value)
            allowed = frozenset(hit.ref for hit in hits)
            for attributes, expected in (({}, {general}), ({"shift": "night shifts"}, {night, general}),
                                         ({"shift": "day shifts"}, {day, general})):
                scoped = await facts.query(engine, self.access, "u", "preference", context=attributes)
                self.assertEqual({hit.value for hit in scoped}, expected)
                recall = await engine.recall(self.access, "invoices", 2000, attributes=attributes,
                                             allowed_refs=allowed)
                self.assertEqual({hit.ref for hit in recall}, {hit.ref for hit in scoped})
            await engine.observe(self.access, self.space, [
                replace(source, ref=replace(source.ref, source_version="2"), text=None, withdrawn=True),
            ])
            self.assertFalse(await facts.query(engine, self.access, "u", "preference"))

    async def test_profile_truncation_splits_complete_messages_without_partial_commit(self):
        import json
        from unittest.mock import AsyncMock

        from best_memory.plugins.facts.profile import ProfileConfig, ProfileReviewer
        from best_memory.plugins.formation.processors import ReviewProcessor
        from best_memory.ports import Model, ModelOutputLimitError

        sources = [self.source("first", "I prefer PDF when I file invoices."),
                   self.source("second", "For drafts, I prefer CSV.")]
        model = AsyncMock(spec=Model)
        config = ProfileConfig("inline", None, ("preference",), truncation_split_depth=1)
        processor = ReviewProcessor(ProfileReviewer(config, model, extract_spans=True))
        fail_second = True

        async def classify(_system, prompt, *, schema):
            messages = json.loads(prompt)["messages"]
            if len(messages) > 1 or (fail_second and messages[0]["text"] == sources[1].text):
                raise ModelOutputLimitError("Output length limit reached")
            return {"reports": [{"index": 0, "predicate": "preference", "quote": messages[0]["text"]}]}

        model.complete_json.side_effect = classify
        async with BestMemory(environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, sources)
            with self.assertRaises(ModelOutputLimitError):
                await processor.run(engine, self.access, self.space, "profile")
            consumer = processor.consumer_id("profile")
            self.assertEqual(await engine.store.offset(self.space, consumer), 0)
            self.assertTrue(all(isinstance(change.object_ref, SourceRef)
                                for change in await engine.store.changes(self.space, 0, 10)))

            fail_second = False
            receipts = await processor.run(engine, self.access, self.space, "profile")
            records = [await engine.store.record(receipt.ref) for receipt in receipts]
            self.assertEqual(len(records), len(sources))
            for record, source in zip(records, sources, strict=True):
                selector, = record.source_selectors
                self.assertEqual(selector.source, source.ref)
                self.assertEqual(dict(selector.locator), {"start_char": 0, "end_char": len(source.text)})
            self.assertGreater(await engine.store.offset(self.space, consumer), 0)

    async def test_batch_note_truncation_splits_without_partial_commit(self):
        import json
        from unittest.mock import AsyncMock

        from best_memory import builtin_registry
        from best_memory.ports import Model, ModelOutputLimitError
        from best_memory.runtime import EmptyConfig

        first = self.source("first", "Use PDF for the signed invoice.")
        second = self.source("second", "Use CSV for the unapproved draft.")
        model = AsyncMock(spec=Model)
        fail_second = True

        async def propose(_system, prompt, *, schema):
            messages = json.loads(prompt)
            if len(messages) > 1 or (fail_second and messages[0]["text"] == second.text):
                raise ModelOutputLimitError("Output length limit reached")
            message, = messages
            return {"notes": [{"title": "Document format", "content": message["text"],
                               "subject": message["speaker"], "evidence": [{"index": 0, "segment": 0}],
                               "restriction": None}]}

        model.complete_json.side_effect = propose
        registry = builtin_registry()
        registry.add("test.notes_model", "model", EmptyConfig, lambda _: model)
        config = {"bindings": {
            "notes_model": {"plugin_id": "test.notes_model"},
            "notes_reviewer": {"plugin_id": "batch.model.review",
                               "options": {"citation_mode": "segment", "truncation_split_depth": 1},
                               "dependencies": {"store": "store", "model": "notes_model"}},
            "notes": {"plugin_id": "review.processor", "dependencies": {"reviewer": "notes_reviewer"}},
        }, "processors": ["notes"]}
        async with BestMemory(config, registry=registry, environ={}) as app:
            engine = app.engine
            inserted = await engine.observe(self.access, self.space, (first, second))
            with self.assertRaises(ModelOutputLimitError):
                await engine.run_processor(self.access, self.space, "notes")
            self.assertEqual(tuple(await engine.store.changes(self.space, inserted[-1].seq, 10)), ())

            fail_second = False
            receipts = await engine.run_processor(self.access, self.space, "notes")
            self.assertEqual(len(receipts), 2)
            for receipt, source in zip(receipts, (first, second), strict=True):
                record = await engine.store.record(receipt.ref)
                selector, = record.source_selectors
                self.assertEqual(selector.source, source.ref)
                self.assertEqual(dict(selector.locator), {"start_char": 0, "end_char": len(source.text)})
            self.assertFalse(await engine.run_processor(self.access, self.space, "notes"))

    async def test_semantic_episode_truncation_splits_one_source_without_losing_coordinates(self):
        import json
        from unittest.mock import AsyncMock

        from best_memory import builtin_registry
        from best_memory.ports import Model, ModelOutputLimitError
        from best_memory.runtime import EmptyConfig

        first = "Ari scheduled inspection on Monday."
        second = "Bea rescheduled the inspection to Friday."
        source = self.source("calendar", first + "\n" + second)
        model = AsyncMock(spec=Model)
        fail_second = True

        async def propose(_system, prompt, *, schema):
            message, = json.loads(prompt)
            text = message["text"].strip()
            if text == source.text or (fail_second and text == second):
                raise ModelOutputLimitError("Output length limit reached")
            note = {"title": "Inspection", "content": text, "subject": text.split()[0],
                    "evidence": [{"index": 0, "quote": text}], "restriction": None}
            if text == first:
                hidden = {**note, "subject": "Bea", "content": "An unoffered attribution"}
                return {"notes": [hidden, note]}
            self.assertEqual(text, second)
            return {"notes": [note]}

        model.complete_json.side_effect = propose
        registry = builtin_registry()
        registry.add("test.document_model", "model", EmptyConfig, lambda _: model)
        config = {"bindings": {
            "document_model": {"plugin_id": "test.document_model"},
            "document_reviewer": {"plugin_id": "semantic.episode.review",
                                  "options": {"truncation_split_depth": 1},
                                  "dependencies": {"store": "store", "model": "document_model"}},
            "notes": {"plugin_id": "review.processor", "dependencies": {"reviewer": "document_reviewer"}},
        }, "processors": ["notes"]}
        async with BestMemory(config, registry=registry, environ={}) as app:
            engine = app.engine
            inserted, = await engine.observe(self.access, self.space, (source,))
            with self.assertRaises(ModelOutputLimitError):
                await engine.run_processor(self.access, self.space, "notes")
            self.assertEqual(tuple(await engine.store.changes(self.space, inserted.seq, 10)), ())

            fail_second = False
            receipt, = await engine.run_processor(self.access, self.space, "notes")
            record = await engine.store.record(receipt.ref)
            self.assertEqual(record.content, first + "\n" + second)
            self.assertEqual(record.subject, "Ari")
            self.assertEqual(record.sources, (source.ref,))
            self.assertEqual(
                [dict(selector.locator) for selector in record.source_selectors],
                [{"start_char": 0, "end_char": len(first)},
                 {"start_char": len(first) + 1, "end_char": len(source.text)}],
            )
            self.assertFalse(await engine.run_processor(self.access, self.space, "notes"))

    async def test_request_criteria_truncation_preserves_restriction_across_source_halves(self):
        import json
        from unittest.mock import AsyncMock

        from best_memory import builtin_registry
        from best_memory.ports import Model, ModelOutputLimitError
        from best_memory.runtime import EmptyConfig

        request = "Send me the signed report as a PDF."
        restriction = "Do not keep this document request."
        plain = replace(self.source("request", request + "\n" + restriction), speaker="user")
        model = AsyncMock(spec=Model)

        async def propose(_system, prompt, *, schema):
            message, = json.loads(prompt)
            text = message["text"].strip()
            if text == plain.text:
                raise ModelOutputLimitError("Output length limit reached")
            if text == request:
                return {"requests": [{"index": 0, "quote": request}], "restrictions": []}
            self.assertEqual(text, restriction)
            return {"requests": [], "restrictions": [{"index": 0, "quote": restriction}]}

        model.complete_json.side_effect = propose
        registry = builtin_registry()
        registry.add("test.criteria_document_model", "model", EmptyConfig, lambda _: model)
        config = {"bindings": {
            "criteria_model": {"plugin_id": "test.criteria_document_model"},
            "criteria": {"plugin_id": "request.criteria.review",
                         "options": {"speakers": ["user"], "truncation_split_depth": 1},
                         "dependencies": {"model": "criteria_model", "store": "store"}},
            "notes": {"plugin_id": "review.processor", "dependencies": {"reviewer": "criteria"}},
        }, "processors": ["notes"]}
        async with BestMemory(config, registry=registry, environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, (plain,))
            receipt, = await engine.run_processor(self.access, self.space, "notes")
            record = await engine.store.record(receipt.ref)
            self.assertEqual(record.use_restrictions, (restriction,))
            self.assertEqual(record.sources, (plain.ref,))
            self.assertEqual(model.complete_json.await_count, 3)

    async def test_fact_truncation_splits_batch_then_source_without_partial_commit(self):
        import json
        from unittest.mock import AsyncMock

        from best_memory.plugins.facts.model_review import ModelFactConfig, ModelFactReviewer
        from best_memory.plugins.formation.processors import ReviewProcessor
        from best_memory.ports import Model, ModelOutputLimitError

        left = "Atlas uses PDF.\n"
        right = "Beacon uses CSV in the audit."
        other = "Delta uses TSV."
        document = self.source("document", left + right)
        message = self.source("message", other)
        proposals = {
            left: ("Atlas", "PDF"), right: ("Beacon", "CSV"), other: ("Delta", "TSV"),
        }
        fail_right = True
        sent = []

        async def extract(_system, prompt, *, schema):
            payload = json.loads(prompt)
            body = payload.get("source")
            sent.append(body if body is not None else tuple(row["text"] for row in payload["sources"]))
            if body not in proposals or (fail_right and body == right):
                raise ModelOutputLimitError("Output length limit reached")
            subject, value = proposals[body]
            return {"facts": [dict(subject=subject, predicate="format", value=value, quote=body.strip())]}

        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = extract
        config = ModelFactConfig("inline", ("format",), batch_chars=200, truncation_split_depth=2)
        processor = ReviewProcessor(ModelFactReviewer(config, model))
        async with BestMemory(environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [document, message])
            with self.assertRaises(ModelOutputLimitError):
                await processor.run(engine, self.access, self.space, "fact")
            self.assertEqual(await engine.store.offset(self.space, processor.consumer_id("fact")), 0)
            changes = await engine.store.changes(self.space, 0, 10)
            self.assertTrue(all(isinstance(change.object_ref, SourceRef) for change in changes))

            fail_right = False
            sent.clear()
            receipts = await processor.run(engine, self.access, self.space, "fact")
            rows = [await engine.store.record(receipt.ref) for receipt in receipts]
            self.assertEqual(sent, [(left + right, other), left + right, left, right, other])
            self.assertEqual([row.subject for row in rows], ["Atlas", "Beacon", "Delta"])
            selector, = rows[1].source_selectors
            self.assertEqual(selector.source, document.ref)
            self.assertEqual(dict(selector.locator), {"start_char": len(left), "end_char": len(document.text)})

    async def test_first_person_facts_use_stable_participant_ids(self):
        import json
        from unittest.mock import AsyncMock

        from best_memory import builtin_registry
        from best_memory.ports import Model
        from best_memory.runtime import EmptyConfig

        sources = [
            replace(self.source(str(day), f"I prefer {value}"), speaker=name,
                    locator={"account_id": account} if account else {},
                    occurred_at=datetime(2025, 7, day, tzinfo=UTC))
            for day, (name, account, value) in enumerate([
                ("Alex", "person-a", "PDF"), ("Taylor", "person-a", "CSV"),
                ("Taylor", "person-b", "HTML"), ("Taylor", None, "TXT"),
            ], 1)
        ]

        async def extract(system, prompt, *, schema):
            payload = json.loads(prompt)
            if "sources" in payload:
                self.assertEqual([s["text"] for s in payload["sources"]], [s.text for s in sources[:2]])
                return {"facts": [dict(subject="I", predicate="format", value=s["text"].split()[-1],
                                       quote=s["text"], index=s["index"]) for s in payload["sources"]]}
            self.assertEqual(payload["source"], sources[2].text)
            return {"facts": [dict(subject="I", predicate="format", value="HTML", quote=sources[2].text)]}

        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = extract
        registry = builtin_registry()
        registry.add("host.model", "model", EmptyConfig, lambda _: model)
        config = {"bindings": {
            "model": {"plugin_id": "host.model"},
            "subjects": {"plugin_id": "fact.speaker.subject", "options": {
                "first_person": ["I"], "participant_locator_key": "account_id",
            }},
            "facts": {"plugin_id": "fact.model.review", "dependencies": {"model": "model", "subjects": "subjects"},
                      "options": {"connection_id": "inline", "predicates": ["format"],
                                  "batch_chars": 1024, "use_occurred_at": True}},
            "formation": {"plugin_id": "review.processor", "dependencies": {"reviewer": "facts"}},
            "resolve": {"plugin_id": "fact.latest", "options": {"predicates": ["format"]}},
            "reader": {"plugin_id": "fact.reader", "dependencies": {"resolver": "resolve"}},
        }, "processors": ["formation"], "eager_processors": ["formation"]}
        async with BestMemory(config, registry, environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, sources)
            reader = app.runtime.get("reader", FactReader)
            old, = await reader.query(engine, self.access, "person-a", "format", valid_at=sources[0].occurred_at)
            current, = await reader.query(engine, self.access, "person-a", "format")
            other, = await reader.query(engine, self.access, "person-b", "format")
            self.assertEqual([(item.speaker, item.value, item.sources) for item in (old, current, other)], [
                ("Alex", "PDF", (sources[0].ref,)), ("Taylor", "CSV", (sources[1].ref,)),
                ("Taylor", "HTML", (sources[2].ref,)),
            ])
            self.assertFalse(await reader.query(engine, self.access, "Taylor", "format"))
            self.assertEqual(model.complete_json.await_count, 2)

    async def test_fact_source_speakers_limit_model_inputs_and_keep_quoted_conditions(self):
        import json
        from unittest.mock import AsyncMock

        from best_memory import builtin_registry
        from best_memory.ports import Model
        from best_memory.runtime import EmptyConfig

        sources = [
            replace(self.source("morning", "I prefer tea on workdays."), speaker="user"),
            replace(self.source("suggestion", "I prefer juice on workdays."), speaker="assistant"),
            replace(self.source("holiday", "I prefer coffee on holidays."), speaker="user"),
        ]

        async def extract(system, prompt, *, schema):
            offered = json.loads(prompt)["sources"]
            self.assertEqual([row["text"] for row in offered], [sources[0].text, sources[2].text])
            return {"facts": [
                {"index": row["index"], "subject": "I", "predicate": "drink",
                 "value": value, "conditions": {"occasion": occasion}, "quote": row["text"]}
                for row, (occasion, value) in zip(offered, (("workdays", "tea"), ("holidays", "coffee")), strict=True)
            ]}

        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = extract
        registry = builtin_registry()
        registry.add("host.model", "model", EmptyConfig, lambda _: model)
        config = {"bindings": {
            "model": {"plugin_id": "host.model"},
            "subjects": {"plugin_id": "fact.speaker.subject", "options": {"first_person": ["I"]}},
            "extractor": {"plugin_id": "fact.model.review", "dependencies": {"model": "model", "subjects": "subjects"},
                          "options": {"connection_id": "inline", "predicates": ["drink"], "batch_chars": 1000,
                                      "condition_keys": ["occasion"], "source_speakers": ["user"]}},
            "formation": {"plugin_id": "review.processor", "dependencies": {"reviewer": "extractor"}},
            "resolve": {"plugin_id": "fact.corrections"},
            "reader": {"plugin_id": "fact.reader", "dependencies": {"resolver": "resolve"}},
        }, "processors": ["formation"], "eager_processors": ["formation"]}
        async with BestMemory(config, registry, environ={}) as app:
            await app.engine.observe(self.access, self.space, sources)
            reader = app.runtime.get("reader", FactReader)
            for source, occasion, value in ((sources[0], "workdays", "tea"), (sources[2], "holidays", "coffee")):
                fact, = await reader.query(app.engine, self.access, "user", "drink", context={"occasion": occasion})
                self.assertEqual(fact.value, value)
                self.assertEqual(fact.sources, (source.ref,))
                selector, = fact.source_selectors
                start, end = (selector.locator[k] for k in ("start_char", "end_char"))
                self.assertEqual(source.text[start:end], source.text)
            self.assertFalse(await reader.query(app.engine, self.access, "assistant", "drink"))
            model.complete_json.assert_awaited_once()

    async def test_keyed_text_facts_keep_equal_values_for_different_quoted_items(self):
        from unittest.mock import AsyncMock
        from best_memory.plugins.facts.model_review import ModelFactConfig, ModelFactReviewer
        from best_memory.ports import Model
        from types import SimpleNamespace

        model = AsyncMock(spec=Model)
        reviewer = ModelFactReviewer(ModelFactConfig("inline", ("format",), keyed=True), model)
        quote = "Lin chose PDF for reports and invoices."
        source = self.source("settings", quote + " Receipts pending.")
        model.complete_json.return_value = {"facts": [
            dict(subject="Lin", predicate="format", key=k, value="PDF", quote=quote)
            for k in ("reports", "invoices", "Receipts")
        ]}
        with self.assertLogs("best_memory.plugins.facts.model_review", level="WARNING"):
            proposals = await reviewer.review(self.access, source, SimpleNamespace(event_id="event"))
        self.assertEqual([p.record.claims[0].value for p in proposals],
                         [{"key": "reports", "value": "PDF"}, {"key": "invoices", "value": "PDF"}])

    async def test_text_correction_only_resolves_an_earlier_quoted_value_for_the_same_item(self):
        import json
        from unittest.mock import AsyncMock
        from best_memory import builtin_registry
        from best_memory.ports import Model
        from best_memory.runtime import EmptyConfig

        entries = (
            ("reports-eu", 1, "reports", "EU", "PDF", None, "Lin exports reports in EU as PDF."),
            ("reports-asia", 1, "reports", "Asia", "PDF", None, "Lin exports reports in Asia as PDF."),
            ("invoices-eu", 1, "invoices", "EU", "PDF", None, "Lin exports invoices in EU as PDF."),
            ("replace-eu", 3, "reports", "EU", "CSV", "PDF", "Lin changed reports in EU from PDF to CSV."),
            ("add-eu", 4, "reports", "EU", "JSON", "CSV", "Lin also exports reports in EU as JSON."),
            ("restore-eu", 5, "reports", "EU", "PDF", None, "Lin again exports reports in EU as PDF."),
        )
        drafts = {
            quote: {"facts": [dict(subject="Lin", predicate="format", key=key, value=value, quote=quote,
                                    previous_value=previous, conditions={"region": region})]}
            for _, _, key, region, value, previous, quote in entries
        }
        sources = {
            label: replace(self.source(label, quote), occurred_at=datetime(2024, 1, day, tzinfo=UTC))
            for label, day, _, _, _, _, quote in entries
        }
        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = lambda _, payload, **kwargs: drafts[json.loads(payload)["source"]]
        registry = builtin_registry()
        registry.add("host.chat", "model", EmptyConfig, lambda cfg: model)
        config = {"bindings": {
            "model": {"plugin_id": "host.chat"},
            "extract": {"plugin_id": "fact.model.review", "dependencies": {"model": "model"},
                        "options": {"connection_id": "inline", "predicates": ["format"], "keyed": True,
                                    "condition_keys": ["region"], "use_occurred_at": True,
                                    "extract_corrections": True}},
            "review": {"plugin_id": "review.processor", "dependencies": {"reviewer": "extract"}},
            "resolver": {"plugin_id": "fact.corrections"},
            "reader": {"plugin_id": "fact.reader", "dependencies": {"resolver": "resolver"}},
            "budget": {"plugin_id": "budget.compose"},
            "resolve": {"plugin_id": "fact.resolve.compose",
                        "dependencies": {"store": "store", "resolver": "resolver", "delegate": "budget"}},
            "recall": {"dependencies": {"composer": "resolve"}},
        }, "processors": ["review"], "eager_processors": ["review"]}
        async with BestMemory(config, registry, environ={}) as app:
            engine = app.engine
            # 先提交更正，再补录它所指的原陈述。条件、项目和时间仍决定匹配关系。
            order = ("replace-eu", "reports-asia", "invoices-eu", "reports-eu", "add-eu", "restore-eu")
            with self.assertLogs("best_memory.plugins.facts.model_review", level="WARNING"):
                await engine.observe(self.access, self.space, [sources[name] for name in order])
            reader = app.runtime.get("reader", FactReader)

            async def labels(valid_at=None):
                results = await reader.query(engine, self.access, "Lin", "format", valid_at=valid_at)
                return {hit.sources[0].source_id for hit in results}

            self.assertEqual(await labels(datetime(2024, 1, 2, tzinfo=UTC)),
                             {"reports-eu", "reports-asia", "invoices-eu"})
            now = {"replace-eu", "reports-asia", "invoices-eu", "add-eu", "restore-eu"}
            self.assertEqual(await labels(), now)
            hits = await engine.recall(self.access, "Lin format", 5000)
            self.assertEqual({hit.sources[0].source_id for hit in hits if hit.layer == "fact"}, now)
            replace_src = sources["replace-eu"]
            await engine.observe(self.access, self.space, [replace(
                replace_src, ref=replace(replace_src.ref, source_version="2"), text=None, withdrawn=True,
            )])
            self.assertEqual(await labels(), now - {"replace-eu"} | {"reports-eu"})

    async def test_separate_fact_correction_pass_preserves_ordinary_facts_and_replaces_only_matching_claim(self):
        import json
        from unittest.mock import AsyncMock
        from best_memory import builtin_registry
        from best_memory.ports import Model
        from best_memory.runtime import EmptyConfig

        old = "Lin exports reports in EU as PDF."
        updated = "Lin changed reports in EU from PDF to CSV."
        unrelated = "Lin also exports reports in Asia as CSV."
        ordinary = {
            old: [dict(subject="Lin", predicate="format", value="PDF", conditions={"region": "EU"}, quote=old)],
            updated + " " + unrelated: [
                dict(subject="Lin", predicate="format", value="CSV", conditions={"region": region}, quote=quote)
                for region, quote in (("EU", updated), ("Asia", unrelated))
            ],
        }
        model = AsyncMock(spec=Model)

        def proposals(_, payload, *, schema):
            text = json.loads(payload)["source"]
            facts = ordinary[text]
            fields = schema["properties"]["facts"]["items"]["properties"]
            if "previous_value" not in fields:
                return {"facts": facts}
            return {"facts": [] if text == old else [dict(facts[0], previous_value="PDF")]}

        model.complete_json.side_effect = proposals
        registry = builtin_registry()
        registry.add("host.chat", "model", EmptyConfig, lambda cfg: model)
        config = {"bindings": {
            "model": {"plugin_id": "host.chat"},
            "facts": {"plugin_id": "fact.model.review", "dependencies": {"model": "model"},
                      "options": {"connection_id": "inline", "predicates": ["format"], "condition_keys": ["region"],
                                  "use_occurred_at": True, "extract_corrections": True,
                                  "separate_correction_pass": True}},
            "review": {"plugin_id": "review.processor", "dependencies": {"reviewer": "facts"}},
            "resolver": {"plugin_id": "fact.corrections"},
            "reader": {"plugin_id": "fact.reader", "dependencies": {"resolver": "resolver"}},
        }, "processors": ["review"]}
        previous = replace(self.source("old", old), occurred_at=datetime(2024, 1, 1, tzinfo=UTC))
        change = replace(self.source("update", updated + " " + unrelated),
                         occurred_at=datetime(2024, 2, 1, tzinfo=UTC))
        async with BestMemory(config, registry, environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [previous, change])
            revisions = await engine.run_processor(self.access, self.space, "review")
            self.assertEqual(len(revisions), 3)
            reader = app.runtime.get("reader", FactReader)
            current = await reader.query(engine, self.access, "Lin", "format")
            self.assertCountEqual([(r.value, r.conditions, r.sources) for r in current], [
                ("CSV", {"region": "EU"}, (change.ref,)), ("CSV", {"region": "Asia"}, (change.ref,)),
            ])
            for item in current:
                selector, = item.source_selectors
                raw = await engine.read_evidence(self.access, selector.source)
                self.assertEqual(raw.text[selector.locator["start_char"]:selector.locator["end_char"]],
                                 updated if item.conditions["region"] == "EU" else unrelated)
            past, = await reader.query(engine, self.access, "Lin", "format",
                                      valid_at=datetime(2024, 1, 15, tzinfo=UTC))
            self.assertEqual((past.value, past.sources), ("PDF", (previous.ref,)))
            self.assertEqual(await engine.run_processor(self.access, self.space, "review"), [])
            self.assertEqual(model.complete_json.await_count, 4)

    async def test_curated_correction_requires_different_grounded_originals_and_matching_conditions(self):
        import json
        from unittest.mock import AsyncMock

        from best_memory import SourceSelector, builtin_registry
        from best_memory.ports import Model
        from best_memory.runtime import EmptyConfig

        original = self.source("first-session", "Atlas uses PDF for invoices in Europe.")
        unrelated = self.source("other-session", "Atlas uses XML for invoices in Asia.")
        latest = self.source("later-session", "Correction to my earlier European invoice format: Atlas now uses CSV.")
        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = [
            {"earlier": 0, "quote": "Correction to my earlier European invoice format"},
            {"explicitly_supersedes": True, "same_scope": True},
        ]
        registry = builtin_registry()
        registry.add("host.chat", "model", EmptyConfig, lambda _: model)
        config = {"bindings": {
            "model": {"plugin_id": "host.chat"},
            "correction": {"plugin_id": "fact.corrections.curate", "dependencies": {"store": "store", "model": "model"}},
            "curate": {"plugin_id": "curate.processor", "dependencies": {"curator": "correction"}},
            "resolver": {"plugin_id": "fact.corrections"},
            "reader": {"plugin_id": "fact.reader", "dependencies": {"resolver": "resolver"}},
        }, "processors": ["curate"]}

        def atom(source, value, region, month):
            return MemoryAtom(MemoryRef(self.space, source.ref.source_id, 1), "Atlas", "invoice format", value,
                              (source.ref,), valid_from=datetime(2024, month, 1, tzinfo=UTC),
                              source_selectors=(SourceSelector(source.ref, {"start_char": 0, "end_char": len(source.text)}),),
                              conditions={"region": region})

        earlier, other, newer = (atom(original, "PDF", "Europe", 1), atom(unrelated, "XML", "Asia", 2),
                                  atom(latest, "CSV", "Europe", 3))
        async with BestMemory(config, registry, environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, (original, unrelated, latest))
            for fact in (earlier, other, newer):
                await engine.publish(self.access, fact.revision(fact.ref.memory_id))
            receipt, = await engine.run_processor(self.access, self.space, "curate")
            self.assertEqual(model.complete_json.await_count, 2)
            submitted = json.loads(model.complete_json.await_args_list[0].args[1])
            self.assertEqual([row["quote"] for row in submitted["earlier"]], [original.text])
            corrected = await engine.store.record(receipt.ref)
            self.assertEqual(corrected.parents, (earlier.ref, newer.ref))
            self.assertEqual(corrected.sources, (original.ref, latest.ref))
            self.assertEqual(corrected.claims[0].value, "CSV")
            self.assertEqual(corrected.claims[0].qualifiers["links"], [["corrects", earlier.ref.memory_id, 1]])
            reader = app.runtime.get("reader", FactReader)
            current = await reader.query(engine, self.access, "Atlas", "invoice format", context={"region": "Europe"})
            self.assertEqual({item.value for item in current}, {"CSV"})
            past, = await reader.query(engine, self.access, "Atlas", "invoice format", context={"region": "Europe"},
                                       valid_at=datetime(2024, 2, 15, tzinfo=UTC))
            self.assertEqual(past.ref, earlier.ref)

            model.complete_json.side_effect = [{"earlier": 0, "quote": "This replaces the previous rule"}]
            unsupported = self.source("observed", "Atlas also shared an ODS invoice in Europe.")
            await engine.observe(self.access, self.space, [unsupported])
            await engine.publish(self.access, atom(unsupported, "ODS", "Europe", 4).revision("observed"))
            self.assertEqual(await engine.run_processor(self.access, self.space, "curate"), [])
            self.assertEqual(model.complete_json.await_count, 3)

            model.complete_json.side_effect = [
                {"earlier": 0, "quote": "Only for the audit"},
                {"explicitly_supersedes": True, "same_scope": False},
            ]
            exception = self.source("temporary", "Only for the audit, Atlas uses XML for invoices in Europe.")
            await engine.observe(self.access, self.space, [exception])
            await engine.publish(self.access, atom(exception, "XML", "Europe", 5).revision("temporary"))
            self.assertEqual(await engine.run_processor(self.access, self.space, "curate"), [])
            self.assertEqual(model.complete_json.await_count, 5)

            fixed_window = self.source("explicit-window", "Please use TXT invoices in Europe.")
            await engine.observe(self.access, self.space, [fixed_window])
            short_term = replace(atom(fixed_window, "TXT", "Europe", 6),
                                 valid_until=datetime(2024, 7, 1, tzinfo=UTC))
            await engine.publish(self.access, short_term.revision("explicit-window"))
            self.assertEqual(await engine.run_processor(self.access, self.space, "curate"), [])
            self.assertEqual(model.complete_json.await_count, 5)

            await engine.observe(self.access, self.space, [replace(
                original, ref=replace(original.ref, source_version="2"), text=None, withdrawn=True,
            )])
            self.assertIsNone(await engine.read_evidence(self.access, receipt.ref))
            self.assertIsNotNone(await engine.read_evidence(self.access, newer.ref))

    async def test_fact_formation_normalizes_conditions_after_literal_proof(self):
        import json
        from unittest.mock import AsyncMock
        from best_memory import builtin_registry
        from best_memory.ports import Model
        from best_memory.runtime import EmptyConfig

        drafts = {
            "On overnight shifts, Atlas assigns Mira as lead.": ("overnight", "Mira", None),
            "For the night shift, Atlas replaces lead Mira with Kai.": ("night", "Kai", "Mira"),
            "On daytime shifts, Atlas assigns Lin as lead.": ("daytime", "Lin", None),
        }
        forged = "On daytime shifts, Atlas assigns Wes as lead."
        model = AsyncMock(spec=Model)

        def reply(_, payload, **kwargs):
            request = json.loads(payload)
            if isinstance(request, list):
                for item in request:
                    self.assertIn(item["statement"]["conditions"]["shift"], item["quote"])
                return {"accepted": list(range(len(request)))}
            quote = request["source"]
            literal, value, previous = drafts.get(quote, ("night", "Wes", None))
            return {"facts": [{
                "subject": "Atlas", "predicate": "lead", "value": value, "previous_value": previous,
                "quote": quote, "conditions": {"shift": literal},
            }]}

        model.complete_json.side_effect = reply
        registry = builtin_registry()
        registry.add("host.chat", "model", EmptyConfig, lambda _: model)
        aliases = {"shift": {"night": "shift-02", "overnight": "shift-02", "night duty": "shift-02"}}
        config = {
            "connections": [{"connection_id": name, "provider_id": "inline"} for name in ("inline", "rooms")],
            "bindings": {
                "model": {"plugin_id": "host.chat"},
                "extract": {"plugin_id": "fact.model.review", "dependencies": {"model": "model"}, "options": {
                    "connection_id": "inline", "predicates": ["lead"], "condition_keys": ["shift"],
                    "condition_aliases": aliases, "use_occurred_at": True, "extract_corrections": True,
                    "confirm_grounding": True,
                }},
                "row": {"plugin_id": "fact.row.review", "dependencies": {"store": "store"}, "options": {
                    "connection_id": "rooms", "subject_field": "person", "predicates": {"room": "desk"},
                    "condition_fields": ["shift"], "condition_aliases": aliases, "cite_fields": True,
                }},
                "review": {"plugin_id": "review.processor", "dependencies": {"reviewer": "extract"}},
                "map": {"plugin_id": "review.processor", "dependencies": {"reviewer": "row"}},
                "resolver": {"plugin_id": "fact.corrections"},
                "reader": {"plugin_id": "fact.reader", "dependencies": {"resolver": "resolver"}},
            },
            "processors": ["review", "map"], "eager_processors": ["review", "map"],
        }
        async with BestMemory(config, registry, environ={}) as app:
            notes = [
                replace(self.source(f"note-{day}", text), occurred_at=datetime(2025, 1, day, tzinfo=UTC))
                for day, text in enumerate((*drafts, forged), 1)
            ]
            rows = [
                Source(SourceRef(self.space, "rooms", name, "1"), {}, "dispatch", None, json.dumps(
                    {"person": name, "room": desk, "shift": value},
                ))
                for name, desk, value in (("Mira", "A1", "night duty"), ("Kai", "B7", "night duty"),
                                          ("Lin", "C3", "daytime"))
            ]
            with self.assertLogs("best_memory.plugins.facts.model_review", level="WARNING"):
                await app.engine.observe(self.access, self.space, [*notes, *rows])
            reader = app.runtime.get("reader", FactReader)
            context = {"shift": "shift-02"}
            nights, = await reader.paths(app.engine, self.access, "Atlas", ("lead", "desk"), context=context)
            self.assertEqual([hit.value for hit in nights], ["Kai", "B7"])
            self.assertEqual([hit.conditions for hit in nights], [context, context])
            for hit, source, literal in zip(nights, (notes[1], rows[1]), ("night", "night duty"), strict=True):
                selector, = hit.source_selectors
                self.assertEqual(selector.source, source.ref)
                self.assertIn(literal, source.text[selector.locator["start_char"]:selector.locator["end_char"]])
            leads = await reader.query(app.engine, self.access, "Atlas", "lead")
            self.assertEqual({hit.value for hit in leads}, {"Kai", "Lin"})
            old, = await reader.query(
                app.engine, self.access, "Atlas", "lead", valid_at=datetime(2025, 1, 1, tzinfo=UTC), context=context,
            )
            self.assertEqual(old.value, "Mira")

    async def test_text_validity_comes_from_its_own_quote_and_respects_distinct_intervals(self):
        import json
        from unittest.mock import AsyncMock
        from best_memory import builtin_registry
        from best_memory.ports import Model
        from best_memory.runtime import EmptyConfig

        old = replace(self.source("old", "Atlas uses PDF report format starting 2025-01-01."),
                      occurred_at=datetime(2025, 2, 10, tzinfo=UTC))
        first = "For Atlas, replace PDF with CSV starting 2025-01-03 and ending before 2025-01-06."
        second = "For Atlas, replace PDF with comma-separated values starting 2025-01-08 and ending before 2025-01-10."
        update = replace(self.source("update", f"{first}\n{second}\nAtlas uses TXT. Filed on 2025-02-01."),
                         occurred_at=datetime(2025, 2, 1, tzinfo=UTC))
        drafts = {old.text: {"facts": [
            dict(subject="Atlas", predicate="format", value="PDF report format", previous_value=None,
                 quote=old.text, valid_from="2025-01-01", valid_until=None),
        ]}, update.text: {"facts": [
            dict(subject="Atlas", predicate="format", value=value, previous_value="PDF",
                 quote=quote, valid_from=start, valid_until=end)
            for quote, start, end, value in (
                (first, "2025-01-03", "2025-01-06", "CSV"),
                (second, "2025-01-08", "2025-01-10", "comma-separated values"),
            )
        ] + [dict(subject="Atlas", predicate="format", value="TXT", previous_value=None,
                  quote="Atlas uses TXT.", valid_from="2025-02-01", valid_until=None)]}}
        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = lambda _, payload, **kwargs: drafts[json.loads(payload)["source"]]
        registry = builtin_registry()
        registry.add("host.chat", "model", EmptyConfig, lambda cfg: model)
        config = {"bindings": {
            "model": {"plugin_id": "host.chat"},
            "extract": {"plugin_id": "fact.model.review", "dependencies": {"model": "model"},
                        "options": {"connection_id": "inline", "predicates": ["format"], "extract_validity": True,
                                    "date_timezone": "Asia/Shanghai", "extract_corrections": True,
                                    "value_aliases": {"format": {"PDF report format": "PDF",
                                                                 "comma-separated values": "CSV"}}}},
            "review": {"plugin_id": "review.processor", "dependencies": {"reviewer": "extract"}},
            "resolver": {"plugin_id": "fact.corrections"},
            "reader": {"plugin_id": "fact.reader", "dependencies": {"resolver": "resolver"}},
        }, "processors": ["review"], "eager_processors": ["review"]}
        async with BestMemory(config, registry, environ={}) as app:
            engine = app.engine
            with self.assertLogs("best_memory.plugins.facts.model_review", level="WARNING"):
                await engine.observe(self.access, self.space, [update, old])
            reader = app.runtime.get("reader", FactReader)

            async def version(at):
                hit, = await reader.query(engine, self.access, "Atlas", "format", valid_at=at)
                return hit

            first_start = datetime(2025, 1, 2, 16, tzinfo=UTC)
            first_end = datetime(2025, 1, 5, 16, tzinfo=UTC)
            lower = await version(first_start)
            upper = await version(datetime(2025, 1, 7, 16, tzinfo=UTC))
            self.assertEqual((lower.value, lower.valid_from, lower.valid_until, lower.occurred_at),
                             ("CSV", first_start, first_end, update.occurred_at))
            recalled, = await engine.recall(
                self.access, "Atlas format", 1000, at=first_start, allowed_refs=frozenset({lower.ref}),
            )
            self.assertEqual((recalled.valid_from, recalled.valid_until, recalled.occurred_at),
                             (lower.valid_from, lower.valid_until, lower.occurred_at))
            self.assertFalse(await engine.recall(
                self.access, "Atlas format", 1000, at=first_end, allowed_refs=frozenset({lower.ref}),
            ))
            self.assertEqual((upper.value, upper.sources), ("CSV", (update.ref,)))
            self.assertNotEqual(lower.ref, upper.ref)
            self.assertEqual((await version(first_end)).value, "PDF")
            self.assertEqual((await version(datetime(2025, 2, 15, tzinfo=UTC))).value, "PDF")
            origin = await engine.read_evidence(self.access, lower.sources[0])
            offsets = lower.source_selectors[0].locator
            self.assertEqual(origin.text[offsets["start_char"]:offsets["end_char"]], first)
            old_fact = await version(first_end)
            origin = await engine.read_evidence(self.access, old_fact.sources[0])
            offsets = old_fact.source_selectors[0].locator
            self.assertIn("PDF report format", origin.text[offsets["start_char"]:offsets["end_char"]])

    async def test_relative_fact_validity_uses_its_source_and_verified_business_boundary(self):
        import json
        from unittest.mock import AsyncMock

        from best_memory import builtin_registry
        from best_memory.ports import Model
        from best_memory.runtime import EmptyConfig

        observed = datetime(2025, 3, 8, 23, 30, tzinfo=UTC)
        cases = (
            ("Atlas uses CSV starting tomorrow and stops before 2025-03-10.", "CSV",
             "starting tomorrow", "2025-03-10", observed),
            ("Atlas 周报即刻生效并采用 PDF。", "PDF", "即刻生效", None, observed),
            ("Atlas reported a total of 20 sheets today.", "20", None, None, observed),
            ("Atlas uses XML starting tomorrow.", "XML", "starting tomorrow", None, None),
            ("Atlas uses TXT effective immediately after finance approval.", "TXT",
             "effective immediately", None, observed),
            ("Atlas uses JSON starting tomorrow.", "JSON", "starting tomorrow", "starting tomorrow", observed),
            ("Atlas uses HTML starting tomorrow.", "HTML", None, None, observed),
        )
        drafts = {text: dict(subject="Atlas", predicate="format", value=value, quote=text,
                             valid_from=start, valid_until=end) for text, value, start, end, _ in cases}
        model = AsyncMock(spec=Model)

        def proposals(_, prompt, *, schema):
            payload = json.loads(prompt)
            if isinstance(payload, list):
                return {"accepted": [i for i, row in enumerate(payload)
                                     if "after finance" not in row["quote"] and row["statement"]["value"] != "HTML"]}
            return {"facts": [drafts[payload["source"]]]}

        model.complete_json.side_effect = proposals
        registry = builtin_registry()
        registry.add("host.chat", "model", EmptyConfig, lambda _: model)
        config = {"bindings": {
            "model": {"plugin_id": "host.chat"},
            "facts": {"plugin_id": "fact.model.review", "dependencies": {"model": "model"},
                      "options": {"connection_id": "inline", "predicates": ["format"], "extract_validity": True,
                                  "resolve_relative_validity": True, "date_timezone": "America/New_York"}},
            "review": {"plugin_id": "review.processor", "dependencies": {"reviewer": "facts"}},
        }, "processors": ["review"]}
        async with BestMemory(config, registry, environ={}) as app:
            engine = app.engine
            sources = [replace(self.source(f"relative-{index}", text), occurred_at=at)
                       for index, (text, _, _, _, at) in enumerate(cases)]
            await engine.observe(self.access, self.space, sources)
            with self.assertLogs("best_memory.plugins.facts.model_review", level="WARNING"):
                receipts = await engine.run_processor(self.access, self.space, "review")
            rows = [await engine.store.record(receipt.ref) for receipt in receipts]
            facts = {row.claims[0].value: row for row in rows}
            self.assertEqual(set(facts), {"CSV", "PDF", "20"})
            self.assertEqual((facts["CSV"].effective_from, facts["CSV"].effective_until),
                             (datetime(2025, 3, 9, 5, tzinfo=UTC), datetime(2025, 3, 10, 4, tzinfo=UTC)))
            self.assertEqual(facts["CSV"].occurred_at, observed)
            self.assertEqual(facts["PDF"].effective_from, observed)
            self.assertIsNone(facts["20"].effective_from)
            self.assertEqual(facts["CSV"].sources, (sources[0].ref,))

    async def test_predicate_aliases_preserve_literal_evidence_and_share_fact_history(self):
        from unittest.mock import AsyncMock

        from best_memory import builtin_registry
        from best_memory.ports import Model
        from best_memory.runtime import EmptyConfig

        model = AsyncMock(spec=Model)
        registry = builtin_registry()
        registry.add("host.chat", "model", EmptyConfig, lambda cfg: model)
        config = {"bindings": {
            "chat": {"plugin_id": "host.chat"},
            "extract": {"plugin_id": "fact.model.review", "dependencies": {"model": "chat"}, "options": {
                "connection_id": "inline", "quote_predicate": True, "use_occurred_at": True,
                "predicate_aliases": {"is managed by": "project_owner", "owner": "project_owner"},
            }},
            "review": {"plugin_id": "review.processor", "dependencies": {"reviewer": "extract"}},
            "latest": {"plugin_id": "fact.latest", "options": {"predicates": ["project_owner"]}},
            "facts": {"plugin_id": "fact.reader", "dependencies": {"resolver": "latest"}},
        }, "processors": ["review"], "eager_processors": ["review"]}
        entries = (
            ("Atlas is managed by Mei.", "is managed by", "Mei"),
            ("Atlas owner: Mira.", "owner", "Mira"),
            ("Atlas reports to Taylor.", "owner", "Taylor"),
        )
        model.complete_json.side_effect = [
            {"facts": [dict(subject="Atlas", predicate=predicate, value=value, quote=quote)]}
            for quote, predicate, value in entries
        ]
        sources = [
            replace(self.source(str(day), quote), occurred_at=datetime(2025, 1, day, tzinfo=UTC))
            for day, (quote, _, _) in enumerate(entries, 1)
        ]
        async with BestMemory(config, registry, environ={}) as app:
            with self.assertLogs("best_memory.plugins.facts.model_review", level="WARNING"):
                await app.engine.observe(self.access, self.space, sources)
            reader = app.runtime.get("facts", FactReader)
            current, = await reader.query(app.engine, self.access, "Atlas", "project_owner")
            previous, = await reader.query(app.engine, self.access, "Atlas", "project_owner",
                                           valid_at=sources[0].occurred_at)
            self.assertEqual((current.value, current.sources), ("Mira", (sources[1].ref,)))
            self.assertEqual((previous.value, previous.sources), ("Mei", (sources[0].ref,)))
            start, end = (current.source_selectors[0].locator[k] for k in ("start_char", "end_char"))
            self.assertEqual(sources[1].text[start:end], entries[1][0])

    async def test_fact_reader_resolves_stored_aliases_before_following_reverse_hops(self):
        from best_memory.plugins.facts.contracts import FactHop

        config = {"bindings": {
            "latest": {"plugin_id": "fact.latest", "options": {"predicates": ["project_owner"]}},
            "predicates": {"plugin_id": "fact.predicates", "options": {
                "aliases": {"managed by": "project_owner", "owner": "project_owner"},
            }},
            "facts": {"plugin_id": "fact.reader", "dependencies": {"resolver": "latest", "predicates": "predicates"}},
        }}
        older = datetime(2025, 1, 1, tzinfo=UTC)
        newer = datetime(2025, 1, 2, tzinfo=UTC)
        former_source = self.source("former-owner", "Atlas was managed by Mira.")
        current_source = self.source("current-owner", "Atlas owner: Kai.")
        office_source = self.source("office-location", "Atlas office: Rome.")
        owner_before = MemoryAtom(MemoryRef(self.space, "owner-before", 1), "Atlas", "managed by", "Mira",
                                  (former_source.ref,), valid_from=older)
        owner_now = MemoryAtom(MemoryRef(self.space, "owner-now", 1), "Atlas", "owner", "Kai",
                               (current_source.ref,), valid_from=newer)
        office = MemoryAtom(MemoryRef(self.space, "office", 1), "Atlas", "office", "Rome", (office_source.ref,))

        async with BestMemory(config, environ={}) as app:
            engine = app.engine
            reader = app.runtime.get("facts", FactReader)
            await engine.observe(self.access, self.space, (former_source, current_source, office_source))
            for atom in (owner_before, office):
                await engine.publish(self.access, atom.revision(atom.ref.memory_id))
            known = (await engine.store.changes(self.space, 0, 10))[-1].occurred_at
            await engine.publish(self.access, owner_now.revision(owner_now.ref.memory_id))

            current, = await reader.query(engine, self.access, "Atlas", "managed by")
            self.assertEqual((current.ref, current.predicate, current.value),
                             (owner_now.ref, "project_owner", "Kai"))
            self.assertEqual(current.text, 'Atlas · owner = "Kai"')
            self.assertEqual((await engine.store.record(owner_now.ref)).claims[0].predicate, "owner")

            route = (FactHop("project_owner", reverse=True), "office")
            self.assertFalse(await reader.paths(engine, self.access, "Mira", route))
            present, = await reader.paths(engine, self.access, "Kai", route)
            self.assertEqual(tuple(hit.ref for hit in present), (owner_now.ref, office.ref))
            past, = await reader.paths(engine, self.access, "Mira", route, known_at=known)
            self.assertEqual(tuple(hit.ref for hit in past), (owner_before.ref, office.ref))

    async def test_key_aliases_update_one_preference_and_require_its_own_quote(self):
        from unittest.mock import AsyncMock
        from best_memory import builtin_registry
        from best_memory.ports import Model
        from best_memory.runtime import EmptyConfig

        model = AsyncMock(spec=Model)
        registry = builtin_registry()
        registry.add("host.chat", "model", EmptyConfig, lambda cfg: model)
        config = {"bindings": {
            "chat": {"plugin_id": "host.chat"},
            "extract": {"plugin_id": "fact.model.review", "dependencies": {"model": "chat"},
                        "options": {"connection_id": "inline", "predicates": ["format"], "keyed": True,
                                    "use_occurred_at": True, "key_aliases": {
                                        "report_format": ["monthly report", "report layout"],
                                        "invoice_format": ["invoices"],
                                    }}},
            "review": {"plugin_id": "review.processor", "dependencies": {"reviewer": "extract"}},
            "latest": {"plugin_id": "fact.latest", "options": {"key_fields": {"format": "key"}}},
            "facts": {"plugin_id": "fact.reader", "dependencies": {"resolver": "latest"}},
        }, "processors": ["review"], "eager_processors": ["review"]}
        entries = (
            ("Lin chose PDF for the monthly report.", "report_format", "PDF"),
            ("Lin chose XML for invoices.", "invoice_format", "XML"),
            ("Lin changed the report layout to CSV.", "report_format", "CSV"),
        )
        sources = [
            replace(self.source(str(day), quote + " Refer to invoices separately." if day == 3 else quote),
                    occurred_at=datetime(2024, 1, day, tzinfo=UTC))
            for day, (quote, _, _) in enumerate(entries, 1)
        ]
        drafts = [dict(subject="Lin", predicate="format", key=key, value=value, quote=quote)
                  for quote, key, value in entries]
        model.complete_json.side_effect = [
            {"facts": [drafts[0]]}, {"facts": [drafts[1]]},
            {"facts": [drafts[2], dict(drafts[2], key="invoice_format")]},
        ]
        async with BestMemory(config, registry, environ={}) as app:
            with self.assertLogs("best_memory.plugins.facts.model_review", level="WARNING"):
                await app.engine.observe(self.access, self.space, sources)
            reader = app.runtime.get("facts", FactReader)
            current = await reader.query(app.engine, self.access, "Lin", "format")
            self.assertCountEqual([(h.value, h.sources) for h in current], [
                ({"key": "report_format", "value": "CSV"}, (sources[2].ref,)),
                ({"key": "invoice_format", "value": "XML"}, (sources[1].ref,)),
            ])
            old = await reader.query(app.engine, self.access, "Lin", "format", valid_at=sources[0].occurred_at)
            original, = old
            self.assertEqual(original.value, {"key": "report_format", "value": "PDF"})
            hit, = (h for h in current if h.sources == (sources[2].ref,))
            quote, = hit.source_selectors
            self.assertEqual(sources[2].text[quote.locator["start_char"]:quote.locator["end_char"]], entries[2][0])

    async def test_text_facts_reject_fields_and_quotes_that_cut_words(self):
        from types import SimpleNamespace
        from unittest.mock import AsyncMock
        from best_memory.plugins.facts.model_review import ModelFactConfig, ModelFactReviewer
        from best_memory.ports import Model

        model = AsyncMock(spec=Model)
        reviewer = ModelFactReviewer(
            ModelFactConfig("inline", ("format",), keyed=True, condition_keys=("region",)), model
        )
        quote = "JoAnn exports invoices in Iceland using PDFX."
        source = self.source("policy", quote + " Contact support for changes.")
        fact = dict(subject="JoAnn", predicate="format", key="invoices", value="PDFX", quote=quote,
                    conditions={"region": "Iceland"})
        model.complete_json.return_value = {"facts": [
            dict(fact, subject="Ann"), dict(fact, key="invoice"), dict(fact, value="PDF"),
            dict(fact, conditions={"region": "land"}),
            dict(fact, subject="Ann", quote=quote[2:]),
            dict(fact, value="PDF", quote=quote[:-2]),
            fact,
        ]}
        with self.assertLogs("best_memory.plugins.facts.model_review", level="WARNING"):
            revisions = await reviewer.review(self.access, source, SimpleNamespace(event_id="event"))
        record, = (revision.record for revision in revisions)
        claim, = record.claims
        selector, = record.source_selectors
        self.assertEqual(record.subject, "JoAnn")
        self.assertEqual(claim.value, {"key": "invoices", "value": "PDFX"})
        self.assertEqual(claim.qualifiers["conditions"], {"region": "Iceland"})
        self.assertEqual(source.text[selector.locator["start_char"]:selector.locator["end_char"]], quote)

    async def test_model_fact_conditions_are_part_of_the_evidence_and_fact_identity(self):
        from unittest.mock import AsyncMock
        from best_memory import builtin_registry
        from best_memory.ports import Model
        from best_memory.runtime import EmptyConfig

        model = AsyncMock(spec=Model)
        registry = builtin_registry()
        registry.add("host.chat", "model", EmptyConfig, lambda cfg: model)
        config = {"bindings": {
            "chat": {"plugin_id": "host.chat"},
            "extract": {"plugin_id": "fact.model.review", "dependencies": {"model": "chat"},
                        "options": {"connection_id": "inline", "predicates": ["format"],
                                    "condition_keys": ["region", "audience"]}},
            "review": {"plugin_id": "review.processor", "dependencies": {"reviewer": "extract"}},
            "resolver": {"plugin_id": "fact.corrections"},
            "facts": {"plugin_id": "fact.reader", "dependencies": {"resolver": "resolver"}},
        }, "processors": ["review"], "eager_processors": ["review"]}
        quotes = {region: f"In {region}, Atlas exports PDF." for region in ("Europe", "Asia")}
        source = self.source("policy", " ".join(quotes.values()) + " Africa is under review.")
        model.complete_json.return_value = {"facts": [
            dict(subject="Atlas", predicate="format", value="PDF", quote=quote,
                 conditions={"region": region, "audience": None}) for region, quote in quotes.items()
        ] + [dict(subject="Atlas", predicate="format", value="PDF", quote=quotes["Europe"],
                  conditions={"region": "Africa", "audience": None})]}

        async with BestMemory(config, registry, environ={}) as app:
            with self.assertLogs("best_memory.plugins.facts.model_review", level="WARNING"):
                await app.engine.observe(self.access, self.space, [source])
            facts = app.runtime.get("facts", FactReader)
            current = await facts.query(app.engine, self.access, "Atlas", "format")
            self.assertEqual({hit.conditions["region"] for hit in current}, set(quotes))
            for region, quote in quotes.items():
                hit, = await facts.query(app.engine, self.access, "Atlas", "format", context={"region": region})
                self.assertEqual(hit.conditions, {"region": region})
                selector, = hit.source_selectors
                self.assertEqual(selector.source, source.ref)
                self.assertEqual(source.text[selector.locator["start_char"]:selector.locator["end_char"]], quote)
            self.assertFalse(await facts.query(app.engine, self.access, "Atlas", "format", context={"region": "Africa"}))
            self.assertFalse(await facts.query(app.engine, self.access, "Atlas", "format", context={}))

    async def test_first_person_changes_remain_separate_for_two_speakers(self):
        from unittest.mock import AsyncMock
        from best_memory import builtin_registry
        from best_memory.ports import Model
        from best_memory.runtime import EmptyConfig

        model = AsyncMock(spec=Model)
        registry = builtin_registry()
        registry.add("host.chat", "model", EmptyConfig, lambda cfg: model)
        config = {"bindings": {
            "chat": {"plugin_id": "host.chat"},
            "subject": {"plugin_id": "fact.speaker.subject", "options": {"first_person": ["I", "我"]}},
            "extract": {"plugin_id": "fact.model.review", "dependencies": {"model": "chat", "subjects": "subject"},
                        "options": {"connection_id": "inline", "predicates": ["format"], "use_occurred_at": True}},
            "review": {"plugin_id": "review.processor", "dependencies": {"reviewer": "extract"}},
            "single": {"plugin_id": "fact.latest", "options": {"predicates": ["format"]}},
            "facts": {"plugin_id": "fact.reader", "dependencies": {"resolver": "single"}},
        }, "processors": ["review"], "eager_processors": ["review"]}
        async with BestMemory(config, registry, environ={}) as app:
            for day, speaker, mention, quote, value in (
                (1, "a", "我", "我喜欢 PDF", "PDF"), (2, "b", "I", "I use HTML", "HTML"),
                (3, "a", "I", "I prefer CSV", "CSV"), (4, "b", "She", "She chose DOC", "DOC"),
                (5, "a", "I", "Ian wants DOC", "DOC"),
            ):
                src = replace(self.source(str(day), quote), speaker=speaker, occurred_at=datetime(2024, 1, day, tzinfo=UTC))
                model.complete_json.return_value = {"facts": [
                    dict(subject=mention, predicate="format", value=value, quote=quote)
                ]}
                await app.engine.observe(self.access, self.space, [src])
            reader = app.runtime.get("facts", FactReader)
            for who, expected in (("a", "3"), ("b", "2")):
                hit, = await reader.query(app.engine, self.access, who, "format")
                self.assertEqual(hit.sources[0].source_id, expected)
            self.assertEqual(await reader.query(app.engine, self.access, "I", "format"), ())

    async def test_row_reviewer_rebinds_all_fields_and_withdraws_the_row(self):
        config = {
            "bindings": {
                "map": {"plugin_id": "fact.row.review", "dependencies": {"store": "store"},
                        "options": {"connection_id": "inline", "subject_field": "id",
                                    "predicates": {"lead": "owner", "place": "city"}}},
                "review": {"plugin_id": "review.processor", "dependencies": {"reviewer": "map"}},
                "resolver": {"plugin_id": "fact.corrections"},
                "facts": {"plugin_id": "fact.reader", "dependencies": {"resolver": "resolver"}},
            },
            "processors": ["review"], "eager_processors": ["review"],
        }
        async with BestMemory(config, environ={}) as app:
            engine = app.engine
            reader = app.runtime.get("facts", FactReader)
            source = self.source("row", '{"id":"atlas","lead":"mira","place":"west"}')
            await engine.observe(self.access, self.space, [source])
            first, = await reader.query(engine, self.access, "atlas", "city")
            update = replace(source, ref=replace(source.ref, source_version="2"),
                             text='{"id":"atlas","lead":"sam","place":"west"}')
            await engine.observe(self.access, self.space, [update])
            city, = await reader.query(engine, self.access, "atlas", "city")
            owner, = await reader.query(engine, self.access, "atlas", "owner")
            self.assertEqual(city.ref, replace(first.ref, version=2))
            self.assertEqual(city.sources, (update.ref,))
            self.assertEqual((owner.subject, owner.speaker), ("atlas", source.speaker))
            self.assertEqual((owner.predicate, owner.value), ("owner", "sam"))
            await engine.observe(self.access, self.space, [
                replace(source, ref=replace(source.ref, source_version="3"), withdrawn=True, text=None)
            ])
            for ref in (city.ref, owner.ref):
                current = await engine.store.current(ref)
                self.assertTrue((await engine.store.record(current)).withdrawn)

    async def test_row_facts_use_only_declared_business_time_boundaries(self):
        from best_memory.plugins.facts.resolution import ExplicitCorrections

        config = {"bindings": {
            "map": {"plugin_id": "fact.row.review", "dependencies": {"store": "store"},
                    "options": {"connection_id": "inline", "subject_field": "id", "predicates": {"lead": "owner"},
                                "valid_from_field": "start", "valid_until_field": "end",
                                "condition_fields": ["channel"], "cite_fields": True}},
            "review": {"plugin_id": "review.processor", "dependencies": {"reviewer": "map"}},
        }, "processors": ["review"], "eager_processors": ["review"]}
        async with BestMemory(config, environ={}) as app:
            reader = FactReader(ExplicitCorrections())
            support = ('"id":"ops","lead":{"name":"Mira","active":false},"channel":"night",'
                       '"start":"2024-01-02T08:00:00+08:00","end":"2024-01-03T00:00:00Z"')
            text = '{"ignored":{"lead":"Wrong"}, ' + support + ', "trace":"unused"}'
            row = replace(self.source("shift", text), occurred_at=datetime(2024, 1, 4, tzinfo=UTC))
            await app.engine.observe(self.access, self.space, [row])
            for day in (1, 2, 3):
                hits = await reader.query(app.engine, self.access, "ops", "owner",
                                          valid_at=datetime(2024, 1, day, tzinfo=UTC))
                self.assertEqual([hit.sources for hit in hits], [(row.ref,)] if day == 2 else [])
                if day == 2:
                    self.assertEqual(hits[0].value, {"name": "Mira", "active": False})
                    self.assertEqual(hits[0].occurred_at, row.occurred_at)
                    self.assertEqual(hits[0].valid_from, datetime(2024, 1, 2, tzinfo=UTC))
                    self.assertEqual(hits[0].valid_until, datetime(2024, 1, 3, tzinfo=UTC))
                    self.assertEqual(hits[0].conditions, {"channel": "night"})
                    selector, = hits[0].source_selectors
                    self.assertEqual(selector.source, row.ref)
                    start, end = selector.locator["start_char"], selector.locator["end_char"]
                    self.assertEqual(text[start:end], support)

    async def test_fact_question_planner_requires_a_literal_subject_and_supported_hops(self):
        import json
        from unittest.mock import AsyncMock

        from best_memory import builtin_registry
        from best_memory.plugins.facts.contracts import FactHop
        from best_memory.plugins.facts.planning import FactQuestion, FactQuestionPlanner
        from best_memory.ports import Model
        from best_memory.runtime import EmptyConfig

        model = AsyncMock(spec=Model)
        registry = builtin_registry()
        registry.add("host.chat", "model", EmptyConfig, lambda cfg: model)
        config = {"bindings": {
            "model": {"plugin_id": "host.chat"},
            "planner": {"plugin_id": "fact.question", "dependencies": {"model": "model"}, "options": {
                "predicates": {"owner": "Project to its owner", "office": "Owner to their office"},
            }},
        }}
        hops = [{"predicate": "owner", "reverse": False}, {"predicate": "office", "reverse": False}]
        model.complete_json.side_effect = [
            {"subject": "Atlas", "hops": hops},
            {"subject": "Unmentioned", "hops": hops},
            {"subject": "Atlas", "hops": [{"predicate": "unknown", "reverse": False}]},
        ]
        async with BestMemory(config, registry, environ={}) as app:
            planner = app.runtime.get("planner", FactQuestionPlanner)
            query = "Where is the office of the owner of Atlas?"
            self.assertEqual(await planner.plan(query), FactQuestion("Atlas", (FactHop("owner"), FactHop("office"))))
            self.assertIsNone(await planner.plan(query))
            self.assertIsNone(await planner.plan(query))

            anchors = {"Atlas": (FactHop("owner"),), "Hidden": (FactHop("owner"),)}
            model.complete_json.side_effect = [
                {"subject": "Atlas", "hops": [{**hops[0], "reverse": True}, hops[1]]},
                {"subject": "Atlas", "hops": hops},
            ]
            self.assertIsNone(await planner.plan(query, first_hops=anchors))
            self.assertEqual(
                await planner.plan(query, first_hops=anchors),
                FactQuestion("Atlas", (FactHop("owner"), FactHop("office"))),
            )
            payload = json.loads(model.complete_json.call_args.args[1])
            self.assertEqual(payload["first_hops"], {"Atlas": [hops[0]]})
            calls = model.complete_json.await_count
            self.assertIsNone(await planner.plan(query, first_hops={"Hidden": (FactHop("owner"),)}))
            self.assertEqual(model.complete_json.await_count, calls)

    async def test_fact_path_recall_delivers_a_complete_chain_or_delegates(self):
        import asyncio
        from unittest.mock import AsyncMock, patch

        from best_memory import RecallTrace, SourceSelector, TextSpan, builtin_registry
        from best_memory.plugins.facts.path_recall import FactPathRecall
        from best_memory.ports import Model
        from best_memory.runtime import EmptyConfig

        model = AsyncMock(spec=Model)
        registry = builtin_registry()
        registry.add("host.chat", "model", EmptyConfig, lambda cfg: model)
        config = {"recall": "routed", "bindings": {
            "model": {"plugin_id": "host.chat"},
            "planner": {"plugin_id": "fact.question", "dependencies": {"model": "model"}, "options": {
                "predicates": {"owner": "Project to its owner", "office": "Owner to their office"},
            }},
            "current": {"plugin_id": "fact.latest", "options": {"predicates": ["owner", "office"]}},
            "facts": {"plugin_id": "fact.reader", "dependencies": {"resolver": "current"}},
            "routed": {"plugin_id": "fact.path.recall", "options": {"timeout_seconds": 0.2},
                       "dependencies": {"planner": "planner", "reader": "facts", "delegate": "recall"}},
        }}
        proposal = {"subject": "Atlas", "hops": [
            {"predicate": "owner", "reverse": False}, {"predicate": "office", "reverse": False},
        ]}

        async def stall(*args, **kwargs):
            await asyncio.Event().wait()

        async with BestMemory(config, registry, environ={}) as app:
            src = self.source("atlas-office", "Mira owns Atlas. Unrelated history. Mira works from B7.")
            excerpts = ("Mira owns Atlas.", "Mira works from B7.")
            starts = tuple(src.text.index(text) for text in excerpts)
            spans = tuple(TextSpan(offset, offset + len(text)) for offset, text in zip(starts, excerpts, strict=True))
            await app.engine.observe(self.access, self.space, [src])
            start = datetime(2024, 1, 1, tzinfo=UTC)
            refs = tuple(MemoryRef(self.space, key, 1) for key in ("owner", "office"))
            for ref, subject, predicate, value, span in zip(
                refs, ("Atlas", "Mira"), ("owner", "office"), ("Mira", "B7"), spans, strict=True,
            ):
                atom = MemoryAtom(ref, subject, predicate, value, (src.ref,), valid_from=start,
                                  source_selectors=(SourceSelector(src.ref, {
                                      "start_char": span.start_char, "end_char": span.end_char,
                                  }),))
                await app.engine.publish(self.access, atom.revision(ref.memory_id))

            query = "Where is the office of the owner of Atlas?"
            model.complete_json.return_value = proposal
            chosen = await app.engine.recall(self.access, query, 400)
            self.assertEqual(tuple(item.ref for item in chosen), refs)

            route = app.runtime.get("routed", FactPathRecall)
            previous_config = route.config
            route.config = replace(previous_config, include_source_quotes=True)
            quoted = await app.engine.recall(self.access, query, 400)
            self.assertEqual(tuple(item.ref for item in quoted), (*refs, src.ref))
            self.assertTrue(all(row.delivery_group == (*refs, src.ref) for row in quoted))
            self.assertEqual(quoted[-1].spans, spans)
            self.assertTrue(all(text in quoted[-1].text for text in excerpts))
            self.assertNotIn("Unrelated history", quoted[-1].text)
            no_quote = await app.engine.recall(
                self.access, query, 400, allowed_refs=frozenset(refs), trace=(trace := RecallTrace()),
            )
            self.assertNotIn(src.ref, tuple(row.ref for row in no_quote))
            self.assertIn(("fact_path_delegated", 1), trace.stages)
            await app.engine.recall(self.access, query, sum(len(row.text) for row in chosen),
                                    trace=(trace := RecallTrace()))
            self.assertIn(("fact_path_delegated", 1), trace.stages)
            route.config = previous_config

            trace = RecallTrace()
            narrow = frozenset({src.ref, refs[0]})
            blocked = await app.engine.recall(self.access, query, 400, allowed_refs=narrow, trace=trace)
            ordinary = await app.engine.recall(self.access, query, 400, allowed_refs=narrow, historical=True)
            self.assertEqual(blocked, ordinary)
            self.assertIn(("fact_path_delegated", 1), trace.stages)

            note = self.source("atlas-office-note", "Mira works from B7.")
            await app.engine.observe(self.access, self.space, [note])
            confirmation = MemoryAtom(MemoryRef(self.space, "office-note", 1), "Mira", "office", "B7",
                                      (note.ref,), valid_from=start)
            await app.engine.publish(self.access, confirmation.revision("office-note"))
            reader = app.runtime.get("facts", FactReader)
            self.assertEqual(len(await reader.paths(app.engine, self.access, "Atlas", ("owner", "office"))), 2)
            trace = RecallTrace()
            confirmed = await app.engine.recall(self.access, query, 400, trace=trace)
            self.assertEqual(tuple(hit.ref for hit in confirmed), refs)
            self.assertIn(("fact_path_equivalent", 1), trace.stages)
            self.assertIn(("fact_path_selected", 1), trace.stages)

            cutoff = (await app.engine.store.changes(self.space, 0, 100))[-1].occurred_at
            later = datetime(2024, 1, 2, tzinfo=UTC)
            change = self.source("atlas-handoff", "Kai now owns Atlas and works from C2.")
            await app.engine.observe(self.access, self.space, [change])
            changed = tuple(MemoryRef(self.space, key, 1) for key in ("owner-new", "office-new"))
            for ref, subject, predicate, value in zip(
                changed, ("Atlas", "Kai"), ("owner", "office"), ("Kai", "C2"), strict=True,
            ):
                atom = MemoryAtom(ref, subject, predicate, value, (change.ref,), valid_from=later)
                await app.engine.publish(self.access, atom.revision(ref.memory_id))
            current = await app.engine.recall(self.access, query, 400)
            self.assertEqual(tuple(hit.ref for hit in current), changed)
            historical = await reader.paths(app.engine, self.access, "Atlas", ("owner", "office"), known_at=cutoff)
            self.assertEqual({tuple(hit.ref for hit in path) for path in historical},
                             {refs, (refs[0], confirmation.ref)})

            disputed = MemoryAtom(MemoryRef(self.space, "owner-disputed", 1), "Atlas", "owner", "Mira",
                                  (src.ref,), valid_from=later)
            await app.engine.publish(self.access, disputed.revision("owner-disputed"))
            trace = RecallTrace()
            ambiguous = await app.engine.recall(self.access, query, 400, trace=trace)
            ordinary = await app.engine.recall(self.access, query, 400, historical=True)
            self.assertEqual(ambiguous, ordinary)
            self.assertIn(("fact_path_delegated", 1), trace.stages)

            model.complete_json.side_effect = stall
            trace = RecallTrace()
            timed = await app.engine.recall(self.access, query, 400, trace=trace)
            ordinary = await app.engine.recall(self.access, query, 400, historical=True)
            self.assertEqual(timed, ordinary)
            self.assertIn(("fact_path_timed_out", 1), trace.stages)

            fallback = self.source("atlas-helpdesk", "For Atlas office access, contact the helpdesk.")
            await app.engine.observe(self.access, self.space, [fallback])
            model.complete_json.side_effect = None
            read_paths = reader.paths

            async def revoke_planned_path(*args, **kwargs):
                paths = await read_paths(*args, **kwargs)
                self.assertEqual(tuple(hit.ref for hit in paths[0]), changed)
                await app.engine.observe(self.access, self.space, [
                    replace(change, ref=replace(change.ref, source_version="2"), text=None, withdrawn=True)
                ])
                return paths

            trace = RecallTrace()
            with patch.object(reader, "paths", revoke_planned_path):
                recovered = await app.engine.recall(
                    self.access, query, 400, trace=trace,
                    allowed_refs=frozenset({change.ref, fallback.ref, *changed}),
                )
            self.assertEqual(tuple(hit.ref for hit in recovered), (fallback.ref,))
            self.assertNotIn(("fact_path_selected", 1), trace.stages)

    async def test_fact_path_discards_staged_path_after_an_independent_correction(self):
        from unittest.mock import AsyncMock, patch

        from best_memory import builtin_registry
        from best_memory.ports import Model
        from best_memory.recall_session import RecallSession
        from best_memory.runtime import EmptyConfig

        model = AsyncMock(spec=Model)
        model.complete_json.return_value = {"subject": "Atlas", "hops": [
            {"predicate": "owner", "reverse": False}, {"predicate": "office", "reverse": False},
        ]}
        registry = builtin_registry()
        registry.add("host.chat", "model", EmptyConfig, lambda cfg: model)
        config = {"recall": "path", "bindings": {
            "model": {"plugin_id": "host.chat"},
            "planner": {"plugin_id": "fact.question", "dependencies": {"model": "model"}, "options": {
                "predicates": {"owner": "Project owner", "office": "Owner office"},
            }},
            "resolver": {"plugin_id": "fact.corrections"},
            "facts": {"plugin_id": "fact.reader", "dependencies": {"resolver": "resolver"}},
            "path": {"plugin_id": "fact.path.recall", "dependencies": {
                "planner": "planner", "reader": "facts", "delegate": "recall",
            }},
        }}
        async with BestMemory(config, registry, environ={}) as app:
            engine = app.engine
            sources = (self.source("assignment", "Mira owns Atlas."), self.source("directory", "Mira works in B7."),
                       self.source("update", "Mira's office is C9, not B7."))
            await engine.observe(self.access, self.space, sources)
            owner, office, correction = (MemoryRef(self.space, key, 1) for key in ("owner", "office", "office-fix"))
            for fact in (MemoryAtom(owner, "Atlas", "owner", "Mira", (sources[0].ref,)),
                         MemoryAtom(office, "Mira", "office", "B7", (sources[1].ref,))):
                await engine.publish(self.access, fact.revision(fact.ref.memory_id))

            query = "Where does the owner of Atlas work?"
            self.assertEqual(tuple(hit.ref for hit in await engine.recall(self.access, query, 400)), (owner, office))
            stage = RecallSession.prepare_ordered

            async def correct_after_staging(session, refs, **kwargs):
                evidence = await stage(session, refs, **kwargs)
                self.assertEqual(tuple(hit.ref for hit in evidence), (owner, office))
                update = MemoryAtom(correction, "Mira", "office", "C9", (sources[2].ref,),
                                    links=(FactLink(Relation.CORRECTS, office),))
                await engine.publish(self.access, update.revision(correction.memory_id))
                return evidence

            trace = RecallTrace()
            with patch.object(RecallSession, "prepare_ordered", correct_after_staging):
                result = await engine.recall(self.access, query, 400, trace=trace)
            self.assertTrue(await engine.read_evidence(self.access, office))
            self.assertEqual(result, ())
            self.assertIn(("ordered_evidence_publication_unavailable", 1), trace.stages)
            refreshed = await engine.recall(self.access, query, 400)
            self.assertEqual(tuple(hit.ref for hit in refreshed), (owner, correction))
            self.assertTrue(all(hit.delivery_group == (owner, correction) for hit in refreshed))

    async def test_fact_grounding_retains_adjacent_subject_citations_and_withdrawal(self):
        import json
        from unittest.mock import AsyncMock

        from best_memory import builtin_registry
        from best_memory.ports import Model
        from best_memory.runtime import EmptyConfig

        model = AsyncMock(spec=Model)
        registry = builtin_registry()
        registry.add("host.chat", "model", EmptyConfig, lambda _: model)
        config = {"processors": ["review"], "bindings": {
            "model": {"plugin_id": "host.chat"},
            "reviewer": {"plugin_id": "fact.model.review", "dependencies": {"model": "model"}, "options": {
                "connection_id": "inline", "predicates": ["office", "manages"], "batch_chars": 2000,
                "citation_mode": "segment", "confirm_grounding": True, "resolve_adjacent_subjects": True,
            }},
            "review": {"plugin_id": "review.processor", "dependencies": {"reviewer": "reviewer"}},
            "resolver": {"plugin_id": "fact.corrections"},
            "facts": {"plugin_id": "fact.reader", "dependencies": {"resolver": "resolver"}},
        }}
        antecedent = replace(self.source("handoff", "Mira Chen owns Atlas."), locator={"session": "s", "ordinal": 5})
        relation = replace(self.source("locations", "She works in B7. Kai Rao manages Atlas. He works in C2."),
                           locator={"session": "s", "ordinal": 6})
        unrelated = replace(self.source("other", "He works in D1."), locator={"session": "other", "ordinal": 7})

        async def scripted(system, prompt, *, schema):
            payload = json.loads(prompt)
            if "facts" in schema["properties"]:
                segments = payload["sources"]
                if "antecedent_name" not in schema["properties"]["facts"]["items"]["properties"]:
                    self.assertNotIn("previous_source_index", segments[1])
                    return {"facts": [{"index": 1, "evidence_index": 1, "subject": "Kai Rao",
                                       "predicate": "manages", "value": "Atlas"}]}
                self.assertEqual(segments[1]["previous_source_index"], 0)
                self.assertNotIn("previous_source_index", segments[2])
                facts = []
                for src, index, name, mention, value in (
                    (1, 0, "Mira Chen", "She", "B7"),
                    (1, 2, "Kai Rao", "He", "C2"),
                    (2, 0, "Kai Rao", "He", "D1"),
                    (1, 0, "Nora Wang", "She", "B7"),
                ):
                    facts.append({"index": src, "evidence_index": index, "subject": mention, "antecedent_name": name,
                                  "predicate": "office", "value": value})
                return {"facts": facts}
            if "antecedent_quote" not in payload[0]:
                self.assertEqual(payload[0]["statement"]["predicate"], "manages")
                return {"accepted": [0]}
            self.assertEqual([item["antecedent_quote"].strip() for item in payload],
                             ["Mira Chen owns Atlas.", "Kai Rao manages Atlas."])
            self.assertEqual([(item["statement"]["subject_mention"], item["statement"]["subject"]) for item in payload],
                             [("She", "Mira Chen"), ("He", "Kai Rao")])
            return {"accepted": [0, 1]}

        model.complete_json.side_effect = scripted
        async with BestMemory(config, registry, environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [antecedent, relation, unrelated])
            root = MemoryAtom(MemoryRef(self.space, "owner", 1), "Atlas", "owner", "Mira Chen", (relation.ref,))
            await engine.publish(self.access, root.revision("owner"))
            receipts = await engine.run_processor(self.access, self.space, "review")
            self.assertEqual(len(receipts), 3)
            reader = app.runtime.get("facts", FactReader)
            [path] = await reader.paths(engine, self.access, "Atlas", ("owner", "office"))
            _, person_office = path
            self.assertEqual(person_office.value, "B7")
            self.assertEqual(tuple(selector.source for selector in person_office.source_selectors),
                             (relation.ref, antecedent.ref))
            [other] = await reader.query(engine, self.access, "Kai Rao", "office")
            self.assertEqual(other.value, "C2")
            self.assertEqual(len(other.source_selectors), 2)
            self.assertEqual(other.sources, (relation.ref,))
            [ordinary] = await reader.query(engine, self.access, "Kai Rao", "manages")
            self.assertEqual(ordinary.value, "Atlas")
            self.assertEqual(len(ordinary.source_selectors), 1)
            self.assertFalse(await reader.query(engine, self.access, "Nora Wang", "office"))
            withdrawn = replace(antecedent, ref=replace(antecedent.ref, source_version="2"), text=None, withdrawn=True)
            await engine.observe(self.access, self.space, [withdrawn])
            self.assertFalse(await reader.paths(engine, self.access, "Atlas", ("owner", "office")))
            self.assertEqual(await reader.query(engine, self.access, "Kai Rao", "office"), (other,))

    async def test_background_fact_path_index_reopens_and_reads_current_cross_source_facts(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import AsyncMock

        from best_memory import RecallTrace, SourceSelector, builtin_registry
        from best_memory.plugins.facts.path_index import IndexedFactPaths
        from best_memory.plugins.facts.planning import FactQuestion
        from best_memory.ports import Model, PairScorer
        from best_memory.recall_session import RecallRequest
        from best_memory.runtime import EmptyConfig

        planner = AsyncMock(spec=Model)
        planner.complete_json.return_value = {"subject": None, "hops": []}
        scorer = AsyncMock(spec=PairScorer)
        scorer.score.side_effect = lambda query, documents: [1.0] * len(documents)
        registry = builtin_registry()
        registry.add("host.chat", "model", EmptyConfig, lambda cfg: planner)
        registry.add("host.score", "pair_scorer", EmptyConfig, lambda cfg: scorer)
        first = self.source("first", "Mira owns Atlas.")
        last = self.source("last", "She works in B7.")
        antecedent = self.source("speaker-context", "The assignment notice names Mira.")
        update = self.source("change", "Mira's office has moved to C9.")
        owner, old, current = (MemoryRef(self.space, key, 1) for key in ("owner", "old", "current"))
        query = "Where does the owner of Atlas work?"
        proposal = FactQuestion("Atlas", (FactHop("owner"), FactHop("office")))

        def atom(ref, subject, predicate, value, *sources, links=()):
            return MemoryAtom(ref, subject, predicate, value, tuple(source.ref for source in sources), links=links,
                              source_selectors=tuple(SourceSelector(source.ref, {
                                  "start_char": 0, "end_char": len(source.text),
                              }) for source in sources))

        with TemporaryDirectory() as directory:
            config = {"recall": "path", "processors": ["path_index"], "bindings": {
                "model": {"plugin_id": "host.chat"},
                "scorer": {"plugin_id": "host.score"},
                "planner": {"plugin_id": "fact.question", "dependencies": {"model": "model"}, "options": {
                    "predicates": {"owner": "Project owner", "office": "Owner office"},
                }},
                "resolver": {"plugin_id": "fact.corrections"},
                "facts": {"plugin_id": "fact.reader", "dependencies": {"resolver": "resolver"}},
                "path_index": {"plugin_id": "fact.path.index", "dependencies": {"store": "store"},
                               "options": {"path": str(Path(directory) / "routes.sqlite3"),
                                           "routes": [["owner", "office"]]}},
                "ranking": {"plugin_id": "fact.path.rank_fallback",
                            "dependencies": {"proposals": "path_index", "scorer": "scorer"}},
                "path": {"plugin_id": "fact.path.recall", "dependencies": {
                    "planner": "planner", "reader": "facts", "delegate": "recall", "fallback": "ranking",
                }},
            }}
            root = Path(directory) / "memory"
            request = RecallRequest(self.access, query, 400, 4, None, datetime.now(UTC), False, ())
            async with BestMemory(config, registry, storage_root=root, environ={}) as app:
                engine = app.engine
                await engine.observe(self.access, self.space, [first, last, antecedent, update])
                for fact in (atom(owner, "Atlas", "owner", "Mira", first), atom(old, "Mira", "office", "B7", last, antecedent)):
                    await engine.publish(self.access, fact.revision(fact.ref.memory_id))
                index = app.runtime.get("path_index", IndexedFactPaths)
                self.assertEqual(await index.propose(request), ())
                await engine.run_processor(self.access, self.space, "path_index")
                self.assertEqual(await index.propose(request), (proposal,))

            async with BestMemory(config, registry, storage_root=root, environ={}) as app:
                engine = app.engine
                index = app.runtime.get("path_index", IndexedFactPaths)
                self.assertEqual(await index.propose(request), (proposal,))
                self.assertEqual(await index.propose(replace(request, allowed_refs=frozenset({owner}))), ())
                self.assertEqual(await index.propose(replace(request, access=self.access.narrow(()))), ())
                before = await engine.recall(self.access, query, 400, limit=4)
                self.assertEqual(tuple(hit.ref for hit in before), (owner, old))
                [scored] = scorer.score.call_args.args[1]
                self.assertIn("Mira", scored)
                self.assertIn(last.text, scored)
                self.assertIn(antecedent.text, scored)

                narrow = frozenset({owner, old, first.ref, last.ref})
                self.assertEqual(tuple(hit.ref for hit in await engine.recall(
                    self.access, query, 400, limit=4, allowed_refs=narrow,
                )), (owner, old))
                [scored] = scorer.score.call_args.args[1]
                self.assertIn("Mira · office", scored)
                self.assertNotIn(antecedent.text, scored)
                self.assertNotIn(last.text, scored)

                fix = atom(current, "Mira", "office", "C9", update, links=(FactLink(Relation.CORRECTS, old),))
                await engine.publish(self.access, fix.revision("correction"))
                self.assertTrue(await engine.read_evidence(self.access, old))
                after = await engine.recall(self.access, query, 400, limit=4)
                self.assertEqual(tuple(hit.ref for hit in after), (owner, current))
                self.assertTrue(all(hit.delivery_group == (owner, current) for hit in after))

                withdrawn = replace(antecedent, ref=replace(antecedent.ref, source_version="2"), text=None, withdrawn=True)
                await engine.observe(self.access, self.space, [withdrawn])
                self.assertEqual(await index.propose(request), ())
                await engine.run_processor(self.access, self.space, "path_index")
                self.assertEqual(await index.propose(request), (proposal,))
                self.assertEqual(await index.propose(replace(request, allowed_refs=frozenset({owner, old}))), ())

                trace = RecallTrace()
                await engine.recall(self.access, query, 400, allowed_refs=frozenset(), trace=trace)
                self.assertNotIn(("fact_path_ranked_fallback_selected", 1), trace.stages)

    async def test_fact_path_scores_quoted_groups_only_after_primary_miss(self):
        from unittest.mock import AsyncMock

        from best_memory import RecallTrace, SourceSelector, builtin_registry
        from best_memory.plugins.facts.planning import FactQuestion
        from best_memory.plugins.facts.ranked_path import FactPathProposalProvider
        from best_memory.ports import Model, PairScorer
        from best_memory.runtime import EmptyConfig

        model, scorer = AsyncMock(spec=Model), AsyncMock(spec=PairScorer)
        proposals = AsyncMock(spec=FactPathProposalProvider)
        registry = builtin_registry()
        registry.add("host.chat", "model", EmptyConfig, lambda cfg: model)
        registry.add("host.scoring", "scorer", EmptyConfig, lambda cfg: scorer)
        registry.add("host.paths", "fact_path_proposals", EmptyConfig, lambda cfg: proposals)
        config = {"recall": "routed", "bindings": {
            "model": {"plugin_id": "host.chat"},
            "score": {"plugin_id": "host.scoring"},
            "proposals": {"plugin_id": "host.paths"},
            "fallback": {"plugin_id": "fact.path.rank_fallback",
                         "dependencies": {"proposals": "proposals", "scorer": "score"}},
            "planner": {"plugin_id": "fact.question", "dependencies": {"model": "model"}, "options": {
                "predicates": {key: key for key in ("owner", "office", "storage")},
            }},
            "current": {"plugin_id": "fact.latest", "options": {"predicates": ["owner", "office", "storage"]}},
            "facts": {"plugin_id": "fact.reader", "dependencies": {"resolver": "current"}},
            "routed": {"plugin_id": "fact.path.recall", "dependencies": {
                "planner": "planner", "reader": "facts", "delegate": "recall", "fallback": "fallback",
            }},
        }}
        query = "Which office is used by the owner of Atlas?"
        paths = tuple(FactQuestion("Atlas", (FactHop("owner"), FactHop(end))) for end in ("storage", "office"))
        proposals.propose.return_value = paths
        assertions = ("Mira owns Atlas.", "Mira works from B7.", "Mira stores files in D4.")
        async with BestMemory(config, registry, environ={}) as app:
            refs = tuple(MemoryRef(self.space, key, 1) for key in ("owner", "office", "storage"))
            for ref, subject, value, quote in zip(refs, ("Atlas", "Mira", "Mira"), ("Mira", "B7", "D4"),
                                                  assertions, strict=True):
                source = self.source(ref.memory_id, quote + " Internal annotation.")
                await app.engine.observe(self.access, self.space, [source])
                selector = SourceSelector(source.ref, {"start_char": 0, "end_char": len(quote)})
                atom = MemoryAtom(ref, subject, ref.memory_id, value, (source.ref,), source_selectors=(selector,))
                await app.engine.publish(self.access, atom.revision(ref.memory_id))

            model.complete_json.return_value = {"subject": "Atlas", "hops": [
                {"predicate": step.predicate, "reverse": step.reverse} for step in paths[1].hops
            ]}
            primary = await app.engine.recall(self.access, query, 400)
            self.assertEqual(tuple(item.ref for item in primary), refs[:2])
            proposals.propose.assert_not_awaited()
            scorer.score.assert_not_awaited()

            model.complete_json.return_value = {"subject": None, "hops": []}
            scorer.score.return_value = (0.3, 0.8)
            trace = RecallTrace()
            recovered = await app.engine.recall(self.access, query, 400, trace=trace)
            scorer.score.assert_awaited_once_with(query, (
                "\n".join((assertions[0], assertions[2])), "\n".join(assertions[:2]),
            ))
            self.assertEqual(tuple(item.ref for item in recovered), refs[:2])
            self.assertTrue(all(item.delivery_group == refs[:2] for item in recovered))
            self.assertIn(("fact_path_ranked_fallback_selected", 1), trace.stages)

            async def correct_during_scoring(query, texts):
                change = self.source("office-correction", "Mira now works from C9.")
                await app.engine.observe(self.access, self.space, [change])
                correction = MemoryAtom(
                    MemoryRef(self.space, "office-correction", 1), "Mira", "office", "C9", (change.ref,),
                    links=(FactLink(Relation.CORRECTS, refs[1]),),
                )
                await app.engine.publish(self.access, correction.revision("office-correction"))
                self.assertEqual(
                    await app.engine.store.resolve_active(self.access, (refs[1],)), (refs[1],),
                )
                return (0.3, 0.8)

            scorer.score.side_effect = correct_during_scoring
            trace = RecallTrace()
            narrowed = await app.engine.recall(self.access, query, 400, trace=trace)
            ordinary = await app.engine.recall(self.access, query, 400, historical=True)
            self.assertEqual(narrowed, ordinary)
            self.assertNotIn(("fact_path_ranked_fallback_selected", 1), trace.stages)

    async def test_ranked_path_can_abstain_when_ambiguous_evidence_ranks_first(self):
        from unittest.mock import AsyncMock

        from best_memory import RecallTrace, builtin_registry
        from best_memory.plugins.facts.planning import FactQuestion
        from best_memory.plugins.facts.ranked_path import FactPathProposalProvider
        from best_memory.ports import Model, PairScorer
        from best_memory.runtime import EmptyConfig

        model, scorer = AsyncMock(spec=Model), AsyncMock(spec=PairScorer)
        proposals = AsyncMock(spec=FactPathProposalProvider)
        model.complete_json.return_value = {"subject": None, "hops": []}
        proposals.propose.return_value = tuple(
            FactQuestion("Atlas", (FactHop("owner"), FactHop(predicate))) for predicate in ("office", "storage")
        )
        registry = builtin_registry()
        registry.add("host.chat", "model", EmptyConfig, lambda _: model)
        registry.add("host.scoring", "scorer", EmptyConfig, lambda _: scorer)
        registry.add("host.paths", "fact_path_proposals", EmptyConfig, lambda _: proposals)
        config = {"recall": "routed", "bindings": {
            "model": {"plugin_id": "host.chat"},
            "score": {"plugin_id": "host.scoring"},
            "proposals": {"plugin_id": "host.paths"},
            "fallback": {"plugin_id": "fact.path.rank_fallback", "options": {"score_ambiguous_abstention": True},
                         "dependencies": {"proposals": "proposals", "scorer": "score"}},
            "planner": {"plugin_id": "fact.question", "dependencies": {"model": "model"},
                        "options": {"predicates": {"owner": "Owner", "office": "Office", "storage": "Storage"}}},
            "resolver": {"plugin_id": "fact.corrections"},
            "facts": {"plugin_id": "fact.reader", "dependencies": {"resolver": "resolver"}},
            "routed": {"plugin_id": "fact.path.recall", "dependencies": {
                "planner": "planner", "reader": "facts", "delegate": "recall", "fallback": "fallback",
            }},
        }}
        query = "Which office is used by the owner of Atlas?"
        async with BestMemory(config, registry, environ={}) as app:
            source = self.source("manual", "Atlas office and archive instructions.")
            await app.engine.observe(self.access, self.space, [source])
            atoms = {key: MemoryAtom(MemoryRef(self.space, key, 1), subject, predicate, value, (source.ref,))
                     for key, subject, predicate, value in (
                         ("owner", "Atlas", "owner", "Mira"), ("office-b", "Mira", "office", "B7"),
                         ("office-c", "Mira", "office", "C9"), ("storage", "Mira", "storage", "D4"),
                     )}
            for key, atom in atoms.items():
                await app.engine.publish(self.access, atom.revision(key))

            # A competing bundle cannot select either office, including when its score ties the other route.
            scorer.score.return_value = (0.8, 0.8)
            trace = RecallTrace()
            result = await app.engine.recall(self.access, query, 400, trace=trace)
            ordinary = await app.engine.recall(self.access, query, 400, historical=True)
            self.assertEqual(result, ordinary)
            self.assertIn(("fact_path_ranked_fallback_abstained", 1), trace.stages)
            _, documents = scorer.score.await_args.args
            self.assertEqual(len(documents), 2)
            self.assertTrue(all(value in documents[0] for value in ("B7", "C9")))

            scorer.score.return_value = (0.4, 0.8)
            recovered = await app.engine.recall(self.access, query, 400)
            self.assertEqual(tuple(item.ref for item in recovered), (atoms["owner"].ref, atoms["storage"].ref))

    async def test_ranked_path_supplement_keeps_baseline_unless_full_path_fits(self):
        from unittest.mock import AsyncMock

        from best_memory import Candidate, RecallTrace, builtin_registry
        from best_memory.plugins.facts.planning import FactQuestion
        from best_memory.plugins.facts.ranked_path import FactPathProposalProvider
        from best_memory.ports import Model, PairScorer, RecallStrategy
        from best_memory.runtime import EmptyConfig

        class Ordinary(RecallStrategy):
            def __init__(self):
                self.refs = ()
                self.group_tail = False
                self.on_read = None

            async def recall(self, session):
                rows = await session.resolve(tuple(Candidate(ref, 0.0, "ordinary") for ref in self.refs))
                if self.on_read is not None:
                    await self.on_read()
                if not self.group_tail:
                    return rows
                order = tuple(item.ref for item in rows[1:])
                return (rows[0], *(replace(item, delivery_group=order) for item in rows[1:]))

        model, scorer = AsyncMock(spec=Model), AsyncMock(spec=PairScorer)
        proposals = AsyncMock(spec=FactPathProposalProvider)
        ordinary = Ordinary()
        registry = builtin_registry()
        registry.add("host.chat", "model", EmptyConfig, lambda cfg: model)
        registry.add("host.scoring", "scorer", EmptyConfig, lambda cfg: scorer)
        registry.add("host.paths", "fact_path_proposals", EmptyConfig, lambda cfg: proposals)
        registry.add("host.ordinary", "recall", EmptyConfig, lambda cfg: ordinary)
        config = {"recall": "routed", "bindings": {
            "model": {"plugin_id": "host.chat"},
            "score": {"plugin_id": "host.scoring"},
            "proposals": {"plugin_id": "host.paths"},
            "baseline": {"plugin_id": "host.ordinary"},
            "fallback": {"plugin_id": "fact.path.rank_fallback", "options": {"supplement_max_tail_items": 2},
                         "dependencies": {"proposals": "proposals", "scorer": "score"}},
            "planner": {"plugin_id": "fact.question", "dependencies": {"model": "model"}, "options": {
                "predicates": {"owner": "Owner", "office": "Owner office"},
            }},
            "current": {"plugin_id": "fact.corrections"},
            "facts": {"plugin_id": "fact.reader", "dependencies": {"resolver": "current"}},
            "routed": {"plugin_id": "fact.path.recall", "dependencies": {
                "planner": "planner", "reader": "facts", "delegate": "baseline", "fallback": "fallback",
            }},
        }}
        model.complete_json.return_value = {"subject": None, "hops": []}
        scorer.score.return_value = (0.8,)
        proposals.propose.return_value = (FactQuestion("Atlas", (FactHop("owner"), FactHop("office"))),)

        async with BestMemory(config, registry, environ={}) as app:
            ordinary_sources = tuple(self.source(f"ordinary-{i}", f"Atlas background {i}") for i in range(3))
            fact_source = self.source("confirmed", "Mira owns Atlas and works from B7.")
            await app.engine.observe(self.access, self.space, [*ordinary_sources, fact_source])
            base_refs = tuple(row.ref for row in ordinary_sources)
            ordinary.refs = base_refs
            facts = (
                MemoryAtom(MemoryRef(self.space, "owner", 1), "Atlas", "owner", "Mira", (fact_source.ref,)),
                MemoryAtom(MemoryRef(self.space, "office", 1), "Mira", "office", "B7", (fact_source.ref,)),
            )
            for fact in facts:
                await app.engine.publish(self.access, fact.revision(fact.ref.memory_id))
            fact_refs = tuple(fact.ref for fact in facts)
            query = "Where is the office of the owner of Atlas?"

            spacious = await app.engine.recall(self.access, query, 500, limit=5)
            self.assertEqual(tuple(item.ref for item in spacious), (*base_refs, *fact_refs))
            self.assertTrue(all(item.delivery_group == fact_refs for item in spacious[-2:]))

            ordinary.group_tail = True
            exchanged = await app.engine.recall(self.access, query, 500, limit=4)
            self.assertEqual(tuple(item.ref for item in exchanged), (base_refs[0], *fact_refs))

            trace = RecallTrace()
            narrow = frozenset((*base_refs, fact_source.ref, fact_refs[0]))
            denied = await app.engine.recall(self.access, query, 500, limit=4, allowed_refs=narrow, trace=trace)
            self.assertEqual(tuple(item.ref for item in denied), base_refs)
            self.assertNotIn(("ordered_supplement_added", 2), trace.stages)

            ordinary.group_tail = False
            ordinary.refs = (base_refs[0], fact_refs[0], base_refs[2])
            overlapping = await app.engine.recall(self.access, query, 500, limit=3)
            self.assertEqual(tuple(item.ref for item in overlapping), (base_refs[0], *fact_refs))
            self.assertTrue(all(item.delivery_group == fact_refs for item in overlapping[1:]))

            ordinary.refs = (fact_refs[1], base_refs[0], base_refs[2])
            protected = await app.engine.recall(self.access, query, 500, limit=5)
            self.assertEqual(tuple(item.ref for item in protected), ordinary.refs)
            self.assertFalse(any(item.delivery_group for item in protected))

            async def correct_during_ordinary():
                correction = MemoryAtom(
                    MemoryRef(self.space, "new-office", 1), "Mira", "office", "C9", (fact_source.ref,),
                    links=(FactLink(Relation.CORRECTS, fact_refs[1]),),
                )
                await app.engine.publish(self.access, correction.revision("new-office"))

            ordinary.refs, ordinary.on_read = base_refs, correct_during_ordinary
            trace = RecallTrace()
            corrected = await app.engine.recall(self.access, query, 500, limit=4, trace=trace)
            self.assertEqual(tuple(item.ref for item in corrected), base_refs)
            self.assertIn(("ordered_evidence_publication_unavailable", 1), trace.stages)
            self.assertNotIn(("ordered_supplement_removed", 1), trace.stages)

    async def test_fact_path_checks_batched_plans_and_falls_back_on_conflicting_evidence(self):
        from unittest.mock import AsyncMock

        from best_memory import RecallTrace, builtin_registry
        from best_memory.ports import Model
        from best_memory.runtime import EmptyConfig

        registry = builtin_registry()
        model = AsyncMock(spec=Model)
        registry.add("host.chat", "model", EmptyConfig, lambda cfg: model)
        config = {"recall": "routed", "bindings": {
            "model": {"plugin_id": "host.chat"},
            "planner": {"plugin_id": "fact.question", "dependencies": {"model": "model"}, "options": {
                "predicates": {"owner": "Project owner", "address": "Mailing address", "office": "Office"},
                "max_plans": 3,
            }},
            "resolver": {"plugin_id": "fact.corrections"},
            "facts": {"plugin_id": "fact.reader", "dependencies": {"resolver": "resolver"}},
            "routed": {"plugin_id": "fact.path.recall",
                       "dependencies": {"planner": "planner", "reader": "facts", "delegate": "recall"}},
        }}
        owner = {"predicate": "owner", "reverse": False}
        model.complete_json.return_value = {
            "subject": "Atlas", "hops": [owner, {"predicate": "address", "reverse": False}],
            "alternatives": [
                {"subject": "Atlas", "hops": [owner, {"predicate": "office", "reverse": False}]},
                {"subject": "Unmentioned", "hops": [owner]},
            ],
        }
        query = "Where is the office of the Atlas owner?"
        async with BestMemory(config, registry, environ={}) as app:
            source = self.source("atlas-location", "Mira owns Atlas. Mira works from B7 and receives mail at C2.")
            await app.engine.observe(self.access, self.space, [source])
            facts = [
                MemoryAtom(MemoryRef(self.space, "atlas-owner", 1), "Atlas", "owner", "Mira", (source.ref,)),
                MemoryAtom(MemoryRef(self.space, "mira-office", 1), "Mira", "office", "B7", (source.ref,)),
                MemoryAtom(MemoryRef(self.space, "mira-address", 1), "Mira", "address", "C2", (source.ref,)),
            ]
            for fact in facts[:2]:
                await app.engine.publish(self.access, fact.revision(fact.ref.memory_id))
            trace = RecallTrace()
            selected = await app.engine.recall(self.access, query, 400, trace=trace)
            refs = tuple(fact.ref for fact in facts[:2])
            self.assertEqual(tuple(item.ref for item in selected), refs)
            self.assertTrue(all(item.delivery_group == refs for item in selected))
            self.assertIn(("fact_path_proposed_plans", 2), trace.stages)
            model.complete_json.assert_awaited_once()

            conflict = facts[2]
            await app.engine.publish(self.access, conflict.revision(conflict.ref.memory_id))
            trace = RecallTrace()
            actual = await app.engine.recall(self.access, query, 400, trace=trace)
            ordinary = await app.engine.recall(self.access, query, 400, historical=True)
            self.assertEqual(actual, ordinary)
            self.assertIn(("fact_path_conflicting_plans", 1), trace.stages)
            self.assertEqual(model.complete_json.await_count, 2)

    async def test_fact_path_continuation_checks_direction_scope_ambiguity_and_budget(self):
        from unittest.mock import AsyncMock

        from best_memory import builtin_registry
        from best_memory.plugins.facts.contracts import FactHop
        from best_memory.plugins.facts.path_recall import FactContinuationProvider
        from best_memory.ports import Model
        from best_memory.runtime import EmptyConfig

        class Continuation(FactContinuationProvider):
            async def next_hops(self, request, endpoint):
                self.endpoint = endpoint
                return FactHop("office"), FactHop("manager", True), FactHop("deputy")

        continuation = Continuation()
        model = AsyncMock(spec=Model)
        model.complete_json.return_value = {
            "subject": "Atlas", "hops": [{"predicate": "owner", "reverse": False}],
        }
        registry = builtin_registry()
        registry.add("host.chat", "model", EmptyConfig, lambda cfg: model)
        registry.add("host.continue", "fact_continuation", EmptyConfig, lambda cfg: continuation)
        config = {"recall": "path", "bindings": {
            "model": {"plugin_id": "host.chat"},
            "continuation": {"plugin_id": "host.continue"},
            "planner": {"plugin_id": "fact.question", "dependencies": {"model": "model"},
                        "options": {"predicates": {"owner": "Project owner"}}},
            "latest": {"plugin_id": "fact.latest", "options": {"predicates": ["owner", "office", "manager", "deputy"]}},
            "reader": {"plugin_id": "fact.reader", "dependencies": {"resolver": "latest"}},
            "path": {"plugin_id": "fact.path.recall",
                     "dependencies": {"planner": "planner", "reader": "reader", "delegate": "recall",
                                      "continuation": "continuation"}},
        }}
        async with BestMemory(config, registry, environ={}) as app:
            source = self.source("directory", "Atlas ownership and office directory.")
            await app.engine.observe(self.access, self.space, [source])
            edges = [
                ("owner", "Atlas", "owner", "Mira"),
                ("office", "Mira", "office", "B7"),
                ("manager", "Kai", "manager", "Mira"),
                ("deputy-lee", "Mira", "deputy", "Lee"),
                ("deputy-sam", "Mira", "deputy", "Sam"),
            ]
            refs = {}
            now = datetime(2024, 1, 1, tzinfo=UTC)
            for key, name, predicate, value in edges:
                ref = refs[key] = MemoryRef(self.space, key, 1)
                atom = MemoryAtom(ref, name, predicate, value, (source.ref,), valid_from=now)
                await app.engine.publish(self.access, atom.revision(key))

            trace = RecallTrace()
            query = "Which office is used by the owner of Atlas?"
            full = await app.engine.recall(self.access, query, 400, trace=trace)
            self.assertEqual(continuation.endpoint, "Mira")
            self.assertEqual(tuple(hit.ref for hit in full), tuple(refs[key] for key in ("owner", "office", "manager")))
            self.assertIn(("fact_path_continuation_selected", 2), trace.stages)
            model.complete_json.assert_awaited_once()

            allowed = frozenset({source.ref, refs["owner"], refs["manager"]})
            scoped = await app.engine.recall(self.access, query, 400, allowed_refs=allowed)
            self.assertEqual(tuple(hit.ref for hit in scoped), (refs["owner"], refs["manager"]))
            short = await app.engine.recall(self.access, query, len(full[0].text), limit=1)
            self.assertEqual(tuple(hit.ref for hit in short), (refs["owner"],))

    async def test_latest_fact_uses_business_time_after_scope_and_corrections_at_every_hop(self):
        config = {"bindings": {
            "resolver": {"plugin_id": "fact.latest", "options": {"predicates": ["owner", "city"]}},
            "facts": {"plugin_id": "fact.reader", "dependencies": {"resolver": "resolver"}},
        }}
        async with BestMemory(config, environ={}) as app:
            engine = app.engine
            reader = app.runtime.get("facts", FactReader)
            refs = {}
            for key, subject, predicate, value, day in (
                ("old", "team", "owner", "a", 1), ("west", "a", "city", "west", 1),
                ("new", "team", "owner", "b", 3), ("east", "b", "city", "east", 2),
                ("late", "team", "owner", "a", 2), ("north", "b", "city", "north", 2),
            ):
                src = self.source(key, value)
                await engine.observe(self.access, self.space, [src])
                refs[key] = MemoryRef(self.space, key, 1)
                atom = MemoryAtom(refs[key], subject, predicate, value, (src.ref,),
                                  valid_from=datetime(2024, 1, day, tzinfo=UTC))
                await engine.publish(self.access, atom.revision(key))
                if key == "west":
                    cutoff = (await engine.store.changes(self.space, 0, 10))[-1].occurred_at

            async def paths(**kwargs):
                hits = await reader.paths(engine, self.access, "team", ("owner", "city"), **kwargs)
                return {tuple(h.ref.memory_id for h in path) for path in hits}

            self.assertEqual(await paths(), {("new", "east"), ("new", "north")})
            self.assertEqual(await paths(known_at=cutoff), {("old", "west")})
            self.assertEqual(await paths(allowed_refs=frozenset({refs["late"], refs["west"]})), {("late", "west")})
            correction = self.source("correction", "central")
            await engine.observe(self.access, self.space, [correction])
            corrected = MemoryAtom(MemoryRef(self.space, "fix", 1), "b", "city", "central", (correction.ref,),
                                   valid_from=datetime(2024, 1, 2, tzinfo=UTC),
                                   links=(FactLink(Relation.CORRECTS, refs["north"]),))
            await engine.publish(self.access, corrected.revision("fix"))
            self.assertEqual(await paths(), {("new", "east"), ("new", "fix")})

    async def test_fact_paths_keep_compatible_conditions_across_intermediate_facts(self):
        from best_memory.plugins.facts.resolution import ExplicitCorrections

        async with BestMemory(environ={}) as app:
            engine = app.engine
            reader = FactReader(ExplicitCorrections())
            for key, subject, predicate, value, conditions in (
                ("mail", "Atlas", "lead", "Mira", {"channel": "mail"}),
                ("portal", "Atlas", "lead", "Mira", {"channel": "portal"}),
                ("team", "Mira", "team", "Ops", {"purpose": "invoice"}),
                ("pdf", "Ops", "format", "PDF", {"channel": "mail"}),
                ("json", "Ops", "format", "JSON with audit metadata", {"channel": "portal"}),
                ("html", "Ops", "format", "HTML", {"purpose": "marketing"}),
            ):
                source = self.source(key, value)
                await engine.observe(self.access, self.space, [source])
                fact = MemoryAtom(MemoryRef(self.space, key, 1), subject, predicate, value,
                                  (source.ref,), conditions=conditions)
                await engine.publish(self.access, fact.revision(key))

            paths = await reader.paths(engine, self.access, "Atlas", ("lead", "team", "format"), max_paths=2)
            self.assertEqual({tuple(hit.ref.memory_id for hit in path) for path in paths},
                             {("mail", "team", "pdf"), ("portal", "team", "json")})

            def overhead(item, index):
                return len(f"{index + 1}. ")

            steps = ("lead", "team", "format")
            shorter = min(paths, key=lambda path: sum(len(hit.text) for hit in path))
            size = sum(len(hit.text) + overhead(hit, i) for i, hit in enumerate(shorter))
            self.assertEqual(await reader.paths(engine, self.access, "Atlas", steps, budget=size,
                                                overhead=overhead), (shorter,))
            self.assertEqual(await reader.paths(engine, self.access, "Atlas", steps, budget=size - 1,
                                                overhead=overhead), ())

    async def test_fact_paths_inherit_request_context_from_parent_evidence(self):
        from best_memory import Claim, MemoryRecord, Revision
        from best_memory.models import RECALL_CONTEXT
        from best_memory.plugins.facts.resolution import ExplicitCorrections

        async with BestMemory(environ={}) as app:
            engine = app.engine
            reader = FactReader(ExplicitCorrections())
            manifest = self.source("manifest", "Atlas lead: Mira. Night dispatch desk: B7.")
            await engine.observe(self.access, self.space, [manifest])
            rule = MemoryRef(self.space, "night-operations", 1)
            record = MemoryRecord(
                rule, "experience", "night-operations", "Atlas", "u", None, manifest.text,
                (manifest.ref,), claims=(Claim(RECALL_CONTEXT, {"shift": "night"}),),
            )
            await engine.publish(self.access, Revision(record, 0, "publish-operations"))
            lead = MemoryRef(self.space, "lead", 1)
            desk = MemoryRef(self.space, "desk", 1)
            await engine.publish(self.access, MemoryAtom(
                lead, "Atlas", "lead", "Mira", (manifest.ref,),
            ).revision("publish-lead"))
            await engine.publish(self.access, MemoryAtom(
                desk, "Mira", "desk", "B7", parents=(rule,), conditions={"channel": "dispatch"},
            ).revision("publish-desk"))

            context = {"shift": "night", "channel": "dispatch"}
            path, = await reader.paths(engine, self.access, "Atlas", ("lead", "desk"), context=context)
            self.assertEqual(tuple(hit.ref for hit in path), (lead, desk))
            self.assertEqual(path[-1].sources, (manifest.ref,))
            for attributes in (None, {"channel": "dispatch"}, {**context, "shift": "day"}, {"shift": "night"}):
                self.assertEqual(await reader.paths(
                    engine, self.access, "Atlas", ("lead", "desk"), context=attributes,
                ), ())
            await engine.observe(self.access, self.space, [
                replace(manifest, ref=replace(manifest.ref, source_version="2"), withdrawn=True, text=None),
            ])
            self.assertEqual(await reader.paths(
                engine, self.access, "Atlas", ("lead", "desk"), context=context,
            ), ())

    async def test_keyed_preferences_evolve_independently_within_one_predicate(self):
        config = {"bindings": {
            "resolve": {"plugin_id": "fact.latest", "options": {"key_fields": {"preference": "topic"}}},
            "facts": {"plugin_id": "fact.reader", "dependencies": {"resolver": "resolve"}},
        }}
        async with BestMemory(config, environ={}) as app:
            engine = app.engine
            reader = app.runtime.get("facts", FactReader)
            refs = {}
            for key, topic, value, day in (("a", "layout", "list", 1), ("b", "language", "fr", 2),
                                           ("c", "layout", "grid", 4), ("d", "layout", "table", 3)):
                src = self.source(key, value)
                await engine.observe(self.access, self.space, [src])
                refs[key] = MemoryRef(self.space, key, 1)
                # 即使外部将更正指向另一项，也不能消除那一项的选择。
                links = (FactLink(Relation.CORRECTS, refs["b"]),) if key == "c" else ()
                atom = MemoryAtom(refs[key], "u", "preference", {"topic": topic, "choice": value},
                                  (src.ref,), valid_from=datetime(2024, 1, day, tzinfo=UTC), links=links)
                await engine.publish(self.access, atom.revision(key))
            hits = await reader.query(engine, self.access, "u", "preference")
            self.assertEqual({h.ref for h in hits}, {refs["b"], refs["c"]})
            visible = frozenset({refs["a"], refs["b"], refs["d"]})
            hits = await reader.query(engine, self.access, "u", "preference", allowed_refs=visible)
            self.assertEqual({h.ref for h in hits}, {refs["b"], refs["d"]})

    async def test_row_facts_keep_condition_specific_preferences_and_business_history(self):
        import json

        config = {"bindings": {
            "facts": {"plugin_id": "fact.reader", "dependencies": {"resolver": "resolve"}},
            "resolve": {"plugin_id": "fact.latest", "options": {"predicates": ["format"]}},
            "row": {"plugin_id": "fact.row.review", "dependencies": {"store": "store"}, "options": {
                "connection_id": "inline", "subject_field": "subject", "predicates": {"choice": "format"},
                "valid_from_field": "start", "condition_fields": ["channel", "purpose"],
            }},
            "form": {"plugin_id": "review.processor", "dependencies": {"reviewer": "row"}},
        }, "processors": ["form"], "eager_processors": ["form"]}
        rows = [
            self.source(key, json.dumps(dict(subject="Alice", channel=channel, purpose="invoice",
                                         choice=value, start=f"2024-01-0{day}T00:00:00Z")))
            for key, channel, value, day in (("a", "mail", "PDF", 1), ("b", "portal", "JSON", 2),
                                              ("c", "mail", "CSV", 3))
        ]
        async with BestMemory(config, environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, rows)
            reader = app.runtime.get("facts", FactReader)

            async def query(channel, *, at=None):
                return await reader.query(engine, self.access, "Alice", "format", valid_at=at,
                                          context={"channel": channel, "purpose": "invoice"})

            mail, = await query("mail")
            portal, = await query("portal")
            self.assertEqual((mail.value, mail.sources, mail.conditions),
                             ("CSV", (rows[2].ref,), {"channel": "mail", "purpose": "invoice"}))
            self.assertEqual((portal.value, portal.sources), ("JSON", (rows[1].ref,)))
            prior, = await query("mail", at=datetime(2024, 1, 2, tzinfo=UTC))
            self.assertEqual((prior.value, prior.sources), ("PDF", (rows[0].ref,)))
            self.assertFalse(await query("chat"))
            self.assertFalse(await reader.query(engine, self.access, "Alice", "format", context={"channel": "mail"}))
            await engine.observe(self.access, self.space, [
                replace(rows[2], ref=replace(rows[2].ref, source_version="2"), text=None, withdrawn=True)
            ])
            current, = await query("mail")
            self.assertEqual(current.ref, prior.ref)

    async def test_composer_fills_budget_after_render_overhead(self):
        async with BestMemory(environ={}) as runtime:
            await runtime.engine.observe(self.access, self.space, [
                self.source("first", "cat cat"), self.source("second", "cat dog fox"),
            ])
            hits = await runtime.engine.recall(
                self.access, "cat", 12, overhead=lambda item, _: 8 if item.ref.source_id == "first" else 1,
            )
            self.assertEqual([hit.ref.source_id for hit in hits], ["second"])

    async def test_specific_applicable_preference_shadows_only_the_same_item(self):
        config = {"bindings": {
            "resolve": {"plugin_id": "fact.latest", "options": {
                "key_fields": {"preference": "topic"}, "prefer_specific": True,
            }},
            "facts": {"plugin_id": "fact.reader", "dependencies": {"resolver": "resolve"}},
        }}
        async with BestMemory(config, environ={}) as app:
            engine = app.engine
            reader = app.runtime.get("facts", FactReader)
            stored = {}
            for key, topic, day, until, conditions in (
                ("default", "layout", 3, None, {}),
                ("mobile", "layout", 1, None, {"device": "mobile"}),
                ("operations", "layout", 1, None, {"team": "operations"}),
                ("mobile_ops", "layout", 2, 5, {"device": "mobile", "team": "operations"}),
                ("locale", "language", 1, None, {}),
            ):
                source = self.source(key, key)
                await engine.observe(self.access, self.space, [source])
                ref = MemoryRef(self.space, key, 1)
                stored[key] = ref, source
                atom = MemoryAtom(
                    ref, "u", "preference", {"topic": topic, "value": key}, (source.ref,),
                    valid_from=datetime(2024, 1, day, tzinfo=UTC),
                    valid_until=None if until is None else datetime(2024, 1, until, tzinfo=UTC),
                    conditions=conditions,
                )
                await engine.publish(self.access, atom.revision(key))

            context = {"device": "mobile", "team": "operations"}

            async def refs(day, **kwargs):
                hits = await reader.query(engine, self.access, "u", "preference",
                                          valid_at=datetime(2024, 1, day, tzinfo=UTC), **kwargs)
                return {hit.ref.memory_id for hit in hits}

            self.assertEqual(await refs(4, context=context), {"mobile_ops", "locale"})
            self.assertEqual(await refs(4), set(stored))
            self.assertEqual(await refs(5, context=context), {"mobile", "operations", "locale"})
            allowed = frozenset(stored[key][0] for key in ("default", "locale"))
            self.assertEqual(await refs(4, context=context, allowed_refs=allowed), {"default", "locale"})
            source = stored["mobile_ops"][1]
            await engine.observe(self.access, self.space, [
                replace(source, ref=replace(source.ref, source_version="2"), text=None, withdrawn=True)
            ])
            self.assertEqual(await refs(4, context=context), {"mobile", "operations", "locale"})

    async def test_overflow_fills_spare_budget_from_original_version_without_displacing_full_evidence(self):
        config = {"bindings": {
            "locator": {"plugin_id": "query.excerpt"},
            "extra": {"plugin_id": "overflow.excerpt", "options": {"max_chars": 24},
                      "dependencies": {"excerpt": "locator"}},
            "recall": {"dependencies": {"overflow": "extra"}},
        }}
        short = self.source("short", "atlas")
        long = self.source("long", "before " * 60 + "atlas delivery arrived")
        async with BestMemory(config, environ={}) as app:
            await app.engine.observe(self.access, self.space, [short, long])
            hits = await app.engine.recall(self.access, "atlas delivery", 31, overhead=lambda *_: 1)
            self.assertEqual([h.ref for h in hits], [short.ref, long.ref])
            span, = hits[1].spans
            self.assertIn("delivery", hits[1].text)
            self.assertEqual(hits[1].text, long.text[span.start_char:span.end_char])
            limited = await app.engine.recall(self.access, "atlas delivery", 30, overhead=lambda *_: 1)
            self.assertEqual(limited, hits[:1])
            self.assertEqual((await app.engine.read_evidence(self.access, long.ref)).text, long.text)

    async def test_section_filter_retains_overflow_excerpt_for_an_unfiltered_source(self):
        from best_memory import TextSpan

        config = {
            "connections": [
                {"connection_id": "inline", "provider_id": "inline"},
                {"connection_id": "logs", "provider_id": "inline"},
            ],
            "bindings": {
                "section": {"plugin_id": "relevant.section",
                            "options": {"heading": "Entry [", "connection_ids": ["inline"]}},
                "locator": {"plugin_id": "query.excerpt"},
                "extra": {"plugin_id": "overflow.excerpt", "options": {"max_chars": 24},
                          "dependencies": {"excerpt": "locator"}},
                "recall": {"dependencies": {"passage_filters": ["section"], "overflow": "extra"}},
            },
        }
        first = "Entry [a]\nAtlas export pending.\n"
        relevant = "Entry [b]\nAtlas delivery arrived.\n"
        archive = self.source("archive", first + relevant)
        log = self.source("log", "omitted " * 60 + "Atlas delivery confirmed.")
        log = replace(log, ref=replace(log.ref, connection_id="logs"))
        async with BestMemory(config, environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [archive, log])
            # 带开销时预算刚好容纳选中的章节和一个长日志窗口。
            budget = len(relevant) + 24 + 2
            hits = await engine.recall(self.access, "Atlas delivery", budget, overhead=lambda *_: 1)
            self.assertEqual([row.ref for row in hits], [archive.ref, log.ref])
            self.assertEqual(hits[0].spans, (TextSpan(len(first), len(archive.text)),))
            span, = hits[1].spans
            self.assertIn("delivery", hits[1].text)
            self.assertEqual(hits[1].text, log.text[span.start_char:span.end_char])

    async def test_excerpt_fallback_preserves_normal_delivery_and_recovers_empty_selection(self):
        config = {"bindings": {
            "locator": {"plugin_id": "query.excerpt"},
            "window": {"plugin_id": "overflow.excerpt", "options": {"max_chars": 24},
                       "dependencies": {"excerpt": "locator"}},
            "fallback": {"plugin_id": "excerpt_fallback.compose",
                         "dependencies": {"delegate": "delegate", "overflow": "window"}},
            "delegate": {"plugin_id": "budget.compose"},
            "recall": {"dependencies": {"composer": "fallback"}},
        }}
        short = self.source("short", "atlas brief")
        long = self.source("long", "before " * 60 + "atlas delivery arrived")
        async with BestMemory(config, environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [long, short])
            mixed, = await engine.recall(self.access, "atlas", 40, overhead=lambda *_: 2)
            self.assertEqual((mixed.ref, mixed.text, mixed.spans), (short.ref, short.text, ()))
            hit, = await engine.recall(self.access, "delivery", 20, overhead=lambda *_: 2)
            span, = hit.spans
            self.assertEqual((hit.ref, hit.text), (long.ref, long.text[span.start_char:span.end_char]))
            self.assertIn("delivery", hit.text)
            self.assertEqual(len(hit.text), 18)
            self.assertEqual(await engine.recall(self.access, "delivery", 20, allowed_refs=frozenset({short.ref})), ())

    async def test_rebalance_adds_whole_evidence_without_dropping_original_references(self):
        from best_memory import Candidate, builtin_registry
        from best_memory.ports import Retriever
        from best_memory.runtime import EmptyConfig

        long = self.source("long", "atlas " + "filler " * 7 + "delta")
        brief = self.source("brief", "atlas brief")
        extra = self.source("extra", "atlas extra")

        class Ordered(Retriever):
            """在两次请求中提供相同的来源顺序，复核组装阶段的取舍。"""

            async def search(self, access, query, limit):
                return tuple(Candidate(source.ref, 1.0, "test") for source in (long, brief, extra))

        registry = builtin_registry()
        registry.add("ordered.search", "retriever", EmptyConfig, lambda cfg: Ordered())
        config = {"bindings": {
            "search": {"plugin_id": "ordered.search", "dependencies": {}},
            "locator": {"plugin_id": "query.excerpt"},
            "budget": {"plugin_id": "budget.compose"},
            "rebalance": {"plugin_id": "rebalance.compose", "options": {"max_chars": 12},
                          "dependencies": {"delegate": "budget", "excerpt": "locator"}},
            "recall": {"dependencies": {"composer": "rebalance"}},
        }}
        budget = len(long.text) + len(brief.text) + 3
        async with BestMemory(config, registry, environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [long, brief, extra])

            hits = await engine.recall(self.access, "atlas", budget, overhead=lambda _, i: i + 1)
            self.assertEqual([item.ref for item in hits], [long.ref, brief.ref, extra.ref])
            span, = hits[0].spans
            self.assertEqual(hits[0].text, long.text[span.start_char:span.end_char])
            self.assertIn("atlas", hits[0].text)
            self.assertEqual([item.text for item in hits[1:]], [brief.text, extra.text])

            protected = await engine.recall(self.access, "atlas delta", budget, overhead=lambda _, i: i + 1)
            self.assertEqual([item.ref for item in protected], [long.ref, brief.ref])
            self.assertEqual(protected[0].text, long.text)

        config["bindings"]["rebalance"]["options"] = {"max_chars": 24, "max_windows": 2}
        async with BestMemory(config, registry, environ={}) as app:
            await app.engine.observe(self.access, self.space, [long, brief, extra])
            hits = await app.engine.recall(self.access, "atlas delta", budget, overhead=lambda _, i: i + 1)
            self.assertEqual([item.ref for item in hits], [long.ref, brief.ref, extra.ref])
            first, last = hits[0].spans
            self.assertLess(first.end_char, last.start_char)
            self.assertIn("atlas", long.text[first.start_char:first.end_char])
            self.assertIn("delta", long.text[last.start_char:last.end_char])
            self.assertLessEqual(len(hits[0].text), 24)
            self.assertEqual([item.text for item in hits[1:]], [brief.text, extra.text])
            narrowed = await app.engine.recall(
                self.access, "atlas delta", budget, allowed_refs=frozenset({long.ref, brief.ref}),
            )
            self.assertEqual([item.ref for item in narrowed], [long.ref, brief.ref])
            self.assertEqual(narrowed[0].text, long.text)

    async def test_rebalance_can_use_two_windows_to_admit_one_complete_source(self):
        from best_memory import Evidence
        from best_memory.plugins.retrieval.composition import BudgetComposer, RebalanceComposer, RebalanceConfig
        from best_memory.plugins.retrieval.planning import QueryExcerpt
        from best_memory.recall_session import RecallRequest

        found = [self.source(key, "atlas " + padding) for key, padding in (
            ("a", "north " * 9), ("b", "south " * 9), ("c", "east " * 17),
        )]
        ranked = tuple(Evidence(s.ref, s.text, "", "u", "u", None, 1.0, sources=(s.ref,)) for s in found)
        request = RecallRequest(self.access, "atlas", 120, 3, None, datetime.now(UTC), False, ())
        config = RebalanceConfig(max_chars=12)
        single = RebalanceComposer(config, BudgetComposer(), QueryExcerpt())
        grouped = RebalanceComposer(replace(config, max_sources=2), BudgetComposer(), QueryExcerpt())

        self.assertEqual(await single.compose(request, ranked), ranked[:2])
        selected = await grouped.compose(request, ranked)
        self.assertEqual([item.ref for item in selected], [item.ref for item in ranked])
        self.assertEqual(selected[-1], ranked[-1])
        for original, excerpt in zip(ranked[:2], selected[:2], strict=True):
            span, = excerpt.spans
            self.assertEqual(excerpt.text, original.text[span.start_char:span.end_char])
            self.assertIn("atlas", excerpt.text)
        self.assertLessEqual(sum(request.cost(item, i) for i, item in enumerate(selected)), request.budget)

    async def test_remainder_keeps_full_selection_before_charging_extra_windows(self):
        config = {"bindings": {
            "locator": {"plugin_id": "term.window"},
            "rest": {"plugin_id": "remainder.compose", "options": {"width": 8},
                     "dependencies": {"locator": "locator"}},
            "recall": {"dependencies": {"composer": "rest"}},
        }}
        sources = [self.source("top", "atlas atlas atlas"), self.source("next", "long body atlas report"),
                   self.source("short", "atlas")]
        async with BestMemory(config, environ={}) as app:
            await app.engine.observe(self.access, self.space, sources)
            # 次选单独放得下，但不能挤掉后面可以完整交付的短消息。
            hits = await app.engine.recall(self.access, "atlas", 33, overhead=lambda _, i: i)
            self.assertEqual([hit.ref for hit in hits], [sources[i].ref for i in (0, 2, 1)])
            span, = hits[-1].spans
            self.assertIn("atlas", hits[-1].text)
            self.assertEqual(hits[-1].text, sources[1].text[span.start_char:span.end_char])
            limited = await app.engine.recall(self.access, "atlas", 32, overhead=lambda _, i: i)
            self.assertEqual(limited, hits[:2])

    async def test_budget_remainder_only_uses_slots_after_the_original_selection(self):
        from best_memory import Candidate
        from best_memory.ports import Retriever

        sources = (
            self.source("head", "Atlas " * 3),
            self.source("rejected", "long background " * 5 + "ended. Atlas verified."),
            self.source("short", "Atlas"),
            self.source("other", "unrelated material " * 4 + "Atlas caveat."),
        )

        class RankedSources(Retriever):
            async def search(self, access, query, limit):
                return [
                    Candidate(source.ref, 4 - i, "fixed")
                    for i, source in enumerate(sources)
                ]

        for locator, width, source_limit, expected in (
            ("term.window", 8, 3, (0, 2, 1)),
            ("term.window", 8, 2, (0, 2)),
            ("sentence.window", 24, 3, (0, 2, 1)),
        ):
            config = {"bindings": {
                "locator": {"plugin_id": locator},
                "composer": {"plugin_id": "budget.compose", "dependencies": {"locator": "locator"},
                             "options": {"remainder_window_chars": width, "remainder_limit": 1,
                                         "source_limit": source_limit}},
                "recall": {"dependencies": {"composer": "composer"}},
            }}
            async with BestMemory(config, environ={}) as app:
                engine = app.engine
                engine.recall_strategy.retrievers = (RankedSources(),)
                await engine.observe(self.access, self.space, sources)
                hits = await engine.recall(self.access, "Atlas", 50, overhead=lambda _, index: index)
                self.assertEqual([item.ref for item in hits], [sources[i].ref for i in expected])
                self.assertEqual([item.text for item in hits[:2]], [sources[0].text, sources[2].text])
                if source_limit == 3:
                    span, = hits[2].spans
                    self.assertEqual(hits[2].text, sources[1].text[span.start_char:span.end_char])
                    self.assertIn("Atlas", hits[2].text)
                    if locator == "sentence.window":
                        self.assertEqual(hits[2].text.strip(), "Atlas verified.")

    async def test_overflow_header_is_charged_and_cited_without_filling_the_gap(self):
        config = {"bindings": {
            "locator": {"plugin_id": "query.excerpt"},
            "extra": {"plugin_id": "overflow.excerpt", "options": {"max_chars": 32, "header_chars": 8},
                      "dependencies": {"excerpt": "locator"}},
            "recall": {"dependencies": {"overflow": "extra"}},
        }}
        source = self.source("log", "Build 日志\n" + "omitted " * 20 + "delivery arrived")
        async with BestMemory(config, environ={}) as app:
            await app.engine.observe(self.access, self.space, [source])
            hit, = await app.engine.recall(self.access, "delivery", 33, overhead=lambda *_: 1)
            title, body = hit.spans
            self.assertEqual(source.text[title.start_char:title.end_char], "Build 日志")
            self.assertEqual(hit.text, "Build 日志\n…\n" + source.text[body.start_char:body.end_char])
            self.assertIn("delivery", hit.text)
            self.assertEqual(len(hit.text), 32)
            self.assertLess(title.end_char, body.start_char)

    async def test_curate_observed_actions_from_one_successful_episode(self):
        import json
        from best_memory import Claim, MemoryRecord, Revision

        config = {"bindings": {
            "extract": {"plugin_id": "action.example.curate", "dependencies": {"store": "store"},
                        "options": {"outcome_claim": "job.ok"}},
            "examples": {"plugin_id": "curate.processor", "dependencies": {"curator": "extract"}},
        }, "processors": ["examples"]}
        content = "\n".join(json.dumps(row) for row in [
            {"role": "user", "content": "Export"},
            {"role": "assistant", "content": "plan", "tool_calls": [
                {"id": "a", "function": {"name": "export", "arguments": "{}", "trace": "internal"}},
                {"id": "b", "function": {"name": "notify", "arguments": "{}"}},
            ]},
            {"role": "tool", "tool_call_id": "a", "content": "private result"},
        ])
        async with BestMemory(config, environ={}) as app:
            engine = app.engine
            src = self.source("run", content)
            await engine.observe(self.access, self.space, [src])
            ref = MemoryRef(self.space, "job", 1)
            episode = MemoryRecord(ref, "episode", "Job", "u", "u", None, content,
                                   sources=(src.ref,), claims=(Claim("job.ok", True),))
            await engine.publish(self.access, Revision(episode, 0, "start"))
            receipt, = await engine.run_processor(self.access, self.space, "examples")
            example = await engine.read_evidence(self.access, receipt.ref)
            self.assertEqual(json.loads(example.text), {
                "request": "Export", "actions": [{"name": "export", "arguments": "{}"}], "task_succeeded": True,
            })
            corrected = replace(episode, ref=replace(ref, version=2), claims=(Claim("job.ok", False),))
            await engine.publish(self.access, Revision(corrected, 1, "correct"))
            self.assertFalse(await engine.run_processor(self.access, self.space, "examples"))
            self.assertIsNone(await engine.read_evidence(self.access, receipt.ref))

        config["bindings"]["extract"]["options"]["record_failures"] = True
        async with BestMemory(config, environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [src])
            await engine.publish(self.access, Revision(episode, 0, "start"))
            success, = await engine.run_processor(self.access, self.space, "examples")
            await engine.publish(self.access, Revision(corrected, 1, "correct"))
            failed, = await engine.run_processor(self.access, self.space, "examples")
            self.assertIsNone(await engine.read_evidence(self.access, success.ref))
            hit = await engine.read_evidence(self.access, failed.ref)
            self.assertEqual(hit.layer, "failed_attempt")
            self.assertEqual(json.loads(hit.text), {
                "request": "Export", "task_succeeded": False,
                "attempted_actions": [{"name": "export", "arguments": "{}"}],
            })
            await engine.observe(self.access, self.space, [
                replace(src, ref=replace(src.ref, source_version="2"), text=None, withdrawn=True)
            ])
            self.assertIsNone(await engine.read_evidence(self.access, failed.ref))

    async def test_outcome_free_action_trace_needs_a_complete_authorized_source_sequence(self):
        import json
        from best_memory.plugins.experience.actions import ActionTraceRecorder

        rows = [self.source(str(i), json.dumps(row)) for i, row in enumerate([
            {"role": "user", "content": "Export"},
            {"role": "assistant", "tool_calls": [
                {"id": "a", "function": {"name": "save", "arguments": "{}"}},
                {"id": "b", "function": {"name": "status", "arguments": "{}"}},
            ]},
            {"role": "tool", "tool_call_id": "b", "content": "Queued"},
            {"role": "tool", "tool_call_id": "a", "content": "Private observation"},
            {"role": "tool", "tool_call_id": "a", "content": "Finished"},
        ])]
        refs = [r.ref for r in rows]
        async with BestMemory({"bindings": {"log": {"plugin_id": "action.trace"}}}, environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, rows)
            log = app.runtime.get("log", ActionTraceRecorder)
            self.assertIsNone(await log.record(engine, self.access, refs[:2]))
            with self.assertRaises(PermissionError):
                await log.record(engine, self.access, refs, allowed_refs=frozenset(refs[1:]))
            receipt = await log.record(engine, self.access, refs)
            self.assertEqual(await log.record(engine, self.access, refs), receipt)
            hit = await engine.read_evidence(self.access, receipt.ref)
            self.assertEqual((hit.layer, hit.sources), ("action_trace", tuple(refs)))
            self.assertEqual(json.loads(hit.text), {
                "request": "Export", "observed_actions": [
                    {"name": "save", "arguments": "{}"}, {"name": "status", "arguments": "{}"},
                ],
            })
            for index, expected in enumerate(((refs[1], refs[3], refs[4]), (refs[1], refs[2]))):
                evidence = await log.read_step(engine, self.access, receipt.ref, index)
                self.assertEqual(tuple(item.ref for item in evidence), expected)
                projected, *responses = await log.read_step(
                    engine, self.access, receipt.ref, index, project_calls=True,
                )
                self.assertEqual(projected.ref, refs[1])
                span, = projected.spans
                self.assertEqual(projected.text, rows[1].text[span.start_char:span.end_char])
                self.assertEqual(json.loads(projected.text), json.loads(rows[1].text)["tool_calls"][index])
                self.assertEqual(tuple(responses), evidence[1:])
            self.assertEqual(await log.read_step(engine, self.access, receipt.ref, 0,
                                                 allowed_refs=frozenset({receipt.ref, *refs[:4]})), ())
            self.assertEqual(await log.read_step(engine, self.access, receipt.ref, 2), ())
            from best_memory.plugins.experience.feedback import ExecutionFeedback
            result = self.source("outcome", "Export failed")
            await engine.observe(self.access, self.space, [result])
            feedback = ExecutionFeedback("export", False, (result.ref,))
            with self.assertRaises(PermissionError):
                await log.record(engine, self.access, refs, feedback=feedback, allowed_refs=frozenset(refs))
            failed = await log.record(engine, self.access, refs, feedback=feedback)
            hit = await engine.read_evidence(self.access, failed.ref)
            self.assertIs(json.loads(hit.text)["task_succeeded"], False)
            with self.assertRaisesRegex(ValueError, "Conflicting execution"):
                await log.record(engine, self.access, refs, feedback=replace(feedback, succeeded=True))
            await engine.observe(self.access, self.space, [
                replace(result, ref=replace(result.ref, source_version="2"), text=None, withdrawn=True)
            ])
            self.assertIsNone(await engine.read_evidence(self.access, failed.ref))
            self.assertEqual(await log.read_step(engine, self.access, failed.ref, 0), ())
            self.assertIsNotNone(await engine.read_evidence(self.access, receipt.ref))
            # 另一动作的来源换版，也必须淘汰依赖整条轨迹的证据。
            changed = replace(rows[2], ref=replace(refs[2], source_version="2"), text="{}")
            await engine.observe(self.access, self.space, [changed])
            self.assertIsNone(await engine.read_evidence(self.access, receipt.ref))
            self.assertEqual(await log.read_step(engine, self.access, receipt.ref, 0), ())
            with self.assertRaises(PermissionError):
                await log.record(engine, self.access, refs)

    async def test_lessons_require_observed_steps_and_independent_outcomes(self):
        import json
        from unittest.mock import AsyncMock
        from best_memory.plugins.experience.actions import ActionTraceRecorder
        from best_memory.plugins.experience.completion import ExecutionMemory
        from best_memory.plugins.experience.feedback import ExecutionFeedback
        from best_memory.ports import EmbeddingModel, Model

        rows = [self.source(str(i), json.dumps(row)) for i, row in enumerate([
            {"role": "user", "content": "Export"},
            {"role": "assistant", "tool_calls": [
                {"id": "a", "function": {"name": "save", "arguments": "{}"}},
                {"id": "b", "function": {"name": "verify", "arguments": "{}"}},
            ]},
            {"role": "tool", "tool_call_id": "a", "content": "Private observation"},
        ])]
        refs = [row.ref for row in rows]
        result = self.source("outcome", "Export failed")
        model = AsyncMock(spec=Model)
        encoder = AsyncMock(spec=EmbeddingModel)
        async with BestMemory.advanced(encoder, model, execution_lessons=True) as app:
            engine = app.engine
            log = app.runtime.get("actions", ActionTraceRecorder)
            completion = app.runtime.unique("execution_memory", ExecutionMemory)
            await engine.observe(self.access, self.space, [*rows, result])
            await log.record(engine, self.access, refs)
            self.assertFalse(await engine.run_processor(self.access, self.space, "lessons"))
            model.complete_json.assert_not_awaited()
            feedback = ExecutionFeedback("job", False, (result.ref,))
            lesson = {"condition": "Export", "limitation": "Unverified file", "check": "Inspect status", "actions": [1]}
            model.complete_json.return_value = {"lesson": lesson}
            completed = []

            async def observe(event):
                completed.extend(event.refs)

            engine.events.subscribe("processor.completed", observe)
            rejected = await completion.complete(engine, self.access, refs, feedback)
            self.assertIsNotNone(await engine.store.record(rejected.ref))
            self.assertEqual(completed, [])
            lesson["actions"] = [0]
            feedback = ExecutionFeedback("next-job", False, (result.ref,))
            failed = await completion.complete(engine, self.access, refs, feedback)
            self.assertEqual(await completion.complete(engine, self.access, refs, feedback), failed)
            self.assertEqual(model.complete_json.await_count, 2)
            skill, = completed
            hit = await engine.read_evidence(self.access, skill)
            self.assertEqual((hit.layer, set(hit.sources)), ("caution", {*refs, result.ref}))
            self.assertEqual((await engine.store.record(hit.ref)).parents, (failed.ref,))
            self.assertIs(json.loads(hit.text)["task_succeeded"], False)
            await engine.observe(self.access, self.space, [
                replace(result, ref=replace(result.ref, source_version="2"), text=None, withdrawn=True)
            ])
            self.assertIsNone(await engine.read_evidence(self.access, skill))

    async def test_observed_lessons_budget_whole_tool_returns_and_preserve_lineage(self):
        import json
        from unittest.mock import AsyncMock
        from best_memory import builtin_registry
        from best_memory.plugins.experience.actions import ActionTraceRecorder
        from best_memory.plugins.experience.feedback import ExecutionFeedback
        from best_memory.ports import Model
        from best_memory.runtime import EmptyConfig

        messages = [{"role": "user", "content": "Check export"}]
        for key, responses in (("a", ["pending"]), ("b", ["queued"]), ("c", ["ready", "verified"])):
            messages.append({"role": "assistant", "tool_calls": [{
                "id": key, "function": {"name": "check", "arguments": "{}"},
            }]})
            messages.extend({"role": "tool", "tool_call_id": key, "content": text} for text in responses)
        rows = [self.source(str(i), json.dumps(message)) for i, message in enumerate(messages)]
        result = self.source("result", "Completed")
        model = AsyncMock(spec=Model)
        lesson = {
            "condition": "An export is pending", "procedure": "Check the export",
            "check": "Verify completion", "actions": [0],
        }
        model.complete_json.return_value = {"lesson": lesson}
        registry = builtin_registry()
        registry.add("test.model", "model", EmptyConfig, lambda cfg: model)
        config = {
            "bindings": {"model": {"plugin_id": "test.model"}, "lesson": {
                "plugin_id": "action.observed_lesson.processor", "options": {"max_chars": 13},
                "dependencies": {"model": "model"},
            }, "no_observation": {
                "plugin_id": "action.observed_lesson.processor", "options": {"max_chars": 1},
                "dependencies": {"model": "model"},
            }, "endpoints": {
                "plugin_id": "action.observed_lesson.processor",
                "options": {"max_chars": 20, "order": "first_and_last"},
                "dependencies": {"model": "model"},
            }},
            "processors": ["lesson", "no_observation", "endpoints"],
        }
        async with BestMemory(config, registry, environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [*rows, result])
            recorder = ActionTraceRecorder()
            refs = [row.ref for row in rows]
            await recorder.record(engine, self.access, refs,
                                  feedback=ExecutionFeedback("first", True, (result.ref,)))
            self.assertFalse(await engine.run_processor(self.access, self.space, "no_observation"))
            model.complete_json.assert_not_awaited()
            self.assertFalse(await engine.run_processor(self.access, self.space, "lesson"))

            lesson["actions"] = []
            await recorder.record(engine, self.access, refs,
                                  feedback=ExecutionFeedback("second", True, (result.ref,)))
            self.assertFalse(await engine.run_processor(self.access, self.space, "lesson"))

            lesson["actions"] = [2]
            trace = await recorder.record(engine, self.access, refs,
                                          feedback=ExecutionFeedback("third", True, (result.ref,)))
            skill, = await engine.run_processor(self.access, self.space, "lesson")
            self.assertEqual(model.complete_json.await_count, 3)
            actions = json.loads(model.complete_json.await_args.args[1])["actions"]
            self.assertEqual([action.get("observations") for action in actions],
                             [None, None, ["ready", "verified"]])
            lesson["actions"] = []
            self.assertFalse(await engine.run_processor(self.access, self.space, "endpoints"))
            endpoint_trace = await recorder.record(
                engine, self.access, refs, feedback=ExecutionFeedback("fourth", True, (result.ref,)),
            )
            lesson["actions"] = [2, 0, 2]
            endpoint_skill, = await engine.run_processor(self.access, self.space, "endpoints")
            self.assertEqual((await engine.store.record(endpoint_skill.ref)).claims[0].value, [0, 2])
            self.assertEqual(json.loads((await engine.read_evidence(self.access, endpoint_skill.ref)).text)["actions"], [0, 2])
            actions = json.loads(model.complete_json.await_args.args[1])["actions"]
            self.assertEqual([action.get("observations") for action in actions],
                             [["pending"], None, ["ready", "verified"]])
            expected_steps = (tuple(refs[1:3]), tuple(refs[5:8]))
            allowed = frozenset({endpoint_trace.ref, endpoint_skill.ref, *refs[1:3], *refs[5:8]})
            cited = await recorder.read_lesson_steps(engine, self.access, endpoint_skill.ref, allowed_refs=allowed)
            self.assertEqual(tuple(tuple(item.ref for item in step) for step in cited), expected_steps)
            projected = await recorder.read_lesson_steps(
                engine, self.access, endpoint_skill.ref, allowed_refs=allowed, project_calls=True,
            )
            for compact, original in zip(projected, cited, strict=True):
                self.assertEqual(json.loads(compact[0].text), json.loads(original[0].text)["tool_calls"][0])
                self.assertEqual(compact[1:], original[1:])
            self.assertEqual(await recorder.read_lesson_steps(
                engine, self.access, endpoint_skill.ref, allowed_refs=allowed - {refs[7]}, project_calls=True,
            ), ())
            hit = await engine.read_evidence(self.access, skill.ref)
            self.assertEqual(set(hit.sources), {row.ref for row in (*rows, result)})
            self.assertEqual((await engine.store.record(hit.ref)).parents, (trace.ref,))
            withdrawn = replace(rows[-1], ref=replace(rows[-1].ref, source_version="2"),
                                text=None, withdrawn=True)
            await engine.observe(self.access, self.space, [withdrawn])
            self.assertIsNone(await engine.read_evidence(self.access, skill.ref))
            self.assertEqual(await recorder.read_lesson_steps(engine, self.access, endpoint_skill.ref), ())

    async def test_lesson_preceding_observations_require_confirmed_nonoverlapping_calls(self):
        import json
        from unittest.mock import AsyncMock

        from best_memory import Claim, builtin_registry
        from best_memory.plugins.experience.actions import (
            ACTION_PRECEDING_OBSERVATIONS, ActionObservationExpander, ActionObservationExpansionConfig,
            ActionTraceRecorder,
        )
        from best_memory.plugins.experience.feedback import ExecutionFeedback
        from best_memory.ports import Model
        from best_memory.runtime import EmptyConfig

        tool = {"name": "check", "arguments": "{}"}

        def call(*keys):
            return {"role": "assistant", "tool_calls": [{"id": key, "function": tool} for key in keys]}

        def observation(key, content, *, confirmed=True):
            return {"role": "tool", "tool_call_id": key, "content": content,
                    **({"executed_call": tool} if confirmed else {})}

        messages = [
            {"role": "user", "content": "Check export"},
            call("slow"), call("overlap"), observation("slow", "slow"), observation("overlap", "queued"),
            call("pair-a", "pair-b"), observation("pair-a", "a"), observation("pair-b", "b"),
            call("prior"), observation("prior", "pending"), observation("prior", "ordinary", confirmed=False),
            call("finish"), observation("finish", "ready"),
            call("confirm"), observation("confirm", "verified"),
            call("batch-answered", "batch-unanswered"), observation("batch-answered", "one reply"),
            call("next"), observation("next", "next reply"),
        ]
        rows = [self.source(str(i), json.dumps(message)) for i, message in enumerate(messages)]
        outcome = self.source("outcome", "Completed")
        model = AsyncMock(spec=Model)
        model.complete_json.return_value = {"lesson": {
            "condition": "Export is pending", "procedure": "Check export", "check": "Verify completion", "actions": [5, 6],
        }}
        registry = builtin_registry()
        registry.add("test.model", "model", EmptyConfig, lambda _: model)
        config = {"bindings": {
            "model": {"plugin_id": "test.model"},
            "transition": {"plugin_id": "action.observed_lesson.processor", "dependencies": {"model": "model"},
                           "options": {"max_chars": 100, "preceding_observations": True}},
            "references": {"plugin_id": "action.observed_lesson.processor", "dependencies": {"model": "model"},
                           "options": {"max_chars": 100, "preceding_observations": True,
                                       "preceding_references": True}},
        }, "processors": ["transition", "references"]}
        async with BestMemory(config, registry, environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [*rows, outcome])
            recorder = ActionTraceRecorder()
            await recorder.record(
                engine, self.access, [row.ref for row in rows], feedback=ExecutionFeedback("export", True, (outcome.ref,)),
                execution_receipts=tuple(row.ref for row, message in zip(rows, messages, strict=True)
                                         if "executed_call" in message),
            )
            saved, = await engine.run_processor(self.access, self.space, "transition")
            inputs = json.loads(model.complete_json.await_args.args[1])["actions"]
            self.assertEqual([step.get("preceding_observations") for step in inputs],
                             [None, None, None, None, None, ["pending"], ["ready"], None, None])
            self.assertEqual(inputs[4]["observations"], ["pending"])
            self.assertEqual(inputs[5]["observations"], ["ready"])
            self.assertIn(Claim(ACTION_PRECEDING_OBSERVATIONS, [5, 6]), (await engine.store.record(saved.ref)).claims)

            referenced, = await engine.run_processor(self.access, self.space, "references")
            linked = json.loads(model.complete_json.await_args.args[1])["actions"]
            self.assertEqual([step.get("observations") for step in inputs], [step.get("observations") for step in linked])
            self.assertFalse(any("preceding_observations" in step for step in linked))
            self.assertEqual([step.get("preceding_observations_from_step") for step in linked],
                             [None, None, None, None, None, None, 5, None, None])
            claims = (await engine.store.record(referenced.ref)).claims
            self.assertIn(Claim(ACTION_PRECEDING_OBSERVATIONS, [6]), claims)

            required = ((8, 9), (11, 12), (13, 14))
            steps = await recorder.read_lesson_steps(engine, self.access, saved.ref, project_calls=True)
            self.assertEqual(tuple(tuple(item.ref for item in group) for group in steps),
                             tuple(tuple(rows[i].ref for i in group) for group in required))
            parent, = (await engine.store.record(saved.ref)).parents
            allowed = frozenset({saved.ref, parent, *(rows[i].ref for group in required for i in group)})
            self.assertEqual(await recorder.read_lesson_steps(
                engine, self.access, saved.ref, allowed_refs=allowed, project_calls=True,
            ), steps)
            self.assertEqual(await recorder.read_lesson_steps(
                engine, self.access, saved.ref, allowed_refs=allowed - {rows[9].ref},
            ), ())
            hit = await engine.read_evidence(self.access, saved.ref)
            expander = ActionObservationExpander(
                ActionObservationExpansionConfig(max_observations=3, layers=("skill",)), engine.store,
            )
            expanded = await expander.expand(self.access, "export", [hit], allowed_refs=allowed)
            self.assertEqual(tuple(item.ref for item in expanded), (rows[12].ref, rows[14].ref, rows[9].ref))

            withdrawn = replace(rows[9], ref=replace(rows[9].ref, source_version="2"), text=None, withdrawn=True)
            await engine.observe(self.access, self.space, [withdrawn])
            self.assertIsNone(await engine.read_evidence(self.access, saved.ref))
            self.assertIsNone(await engine.read_evidence(self.access, referenced.ref))

    async def test_verified_action_lesson_rejects_a_quote_outside_its_cited_observations(self):
        import json
        from unittest.mock import AsyncMock

        from best_memory import MemoryRecord, Revision, builtin_registry
        from best_memory.plugins.experience.actions import ActionTraceRecorder
        from best_memory.plugins.experience.feedback import ExecutionFeedback
        from best_memory.ports import Model
        from best_memory.recall_session import RecallSession
        from best_memory.runtime import EmptyConfig

        messages = [{"role": "user", "content": "Check export"}]
        for key, response in (("ready", "Export is ready"), ("saved", "Archive is saved"),
                              ("large", "Tool response outside the budget " * 10)):
            call = {"name": "check", "arguments": "{}"}
            proposal = {"name": "save", "arguments": "{}"} if key == "saved" else call
            messages.extend([
                {"role": "assistant", "tool_calls": [{"id": key, "function": proposal}]},
                {"role": "tool", "tool_call_id": key, "content": response, "executed_call": call},
            ])
        messages.insert(3, {"role": "tool", "tool_call_id": "ready", "content": "Archive is saved"})
        rows = [self.source(str(i), json.dumps(message)) for i, message in enumerate(messages)]
        receipts = tuple(row.ref for row, message in zip(rows, messages, strict=True) if "executed_call" in message)
        outcome = self.source("outcome", "Completed")
        lesson = {"lesson": {"condition": "Check an export", "procedure": "Run the export check",
                             "check": "Look for readiness", "actions": [0]}}
        caution = {"lesson": {"condition": "Always check", "limitation": "An unreliable generalization",
                              "check": "Check again", "actions": [0]}}
        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = [
            lesson, {"supported": True, "quote": "Archive is saved"},
            lesson, {"supported": True, "quote": "Export is ready"},
            caution, {"supported": False, "quote": "", "observation": {"index": 1, "quote": "Archive is saved"}},
            caution, {"supported": False, "quote": "", "observation": {"index": 0, "quote": "Export is ready"}},
            caution, {"supported": False, "quote": ""},
        ]
        registry = builtin_registry()
        registry.add("test.model", "model", EmptyConfig, lambda _: model)
        config = {"bindings": {"model": {"plugin_id": "test.model"}, "lessons": {
            "plugin_id": "action.observed_lesson.processor", "dependencies": {"model": "model"},
            "options": {"max_chars": 100, "verify_lesson": True, "retain_observed_caution": True,
                        "verify_timeline": True},
        }}, "processors": ["lessons"]}
        async with BestMemory(config, registry, environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [*rows, outcome])
            recorder = ActionTraceRecorder()
            for index, expected in enumerate((False, True)):
                trace = await recorder.record(
                    engine, self.access, [row.ref for row in rows],
                    feedback=ExecutionFeedback(str(index), True, (outcome.ref,)),
                    execution_receipts=receipts,
                )
                revisions = await engine.run_processor(self.access, self.space, "lessons")
                self.assertEqual(bool(revisions), expected)
                check = json.loads(model.complete_json.await_args.args[1])
                self.assertEqual(check["request"], "Check export")
                self.assertEqual(check["action_count"], 3)
                self.assertEqual(check["lesson"]["actions"], [0])
                self.assertEqual([(step["index"], step["observations"]) for step in check["actions"]],
                                 [(0, ["Export is ready"]), (1, ["Archive is saved"])])
                self.assertEqual(check["actions"][1]["name"], "check")
                self.assertEqual(check["actions"][1]["proposed"], {"name": "save", "arguments": "{}"})
                original = json.loads(model.complete_json.await_args_list[-2].args[1])
                self.assertNotIn("proposed", original["actions"][1])
            saved, = revisions
            self.assertEqual((await engine.store.record(saved.ref)).parents, (trace.ref,))
            for index, expected in enumerate((False, True), 2):
                trace = await recorder.record(
                    engine, self.access, [row.ref for row in rows],
                    feedback=ExecutionFeedback(str(index), False, (outcome.ref,), environment_id="export:before-save"),
                    execution_receipts=receipts,
                )
                revisions = await engine.run_processor(self.access, self.space, "lessons")
                self.assertEqual(bool(revisions), expected)
            narrowed, = revisions
            record = await engine.store.record(narrowed.ref)
            self.assertEqual((record.layer, record.parents), ("caution", (trace.ref,)))
            saved_body = json.loads(record.content)
            self.assertEqual(saved_body["actions"], [0])
            self.assertIn("Export is ready", saved_body["limitation"])
            self.assertNotIn(caution["lesson"]["limitation"], record.content)
            await recorder.record(
                engine, self.access, [row.ref for row in rows],
                feedback=ExecutionFeedback("no-environment", False, (outcome.ref,)),
                execution_receipts=receipts,
            )
            self.assertFalse(await engine.run_processor(self.access, self.space, "lessons"))

            summary = MemoryRef(self.space, "scoped-export-summary", 1)
            await engine.publish(self.access, Revision(MemoryRecord(
                summary, "summary", "Export", "u", "u", None, "Export is ready", parents=(narrowed.ref,),
            ), 0, "scoped-export-summary"))
            allowed = frozenset({saved.ref, narrowed.ref, summary})
            await engine.sync_index(self.access, self.space)
            for context, expected_refs in (
                (None, {saved.ref}),
                ({"execution_environment": "export:after-save"}, {saved.ref}),
                ({"execution_environment": "export:before-save"}, allowed),
            ):
                recalled = await engine.recall(self.access, "export", 3000, allowed_refs=allowed, attributes=context)
                self.assertEqual({item.ref for item in recalled}, expected_refs)
                session = RecallSession(engine, self.access, "export", 3000, 3, allowed,
                                        datetime.now(UTC), False, attributes=context)
                ordered = await session.prepare_ordered((narrowed.ref, summary))
                self.assertEqual(tuple(item.ref for item in ordered),
                                 (narrowed.ref, summary) if summary in expected_refs else ())
            self.assertIsNotNone(await engine.read_evidence(self.access, narrowed.ref))

    async def test_partial_execution_receipts_limit_new_lesson_citations(self):
        import json
        from unittest.mock import AsyncMock

        from best_memory import builtin_registry
        from best_memory.plugins.experience.actions import ActionTraceRecorder
        from best_memory.plugins.experience.feedback import ExecutionFeedback
        from best_memory.ports import Model
        from best_memory.runtime import EmptyConfig

        call = {"name": "check", "arguments": "{}"}
        messages = [{"role": "user", "content": "Export"}]
        for key in ("confirmed", "proposal"):
            messages.append({"role": "assistant", "tool_calls": [{"id": key, "function": call}]})
            messages.append({"role": "tool", "tool_call_id": key, "content": "Done", "executed_call": call})
        rows = [self.source(str(i), json.dumps(row)) for i, row in enumerate(messages)]
        refs = tuple(row.ref for row in rows)
        outcome = self.source("outcome", "Export completed")
        model = AsyncMock(spec=Model)
        lesson = {"condition": "Exporting", "procedure": "Check", "check": "Done", "actions": [1]}
        model.complete_json.return_value = {"lesson": lesson}
        registry = builtin_registry()
        registry.add("test.model", "model", EmptyConfig, lambda _: model)
        config = {"bindings": {
            "model": {"plugin_id": "test.model"},
            "observed": {"plugin_id": "action.observed_lesson.processor",
                         "options": {"max_chars": 4}, "dependencies": {"model": "model"}},
            "basic": {"plugin_id": "curate.processor", "dependencies": {"curator": "lesson"}},
            "lesson": {"plugin_id": "action.lesson", "dependencies": {"model": "model"}},
        }, "processors": ["observed", "basic"]}

        async with BestMemory(config, registry, environ={}) as app:
            engine = app.engine
            recorder = ActionTraceRecorder()
            await engine.observe(self.access, self.space, [*rows, outcome])
            trace = await recorder.record(
                engine, self.access, refs, feedback=ExecutionFeedback("first", True, (outcome.ref,)),
                execution_receipts=(rows[2].ref,),
            )
            self.assertFalse(await engine.run_processor(self.access, self.space, "basic"))
            self.assertFalse(await engine.run_processor(self.access, self.space, "observed"))
            action_inputs = json.loads(model.complete_json.await_args.args[1])["actions"]
            self.assertEqual([action.get("observations") for action in action_inputs], [["Done"], None])
            self.assertEqual([action["execution_confirmed"] for action in action_inputs], [True, False])

            lesson["actions"] = [0]
            next_trace = await recorder.record(
                engine, self.access, refs, feedback=ExecutionFeedback("second", True, (outcome.ref,)),
                execution_receipts=(rows[2].ref,),
            )
            saved, = await engine.run_processor(self.access, self.space, "observed")
            self.assertEqual((await engine.store.record(saved.ref)).parents, (next_trace.ref,))
            steps = await recorder.read_lesson_steps(engine, self.access, saved.ref)
            self.assertEqual(tuple(tuple(item.ref for item in group) for group in steps), ((refs[1], refs[2]),))
            self.assertIsNotNone(await engine.read_evidence(self.access, trace.ref))

    async def test_execution_examples_require_success_and_expire_with_its_receipt(self):
        import json
        from tempfile import TemporaryDirectory
        from unittest.mock import AsyncMock
        from best_memory.plugins.experience.actions import ActionExampleCurator, ActionTraceRecorder
        from best_memory.plugins.experience.completion import ExecutionMemory
        from best_memory.plugins.experience.feedback import ExecutionFeedback
        from best_memory.plugins.retrieval.retrievers import LexicalRetriever
        from best_memory.ports import EmbeddingModel, Model

        request = "Dashboard activity is shown below. Export the report."
        history = [self.source(str(i), json.dumps(row)) for i, row in enumerate([
            {"role": "user", "content": request},
            {"role": "assistant", "tool_calls": [
                {"id": "unconfirmed", "function": {"name": "queue", "arguments": "{}"}},
                {"id": "observed", "function": {"name": "export", "arguments": "{}"}},
                {"id": "cleanup", "function": {"name": "cleanup", "arguments": "{}"}},
            ]},
            {"role": "tool", "tool_call_id": "observed", "content": "Completed",
             "executed_call": {"name": "export", "arguments": '{"format":"csv"}'}},
            {"role": "tool", "tool_call_id": "cleanup", "content": "Completed",
             "executed_call": {"name": "ignored", "arguments": "{}"}},
            {"role": "tool", "tool_call_id": "observed", "content": "Unconfirmed preview"},
        ])]
        rejected, accepted = (self.source("failure", "Job was unsuccessful"),
                              self.source("success", "Job finished successfully"))
        model = AsyncMock(spec=Model)
        root = self.enterContext(TemporaryDirectory())
        async with BestMemory.advanced(
            AsyncMock(spec=EmbeddingModel), model, execution_examples=1, storage_root=root,
        ) as app:
            engine = app.engine
            completion = app.runtime.unique("execution_memory", ExecutionMemory)
            search = app.runtime.get("example_search", LexicalRetriever)
            await engine.observe(self.access, self.space, [*history, rejected, accepted])
            refs = [row.ref for row in history]
            await completion.complete(engine, self.access, refs, ExecutionFeedback("job-1", False, (rejected.ref,)))
            self.assertFalse(await search.search(self.access, "export", 5))
            feedback = ExecutionFeedback("job-2", True, (accepted.ref,))
            with self.assertRaises(ValueError):
                await completion.complete(engine, self.access, refs, feedback, task_intent="Upload the report.")
            intent = "Export the report."
            with self.assertRaisesRegex(ValueError, "must be a tool response"):
                await completion.complete(engine, self.access, refs, feedback, task_intent=intent,
                                          execution_receipts=(refs[1],))
            parent = await completion.complete(engine, self.access, refs, feedback, task_intent=intent,
                                               execution_receipts=(refs[2],))
            self.assertEqual(await completion.complete(engine, self.access, refs, feedback, task_intent=intent,
                                                       execution_receipts=(refs[2],)), parent)
            with self.assertRaises(ValueError):
                await completion.complete(engine, self.access, refs, feedback, task_intent="the report")
            with self.assertRaisesRegex(ValueError, "Conflicting execution metadata"):
                await completion.complete(engine, self.access, refs, feedback, task_intent=intent,
                                          execution_receipts=(refs[2], refs[3]))
            example, = await search.search(self.access, "export", 5)
            self.assertFalse(await search.search(self.access, "dashboard", 5))
            evidence = await engine.read_evidence(self.access, example.ref)
            self.assertEqual(evidence.title, intent)
            self.assertEqual(json.loads(evidence.text), {
                "request": request, "task_succeeded": True,
                "actions": [
                    {"arguments": '{"format":"csv"}', "name": "export", "execution_confirmed": True},
                    {"arguments": "{}", "name": "cleanup", "execution_confirmed": False},
                ],
            })
            trace = await engine.read_evidence(self.access, parent.ref)
            self.assertEqual(json.loads(trace.text)["observed_actions"][0]["proposed"],
                             {"arguments": "{}", "name": "export"})
            stored = await engine.store.record(example.ref)
            self.assertEqual(stored.parents, (parent.ref,))
            self.assertIsNone(stored.content)
            event, = await engine.store.changes(self.space, parent.seq - 1, 1)
            current_trace = await engine.read_record_for_derivation(self.access, parent.ref)
            curator = app.runtime.get("action_examples", ActionExampleCurator)
            self.assertEqual(await curator.curate(self.access.narrow((self.space,)), current_trace, event), ())
            recorder = ActionTraceRecorder()
            allowed = frozenset({example.ref, parent.ref, *refs[1:]})
            steps = await recorder.read_example_steps(engine, self.access, example.ref, (0,),
                                                      allowed_refs=allowed, project_calls=True)
            self.assertEqual(tuple(tuple(item.ref for item in group) for group in steps), ((refs[1], refs[2], refs[4]),))
            confirmed = await recorder.read_example_steps(
                engine, self.access, example.ref, (0,), allowed_refs=allowed - {refs[4]},
                project_calls=True, require_execution_receipts=True,
            )
            self.assertEqual(confirmed, (steps[0][:2],))
            self.assertEqual(await recorder.read_step(
                engine, self.access, parent.ref, 0, require_execution_receipts=True, project_calls=True,
            ), confirmed[0])
            self.assertEqual(await recorder.read_example_steps(
                engine, self.access, example.ref, require_execution_receipts=True,
            ), ())
            self.assertEqual(await recorder.read_step(
                engine, self.access, parent.ref, 1, require_execution_receipts=True,
            ), ())
            self.assertEqual(json.loads(steps[0][0].text)["id"], "observed")
            self.assertEqual(json.loads(steps[0][0].text)["function"]["arguments"], "{}")
            self.assertEqual(await recorder.read_example_steps(engine, self.access, example.ref, ()), ())
            self.assertEqual(await recorder.read_example_steps(
                engine, self.access, example.ref, allowed_refs=allowed - {refs[2]},
            ), ())
            await engine.observe(self.access, self.space, [
                replace(accepted, ref=replace(accepted.ref, source_version="2"), text=None, withdrawn=True),
            ])
            self.assertIsNone(await engine.read_evidence(self.access, example.ref))
            self.assertEqual(await recorder.read_example_steps(engine, self.access, example.ref), ())
            model.complete_json.assert_not_awaited()

    async def test_compact_success_example_replaces_only_its_selected_source_versions(self):
        import json

        from best_memory import Candidate, RecallTrace
        from best_memory.plugins.experience.completion import ExecutionMemory
        from best_memory.plugins.experience.feedback import ExecutionFeedback
        from best_memory.plugins.retrieval.composition import EvidenceComposer
        from best_memory.plugins.retrieval.retrievers import LexicalRetriever
        from best_memory.ports import Retriever

        class FixedRetriever(Retriever):
            async def search(self, access, query, limit):
                return [Candidate(ref, 1, "fixture") for ref in offered]

        config = {"processors": ["examples"], "bindings": {
            "actions": {"plugin_id": "action.trace"},
            "extract": {"plugin_id": "action.example.curate", "dependencies": {"store": "store"},
                        "options": {"outcome_claim": "execution.succeeded", "from_trace": True,
                                    "compact_request": True}},
            "examples": {"plugin_id": "curate.processor", "dependencies": {"curator": "extract"}},
            "execution": {"plugin_id": "action.complete", "options": {"processors": ["examples"]},
                          "dependencies": {"recorder": "actions"}},
            "base_composer": {"plugin_id": "budget.compose", "options": {"layer_limits": {"example": 0}}},
            "replacement": {"plugin_id": "action.example.replace_sources",
                            "dependencies": {"delegate": "base_composer"}},
            "preserve": {"plugin_id": "action.example.keep_sources",
                         "dependencies": {"delegate": "base_composer"}},
            "replace_trace": {"plugin_id": "action.example.replace_trace",
                              "dependencies": {"delegate": "base_composer", "store": "store"}},
            "recall": {"dependencies": {"composer": "replacement"}},
        }}
        goal = "Export the report."
        request = "The workspace includes an export dashboard. " + goal
        history = [self.source(str(i), json.dumps(row)) for i, row in enumerate([
            {"role": "user", "content": request},
            {"role": "assistant", "tool_calls": [{"id": "call", "function": {"name": "export", "arguments": "{}"}}]},
            {"role": "tool", "tool_call_id": "call", "content": "Completed. " * 30},
        ])]
        unrelated = self.source("unrelated", "The report period ends Friday.")
        outcome = self.source("outcome", "Export confirmed by the host")
        async with BestMemory(config, environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [*history, unrelated, outcome])
            execution = app.runtime.unique("execution_memory", ExecutionMemory)
            refs = [row.ref for row in history]
            completed = await execution.complete(
                engine, self.access, refs, ExecutionFeedback("report", True, (outcome.ref,)), task_intent=goal,
            )
            original = await engine.read_evidence(self.access, completed.ref)
            self.assertEqual(json.loads(original.text)["request"], request)
            search = LexicalRetriever(engine.store, layers=("example",), include_sources=False, memory_title_only=True)
            example, = await search.search(self.access, "export", 5)
            self.assertEqual((await engine.store.record(example.ref)).parents, (completed.ref,))
            offered = (refs[2], unrelated.ref, refs[0], example.ref)
            engine.recall_strategy.retrievers = (FixedRetriever(),)
            trace = RecallTrace(composition=True)
            hits = await engine.recall(self.access, "Export", budget=2500, trace=trace)
            self.assertEqual([item.ref for item in hits], [example.ref, unrelated.ref])
            self.assertEqual(json.loads(hits[0].text), {
                "request": goal, "task_succeeded": True, "actions": [{"name": "export", "arguments": "{}"}],
            })
            self.assertEqual(set(hits[0].sources), {*refs, outcome.ref})
            self.assertEqual(sum(row.reason == "example_replaced_source" for row in trace.composition), 2)
            raw = offered[:-1]
            priced = await engine.recall(self.access, "Export", budget=2500,
                                         overhead=lambda item, idx: 1000 if item.ref == example.ref and idx == 0 else 0)
            self.assertEqual([item.ref for item in priced], list(raw))
            limited = await engine.recall(self.access, "Export", budget=2500, allowed_refs=frozenset(raw))
            self.assertEqual([item.ref for item in limited], list(raw))

            # 同源操作示例不复述工具观察。仅在额外预算可容纳时随原文一起交付。
            engine.recall_strategy.composer = app.runtime.get("preserve", EvidenceComposer)
            preserved = await engine.recall(self.access, "Export", budget=2500, limit=4)
            self.assertEqual([item.ref for item in preserved], [example.ref, *raw])
            limit_trace = RecallTrace(composition=True)
            limit_reached = await engine.recall(self.access, "Export", budget=2500, limit=3, trace=limit_trace)
            self.assertEqual([item.ref for item in limit_reached], list(raw))
            limits = [row for row in limit_trace.composition if row.input_rank == 4 and row.reason == "item_limit"]
            self.assertEqual(len({row.attempt for row in limits}), 2)
            self.assertTrue(all(row.delivered is False for row in limits))
            cap = sum(len(item.text) for item in preserved if item.ref != example.ref)
            budget_trace = RecallTrace(composition=True)
            budget_reached = await engine.recall(self.access, "Export", budget=cap, trace=budget_trace)
            self.assertEqual([item.ref for item in budget_reached], list(raw))
            over_budget, = (row for row in budget_trace.composition
                            if row.input_rank == 4 and row.reason == "character_budget")
            self.assertEqual((over_budget.remaining, over_budget.cost, over_budget.delivered),
                             (0, len(preserved[0].text), False))
            offered = (unrelated.ref, example.ref)
            unrelated_trace = RecallTrace(composition=True)
            only_unrelated = await engine.recall(self.access, "Export", budget=2500, trace=unrelated_trace)
            self.assertEqual([item.ref for item in only_unrelated], [unrelated.ref])
            missing_source, = (row for row in unrelated_trace.composition if row.reason == "example_source_unavailable")
            self.assertEqual((missing_source.input_rank, missing_source.delivered), (2, False))
            # 只替换已入选的精确父轨迹，独立的原始证据始终保留。
            engine.recall_strategy.composer = app.runtime.get("replace_trace", EvidenceComposer)
            offered = (refs[2], completed.ref, unrelated.ref, example.ref)
            trace_swap = RecallTrace(composition=True)
            result = await engine.recall(self.access, "Export", budget=2500, trace=trace_swap)
            self.assertEqual([item.ref for item in result], [refs[2], example.ref, unrelated.ref])
            self.assertEqual(sum(row.reason == "example_replaced_trace" for row in trace_swap.composition), 1)
            expensive = await engine.recall(
                self.access, "Export", budget=2500,
                overhead=lambda item, idx: 1500 if item.ref == example.ref else 0,
            )
            self.assertEqual([item.ref for item in expensive], list(offered[:-1]))
            offered = (*raw, example.ref)
            missing_trace = await engine.recall(self.access, "Export", budget=2500)
            self.assertEqual([item.ref for item in missing_trace], list(raw))
            offered = (refs[2], completed.ref, unrelated.ref, example.ref)
            await engine.observe(self.access, self.space, [
                replace(outcome, ref=replace(outcome.ref, source_version="2"), text=None, withdrawn=True),
            ])
            remaining = await engine.recall(self.access, "Export", budget=2500)
            self.assertEqual([item.ref for item in remaining], [refs[2], unrelated.ref])

    async def test_action_observation_expansion_preserves_the_example_and_uses_authorized_budget(self):
        import json
        from best_memory.plugin_registry import builtin_registry
        from best_memory.plugins.experience.actions import ActionObservationExpander, ActionTraceRecorder
        from best_memory.plugins.experience.feedback import EXECUTION_OUTCOME, ExecutionFeedback
        from best_memory.plugins.retrieval.ranking import CrossEncoderRanker
        from best_memory.ports import PairScorer
        from best_memory.runtime import EmptyConfig

        scored = []

        class Scorer(PairScorer):
            async def score(self, query, texts):
                scored.extend(texts)
                return [float("Completed validate" in text) for text in texts]

        registry = builtin_registry()
        registry.add("host.observation-scorer", "scorer", EmptyConfig, lambda _: Scorer())

        config = {"processors": ["examples"], "bindings": {
            "search": {"plugin_id": "lexical.bm25", "dependencies": {"store": "store"}, "options": {
                "layers": ["example"], "include_sources": False, "memory_title_only": True,
            }},
            "action_examples": {"plugin_id": "action.example.curate", "dependencies": {"store": "store"},
                                "options": {"outcome_claim": EXECUTION_OUTCOME, "from_trace": True}},
            "examples": {"plugin_id": "curate.processor", "dependencies": {"curator": "action_examples"}},
            "observations": {"plugin_id": "action.observations.expand", "dependencies": {"store": "store"}},
            "query_observations": {"plugin_id": "action.observations.expand", "dependencies": {"store": "store"},
                                   "options": {"step_selection": "query_overlap"}},
            "all_observations": {"plugin_id": "action.observations.expand", "dependencies": {"store": "store"},
                                 "options": {"step_selection": "trajectory_order", "max_observations": 6}},
            "scorer": {"plugin_id": "host.observation-scorer"},
            "observation_ranker": {"plugin_id": "cross_encoder.rank", "dependencies": {"scorer": "scorer"}},
            "recall": {"dependencies": {"delivery_expander": "observations"}},
        }}
        history = [self.source("request", json.dumps({"role": "user", "content": "Export the report"}))]
        for step, action in enumerate(("read", "validate", "export")):
            arguments = '{"scope":"schema"}' if action == "validate" else "{}"
            history.extend((
                self.source(f"call-{step}", json.dumps({"role": "assistant", "tool_calls": [{
                    "id": action, "function": {"name": action, "arguments": arguments},
                }]})),
                self.source(f"reply-{step}", json.dumps({
                    "role": "tool", "tool_call_id": action, "content": f"Completed {action}",
                })),
            ))
        receipt = self.source("receipt", "Job finished successfully")
        async with BestMemory(config, registry, environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [*history, receipt])
            trace = await ActionTraceRecorder().record(
                engine, self.access, [row.ref for row in history],
                feedback=ExecutionFeedback("job", True, (receipt.ref,)),
            )
            example, = await engine.run_processor(self.access, self.space, "examples")
            baseline = await engine.recall(self.access, "Export", 1_000, limit=1)
            hits = await engine.recall(self.access, "Export", 1_000)
            self.assertEqual(hits[:1], baseline)
            self.assertEqual([(hit.ref, hit.text) for hit in hits[1:]],
                             [(row.ref, row.text) for row in (history[2], history[6])])
            self.assertEqual(await engine.recall(self.access, "Export", len(baseline[0].text)), baseline)
            allowed = frozenset({example.ref, trace.ref, history[2].ref, history[5].ref, history[6].ref})
            scoped = await engine.recall(self.access, "Export", 1_000, allowed_refs=allowed)
            self.assertEqual([item.ref for item in scoped], [example.ref, history[6].ref])
            scoped = await engine.recall(self.access, "Export", 1_000, allowed_refs=allowed - {trace.ref})
            self.assertEqual([item.ref for item in scoped], [example.ref])
            engine.recall_strategy.delivery_expander = app.runtime.get("query_observations", ActionObservationExpander)
            chosen = await engine.recall(self.access, "Check the report schema", 1_000)
            self.assertEqual([item.ref for item in chosen], [example.ref, history[4].ref])
            denied = frozenset({example.ref, trace.ref, history[4].ref})
            scoped = await engine.recall(self.access, "Check the report schema", 1_000, allowed_refs=denied)
            self.assertEqual([item.ref for item in scoped], [example.ref])
            unmatched = await engine.recall(self.access, "the report", 1_000)
            self.assertEqual([item.ref for item in unmatched], [example.ref])
            engine.recall_strategy.delivery_expander = app.runtime.get("all_observations", ActionObservationExpander)
            engine.recall_strategy.supplement_ranker = app.runtime.get("observation_ranker", CrossEncoderRanker)
            # 只给一条补充观察留名额，排在中间的实际返回也能优先入选。
            scope = frozenset({example.ref, trace.ref, *(row.ref for row in history[:5])})
            ranked = await engine.recall(self.access, "Export", 1_000, limit=2, allowed_refs=scope)
            self.assertEqual([(item.ref, item.text) for item in ranked[1:]], [(history[4].ref, history[4].text)])
            self.assertEqual(ranked[:1], baseline)
            self.assertEqual(len(scored), 2)
            self.assertFalse(any("Completed export" in text for text in scored))
            await engine.observe(self.access, self.space, [
                replace(receipt, ref=replace(receipt.ref, source_version="2"), text=None, withdrawn=True),
            ])
            self.assertEqual(await engine.recall(self.access, "Export", 1_000), ())

    async def test_action_observations_share_one_response_limit_across_selected_successes(self):
        import json

        from best_memory.plugins.experience.actions import (
            ActionObservationExpander, ActionObservationExpansionConfig, ActionTraceRecorder,
        )
        from best_memory.plugins.experience.feedback import EXECUTION_OUTCOME, ExecutionFeedback

        config = {"processors": ["examples"], "bindings": {
            "search": {"plugin_id": "lexical.bm25", "dependencies": {"store": "store"}, "options": {
                "layers": ["example"], "include_sources": False, "memory_title_only": True,
            }},
            "action_examples": {"plugin_id": "action.example.curate", "dependencies": {"store": "store"},
                                "options": {"outcome_claim": EXECUTION_OUTCOME, "from_trace": True}},
            "examples": {"plugin_id": "curate.processor", "dependencies": {"curator": "action_examples"}},
        }}
        async with BestMemory(config, environ={}) as app:
            engine = app.engine
            responses = {}
            for name in ("atlas", "beacon"):
                request = self.source(name, json.dumps({"role": "user", "content": f"Check {name} report"}))
                history = [request]
                for step in range(2):
                    call = f"{name}-{step}"
                    history.extend((
                        self.source(call, json.dumps({"role": "assistant", "tool_calls": [
                            {"id": call, "function": {"name": "check", "arguments": "{}"}},
                        ]})),
                        self.source(f"{call}-out", json.dumps({
                            "role": "tool", "tool_call_id": call, "content": f"Checked {step}",
                        })),
                    ))
                feedback = self.source(f"{name}-outcome", "Report verified")
                await engine.observe(self.access, self.space, [*history, feedback])
                await ActionTraceRecorder().record(engine, self.access, [row.ref for row in history],
                                                  feedback=ExecutionFeedback(name, True, (feedback.ref,)))
                example, = await engine.run_processor(self.access, self.space, "examples")
                responses[example.ref] = (history[2].ref, history[4].ref)

            examples = await engine.recall(self.access, "Check report", 3_000, limit=4)
            first, second = (item.ref for item in examples)
            for max_anchors, expected in ((1, responses[first]), (2, (responses[first][0], responses[second][0]))):
                options = ActionObservationExpansionConfig(step_selection="query_overlap", max_anchors=max_anchors)
                engine.recall_strategy.delivery_expander = ActionObservationExpander(options, engine.store)
                actual = await engine.recall(self.access, "Check report", 3_000, limit=4)
                self.assertEqual(actual[:2], examples)
                self.assertEqual(tuple(item.ref for item in actual[2:]), expected)

    async def test_execution_lessons_only_supplement_cited_steps_with_matching_outcomes(self):
        import json

        from best_memory import Claim, MemoryRecord, Revision
        from best_memory.plugins.experience.actions import ACTION_LESSON_STEPS, ActionTraceRecorder
        from best_memory.plugins.experience.feedback import ExecutionFeedback

        config = {"bindings": {
            "search": {"plugin_id": "lexical.bm25", "dependencies": {"store": "store"}, "options": {
                "layers": ["caution", "skill"], "include_sources": False, "memory_title_only": True,
            }},
            "observations": {"plugin_id": "action.observations.expand", "dependencies": {"store": "store"},
                             "options": {"layers": ["caution", "skill"], "max_anchors": 2,
                                         "require_execution_receipts": True}},
            "recall": {"dependencies": {"delivery_expander": "observations"}},
        }}
        inputs = [self.source("request", json.dumps({"role": "user", "content": "Pack the shipment"}))]
        for name in ("inspect", "pack"):
            inputs.extend((
                self.source(name, json.dumps({"role": "assistant", "tool_calls": [{
                    "id": name, "function": {"name": name, "arguments": "{}"},
                }]})),
                self.source(name + "-output", json.dumps({"role": "tool", "tool_call_id": name,
                    "content": f"{name} returned", "executed_call": {"name": name, "arguments": "{}"}})),
            ))
        proposal = self.source("proposal-output", json.dumps({
            "role": "tool", "tool_call_id": "pack", "content": "Proposed delivery completed",
        }))
        inputs.insert(4, proposal)
        outcome = self.source("outcome", "Shipment remained open")
        async with BestMemory(config, environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [*inputs, outcome])
            recorder = ActionTraceRecorder()
            refs = [source.ref for source in inputs]
            trace = await recorder.record(engine, self.access, refs,
                feedback=ExecutionFeedback("shipment", False, (outcome.ref,)),
                execution_receipts=(inputs[2].ref, inputs[5].ref))
            caution = MemoryRecord(MemoryRef(self.space, "caution", 1), "caution", "Shipment remained open",
                                   "u", "u", None, "The shipment outcome could not be verified.",
                                   parents=(trace.ref,), claims=(Claim(ACTION_LESSON_STEPS, [1]),))
            wrong = replace(caution, ref=MemoryRef(self.space, "wrong", 1), layer="skill",
                            content="Use the inspection procedure when packing.",
                            claims=(Claim(ACTION_LESSON_STEPS, [0]),))
            await engine.publish(self.access, Revision(caution, 0, "caution"))
            await engine.publish(self.access, Revision(wrong, 0, "wrong"))
            selected = await engine.recall(self.access, "shipment", 1_000)
            self.assertEqual({row.ref for row in selected}, {caution.ref, wrong.ref, inputs[5].ref})
            allowed = frozenset({caution.ref, trace.ref, inputs[5].ref})
            scoped = await engine.recall(self.access, "shipment", 1_000, allowed_refs=allowed)
            self.assertEqual([row.ref for row in scoped], [caution.ref])
            scoped = await engine.recall(self.access, "shipment", 1_000, allowed_refs=allowed | {inputs[3].ref})
            self.assertEqual([row.ref for row in scoped], [caution.ref, inputs[5].ref])
            steps = await recorder.read_lesson_steps(
                engine, self.access, caution.ref, require_execution_receipts=True,
            )
            self.assertEqual([[evidence.ref for evidence in group] for group in steps],
                             [[inputs[3].ref, inputs[5].ref]])

            # 独立的整局结果不能确认工具实际执行了哪一步。
            unverified = await recorder.record(engine, self.access, refs,
                feedback=ExecutionFeedback("shipment-unverified", False, (outcome.ref,)))
            unverified_caution = replace(caution, ref=MemoryRef(self.space, "unverified", 1),
                                         parents=(unverified.ref,))
            await engine.publish(self.access, Revision(unverified_caution, 0, "unverified"))
            only_unverified = frozenset({unverified_caution.ref, unverified.ref, *refs})
            with self.subTest(operation="recall"):
                hits = await engine.recall(self.access, "shipment", 1_000, allowed_refs=only_unverified)
                self.assertEqual([row.ref for row in hits], [unverified_caution.ref])
            with self.subTest(operation="direct_read"):
                self.assertEqual(await recorder.read_lesson_steps(
                    engine, self.access, unverified_caution.ref, require_execution_receipts=True,
                ), ())
            await engine.observe(self.access, self.space, [
                replace(outcome, ref=replace(outcome.ref, source_version="2"), text=None, withdrawn=True),
            ])
            self.assertEqual(await engine.recall(self.access, "shipment", 1_000), ())

    async def test_title_retrieval_delivers_only_current_authorized_body(self):
        from best_memory import MemoryRecord, Revision

        config = {"bindings": {
            "search": {"plugin_id": "lexical.bm25", "dependencies": {"store": "store"},
                       "options": {"memory_title_only": True, "include_sources": False}},
        }}
        async with BestMemory(config, environ={}) as app:
            source = self.source("trace", "export request")
            await app.engine.observe(self.access, self.space, [source])
            example = MemoryRecord(MemoryRef(self.space, "format", 1), "example", "Export report",
                                   "u", "u", None, "Use PDF", sources=(source.ref,))
            await app.engine.publish(self.access, Revision(example, 0, "format"))
            self.assertFalse(await app.engine.recall(self.access, "PDF", 100))
            hit, = await app.engine.recall(self.access, "export", 100)
            self.assertEqual((hit.ref, hit.text), (example.ref, "Use PDF"))
            await app.engine.observe(self.access, self.space, [
                replace(source, ref=replace(source.ref, source_version="2"), text=None, withdrawn=True)
            ])
            self.assertFalse(await app.engine.recall(self.access, "export", 100))

    async def test_layer_limit_counts_only_delivered_evidence(self):
        from best_memory import MemoryRecord, Revision

        config = {"bindings": {
            "pack": {"plugin_id": "budget.compose", "options": {"layer_limits": {"example": 1}}},
            "recall": {"dependencies": {"composer": "pack"}},
        }}
        async with BestMemory(config, environ={}) as app:
            source = self.source("trace", "observed")
            await app.engine.observe(self.access, self.space, [source])
            for key, layer, body in [
                ("large", "example", "atlas " * 8), ("fit", "example", "atlas atlas"),
                ("extra", "example", "atlas item"), ("guide", "skill", "atlas export format"),
            ]:
                record = MemoryRecord(MemoryRef(self.space, key, 1), layer, "note", "u", "u", None,
                                      body, sources=(source.ref,))
                await app.engine.publish(self.access, Revision(record, 0, key))
            trace = RecallTrace(composition=True)
            hits = await app.engine.recall(self.access, "atlas", 40, limit=2, trace=trace)
            self.assertEqual([h.ref.memory_id for h in hits], ["fit", "guide"])
            self.assertEqual(sum(row.delivered for row in trace.composition if row.reason == "selected"), len(hits))
            self.assertTrue(any(row.reason == "character_budget" and row.delivered is False
                                for row in trace.composition))
            first, = await app.engine.recall(self.access, "atlas", 100, limit=1)
            self.assertEqual(first.ref.memory_id, "large")

    async def test_balanced_working_memory_preserves_each_layer_order_and_skips_oversize(self):
        from best_memory import Evidence
        from best_memory.plugins.retrieval.composition import BudgetComposer, CompositionConfig
        from best_memory.recall_session import RecallRequest
        from best_memory.models import utcnow

        rows = [Evidence(MemoryRef(self.space, str(i), 1), text, "topic", "u", "u", None, 1.0, layer=layer)
                for i, (layer, text) in enumerate([
                    ("note", "a"), ("note", "b"), ("note", "c"), ("custom", "toolong"), ("custom", "d"),
                ])]
        request = RecallRequest(self.access, "q", 3, 3, None, utcnow(), False, ())
        chosen = await BudgetComposer(CompositionConfig(balance_layers=True)).compose(request, rows)
        self.assertEqual([e.text for e in chosen], ["a", "b", "d"])

    async def test_composition_trace_preserves_selection_and_records_deferred_outcome(self):
        from best_memory import Evidence
        from best_memory.models import utcnow
        from best_memory.plugins.retrieval.composition import BudgetComposer, CompositionConfig
        from best_memory.recall_session import RecallRequest

        source = self.source("private-locator", "a")
        first = Evidence(source.ref, source.text, "topic", "u", "u", None, 1.0, sources=(source.ref,))
        rows = [first, *(
            replace(first, ref=MemoryRef(self.space, key, 1), layer=layer, text=text, sources=origins)
            for key, layer, text, origins in (
                ("related", "skill", "bb", (source.ref,)),
                ("large", "skill", "long text", ()),
                ("blocked", "example", "b", ()),
                ("fit", "skill", "ccc", ()),
                ("skipped", "skill", "b", ()),
            )
        )]
        request = RecallRequest(self.access, "q", 5, 2, None, utcnow(), False, ())
        trace = RecallTrace(composition=True)
        composer = BudgetComposer(CompositionConfig(coverage=True, layer_limits={"example": 0}))
        chosen = await composer.compose(replace(request, composition=lambda decision, _: trace.composition.append(decision)),
                                        rows)
        self.assertEqual(chosen, await composer.compose(request, rows))
        self.assertEqual([d.reason for d in trace.composition], [
            "selected", "source_deferred", "character_budget", "layer_limit", "selected", "item_limit", "item_limit",
        ])
        deferred, outcome = trace.composition[1], trace.composition[-1]
        self.assertEqual((deferred.rank, outcome.rank, outcome.selection_pass), (2, 2, 2))
        self.assertEqual((trace.composition[2].cost, trace.composition[2].remaining), (9, 4))
        self.assertIsNone(outcome.cost)

    async def test_source_delivery_limit_keeps_derived_evidence_with_the_same_source(self):
        from best_memory import Evidence
        from best_memory.plugins.retrieval.composition import BudgetComposer, CompositionConfig
        from best_memory.recall_session import RecallRequest

        source = self.source("origin", "first original")
        other = self.source("other", "second original")
        raw = Evidence(source.ref, source.text, "", "u", "u", None, 1.0, sources=(source.ref,))
        raw_other = replace(raw, ref=other.ref, text=other.text, sources=(other.ref,))
        skill = replace(raw, ref=MemoryRef(self.space, "skill", 1), text="reusable skill", layer="skill")
        candidates = (raw, raw_other, skill)
        request = RecallRequest(self.access, "q", 100, 3, None, datetime.now(UTC), False, ())
        config = CompositionConfig(coverage=True, source_limit=1)
        self.assertEqual(await BudgetComposer(config).compose(request, candidates), (raw, skill))
        self.assertEqual(await BudgetComposer(replace(config, source_limit=0)).compose(request, candidates), (skill,))

    async def test_source_speaker_budget_preserves_other_speakers_and_derived_evidence(self):
        from best_memory import Evidence
        from best_memory.plugins.retrieval.composition import BudgetComposer, CompositionConfig
        from best_memory.recall_session import RecallRequest

        evidence = [
            Evidence(self.source(key, text).ref, text, "", speaker, speaker, None, 1.0)
            for key, text, speaker in (
                ("assistant-1", "first", "assistant"), ("assistant-2", "second", "assistant"), ("user", "third", "user"),
            )
        ]
        first, omitted, user = evidence
        fact = replace(omitted, ref=MemoryRef(self.space, "fact", 1), layer="fact")
        trace = []
        request = RecallRequest(self.access, "q", 20, 4, None, datetime.now(UTC), False, (),
                                composition=lambda decision, ref: trace.append((decision, ref)))
        config = CompositionConfig(source_speaker_budget_percent={"assistant": 50})
        selected = await BudgetComposer(config).compose(request, (*evidence, fact))
        self.assertEqual(selected, (first, user, fact))
        ((skip, ref),) = [entry for entry in trace if entry[0].reason == "source_speaker_budget"]
        self.assertEqual((ref, skip.remaining, skip.cost), (omitted.ref, 5, 6))

    async def test_ranked_excerpt_consumes_budget_at_its_original_position(self):
        from best_memory import Evidence, TextSpan
        from best_memory.models import utcnow
        from best_memory.plugins.retrieval.composition import BudgetComposer
        from best_memory.recall_session import RecallRequest

        rows = tuple(
            Evidence(source.ref, text, "topic", "u", "u", None, 1.0, sources=(source.ref,))
            for key, text in (("first", "atlas"), ("long", "abcde atlas abcde"), ("last", "short"))
            for source in (self.source(key, text),)
        )
        request = RecallRequest(self.access, "atlas", 19, 3, None, utcnow(), False, (),
                                overhead=lambda item, _: 2 if item.spans else 1)
        config = {"bindings": {
            "locator": {"plugin_id": "term.window"},
            "pack": {"plugin_id": "budget.compose", "options": {"fit_min_chars": 8},
                     "dependencies": {"locator": "locator"}},
            "recall": {"dependencies": {"composer": "pack"}},
        }}
        async with BestMemory(config, environ={}) as app:
            composer = app.engine.recall_strategy.composer
            self.assertEqual(await BudgetComposer().compose(request, rows), (rows[0], rows[2]))
            self.assertEqual(await composer.compose(request, rows), (rows[0], rows[2]))
            # 片段的实际格式费用与整条不同，试算通过前不能提交。
            same_overhead = replace(request, overhead=lambda item, index: 1)
            first, excerpt = await composer.compose(same_overhead, rows)
            self.assertEqual(first, rows[0])
            self.assertEqual(excerpt.ref, rows[1].ref)
            self.assertEqual(excerpt.spans, (TextSpan(2, 14),))
            self.assertEqual(excerpt.text, rows[1].text[2:14])
            self.assertEqual(sum(same_overhead.cost(item, i) for i, item in enumerate((first, excerpt))), 19)

            grouped = replace(rows[1], delivery_group=(rows[1].ref, rows[2].ref))
            self.assertEqual(await composer.compose(same_overhead, (rows[0], grouped, rows[2])),
                             (rows[0], rows[2]))

    async def test_evidence_utility_chooses_uncovered_query_detail_with_original_ranks(self):
        from best_memory import Evidence
        from best_memory.models import utcnow
        from best_memory.recall_session import RecallRequest

        config = {"bindings": {
            "utility": {"plugin_id": "evidence_utility.compose", "options": {"lookahead": 4}},
            "recall": {"dependencies": {"composer": "utility"}},
        }}
        rows = [Evidence(MemoryRef(self.space, str(i), 1), text, "topic", "u", "u", None, 1.0)
                for i, text in enumerate(("atlas", "atlas", "coast"))]
        trace = RecallTrace(composition=True)
        request = RecallRequest(self.access, "atlas coast", 10, 2, None, utcnow(), False, (),
                                composition=lambda decision, _: trace.composition.append(decision))
        async with BestMemory(config, environ={}) as app:
            selected = await app.engine.recall_strategy.composer.compose(request, rows)
        self.assertEqual(selected, (rows[0], rows[2]))
        self.assertEqual([(d.rank, d.reason) for d in trace.composition],
                         [(1, "selected"), (3, "selected"), (2, "item_limit")])

    async def test_evidence_utility_can_prioritize_a_rare_query_term_within_budget(self):
        from best_memory import Evidence
        from best_memory.plugins.retrieval.evidence_utility import EvidenceUtilityComposer, EvidenceUtilityConfig
        from best_memory.recall_session import RecallRequest

        rows = tuple(Evidence(MemoryRef(self.space, str(i), 1), text, "topic", "u", "u", None, 1.0)
                     for i, text in enumerate(("atlas", "coast", "atlas north", "atlas east")))
        request = RecallRequest(self.access, "atlas coast", 5, 1, None, datetime.now(UTC), False, ())
        config = EvidenceUtilityConfig(lookahead=8, novelty_weight=1.0)
        ordinary = EvidenceUtilityComposer(config)
        weighted = EvidenceUtilityComposer(replace(config, query_specificity=True))
        self.assertEqual(await ordinary.compose(request, rows), (rows[0],))
        self.assertEqual(await weighted.compose(request, rows), (rows[1],))

    async def test_evidence_utility_treats_terms_cut_from_a_source_as_uncovered(self):
        from best_memory import Evidence, TextSpan
        from best_memory.recall_session import RecallRequest

        config = {"bindings": {
            "utility": {"plugin_id": "evidence_utility.compose",
                        "options": {"fit_min_chars": 30, "novelty_weight": 1.0}},
            "recall": {"dependencies": {"composer": "utility"}},
        }}
        rows = tuple(Evidence(self.source(str(i), text).ref, text, "", "u", "u", None, 1.0)
                     for i, text in enumerate(("atlas " + "detail " * 8 + "coast", "other", "coast")))
        # 全文需要额外的来源格式开销，窗口格式更短，因此一次截取后仍能交付第二条。
        request = RecallRequest(self.access, "atlas coast", 80, 2, None, datetime.now(UTC), False, (),
                                overhead=lambda item, _: 40 if not item.spans and len(item.text) > 40 else 0)
        async with BestMemory(config, environ={}) as app:
            first, second = await app.engine.recall_strategy.composer.compose(request, rows)
        self.assertEqual(first.ref, rows[0].ref)
        self.assertEqual(first.spans, (TextSpan(0, 40),))
        self.assertEqual(second, rows[2])

    async def test_lineage_order_only_moves_complete_unique_evidence_within_budget(self):
        from best_memory import Evidence
        from best_memory.recall_session import RecallRequest

        source = self.source("basis", "original")
        evidence = Evidence(source.ref, source.text, "Source", "u", "u", None, 1.0)
        derived = replace(evidence, ref=MemoryRef(self.space, "derived", 1), text="claim",
                          sources=(source.ref,), layer="fact")
        other = replace(evidence, ref=self.source("other", "note").ref, text="note")
        config = {"bindings": {
            "budget": {"plugin_id": "budget.compose"},
            "group": {"plugin_id": "lineage_order.compose", "dependencies": {"delegate": "budget"}},
            "recall": {"dependencies": {"composer": "group"}},
        }}
        request = RecallRequest(self.access, "", 50, 5, None, datetime.now(UTC), False, ())
        async with BestMemory(config, environ={}) as app:
            composer = app.engine.recall_strategy.composer
            base = (derived, other, evidence)
            self.assertEqual(await composer.compose(request, base), (derived, evidence, other))
            shared = (*base, replace(derived, ref=MemoryRef(self.space, "second", 1)))
            self.assertEqual(await composer.compose(request, shared), shared)
            revised = (derived, other, replace(evidence, ref=replace(source.ref, source_version="2")))
            self.assertEqual(await composer.compose(request, revised), revised)
            # 原组装能交付三条，移动到第二位的出处却超出宿主的实际位置费用。
            metered = replace(request, overhead=lambda row, i: 50 if row.ref == source.ref and i == 1 else 0)
            self.assertEqual(await composer.compose(metered, base), base)

    async def test_interval_coverage_keeps_unseen_source_text_and_defers_duplicate_quotes(self):
        from best_memory import Evidence
        from best_memory.models import SourceSelector, TextSpan, utcnow
        from best_memory.plugins.retrieval.composition import BudgetComposer, CompositionConfig
        from best_memory.recall_session import RecallRequest

        origin = self.source("setting", "I drink tea indoors. When cycling, I choose water.")
        separate = self.source("cup", "My cup is blue.")
        whole, other = [Evidence(row.ref, row.text, "Setting", "u", "u", None, 1.0, sources=(row.ref,))
                        for row in (origin, separate)]
        quote = replace(whole, ref=MemoryRef(self.space, "quote", 1),
                        text='u · preference = "I drink tea indoors."', layer="fact")
        request = RecallRequest(self.access, "drink", 1000, 2, None, utcnow(), False, ())
        coverage = BudgetComposer(CompositionConfig(coverage=True))
        interval = BudgetComposer(CompositionConfig(coverage=True, coverage_by_interval=True))
        self.assertEqual(await coverage.compose(request, (quote, whole, other)), (quote, other))
        self.assertEqual(await interval.compose(request, (quote, whole, other)), (quote, whole))
        self.assertEqual(await interval.compose(request, (whole, quote, other)), (whole, other))
        for config in (coverage.config, interval.config):
            exempt = BudgetComposer(replace(config, coverage_exempt_layers=("fact",)))
            self.assertEqual(await exempt.compose(request, (whole, quote, other)), (whole, quote))
            self.assertEqual(await exempt.compose(request, (quote, whole, other)), (quote, whole))

        first_text, second_text = "I drink tea indoors.", "When cycling, I choose water."
        first = replace(whole, text=first_text, spans=(TextSpan(0, len(first_text)),))
        start = len(first_text) + 1
        second = replace(whole, text=second_text, spans=(TextSpan(start, start + len(second_text)),))
        request = replace(request, limit=3)
        ranked = quote, first, second, other, whole
        self.assertEqual(await interval.compose(request, ranked), (quote, second, other))
        separated = BudgetComposer(replace(interval.config, count_derived_as_original_coverage=False))
        self.assertEqual(await separated.compose(request, ranked), (quote, first, second))

        passage = replace(quote, text=f"Historical request: {first_text}", layer="episode",
                          source_selectors=(SourceSelector(origin.ref, {"start_char": 0,
                                                                        "end_char": len(first_text)}),))
        ranked = passage, first, second, other, whole
        self.assertEqual(await interval.compose(request, ranked), (passage, second, other))
        paraphrase = replace(passage, text="A past preference for tea in indoor settings.")
        self.assertEqual(await interval.compose(request, (paraphrase, first, second, other, whole)),
                         (paraphrase, first, second))

    async def test_source_coverage_can_keep_originals_after_related_summaries(self):
        from best_memory import Evidence
        from best_memory.plugins.retrieval.composition import BudgetComposer, CompositionConfig
        from best_memory.recall_session import RecallRequest

        sources = [self.source("first", "Atlas deployment was moved to Friday."),
                   self.source("second", "Friday's cafeteria hours changed.")]
        original, other = [
            Evidence(row.ref, row.text, "Note", "u", "u", None, 1.0, sources=(row.ref,)) for row in sources
        ]
        summary = replace(original, ref=MemoryRef(self.space, "summary", 1),
                          text="Atlas deployment timing was discussed.", layer="episode")
        alternate = replace(summary, ref=MemoryRef(self.space, "alternate", 1), text="Update on Atlas timing.")
        ranked = summary, alternate, original, other
        request = RecallRequest(self.access, "Atlas timing", 1_000, 2, None, datetime.now(UTC), False, ())
        config = CompositionConfig(coverage=True)
        self.assertEqual(await BudgetComposer(config).compose(request, ranked), (summary, other))
        separated = BudgetComposer(replace(config, count_derived_as_original_coverage=False))
        self.assertEqual(await separated.compose(request, ranked), (summary, original))
        self.assertEqual(await separated.compose(request, (original, summary, other)), (original, other))

    async def test_timeline_rechecks_position_cost_before_replacing_a_better_hit(self):
        config = {"bindings": {
            "pack": {"plugin_id": "budget.compose", "options": {"timeline": True}},
            "recall": {"dependencies": {"composer": "pack"}},
        }}
        async with BestMemory(config, environ={}) as runtime:
            recent, early, later = [
                replace(self.source(key, text), occurred_at=datetime(2025, 1, day, tzinfo=UTC))
                for key, day, text in [("recent", 2, "cat cat"), ("early", 1, "cat dog"), ("later", 3, "cat dog fox")]
            ]
            await runtime.engine.observe(self.access, self.space, [recent, early, later])
            hits = await runtime.engine.recall(
                self.access, "cat", 18, limit=2,
                overhead=lambda item, i: 18 if i == 1 and item.ref == recent.ref else 0,
            )
            self.assertEqual([item.ref for item in hits], [recent.ref, later.ref])

    async def test_lineage_expansion_projects_stored_citations_without_replacing_direct_hits(self):
        from best_memory import MemoryRecord, Revision
        from best_memory.models import SourceSelector, TextSpan
        from best_memory.plugins.retrieval.retrievers import LexicalRetriever
        from best_memory.text import SPAN_SEPARATOR

        config = {"bindings": {
            "search": {"plugin_id": "lexical.bm25", "dependencies": {"store": "store"},
                       "options": {"include_sources": False}},
            "lineage": {"plugin_id": "source.lineage", "options": {"text_connections": ["inline"]}},
            "recall": {"dependencies": {"expanders": ["lineage"]}},
        }}
        evidence_text = "Atlas is blue"
        attribution = "Owner Mina"
        prefix = "Prior description. "
        source = self.source("atlas", prefix + evidence_text + ". " + "More notes. " * 50 + attribution)
        plain = self.source("plain", "Original note")
        span = TextSpan(len(prefix), len(prefix) + len(evidence_text))
        owner = TextSpan(len(source.text) - len(attribution), len(source.text))
        note = MemoryRecord(
            MemoryRef(self.space, "atlas-episode", 1), "episode", "Atlas", "u", "u", None, "Atlas summary",
            sources=(source.ref, plain.ref),
            source_selectors=tuple(SourceSelector(source.ref, {"start_char": part.start_char,
                                                               "end_char": part.end_char})
                                   for part in (span, owner)),
        )
        async with BestMemory(config, environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [source, plain])
            invalid = replace(note, source_selectors=(SourceSelector(source.ref, {
                "start_char": span.start_char, "end_char": len(source.text) + 1,
            }), note.source_selectors[1]))
            with self.assertRaisesRegex(ValueError, "Source selector exceeds the cited version"):
                await engine.publish(self.access, Revision(invalid, 0, "atlas-episode"))
            await engine.publish(self.access, Revision(note, 0, "atlas-episode"))
            hits = await engine.recall(self.access, "Atlas", 72)
            self.assertEqual({hit.ref: (hit.text, hit.spans) for hit in hits}, {
                note.ref: ("Atlas summary", ()),
                source.ref: (SPAN_SEPARATOR.join((evidence_text, attribution)), (span, owner)),
                plain.ref: ("Original note", ()),
            })
            narrowed = await engine.recall(self.access, "Atlas", 50, allowed_refs=frozenset({note.ref}))
            self.assertEqual([hit.ref for hit in narrowed], [note.ref])
            engine.recall_strategy.retrievers = (LexicalRetriever(engine.store),)
            hits = await engine.recall(self.access, "Atlas", 1000)
            direct, = [hit for hit in hits if hit.ref == source.ref]
            self.assertEqual((direct.text, direct.spans), (source.text, ()))
            await engine.observe(self.access, self.space, [
                replace(source, ref=replace(source.ref, source_version="2"), text=None, withdrawn=True)
            ])
            self.assertFalse(await engine.recall(self.access, "Atlas", 1000))

    async def test_ranked_lineage_supplements_a_relevant_window_without_replacing_the_summary(self):
        from best_memory import MemoryRecord, Revision

        config = {"bindings": {
            "search": {"plugin_id": "lexical.bm25", "dependencies": {"store": "store"},
                       "options": {"include_sources": False, "layers": ["summary"]}},
            "raw": {"plugin_id": "lexical.bm25", "dependencies": {"store": "store"}},
            "lineage": {"plugin_id": "source.lineage", "dependencies": {"retriever": "raw"},
                        "options": {"source_limit": 1}},
            "locator": {"plugin_id": "word.window"},
            "window": {"plugin_id": "lexical_window.passages", "dependencies": {"locator": "locator"},
                       "options": {"max_chars": 48}},
            "recall": {"dependencies": {"delivery_expander": "lineage", "supplement_filters": ["window"]}},
        }}
        early = self.source("early", "Atlas was discussed at the meeting.")
        phrase = "Atlas threshold is seven"
        later = self.source("later", " ".join(["notes"] * 40) + " " + phrase + ".")
        unrelated = self.source("elsewhere", "Atlas threshold threshold seven.")
        summary = MemoryRecord(
            MemoryRef(self.space, "review", 1), "summary", "Atlas", "u", "u", None,
            "Atlas threshold was updated.", sources=(early.ref, later.ref),
        )
        async with BestMemory(config, environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [early, later, unrelated])
            await engine.publish(self.access, Revision(summary, 0, "review"))
            query = "Atlas threshold seven"
            baseline = await engine.recall(self.access, query, 100, limit=1)
            hits = await engine.recall(self.access, query, 100)
            self.assertEqual(hits[:1], baseline)
            supplement, = hits[1:]
            self.assertEqual(supplement.ref, later.ref)
            span, = supplement.spans
            self.assertEqual(supplement.text, later.text[span.start_char:span.end_char])
            self.assertIn(phrase, supplement.text)
            narrowed = frozenset({summary.ref, early.ref, unrelated.ref})
            hits = await engine.recall(self.access, query, 100, allowed_refs=narrowed)
            self.assertEqual({hit.ref for hit in hits}, {summary.ref, early.ref})
            await engine.observe(self.access, self.space, [
                replace(later, ref=replace(later.ref, source_version="2"), text=None, withdrawn=True),
            ])
            self.assertEqual(await engine.recall(self.access, query, 100), ())

    async def test_profile_change_supplements_only_exact_parent_quotes(self):
        from best_memory import MemoryRecord, Revision, SourceSelector, TextSpan

        config = {"bindings": {
            "quotes": {"plugin_id": "source.lineage", "options": {
                "text_connections": ["inline"], "quotes_only": True,
            }},
            "recall": {"dependencies": {"delivery_expander": "quotes"}},
        }}
        old_quote, new_quote = "Invoices use PDF.", "For EU invoices, use CSV."
        old = self.source("old-format", "Earlier comment. " + old_quote)
        current = self.source("new-format", new_quote + " Other matters are unchanged.")
        extra = self.source("uncited", "Notes discussed in the same meeting.")
        before = MemoryAtom(MemoryRef(self.space, "old-rule", 1), "u", "format", old_quote, (old.ref,),
                            source_selectors=(SourceSelector(old.ref, {
                                "start_char": old.text.index(old_quote), "end_char": len(old.text),
                            }),))
        after = MemoryAtom(MemoryRef(self.space, "new-rule", 1), "u", "format", new_quote, (current.ref, extra.ref),
                           source_selectors=(SourceSelector(current.ref, {
                               "start_char": 0, "end_char": len(new_quote),
                           }),))
        change = MemoryRecord(
            MemoryRef(self.space, "settlement-note", 1), "profile_evolution", "Settlement", "u", "u", None,
            "Settlement changed.", parents=(before.ref, after.ref),
        )
        async with BestMemory(config, environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [old, current, extra])
            for atom in (before, after):
                await engine.publish(self.access, atom.revision(atom.ref.memory_id))
            await engine.publish(self.access, Revision(change, 0, "settlement"))

            baseline = await engine.recall(self.access, "Settlement", 1024, limit=1)
            self.assertEqual([item.ref for item in baseline], [change.ref])
            hits = await engine.recall(self.access, "Settlement", 1024)
            self.assertEqual(hits[:1], baseline)
            self.assertEqual({item.ref: (item.text, item.spans) for item in hits[1:]}, {
                old.ref: (old_quote, (TextSpan(old.text.index(old_quote), len(old.text)),)),
                current.ref: (new_quote, (TextSpan(0, len(new_quote)),)),
            })
            self.assertEqual(await engine.recall(self.access, "Settlement", len(change.content)), baseline)

            narrowed = frozenset({change.ref, current.ref, old.ref, before.ref})
            restricted = await engine.recall(self.access, "Settlement", 1024, allowed_refs=narrowed)
            self.assertEqual([item.ref for item in restricted], [change.ref, old.ref])
            await engine.observe(self.access, self.space, [replace(
                current, ref=replace(current.ref, source_version="2"), text="Revised accounting instruction.",
            )])
            self.assertEqual(await engine.recall(self.access, "Settlement", 1024), ())
            self.assertEqual(await engine.recall(self.access, "Settlement", 1024, historical=True), hits)
            await engine.observe(self.access, self.space, [replace(
                current, ref=replace(current.ref, source_version="3"), text=None, withdrawn=True,
            )])
            self.assertEqual(await engine.recall(self.access, "Settlement", 1024, historical=True), ())

    async def test_response_expands_only_the_explicit_permitted_request_version(self):
        config = {"bindings": {
            "request": {"plugin_id": "source.request", "dependencies": {"store": "store"}},
            "recall": {"dependencies": {"expanders": ["request"]}},
        }}
        request = replace(self.source("lookup", "inventory count"),
                          locator={"session": "one", "ordinal": 1, "pair_id": "p", "pair_role": "request"})
        locator = {"session": "one", "ordinal": 2, "pair_id": "p", "pair_role": "response",
                   "request_ref": {"source_id": request.ref.source_id, "source_version": request.ref.source_version}}
        response = replace(self.source("result", "Atlas"), locator=locator)
        unrelated = replace(self.source("foreign", "Orion"), locator=dict(locator, session="two"))
        async with BestMemory(config, environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [request, response, unrelated])
            hits = await engine.recall(self.access, "Atlas", 100)
            self.assertEqual([hit.ref for hit in hits], [response.ref, request.ref])
            hits = await engine.recall(self.access, "Atlas", 100, allowed_refs=frozenset({response.ref}))
            self.assertEqual([hit.ref for hit in hits], [response.ref])
            hits = await engine.recall(self.access, "Orion", 100)
            self.assertEqual([hit.ref for hit in hits], [unrelated.ref])
            revised = replace(request, ref=replace(request.ref, source_version="2"), text="updated count")
            await engine.observe(self.access, self.space, [revised])
            hits = await engine.recall(self.access, "Atlas", 100)
            self.assertEqual([hit.ref for hit in hits], [response.ref])

    async def test_delivery_expansion_preserves_selected_evidence_and_requires_a_live_anchor(self):
        from best_memory.plugins.retrieval.expansion import RequestExpander
        from best_memory.ports import PassageFilter

        config = {"bindings": {
            "request": {"plugin_id": "source.request", "dependencies": {"store": "store"}},
            "recall": {"dependencies": {"delivery_expander": "request"}},
        }}
        request = replace(self.source("query", "Count units"), locator={
            "session": "one", "ordinal": 1, "pair_id": "pair", "pair_role": "request",
        })
        response = replace(self.source("answer", "Atlas"), locator={
            "session": "one", "ordinal": 2, "pair_id": "pair", "pair_role": "response",
            "request_ref": {"source_id": request.ref.source_id, "source_version": request.ref.source_version},
        })
        note = self.source("note", "Atlas conclusion")
        async with BestMemory(config, environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [request, response, note])
            baseline = await engine.recall(self.access, "Atlas", 100, limit=2)
            hits = await engine.recall(self.access, "Atlas", 100)
            self.assertEqual(hits[:2], baseline)
            self.assertEqual(hits[-1].ref, request.ref)
            self.assertEqual(await engine.recall(self.access, "Atlas", sum(len(e.text) for e in baseline)), baseline)
            self.assertEqual(await engine.recall(
                self.access, "Atlas", 100, allowed_refs=frozenset({response.ref, note.ref}),
            ), baseline)

            class HideRequest(PassageFilter):
                async def select(self, query, passages):
                    return {} if request.ref in passages else None

            engine.recall_strategy.delivery_filters = (HideRequest(),)
            self.assertEqual(await engine.recall(self.access, "Atlas", 100), baseline)
            engine.recall_strategy.delivery_filters = ()
            access = self.access

            class WithdrawAnchor(RequestExpander):
                async def expand(self, *args, **kwargs):
                    result = await super().expand(*args, **kwargs)
                    withdrawn = replace(response, ref=replace(response.ref, source_version="2"),
                                        text=None, withdrawn=True)
                    await engine.observe(access, response.ref.space, [withdrawn])
                    return result

            engine.recall_strategy.delivery_expander = WithdrawAnchor(engine.store)
            hits = await engine.recall(self.access, "Atlas", 100)
            self.assertEqual([hit.ref for hit in hits], [note.ref])

    async def test_supplement_filter_keeps_the_anchor_and_projects_verified_json_offsets(self):
        from best_memory import TextSpan
        from best_memory.ports import PassageFilter
        from best_memory.text import SPAN_SEPARATOR

        config = {"bindings": {
            "request": {"plugin_id": "source.request", "dependencies": {"store": "store"}},
            "headline": {"plugin_id": "json.first_line", "options": {"field": "content"}},
            "headline_with_extra": {"plugin_id": "json.first_line",
                                    "options": {"field": "content", "include_fields": ["extra"]}},
            "recall": {"dependencies": {"delivery_expander": "request", "supplement_filters": ["headline"]}},
        }}
        prior = replace(self.source("request", r'{"content":"Confirmed\\npath\u000AInternal details", "extra":42}'),
                        locator={"session": "one", "ordinal": 1, "pair_id": "pair", "pair_role": "request"})
        chosen = replace(self.source("response", r'{"content":"Atlas checked\nSecond retained line"}'), locator={
            "session": "one", "ordinal": 2, "pair_id": "pair", "pair_role": "response",
            "request_ref": {"source_id": prior.ref.source_id, "source_version": prior.ref.source_version},
        })
        expected = r"Confirmed\\npath"
        start = prior.text.index(expected)
        budget = len(chosen.text) + len(expected)
        async with BestMemory(config, environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [prior, chosen])
            baseline = await engine.recall(self.access, "Atlas", budget, limit=1)
            complete = await engine.recall(self.access, "Atlas", budget)
            self.assertEqual(complete[:1], baseline)
            self.assertEqual(baseline[0].text, chosen.text)
            excerpt = complete[1]
            self.assertEqual((excerpt.ref, excerpt.text, excerpt.spans),
                             (prior.ref, expected, (TextSpan(start, start + len(expected)),)))
            self.assertEqual(await engine.recall(self.access, "Atlas", budget - 1), baseline)
            self.assertEqual(await engine.recall(self.access, "Atlas", budget,
                                                 allowed_refs=frozenset({chosen.ref})), baseline)
            engine.recall_strategy.supplement_filters = (app.runtime.get("headline_with_extra", PassageFilter),)
            field_text = '"extra":42'
            field_start = prior.text.index(field_text)
            proof = expected + SPAN_SEPARATOR + field_text
            larger_budget = len(chosen.text) + len(proof)
            combined = await engine.recall(self.access, "Atlas", larger_budget)
            self.assertEqual(combined[:1], baseline)
            self.assertEqual((combined[1].ref, combined[1].text), (prior.ref, proof))
            self.assertEqual(combined[1].spans, (
                TextSpan(start, start + len(expected)), TextSpan(field_start, field_start + len(field_text)),
            ))
            self.assertEqual(await engine.recall(self.access, "Atlas", larger_budget - 1), baseline)

    async def test_speaker_search_keeps_body_offsets_and_respects_selection(self):
        from best_memory.plugins.retrieval.retrievers import LexicalRetriever

        config = {"bindings": {"search": {
            "plugin_id": "speaker.bm25", "options": {"span_chars": 5},
            "dependencies": {"store": "store"},
        }}}
        first = replace(self.source("note", "start xyz end"), speaker="Mina")
        second = replace(self.source("other", "other xyz message"), speaker="Mina Wu")
        async with BestMemory(config, environ={}) as app:
            await app.engine.observe(self.access, self.space, [first, second])
            scope = frozenset({first.ref})
            hit, = await app.engine.recall(self.access, "Mina", 100, allowed_refs=scope)
            self.assertEqual((hit.ref, hit.text, hit.spans), (first.ref, first.text, ()))
            hit, = await app.engine.recall(self.access, "Mina xyz", 100, allowed_refs=scope)
            span, = hit.spans
            self.assertEqual(hit.text, first.text[span.start_char:span.end_char])
            self.assertIn("xyz", hit.text)
            # 姓名未命中时，字段的长短不能改变分数或打破同分顺序。
            plain = LexicalRetriever(app.engine.store, span_chars=5)
            self.assertEqual(await app.runtime.instances["search"].search(self.access, "xyz", 2),
                             await plain.search(self.access, "xyz", 2))

    async def test_lexical_features_break_orientation_tie_only_in_visible_documents(self):
        from best_memory.plugins.retrieval.retrievers import LexicalRetriever

        config = {"bindings": {
            "phrases": {"plugin_id": "bigram.features"},
            "search": {"plugin_id": "lexical.bm25", "dependencies": {"store": "store", "features": "phrases"}},
        }}
        rows = [self.source(str(i), body) for i, body in enumerate(("南北", "北，南", "北南"))]
        async with BestMemory(config, environ={}) as app:
            await app.engine.observe(self.access, self.space, rows)
            search = app.runtime.instances["search"]
            plain = LexicalRetriever(app.engine.store)
            hits = await app.engine.recall(self.access, "北南", 100, limit=1)
            self.assertEqual([hit.text for hit in hits], ["北南"])
            # 限定后剩余两条都没有有序词对，单词分数和稳定顺序须与普通 BM25 完全一致。
            allowed = frozenset(row.ref for row in rows[:2])
            self.assertEqual(await search.search_scoped(self.access, "北南", 3, allowed),
                             await plain.search_scoped(self.access, "北南", 3, allowed))

    async def test_density_composer_restores_rank_and_charges_final_positions(self):
        from best_memory.models import Evidence
        from best_memory.plugins.retrieval.composition import DensityComposer, DensityConfig
        from best_memory.recall_session import RecallRequest

        request = RecallRequest(self.access, "cat", 20, 5, None, datetime.now(UTC), False, ())
        ranked = [
            Evidence(self.source(str(i), text).ref, text, "", "", "u", None, score)
            for i, (text, score) in enumerate([("a" * 8, 10), ("b" * 12, 9), ("c" * 8, 8), ("d" * 4, 7)])
        ]
        compose = DensityComposer().compose
        self.assertEqual(await compose(request, ranked), (ranked[0], ranked[2], ranked[3]))
        # 低成本的 d 先入选，恢复原排名后若 c 在第二位多花一个字符，就不能照单交付。
        priced = replace(request, overhead=lambda item, i: int(i == 1 and item.ref == ranked[2].ref))
        self.assertEqual(await compose(priced, ranked), tuple(ranked[:2]))
        # 重排的候选可能保留不同量纲的分数。仅以最终输入名次选材时，交付仍保留原分数。
        ranked[3] = replace(ranked[3], score=0)
        self.assertEqual(await compose(request, ranked), tuple(ranked[:2]))
        ordinal = DensityComposer(DensityConfig(rank_k=60))
        self.assertEqual(await ordinal.compose(request, ranked), (ranked[0], ranked[2], ranked[3]))
        self.assertEqual(await ordinal.compose(priced, ranked), tuple(ranked[:2]))

    async def test_representation_composer_preserves_distinct_versions_and_atomic_groups(self):
        from best_memory.models import Evidence, TextSpan
        from best_memory.plugins.retrieval.composition import (
            BudgetComposer, PreferredRepresentationComposer, PreferredRepresentationConfig,
        )
        from best_memory.recall_session import RecallRequest

        source = self.source("execution", "cat").ref
        newer = replace(source, source_version="2")
        other = self.source("another", "cat").ref

        def evidence(key, layer, sources):
            return Evidence(MemoryRef(self.space, key, 1), key, "", "", "u", None, 1,
                            sources, layer)

        preferred = evidence("trace", "action_trace", (source, other))
        redundant = evidence("example", "example", (other, source))
        distinct = evidence("new", "example", (newer, other))
        excerpt = replace(evidence("excerpt", "example", (source, other)), spans=(TextSpan(0, 7),))
        paired = evidence("paired", "example", (source, other))
        returned = evidence("returned", "other", ())
        group = (paired.ref, returned.ref)
        paired, returned = (replace(item, delivery_group=group) for item in (paired, returned))
        selected = (redundant, distinct, paired, returned, excerpt, preferred)
        composer = PreferredRepresentationComposer(
            PreferredRepresentationConfig(("action_trace", "example")), BudgetComposer(),
        )
        request = RecallRequest(self.access, "cat", 100, 6, None, datetime.now(UTC), False, ())
        self.assertEqual(await composer.compose(request, selected), selected[1:])
        priced = replace(request, overhead=lambda item, i: 100 if item.ref == preferred.ref and i == 4 else 0)
        self.assertEqual(await composer.compose(priced, selected), selected)

    async def test_verbatim_coverage_refills_without_losing_distinct_evidence(self):
        from best_memory.models import Evidence, TextSpan
        from best_memory.plugins.retrieval.composition import BudgetComposer, VerbatimCoverageComposer
        from best_memory.recall_session import RecallRequest

        source = self.source("full", "I use CSV").ref
        original = Evidence(source, "I use CSV", "", "u", "u", None, 2)
        fact = Evidence(MemoryRef(self.space, "fact", 1), 'u · format = "I use CSV"', "format",
                        "u", "u", None, 3, (source,), "fact")
        more = replace(original, ref=self.source("another", "Independent source").ref, text="Independent source")
        request = RecallRequest(self.access, "format", len(fact.text) + len(original.text), 3,
                                None, datetime.now(UTC), False, ())
        composer = VerbatimCoverageComposer(BudgetComposer())
        self.assertEqual(await composer.compose(request, (fact, original, more)), (original, more))
        self.assertEqual(await composer.compose(request, (fact, original)), (fact, original))
        for distinct in (
            replace(fact, valid_from=datetime.now(UTC)),
            replace(fact, text=fact.text + '\nConditions: {"team": "support"}'),
        ):
            priced = replace(request, budget=len(distinct.text) + len(original.text))
            self.assertEqual(await composer.compose(priced, (distinct, original, more)), (distinct, original))
        excerpt = replace(original, text="use CSV", spans=(TextSpan(2, 9),))
        self.assertEqual(await composer.compose(request, (fact, excerpt, more)), (fact, excerpt))

    async def test_omit_layers_preserves_selected_groups_without_refilling(self):
        from best_memory.models import Evidence
        from best_memory.plugins.retrieval.composition import EvidenceComposer
        from best_memory.recall_session import RecallRequest

        trace = Evidence(MemoryRef(self.space, "trace", 1), "search history", "", "", "agent", None, 1,
                         layer="action_trace")
        example = replace(trace, ref=MemoryRef(self.space, "example", 1), text="working steps", layer="example")
        grouped_trace = replace(trace, ref=MemoryRef(self.space, "grouped-trace", 1))
        group = (example.ref, grouped_trace.ref)
        grouped = (replace(example, delivery_group=group), replace(grouped_trace, delivery_group=group))
        other = replace(example, ref=MemoryRef(self.space, "other", 1))
        ranked = (trace, *grouped, other)
        config = {"bindings": {
            "composer": {"plugin_id": "budget.compose"},
            "without_traces": {
                "plugin_id": "omit_layers.compose",
                "options": {"layers": ["action_trace"]},
                "dependencies": {"delegate": "composer"},
            },
        }}
        request = RecallRequest(self.access, "cat", 100, 3, None, datetime.now(UTC), False, ())
        async with BestMemory(config, environ={}) as app:
            composer = app.runtime.get("without_traces", EvidenceComposer)
            self.assertEqual(await composer.compose(request, ranked), grouped)

    async def test_pair_composer_charges_whole_visible_pair_at_final_positions(self):
        config = {"bindings": {
            "pairs": {"plugin_id": "pair.compose", "dependencies": {"store": "store"}},
            "recall": {"dependencies": {"composer": "pairs"}},
        }}
        request, response, other = [
            replace(self.source(key, text), locator={"pair_id": "k", "pair_role": role, "session": session, "ordinal": i})
            for key, text, role, session, i in (
                ("a", "cat dog fox", "request", "s", 0), ("b", "cat cat", "response", "s", 1),
                ("c", "cat dog", "request", "other", 0),
            )
        ]
        async with BestMemory(config, environ={}) as app:
            await app.engine.observe(self.access, self.space, [request, response, other])
            recall = app.engine.recall
            hits = await recall(self.access, "cat", 18, limit=2)
            self.assertEqual([h.ref for h in hits], [request.ref, response.ref])
            self.assertEqual([h.delivery_group for h in hits], [(request.ref, response.ref)] * 2)
            hits = await recall(self.access, "cat", 18, overhead=lambda item, i: int(i == 1))
            self.assertEqual([h.ref for h in hits], [other.ref])
            hits = await recall(self.access, "cat", 100, limit=1)
            self.assertEqual([h.ref for h in hits], [other.ref])
            hits = await recall(self.access, "cat", 100, allowed_refs=frozenset({response.ref, other.ref}))
            self.assertEqual([h.ref for h in hits], [response.ref, other.ref])
            self.assertEqual([h.delivery_group for h in hits], [(), ()])

    async def test_query_overlap_projects_only_whole_paragraphs_from_independent_sources(self):
        repeated = "Follow the delivery instructions for shipments that require a signed confirmation."
        history = self.source("shipment", f"February shipment\n\n{repeated}\n\nThe package arrived at noon.")
        whole = self.source("policy", repeated + "\n\n \t")
        partial = self.source("exception", repeated + " Weekend shipments need an earlier arrival.")
        config = {"bindings": {
            "query_overlap": {"plugin_id": "query_overlap.compose", "options": {"minimum_chars": 40},
                              "dependencies": {"delegate": "select"}},
            "select": {"plugin_id": "budget.compose"},
            "recall": {"dependencies": {"composer": "query_overlap"}},
        }}
        async with BestMemory(config, environ={}) as app:
            await app.engine.observe(self.access, self.space, (history, whole, partial))
            hits = await app.engine.recall(self.access, repeated + "\n\nWhat happened to the package?", 1500)
            by_ref = {hit.ref: hit for hit in hits}
            excerpt = by_ref[history.ref]
            self.assertEqual(excerpt.text, "February shipment\n…\nThe package arrived at noon.")
            self.assertTrue(excerpt.spans)
            self.assertEqual(by_ref[whole.ref].text, whole.text)
            self.assertEqual(by_ref[partial.ref].text, partial.text)
            original = await app.engine.read_evidence(self.access, history.ref)
            self.assertEqual(original.text, history.text)

    async def test_query_overlap_can_spend_saved_budget_without_shortening_tool_interactions(self):
        from best_memory import Candidate
        from best_memory.ports import Retriever

        repeated = "Follow the delivery instructions for shipments that require a signed confirmation."
        request = replace(self.source("call", f"{repeated}\n\nIssue the shipment request."),
                          locator={"session": "thread", "ordinal": 0, "pair_role": "request", "pair_id": "ship"})
        response = replace(self.source("result", "Signed by the receiving department."),
                           locator={"session": "thread", "ordinal": 1, "pair_role": "response", "pair_id": "ship"})
        detail = "The second package arrived later."
        history = self.source("history", f"February shipment\n\n{repeated}\n\n{detail}")
        note = self.source("note", "The door opens at 8 AM.")
        ranking = (request, response, history, note)
        shortened = f"February shipment\n…\n{detail}"
        budget = sum(len(text) for text in (request.text, response.text, shortened, note.text))

        class FixedRanking(Retriever):
            async def search(self, access, query, limit):
                return tuple(Candidate(row.ref, 10 - index, "fixed") for index, row in enumerate(ranking))

        for before in (False, True):
            config = {"bindings": {
                "overlap": {
                    "plugin_id": "query_overlap.compose",
                    "options": {"before_selection": before, "minimum_chars": 40},
                    "dependencies": {"delegate": "paired", "store": "store"},
                },
                "paired": {"plugin_id": "pair.compose", "dependencies": {"store": "store"}},
                "recall": {"dependencies": {"composer": "overlap"}},
            }}
            async with BestMemory(config, environ={}) as app:
                await app.engine.observe(self.access, self.space, ranking)
                app.engine.recall_strategy.retrievers = (FixedRanking(),)
                hits = await app.engine.recall(self.access, repeated, budget)
                group = (request.ref, response.ref)
                self.assertEqual(tuple(hit.ref for hit in hits), (*group, history.ref, note.ref)
                                 if before else (*group, note.ref))
                self.assertEqual(tuple(hit.text for hit in hits[:2]), (request.text, response.text))
                self.assertTrue(all(hit.delivery_group == group and not hit.spans for hit in hits[:2]))
                if before:
                    self.assertEqual(hits[2].text, shortened)
                    self.assertTrue(hits[2].spans)

    async def test_observation_supplement_preserves_pairs_and_only_spends_declared_tail_budget(self):
        from best_memory import Candidate, RecallTrace, TextSpan
        from best_memory.ports import Retriever

        request = replace(self.source("call", "Check store status."),
                          locator={"session": "thread", "ordinal": 0, "pair_role": "request", "pair_id": "check"})
        response = replace(self.source("result", "Current status is ready."),
                           locator={"session": "thread", "ordinal": 1, "pair_role": "response",
                                    "pair_id": "check", "observation_displaceable": True})
        tail = replace(self.source("tail", "The earlier store memo was copied for reference."),
                       locator={"observation_displaceable": True})
        quote = "Receiving recorded a sealed parcel."
        header = "Tool response — "
        historical = replace(self.source("history", header + quote + " Additional log " * 8), locator={
            "observation_span": {"start_char": len(header), "end_char": len(header + quote)},
        })
        invalid = replace(self.source("bad", quote + " Extra log " * 20), locator={
            "observation_span": {"start_char": -1, "end_char": len(quote)},
        })
        too_long = "Receiving confirms a sealed parcel. " + "Additional status information. " * 4
        oversized = replace(self.source("oversized", too_long), locator={
            "observation_span": {"start_char": 0, "end_char": len(too_long)},
        })
        order = (request, response, tail, invalid, oversized, historical)

        class FixedRanking(Retriever):
            async def search(self, access, query, limit):
                return tuple(Candidate(row.ref, 10 - i, "fixed") for i, row in enumerate(order))

        config = {"bindings": {
            "observation": {"plugin_id": "observation.compose", "options": {"protected_chars": 20},
                            "dependencies": {"delegate": "pair", "store": "store"}},
            "pair": {"plugin_id": "pair.compose", "dependencies": {"store": "store"}},
            "recall": {"dependencies": {"composer": "observation"}},
        }}
        async with BestMemory(config, environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, order)
            engine.recall_strategy.retrievers = (FixedRanking(),)
            cost = sum(len(row.text) for row in (request, response, tail)) + 6
            options = {"limit": 3, "overhead": lambda item, i: i + 1}
            query = "How should we receive the parcel? Possible status terms: receiving, confirms, sealed."
            baseline = await engine.recall(self.access, query, cost, **options)
            self.assertEqual(tuple(row.ref for row in baseline), (request.ref, response.ref, tail.ref))
            trace = RecallTrace(composition=True)
            observation = "Receiving confirms: sealed."
            self.assertEqual(await engine.recall(self.access, query, cost,
                                                 attributes={"current_observation": observation}, **options), baseline)
            attributes = {"current_observation": observation, "initial_observation": "The dock is ready.",
                          "observation_goal": "Receive the parcel"}
            hits = await engine.recall(self.access, query, cost, trace=trace, attributes=attributes, **options)
            self.assertEqual(hits[:2], baseline[:2])
            self.assertEqual(hits[0].delivery_group, (request.ref, response.ref))
            self.assertEqual(hits[-1].ref, historical.ref)
            self.assertEqual(hits[-1].text, quote)
            self.assertEqual(hits[-1].spans, (TextSpan(len(header), len(header + quote)),))
            replacement, = (item for item in trace.composition if item.reason == "observation_replaced_source")
            supplement, = (item for item in trace.composition if item.reason == "observation_supplemented")
            self.assertFalse(replacement.delivered)
            self.assertTrue(supplement.delivered)
            self.assertEqual(replacement.attempt, supplement.attempt)
            self.assertEqual(await engine.recall(self.access, query, cost, attributes=attributes,
                                                 allowed_refs=frozenset(row.ref for row in order[:-1]), **options),
                             baseline)
            original = await engine.read_evidence(self.access, historical.ref)
            self.assertEqual(original.text, historical.text)

    async def test_observation_need_matches_only_the_marked_result_without_a_new_observation(self):
        from best_memory import Candidate, TextSpan
        from best_memory.ports import Retriever

        protected = self.source("keep", "Keep the current task history.")
        tail = replace(self.source("old", "A redundant history entry."), locator={"observation_displaceable": True})
        heading = "Request for fork. "

        def observed(key, text):
            return replace(self.source(key, heading + text + " Archived metadata " * 8), locator={
                "observation_span": {"start_char": len(heading), "end_char": len(heading + text)},
            })

        partial = observed("other", "Received a tuningfork.")
        oversized = "This received fork has a lengthy record for reference. " * 4
        short = "Received a fork."
        start = len(heading) + len(oversized)
        match = replace(self.source("match", heading + oversized + short), locator={"observation_spans": [
            {"start_char": len(heading), "end_char": start},
            {"start_char": start, "end_char": start + len(short)},
        ]})
        order = (protected, tail, partial, match)

        class FixedRanking(Retriever):
            async def search(self, access, query, limit):
                return tuple(Candidate(row.ref, 10 - i, "fixed") for i, row in enumerate(order))

        config = {"bindings": {
            "composer": {"plugin_id": "budget.compose"},
            "observation": {"plugin_id": "observation.compose",
                            "options": {"need_attribute": "missing_object", "protected_chars": len(protected.text)},
                            "dependencies": {"delegate": "composer", "store": "store"}},
            "recall": {"dependencies": {"composer": "observation"}},
        }}
        async with BestMemory(config, environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, order)
            engine.recall_strategy.retrievers = (FixedRanking(),)
            budget = len(protected.text) + len(tail.text)
            query = "Complete the inventory."
            baseline = await engine.recall(self.access, query, budget, limit=2)
            self.assertEqual(tuple(row.ref for row in baseline), (protected.ref, tail.ref))
            options = {"attributes": {"missing_object": "FORK"}, "limit": 2}
            first, useful = await engine.recall(self.access, query, budget, **options)
            self.assertEqual(first, baseline[0])
            self.assertEqual((useful.ref, useful.text, useful.spans), (
                match.ref, short, (TextSpan(start, start + len(short)),),
            ))
            self.assertEqual(await engine.recall(
                self.access, query, budget, allowed_refs=frozenset(row.ref for row in order[:-1]), **options,
            ), baseline)

    async def test_observation_applicability_skips_historical_results_from_another_environment(self):
        from best_memory import Candidate
        from best_memory.ports import Retriever

        original = self.source("keep", "Keep the current task.")
        snippet = "Tray received at dock."
        sources = [original]
        for name, locator in (("old", {"layout": "old"}), ("unknown", {}), ("current", {"layout": "current"})):
            sources.append(replace(self.source(name, snippet + " Archived details" * 10), locator={
                **locator, "observation_span": {"start_char": 0, "end_char": len(snippet)},
            }))

        class FixedRanking(Retriever):
            async def search(self, access, query, limit):
                return tuple(Candidate(row.ref, 10 - i, "fixed") for i, row in enumerate(sources))

        config = {"bindings": {
            "composer": {"plugin_id": "budget.compose"},
            "observation": {"plugin_id": "observation.compose",
                            "options": {"need_attribute": "missing", "applicability_attribute": "layout"},
                            "dependencies": {"delegate": "composer", "store": "store"}},
            "recall": {"dependencies": {"composer": "observation"}},
        }}
        async with BestMemory(config, environ={}) as app:
            await app.engine.observe(self.access, self.space, sources)
            app.engine.recall_strategy.retrievers = (FixedRanking(),)
            budget = len(original.text) + len(snippet)
            request = self.access, "Check the current task.", budget
            matching = await app.engine.recall(*request, attributes={"missing": "tray", "layout": "current"})
            self.assertEqual([(item.ref, item.text) for item in matching],
                             [(original.ref, original.text), (sources[-1].ref, snippet)])
            for attrs in ({"missing": "tray"}, {"missing": "tray", "layout": "other"}):
                hits = await app.engine.recall(*request, attributes=attrs)
                self.assertEqual([item.ref for item in hits], [original.ref])

    async def test_observation_uses_host_applicability_for_scoped_supplement(self):
        from best_memory import Candidate, builtin_registry
        from best_memory.plugins.retrieval.observation import ObservationApplicability
        from best_memory.ports import Retriever
        from best_memory.runtime import EmptyConfig

        original = self.source("keep", "Keep the current task.")
        quote = "Tray received."
        cargo = [replace(self.source(dock, quote + " Archived detail" * 8), locator={
            "dock": dock, "observation_span": {"start_char": 0, "end_char": len(quote)},
        }) for dock in ("closed", "open")]

        class FixedRanking(Retriever):
            async def search(self, access, query, limit):
                return tuple(Candidate(row.ref, 10 - i, "fixed") for i, row in enumerate((original, *cargo)))

        class AvailableDock(ObservationApplicability):
            """只补当前设施清单里的历史观察。"""

            def allows(self, request, locator):
                docks = (request.attributes or {}).get("open_docks", "").split()
                return locator.get("dock") in docks

        registry = builtin_registry()
        registry.add("host.available_dock", "observation_applicability", EmptyConfig, lambda _: AvailableDock())
        config = {"bindings": {
            "select": {"plugin_id": "budget.compose"},
            "available": {"plugin_id": "host.available_dock"},
            "observation": {"plugin_id": "observation.compose", "options": {"need_attribute": "missing"},
                            "dependencies": {"delegate": "select", "store": "store", "applicability": "available"}},
            "recall": {"dependencies": {"composer": "observation"}},
        }}
        async with BestMemory(config, registry=registry, environ={}) as app:
            await app.engine.observe(self.access, self.space, [original, *cargo])
            app.engine.recall_strategy.retrievers = (FixedRanking(),)
            request = self.access, "Check the current task.", len(original.text) + len(quote)
            attrs = {"missing": "tray", "open_docks": "open back"}
            initial, picked = await app.engine.recall(*request, attributes=attrs)
            self.assertEqual(initial.ref, original.ref)
            self.assertEqual((picked.ref, picked.text), (cargo[-1].ref, quote))
            self.assertEqual(await app.engine.recall(
                *request, attributes=attrs, allowed_refs=frozenset({original.ref, cargo[0].ref}),
            ), (initial,))

    async def test_ordering_complete_interactions_preserves_original_selection(self):
        from best_memory import Candidate
        from best_memory.ports import Retriever

        def source(key, ordinal, **pair):
            return replace(self.source(key, f"cat {key}"),
                           locator={"session": "thread", "ordinal": ordinal, **pair})

        request = source("call", 0, pair_role="request", pair_ids=["x", "y"])
        answer_a = source("answer-a", 1, pair_role="response", pair_id="x")
        answer_b = source("answer-b", 2, pair_role="response", pair_id="y")
        note = source("note", 3)
        later = source("later", 4)
        preselected = (answer_b, later, answer_a, note, request)
        config = {"bindings": {
            "order": {"plugin_id": "interaction_order.compose", "dependencies": {
                "store": "store", "delegate": "select",
            }},
            "select": {"plugin_id": "budget.compose"},
            "recall": {"dependencies": {"composer": "order"}},
        }}

        class FixedRanking(Retriever):
            async def search(self, access, query, limit):
                return tuple(Candidate(row.ref, 10 - i, "fixed") for i, row in enumerate(preselected[:limit]))

        async with BestMemory(config, environ={}) as app:
            await app.engine.observe(self.access, self.space, preselected)
            app.engine.recall_strategy.retrievers = (FixedRanking(),)
            recall = app.engine.recall
            hits = await recall(self.access, "cat", 100)
            group = (request.ref, answer_a.ref, answer_b.ref)
            self.assertEqual([hit.ref for hit in hits], [*group, later.ref, note.ref])
            self.assertEqual([hit.delivery_group for hit in hits], [group, group, group, (), ()])

            scoped = frozenset(row.ref for row in preselected[:-1])
            hits = await recall(self.access, "cat", 100, allowed_refs=scoped)
            self.assertEqual([hit.ref for hit in hits], [row.ref for row in preselected[:-1]])
            self.assertTrue(all(not hit.delivery_group for hit in hits))

            base_budget = sum(len(row.text) for row in preselected)
            hits = await recall(self.access, "cat", base_budget,
                                overhead=lambda item, i: int(i == 0 and item.ref == request.ref))
            self.assertEqual([hit.ref for hit in hits], [row.ref for row in preselected])

    async def test_session_order_keeps_interleaved_tool_results_with_their_request(self):
        def message(key, ordinal, **pair):
            return replace(
                self.source(key, f"cat {key}"),
                occurred_at=datetime(2026, 1, 1, 0, ordinal, tzinfo=UTC),
                locator={"session": "thread", "ordinal": ordinal, **pair},
            )

        early = message("early", 0)
        request = message("call", 1, pair_role="request", pair_ids=["a", "b"])
        note = message("note", 2)
        answer_a = message("result-a", 3, pair_role="response", pair_id="a")
        answer_b = message("result-b", 4, pair_role="response", pair_id="b")
        for options in ({}, {"order_by_time": True}, {"group_adjacent": True}):
            with self.subTest(options=options):
                config = {"bindings": {
                    "pairs": {"plugin_id": "pair.compose", "dependencies": {"store": "store"}},
                    "series": {"plugin_id": "session.compose", "options": options,
                               "dependencies": {"store": "store", "delegate": "pairs"}},
                    "recall": {"dependencies": {"composer": "series"}},
                }}
                async with BestMemory(config, environ={}) as app:
                    await app.engine.observe(self.access, self.space, [answer_b, note, request, answer_a, early])
                    hits = await app.engine.recall(self.access, "cat", 100, limit=5)
                    self.assertEqual([hit.ref for hit in hits],
                                     [m.ref for m in (early, request, answer_a, answer_b, note)])

    async def test_shared_request_is_charged_once_and_requires_every_visible_response(self):
        config = {"bindings": {
            "request": {"plugin_id": "source.request", "dependencies": {"store": "store"}},
            "pairs": {"plugin_id": "pair.compose", "dependencies": {"store": "store"}},
            "recall": {"dependencies": {"composer": "pairs", "expanders": ["request"]}},
        }}
        parent = replace(self.source("ask", "lookup"), locator={
            "session": "s", "ordinal": 0, "pair_role": "request", "pair_ids": ["x", "y"],
        })
        # 两次调用与返回顺序相反。只召回响应，依靠精确引用补查一次原请求。
        early, late = [
            replace(self.source(key, text), locator={
                "session": "s", "ordinal": i, "pair_role": "response", "pair_id": key,
                "request_ref": {"source_id": parent.ref.source_id, "source_version": parent.ref.source_version},
            })
            for i, (key, text) in enumerate([("y", "cat dog"), ("x", "cat")], 1)
        ]
        async with BestMemory(config, environ={}) as app:
            await app.engine.observe(self.access, self.space, [parent, early, late])
            recall = app.engine.recall
            hits = await recall(self.access, "cat", 16, limit=3)
            self.assertEqual([h.ref for h in hits], [parent.ref, early.ref, late.ref])
            self.assertFalse(await recall(self.access, "cat", 16, overhead=lambda item, i: int(i == 2)))
            self.assertFalse(await recall(self.access, "cat", 16, limit=2))
            # 缺一端按单条处理，不能从声明的列表中补读被排除的另一端。
            hits = await recall(self.access, "cat", 16, allowed_refs=frozenset({late.ref, parent.ref}))
            self.assertEqual([h.ref for h in hits], [late.ref, parent.ref])

    async def test_final_delivery_drops_the_pair_if_a_response_is_filtered_or_shortened(self):
        config = {"bindings": {
            "pairs": {"plugin_id": "pair.compose", "dependencies": {"store": "store"}},
            "body": {"plugin_id": "before.section", "options": {"heading": "## Trace"}},
            "recall": {"dependencies": {"composer": "pairs", "delivery_filters": ["body"]}},
        }}
        async with BestMemory(config, environ={}) as app:
            engine = app.engine
            separate = self.source("standalone", "cat independent evidence")
            await engine.observe(self.access, self.space, [separate])
            for session, response in (
                ("intact", "cat export complete"),
                ("shortened", "cat export complete\n## Trace\nold input"),
                ("filtered", "## Trace\ncat old input"),
            ):
                request, reply = [
                    replace(self.source(f"{session}-{role}", text), locator={
                        "session": session, "ordinal": i, "pair_id": "export", "pair_role": role,
                    })
                    for i, (role, text) in enumerate((("request", "cat export"), ("response", response)))
                ]
                await engine.observe(self.access, self.space, [request, reply])
                refs = frozenset({request.ref, reply.ref, separate.ref})
                hits = await engine.recall(self.access, "cat", 500, allowed_refs=refs)
                if session == "intact":
                    positions = [hit.ref for hit in hits]
                    start = positions.index(request.ref)
                    self.assertEqual(positions[start:start + 2], [request.ref, reply.ref])
                else:
                    self.assertEqual([hit.ref for hit in hits], [separate.ref])

    async def test_reserved_pair_in_a_parallel_request_survives_a_tight_slot_limit(self):
        config = {"bindings": {
            "pairs": {"plugin_id": "pair.compose", "options": {"reserve_complete": True},
                      "dependencies": {"store": "store"}},
            "recall": {"dependencies": {"composer": "pairs"}},
        }}
        records = [
            replace(self.source(str(i), text), locator={"session": "s", "ordinal": i, **link})
            for i, (text, link) in enumerate([
                ("cat", {"pair_role": "request", "pair_ids": ["a", "b"]}),
                ("cat cat", {"pair_role": "response", "pair_id": "a"}),
                ("cat dog fox owl", {"pair_role": "response", "pair_id": "b"}),
            ])
        ]
        async with BestMemory(config, environ={}) as app:
            await app.engine.observe(self.access, self.space, records)
            hits = await app.engine.recall(self.access, "cat", 100, limit=2)
            self.assertEqual({h.ref for h in hits}, {r.ref for r in records[:2]})

    async def test_pair_reservation_preserves_independent_context_when_a_pair_shifts_its_cost(self):
        config = {"bindings": {
            "pairs": {"plugin_id": "pair.compose", "options": {"reserve_unpaired": True},
                      "dependencies": {"store": "store"}},
            "recall": {"dependencies": {"composer": "pairs"}},
        }}
        request = replace(self.source("a", "cat dog fox"),
                          locator={"pair_id": "p", "pair_role": "request", "session": "s", "ordinal": 1})
        response = replace(self.source("b", "cat cat"),
                           locator={"pair_id": "p", "pair_role": "response", "session": "s", "ordinal": 2})
        note = self.source("c", "cat dog")
        async with BestMemory(config, environ={}) as app:
            await app.engine.observe(self.access, self.space, [request, response, note])
            hits = await app.engine.recall(self.access, "cat", 25,
                                           overhead=lambda hit, i: int(hit.ref == note.ref and i == 2))
            self.assertEqual([h.ref for h in hits], [note.ref])
            hits = await app.engine.recall(self.access, "cat", 25)
            self.assertEqual([h.ref for h in hits], [request.ref, response.ref, note.ref])
            # 单独提到首位会触发较大的标题，需沿用能容纳独立说明的原始选择。
            hits = await app.engine.recall(self.access, "cat", 14,
                                           overhead=lambda hit, i: 10 if hit.ref == note.ref and i == 0 else 0)
            self.assertEqual([h.ref for h in hits], [response.ref, note.ref])

    async def test_reserved_complete_exchange_survives_a_higher_ranked_partial_hit(self):
        config = {"bindings": {
            "pairs": {"plugin_id": "pair.compose", "options": {"reserve_complete": True},
                      "dependencies": {"store": "store"}},
            "recall": {"dependencies": {"composer": "pairs"}},
        }}
        records = [
            replace(self.source(str(i), text), locator={
                "session": "s", "pair_id": key, "pair_role": role, "ordinal": i,
            })
            for i, (key, role, text) in enumerate([
                ("a", "request", "cat fox fox fox fox fox"), ("a", "response", "cat"),
                ("b", "request", "cat fox fox"), ("b", "response", "cat cat dog"),
            ])
        ]
        async with BestMemory(config, environ={}) as app:
            await app.engine.observe(self.access, self.space, records)
            hits = await app.engine.recall(self.access, "cat", 100, limit=3)
            self.assertEqual([h.ref for h in hits], [r.ref for r in records[2:]])

    async def test_anchor_requires_an_entire_visible_run_and_never_crosses_a_gap(self):
        config = {"bindings": {
            "select": {"plugin_id": "budget.compose"},
            "context": {"plugin_id": "anchor.compose", "dependencies": {"store": "store", "delegate": "select"}},
            "recall": {"dependencies": {"composer": "context"}},
        }}
        rows = [replace(self.source(str(i), "cat" + " dog" * i), locator={"session": session, "ordinal": n})
                for i, (session, n) in enumerate([("a", 2), ("b", 1), ("a", 4), ("a", 1), ("a", 3)])]
        async with BestMemory(config, environ={}) as app:
            await app.engine.observe(self.access, self.space, rows)
            hits = await app.engine.recall(self.access, "cat", 100, limit=4)
            self.assertEqual([h.ref for h in hits], [rows[i].ref for i in (3, 0, 4, 2)])
            # 隐藏序号 3 后，只能补序号 1。不能为了凑齐四条而补读隐藏来源。
            visible = frozenset(r.ref for r in rows[:-1])
            hits = await app.engine.recall(self.access, "cat", 100, limit=2, allowed_refs=visible)
            self.assertEqual([h.ref for h in hits], [rows[i].ref for i in (3, 0)])
            hits = await app.engine.recall(self.access, "cat", 21, limit=4)
            self.assertEqual([h.ref for h in hits], [r.ref for r in rows[:3]])
        config["bindings"]["context"]["options"] = {"preserve_roles": ["request"]}
        rows[2] = replace(rows[2], locator={"session": "a", "ordinal": 6, "role": "request"})
        async with BestMemory(config, environ={}) as app:
            await app.engine.observe(self.access, self.space, rows)
            hits = await app.engine.recall(self.access, "cat", 100, limit=4)
            self.assertEqual([h.ref for h in hits], [rows[i].ref for i in (3, 0, 4, 2)])
            hits = await app.engine.recall(self.access, "cat", 100, limit=3)
            self.assertEqual([h.ref for h in hits], [r.ref for r in rows[:3]])

    async def test_boundary_priority_preserves_middle_hit_and_stops_at_hidden_position(self):
        config = {"bindings": {
            "select": {"plugin_id": "budget.compose"},
            "context": {"plugin_id": "boundary.compose", "dependencies": {"store": "store", "delegate": "select"}},
            "recall": {"dependencies": {"composer": "context"}},
        }}
        rows = [replace(self.source(str(i), "cat" + " dog" * i), locator={"session": "a", "ordinal": n})
                for i, n in enumerate((2, 1, 3, 0, 4))]
        async with BestMemory(config, environ={}) as app:
            await app.engine.observe(self.access, self.space, rows)
            hits = await app.engine.recall(self.access, "cat", 100, limit=3)
            self.assertEqual([h.ref for h in hits], [rows[i].ref for i in (3, 0, 4)])
            # 序号 3 不可见时，首个命中本身就是右端。不能把更晚的序号 4 当作本段末尾。
            visible = frozenset(r.ref for r in rows if r != rows[2])
            hits = await app.engine.recall(self.access, "cat", 100, limit=2, allowed_refs=visible)
            self.assertEqual([h.ref for h in hits], [rows[i].ref for i in (3, 0)])
            # 三条不能同时交付时，即使两端能放下也不能替换掉原首条命中。
            hits = await app.engine.recall(self.access, "cat", 100, limit=2)
            self.assertEqual([h.ref for h in hits], [r.ref for r in rows[:2]])

        config["bindings"]["context"]["options"] = {"preserve_complete": True}
        for i, role in ((1, "request"), (2, "response")):
            rows[i] = replace(rows[i], locator={**rows[i].locator, "pair_id": "call", "pair_role": role})
        async with BestMemory(config, environ={}) as app:
            await app.engine.observe(self.access, self.space, rows)
            # 不能为段尾挤掉一端。只入选请求时不能预占返回的名额。
            hits = await app.engine.recall(self.access, "cat", 100, limit=4)
            self.assertEqual([h.ref for h in hits], [r.ref for r in rows[:4]])
            hits = await app.engine.recall(self.access, "cat", 100, limit=2, allowed_refs=visible)
            self.assertEqual([h.ref for h in hits], [rows[i].ref for i in (3, 0)])

    async def test_neighbor_priority_uses_only_visible_immediate_hits_before_budgeting(self):
        config = {"bindings": {
            "select": {"plugin_id": "budget.compose"},
            "context": {"plugin_id": "neighbor.compose", "dependencies": {"store": "store", "delegate": "select"}},
            "recall": {"dependencies": {"composer": "context"}},
        }}
        rows = [replace(self.source(str(i), "cat" + " dog" * i), locator={"session": session, "ordinal": n})
                for i, (session, n) in enumerate([("a", 0), ("b", 1), ("a", 5), ("a", 1), ("a", 2)])]
        async with BestMemory(config, environ={}) as app:
            await app.engine.observe(self.access, self.space, rows)
            hits = await app.engine.recall(self.access, "cat", 100, limit=3)
            self.assertEqual([item.ref for item in hits], [rows[i].ref for i in (0, 1, 3)])
            narrowed = frozenset(row.ref for row in rows[1:])
            hits = await app.engine.recall(self.access, "cat", 100, limit=2, allowed_refs=narrowed)
            self.assertEqual([item.ref for item in hits], [rows[1].ref, rows[2].ref])
            hits = await app.engine.recall(self.access, "cat", 21, limit=3)
            self.assertEqual([item.ref for item in hits], [rows[i].ref for i in (0, 1, 2)])
        config["bindings"]["context"]["options"] = {"preserve_roles": ["request"]}
        async with BestMemory(config, environ={}) as app:
            rows[2] = replace(rows[2], locator={**rows[2].locator, "role": "request"})
            rows[4] = replace(rows[4], locator={**rows[4].locator, "role": "request"})
            await app.engine.observe(self.access, self.space, rows)
            hits = await app.engine.recall(self.access, "cat", 100, limit=3)
            self.assertEqual([item.ref for item in hits], [row.ref for row in rows[:3]])
            # 未入选的受保护角色不能强行占位，也不能阻止保留所有角色的顺序变化。
            hits = await app.engine.recall(self.access, "cat", 100, limit=4)
            self.assertEqual([item.ref for item in hits], [rows[i].ref for i in (0, 1, 3, 2)])

    async def test_neighbor_preserves_a_required_slot_without_losing_other_improvements(self):
        config = {"bindings": {
            "select": {"plugin_id": "budget.compose"},
            "context": {"plugin_id": "neighbor.compose", "options": {"preserve_roles": ["request"]},
                        "dependencies": {"store": "store", "delegate": "select"}},
            "recall": {"dependencies": {"composer": "context"}},
        }}
        rows = [replace(self.source(str(i), "cat" + " dog" * i),
                        locator={"session": "s", "ordinal": n, "role": "request" if i == 4 else "reply"})
                for i, n in enumerate((0, 10, 20, 30, 40, 1))]
        async with BestMemory(config, environ={}) as app:
            await app.engine.observe(self.access, self.space, rows)
            hits = await app.engine.recall(self.access, "cat", 100, limit=5)
            self.assertEqual([item.ref for item in hits], [rows[i].ref for i in (0, 1, 2, 5, 4)])
            # 同一位置放入更长的回复后无法容纳必需项，必须保留原选材。
            hits = await app.engine.recall(self.access, "cat", 55, limit=5)
            self.assertEqual([item.ref for item in hits], [row.ref for row in rows[:5]])

    async def test_complementary_neighbors_need_distinct_query_terms_from_both_visible_speakers(self):
        from best_memory import Candidate
        from best_memory.ports import Retriever

        rows = [
            replace(self.source(key, text), speaker=speaker, locator={"session": session, "ordinal": ordinal})
            for key, text, speaker, session, ordinal in (
                ("anchor", "cat", "one", "thread", 1),
                ("other", "cat dog", "two", "outside", 0),
                ("repeated", "cat again", "two", "thread", 0),
                ("related", "dog too", "two", "thread", 2),
            )
        ]

        class FixedRank(Retriever):
            """模拟全文与向量已交给预算组装器的初排名次。"""

            async def search(self, access, query, limit):
                return [Candidate(source.ref, 1.0, "fixed") for source in rows[:limit]]

        config = {"bindings": {
            "select": {"plugin_id": "budget.compose"},
            "context": {"plugin_id": "neighbor.compose", "options": {"require_complementary_terms": True},
                        "dependencies": {"store": "store", "delegate": "select"}},
            "recall": {"dependencies": {"composer": "context"}},
        }}
        async with BestMemory(config, environ={}) as app:
            await app.engine.observe(self.access, self.space, rows)
            app.engine.recall_strategy.retrievers = (FixedRank(),)
            hits = await app.engine.recall(self.access, "cat dog", 100, limit=3)
            self.assertEqual([hit.ref for hit in hits], [rows[i].ref for i in (0, 1, 3)])
            allowed = frozenset(row.ref for row in rows[1:])
            hits = await app.engine.recall(self.access, "cat dog", 100, limit=2, allowed_refs=allowed)
            self.assertEqual([hit.ref for hit in hits], [rows[i].ref for i in (1, 2)])

    async def test_retained_neighbors_keep_the_original_prefix_and_respect_scope(self):
        from best_memory import RecallTrace

        config = {"bindings": {
            "context": {"plugin_id": "retained_neighbor.compose", "options": {"retain_percent": 50},
                        "dependencies": {"store": "store"}},
            "recall": {"dependencies": {"composer": "context"}},
        }}
        rows = [
            replace(self.source(str(i), "cat" + " dog" * i),
                    locator={"session": session, "ordinal": ordinal})
            for i, (session, ordinal) in enumerate(
                (("thread", 0), ("other", 1), ("other", 8), ("other", 20), ("thread", 1), ("thread", 1))
            )
        ]
        async with BestMemory(config, environ={}) as app:
            await app.engine.observe(self.access, self.space, rows[:-1])
            trace = RecallTrace(composition=True)
            hits = await app.engine.recall(self.access, "cat", 100, limit=4, overhead=lambda item, i: i + 1, trace=trace)
            self.assertEqual([hit.ref for hit in hits], [rows[i].ref for i in (0, 1, 4, 2)])
            neighbor = [row for row in trace.composition if row.input_rank == 5]
            self.assertEqual(
                [(row.attempt, row.rank, row.reason, row.delivered) for row in neighbor],
                [(1, 5, "item_limit", True), (2, 3, "selected", True)],
            )
            allowed = frozenset(row.ref for row in rows[:4])
            hits = await app.engine.recall(self.access, "cat", 100, limit=4, allowed_refs=allowed)
            self.assertEqual([hit.ref for hit in hits], [row.ref for row in rows[:4]])
            await app.engine.observe(self.access, self.space, rows[-1:])
            hits = await app.engine.recall(self.access, "cat", 100, limit=4)
            self.assertEqual([hit.ref for hit in hits], [row.ref for row in rows[:4]])

    async def test_retained_neighbors_use_the_configured_composer_for_prefix_and_tail(self):
        from best_memory import Evidence
        from best_memory.models import utcnow
        from best_memory.recall_session import RecallRequest

        config = {"bindings": {
            "select": {"plugin_id": "budget.compose", "options": {"layer_limits": {"episode": 0}}},
            "context": {"plugin_id": "retained_neighbor.compose", "options": {"retain_percent": 50},
                        "dependencies": {"store": "store", "delegate": "select"}},
            "recall": {"dependencies": {"composer": "context"}},
        }}
        bodies = [replace(self.source(name, name), locator={"session": session, "ordinal": ordinal})
                  for name, session, ordinal in (("anchor", "a", 0), ("unrelated", "b", 0), ("neighbor", "a", 1))]
        omitted = Evidence(MemoryRef(self.space, "episode", 1), "summary", "", "u", "u", None, 2.0,
                           layer="episode")
        async with BestMemory(config, environ={}) as app:
            await app.engine.observe(self.access, self.space, bodies)
            ranked = [omitted] + [await app.engine.read_evidence(self.access, row.ref) for row in bodies]
            request = RecallRequest(self.access, "topic", 40, 2, None, utcnow(), False, ())
            selected = await app.engine.recall_strategy.composer.compose(request, ranked)
            self.assertEqual([item.ref for item in selected], [bodies[0].ref, bodies[2].ref])

    async def test_retained_interactions_only_complete_visible_replies_without_losing_existing_pairs(self):
        from best_memory import Candidate
        from best_memory.ports import Retriever

        rows = [
            replace(self.source(key, "cat " + key), locator={"session": "run", "ordinal": ordinal, **metadata})
            for key, ordinal, metadata in (
                ("export", 0, {"pair_id": "export", "pair_role": "request"}),
                ("unrelated", 1, {}),
                ("read", 4, {"pair_id": "read", "pair_role": "request"}),
                ("read-result", 5, {"pair_id": "read", "pair_role": "response"}),
                ("export-result", 3, {"pair_id": "export", "pair_role": "response",
                                      "request_ref": {"source_id": "export", "source_version": "1"}}),
            )
        ]

        class FixedRank(Retriever):
            async def search(self, access, query, limit):
                return [Candidate(row.ref, 1.0, "fixed") for row in rows[:limit]]

        config = {"bindings": {
            "select": {"plugin_id": "budget.compose"},
            "context": {"plugin_id": "retained_neighbor.compose",
                        "options": {"retain_percent": 50, "interaction_only": True},
                        "dependencies": {"store": "store", "delegate": "select"}},
            "recall": {"dependencies": {"composer": "context"}},
        }}
        async with BestMemory(config, environ={}) as app:
            await app.engine.observe(self.access, self.space, rows)
            app.engine.recall_strategy.retrievers = (FixedRank(),)
            hits = await app.engine.recall(self.access, "cat", 100, limit=2)
            self.assertEqual([item.ref for item in hits], [rows[0].ref, rows[-1].ref])
            hits = await app.engine.recall(self.access, "cat", 100, limit=2,
                                           allowed_refs=frozenset(row.ref for row in rows[:-1]))
            self.assertEqual([item.ref for item in hits], [row.ref for row in rows[:2]])
            hits = await app.engine.recall(self.access, "cat", 100, limit=4)
            self.assertEqual([item.ref for item in hits], [row.ref for row in rows[:4]])

    async def test_adjacent_speakers_use_only_unambiguous_visible_turns(self):
        from best_memory import Candidate
        from best_memory.ports import Retriever

        rows = [
            replace(self.source(key, key), speaker=role, locator={"session": session, "ordinal": ordinal})
            for key, role, session, ordinal in (
                ("prompt", "user", "run", 5),
                ("foreign", "assistant", "other", 6),
                ("too-late", "assistant", "run", 8),
                ("reply", "assistant", "run", 6),
                ("conflict", "user", "run", 6),
            )
        ]

        class FixedRank(Retriever):
            async def search(self, access, query, limit):
                return [Candidate(row.ref, 1.0, "fixed") for row in rows[:limit]]

        config = {"bindings": {
            "context": {"plugin_id": "retained_neighbor.compose",
                        "options": {"retain_percent": 50, "adjacent_speakers": ["user", "assistant"]},
                        "dependencies": {"store": "store"}},
            "recall": {"dependencies": {"composer": "context"}},
        }}
        async with BestMemory(config, environ={}) as app:
            await app.engine.observe(self.access, self.space, rows[:-1])
            app.engine.recall_strategy.retrievers = (FixedRank(),)
            hits = await app.engine.recall(self.access, "topic", 100, limit=2)
            self.assertEqual([item.ref for item in hits], [rows[0].ref, rows[3].ref])
            hits = await app.engine.recall(self.access, "topic", 100, limit=2,
                                           allowed_refs=frozenset(row.ref for row in rows[:3]))
            self.assertEqual([item.ref for item in hits], [row.ref for row in rows[:2]])
            await app.engine.observe(self.access, self.space, rows[-1:])
            hits = await app.engine.recall(self.access, "topic", 100, limit=2)
            self.assertEqual([item.ref for item in hits], [row.ref for row in rows[:2]])

    async def test_adjacent_swap_spends_the_budget_without_losing_other_turns(self):
        from best_memory import Candidate, RecallTrace
        from best_memory.ports import Retriever

        rows = [
            replace(self.source(key, body), speaker=role, locator={"session": session, "ordinal": ordinal})
            for key, body, role, session, ordinal in (
                ("prompt", "ab", "user", "new", 1),
                ("previous", "cd", "user", "old", 1),
                ("previous-reply", "ef", "assistant", "old", 2),
                ("independent", "ghijk", "operator", "other", 1),
                ("reply", "lmnop", "assistant", "new", 2),
            )
        ]

        class FixedRank(Retriever):
            async def search(self, access, query, limit):
                return [Candidate(row.ref, 1.0, "fixed") for row in rows[:limit]]

        config = {"bindings": {
            "select": {"plugin_id": "budget.compose"},
            "context": {"plugin_id": "adjacent_swap.compose",
                        "dependencies": {"store": "store", "delegate": "select"}},
            "recall": {"dependencies": {"composer": "context"}},
        }}
        async with BestMemory(config, environ={}) as app:
            await app.engine.observe(self.access, self.space, rows)
            app.engine.recall_strategy.retrievers = (FixedRank(),)
            trace = RecallTrace(composition=True)
            hits = await app.engine.recall(self.access, "topic", 11, limit=5, trace=trace)
            self.assertEqual([item.ref for item in hits], [rows[i].ref for i in (0, 4, 1, 2)])
            reply = [row for row in trace.composition if row.input_rank == 5]
            self.assertEqual([(row.reason, row.delivered) for row in reply],
                             [("character_budget", True), ("selected", True)])
            hits = await app.engine.recall(
                self.access, "topic", 11, limit=5, overhead=lambda item, _: int(item.ref == rows[4].ref),
            )
            self.assertEqual([item.ref for item in hits], [row.ref for row in rows[:4]])
            hits = await app.engine.recall(
                self.access, "topic", 11, limit=5, allowed_refs=frozenset(row.ref for row in rows[:-1]),
            )
            self.assertEqual([item.ref for item in hits], [row.ref for row in rows[:4]])

    async def test_speaker_pair_rank_competes_for_budget_with_only_visible_sources(self):
        from best_memory import Candidate
        from best_memory.ports import Retriever

        rows = tuple(
            replace(self.source(key, body), speaker=role, locator={"session": session, "ordinal": ordinal})
            for key, body, role, session, ordinal in (
                ("long", "unaffordable record", "operator", "other", 0),
                ("prompt", "plan", "user", "thread", 0),
                ("independent", "note", "operator", "other", 1),
                ("reply", "done", "assistant", "thread", 1),
            )
        )

        class FixedRanking(Retriever):
            async def search(self, access, query, limit):
                return tuple(Candidate(row.ref, 1.0, "fixed") for row in rows[:limit])

        config = {"bindings": {
            "select": {"plugin_id": "budget.compose"},
            "paired": {"plugin_id": "speaker_pair_rank.compose",
                       "dependencies": {"store": "store", "delegate": "select"}},
            "recall": {"dependencies": {"composer": "paired"}},
        }}
        async with BestMemory(config, environ={}) as app:
            await app.engine.observe(self.access, self.space, rows)
            app.engine.recall_strategy.retrievers = (FixedRanking(),)
            hits = await app.engine.recall(self.access, "topic", 8)
            self.assertEqual([item.ref for item in hits], [rows[1].ref, rows[3].ref])
            self.assertEqual([item.text for item in hits], ["plan", "done"])
            hits = await app.engine.recall(self.access, "topic", 8,
                                           allowed_refs=frozenset(row.ref for row in rows[:-1]))
            self.assertEqual([item.ref for item in hits], [rows[1].ref, rows[2].ref])

    async def test_atomic_speaker_pair_budget_skips_both_members_and_preserves_later_evidence(self):
        from best_memory import Candidate
        from best_memory.ports import Retriever

        prompt, reply, independent = [
            replace(self.source(key, body), speaker=role, locator={"session": session, "ordinal": ordinal})
            for key, body, role, session, ordinal in (
                ("request", "plan", "user", "thread", 0),
                ("reply", "done", "assistant", "thread", 1),
                ("independent", "note", "user", "other", 0),
            )
        ]

        class FixedRanking(Retriever):
            async def search(self, access, query, limit):
                return tuple(Candidate(row.ref, 1.0, "fixed") for row in (prompt, reply, independent)[:limit])

        config = {"bindings": {
            "paired": {"plugin_id": "atomic_speaker_pair.compose", "dependencies": {"store": "store"}},
            "recall": {"dependencies": {"composer": "paired"}},
        }}
        async with BestMemory(config, environ={}) as app:
            await app.engine.observe(self.access, self.space, [prompt, reply, independent])
            app.engine.recall_strategy.retrievers = (FixedRanking(),)
            complete = await app.engine.recall(self.access, "topic", 9, limit=2, overhead=lambda item, i: i)
            refs = (prompt.ref, reply.ref)
            self.assertEqual(tuple(item.ref for item in complete), refs)
            self.assertEqual([item.delivery_group for item in complete], [refs, refs])

            for budget, limit in ((8, 2), (9, 1)):
                with self.subTest(budget=budget, limit=limit):
                    retained = await app.engine.recall(
                        self.access, "topic", budget, limit=limit, overhead=lambda item, i: i,
                    )
                    self.assertEqual([item.ref for item in retained], [independent.ref])
                    self.assertFalse(retained[0].delivery_group)

            scoped = await app.engine.recall(
                self.access, "topic", 9, limit=2, allowed_refs=frozenset({prompt.ref, independent.ref}),
            )
            self.assertEqual([item.ref for item in scoped], [prompt.ref, independent.ref])
            self.assertTrue(all(not item.delivery_group for item in scoped))

    async def test_session_composer_preserves_selected_sources_when_position_cost_changes(self):
        config = {"bindings": {
            "select": {"plugin_id": "budget.compose"},
            "series": {"plugin_id": "session.compose", "dependencies": {"store": "store", "delegate": "select"}},
            "recall": {"dependencies": {"composer": "series"}},
        }}
        async with BestMemory(config, environ={}) as app:
            recent, early, outside = [
                replace(self.source(key, text), locator={"session": "thread", "ordinal": n})
                for key, text, n in [("recent", "cat cat", 2), ("early", "cat dog", 1), ("other", "cat dog fox", 0)]
            ]
            await app.engine.observe(self.access, self.space, [recent, early, outside])
            ordered = await app.engine.recall(self.access, "cat", 14, limit=2)
            self.assertEqual([item.ref for item in ordered], [early.ref, recent.ref])
            original = await app.engine.recall(
                self.access, "cat", 14, limit=2,
                overhead=lambda item, i: int(i == 1 and item.ref == recent.ref),
            )
            self.assertEqual([item.ref for item in original], [recent.ref, early.ref])
            ambiguous = replace(self.source("duplicate", "cat dog bat"), locator=early.locator)
            await app.engine.observe(self.access, self.space, [ambiguous])
            selected = await app.engine.recall(
                self.access, "cat", 50, limit=3, allowed_refs=frozenset({recent.ref, early.ref, ambiguous.ref})
            )
            self.assertEqual(selected[0].ref, recent.ref)

    async def test_session_composer_reorders_only_projected_sources_in_their_slots(self):
        from best_memory import Candidate, Evidence, TextSpan
        from best_memory.plugins.retrieval.composition import EvidenceComposer
        from best_memory.plugins.retrieval.session import SessionComposer, SessionConfig
        from best_memory.ports import Retriever
        from best_memory.recall_session import RecallRequest

        late, whole, early, unresolved = [
            replace(self.source(key, f"{key} detail"), locator=locator)
            for key, locator in (
                ("late", {"session": "thread", "ordinal": 3}),
                ("whole", {"session": "thread", "ordinal": 0}),
                ("early", {"session": "thread", "ordinal": 1}),
                ("unresolved", {"session": "thread"}),
            )
        ]

        class MixedRank(Retriever):
            async def search(self, access, query, limit):
                return (
                    Candidate(late.ref, 4.0, "fixed", (TextSpan(0, 4),)),
                    Candidate(whole.ref, 3.0, "fixed"),
                    Candidate(early.ref, 2.0, "fixed", (TextSpan(0, 5),)),
                    Candidate(unresolved.ref, 1.0, "fixed"),
                )

        config = {"bindings": {
            "select": {"plugin_id": "budget.compose"},
            "series": {"plugin_id": "session.compose", "options": {"projected_sources_only": True},
                       "dependencies": {"store": "store", "delegate": "select"}},
            "recall": {"dependencies": {"composer": "series"}},
        }}
        async with BestMemory(config, environ={}) as app:
            await app.engine.observe(self.access, self.space, [late, whole, early, unresolved])
            app.engine.recall_strategy.retrievers = (MixedRank(),)
            allowed = frozenset({late.ref, whole.ref, early.ref})
            ordered = await app.engine.recall(self.access, "detail", 100, allowed_refs=allowed)
            self.assertEqual([h.ref for h in ordered], [early.ref, whole.ref, late.ref])
            self.assertEqual([h.text for h in ordered], ["early", whole.text, "late"])
            ambiguous = await app.engine.recall(self.access, "detail", 100)
            self.assertEqual([h.ref for h in ambiguous], [late.ref, whole.ref, early.ref, unresolved.ref])

            class KeepSelection(EvidenceComposer):
                async def compose(self, request, ranked):
                    return ranked

            middle = replace(self.source("middle", "middle detail"), locator={"session": "thread", "ordinal": 2})
            await app.engine.observe(self.access, self.space, [middle])
            pair = (late.ref, early.ref)
            selection = (
                replace(ordered[2], delivery_group=pair),
                replace(ordered[0], delivery_group=pair),
                ordered[1],
                Evidence(middle.ref, "middle", "", "", "", None, 0.0, spans=(TextSpan(0, 6),)),
            )
            composer = SessionComposer(
                app.engine.store, KeepSelection(), config=SessionConfig(projected_sources_only=True),
            )
            request = RecallRequest(self.access, "detail", 100, 4, None, datetime.now(UTC), False, ())
            # 若把双片段组挪到单条摘录的位置，完整消息的绝对槽位就会改变。
            self.assertEqual(await composer.compose(request, selection), selection)

    async def test_contiguous_delivery_moves_only_complete_visible_runs_and_rechecks_cost(self):
        config = {"bindings": {
            "select": {"plugin_id": "budget.compose"},
            "series": {"plugin_id": "session.compose", "options": {"group_adjacent": True},
                       "dependencies": {"store": "store", "delegate": "select"}},
            "recall": {"dependencies": {"composer": "series"}},
        }}
        rows = [replace(self.source(str(i), "cat" + " dog" * i), locator={"session": session, "ordinal": n})
                for i, (session, n) in enumerate([("a", 4), ("b", 2), ("a", 2), ("a", 3), ("a", 0), ("b", 1)])]
        async with BestMemory(config, environ={}) as app:
            await app.engine.observe(self.access, self.space, rows)
            for allowed, expected in ((None, (2, 3, 0, 5, 1, 4)),
                                      (frozenset(r.ref for r in rows if r != rows[3]), (0, 5, 1, 2, 4))):
                hits = await app.engine.recall(self.access, "cat", 100, limit=6, allowed_refs=allowed)
                self.assertEqual([h.ref for h in hits], [rows[i].ref for i in expected])
            hits = await app.engine.recall(self.access, "cat", sum(len(r.text) for r in rows), limit=6,
                                           overhead=lambda item, i: int(i == 0 and item.ref == rows[2].ref))
            self.assertEqual([h.ref for h in hits], [r.ref for r in rows])

    async def test_timeline_composer_uses_event_time_then_session_order(self):
        config = {"bindings": {
            "select": {"plugin_id": "budget.compose"},
            "series": {"plugin_id": "session.compose", "options": {"order_by_time": True},
                       "dependencies": {"store": "store", "delegate": "select"}},
            "recall": {"dependencies": {"composer": "series"}},
        }}
        first = datetime(2025, 1, 2, tzinfo=UTC)
        later = datetime(2025, 1, 3, tzinfo=UTC)
        recent, reply, unknown, request = [
            replace(self.source(key, "cat" + " dog" * i), occurred_at=at,
                    locator={"session": session, "ordinal": n})
            for i, (key, at, session, n) in enumerate((
                ("recent", later, "late", 0), ("reply", first, "early", 8),
                ("unknown", None, "undated", 0), ("request", first, "early", 7),
            ))
        ]
        async with BestMemory(config, environ={}) as app:
            await app.engine.observe(self.access, self.space, [recent, reply, unknown, request])
            hits = await app.engine.recall(self.access, "cat", 100, limit=4)
            self.assertEqual([h.ref for h in hits], [s.ref for s in (request, reply, recent, unknown)])

    async def test_incomplete_session_does_not_reorder_across_a_missing_position(self):
        config = {"bindings": {
            "select": {"plugin_id": "budget.compose"},
            "series": {"plugin_id": "session.compose", "dependencies": {"store": "store", "delegate": "select"}},
            "recall": {"dependencies": {"composer": "series"}},
        }}
        sources = [replace(self.source(str(i), "cat " + "dog " * i), locator=locator)
                   for i, locator in enumerate((
                       {"session": "a", "ordinal": 3}, {"session": "b", "ordinal": 3},
                       {"session": "a"}, {"session": "b", "ordinal": 1}, {"session": "a", "ordinal": 1},
                   ))]
        async with BestMemory(config, environ={}) as app:
            await app.engine.observe(self.access, self.space, sources)
            hits = await app.engine.recall(self.access, "cat", 500, limit=5)
            self.assertEqual([item.ref for item in hits], [sources[i].ref for i in (0, 3, 2, 1, 4)])
            # 范围外的消息不能影响本次选材顺序。
            allowed = frozenset(sources[i].ref for i in (0, 4))
            hits = await app.engine.recall(self.access, "cat", 500, limit=5, allowed_refs=allowed)
            self.assertEqual([item.ref for item in hits], [sources[4].ref, sources[0].ref])

    async def test_overview_samples_visible_sources_and_preserves_distant_ranges(self):
        from best_memory import TextSpan

        config = {"bindings": {
            "search": {"plugin_id": "overview.ordered", "dependencies": {"store": "store"},
                       "options": {"span_chars": 3}},
            "spans": {"plugin_id": "coverage.spans"},
            "recall": {"options": {"candidate_multiplier": 1}, "dependencies": {"span_selector": "spans"}},
        }}
        async with BestMemory(config, environ={}) as app:
            rows = [replace(self.source(str(i), f"{i}ab---middle---yz{i}"),
                            locator={"session": "notes", "ordinal": i}) for i in range(6)]
            await app.engine.observe(self.access, self.space, rows[::-1])
            visible = frozenset(row.ref for row in rows[1:])
            hits = await app.engine.recall(self.access, "overview", 27, limit=3, allowed_refs=visible)
            self.assertEqual([item.ref for item in hits], [rows[i].ref for i in (1, 3, 5)])
            for item in hits:
                self.assertEqual(item.spans, (TextSpan(0, 3), TextSpan(15, 18)))
            self.assertEqual(await app.engine.recall(self.access, "overview", 27, allowed_refs=frozenset()), ())

    async def test_fixed_candidate_limit_keeps_later_match_for_single_evidence_request(self):
        from best_memory import Candidate, builtin_registry
        from best_memory.ports import Ranker, Retriever
        from best_memory.runtime import EmptyConfig

        rows = [self.source(str(i), text) for i, text in enumerate(("Invoice notes", "Invoice ledger"))]

        class Search(Retriever):
            async def search(self, access, query, limit):
                return [Candidate(row.ref, 2 - i, "test") for i, row in enumerate(rows[:limit])]

        class PreferLedger(Ranker):
            async def rank(self, query, candidates, budget):
                return sorted(candidates, key=lambda item: "ledger" not in item.text)

        registry = builtin_registry()
        registry.add("test.search", "retriever", EmptyConfig, lambda cfg: Search())
        registry.add("test.rank", "ranker", EmptyConfig, lambda cfg: PreferLedger())
        for options, expected in (({"candidate_multiplier": 1}, rows[0]),
                                  ({"candidate_multiplier": 1, "candidate_limit": 2}, rows[1])):
            config = {"bindings": {
                "query_search": {"plugin_id": "test.search"},
                "ranker": {"plugin_id": "test.rank"},
                "recall": {"options": options, "dependencies": {"retrievers": ["query_search"], "ranker": "ranker"}},
            }}
            async with BestMemory(config, registry, environ={}) as app:
                await app.engine.observe(self.access, self.space, rows)
                hit, = await app.engine.recall(self.access, "invoice", 100, limit=1)
                self.assertEqual(hit.ref, expected.ref)

    async def test_passage_hops_follow_new_terms_within_one_shared_limit(self):
        source = self.source("route", "atlas cobalt\ncobalt jade\njade amber\namber pearl\nquartz")
        for hops, expected in [(1, "cobalt jade"), (2, "jade amber"), (4, "jade amber")]:
            config = {"bindings": {
                "links": {"plugin_id": "linked.passages", "options": {"anchors": 1, "links": 2, "hops": hops}},
                "recall": {"dependencies": {"passage_filters": ["links"]}},
            }}
            async with BestMemory(config, environ={}) as app:
                await app.engine.observe(self.access, self.space, [source])
                hit, = await app.engine.recall(self.access, "atlas", 1024)
                self.assertEqual([source.text[s.start_char:s.end_char] for s in hit.spans][-1], expected)

    async def test_link_scores_choose_between_reachable_passages_only(self):
        from best_memory import builtin_registry
        from best_memory.ports import EmbeddingModel
        from best_memory.runtime import EmptyConfig

        class Encoder(EmbeddingModel):
            """模拟查询的语义别名，记录真正送入宿主模型的片段。"""

            def __init__(self):
                self.inputs = []

            async def embed_query(self, text):
                return (1.0, 0.0)

            async def embed(self, texts):
                self.inputs.extend(texts)
                return [(1.0, 0.0) if "port" in t else (0.0, 1.0) for t in texts]

        encoder = Encoder()
        registry = builtin_registry()
        registry.add("host.encoder", "embedding", EmptyConfig, lambda cfg: encoder)
        config = {"bindings": {
            "encoder": {"plugin_id": "host.encoder"},
            "score": {"plugin_id": "embedding.scorer", "dependencies": {"embedding": "encoder"}},
            "links": {"plugin_id": "linked.passages", "options": {"anchors": 1, "links": 1},
                      "dependencies": {"link_scorer": "score"}},
            "recall": {"dependencies": {"passage_filters": ["links"]}},
        }}
        source = self.source("a", "atlas cobalt\ncobalt north\ncobalt port\nprivate port")
        hidden = self.source("b", "atlas cobalt\ncobalt port hidden")
        async with BestMemory(config, registry, environ={}) as app:
            await app.engine.observe(self.access, self.space, [source, hidden])
            hit, = await app.engine.recall(self.access, "atlas", 100, allowed_refs=frozenset({source.ref}))
            self.assertCountEqual(encoder.inputs, ["cobalt north", "cobalt port"])
            self.assertEqual([source.text[s.start_char:s.end_char] for s in hit.spans],
                             ["atlas cobalt", "cobalt port"])

    async def test_link_coverage_can_share_a_fixed_budget_across_topics(self):
        source = self.source("topics", "atlas azure violet\nazure port\nazure dock\nviolet market east\nviolet market west")
        for diversify, expected in [(False, "azure dock"), (True, "violet market east")]:
            config = {"bindings": {
                "links": {"plugin_id": "linked.passages",
                          "options": {"anchors": 1, "links": 2, "diversify_links": diversify}},
                "recall": {"dependencies": {"passage_filters": ["links"]}},
            }}
            async with BestMemory(config, environ={}) as app:
                await app.engine.observe(self.access, self.space, [source])
                hit, = await app.engine.recall(self.access, "atlas", 1024)
                parts = [source.text[s.start_char:s.end_char] for s in hit.spans]
                self.assertEqual(parts, ["atlas azure violet", "azure port", expected])

    async def test_expansion_seeds_restrict_links_without_removing_direct_hits(self):
        from best_memory import TextSpan, builtin_registry
        from best_memory.ports import PassageFilter
        from best_memory.runtime import EmptyConfig

        class SelectSeed(PassageFilter):
            """按宿主条件只沿第二个主题继续检索。"""

            async def select(self, query, passages):
                self.offered = [p.text for chunks in passages.values() for p in chunks]
                return self.choice

        source = self.source("branches", "atlas red\natlas blue\nred north\nblue south")
        policy = SelectSeed()
        registry = builtin_registry()
        registry.add("host.seeds", "passage_filter", EmptyConfig, lambda cfg: policy)
        config = {"bindings": {
            "seed": {"plugin_id": "host.seeds"},
            "links": {"plugin_id": "linked.passages", "options": {"anchors": 2, "links": 2},
                      "dependencies": {"anchor_filter": "seed"}},
            "recall": {"dependencies": {"passage_filters": ["links"]}},
        }}
        async with BestMemory(config, registry, environ={}) as app:
            await app.engine.observe(self.access, self.space, [source])

            async def read(choice):
                policy.choice = choice
                hit, = await app.engine.recall(self.access, "atlas", 500)
                return [source.text[s.start_char:s.end_char] for s in hit.spans]

            direct = ["atlas red", "atlas blue"]
            self.assertEqual(await read({source.ref: (TextSpan(10, 20),)}), [*direct, "blue south"])
            self.assertEqual(policy.offered, direct)
            self.assertEqual(await read({}), direct)
            self.assertEqual(await read(None), [*direct, "red north", "blue south"])
            with self.assertRaises(ValueError):
                await read({source.ref: (TextSpan(21, 30),)})

    async def test_ordered_pairs_distinguish_the_same_words_in_different_routes(self):
        from best_memory.plugins.retrieval.passages import BigramFeatures

        source = self.source("routes", "route oak elm\nelm oak north\noak elm south")
        config = {"bindings": {
            "pairs": {"plugin_id": "bigram.features"},
            "links": {"plugin_id": "linked.passages", "options": {"anchors": 1, "links": 1},
                      "dependencies": {"features": "pairs"}},
            "recall": {"dependencies": {"passage_filters": ["links"]}},
        }}
        async with BestMemory(config, environ={}) as app:
            await app.engine.observe(self.access, self.space, [source])
            hit, = await app.engine.recall(self.access, "route", 500)
            self.assertEqual([source.text[s.start_char:s.end_char] for s in hit.spans],
                             ["route oak elm", "oak elm south"])
        features = BigramFeatures().extract("杭州，南站\n北站")
        self.assertIn("杭 州", features)
        self.assertTrue(features.isdisjoint({"州 南", "站 北"}))

    async def test_support_uses_only_offered_chunks_and_non_query_anchor_terms(self):
        from best_memory import TextSpan, builtin_registry
        from best_memory.ports import PassageFilter
        from best_memory.runtime import EmptyConfig

        class Topic(PassageFilter):
            """只选第一个主题，重复的选择不能增加补充名额。"""

            async def select(self, query, passages):
                return self.result

        topic = Topic()
        registry = builtin_registry()
        registry.add("host.topic", "passage_filter", EmptyConfig, lambda cfg: topic)
        config = {"bindings": {
            "choice": {"plugin_id": "host.topic"},
            "pool": {"plugin_id": "linked.passages", "options": {"anchors": 2, "links": 3}},
            "support": {"plugin_id": "support.passages", "dependencies": {"anchor_filter": "choice"}},
            "recall": {"dependencies": {"passage_filters": ["pool", "support"]}},
        }}
        row = self.source("route", "atlas blue\natlas red\nblue north\nblue south coast")
        async with BestMemory(config, registry, environ={}) as app:
            await app.engine.observe(self.access, self.space, [row])
            topic.result = {row.ref: (TextSpan(0, 10),) * 2}
            hit, = await app.engine.recall(self.access, "atlas", 500)
            self.assertEqual([row.text[p.start_char:p.end_char] for p in hit.spans], ["atlas blue", "blue north"])
            topic.result = {}
            self.assertEqual(await app.engine.recall(self.access, "atlas", 500), ())
            topic.result = {row.ref: (TextSpan(0, 5),)}
            with self.assertRaisesRegex(ValueError, "offered anchor"):
                await app.engine.recall(self.access, "atlas", 500)

    async def test_support_review_cannot_reintroduce_a_discarded_passage(self):
        from best_memory import TextSpan, builtin_registry
        from best_memory.ports import PassageFilter
        from best_memory.runtime import EmptyConfig

        class Choice(PassageFilter):
            """记录实际收到的原文，模拟宿主的两次独立选择。"""

            async def select(self, query, passages):
                self.seen = [p.text for parts in passages.values() for p in parts]
                return self.result

        first, review = Choice(), Choice()
        registry = builtin_registry()
        registry.add("host.first", "passage_filter", EmptyConfig, lambda cfg: first)
        registry.add("host.review", "passage_filter", EmptyConfig, lambda cfg: review)
        config = {"bindings": {
            "first": {"plugin_id": "host.first"},
            "review": {"plugin_id": "host.review"},
            "pool": {"plugin_id": "linked.passages", "options": {"anchors": 2, "links": 3}},
            "support": {"plugin_id": "support.passages", "options": {"extra_per_anchor": 2},
                        "dependencies": {"anchor_filter": "first", "review_filter": "review"}},
            "recall": {"dependencies": {"passage_filters": ["pool", "support"]}},
        }}
        row = self.source("route", "atlas blue\natlas red\nblue north\nblue south coast")
        first.result = {row.ref: (TextSpan(0, 10),)}
        async with BestMemory(config, registry, environ={}) as app:
            await app.engine.observe(self.access, self.space, [row])
            review.result = {row.ref: (TextSpan(32, len(row.text)),)}
            hit, = await app.engine.recall(self.access, "atlas", 500)
            self.assertEqual(review.seen, ["atlas blue", "blue north", "blue south coast"])
            self.assertEqual(hit.spans, review.result[row.ref])
            review.result = None
            hit, = await app.engine.recall(self.access, "atlas", 500)
            self.assertEqual(hit.spans, first.result[row.ref])
            review.result = {}
            self.assertEqual(await app.engine.recall(self.access, "atlas", 500), ())
            self.assertIn("atlas red", first.seen)
            review.result = {row.ref: (TextSpan(11, 20),)}
            with self.assertRaisesRegex(ValueError, "offered anchor"):
                await app.engine.recall(self.access, "atlas", 500)

        config["bindings"]["support"]["options"]["review_scope"] = "additions"
        async with BestMemory(config, registry, environ={}) as app:
            await app.engine.observe(self.access, self.space, [row])
            review.result = {row.ref: (TextSpan(32, len(row.text)),)}
            hit, = await app.engine.recall(self.access, "atlas", 500)
            self.assertEqual(hit.spans, first.result[row.ref] + review.result[row.ref])
            review.result = {}
            hit, = await app.engine.recall(self.access, "atlas", 500)
            self.assertEqual(hit.spans, first.result[row.ref])

    async def test_link_feedback_uses_only_offered_seeds_for_one_new_hop(self):
        from best_memory import TextSpan, builtin_registry
        from best_memory.ports import PassageFilter
        from best_memory.runtime import EmptyConfig

        class Feedback(PassageFilter):
            """只确认实际收到的路径，模拟选择器放弃、选空及越界。"""

            async def select(self, query, passages):
                self.offered = [p.text for group in passages.values() for p in group]
                return self.result

        policy = Feedback()
        registry = builtin_registry()
        registry.add("host.feedback", "passage_filter", EmptyConfig, lambda cfg: policy)
        config = {"bindings": {
            "feedback": {"plugin_id": "host.feedback"},
            "links": {"plugin_id": "linked.passages", "options": {"anchors": 1, "links": 2},
                      "dependencies": {"feedback_filter": "feedback"}},
            "recall": {"dependencies": {"passage_filters": ["links"]}},
        }}
        row = self.source("path", "atlas red\nred blue\nblue ocean\nocean tide")
        async with BestMemory(config, registry=registry, environ={}) as app:
            await app.engine.observe(self.access, self.space, [row])
            policy.result = None
            initial, = await app.engine.recall(self.access, "atlas", 500)
            self.assertEqual(policy.offered, ["atlas red", "red blue"])
            self.assertEqual(len(initial.spans), 2)
            policy.result = {row.ref: initial.spans}
            hit, = await app.engine.recall(self.access, "atlas", 500)
            self.assertEqual([row.text[p.start_char:p.end_char] for p in hit.spans],
                             ["atlas red", "red blue", "blue ocean"])
            policy.result = {row.ref: (TextSpan(19, 29),)}
            with self.assertRaisesRegex(ValueError, "offered anchor"):
                await app.engine.recall(self.access, "atlas", 500)
            policy.result = {}
            self.assertEqual(await app.engine.recall(self.access, "atlas", 500), ())

    async def test_model_passage_batches_validate_local_choices_before_delivery(self):
        import json
        from best_memory.models import TextChunk
        from unittest.mock import patch
        from best_memory.plugins.retrieval.passages import InvalidPassageSelection, ModelPassageConfig, ModelPassageFilter
        from best_memory.ports import Model

        class Pick(Model):
            """按实际收到的输入记录批次。"""

            def __init__(self):
                self.calls = []

            async def complete(self, system, prompt):
                self.calls.append(prompt)
                return json.dumps({"ids": [json.loads(prompt)["passages"][0]["id"]]})

            async def complete_json(self, system, prompt, *, schema):
                options = schema["properties"]["ids"]
                self.bounds = (options["items"]["minimum"], options["items"]["maximum"], options["maxItems"])
                return await super().complete_json(system, prompt, schema=schema)

        model = Pick()
        ref = self.source("entry", "text").ref
        chunks = tuple(TextChunk(i * 25, i * 25 + 20, '云"\\n' * 5) for i in range(3))
        policy = ModelPassageFilter(ModelPassageConfig(max_chars=90, max_batches=2), model)
        self.assertIsNone(await policy.select("cloud", {ref: chunks}))
        self.assertFalse(model.calls)
        chosen = await policy.select("cloud", {ref: chunks[:2]})
        self.assertEqual([s.start_char for s in chosen[ref]], [0, 25])
        self.assertEqual(len(model.calls), 2)
        self.assertTrue(all(len(prompt) <= 90 for prompt in model.calls))
        self.assertEqual(model.bounds, (1, 1, 1))
        model.calls.clear()
        limited = ModelPassageFilter(ModelPassageConfig(max_items_per_batch=2), model)
        self.assertIsNone(await limited.select("cloud", {ref: chunks}))
        self.assertFalse(model.calls)
        split = ModelPassageFilter(ModelPassageConfig(max_items_per_batch=2, max_batches=2), model)
        chosen = await split.select("cloud", {ref: chunks})
        self.assertEqual([s.start_char for s in chosen[ref]], [0, 50])
        self.assertEqual(model.bounds, (2, 2, 1))
        with patch.object(model, "complete_json", return_value={"ids": [0, 0]}):
            with self.assertRaises(InvalidPassageSelection):
                await policy.select("cloud", {ref: chunks[:1]})

    async def test_planner_stops_on_repetition_and_respects_view(self):
        from best_memory import builtin_registry
        from best_memory.plugins.retrieval.planning import QueryPlanner
        from best_memory.runtime import EmptyConfig

        rounds = []
        graphs = []

        class Bridge(QueryPlanner):
            """用第一条命中找到相关实体。"""

            async def next_query(self, queries, graph):
                graphs.append(graph)
                rounds.append({e.ref for e in graph.nodes})
                return "Delta"

        registry = builtin_registry()
        registry.add("bridge", "planner", EmptyConfig, lambda cfg: Bridge())
        config = {"bindings": {
            "bridge": {"plugin_id": "bridge"},
            "recall": {"options": {"max_rounds": 4}, "dependencies": {"planner": "bridge"}},
        }}
        async with BestMemory(config, registry, environ={}) as runtime:
            a, b, c = self.source("a", "Atlas"), self.source("b", "Delta"), self.source("c", "Delta Delta")
            await runtime.engine.observe(self.access, self.space, [a, b, c])
            trace = RecallTrace()
            hits = await runtime.engine.recall(self.access, "Atlas", 100, trace=trace, allowed_refs=frozenset({a.ref, b.ref}))
            self.assertEqual([n for stage, n in trace.stages if stage == "resolved"], [1, 2])
            self.assertEqual(trace.stages[-1], ("delivered", len(hits)))
            self.assertEqual(rounds, [{a.ref}, {a.ref, b.ref}])
            self.assertEqual({e.ref for e in hits}, {a.ref, b.ref})
            fact = MemoryAtom(MemoryRef(self.space, "bridge", 1), "u", "Atlas", True, (a.ref, c.ref))
            await runtime.engine.publish(self.access, fact.revision("bridge"))
            await runtime.engine.recall(self.access, "Atlas", 100, allowed_refs=frozenset({a.ref, fact.ref}))
            self.assertEqual(graphs[-1].edges, ((fact.ref, a.ref),))
            self.assertEqual(next(n.sources for n in graphs[-1].nodes if n.ref == fact.ref), (a.ref,))

    async def test_planner_deadline_keeps_completed_authorized_retrieval_rounds(self):
        import asyncio

        from best_memory import builtin_registry
        from best_memory.plugins.retrieval.planning import QueryPlanner
        from best_memory.runtime import EmptyConfig

        a = self.source("atlas", "Atlas")
        b = self.source("delta", "Delta")
        private = self.source("restricted", "Delta Delta")
        called = []
        cancelled = asyncio.Event()

        class TimedPlanner(QueryPlanner):

            async def next_query(self, queries, graph):
                called.append({item.ref for item in graph.nodes})
                if len(queries) == 1:
                    return "Delta"
                try:
                    await asyncio.Event().wait()
                finally:
                    cancelled.set()

        registry = builtin_registry()
        registry.add("timed-plan", "planner", EmptyConfig, lambda cfg: TimedPlanner())
        config = {"bindings": {
            "plan": {"plugin_id": "timed-plan"},
            "recall": {"options": {"max_rounds": 3, "planner_timeout_seconds": 0.02},
                       "dependencies": {"planner": "plan"}},
        }}
        async with BestMemory(config, registry, environ={}) as runtime:
            await runtime.engine.observe(self.access, self.space, (a, b, private))
            trace = RecallTrace()
            items = await runtime.engine.recall(
                self.access, "Atlas", 100, allowed_refs=frozenset({a.ref, b.ref}), trace=trace,
            )
        self.assertEqual(called, [{a.ref}, {a.ref, b.ref}])
        self.assertEqual({item.ref for item in items}, {a.ref, b.ref})
        self.assertTrue(cancelled.is_set())
        self.assertIn(("planner_timed_out", 1), trace.stages)

    async def test_proximity_planner_follows_visible_links_without_crossing_gaps(self):
        from best_memory import Evidence, TextSpan
        from best_memory.plugins.retrieval.planning import EvidenceGraph, ProximityConfig, ProximityPlanner

        start = self.source("a", "Atlas Delta")
        middle = self.source("b", "Delta Orion")
        end = self.source("c", "Orion budget")
        hidden = self.source("d", "Delta excluded")
        config = {"bindings": {
            "plan": {"plugin_id": "proximity.planner", "options": {"max_terms": 1}},
            "recall": {"options": {"max_rounds": 3}, "dependencies": {"planner": "plan"}},
        }}
        async with BestMemory(config, environ={}) as app:
            await app.engine.observe(self.access, self.space, [start, middle, end, hidden])
            visible = frozenset({start.ref, middle.ref, end.ref})
            hits = await app.engine.recall(self.access, "Atlas", 100, allowed_refs=visible)
            self.assertEqual({item.ref for item in hits}, visible)

        node = Evidence(start.ref, "Atlas ... Delta", "", "", "", None, 1)
        graph = EvidenceGraph((node,), (), {node.ref: (TextSpan(0, 5), TextSpan(10, 15))})
        self.assertIsNone(await ProximityPlanner(ProximityConfig()).next_query(("Atlas",), graph))

    async def test_interleaved_rounds_skip_shared_hits_under_a_tight_limit(self):
        from best_memory import builtin_registry
        from best_memory.plugins.retrieval.planning import QueryPlanner
        from best_memory.runtime import EmptyConfig

        class Bridge(QueryPlanner):
            """根据首轮线索发起第二次检索。"""

            async def next_query(self, queries, graph):
                return "Delta"

        registry = builtin_registry()
        registry.add("bridge", "planner", EmptyConfig, lambda cfg: Bridge())
        config = {"bindings": {
            "bridge": {"plugin_id": "bridge"},
            "mix": {"plugin_id": "interleave.fusion"},
            "recall": {"options": {"max_rounds": 2},
                       "dependencies": {"planner": "bridge", "fusion": "mix"}},
        }}
        async with BestMemory(config, registry, environ={}) as runtime:
            shared = self.source("a", "Atlas Delta Atlas Delta")
            first = self.source("b", "Atlas project cost plan")
            second = self.source("c", "Delta budget owner team")
            hidden = self.source("d", "Delta " * 10)
            await runtime.engine.observe(self.access, self.space, [shared, first, second, hidden])
            allowed = frozenset({shared.ref, first.ref, second.ref})
            hits = await runtime.engine.recall(self.access, "Atlas", 100, limit=2, allowed_refs=allowed)
            self.assertEqual([item.ref for item in hits], [shared.ref, second.ref])

    async def test_planner_can_use_a_validated_match_after_the_body_prefix(self):
        import json

        from best_memory import Candidate, TextSpan
        from best_memory.plugins.retrieval.planning import MatchExcerpt, ModelPlanner, PlanningConfig, QueryExcerpt
        from best_memory.plugins.retrieval.pipeline import RecallPipeline
        from best_memory.ports import Model, Retriever

        anchor = self.source("a", "Padding " * 32 + "Bridge Delta")
        bridge = self.source("b", "Key found")
        hidden = self.source("c", "Bridge Hidden")

        class Channel(Retriever):
            """首轮只返回桥接词的原文区间。"""

            async def search(self, access, query, limit):
                if query == "Delta":
                    return [Candidate(bridge.ref, 1, "test")]
                span = TextSpan(256, 268)
                return [Candidate(item.ref, 1, "test", (span,)) for item in (anchor, hidden)]

        class PlannerModel(Model):
            """只根据实际收到的证据片段决定是否补查。"""

            def __init__(self, quote=None, *, fail=False):
                self.quote = quote
                self.fail = fail

            async def complete(self, system, prompt):
                if self.fail:
                    raise ConnectionError("Model transport disconnected")
                (excerpt,) = json.loads(prompt)["evidence"]
                if len(excerpt) != 12 or "Hidden" in excerpt:
                    raise AssertionError("Unexpected planner evidence")
                if self.quote is not None:
                    return json.dumps({"lookup": {"index": 0, "quote": self.quote}})
                return json.dumps({"query": "Delta" if excerpt == "Bridge Delta" else None})

        async with BestMemory(environ={}) as runtime:
            await runtime.engine.observe(self.access, self.space, [anchor, bridge, hidden])
            allowed = frozenset({anchor.ref, bridge.ref})
            for policy, expected in ((None, {anchor.ref}), (MatchExcerpt(), {anchor.ref, bridge.ref})):
                planner = ModelPlanner(PlanningConfig(item_chars=12), PlannerModel(), excerpt=policy)
                runtime.engine.recall_strategy = RecallPipeline([Channel()], planner=planner, max_rounds=2)
                hits = await runtime.engine.recall(self.access, "overview", 4000, allowed_refs=allowed)
                self.assertEqual({hit.ref for hit in hits}, expected)
            for quote, query, expected in (
                ("Delta", "overview", {anchor.ref, bridge.ref}),
                ("Hidden", "overview", {anchor.ref}),
                ("Delta", "Already asked about Delta", {anchor.ref}),
            ):
                planner = ModelPlanner(PlanningConfig(item_chars=12, grounded_query=True), PlannerModel(quote),
                                       excerpt=MatchExcerpt())
                runtime.engine.recall_strategy = RecallPipeline([Channel()], planner=planner, max_rounds=2)
                hits = await runtime.engine.recall(self.access, query, 4000, allowed_refs=allowed)
                self.assertEqual({hit.ref for hit in hits}, expected)

            from best_memory import RecallTrace

            unavailable = ModelPlanner(PlanningConfig(item_chars=12, grounded_query=True), PlannerModel(fail=True))
            runtime.engine.recall_strategy = RecallPipeline([Channel()], planner=unavailable, max_rounds=2)
            trace = RecallTrace()
            hits = await runtime.engine.recall(self.access, "overview", 4000, allowed_refs=allowed, trace=trace)
            self.assertEqual([hit.ref for hit in hits], [anchor.ref])
            self.assertIn(("planner_unavailable", 1), trace.stages)

        # 首个命中较宽，已知实体只出现在后续命中末尾。
        spans = (TextSpan(0, 128), TextSpan(128, 268))
        start = QueryExcerpt().start("Padding Delta", anchor.text, spans, 12)
        self.assertEqual(anchor.text[start:start + 12], "Bridge Delta")

    async def test_best_rank_protects_single_channel_hits_and_breaks_ties_by_agreement(self):
        from best_memory import Candidate, TextSpan
        from best_memory.ports import CandidateFusion

        a, b, c = (self.source(k, "value").ref for k in ("a", "b", "c"))
        old = replace(a, source_version="0")
        first, second = TextSpan(0, 1), TextSpan(2, 4)
        channels = [
            [Candidate(a, 9, "exact"), Candidate(c, 8, "exact", (first,)), Candidate(b, 7, "exact")],
            [Candidate(b, 1, "dense"), Candidate(c, .9, "dense", (second,)), Candidate(old, .8, "dense")],
        ]
        config = {"bindings": {"mix": {"plugin_id": "best_rank.fusion", "options": {"merge_channel_spans": True}},
                               "recall": {"dependencies": {"fusion": "mix"}}}}
        async with BestMemory(config, environ={}) as app:
            fusion = app.runtime.get("mix", CandidateFusion)
            hits = sorted(await fusion.fuse("query", channels), key=lambda hit: -hit.score)
            self.assertEqual([hit.ref for hit in hits], [b, a, c, old])
            self.assertEqual(hits[2].spans, (first, second))

    async def test_relative_fusion_normalizes_each_channel_after_version_deduplication(self):
        from best_memory import Candidate, TextSpan
        from best_memory.ports import CandidateFusion

        a, b = (self.source(k, "value").ref for k in ("a", "b"))
        old = replace(a, source_version="0")
        span = TextSpan(1, 3)
        config = {"bindings": {"mix": {"plugin_id": "relative.fusion"},
                               "recall": {"dependencies": {"fusion": "mix"}}}}
        async with BestMemory(config, environ={}) as app:
            fusion = app.runtime.get("mix", CandidateFusion)
            channels = [
                [Candidate(a, 100, "exact"), Candidate(b, 75, "exact"), Candidate(old, 0, "exact"),
                 Candidate(a, -100, "exact")],
                [Candidate(b, .5, "dense", (span,)), Candidate(a, -.5, "dense")],
                [], [Candidate(old, 0, "live")],
            ]
            hits = await fusion.fuse("query", channels)
            self.assertEqual({h.ref: h.score for h in hits}, {a: 1, b: 1.75, old: 1})
            self.assertEqual(max(hits, key=lambda h: h.score).spans, (span,))
            with self.assertRaises(ValueError):
                await fusion.fuse("query", [[Candidate(a, float("nan"), "invalid")]])

    async def test_followup_match_in_same_source_precedes_optional_context(self):
        from best_memory import TextSpan
        from best_memory.plugins.retrieval.planning import QueryPlanner
        from best_memory.plugins.retrieval.retrievers import LexicalRetriever
        from best_memory.plugins.retrieval.pipeline import RecallPipeline
        from best_memory.plugins.retrieval.fusion import ReciprocalRankFusion

        class Bridge(QueryPlanner):
            """用首段中的线索查找同一来源内另一处事实。"""

            async def next_query(self, queries, graph):
                return "Delta"

        async with BestMemory(environ={}) as runtime:
            engine = runtime.engine
            source = self.source("notes", "Atlas B " + "padding " * 3 + "Delta 42")
            await engine.observe(self.access, self.space, [source])
            engine.recall_strategy = RecallPipeline(
                [LexicalRetriever(engine.store, span_chars=8)],
                planner=Bridge(), max_rounds=2, fusion=ReciprocalRankFusion(merge_channel_spans=True),
                span_context_chars=10,
            )
            (hit,) = await engine.recall(self.access, "Atlas", 19, limit=1)
            self.assertEqual(hit.spans, (TextSpan(0, 8), TextSpan(32, 40)))
            self.assertEqual(hit.text, "Atlas B \n…\nDelta 42")

    async def test_execution_feedback_tracks_stage_and_loses_withdrawn_support(self):
        from best_memory.plugins.experience.feedback import ExecutionFeedback, FeedbackRecorder, MemoryUsage, UsageStage

        config = {"bindings": {"log": {"plugin_id": "evidence.feedback"}}}
        async with BestMemory(config, environ={}) as runtime:
            engine = runtime.engine
            recorder = runtime.runtime.get("log", FeedbackRecorder)
            a, result = self.source("a", "Setting A"), self.source("result", "Check failed")
            await engine.observe(self.access, self.space, [a, result])
            fact = MemoryAtom(MemoryRef(self.space, "setting", 1), "u", "setting", "A", (a.ref,))
            await engine.publish(self.access, fact.revision("setting"))
            usage = MemoryUsage(fact.ref, UsageStage.INJECTED)
            feedback = ExecutionFeedback("run-1", False, (result.ref,), 0.0)
            receipt = await recorder.record(engine, self.access, usage, feedback)
            self.assertEqual(receipt, await recorder.record(engine, self.access, usage, feedback))
            row = await engine.store.record(receipt.ref)
            self.assertEqual(row.claims[0].qualifiers["stage"], "injected")
            await engine.observe(self.access, self.space, [
                replace(result, ref=replace(result.ref, source_version="2"), text=None, withdrawn=True)
            ])
            self.assertIsNone(await engine.read_evidence(self.access, receipt.ref))
            self.assertIsNotNone(await engine.read_evidence(self.access, fact.ref))

    async def test_only_applied_feedback_can_inform_curation_even_without_a_failure_layer(self):
        import json
        from unittest.mock import AsyncMock
        from best_memory.plugins.experience.feedback import EvidenceFeedback, ExecutionFeedback, MemoryUsage, UsageStage
        from best_memory.plugins.formation.processors import CurateProcessor
        from best_memory.plugins.formation.curators import EvidenceCurator
        from best_memory.ports import Model

        async with BestMemory(environ={}) as app:
            engine = app.engine
            source, result = self.source("a", "Setting A"), self.source("result", "Check passed")
            await engine.observe(self.access, self.space, [source, result])
            fact = MemoryAtom(MemoryRef(self.space, "setting", 1), "u", "setting", "A", (source.ref,))
            await engine.publish(self.access, fact.revision("setting"))
            for stage in UsageStage:
                feedback = ExecutionFeedback(stage.value, True, (result.ref,), environment_id="workspace:before-export")
                await EvidenceFeedback().record(engine, self.access, MemoryUsage(fact.ref, stage), feedback)
            model = AsyncMock(spec=Model)
            model.complete_json.return_value = {"memories": []}
            curator = EvidenceCurator(engine.store, model, transitions={"feedback": "skill"},
                                      outcome_claim="execution.succeeded")
            await CurateProcessor(curator).run(engine, self.access, self.space, "learn")
            model.complete_json.assert_awaited_once()
            support, = json.loads(model.complete_json.await_args.args[1])["supports"]
            self.assertEqual(support["observed_outcomes"][0]["qualifiers"], {
                "stage": UsageStage.APPLIED, "reward": None, "execution_environment": "workspace:before-export",
            })

    async def test_feedback_lesson_uses_exact_outcome_and_keeps_withdrawal_dependency(self):
        import json
        from unittest.mock import AsyncMock

        from best_memory import builtin_registry
        from best_memory.plugins.experience.feedback import ExecutionFeedback, FeedbackRecorder, MemoryUsage, UsageStage
        from best_memory.ports import Model
        from best_memory.runtime import EmptyConfig

        model = AsyncMock(spec=Model)
        registry = builtin_registry()
        registry.add("host.feedback_model", "model", EmptyConfig, lambda _: model)
        config = {"processors": ["learn"], "bindings": {
            "model": {"plugin_id": "host.feedback_model"},
            "record_feedback": {"plugin_id": "evidence.feedback"},
            "learn": {"plugin_id": "feedback.lesson.processor", "dependencies": {"model": "model"}},
        }}
        async with BestMemory(config, registry, environ={}) as app:
            engine = app.engine
            recorder = app.runtime.get("record_feedback", FeedbackRecorder)
            hint = self.source("hint", "An earlier operator exported the table before locking it.")
            result = self.source("result", "Export refused because the table was unlocked.")
            stale = self.source("stale", "A superseded observation.")
            await engine.observe(self.access, self.space, [hint, result, stale])
            target = MemoryAtom(MemoryRef(self.space, "export", 1), "u", "method", hint.text, (hint.ref,))
            await engine.publish(self.access, target.revision("export"))
            for version, stage in (("injected", UsageStage.INJECTED), ("stale", UsageStage.APPLIED),
                                   ("applied", UsageStage.APPLIED)):
                feedback = ExecutionFeedback(version, False, ((stale if version == "stale" else result).ref,),
                                             environment_id="state:export")
                receipt = await recorder.record(engine, self.access, MemoryUsage(target.ref, stage), feedback)
            await engine.observe(self.access, self.space, [
                replace(stale, ref=replace(stale.ref, source_version="2"), text=None, withdrawn=True),
            ])
            lesson = {
                "condition": "The table is unlocked", "limitation": "The export can be refused",
                "observation_index": 0, "quote": "the table was unlocked",
            }
            model.complete_json.side_effect = [{"lesson": lesson}, {"supported": True}]
            learned, = await engine.run_processor(self.access, self.space, "learn")
            self.assertEqual(model.complete_json.await_count, 2)
            proposal, review = [json.loads(args.args[1]) for args in model.complete_json.await_args_list]
            payload = proposal
            self.assertIn(hint.text, payload["applied_memory"]["content"])
            self.assertEqual(payload["observations"], [result.text])
            self.assertEqual(payload["outcome_context"]["execution_environment"], "state:export")
            self.assertEqual(review["proposed_lesson"], lesson)
            record = await engine.store.record(learned.ref)
            self.assertEqual((record.layer, record.parents), ("caution", (receipt.ref,)))
            citation, = record.source_selectors
            self.assertEqual(citation.source, result.ref)
            self.assertEqual(result.text[citation.locator["start_char"]:citation.locator["end_char"]],
                             "the table was unlocked")
            model.complete_json.side_effect = [
                {"lesson": dict(lesson, quote="Export succeeded")}, {"lesson": lesson}, {"supported": False},
            ]
            new_feedback = ExecutionFeedback("wrong-quote", False, (result.ref,))
            await recorder.record(engine, self.access, MemoryUsage(target.ref, UsageStage.APPLIED), new_feedback)
            unconfirmed = ExecutionFeedback("unsupported-finding", False, (result.ref,))
            await recorder.record(engine, self.access, MemoryUsage(target.ref, UsageStage.APPLIED), unconfirmed)
            self.assertEqual(await engine.run_processor(self.access, self.space, "learn"), [])
            self.assertEqual(model.complete_json.await_count, 5)
            await engine.observe(self.access, self.space, [
                replace(result, ref=replace(result.ref, source_version="2"), withdrawn=True, text=None),
            ])
            self.assertIsNone(await engine.read_evidence(self.access, learned.ref))

    async def test_shared_parent_withdrawal_preserves_independent_evidence(self):
        from best_memory import MemoryRecord, Revision
        from best_memory.models import Candidate
        from best_memory.ports import RecallStrategy

        async with BestMemory(environ={}) as app:
            engine = app.engine
            source, independent = self.source("a", "root"), self.source("b", "other")
            await engine.observe(self.access, self.space, [source, independent])
            refs = []
            for key in ("root", "left", "right", "joined"):
                ref = MemoryRef(self.space, key, 1)
                parents = tuple(refs[1:]) if key == "joined" else tuple(refs[:1])
                row = MemoryRecord(ref, "note", key, "u", "u", None, content=key, parents=parents,
                                   sources=() if parents else (source.ref,))
                await engine.publish(self.access, Revision(row, 0, key))
                refs.append(ref)

            access = self.access

            class Withdraw(RecallStrategy):
                """在回读和最终交付之间只撤回共同祖先，底层来源仍然可读。"""

                async def recall(self, session):
                    candidates = [Candidate(r, 1.0, "fixture") for r in (*refs[1:], independent.ref)]
                    items = await session.resolve(candidates)
                    assert len(items) == len(candidates)
                    root = MemoryRecord(replace(refs[0], version=2), "note", "", "u", "u", None, withdrawn=True)
                    await engine.publish(access, Revision(root, 1, "withdraw"))
                    return items

            engine.recall_strategy = Withdraw()
            hits = await engine.recall(self.access, "topic", 100)
            self.assertEqual([item.ref for item in hits], [independent.ref])

    async def test_balanced_groups_cover_ordered_input_without_a_singleton_tail(self):
        from best_memory import create_memory
        from best_memory.plugins.consolidation import BalancedGrouping, SummaryConfig, TreeConsolidator
        from best_memory.ports import Model
        from unittest.mock import AsyncMock

        model = AsyncMock(spec=Model)
        model.complete.return_value = "summary"
        rows = [self.source(str(i), f"Report {i}") for i in range(11)]
        async with create_memory(formation=True) as engine:
            receipts = await engine.observe(self.access, self.space, rows)
            refs = [r.ref for r in receipts if isinstance(r.ref, MemoryRef)]
            tree = TreeConsolidator(SummaryConfig("balanced"), model, grouping=BalancedGrouping())
            chosen = await tree.compact(engine, self.access, refs, limit=5)
            groups = [(await engine.read_evidence(self.access, ref)).sources for ref in chosen]
            self.assertEqual([source for group in groups for source in group], [row.ref for row in rows])
            self.assertEqual(len(groups), 5)
            self.assertLessEqual(max(map(len, groups)) - min(map(len, groups)), 1)

    async def test_summary_skips_model_when_a_later_group_loses_a_source(self):
        from best_memory import create_memory
        from best_memory.plugins.consolidation import SummaryConfig, TreeConsolidator
        from best_memory.ports import Model
        from unittest.mock import AsyncMock

        rows = [self.source(str(i), f"Report {i}") for i in range(4)]
        async with create_memory(formation=True) as engine:
            receipts = await engine.observe(self.access, self.space, rows)
            refs = [r.ref for r in receipts if isinstance(r.ref, MemoryRef)]

            async def withdraw(system, prompt):
                source = rows[-1]
                await engine.observe(self.access, self.space, [
                    replace(source, ref=replace(source.ref, source_version="2"), text=None, withdrawn=True)
                ])
                return "summary"

            model = AsyncMock(spec=Model)
            model.complete.side_effect = withdraw
            tree = TreeConsolidator(SummaryConfig("groups", fanout=2), model)
            with self.assertRaises(PermissionError):
                await tree.consolidate(engine, self.access, refs)
            model.complete.assert_awaited_once()

    async def test_summary_compacts_raw_versions_without_publishing_duplicate_experiences(self):
        import json
        from unittest.mock import AsyncMock

        from best_memory.plugins.consolidation import SummaryConfig, TreeConsolidator
        from best_memory.ports import Model

        sources = [self.source(str(i), f"Observation {i}") for i in range(5)]
        model = AsyncMock(spec=Model)
        model.complete.return_value = "Condensed"
        async with BestMemory(environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, sources)
            refs = tuple(row.ref for row in sources)
            tree = TreeConsolidator(SummaryConfig("raw-history", fanout=2), model)
            self.assertEqual(await tree.compact(engine, self.access, refs[:1], limit=1), refs[:1])
            model.complete.assert_not_awaited()
            root = await tree.consolidate(engine, self.access, refs)
            self.assertIsInstance(root, MemoryRef)
            row = await engine.store.record(root)
            self.assertEqual(row.sources, refs[-1:])
            self.assertEqual(len(row.parents), 1)
            self.assertEqual(json.loads(model.complete.await_args.args[1]), ["Condensed", sources[-1].text])
            self.assertEqual(set((await engine.read_evidence(self.access, root)).sources), set(refs))
            versions = [r for r in await engine.store.candidates(self.access) if isinstance(r, MemoryRef)]
            self.assertEqual(len(versions), model.complete.await_count)
            self.assertEqual(await tree.consolidate(engine, self.access, refs), root)
            self.assertEqual(model.complete.await_count, len(versions))

            await engine.observe(self.access, self.space, [
                replace(sources[0], ref=replace(refs[0], source_version="2"), text=None, withdrawn=True),
            ])
            self.assertIsNone(await engine.read_evidence(self.access, root))

    async def test_multispeaker_summary_keeps_attribution_and_separates_host_subjects(self):
        import json
        from unittest.mock import AsyncMock

        from best_memory.plugins.consolidation import SummaryConfig, TreeConsolidator
        from best_memory.ports import Model

        event_time = datetime(2026, 12, 19, 10, 0, tzinfo=UTC)
        alice = replace(self.source("a", "I will deliver on Monday."), speaker="Alice", occurred_at=event_time)
        bob = replace(self.source("b", "My delivery is Tuesday."), speaker="Bob")
        carol = replace(self.source("c", "I will verify both deliveries."), speaker="Carol")
        sources = (alice, bob, carol)
        refs = tuple(source.ref for source in sources)
        model = AsyncMock(spec=Model, **{"complete.return_value": "Alice: Monday. Bob: Tuesday."})
        async with BestMemory(environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, sources)
            tree = TreeConsolidator(SummaryConfig("handoff", fanout=2), model)
            with self.assertRaisesRegex(ValueError, "share a subject"):
                await tree.consolidate(engine, self.access, refs)
            model.complete.assert_not_awaited()

            root = await tree.consolidate(engine, self.access, refs, subject="handoff-1")
            self.assertEqual(json.loads(model.complete.await_args_list[0].args[1]), [
                {"speaker": "Alice", "text": alice.text, "occurred_at": event_time.isoformat()},
                {"speaker": "Bob", "text": bob.text},
            ])
            self.assertEqual(json.loads(model.complete.await_args_list[1].args[1]), [
                {"memory": "Alice: Monday. Bob: Tuesday."},
                {"speaker": "Carol", "text": carol.text},
            ])
            evidence = await engine.read_evidence(self.access, root)
            self.assertEqual(evidence.subject, "handoff-1")
            self.assertEqual(set(evidence.sources), set(refs))
            self.assertEqual(await tree.consolidate(engine, self.access, refs, subject="handoff-1"), root)
            self.assertEqual(model.complete.await_count, 2)
            with self.assertRaisesRegex(ValueError, "share a subject"):
                await tree.consolidate(engine, self.access, (root, carol.ref), subject="another-handoff")
            other = await tree.consolidate(engine, self.access, refs, subject="another-handoff")
            self.assertNotEqual(other, root)
            self.assertEqual((await engine.read_evidence(self.access, other)).subject, "another-handoff")

    async def test_summary_expands_complete_children_using_spare_budget(self):
        from best_memory import create_memory
        from best_memory.plugins.consolidation import SummaryConfig, TreeConsolidator
        from best_memory.ports import Model
        from unittest.mock import AsyncMock

        sources = [self.source(str(i), str(i) * size) for i, size in enumerate((4, 4, 12, 12, 4))]
        model = AsyncMock(spec=Model)
        model.complete.side_effect = ("aa", "bb")
        config = SummaryConfig("detail", fanout=2)
        async with create_memory(formation=True) as engine:
            receipts = await engine.observe(self.access, self.space, sources)
            refs = tuple(r.ref for r in receipts if isinstance(r.ref, MemoryRef))
            original = await TreeConsolidator(config, model).compact(engine, self.access, refs, limit=4, budget=16)
            tree = TreeConsolidator(replace(config, expand_to_budget=True), model)
            expanded = await tree.compact(engine, self.access, refs, limit=4, budget=16)
            self.assertEqual(expanded, (*refs[:2], *original[1:]))
            evidence = await engine.read_evidence_batch(self.access, expanded)
            self.assertEqual([ref for item in evidence for ref in item.sources], [s.ref for s in sources])
            self.assertEqual(sum(len(item.text) for item in evidence), 14)
            self.assertEqual(await tree.compact(engine, self.access, refs, limit=4, budget=13), original)
            self.assertEqual(model.complete.await_count, 2)

    async def test_summary_parallel_groups_keep_delivery_order_and_skip_unneeded_suffix(self):
        import asyncio
        import json

        from best_memory.plugins.consolidation import SummaryConfig, TreeConsolidator
        from best_memory.ports import Model

        rows = [self.source(str(i), f"Update {i}") for i in range(8)]
        refs = tuple(row.ref for row in rows)
        second_finished = asyncio.Event()
        finished = []

        class Digest(Model):
            async def complete(self, system, prompt):
                first, _ = json.loads(prompt)
                if first == "Update 0":
                    await asyncio.wait_for(second_finished.wait(), timeout=2)
                elif first == "Update 2":
                    second_finished.set()
                finished.append(first)
                return first[-1]

        config = SummaryConfig("parallel", fanout=2, max_parallel_groups=4)
        async with BestMemory(environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, rows)
            tree = TreeConsolidator(config, Digest())
            result = await tree.compact(engine, self.access, refs, limit=6, budget=34)
            self.assertEqual(finished, ["Update 2", "Update 0"])
            self.assertEqual(result[2:], refs[4:])
            output = await engine.read_evidence_batch(self.access, result)
            self.assertEqual([node.text for node in output], ["0", "2", *(row.text for row in rows[4:])])
            self.assertEqual(tuple(ref for node in output for ref in node.sources), refs)
            self.assertEqual(await tree.compact(engine, self.access, refs, limit=6, budget=34), result)
            self.assertEqual(len(finished), 2)

    async def test_concurrent_summary_workers_read_the_same_committed_version(self):
        import asyncio
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import AsyncMock

        from best_memory import builtin_registry
        from best_memory.plugins.consolidation import SummaryConfig, TreeConsolidator
        from best_memory.ports import Model
        from best_memory.runtime import EmptyConfig
        from best_memory.storage import LocalMemoryFileStore

        rows = [self.source("first", "The review is on Monday."), self.source("last", "Bring the report.")]
        refs = tuple(row.ref for row in rows)
        writes = asyncio.Barrier(2)

        class ConcurrentBodies(LocalMemoryFileStore):
            async def put_immutable(self, content):
                await asyncio.wait_for(writes.wait(), timeout=5)
                return await super().put_immutable(content)

        models = (AsyncMock(spec=Model), AsyncMock(spec=Model))
        drafts = ("Review Monday. Bring the report.", "Monday review requires the report.")
        for model, draft in zip(models, drafts, strict=True):
            model.complete.return_value = draft
        first, second = (TreeConsolidator(SummaryConfig("concurrent"), model) for model in models)
        with TemporaryDirectory() as directory:
            root = Path(directory)
            registry = builtin_registry()
            registry.add("test.concurrent_bodies", "files", EmptyConfig, lambda _: ConcurrentBodies(root / "bodies"))
            config = {"files": "bodies", "bindings": {
                "bodies": {"plugin_id": "test.concurrent_bodies"},
                "store": {"plugin_id": "sqlite.store", "options": {"path": str(root / "memory.sqlite3")}},
            }}
            async with BestMemory(config, registry, environ={}) as a, BestMemory(config, registry, environ={}) as b:
                await a.engine.observe(self.access, self.space, rows)
                left, right = await asyncio.gather(
                    first.consolidate(a.engine, self.access, refs), second.consolidate(b.engine, self.access, refs),
                )
                self.assertEqual(left, right)
                changes = await a.engine.store.changes(self.space, 0, 10)
                self.assertEqual([event.object_ref for event in changes], [*refs, left])
            async with BestMemory(config, registry, environ={}) as reopened:
                evidence = await reopened.engine.read_evidence(self.access, left)
                self.assertIn(evidence.text, drafts)
                self.assertEqual(evidence.sources, refs)
                self.assertEqual(await second.consolidate(reopened.engine, self.access, refs), left)
                revised = replace(rows[0], ref=replace(rows[0].ref, source_version="2"), text="The review is Tuesday.")
                await reopened.engine.observe(self.access, self.space, [revised])
                self.assertIsNone(await reopened.engine.read_evidence(self.access, left))
        for model in models:
            model.complete.assert_awaited_once()

    async def test_summary_guidance_forms_its_own_version_and_reuses_it(self):
        from unittest.mock import AsyncMock

        from best_memory.plugins.consolidation import SummaryConfig, TreeConsolidator
        from best_memory.ports import Model

        sources = [self.source("request", "The weekly report will be reviewed on Monday."),
                   self.source("reply", "Bring the figures for the review.")]
        refs = tuple(row.ref for row in sources)
        first = SummaryConfig("report")
        guided = replace(first, guidance="Use two short sentences without headings.")
        model = AsyncMock(spec=Model)
        model.complete.side_effect = ("Monday review.", "Review on Monday. Bring the figures.")
        async with BestMemory(environ={}) as app:
            await app.engine.observe(self.access, self.space, sources)
            original = await TreeConsolidator(first, model).consolidate(app.engine, self.access, refs)
            consolidator = TreeConsolidator(guided, model)
            result = await consolidator.consolidate(app.engine, self.access, refs)
            self.assertNotEqual(original, result)
            self.assertEqual(await consolidator.consolidate(app.engine, self.access, refs), result)
            original_note, guided_note = await app.engine.read_evidence_batch(self.access, (original, result))
            self.assertEqual((original_note.sources, guided_note.sources), (refs, refs))
            self.assertEqual(guided_note.text, "Review on Monday. Bring the figures.")
            first_input, guided_input = (call.args for call in model.complete.await_args_list)
            self.assertEqual(guided_input, (f"{first_input[0]} {guided.guidance}", first_input[1]))

    async def test_summary_parallel_group_failure_reuses_the_committed_sibling(self):
        import json

        from best_memory.plugins.consolidation import SummaryConfig, TreeConsolidator
        from best_memory.ports import Model

        rows = [self.source(str(i), f"Update {i}") for i in range(6)]
        refs = tuple(row.ref for row in rows)
        calls = []

        class Digest(Model):
            async def complete(self, system, prompt):
                first, _ = json.loads(prompt)
                calls.append(first)
                if first == "Update 0" and calls.count(first) == 1:
                    raise TimeoutError("Formation request failed")
                return first[-1]

        config = SummaryConfig("parallel-retry", fanout=2, max_parallel_groups=2)
        async with BestMemory(environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, rows)
            tree = TreeConsolidator(config, Digest())
            with self.assertRaises(TimeoutError):
                await tree.compact(engine, self.access, refs, limit=4)
            self.assertCountEqual(calls, ["Update 0", "Update 2"])
            result = await tree.compact(engine, self.access, refs, limit=4)
            self.assertCountEqual(calls, ["Update 0", "Update 0", "Update 2"])
            output = await engine.read_evidence_batch(self.access, result)
            self.assertEqual(tuple(ref for node in output for ref in node.sources), refs)

    async def test_summary_retries_reported_truncation_with_the_same_evidence_and_a_shorter_target(self):
        from unittest.mock import AsyncMock

        from best_memory.plugins.consolidation import SummaryConfig, TreeConsolidator
        from best_memory.ports import Model, ModelOutputLimitError

        rows = [self.source("one", "The audit starts on Monday."), self.source("two", "The export is due Tuesday.")]
        refs = tuple(row.ref for row in rows)
        model = AsyncMock(spec=Model)
        model.complete.side_effect = (ModelOutputLimitError("Output length"), "Audit Monday; export Tuesday.")
        tree = TreeConsolidator(SummaryConfig("retry", retry_target_chars=16), model)
        async with BestMemory(environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, rows)
            root = await tree.consolidate(engine, self.access, refs)
            first, second = (call.args for call in model.complete.await_args_list)
            self.assertEqual(first[1], second[1])
            self.assertIn("16 characters", second[0])
            evidence = await engine.read_evidence(self.access, root)
            self.assertEqual(evidence.sources, refs)
            self.assertEqual(evidence.text, "Audit Monday; export Tuesday.")
            self.assertEqual(await tree.consolidate(engine, self.access, refs), root)
            self.assertEqual(model.complete.await_count, 2)

    async def test_summary_rechecks_sources_before_retrying_after_truncation(self):
        from unittest.mock import AsyncMock

        from best_memory.plugins.consolidation import SummaryConfig, TreeConsolidator
        from best_memory.ports import Model, ModelOutputLimitError

        rows = [self.source("a", "Use regional totals."), self.source("b", "Keep the original currency.")]
        async with BestMemory(environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, rows)

            async def withdraw(system, prompt):
                row = rows[0]
                await engine.observe(self.access, self.space, [
                    replace(row, ref=replace(row.ref, source_version="2"), text=None, withdrawn=True),
                ])
                raise ModelOutputLimitError("Output length")

            model = AsyncMock(spec=Model)
            model.complete.side_effect = withdraw
            tree = TreeConsolidator(SummaryConfig("retry-withdrawal", retry_target_chars=32), model)
            with self.assertRaises(PermissionError):
                await tree.consolidate(engine, self.access, tuple(row.ref for row in rows))
            model.complete.assert_awaited_once()

    async def test_summary_node_limit_retries_oversize_and_skips_publishing_it(self):
        from unittest.mock import AsyncMock

        from best_memory.plugins.consolidation import SummaryConfig, TreeConsolidator
        from best_memory.ports import Model

        rows = [self.source("one", "The audit starts Monday."), self.source("two", "The export is due Tuesday.")]
        refs = tuple(row.ref for row in rows)
        model = AsyncMock(spec=Model)
        model.complete.side_effect = ("x" * 41, "Audit Monday; export Tuesday.")
        config = SummaryConfig("node-limit", node_target_chars=40, retry_target_chars=32)
        async with BestMemory(environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, rows)
            root = await TreeConsolidator(config, model).consolidate(engine, self.access, refs)
            first, retry = (call.args for call in model.complete.await_args_list)
            self.assertIn("40 characters", first[0])
            self.assertIn("32 characters", retry[0])
            self.assertEqual(first[1], retry[1])
            evidence = await engine.read_evidence(self.access, root)
            self.assertEqual(evidence.sources, refs)
            self.assertEqual(evidence.text, "Audit Monday; export Tuesday.")

            model.reset_mock(side_effect=True)
            model.complete.return_value = "x" * 31
            too_small = TreeConsolidator(replace(config, node_target_chars=30), model)
            with self.assertRaises(ValueError):
                await too_small.consolidate(engine, self.access, refs)
            self.assertEqual(set(await engine.store.candidates(self.access)), {*refs, root})

    async def test_summary_segments_long_retained_source_and_reopens_exact_spans(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from best_memory.plugins.consolidation import SummaryConfig, SummaryInputBudgetError, TreeConsolidator
        from best_memory.ports import Model

        row = self.source("document", '版本 "甲"\n工作日为周一。' * 15)
        calls, originals = [], []

        class Digest(Model):
            async def complete(self, system, prompt):
                calls.append(prompt)
                batch = json.loads(prompt)
                if all("text" in item for item in batch):
                    originals.extend(item["text"] for item in batch)
                return "原文摘要"

        with TemporaryDirectory() as directory:
            config = {"bindings": {
                "store": {"plugin_id": "sqlite.store", "options": {"path": str(Path(directory) / "memory.sqlite3")}},
            }}
            bounds = SummaryConfig("long-source", max_input_chars=85)
            baseline = TreeConsolidator(bounds, Digest())
            tree = TreeConsolidator(replace(bounds, segment_target_chars=16), Digest())
            async with BestMemory(config, environ={}) as app:
                await app.engine.observe(self.access, self.space, [row])
                with self.assertRaises(SummaryInputBudgetError):
                    await baseline.compact(app.engine, self.access, (row.ref,), limit=1, budget=24, subject="handoff")
                self.assertEqual(calls, [])
                leaves = await tree.compact(app.engine, self.access, (row.ref,), limit=20, budget=100, subject="handoff")
                (root,) = await tree.compact(app.engine, self.access, (row.ref,), limit=1, budget=24, subject="handoff")
            self.assertGreater(len(leaves), 1)
            self.assertEqual("".join(originals), row.text)
            self.assertTrue(all(len(prompt) <= 85 for prompt in calls))
            completed = len(calls)
            async with BestMemory(config, environ={}) as app:
                engine = app.engine
                stored = await engine.read_evidence_batch(self.access, leaves)
                spans = [item.source_selectors[0] for item in stored]
                self.assertEqual([item.source for item in spans], [row.ref] * len(leaves))
                self.assertEqual([row.text[item.locator["start_char"]:item.locator["end_char"]] for item in spans],
                                 originals)
                self.assertEqual(await tree.compact(engine, self.access, (row.ref,), limit=1, budget=24,
                                                    subject="handoff"), (root,))
                self.assertEqual(len(calls), completed)
                await engine.observe(self.access, self.space, [
                    replace(row, ref=replace(row.ref, source_version="2"), text=None, withdrawn=True),
                ])
                self.assertEqual(await engine.read_evidence_batch(self.access, (*leaves, root)), ())

    async def test_parallel_summary_windows_resume_after_one_leaf_fails(self):
        import asyncio
        import json
        from collections import Counter

        from best_memory.plugins.consolidation import SummaryConfig, TreeConsolidator
        from best_memory.ports import Model

        row = self.source("long-document", "".join(chr(code) * 30 for code in range(65, 70)))
        second_ready = asyncio.Event()
        calls = Counter()
        active = peak = 0

        class Digest(Model):
            async def complete(self, system, prompt):
                nonlocal active, peak
                (window,) = json.loads(prompt)
                first = window[0]
                calls[first] += 1
                active += 1
                peak = max(peak, active)
                try:
                    if first == "A" and calls[first] == 1:
                        await asyncio.wait_for(second_ready.wait(), timeout=2)
                        raise RuntimeError("Temporary model failure")
                    if first == "B":
                        second_ready.set()
                    await asyncio.sleep(0)
                    return first
                finally:
                    active -= 1

        config = SummaryConfig("long-document", max_input_chars=34, segment_target_chars=8, max_parallel_groups=2)
        async with BestMemory(environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [row])
            tree = TreeConsolidator(config, Digest())
            with self.assertRaisesRegex(RuntimeError, "Temporary model failure"):
                await tree.compact(engine, self.access, (row.ref,), limit=5, budget=40)
            self.assertEqual(calls, {"A": 1, "B": 1})
            self.assertEqual(active, 0)
            self.assertEqual(peak, 2)
            refs = await tree.compact(engine, self.access, (row.ref,), limit=5, budget=40)
            self.assertEqual(calls, {"A": 2, "B": 1, "C": 1, "D": 1, "E": 1})
            self.assertEqual(peak, 2)
            evidence = await engine.read_evidence_batch(self.access, refs)
            self.assertEqual([node.text for node in evidence], list("ABCDE"))
            locators = [node.source_selectors[0].locator for node in evidence]
            self.assertEqual("".join(row.text[span["start_char"]:span["end_char"]] for span in locators), row.text)

    async def test_summary_input_budget_reports_committed_nodes_for_resuming_the_stalled_level(self):
        import json
        from unittest.mock import AsyncMock

        from best_memory.plugins.consolidation import SummaryConfig, SummaryInputBudgetError, TreeConsolidator
        from best_memory.ports import Model

        rows = [self.source(str(i), f"Update {i}") for i in range(4)]
        model = AsyncMock(spec=Model)
        model.complete.side_effect = ("First pair summary", "Second pair summary", "All updates")
        config = SummaryConfig("stalled", fanout=2, max_input_chars=30)
        async with BestMemory(environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, rows)
            with self.assertRaises(SummaryInputBudgetError) as failure:
                await TreeConsolidator(config, model).consolidate(engine, self.access, tuple(row.ref for row in rows))
            stalled = failure.exception
            self.assertEqual(model.complete.await_count, 2)
            self.assertEqual(stalled.max_input_chars, 30)
            self.assertEqual(stalled.minimum_input_chars, len(json.dumps(["First pair summary", "Second pair summary"])))
            self.assertTrue(all(isinstance(ref, MemoryRef) for ref in stalled.refs))
            resumed = TreeConsolidator(replace(config, max_input_chars=stalled.minimum_input_chars), model)
            root = await resumed.consolidate(engine, self.access, stalled.refs)
            self.assertEqual(model.complete.await_count, 3)
            self.assertEqual((await engine.store.record(root)).parents, stalled.refs)
            self.assertEqual((await engine.read_evidence(self.access, root)).sources, tuple(row.ref for row in rows))

    async def test_summary_reuses_commits_and_checks_transitive_withdrawal(self):
        from best_memory.plugins.consolidation import SummaryConfig, TreeConsolidator
        from best_memory.ports import Model

        calls = []

        class Summarize(Model):
            """只观察分组次数，避免测试依赖模型措辞。"""

            async def complete(self, system, prompt):
                calls.append(prompt)
                return "summary"

        async with BestMemory(environ={}) as runtime:
            engine = runtime.engine
            rows = [self.source(str(i), f"Setting {i}") for i in range(5)]
            await engine.observe(self.access, self.space, rows)
            refs = []
            for row in rows:
                key = row.ref.source_id
                fact = MemoryAtom(MemoryRef(self.space, key, 1), "u", key, True, (row.ref,))
                await engine.publish(self.access, fact.revision(key))
                refs.append(fact.ref)
            too_small = TreeConsolidator(SummaryConfig("v1", max_input_chars=1), Summarize())
            with self.assertRaises(ValueError):
                await too_small.consolidate(engine, self.access, refs)
            self.assertFalse(calls)
            tree = TreeConsolidator(SummaryConfig("v1", fanout=4, max_input_chars=32), Summarize())
            suffix = [await engine.read_evidence(self.access, ref) for ref in refs[2:]]
            exact = len("summary") + sum(len(item.text) for item in suffix)
            partial = await tree.compact(engine, self.access, refs, limit=4, budget=exact)
            self.assertEqual(partial[1:], tuple(refs[2:]))
            self.assertEqual(len(calls), 1)
            groups = await tree.compact(engine, self.access, refs, limit=3)
            self.assertEqual(len(groups), 3)
            ordered = []
            for group in groups:
                ordered.extend((await engine.read_evidence(self.access, group)).sources)
            self.assertEqual(ordered, [row.ref for row in rows])
            with self.assertRaisesRegex(ValueError, "delivery budget"):
                await tree.compact(engine, self.access, refs, limit=3, budget=1)
            root = await tree.consolidate(engine, self.access, refs)
            generated = len(calls)
            self.assertEqual(root, await tree.consolidate(engine, self.access, refs))
            self.assertEqual(len(calls), generated)
            self.assertTrue(calls)
            self.assertTrue(all(len(payload) <= 32 for payload in calls))
            self.assertEqual((await engine.read_evidence(self.access, root)).sources, tuple(r.ref for r in rows))
            await engine.observe(self.access, self.space, [
                replace(rows[0], ref=replace(rows[0].ref, source_version="2"), text=None, withdrawn=True)
            ])
            self.assertIsNone(await engine.read_evidence(self.access, root))

    async def test_single_summary_respects_delivery_budget_and_reuses_the_committed_version(self):
        from best_memory import create_memory
        from best_memory.plugins.consolidation import SummaryConfig, TreeConsolidator
        from best_memory.ports import Model
        from unittest.mock import AsyncMock

        text = 'The launch was rescheduled and will take place on "June 4".'
        source = self.source("launch", text)
        model = AsyncMock(spec=Model)
        model.complete.side_effect = ("Still too long", "June 4", "June")
        async with create_memory(formation=True) as engine:
            receipts = await engine.observe(self.access, self.space, [source])
            (ref,) = (receipt.ref for receipt in receipts if isinstance(receipt.ref, MemoryRef))
            refs = (ref,)
            tree = TreeConsolidator(SummaryConfig("single"), model)
            self.assertEqual(await tree.compact(engine, self.access, refs, limit=1, budget=len(text)), refs)
            small_input = TreeConsolidator(SummaryConfig("single", max_input_chars=len(text)), model)
            with self.assertRaisesRegex(ValueError, "input budget"):
                await small_input.compact(engine, self.access, refs, limit=1, budget=6)
            model.complete.assert_not_awaited()
            with self.assertRaisesRegex(ValueError, "delivery budget"):
                await tree.compact(engine, self.access, refs, limit=1, budget=6)
            short = await tree.compact(engine, self.access, refs, limit=1, budget=6)
            self.assertEqual(await tree.compact(engine, self.access, refs, limit=1, budget=6), short)
            tighter = await tree.compact(engine, self.access, refs, limit=1, budget=4)
            self.assertNotEqual(short, tighter)
            self.assertEqual(model.complete.await_count, 3)
            evidence = await engine.read_evidence_batch(self.access, (*short, *tighter))
            self.assertEqual([(item.text, item.sources) for item in evidence],
                             [("June 4", (source.ref,)), ("June", (source.ref,))])

    async def test_recency_order_delivers_updated_values_before_stale_ones(self):
        from best_memory.models import Evidence
        from best_memory.plugins.retrieval.composition import (
            EvidenceComposer, RecencyOrderComposer, RecencyOrderConfig,
        )
        from best_memory.recall_session import RecallRequest

        class KeepSelection(EvidenceComposer):
            async def compose(self, request, ranked):
                return ranked

        def row(subject, text, minute, *, layer="profile", group=()):
            return Evidence(SourceRef(self.space, "inline", text, "1"), text, "", subject, "u",
                            datetime(2023, 5, minute, tzinfo=UTC), 1.0, layer=layer,
                            delivery_group=group)

        stale = row("runner", "best 27:12", 23)
        unrelated = row("runner", "training plan", 30, layer="scene")
        fresh = row("runner", "best 25:50", 30)
        composer = RecencyOrderComposer(RecencyOrderConfig(), KeepSelection())
        request = RecallRequest(self.access, "personal best", 1000, 4, None, datetime.now(UTC), False, ())
        ordered = await composer.compose(request, (stale, unrelated, fresh))
        # 同层同主体按发生时间倒序，其他层的位置不动。
        self.assertEqual(ordered, (fresh, unrelated, stale))
        other = replace(fresh, ref=replace(fresh.ref, space=SpaceRef("tenant", "other")))
        self.assertEqual(await composer.compose(request, (stale, other)), (stale, other))
        same_time = replace(stale, occurred_at=fresh.occurred_at)
        self.assertEqual(await composer.compose(request, (same_time, fresh)), (same_time, fresh))
        # 只按指定层排列时，未列入的层保持委托顺序。
        scoped = RecencyOrderComposer(RecencyOrderConfig(layers=("scene",)), KeepSelection())
        self.assertEqual(await scoped.compose(request, (stale, unrelated, fresh)), (stale, unrelated, fresh))
        # 原子交付组不参与调序，超出预算时也保留委托顺序。
        earlier = row("runner", "group early", 21)
        later = row("runner", "group late", 27)
        pair = (earlier.ref, later.ref)
        grouped = (replace(earlier, delivery_group=pair), replace(later, delivery_group=pair))
        self.assertEqual(await composer.compose(request, (stale, *grouped, fresh)), (fresh, *grouped, stale))
        tight = replace(request, budget=sum(len(e.text) for e in (stale, unrelated, fresh)),
                        overhead=lambda item, i: int(item is fresh and i == 0))
        self.assertEqual(await composer.compose(tight, (stale, unrelated, fresh)), (stale, unrelated, fresh))
