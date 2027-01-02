"""Cross-language differential tests for registry parity, BM25, unified v2 retrieval, passages, facts, and experience."""

import json
import subprocess
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

import pytest
from best_memory import (
    AccessContext,
    BestMemory,
    Claim,
    Evidence,
    MemoryRecord,
    MemoryRef,
    Source,
    SourceRef,
    SpaceRef,
    TextChunk,
    builtin_registry,
)
from best_memory.plugins.experience.composition import ActionExampleComposer
from best_memory.plugins.facts.resolution import ExplicitCorrections, LatestEffective, LatestFactConfig
from best_memory.plugins.retrieval.composition import BudgetComposer, CompositionConfig, DensityComposer, DensityConfig
from best_memory.plugins.retrieval.passages import (
    BeforeSectionFilter,
    BigramFeatures,
    CrossEncoderPassageConfig,
    CrossEncoderPassageFilter,
    JsonFieldConfig,
    JsonFieldFilter,
    LinkedPassageConfig,
    LinkedPassageFilter,
    LongSourcePassageConfig,
    LongSourcePassageFilter,
    RelevantSectionConfig,
    RelevantSectionFilter,
    SectionBoundary,
    SourceFallbackPassageFilter,
    TermFeatures,
)
from best_memory.plugins.retrieval.retrievers import LexicalRetriever
from best_memory.plugins.retrieval.session import (
    SessionCohesionComposer,
    SessionCohesionConfig,
)
from best_memory.ports import PairScorer
from best_memory.recall_session import RecallRequest


class _NeedleScorer(PairScorer):
    def __init__(self, needle: str):
        self.needle = needle

    async def score(self, query, texts):
        return [0.95 if self.needle in t else 0.1 for t in texts]


@pytest.mark.asyncio
async def test_cross_language_registry_and_unified_v2_parity():
    docs = [
        {"id": "s0_o0", "speaker": "user", "text": "Aurora launch checklist step alpha", "locator": {"session": "sess-0", "ordinal": 0}},
        {"id": "s0_o1", "speaker": "assistant", "text": "Confirmed step alpha and beta", "locator": {"session": "sess-0", "ordinal": 1, "role": "tool"}},
        {"id": "s1_o0", "speaker": "user", "text": "Launch checklist for service gamma", "locator": {"session": "sess-1", "ordinal": 0}},
        {"id": "s1_o1", "speaker": "assistant", "text": "Service gamma verified", "locator": {"session": "sess-1", "ordinal": 1, "role": "tool"}},
    ]
    flood_order = ["s0_o0", "s1_o0", "s0_o1", "s1_o1"]
    long_text = chr(10).join(
        f"Paragraph {i}: architecture notes for module-{i} and budget key needle-{i} with additional text."
        for i in range(18)
    )
    common = "operator rollout region"
    specific = "Entry [specific]\nBeacon verification completed.\n"
    section_docs = [
        {"id": "archive", "connection": "inline", "complete": True,
         "text": f"Entry [same]\n{common}\n{specific}Entry [other]\n{common}\n"},
        {"id": "prefix", "connection": "inline", "complete": True,
         "text": f"Beacon verified in a preceding entry.\nEntry [a]\n{common}\nEntry [b]\n{common}"},
        {"id": "repeated", "connection": "inline", "complete": True,
         "text": "".join(f"Entry [{index}]\n{common}\n" for index in range(6))},
        {"id": "unrelated", "connection": "inline", "complete": True,
         "text": "Entry [a]\nBackup complete.\nEntry [b]\nImport scheduled."},
        {"id": "other-connection", "connection": "external", "complete": True,
         "text": f"Entry [a]\n{common}\n{specific}## Appendix\nInternal notes."},
        {"id": "limited", "connection": "inline", "complete": False,
         "text": f"Entry [a]\n{common}\n{specific}"},
    ]
    paragraph_match = "Beacon beacon verified.\r\n\r\n"
    paragraph_doc = ("\r\n\r\nBeacon " + "background " * 24 + "\r\n \t\r\n"
                     + paragraph_match + "Notes archived.")
    section_docs.extend([
        {"id": "paragraphs", "connection": "inline", "complete": True, "text": paragraph_doc},
        {"id": "paragraphs-partial", "connection": "inline", "complete": False, "text": paragraph_doc},
    ])
    payload = {
        "docs": docs,
        "sectionDocs": section_docs,
        "sectionQuery": f"{common} Beacon",
        "query": "Aurora launch checklist",
        "floodOrder": flood_order,
        "longText": long_text,
        "needle": "needle-11",
        "featureText": "Hello world 中文测试",
        "densityRankK": 60,
        "densityRows": [("z" * 22, 100), ("🚢" * 8, 10), ("b" * 12, 9), ("c" * 8, 8), ("d" * 4, 0)],
        "expansionGatePrefixes": [
            "needle " + character * (length - len("needle \n")) + "\n"
            for length in (139, 140)
            for character in ("甲", "🧭")
        ],
    }
    run = subprocess.run(
        ["node", str(Path(__file__).with_name("parity.mjs"))],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    ts = json.loads(run.stdout)

    # 1. Exact 159-plugin & 48-port registry parity
    import tomllib
    coverage = tomllib.loads((Path(__file__).parents[1] / "contracts/coverage.toml").read_text())
    pending = {pid for ids in coverage.get("pending", {}).values() for pid in ids}
    py_registry = {k: v[0].port for k, v in builtin_registry().plugins.items()}
    missing = set(py_registry) - pending - set(ts["registryMap"])
    assert not missing, f"Missing plugins in TS: {sorted(missing)}"
    for plugin_id, port in py_registry.items():
        if plugin_id in pending:
            continue
        assert ts["registryMap"][plugin_id] == port, (plugin_id, port, ts["registryMap"][plugin_id])

    # 2. BM25 scores & ranking match Python
    space = SpaceRef("t", "s")
    access = AccessContext("t", "u", {space}, {space})
    async with BestMemory(environ={}) as app:
        refs = {}
        for d in docs:
            ref = SourceRef(space, "inline", d["id"], "1")
            refs[d["id"]] = ref
            await app.engine.observe(
                access, space, [Source(ref, d["locator"], d["speaker"], None, d["text"])]
            )
        bm25 = LexicalRetriever(app.engine.store)
        py_hits = [
            [c.ref.source_id, round(c.score, 6)]
            for c in await bm25.search(access, payload["query"], 10)
        ]
        assert py_hits == ts["bm25Hits"]

        # 3. SessionCohesionComposer tool evidence ordering matches Python
        evs = {
            e.ref.source_id: e
            for e in await app.engine.read_evidence_batch(access, list(refs.values()))
        }
        req = RecallRequest(
            access,
            payload["query"],
            4000,
            10,
            None,
            datetime(2026, 12, 26, tzinfo=timezone.utc),
            False,
            (),
        )
        py_cohesion = SessionCohesionComposer(
            app.engine.store,
            BudgetComposer(),
            config=SessionCohesionConfig(
                max_sessions=8, max_followups=6, max_session_chars=4096, require_tool_result=True
            ),
        )
        py_cohesion_ids = [
            e.ref.source_id
            for e in await py_cohesion.compose(req, [evs[i] for i in flood_order])
        ]
        assert py_cohesion_ids == ts["cohesionIds"]

        density = DensityComposer(DensityConfig(rank_k=payload["densityRankK"]))
        density_evidence = tuple(
            Evidence(SourceRef(space, "inline", f"density-{i}", "1"), text, "", "user", "user", None, score)
            for i, (text, score) in enumerate(payload["densityRows"])
        )
        density_request = replace(req, budget=20, limit=5)
        priced = replace(density_request, overhead=lambda item, i: int(i == 1 and item == density_evidence[3]))
        grouped = (*density_evidence[:3], replace(density_evidence[3], delivery_group=(
            density_evidence[3].ref, density_evidence[4].ref,
        )), density_evidence[4])
        expected = (
            (density_request, density_evidence, (1, 3, 4)),
            (priced, density_evidence, (1, 2)),
            (density_request, grouped, (1, 2)),
        )
        for actual, (request, ranked, picks) in zip(ts["densityOutputs"], expected, strict=True):
            composed = await density.compose(request, ranked)
            assert composed == tuple(ranked[i] for i in picks)
            assert actual == [[item.ref.source_id, item.score] for item in composed]

        # 4. LongSource + CrossEncoder + Linked passage filtering
        long_ref = SourceRef(space, "inline", "long", "1")
        py_filter = LongSourcePassageFilter(
            LongSourcePassageConfig(min_chars=200, min_sources=1),
            CrossEncoderPassageFilter(
                CrossEncoderPassageConfig(
                    max_pairs=32,
                    max_passages=2,
                    min_score_margin=0.12,
                    expand_before_chars=20,
                    expand_after_chars=30,
                    expand_min_unit_chars=20,
                ),
                _NeedleScorer("needle-11"),
                LinkedPassageFilter(
                    LinkedPassageConfig(
                        anchors=4,
                        links=6,
                        hops=2,
                        diversify_anchors=True,
                        diversify_link_origins=True,
                    )
                ),
            ),
        )
        py_spans = await py_filter.select(
            "needle-11", {long_ref: (TextChunk(0, len(long_text), long_text, covers_source=True),)}
        )
        py_has_needle = py_spans is not None and any(
            "needle-11" in long_text[s.start_char : s.end_char]
            for spans in py_spans.values()
            for s in spans
        )
        assert py_has_needle is True
        assert ts["longHasNeedle"] is True

        expansion_gate = CrossEncoderPassageFilter(
            CrossEncoderPassageConfig(
                max_pairs=2, max_passages=1, expand_after_chars=6, expand_min_unit_chars=140,
            ),
            _NeedleScorer("needle"),
            BeforeSectionFilter(SectionBoundary("Notes")),
        )
        expansion_other_ref = SourceRef(space, "inline", "other", "1")
        expansion_texts = []
        for prefix in payload["expansionGatePrefixes"]:
            body = prefix + "Notes🌱 tail"
            selected = await expansion_gate.select("needle", {
                long_ref: (TextChunk(0, len(body), body),),
                expansion_other_ref: (TextChunk(0, 200, "x" * 200),),
            })
            spans = selected[long_ref]
            expansion_texts.append("".join(body[span.start_char:span.end_char] for span in spans))
        prefixes = payload["expansionGatePrefixes"]
        assert expansion_texts == [prefixes[0], prefixes[1], prefixes[2] + "Notes🌱", prefixes[3] + "Notes🌱"]
        assert expansion_texts == ts["expansionGateTexts"]

        # 5. Features & section / JSON filters
        assert sorted(TermFeatures().extract(payload["featureText"])) == ts["features"]["terms"]
        assert sorted(BigramFeatures().extract(payload["featureText"])) == ts["features"]["bigrams"]
        before_doc = chr(10).join(["keep", "## End", "drop"])
        py_before = await BeforeSectionFilter(SectionBoundary("## End")).select(
            "q", {long_ref: (TextChunk(0, len(before_doc), before_doc, covers_source=True),)}
        )
        assert "".join(before_doc[s.start_char : s.end_char] for s in py_before[long_ref]) == ts["beforeText"]
        py_json = await JsonFieldFilter(JsonFieldConfig(fields=("a",))).select(
            "q", {long_ref: (TextChunk(0, len('{"a": 1, "b": 2}'), '{"a": 1, "b": 2}', covers_source=True),)}
        )
        assert "".join('{"a": 1, "b": 2}'[s.start_char : s.end_char] for s in py_json[long_ref]) == ts["jsonText"]

        py_section_inputs = {
            SourceRef(space, item["connection"], item["id"], "1"):
                (TextChunk(0, len(item["text"]), item["text"], covers_source=item["complete"]),)
            for item in section_docs
        }
        section_filter = RelevantSectionFilter(RelevantSectionConfig("Entry [", connection_ids=("inline",)))
        py_sections = await section_filter.select(payload["sectionQuery"], py_section_inputs)
        py_section_texts = {
            ref.source_id: [
                py_section_inputs[ref][0].text[span.start_char:span.end_char] for span in spans
            ]
            for ref, spans in py_sections.items()
        }
        assert py_section_texts == ts["sectionTexts"]
        assert py_section_texts["archive"] == [specific]
        assert py_section_texts["prefix"] == ["Beacon verified in a preceding entry.\n"]
        assert py_section_texts["repeated"] == [f"Entry [0]\n{common}\n"]
        for document in section_docs[3:]:
            assert py_section_texts[document["id"]] == [document["text"]]

        fallback_sections = SourceFallbackPassageFilter(
            section_filter, BeforeSectionFilter(SectionBoundary("## Appendix")),
        )
        fallback_spans = await fallback_sections.select(payload["sectionQuery"], py_section_inputs)
        fallback_texts = {
            ref.source_id: [py_section_inputs[ref][0].text[span.start_char:span.end_char] for span in spans]
            for ref, spans in fallback_spans.items()
        }
        assert fallback_texts == ts["fallbackSectionTexts"]
        assert fallback_texts["archive"] == [specific]
        assert fallback_texts["other-connection"] == [f"Entry [a]\n{common}\n{specific}"]
        assert fallback_texts["unrelated"] == py_section_texts["unrelated"]

        paragraph_filter = RelevantSectionFilter(RelevantSectionConfig(boundary="paragraph", scoring="bm25"))
        paragraphs = await paragraph_filter.select("Beacon", py_section_inputs)
        paragraph_texts = {
            ref.source_id: [py_section_inputs[ref][0].text[span.start_char:span.end_char] for span in spans]
            for ref, spans in paragraphs.items()
        }
        assert paragraph_texts == ts["paragraphTexts"]
        assert paragraph_texts["paragraphs"] == [paragraph_match]
        assert paragraph_texts["paragraphs-partial"] == [paragraph_doc]

        # 6. Fact conflict resolution & ActionExampleComposer
        r1 = MemoryRecord(
            MemoryRef(space, "f1", 1),
            "fact",
            "color",
            "alice",
            "alice",
            None,
            "blue",
            sources=(refs["s0_o0"],),
            claims=(Claim("color", "blue"),),
            effective_from=datetime(2026, 1, 1, tzinfo=timezone.utc),
        )
        r2 = MemoryRecord(
            MemoryRef(space, "f2", 1),
            "fact",
            "color",
            "alice",
            "alice",
            None,
            "green",
            sources=(refs["s0_o1"],),
            claims=(Claim("color", "green", {"links": [["corrects", "f1", 1]]}),),
            effective_from=datetime(2026, 2, 1, tzinfo=timezone.utc),
        )
        assert [r.memory_id for r in ExplicitCorrections().select((r1, r2))] == ts["resolvedExplicit"]
        r2_plain = MemoryRecord(
            r2.ref, r2.layer, r2.title, r2.subject, r2.speaker, r2.occurred_at, r2.content,
            sources=r2.sources, claims=(Claim("color", "green"),), effective_from=r2.effective_from,
        )
        assert [r.memory_id for r in LatestEffective(LatestFactConfig(predicates=("color",))).select((r1, r2_plain))] == ts["resolvedLatest"]

        ex_ev = Evidence(
            MemoryRef(space, "ex", 1),
            "example",
            "ex",
            "u",
            "u",
            None,
            1.0,
            layer="example",
            sources=(refs["s0_o0"],),
        )
        py_ex = await ActionExampleComposer(
            BudgetComposer(CompositionConfig(layer_limits={"example": 0})), replace_sources=True, max_examples=1
        ).compose(req, [ex_ev, evs["s0_o0"]])
        assert [e.layer or "source" for e in py_ex] == ts["exLayers"]
