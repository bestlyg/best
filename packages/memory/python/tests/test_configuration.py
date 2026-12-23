import asyncio
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from dataclasses import replace
from datetime import UTC, datetime

from best_memory import (
    AccessContext,
    BestMemory,
    Claim,
    Layer,
    MemoryRecord,
    MemoryRef,
    RecallTrace,
    Revision,
    Source,
    SourceRef,
    SpaceRef,
    WaitFor,
    assemble,
    builtin_registry,
    core_registry,
    default_config,
    resolve_config,
)
from best_memory.runtime import EmptyConfig
from best_memory.models import utcnow
from best_memory.ports import Model
from best_memory.runtime import PluginBinding, PluginSpec, ProcessingSchedule
from best_memory.plugins.views.contracts import DirectoryRef, Mount, ViewPlan
from best_memory.plugins.views.planning import ViewStrategy


class HostViewStrategy(ViewStrategy):
    """将测试请求的多个空间挂载到同一路径，验证运行时的可见范围。"""

    async def resolve(self, request, access):
        return ViewPlan(
            (
                Mount(
                    "/reports",
                    tuple(DirectoryRef("sql-memory", space, "episode") for space in request),
                ),
            )
        )


class FormationModel(Model):
    """返回可重复的提炼结果，供测试检验从来源到技能的证据链。"""

    async def complete(self, system, prompt):
        data = json.loads(prompt)
        if "source" in data:
            return json.dumps(
                [
                    {
                        "title": "Report format",
                        "content": data["source"],
                        "subject": data["speaker"],
                        "quote": data["source"],
                        "restriction": None,
                    }
                ]
            )
        if data["target_layer"] == "skill":
            return json.dumps(
                {"memories": [
                    {
                        "title": "Delivery process",
                        "content": "Export and verify format",
                        "parents": [0],
                        "replace": None, "operation": "create",
                    }
                ]}
            )
        return json.dumps(
            {"memories": [
                {
                    "title": "Report format",
                    "content": data["supports"][0]["content"],
                    "parents": [0],
                    "replace": 0 if data["targets"] else None,
                    "operation": "correct" if data["targets"] else "create",
                }
            ]}
        )


class ConfigurationTests(unittest.IsolatedAsyncioTestCase):
    """验证通过装配入口使用插件、视图和后台处理的契约。"""

    async def test_semantic_episode_formation_retains_member_versions_and_revokes_stale_evidence(self):
        from unittest.mock import AsyncMock
        from best_memory.models import SourceSelector

        space = SpaceRef("t", "semantic")
        access = AccessContext("t", "person", {space}, {space})
        texts = ("Atlas invoices use the blue ledger.", "Reconcile those invoices every Friday.",
                 "The Ridge trek starts at dawn.")
        sources = [
            Source(SourceRef(space, "inline", str(i), "1"), {"session": "daily", "ordinal": i},
                   speaker, datetime(2026, 1, i + 1, tzinfo=UTC), text)
            for i, (speaker, text) in enumerate(zip(("person", "guest", "person"), texts, strict=True))
        ]

        async def complete(system, prompt, *, schema):
            messages = json.loads(prompt)
            if "starts" in schema["properties"]:
                self.assertEqual([part["text"] for part in messages], list(texts))
                return {"starts": [2]}
            first = messages[0]
            return {"notes": [{
                "title": first["text"].split()[0], "subject": first["speaker"], "content": first["text"],
                "evidence": [{"index": 0, "quote": first["text"]}], "restriction": None,
            }]}

        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = complete
        registry = builtin_registry()
        registry.add("host.model", "model", EmptyConfig, lambda _: model)
        config = {"bindings": {
            "model": {"plugin_id": "host.model"},
            "semantic": {"plugin_id": "semantic.episode.review",
                         "dependencies": {"store": "store", "model": "model"}},
            "events": {"plugin_id": "review.processor", "dependencies": {"reviewer": "semantic"}},
        }, "processors": ["events"]}
        async with BestMemory(config, registry, environ={}) as app:
            await app.engine.observe(access, space, sources)
            first, second = await app.engine.run_processor(access, space, "events")
            event = await app.engine.store.record(first.ref)
            self.assertEqual(event.sources, (sources[0].ref, sources[1].ref))
            self.assertEqual(event.source_selectors, (SourceSelector(sources[0].ref, {
                "start_char": 0, "end_char": len(texts[0]),
            }),))
            self.assertEqual(event.claims[0].value["participants"], ["person", "guest"])
            self.assertEqual(event.claims[0].value["end"], sources[1].occurred_at.isoformat())
            hits = await app.engine.recall(access, "Atlas", 600, allowed_refs=frozenset({first.ref, *event.sources}))
            self.assertIn(first.ref, {hit.ref for hit in hits})
            self.assertFalse(await app.engine.run_processor(access, space, "events"))
            await app.engine.observe(access, space, [replace(sources[1], ref=replace(
                sources[1].ref, source_version="2"), text="Reconcile on Thursdays.")])
            self.assertIsNone(await app.engine.read_evidence(access, first.ref))
            self.assertIsNotNone(await app.engine.read_evidence(access, second.ref))
            self.assertEqual(model.complete_json.await_count, 3)

    async def test_semantic_episode_quote_body_keeps_attributed_conditions(self):
        from unittest.mock import AsyncMock

        space = SpaceRef("t", "quoted-event")
        access = AccessContext("t", "person", {space}, {space})
        time = datetime(2026, 1, 1, tzinfo=UTC)
        sources = [
            Source(SourceRef(space, "inline", str(i), "1"), {"session": "daily", "ordinal": i},
                   speaker, time, text)
            for i, (speaker, text) in enumerate((
                ("person", "I export Atlas as PDF only for signed invoices. Archive requests are separate."),
                ("guest", "Use CSV for Atlas drafts."),
            ))
        ]
        model = AsyncMock(spec=Model)
        quote = "I export Atlas as PDF only for signed invoices."
        model.complete_json.return_value = {"notes": [{
            "title": "Atlas export", "subject": "person", "content": "Atlas always uses PDF.",
            "evidence": [{"index": 1, "quote": sources[1].text}, {"index": 0, "quote": quote}],
            "restriction": None,
        }]}
        registry = builtin_registry()
        registry.add("host.model", "model", EmptyConfig, lambda _: model)
        config = {"bindings": {
            "model": {"plugin_id": "host.model"},
            "semantic": {"plugin_id": "semantic.episode.review",
                         "options": {"detect_boundaries": False, "body": "quotes"},
                         "dependencies": {"store": "store", "model": "model"}},
            "events": {"plugin_id": "review.processor", "dependencies": {"reviewer": "semantic"}},
        }, "processors": ["events"]}
        async with BestMemory(config, registry, environ={}) as app:
            await app.engine.observe(access, space, sources)
            event, = await app.engine.run_processor(access, space, "events")
            hits = await app.engine.recall(
                access, "Atlas signed invoices", 600,
                allowed_refs=frozenset((event.ref, *(source.ref for source in sources))),
            )
            recalled = next(hit for hit in hits if hit.ref == event.ref)
            self.assertEqual(recalled.text, f"{time.isoformat()} person: {quote}\n"
                                           f"{time.isoformat()} guest: {sources[1].text}")
            self.assertEqual([selector.source for selector in recalled.source_selectors],
                             [source.ref for source in sources])
            model.complete_json.assert_awaited_once()

    async def test_semantic_episode_segment_citations_resolve_repeated_text_and_reject_bad_indices(self):
        from unittest.mock import AsyncMock
        from best_memory.ports import ModelOutputLimitError

        space = SpaceRef("t", "episode-segment")
        access = AccessContext("t", "person", {space}, {space})
        quote = "Atlas exports PDF for signed invoices."
        source = Source(SourceRef(space, "inline", "report", "1"), {"session": "day", "ordinal": 0}, "person", None,
                        f"{quote}\n{quote}")
        follow_up = Source(SourceRef(space, "inline", "drafts", "1"), {"session": "day", "ordinal": 1},
                           "person", None, "Drafts go in CSV.")
        model = AsyncMock(spec=Model)
        note = {"title": "Atlas export", "subject": "person", "content": quote, "restriction": None}
        model.complete_json.side_effect = [
            ModelOutputLimitError("Truncated first pass"),
            {"notes": [
                {**note, "evidence": [{"index": 0, "segment": 1}]},
                {**note, "content": "Unverified schedule", "evidence": [{"index": 0, "segment": 4}]},
            ]},
            {"notes": [{**note, "content": follow_up.text, "evidence": [{"index": 0, "segment": 0}]}]},
        ]
        registry = builtin_registry()
        registry.add("host.model", "model", EmptyConfig, lambda _: model)
        config = {"bindings": {
            "model": {"plugin_id": "host.model"},
            "semantic": {"plugin_id": "semantic.episode.review",
                         "options": {"citation_mode": "segment", "detect_boundaries": False,
                                     "truncation_split_depth": 1},
                         "dependencies": {"store": "store", "model": "model"}},
            "events": {"plugin_id": "review.processor", "dependencies": {"reviewer": "semantic"}},
        }, "processors": ["events"]}
        async with BestMemory(config, registry, environ={}) as app:
            await app.engine.observe(access, space, [source, follow_up])
            event, = await app.engine.run_processor(access, space, "events")
            reviewed = await app.engine.read_evidence(access, event.ref)
            self.assertEqual(reviewed.text, f"{quote}\n{follow_up.text}")
            citation, remaining = reviewed.source_selectors
            self.assertEqual(citation.source, source.ref)
            self.assertEqual(citation.locator, {"start_char": len(quote) + 1, "end_char": len(source.text)})
            self.assertEqual(remaining.source, follow_up.ref)

    async def test_semantic_episode_citation_review_adds_only_verified_qualifications(self):
        from unittest.mock import AsyncMock

        space = SpaceRef("t", "qualification")
        access = AccessContext("t", "person", {space}, {space})
        first = Source(SourceRef(space, "inline", "first", "1"), {"session": "day", "ordinal": 0},
                       "person", None, "I export Atlas as PDF.")
        second = Source(SourceRef(space, "inline", "second", "1"), {"session": "day", "ordinal": 1},
                        "person", None, "Only for signed invoices. Drafts go in CSV.")
        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = [
            {"notes": [{
                "title": "Atlas export", "subject": "person", "content": "Atlas is exported as PDF.",
                "evidence": [{"index": 0, "quote": first.text}], "restriction": None,
            }]},
            {"evidence": [
                {"index": 0, "quote": first.text},
                {"index": 1, "quote": "Only for signed invoices."},
                {"index": 1, "quote": "Only for approved drafts."},
            ]},
        ]
        registry = builtin_registry()
        registry.add("host.model", "model", EmptyConfig, lambda _: model)
        config = {"bindings": {
            "model": {"plugin_id": "host.model"},
            "semantic": {"plugin_id": "semantic.episode.review",
                         "options": {"detect_boundaries": False, "review_citations": True},
                         "dependencies": {"store": "store", "model": "model"}},
            "events": {"plugin_id": "review.processor", "dependencies": {"reviewer": "semantic"}},
        }, "processors": ["events"]}
        async with BestMemory(config, registry, environ={}) as app:
            await app.engine.observe(access, space, (first, second))
            event, = await app.engine.run_processor(access, space, "events")
            recalled = await app.engine.read_evidence(access, event.ref)
            self.assertEqual(recalled.text, "Atlas is exported as PDF.\nFurther source quotations:\n"
                                           "person: Only for signed invoices.")
            self.assertEqual([s.source for s in recalled.source_selectors], [first.ref, second.ref])
            start = recalled.source_selectors[1].locator["start_char"]
            end = recalled.source_selectors[1].locator["end_char"]
            self.assertEqual(second.text[start:end], "Only for signed invoices.")
            await app.engine.observe(access, space, [replace(second, ref=replace(
                second.ref, source_version="2"), text="Use CSV for all Atlas invoices.")])
            self.assertIsNone(await app.engine.read_evidence(access, event.ref))

    async def test_request_criteria_retains_only_the_scoped_user_quote(self):
        from unittest.mock import AsyncMock

        space = SpaceRef("t", "requests")
        access = AccessContext("t", "person", {space}, {space})
        instruction = "Find a workshop that starts after 6 p.m. and has step-free access."
        source = Source(SourceRef(space, "inline", "request", "1"), {}, "user", None,
                        f"Could you help? {instruction}")
        assistant = Source(SourceRef(space, "inline", "proposal", "1"), {}, "assistant", None,
                           "Try a morning workshop with steps.")
        model = AsyncMock(spec=Model)
        model.complete_json.return_value = {"requests": [
            {"index": 0, "quote": instruction},
            {"index": 0, "quote": assistant.text},
        ], "restrictions": []}
        registry = builtin_registry()
        registry.add("host.model", "model", EmptyConfig, lambda _: model)
        config = {
            "bindings": {
                "model": {"plugin_id": "host.model"},
                "criteria": {"plugin_id": "request.criteria.review",
                             "dependencies": {"store": "store", "model": "model"}},
                "requests": {"plugin_id": "review.processor", "dependencies": {"reviewer": "criteria"}},
            },
            "processors": ["requests"],
        }
        async with BestMemory(config, registry, environ={}) as app:
            await app.engine.observe(access, space, [source, assistant])
            receipt, = await app.engine.run_processor(access, space, "requests")
            payload = json.loads(model.complete_json.call_args.args[1])
            self.assertEqual(len(payload), 1)
            self.assertEqual(payload[0]["text"], source.text)
            record = await app.engine.store.record(receipt.ref)
            self.assertEqual(record.layer, Layer.EPISODE)
            self.assertEqual(record.speaker, "user")
            self.assertEqual(record.sources, (source.ref,))
            selector, = record.source_selectors
            self.assertEqual(source.text[selector.locator["start_char"]:selector.locator["end_char"]], instruction)
            self.assertIn(receipt.ref, {item.ref for item in await app.engine.recall(access, "workshop", 2000)})
            self.assertFalse(await app.engine.run_processor(access, space, "requests"))
            await app.engine.observe(access, space, [replace(
                source, ref=replace(source.ref, source_version="2"), text="Any workshop will do.",
            )])
            self.assertIsNone(await app.engine.read_evidence(access, receipt.ref))

    async def test_semantic_episode_records_only_decisions_with_two_grounded_roles(self):
        from unittest.mock import AsyncMock

        space = SpaceRef("t", "replies")
        access = AccessContext("t", "person", {space}, {space})
        messages = [
            ("assistant", "Use PDF for reports."),
            ("user", "No, I will keep CSV."),
            ("assistant", "Try ODS for team drafts."),
            ("user", "I will use ODS only for team drafts."),
            ("assistant", "Try JSON for invoices."),
            ("user", "Thanks for the idea."),
        ]
        rows = [
            Source(SourceRef(space, "inline", str(i), "1"), {"session": "day", "ordinal": i}, role, None, text)
            for i, (role, text) in enumerate(messages)
        ]
        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = [
            {"notes": []},
            {"decisions": [
                {"pair": 0, "outcome": "rejected", "proposal_quote": rows[0].text, "response_quote": rows[1].text},
                {"pair": 1, "outcome": "qualified", "proposal_quote": rows[2].text, "response_quote": rows[3].text},
                {"pair": 2, "outcome": "accepted", "proposal_quote": rows[4].text, "response_quote": rows[3].text},
            ]},
        ]
        registry = builtin_registry()
        registry.add("host.model", "model", EmptyConfig, lambda _: model)
        config = {"bindings": {
            "model": {"plugin_id": "host.model"},
            "semantic": {"plugin_id": "semantic.episode.review",
                         "options": {"detect_boundaries": False, "decision_roles": ["assistant", "user"]},
                         "dependencies": {"store": "store", "model": "model"}},
            "events": {"plugin_id": "review.processor", "dependencies": {"reviewer": "semantic"}},
        }, "processors": ["events"]}
        async with BestMemory(config, registry, environ={}) as app:
            await app.engine.observe(access, space, rows)
            event, = await app.engine.run_processor(access, space, "events")
            evidence = await app.engine.read_evidence(access, event.ref)
            self.assertEqual(evidence.text.splitlines(), [
                "Explicit replies to proposals:",
                "Outcome: rejected", "Proposal: assistant: Use PDF for reports.",
                "Response: user: No, I will keep CSV.",
                "Outcome: qualified", "Proposal: assistant: Try ODS for team drafts.",
                "Response: user: I will use ODS only for team drafts.",
            ])
            self.assertEqual([s.source for s in evidence.source_selectors], [r.ref for r in rows[:4]])
            record = await app.engine.store.record(event.ref)
            decisions = [claim for claim in record.claims if claim.predicate == "episode.decision"]
            self.assertEqual([claim.value for claim in decisions], ["rejected", "qualified"])
            self.assertEqual(decisions[1].qualifiers["response"]["source_id"], rows[3].ref.source_id)
            await app.engine.observe(access, space, [replace(rows[3], ref=replace(
                rows[3].ref, source_version="2"), text="I will keep CSV for team drafts.")])
            self.assertIsNone(await app.engine.read_evidence(access, event.ref))

    async def test_standalone_semantic_decision_retains_only_its_two_exact_dependencies(self):
        from unittest.mock import AsyncMock

        space = SpaceRef("t", "standalone")
        access = AccessContext("t", "person", {space}, {space})
        outside = AccessContext("t", "outside", set(), set())
        proposal, response, unrelated = [
            Source(SourceRef(space, "inline", key, "1"), {"session": "day", "ordinal": i}, role, None, text)
            for i, (key, role, text) in enumerate((
                ("proposal", "assistant", "Use PDF for invoices."),
                ("response", "user", "Yes, but only for suppliers."),
                ("unrelated", "user", "Next meeting is Tuesday."),
            ))
        ]

        async def complete(system, prompt, *, schema):
            items = json.loads(prompt)
            if "decisions" in schema["properties"]:
                pair, = items
                return {"decisions": [{
                    "pair": 0, "outcome": "qualified" if pair["response"].startswith("Yes") else "rejected",
                    "proposal_quote": pair["proposal"], "response_quote": pair["response"],
                }]}
            return {"notes": [{
                "title": "Meeting", "subject": items[-1]["speaker"], "content": items[-1]["text"],
                "evidence": [{"index": len(items) - 1, "quote": items[-1]["text"]}], "restriction": None,
            }]}

        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = complete
        registry = builtin_registry()
        registry.add("host.model", "model", EmptyConfig, lambda _: model)
        config = {"bindings": {
            "model": {"plugin_id": "host.model"},
            "semantic": {"plugin_id": "semantic.episode.review",
                         "options": {"detect_boundaries": False, "decision_storage": "standalone",
                                     "decision_roles": ["assistant", "user"]},
                         "dependencies": {"store": "store", "model": "model"}},
            "events": {"plugin_id": "semantic.window.processor", "options": {"size": 4},
                       "dependencies": {"reviewer": "semantic"}},
        }, "processors": ["events"]}
        with TemporaryDirectory() as root:
            config["bindings"]["store"] = {"plugin_id": "sqlite.store",
                                           "options": {"path": str(Path(root) / "memory.sqlite3")}}
            config["bindings"]["files"] = {"plugin_id": "local.files",
                                           "options": {"path": str(Path(root) / "bodies")}}
            async with BestMemory(config, registry, environ={}) as app:
                engine = app.engine
                await engine.observe(access, space, (proposal, response, unrelated))
                records = [await engine.store.record(receipt.ref)
                           for receipt in await engine.run_processor(access, space, "events")]
                ordinary, decision = sorted(records, key=lambda item: len(item.sources), reverse=True)
                self.assertEqual(decision.sources, (proposal.ref, response.ref))
                self.assertFalse(any(claim.predicate == "episode.decision" for claim in ordinary.claims))
                self.assertIsNone(await engine.read_evidence(outside, decision.ref))
                self.assertIn("only for suppliers", (await engine.read_evidence(access, decision.ref)).text)

                changed = replace(unrelated, ref=replace(unrelated.ref, source_version="2"),
                                  text="Next meeting is Wednesday.")
                await engine.observe(access, space, (changed,))
                event, = await engine.run_processor(access, space, "events")
                self.assertEqual(event.ref.memory_id, ordinary.ref.memory_id)
                self.assertIsNotNone(await engine.read_evidence(access, decision.ref))

            async with BestMemory(config, registry, environ={}) as app:
                engine = app.engine
                evidence = await engine.read_evidence(access, decision.ref)
                self.assertEqual([item.source for item in evidence.source_selectors], [proposal.ref, response.ref])
                revised = replace(response, ref=replace(response.ref, source_version="2"), text="No, use CSV.")
                await engine.observe(access, space, (revised,))
                self.assertIsNone(await engine.read_evidence(access, decision.ref))
                replacements = [await engine.store.record(receipt.ref)
                                for receipt in await engine.run_processor(access, space, "events")]
                new_decision, = [item for item in replacements if item.sources == (proposal.ref, revised.ref)]
                self.assertIn("Outcome: rejected", (await engine.read_evidence(access, new_decision.ref)).text)

    async def test_semantic_windows_rebuild_current_members_after_separate_writes(self):
        from unittest.mock import AsyncMock

        space = SpaceRef("t", "incremental")
        access = AccessContext("t", "person", {space}, {space})
        now = datetime(2026, 1, 1, tzinfo=UTC)
        first = Source(SourceRef(space, "inline", "first", "1"), {"session": "day", "ordinal": 0},
                       "person", now, "Atlas reconciliation")
        second = Source(SourceRef(space, "inline", "second", "1"), {"session": "day", "ordinal": 1},
                        "person", now, "Reconcile on Friday")
        untouched = Source(SourceRef(space, "inline", "other", "1"), {"session": "day", "ordinal": 4},
                           "person", now, "A different window")

        async def complete(system, prompt, *, schema):
            if "starts" in schema["properties"]:
                return {"starts": []}
            messages = json.loads(prompt)
            return {"notes": [{"title": messages[0]["text"], "subject": "person",
                               "content": "\n".join(item["text"] for item in messages),
                               "evidence": [{"index": i, "quote": item["text"]} for i, item in enumerate(messages)],
                               "restriction": None}]}

        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = complete
        registry = builtin_registry()
        registry.add("host.model", "model", EmptyConfig, lambda _: model)
        config = {"bindings": {
            "model": {"plugin_id": "host.model"},
            "semantic": {"plugin_id": "semantic.episode.review", "dependencies": {"store": "store", "model": "model"}},
            "events": {"plugin_id": "semantic.window.processor", "options": {"size": 4},
                       "dependencies": {"reviewer": "semantic"}},
        }, "processors": ["events"], "eager_processors": ["events"]}
        async with BestMemory(config, registry, environ={}) as app:
            async def write(*sources):
                receipts = await app.engine.observe(access, space, sources)
                return [await app.engine.store.record(item.ref) for item in receipts if isinstance(item.ref, MemoryRef)]

            initial, independent = await write(first, untouched)
            joined, = await write(second)
            self.assertEqual(joined.ref, replace(initial.ref, version=2))
            self.assertEqual(joined.sources, (first.ref, second.ref))
            correction = replace(second, ref=replace(second.ref, source_version="2"), text="Reconcile on Thursday")
            corrected, = await write(correction)
            self.assertEqual(corrected.ref, replace(initial.ref, version=3))
            self.assertEqual(corrected.sources, (first.ref, correction.ref))
            self.assertIsNone(await app.engine.read_evidence(access, joined.ref))

            moved = replace(correction, ref=replace(correction.ref, source_version="3"),
                            locator={"session": "different", "ordinal": 0})
            alone, new_window = sorted(await write(moved), key=lambda row: row.sources[0].source_id)
            self.assertEqual(alone.ref, replace(initial.ref, version=4))
            self.assertEqual(alone.sources, (first.ref,))
            self.assertEqual(new_window.sources, (moved.ref,))
            removed, = await write(replace(moved, ref=replace(moved.ref, source_version="4"),
                                           text=None, withdrawn=True))
            self.assertTrue(removed.withdrawn)
            self.assertIsNone(await app.engine.read_evidence(access, new_window.ref))
            self.assertIsNotNone(await app.engine.read_evidence(access, independent.ref))
            self.assertFalse(await app.engine.run_processor(access, space, "events"))

    async def test_boundary_decision_follows_versions_across_formation_windows(self):
        from unittest.mock import AsyncMock

        space = SpaceRef("t", "seam")
        access = AccessContext("t", "person", {space}, {space})
        opening = Source(SourceRef(space, "inline", "opening", "1"), {"session": "day", "ordinal": 0},
                         "user", None, "We need to send the invoices.")
        proposal = Source(SourceRef(space, "inline", "proposal", "1"), {"session": "day", "ordinal": 1},
                          "assistant", None, "Use PDF for invoices.")
        response = Source(SourceRef(space, "inline", "response", "1"), {"session": "day", "ordinal": 2},
                          "user", None, "Yes, use PDF for invoices.")

        segmented = False

        async def complete(system, prompt, *, schema):
            nonlocal segmented
            messages = json.loads(prompt)
            if "starts" in schema["properties"]:
                # 相同历史再次经历模型切分时可能得到不同划分。
                starts = [1] if segmented else []
                segmented = True
                return {"starts": starts}
            if "decisions" in schema["properties"]:
                pair, = messages
                return {"decisions": [{
                    "pair": 0, "outcome": "accepted" if pair["response"].startswith("Yes") else "rejected",
                    "proposal_quote": pair["proposal"], "response_quote": pair["response"],
                }]}
            if messages[0]["text"] == opening.text:
                return {"notes": [{
                    "title": "Invoice preparation", "subject": "invoices", "content": opening.text,
                    "evidence": [{"index": 0, "quote": opening.text}], "restriction": None,
                }]}
            return {"notes": []}

        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = complete
        registry = builtin_registry()
        registry.add("host.model", "model", EmptyConfig, lambda _: model)
        config = {"bindings": {
            "model": {"plugin_id": "host.model"},
            "semantic": {"plugin_id": "semantic.episode.review",
                         "options": {"decision_roles": ["assistant", "user"]},
                         "dependencies": {"store": "store", "model": "model"}},
            "events": {"plugin_id": "semantic.window.processor",
                       "options": {"size": 2, "boundary_decisions": True},
                       "dependencies": {"reviewer": "semantic"}},
        }, "processors": ["events"]}
        async with BestMemory(config, registry, environ={}) as app:
            engine = app.engine
            await engine.observe(access, space, (opening, proposal))
            left, = await engine.run_processor(access, space, "events")
            self.assertEqual((await engine.store.record(left.ref)).sources, (opening.ref, proposal.ref))
            await engine.observe(access, space, (response,))
            accepted, = await engine.run_processor(access, space, "events")
            evidence = await engine.read_evidence(access, accepted.ref)
            self.assertIn("Outcome: accepted", evidence.text)
            self.assertEqual([span.source for span in evidence.source_selectors], [proposal.ref, response.ref])

            corrected = replace(response, ref=replace(response.ref, source_version="2"), text="No, keep CSV.")
            await engine.observe(access, space, (corrected,))
            rejected, = await engine.run_processor(access, space, "events")
            self.assertEqual(rejected.ref, replace(accepted.ref, version=2))
            self.assertIsNone(await engine.read_evidence(access, accepted.ref))
            evidence = await engine.read_evidence(access, rejected.ref)
            self.assertIn("Outcome: rejected", evidence.text)
            self.assertEqual([span.source for span in evidence.source_selectors], [proposal.ref, corrected.ref])

            moved = replace(corrected, ref=replace(corrected.ref, source_version="3"),
                            locator={"session": "different", "ordinal": 2})
            await engine.observe(access, space, (moved,))
            removed, = await engine.run_processor(access, space, "events")
            self.assertTrue((await engine.store.record(removed.ref)).withdrawn)
            self.assertIsNone(await engine.read_evidence(access, rejected.ref))
            unchanged = await engine.read_evidence(access, left.ref)
            self.assertEqual(unchanged.text, opening.text)
            self.assertFalse(await engine.run_processor(access, space, "events"))

    async def test_semantic_scene_groups_events_across_sessions_and_expands_only_visible_members(self):
        from unittest.mock import AsyncMock
        from best_memory.ports import EvidenceExpander
        from best_memory.plugins.retrieval.ranking import BudgetRanker

        space = SpaceRef("t", "scenes")
        access = AccessContext("t", "person", {space}, {space})
        texts = ("Atlas shipment delivery milestone", "Atlas shipment delivery window", "Atlas shipment delivery dock",
                 "Atlas shipment delivery cancelled")
        long_window = texts[1] + " | " + "omitted-detail " * 150
        sources = [
            Source(SourceRef(space, "inline", str(i), "1"), {"session": str(i), "ordinal": 0},
                   "person", datetime(2026, 1, i + 1, tzinfo=UTC), long_window if i == 1 else text)
            for i, text in enumerate(texts)
        ]

        async def complete(system, prompt, *, schema):
            data = json.loads(prompt)
            if "merge" in schema["properties"]:
                return {"merge": "cancelled" not in data["event"]}
            first, = data
            quote = first["text"].partition(" | ")[0]
            return {"notes": [{
                "title": "Atlas shipment", "subject": first["speaker"], "content": quote,
                "evidence": [{"index": 0, "quote": quote}], "restriction": None,
            }]}

        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = complete
        ranker = AsyncMock(spec=BudgetRanker, wraps=BudgetRanker())
        ranker.uses_model = False
        ranker.rank_scoped.side_effect = BudgetRanker().rank_scoped
        registry = builtin_registry()
        registry.add("host.model", "model", EmptyConfig, lambda _: model)
        registry.add("host.ranker", "ranker", EmptyConfig, lambda _: ranker)
        config = {"bindings": {
            "model": {"plugin_id": "host.model"},
            "semantic": {"plugin_id": "semantic.episode.review",
                         "dependencies": {"store": "store", "model": "model"}},
            "events": {"plugin_id": "review.processor", "dependencies": {"reviewer": "semantic"}},
            "clusters": {"plugin_id": "semantic.scene.curate", "dependencies": {"model": "model"}},
            "scenes": {"plugin_id": "curate.processor", "dependencies": {"curator": "clusters"}},
            "repair": {"plugin_id": "semantic.scene.repair"},
            "related_events": {"plugin_id": "semantic.scene.expand", "dependencies": {"store": "store"}},
            "scene_sources": {"plugin_id": "semantic.scene.expand", "dependencies": {"store": "store"},
                              "options": {"target": "source"}},
            "scene_quotes": {"plugin_id": "semantic.scene.expand", "dependencies": {"store": "store"},
                             "options": {"target": "quote"}},
            "scene_ranker": {"plugin_id": "host.ranker"},
            "recall": {"dependencies": {"expanders": ["related_events"], "ranker": "scene_ranker"}},
        }, "processors": ["events", "scenes", "repair"]}
        async with BestMemory(config, registry, environ={}) as app:
            episodes, scenes = [], []
            for source in sources:
                await app.engine.observe(access, space, [source])
                episode, = await app.engine.run_processor(access, space, "events")
                scene, = await app.engine.run_processor(access, space, "scenes")
                episodes.append(episode.ref)
                scenes.append(scene.ref)
            first, _, merged, separate = scenes
            self.assertEqual((merged.memory_id, merged.version), (first.memory_id, 3))
            self.assertNotEqual(merged.memory_id, separate.memory_id)
            current = await app.engine.store.record(merged)
            self.assertEqual(current.parents, tuple(episodes[:3]))
            hits = await app.engine.recall(access, "milestone", 1000)
            self.assertIn(episodes[1], {item.ref for item in hits})
            allowed = frozenset({merged, *episodes, sources[0].ref, sources[1].ref})
            narrow = await app.engine.recall(access, "milestone", 1000, allowed_refs=allowed)
            self.assertNotIn(episodes[1], {item.ref for item in narrow})

            event_expanders = app.engine.recall_strategy.expanders
            app.engine.recall_strategy.expanders = (app.runtime.get("scene_sources", EvidenceExpander),)
            whole = await app.engine.recall(access, "milestone", 4000)
            self.assertIn((sources[1].ref, long_window), {(item.ref, item.text) for item in whole})
            self.assertNotIn(episodes[1], {item.ref for item in whole})

            quotes = app.runtime.get("scene_quotes", EvidenceExpander)
            app.engine.recall_strategy.expanders = ()
            original = await app.engine.recall(access, "milestone", 1000)
            app.engine.recall_strategy.delivery_expander = quotes
            appended = await app.engine.recall(access, "milestone", 1000)
            self.assertEqual(
                [(item.ref, item.text) for item in appended[:len(original)]],
                [(item.ref, item.text) for item in original],
            )
            cited, = [item for item in appended if item.ref == sources[1].ref]
            self.assertEqual(cited.text, texts[1])
            self.assertEqual([(span.start_char, span.end_char) for span in cited.spans], [(0, len(texts[1]))])
            restricted = await app.engine.recall(access, "milestone", 1000, allowed_refs=allowed)
            self.assertNotIn(sources[1].ref, {item.ref for item in restricted})
            app.engine.recall_strategy.delivery_expander = None
            app.engine.recall_strategy.expanders = (*event_expanders, quotes)

            async def withdraw_during_rank(*args):
                self.assertTrue({episodes[1], sources[1].ref} <= {item.ref for item in args[2]})
                await app.engine.observe(access, space, [replace(sources[2], ref=replace(
                    sources[2].ref, source_version="2"), text=None, withdrawn=True)])
                return await BudgetRanker().rank_scoped(*args)

            ranker.rank_scoped.side_effect = withdraw_during_rank
            checked = await app.engine.recall(access, "milestone", 1000)
            self.assertIn(sources[0].ref, {item.ref for item in checked})
            self.assertTrue({episodes[1], sources[1].ref}.isdisjoint(item.ref for item in checked))
            app.engine.recall_strategy.expanders = event_expanders
            self.assertIsNone(await app.engine.read_evidence(access, merged))
            self.assertIsNotNone(await app.engine.read_evidence(access, episodes[1]))

            repaired, = await app.engine.run_processor(access, space, "repair")
            self.assertEqual(repaired.ref, replace(merged, version=4))
            row = await app.engine.store.record(repaired.ref)
            self.assertEqual(row.parents, tuple(episodes[:2]))
            self.assertNotIn(texts[2], row.content)
            self.assertIsNotNone(await app.engine.read_evidence(access, repaired.ref))
            self.assertTrue(await app.engine.read_evidence(access, separate))
            ranker.rank_scoped.side_effect = BudgetRanker().rank_scoped
            restored = await app.engine.recall(access, "milestone", 1000)
            self.assertIn(episodes[1], {item.ref for item in restored})
            await app.engine.observe(access, space, [replace(source, ref=replace(source.ref, source_version="2"),
                                           text=None, withdrawn=True) for source in sources[:2]])
            retired, = await app.engine.run_processor(access, space, "repair")
            self.assertTrue((await app.engine.store.record(retired.ref)).withdrawn)
            self.assertIsNone(await app.engine.read_evidence(access, repaired.ref))

    async def test_scene_groups_preserve_subject_across_speakers_and_isolate_other_threads(self):
        from unittest.mock import AsyncMock

        space = SpaceRef("t", "grouped-scenes")
        access = AccessContext("t", "person", {space}, {space})

        async def complete(system, prompt, *, schema):
            if "merge" in schema["properties"]:
                return {"merge": True}
            source, = json.loads(prompt)
            return {"notes": [{
                "title": "Atlas shipment", "subject": source["speaker"], "content": source["text"],
                "evidence": [{"index": 0, "quote": source["text"]}], "restriction": None,
            }]}

        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = complete
        registry = builtin_registry()
        registry.add("host.model", "model", EmptyConfig, lambda _: model)
        config = {"bindings": {
            "model": {"plugin_id": "host.model"},
            "reviewer": {"plugin_id": "semantic.episode.review", "options": {"scene_group_locator_key": "thread"},
                         "dependencies": {"store": "store", "model": "model"}},
            "events": {"plugin_id": "review.processor", "dependencies": {"reviewer": "reviewer"}},
            "clusters": {"plugin_id": "semantic.scene.curate", "dependencies": {"model": "model"}},
            "scenes": {"plugin_id": "curate.processor", "dependencies": {"curator": "clusters"}},
            "repair": {"plugin_id": "semantic.scene.repair"},
        }, "processors": ["events", "scenes", "repair"]}

        async with BestMemory(config, registry, environ={}) as app:
            episodes, scenes, sources = [], [], []
            for i, (speaker, group) in enumerate((("Alice", "dispatch"), ("Bob", "dispatch"),
                                                  ("Alice", "other"), ("Alice", None))):
                locator = {"session": str(i), "ordinal": 0}
                if group is not None:
                    locator["thread"] = group
                source = Source(SourceRef(space, "inline", str(i), "1"), locator,
                                speaker, datetime(2026, 1, i + 1, tzinfo=UTC), f"Atlas shipment milestone {i}")
                sources.append(source)
                await app.engine.observe(access, space, [source])
                episode, = await app.engine.run_processor(access, space, "events")
                scene, = await app.engine.run_processor(access, space, "scenes")
                episodes.append(episode.ref)
                scenes.append(scene.ref)

            first, merged, other, ungrouped = scenes
            self.assertEqual(merged, replace(first, version=2))
            self.assertEqual(len({merged.memory_id, other.memory_id, ungrouped.memory_id}), 3)
            record = await app.engine.store.record(merged)
            self.assertEqual((record.subject, record.parents), ("Alice", tuple(episodes[:2])))
            await app.engine.observe(access, space, [replace(
                sources[1], ref=replace(sources[1].ref, source_version="2"), text=None, withdrawn=True,
            )])
            repaired, = await app.engine.run_processor(access, space, "repair")
            repaired_record = await app.engine.store.record(repaired.ref)
            self.assertEqual(repaired_record.parents, (episodes[0],))
            self.assertIn(Claim("scene.group", "dispatch"), repaired_record.claims)

    async def test_scene_profile_keeps_inference_and_temporary_state_separate_from_facts(self):
        from unittest.mock import AsyncMock
        from datetime import timedelta

        space = SpaceRef("t", "profile-scene")
        access = AccessContext("t", "person", {space}, {space})
        observed = datetime(2026, 1, 1, tzinfo=UTC)
        texts = ("I chose delivery on Friday.", "I repeated the delivery booking for Friday.",
                 "I chose another Friday slot.", "The following delivery needs a different day.")
        sources = [Source(SourceRef(space, "inline", str(i), "1"), {"session": session, "ordinal": i},
                          "person", observed - timedelta(days=1) if i == 1 else observed, text)
                   for i, (session, text) in enumerate(
            zip(("first", "first", "second", "second"), texts, strict=True)
        )]

        def complete(system, prompt, *, schema):
            rows = json.loads(prompt)
            return {"assessments": [{
                "kind": "hypothesis", "statement": "Usually chooses Friday delivery.", "condition": "Parcel delivery",
                "window": [],
                "citations": [{"index": row["index"], "quote": row["text"],
                               "role": "counter" if row["text"] == texts[3] else "support"} for row in rows],
            }]}

        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = complete
        registry = builtin_registry()
        registry.add("host.model", "model", EmptyConfig, lambda _: model)
        config = {"bindings": {
            "model": {"plugin_id": "host.model"},
            "assessment": {"plugin_id": "semantic.scene.profile",
                           "options": {"max_chars": sum(len(texts[i]) for i in (0, 2, 3))},
                           "dependencies": {"store": "store", "model": "model"}},
            "profiles": {"plugin_id": "curate.processor", "dependencies": {"curator": "assessment"}},
        }, "processors": ["profiles"]}
        async with BestMemory(config, registry, environ={}) as app:
            await app.engine.observe(access, space, sources)
            episodes = []
            for i, source in enumerate(sources):
                ref = MemoryRef(space, f"event-{i}", 1)
                await app.engine.publish(access, Revision(MemoryRecord(
                    ref, Layer.EPISODE, "Delivery", "person", "person", observed, source.text, sources=(source.ref,),
                ), 0, f"event-{i}"))
                episodes.append(ref)

            async def publish_scene(version, members):
                ref = MemoryRef(space, "delivery", version)
                await app.engine.publish(access, Revision(MemoryRecord(
                    ref, "semantic_scene", "Delivery", "person", "person", observed, "Delivery appointments.",
                    parents=tuple(members),
                ), version - 1, f"scene-{version}"))
                return await app.engine.run_processor(access, space, "profiles")

            self.assertFalse(await publish_scene(1, episodes[:2]))
            # 旧预约补录到最后，预算仍应保留两次较新的观察和反证。
            hypothesis, = await publish_scene(2, (episodes[0], episodes[2], episodes[3], episodes[1]))
            row = await app.engine.store.record(hypothesis.ref)
            self.assertEqual(row.layer, "profile_inference")
            self.assertEqual(row.claims[0].qualifiers["status"], "contested")
            self.assertEqual({sources[i].ref for i in (0, 2, 3)}, {item.source for item in row.source_selectors})
            self.assertIsNotNone(await app.engine.read_evidence(access, row.ref))

            model.complete_json.side_effect = None
            temporary = {
                "kind": "temporary", "statement": "Changing delivery day for the next parcel.",
                "window": [(observed + timedelta(days=1)).isoformat(), (observed + timedelta(days=3)).isoformat()],
                "condition": "Next parcel", "citations": [{"index": 0, "quote": texts[3], "role": "support"}],
            }
            duplicate = {**temporary, "citations": [*temporary["citations"],
                         {"index": 0, "quote": texts[3], "role": "counter"}]}
            model.complete_json.return_value = {"assessments": [duplicate]}
            self.assertFalse(await publish_scene(3, episodes[3:]))
            model.complete_json.return_value = {"assessments": [temporary]}
            state, = await publish_scene(4, episodes[3:])
            self.assertIsNone(await app.engine.read_evidence(access, hypothesis.ref))
            self.assertEqual((await app.engine.store.record(state.ref)).layer, "profile_state")
            self.assertIsNone(await app.engine.read_evidence(access, state.ref, at=observed))
            self.assertIsNotNone(await app.engine.read_evidence(access, state.ref, at=observed + timedelta(days=1)))
            self.assertIsNone(await app.engine.read_evidence(access, state.ref, at=observed + timedelta(days=3)))

    async def test_advanced_keeps_a_fact_with_its_source_and_can_restore_shared_coverage(self):
        from unittest.mock import AsyncMock
        from best_memory.ports import EmbeddingModel, Ranker

        space = SpaceRef("t", "evidence")
        access = AccessContext("t", "reader", {space}, {space})
        original = Source(SourceRef(space, "inline", "origin", "1"), {}, "tool", None, "Atlas arrives Friday")
        aside = replace(original, ref=replace(original.ref, source_id="aside"), text="Atlas has a blue label")
        fact = MemoryRecord(MemoryRef(space, "arrival", 1), "fact", "Atlas arrival", "tool",
                            "Atlas", None, "Atlas delivery is scheduled for Friday", sources=(original.ref,))
        encoder = AsyncMock(spec=EmbeddingModel)
        encoder.embed.side_effect = lambda texts: [(1.0, 0.0) for _ in texts]
        encoder.embed_query.return_value = (1.0, 0.0)
        model = AsyncMock(spec=Model)
        ranker = AsyncMock(spec=Ranker)
        ranker.uses_model = False
        order = {ref: i for i, ref in enumerate((original.ref, fact.ref, aside.ref))}
        ranker.rank_scoped.side_effect = lambda access, query, items, budget: sorted(
            items, key=lambda item: order[item.ref],
        )
        for options, second in (({}, fact.ref), ({"coverage_exempt_layers": ()}, aside.ref)):
            async with BestMemory.advanced(encoder, model, reranker=ranker, **options) as app:
                await app.engine.observe(access, space, [original, aside], wait_for=WaitFor.INDEXED)
                await app.engine.publish(access, Revision(fact, 0, "atlas-arrival"))
                hits = await app.engine.recall(access, "Atlas", 1000, limit=2)
                self.assertEqual([hit.ref for hit in hits], [original.ref, second])

    async def test_advanced_offline_routes_messages_and_projects_oversized_documents(self):
        from best_memory.models import identity

        space = SpaceRef("t", "local")
        access = AccessContext("t", "person", {space}, {space})
        note = Source(SourceRef(space, "inline", "note", "1"), {}, "user", None, "Use the west gate")
        doc = Source(SourceRef(space, "inline", "file", "1"), {"source_kind": "document"},
                     "user", None, "preface " * 80 + "Atlas code 812" + " appendix" * 80)
        async with BestMemory.advanced() as app:
            await app.engine.observe(access, space, [note, doc])
            episode = MemoryRef(space, identity("episode", "inline", "note"), 1)
            self.assertEqual((await app.engine.store.record(episode)).sources, (note.ref,))
            self.assertIsNone(await app.engine.store.current(
                MemoryRef(space, identity("episode", "inline", "file"), 1)))
            hits = await app.engine.recall(access, "Atlas", 80, overhead=lambda item, i: 10)
            self.assertEqual([hit.ref for hit in hits], [doc.ref])
            self.assertIn("Atlas", hits[0].text)
            self.assertTrue(hits[0].spans)
            self.assertLessEqual(len(hits[0].text), 70)
            withdrawn = replace(note, ref=replace(note.ref, source_version="2"), withdrawn=True, text=None)
            await app.engine.observe(access, space, [withdrawn])
            self.assertFalse(await app.engine.recall(access, "west", 100))
        with self.assertRaises(ValueError):
            BestMemory.advanced(profile_updates=True)

    async def test_advanced_routes_only_after_checking_authorized_evidence(self):
        from unittest.mock import AsyncMock
        from best_memory.ports import EmbeddingModel, Ranker

        space = SpaceRef("t", "search")
        access = AccessContext("t", "person", {space}, {space})
        exact = Source(SourceRef(space, "inline", "a", "1"), {"source_kind": "document"},
                       "user", None, "Atlas project")
        partial = replace(exact, ref=replace(exact.ref, source_id="b"), text="Atlas projectors")
        encoder = AsyncMock(spec=EmbeddingModel)
        encoder.embed.side_effect = lambda texts: [(1.0, 0.0) for _ in texts]
        encoder.embed_query.return_value = (1.0, 0.0)
        model = AsyncMock(spec=Model)
        ranker = AsyncMock(spec=Ranker)
        ranker.uses_model = ranker.include_unranked = True
        ranker.rank_scoped.side_effect = lambda scope, query, items, budget: items
        async with BestMemory.advanced(encoder, model, reranker=ranker) as app:
            await app.engine.observe(access, space, [exact, partial], wait_for=WaitFor.INDEXED)
            model.complete_json.assert_not_awaited()
            trace = RecallTrace()
            hits = await app.engine.recall(access, '"Atlas project"', 100, trace=trace,
                                           allowed_refs=frozenset({exact.ref}))
            self.assertEqual([hit.ref for hit in hits], [exact.ref])
            self.assertIn(("retrievers_skipped", 1), trace.stages)
            encoder.embed_query.assert_not_awaited()
            ranker.rank_scoped.assert_not_awaited()
            hits = await app.engine.recall(access, '"Atlas project"', 100, trace=trace,
                                           allowed_refs=frozenset({partial.ref}))
            self.assertEqual([hit.ref for hit in hits], [partial.ref])
            self.assertIn(("retrievers_resumed", 1), trace.stages)
            encoder.embed_query.assert_awaited_once()
            tight_trace = RecallTrace()
            await app.engine.recall(access, '"Atlas project"', len(exact.text),
                                    allowed_refs=frozenset({exact.ref}), trace=tight_trace,
                                    overhead=lambda item, index: 1)
            self.assertIn(("retrievers_resumed", 1), tight_trace.stages)
            await app.engine.recall(access, "Atlas", 100)
            self.assertEqual(encoder.embed_query.await_count, 3)
            ranker.rank_scoped.assert_awaited_once()

    async def test_advanced_passage_meter_changes_index_input_without_changing_original(self):
        from unittest.mock import AsyncMock
        from best_memory.plugins.retrieval.chunking import PassageMeter
        from best_memory.ports import EmbeddingModel

        class Meter(PassageMeter):
            def fits(self, text):
                return len(text) <= 6

        space = SpaceRef("t", "tool-history")
        access = AccessContext("t", "person", {space}, {space})
        source = Source(SourceRef(space, "inline", "output", "1"), {}, "tool", None, "first second")
        encoder = AsyncMock(spec=EmbeddingModel)
        encoder.embed.side_effect = lambda texts: [(1.0, 0.0) for _ in texts]
        encoder.embed_query.return_value = (1.0, 0.0)
        model = AsyncMock(spec=Model)

        async with BestMemory.advanced(encoder, model, passage_meter=Meter()) as app:
            await app.engine.observe(access, space, [source], wait_for=WaitFor.INDEXED)
            encoder.embed.assert_awaited_once_with(["first ", "second"])
            trace = RecallTrace(timing=True)
            hit, = await app.engine.recall(access, "second", 100, trace=trace)
            for phase in ("vector.probe", "vector.embedding", "vector.search"):
                elapsed, = trace.timings_ms[phase]
                self.assertGreaterEqual(elapsed, 0)
            self.assertEqual((hit.ref, hit.text), (source.ref, source.text))
            encoder.embed_query.assert_awaited_once_with("second")
            model.complete_json.assert_not_awaited()

    async def test_sqlite_vector_precision_and_stable_ranking_across_batches(self):
        from struct import pack
        from best_memory.models import VectorChunk
        from best_memory.plugins.retrieval import vectors

        space = SpaceRef("t", "test")
        access = AccessContext("t", "reader", {space}, set())
        refs = [MemoryRef(space, str(i), 1) for i in range(258)]
        chunks = [VectorChunk(ref, 0, 0, 1, (0., 0.) if i == 1 else (0.5, 0.25))
                  for i, ref in enumerate(refs)]
        with TemporaryDirectory() as root:
            config = vectors.SQLiteVectorConfig(str(Path(root) / "vectors.sqlite3"))
            index = vectors.SQLiteVectorIndex(config)
            try:
                await index.apply_change(None, chunks)
                self.assertEqual(index.db.execute("SELECT length(embedding) FROM chunks LIMIT 1").fetchone(), (8,))
                ranked = await index.search(access, (1., 0.), len(refs))
                self.assertEqual([hit.ref for hit in ranked], [refs[0], *refs[2:], refs[1]])
                self.assertEqual(ranked[-1].score, 0.)
                with patch.object(vectors, "np", None):
                    scalar = await index.search(access, (1., 0.), len(refs))
                self.assertEqual([hit.ref for hit in scalar], [hit.ref for hit in ranked])
                # 复原带维度、无精度标记的历史库，重开后追加的向量应仍能与旧行共同检索。
                index.db.execute("DELETE FROM index_metadata WHERE key='precision'")
                index.db.execute("DELETE FROM chunks WHERE rowid>1")
                index.db.execute("UPDATE chunks SET embedding=?", (pack("<2d", 0.5, 0.25),))
            finally:
                index.close()
            restored = vectors.SQLiteVectorIndex(config)
            self.addCleanup(restored.close)
            await restored.upsert(chunks[1])
            hits = await restored.search(access, (1., 0.), 2)
            self.assertEqual([item.ref for item in hits], refs[:2])
            self.assertAlmostEqual(hits[0].score, 2 / 5**0.5)

    async def test_sqlite_vector_change_rolls_back_old_version_on_second_chunk_failure(self):
        import sqlite3
        from best_memory.models import VectorChunk
        from best_memory.plugins.retrieval.vectors import SQLiteVectorConfig, SQLiteVectorIndex

        index = SQLiteVectorIndex(SQLiteVectorConfig(":memory:"))
        self.addCleanup(index.close)
        old = MemoryRef(SpaceRef("t", "one"), "note", 1)
        new = MemoryRef(old.space, "note", 2)
        await index.upsert(VectorChunk(old, 0, 0, 2, (1.0,)))
        before = index.db.execute("SELECT * FROM chunks").fetchall()
        index.db.execute("""CREATE TRIGGER fail_second BEFORE INSERT ON chunks WHEN NEW.chunk_no=1
                            BEGIN SELECT RAISE(ABORT, 'write failure'); END""")
        chunks = [VectorChunk(new, i, i, i + 1, (1.0,)) for i in range(2)]
        with self.assertRaises(sqlite3.IntegrityError):
            await index.apply_change(old, chunks)
        self.assertEqual(index.db.execute("SELECT * FROM chunks").fetchall(), before)
        index.db.execute("DROP TRIGGER fail_second")
        await index.apply_change(old, chunks)
        self.assertEqual(index.db.execute("SELECT chunk_no FROM chunks ORDER BY chunk_no").fetchall(), [(0,), (1,)])

    async def test_advanced_summary_model_is_explicit_and_persisted_evidence_remains_scoped(self):
        from unittest.mock import AsyncMock

        from best_memory.plugins.consolidation import Consolidator, SummaryConfig
        from best_memory.ports import EmbeddingModel

        space = SpaceRef("t", "handoff")
        access = AccessContext("t", "person", {space}, {space})
        one = Source(SourceRef(space, "inline", "one", "1"), {}, "alice", None, "Atlas ships Monday.")
        two = Source(SourceRef(space, "inline", "two", "1"), {}, "bob", None, "Cedar ships Friday.")
        encoder = AsyncMock(spec=EmbeddingModel)
        encoder.embed.side_effect = lambda texts: [(1.0, 0.0) for _ in texts]
        encoder.embed_query.return_value = (1.0, 0.0)
        model, background = AsyncMock(spec=Model), AsyncMock(spec=Model)
        background.complete.return_value = "Atlas Monday. Cedar Friday."
        settings = SummaryConfig("handoff-test", fanout=2)
        with TemporaryDirectory() as root:
            async with BestMemory.advanced(
                encoder, model, storage_root=root, summary=settings, summary_model=background,
            ) as app:
                await app.engine.observe(access, space, [one, two], wait_for=WaitFor.ACCEPTED)
                background.complete.assert_not_awaited()
                summarizer = app.runtime.get("summaries", Consolidator)
                ref = await summarizer.consolidate(app.engine, access, [one.ref, two.ref], subject="handoff")
                background.complete.assert_awaited_once()
                model.complete.assert_not_awaited()
                model.complete_json.assert_not_awaited()
            async with BestMemory.advanced(encoder, model, storage_root=root) as app:
                allowed = frozenset({ref})
                await app.engine.sync_index(access, space)
                (hit,) = await app.engine.recall(access, "Atlas Cedar", 100, allowed_refs=allowed)
                self.assertEqual((hit.ref, hit.sources, hit.text),
                                 (ref, (one.ref, two.ref), background.complete.return_value))
                self.assertEqual(await app.engine.recall(access.narrow(()), "Atlas", 100, allowed_refs=allowed), ())
                withdrawn = replace(one, ref=replace(one.ref, source_version="2"), text=None, withdrawn=True)
                await app.engine.observe(access, space, [withdrawn], wait_for=WaitFor.ACCEPTED)
                self.assertEqual(await app.engine.recall(access, "Atlas Cedar", 100, allowed_refs=allowed), ())

    async def test_advanced_can_use_a_model_only_for_background_summaries(self):
        from unittest.mock import AsyncMock

        from best_memory.plugins.consolidation import Consolidator, SummaryConfig

        space = SpaceRef("t", "notes")
        access = AccessContext("t", "person", {space}, {space})
        sources = [Source(SourceRef(space, "inline", key, "1"), {}, "person", None, text)
                   for key, text in (("first", "Atlas ships Monday."), ("second", "Cedar ships Friday."))]
        settings = SummaryConfig("local-notes")
        with self.assertRaisesRegex(ValueError, "requires a model or a separate summary model"):
            BestMemory.advanced(summary=settings)

        background = AsyncMock(spec=Model)
        background.complete.return_value = "Atlas Monday. Cedar Friday."
        async with BestMemory.advanced(summary=settings, summary_model=background) as app:
            await app.engine.observe(access, space, sources, wait_for=WaitFor.ACCEPTED)
            self.assertTrue(await app.engine.recall(access, "Atlas", 400))
            background.complete.assert_not_awaited()
            summarizer = app.runtime.get("summaries", Consolidator)
            refs = tuple(source.ref for source in sources)
            ref = await summarizer.consolidate(app.engine, access, refs)
            (hit,) = await app.engine.recall(access, "Cedar Friday", 400, allowed_refs=frozenset({ref}))
            self.assertEqual((hit.text, hit.sources), (background.complete.return_value, refs))
            background.complete.assert_awaited_once()

    async def test_advanced_local_storage_reopens_index_body_and_exact_source(self):
        from unittest.mock import AsyncMock
        from best_memory.models import VectorChunk
        from best_memory.ports import EmbeddingModel

        space = SpaceRef("t", "daily")
        access = AccessContext("t", "person", {space}, {space})
        source = Source(SourceRef(space, "inline", "output", "1"), {}, "tool", None, "Blue ledger")
        outside = replace(source.ref, space=SpaceRef("t", "other"))
        note = MemoryRecord(MemoryRef(space, "episode", 1), "episode", "Daily notes", "tool", "person",
                            None, "Use the blue ledger", sources=(source.ref,))
        encoder = AsyncMock(spec=EmbeddingModel)
        encoder.embed.side_effect = lambda texts: [(1.0, 0.0) for _ in texts]
        encoder.embed_query.return_value = (1.0, 0.0)
        model = AsyncMock(spec=Model)
        with TemporaryDirectory() as root:
            async with BestMemory.advanced(encoder, model, storage_root=root) as app:
                await app.engine.observe(access, space, [source], wait_for=WaitFor.INDEXED)
                await app.engine.publish(access, Revision(note, 0, "new episode"))
                await app.engine.sync_index(access, space)
                index = app.runtime.instances["vectors"]
                generation = index.consumer_id
                await index.upsert(VectorChunk(outside, 0, 0, 8, (1.0, 1.0)))
                original = await index.search(access, (1.0, 1.0), 10)
                self.assertEqual([hit.ref for hit in original], [source.ref, note.ref])
                # 模拟同一持久化库中仍存在已归档的文本向量。
                index.db.execute("UPDATE chunks SET embedding=? WHERE rowid=(SELECT MIN(rowid) FROM chunks)",
                                 (json.dumps([1.0, 0.0]),))
                stored = await app.engine.store.record(note.ref)
                self.assertEqual((Path(root) / "bodies" / stored.file_key).read_text(), note.content)
            encoder.embed.reset_mock()
            async with BestMemory.advanced(encoder, model, storage_root=root) as app:
                index = app.runtime.instances["vectors"]
                self.assertEqual(index.consumer_id, generation)
                self.assertEqual(await index.search(access, (1.0, 1.0), 10), original)
                self.assertEqual(await index.search(access, (1.0, 1.0), 10,
                                                    allowed=frozenset({outside, note.ref, source.ref})), original)
                self.assertEqual(await index.search(access, (1.0, 1.0), 1), original[:1])
                only_note = await index.search(access, (1.0, 1.0), 10, allowed=frozenset({outside, note.ref}))
                self.assertEqual(tuple(hit.ref for hit in only_note), (note.ref,))
                self.assertFalse(await index.search(access, (1.0, 0.0), 10, allowed=frozenset()))
                self.assertEqual((await app.engine.read_evidence(access, note.ref)).text, note.content)
                self.assertEqual((await app.engine.read_evidence(access, source.ref)).text, source.text)
                encoder.embed.assert_not_awaited()

    async def test_advanced_preserves_conditions_and_drops_superseded_profile_versions(self):
        from unittest.mock import AsyncMock
        from best_memory.plugins.facts.reader import FactReader
        from best_memory.ports import EmbeddingModel

        space = SpaceRef("t", "a")
        access = AccessContext("t", "person", {space}, {space})
        original = Source(SourceRef(space, "inline", "m", "1"), {}, "user", utcnow(), "PDF only for invoices")
        assistant = Source(SourceRef(space, "inline", "a", "1"), {}, "assistant", None, "Try HTML")
        model = AsyncMock(spec=Model)
        model.complete_json.return_value = {"reports": [{"index": 0, "predicate": "preference"}]}
        encoder = AsyncMock(spec=EmbeddingModel)
        encoder.embed.side_effect = lambda texts: [(1.0, 0.0) for _ in texts]
        encoder.embed_query.return_value = (1.0, 0.0)
        async with BestMemory.advanced(encoder, model) as app:
            engine = app.engine
            reader = app.runtime.get("facts", FactReader)
            await engine.observe(access, space, [assistant, original], wait_for=WaitFor.INDEXED)
            item, = await reader.query(engine, access, "user", "preference")
            self.assertEqual((item.value, item.sources, item.valid_from), (original.text, (original.ref,), None))
            self.assertNotIn(assistant.text, model.complete_json.await_args.args[1])
            hits = await engine.recall(access, "invoices", 128, allowed_refs=frozenset({item.ref}))
            self.assertEqual([hit.ref for hit in hits], [item.ref])
            updated = replace(original, ref=replace(original.ref, source_version="2"), text="CSV for invoices")
            await engine.observe(access, space, [updated], wait_for=WaitFor.INDEXED)
            current, = await reader.query(engine, access, "user", "preference")
            self.assertEqual(current.value, updated.text)
            self.assertIsNone(await engine.read_evidence(access, item.ref))
            await engine.observe(access, space, [replace(updated, ref=replace(updated.ref, source_version="3"),
                                                         text=None, withdrawn=True)])
            self.assertFalse(await reader.query(engine, access, "user", "preference"))
            self.assertEqual(model.complete_json.await_count, 2)

    async def test_profile_reviewer_groups_interleaved_requests_by_session(self):
        from unittest.mock import AsyncMock
        from best_memory.plugins.facts.reader import FactReader
        from best_memory.ports import EmbeddingModel

        space = SpaceRef("t", "profile")
        access = AccessContext("t", "person", {space}, {space})
        messages = [
            Source(SourceRef(space, "inline", str(i), "1"), {"session": session, "ordinal": ordinal},
                   "user", None, text)
            for i, (session, ordinal, text) in enumerate([
                ("invoices", 1, "I prefer PDF for invoices."),
                ("reports", 1, "I prefer HTML for reports."),
                ("invoices", 2, "For accounting I prefer CSV."),
            ])
        ]

        async def classify(system, prompt, *, schema):
            return {"reports": [{"index": row["index"], "predicate": "preference"}
                                for row in json.loads(prompt)["messages"]]}

        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = classify
        async with BestMemory.advanced(AsyncMock(spec=EmbeddingModel), model) as app:
            await app.engine.observe(access, space, messages)
            grouped = [[row["text"] for row in json.loads(call.args[1])["messages"]]
                       for call in model.complete_json.await_args_list]
            self.assertEqual(grouped, [[messages[0].text, messages[2].text], [messages[1].text]])
            reader = app.runtime.get("facts", FactReader)
            facts = await reader.query(app.engine, access, "user", "preference")
            self.assertEqual({(hit.value, hit.sources) for hit in facts},
                             {(message.text, (message.ref,)) for message in messages})

    async def test_advanced_profile_updates_follow_exact_fact_and_source_versions(self):
        from unittest.mock import AsyncMock
        from best_memory import Revision
        from best_memory.plugins.facts.reader import FactReader
        from best_memory.plugins.facts.profile_recall import ProfileUpdateExpander
        from best_memory.plugins.retrieval.ranking import BudgetRanker
        from best_memory.plugins.retrieval.retrievers import LexicalRetriever
        from best_memory.ports import EmbeddingModel, Ranker

        space = SpaceRef("t", "profile-updates")
        access = AccessContext("t", "person", {space}, {space})
        messages = [
            Source(SourceRef(space, "inline", str(i), "1"), {"session": "files", "ordinal": i},
                   "user", None, text)
            for i, text in enumerate(("I prefer PDF for invoices.", "I switched to CSV for invoices."))
        ]

        async def response(system, prompt, *, schema):
            if "pairs" in schema["properties"]:
                return {"pairs": [{"indices": [0, 1], "topic": "invoice format", "relation": "change"}]}
            return {"reports": [{"index": 0, "predicate": "preference"}]}

        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = response
        async with BestMemory.advanced(
            AsyncMock(spec=EmbeddingModel), model, profile_updates=True, profile_source_anchors=1,
        ) as app:
            engine = app.engine
            for source in messages:
                await engine.observe(access, space, [source])
            reader = app.runtime.get("facts", FactReader)
            facts = await reader.query(engine, access, "user", "preference")
            earlier = next(fact for fact in facts if fact.sources == (messages[0].ref,))
            expander = app.runtime.get("updates", ProfileUpdateExpander)
            proposal, = await expander.expand(access, "invoice format", [earlier], allowed_refs=None)
            change = await engine.read_evidence(access, proposal.ref)
            self.assertEqual(proposal.anchor, earlier.ref)
            self.assertEqual(set(change.sources), {message.ref for message in messages})
            self.assertEqual(json.loads(change.text)["later"], messages[1].text)
            self.assertEqual(await expander.expand(
                access, "invoice format", [earlier], allowed_refs=frozenset({earlier.ref})), ())
            # 只在原文检索通道命中时，来源锚点仍能补查关系。
            engine.recall_strategy.retrievers = (LexicalRetriever(engine.store, layers=()),)
            hits = await engine.recall(access, "PDF", 1024)
            self.assertEqual({item.ref for item in hits}, {messages[0].ref, proposal.ref})
            limited = await engine.recall(access, "PDF", 1024, allowed_refs=frozenset({messages[0].ref}))
            self.assertEqual([item.ref for item in limited], [messages[0].ref])

            later = next(fact for fact in facts if fact.sources == (messages[1].ref,))
            paired = ProfileUpdateExpander(replace(expander.config, include_counterpart=True), engine.store)
            counterpart, = await paired.expand(access, "invoice format", [later, change], allowed_refs=None)
            self.assertEqual((counterpart.ref, counterpart.anchor, counterpart.via), (earlier.ref, later.ref, change.ref))
            engine.recall_strategy.expanders = (paired,)
            hits = await engine.recall(access, "PDF", 1024)
            self.assertEqual({item.ref for item in hits}, {messages[0].ref, change.ref, later.ref})
            limited = await engine.recall(access, "PDF", 1024, allowed_refs=frozenset({messages[0].ref, later.ref}))
            self.assertEqual([item.ref for item in limited], [messages[0].ref])

            relation = await engine.store.record(change.ref)
            revised = replace(relation, ref=replace(relation.ref, version=2))
            received = set()

            class ReviseRelation(Ranker):
                """选材前替换触发补查的关系，另一条事实仍可独立读取。"""

                async def rank(self, query, candidates, budget):
                    received.update(item.ref for item in candidates)
                    await engine.publish(access, Revision(revised, 1, "revise-profile-relation"))
                    return candidates

            engine.recall_strategy.ranker = ReviseRelation()
            self.assertEqual([item.ref for item in await engine.recall(access, "PDF", 1024)], [messages[0].ref])
            self.assertIn(later.ref, received)
            self.assertIsNotNone(await engine.read_evidence(access, later.ref))
            engine.recall_strategy.ranker = BudgetRanker()

            # 复核把关系改判为未解决冲突时，可显式索引两侧陈述供当前请求比较。
            disputed = replace(
                revised, ref=replace(revised.ref, version=3),
                claims=(replace(revised.claims[0], value="conflict"),),
                content=json.dumps(dict(json.loads(revised.content), possible_relation="conflict")),
            )
            await engine.publish(access, Revision(disputed, 2, "mark-profile-conflict"))
            self.assertEqual([item.ref for item in await engine.recall(access, "PDF", 1024)], [messages[0].ref])
            configured = replace(paired.config, relations=["conflict"])
            engine.recall_strategy.expanders = (ProfileUpdateExpander(configured, engine.store),)
            hits = {item.ref: item for item in await engine.recall(access, "PDF", 1024)}
            self.assertEqual(set(hits), {messages[0].ref, disputed.ref, later.ref})
            self.assertEqual(json.loads(hits[disputed.ref].text)["possible_relation"], "conflict")
            self.assertEqual(set(hits[disputed.ref].sources), {source.ref for source in messages})

            renamed = replace(messages[1], ref=replace(messages[1].ref, source_version="2"),
                              text=None, withdrawn=True)
            await engine.observe(access, space, [renamed])
            self.assertIsNone(await engine.read_evidence(access, disputed.ref))
            self.assertEqual([item.ref for item in await engine.recall(access, "PDF", 1024)],
                             [messages[0].ref])

    async def test_profile_reviewer_keeps_multiple_speakers_separate_in_one_session(self):
        from unittest.mock import AsyncMock
        from best_memory.plugins.facts.profile import ProfileConfig
        from best_memory.plugins.facts.reader import FactReader
        from best_memory.ports import EmbeddingModel

        space = SpaceRef("t", "conversation")
        access = AccessContext("t", "person", {space}, {space})
        messages = [
            Source(SourceRef(space, "inline", str(i), "1"), {"session": "same", "ordinal": i}, speaker, None, text)
            for i, (speaker, text) in enumerate((
                ("Mira", "I prefer PDF."),
                ("Leon", "I prefer HTML."),
                ("service", "The system suggests TXT."),
                ("Mira", "For accounting I use CSV."),
            ))
        ]

        async def classify(system, prompt, *, schema):
            return {"reports": [{"index": row["index"], "predicate": "preference"}
                                for row in json.loads(prompt)["messages"]]}

        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = classify
        profile = ProfileConfig("inline", None, ("preference",), excluded_speakers=("service",))
        async with BestMemory.advanced(AsyncMock(spec=EmbeddingModel), model, profile=profile) as app:
            engine = app.engine
            await engine.observe(access, space, messages)
            grouped = [[row["text"] for row in json.loads(call.args[1])["messages"]]
                       for call in model.complete_json.await_args_list]
            self.assertEqual(grouped, [[messages[0].text, messages[3].text], [messages[1].text]])
            self.assertEqual((await engine.read_evidence(access, messages[2].ref)).text, messages[2].text)
            reader = app.runtime.get("facts", FactReader)
            for who, expected in (("Mira", (messages[0], messages[3])), ("Leon", (messages[1],)), ("service", ())):
                hits = await reader.query(engine, access, who, "preference")
                self.assertEqual({(hit.subject, hit.value, hit.sources) for hit in hits},
                                 {(who, source.text, (source.ref,)) for source in expected})

    async def test_parallel_profile_batches_keep_publication_order_and_retry_atomically(self):
        from unittest.mock import AsyncMock
        from best_memory.ports import EmbeddingModel

        space = SpaceRef("t", "profile-batches")
        access = AccessContext("t", "user", {space}, {space})
        messages = [
            Source(SourceRef(space, "inline", name, "1"), {"session": name, "ordinal": 0},
                   "user", None, name)
            for name in ("first", "second", "third")
        ]
        second_done = asyncio.Event()
        started, finished = [], []
        fail = True

        async def classify(system, prompt, *, schema):
            message, = json.loads(prompt)["messages"]
            name = message["text"]
            started.append(name)
            if name == "first":
                await second_done.wait()
            finished.append(name)
            if name == "second":
                second_done.set()
                if fail:
                    raise ValueError("Profile group failed")
            return {"reports": [{"index": 0, "predicate": "preference"}]}

        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = classify
        embedding = AsyncMock(spec=EmbeddingModel)
        async with BestMemory.advanced(embedding, model, profile_parallelism=2) as app:
            engine = app.engine
            await engine.observe(access, space, messages, wait_for=WaitFor.ACCEPTED)
            with self.assertRaisesRegex(ValueError, "Profile group failed"):
                await asyncio.wait_for(engine.run_processor(access, space, "profile"), 3)
            self.assertEqual(started, ["first", "second"])
            self.assertEqual(finished, ["second", "first"])
            consumer = engine.processors["profile"].consumer_id("profile")
            self.assertEqual(await engine.store.offset(space, consumer), 0)
            self.assertEqual(set(await engine.store.candidates(access)), {source.ref for source in messages})

            fail = False
            second_done.clear()
            started.clear()
            finished.clear()
            receipts = await asyncio.wait_for(engine.run_processor(access, space, "profile"), 3)
            evidence = [await engine.read_evidence(access, receipt.ref) for receipt in receipts]
            self.assertCountEqual(finished, ["first", "second", "third"])
            self.assertEqual([item.sources for item in evidence], [(source.ref,) for source in messages])
            self.assertFalse(await engine.run_processor(access, space, "profile"))

    async def test_profile_uses_stable_participant_across_names_and_separates_namesakes(self):
        from unittest.mock import AsyncMock
        from best_memory import advanced_config
        from best_memory.plugins.facts.reader import FactReader
        from best_memory.ports import EmbeddingModel

        space = SpaceRef("t", "group")
        access = AccessContext("t", "person", {space}, {space})
        messages = [
            Source(
                SourceRef(space, "inline", str(i), "1"),
                {"session": "group", "ordinal": i, "account_id": account},
                display, None, text,
            )
            for i, (account, display, text) in enumerate((
                ("account-a", "Alex", "I prefer CSV."),
                ("account-b", "Alex", "I prefer JSON."),
                ("account-a", "Alex Li", "I now prefer PDF."),
                (None, "Alex Li", "I prefer TXT."),
            ))
        ]

        async def classify_or_link(system, prompt, *, schema):
            payload = json.loads(prompt)
            if "messages" in payload:
                return {"reports": [{"index": row["index"], "predicate": "preference"}
                                    for row in payload["messages"]]}
            self.assertEqual([row["text"] for row in payload["reports"]], [messages[0].text, messages[2].text])
            return {"pairs": [{"indices": [0, 1], "topic": "Export format", "relation": "change"}]}

        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = classify_or_link
        registry = builtin_registry()
        registry.add("host.model", "model", EmptyConfig, lambda cfg: model)
        registry.add("host.embedding", "embedding", EmptyConfig, lambda cfg: AsyncMock(spec=EmbeddingModel))
        base = advanced_config()
        config = replace(base, bindings=tuple(
            replace(binding, options={**binding.options, "speaker": ["account-a", "account-b"],
                                      "participant_locator_key": "account_id"})
            if binding.name == "statements" else binding for binding in base.bindings
        ))
        async with BestMemory(config, registry, environ={}) as app:
            engine = app.engine
            await engine.observe(access, space, messages)
            reader = app.runtime.get("facts", FactReader)
            for who, expected in (("account-a", (messages[0], messages[2])), ("account-b", (messages[1],))):
                hits = await reader.query(engine, access, who, "preference")
                self.assertEqual({(hit.speaker, hit.sources) for hit in hits},
                                 {(source.speaker, (source.ref,)) for source in expected})
            self.assertEqual(await reader.query(engine, access, "Alex Li", "preference"), ())
            receipt, = await engine.run_processor(access, space, "evolution")
            link = await engine.read_evidence(access, receipt.ref)
            self.assertEqual(link.subject, "account-a")
            self.assertEqual(set(link.sources), {messages[0].ref, messages[2].ref})

    async def test_profile_span_reviewer_keeps_distinct_self_reports_without_inventing_order(self):
        from unittest.mock import AsyncMock
        from best_memory import advanced_config
        from best_memory.plugins.facts.reader import FactReader
        from best_memory.ports import EmbeddingModel

        space = SpaceRef("t", "reports")
        access = AccessContext("t", "person", {space}, {space})
        preference = "I prefer PDF for invoices."
        state = "I moved to Rome."
        changed = "I now prefer CSV for invoices."
        question = "Could I move to a warmer city?"
        reports = [
            Source(SourceRef(space, "inline", str(i), "1"), {"session": "one", "ordinal": i},
                   "user", None, text)
            for i, text in enumerate((f"{preference} {state} Yes. Yes.", f"{changed} {question}"))
        ]

        async def classify_or_link(system, prompt, *, schema):
            data = json.loads(prompt)
            if "confirmed" in schema["properties"]:
                return {"confirmed": [row["index"] for row in data["reports"] if row["quote"] != question]}
            if "messages" in data:
                return {"reports": [
                    {"index": 0, "predicate": "preference", "quote": preference},
                    {"index": 0, "predicate": "state", "quote": state},
                    {"index": 0, "predicate": "state", "quote": "Yes."},
                    {"index": 0, "predicate": "state", "quote": "I moved to Paris."},
                    {"index": 0, "predicate": "state", "quote": "moved to Rom"},
                    {"index": 0, "predicate": "state", "quote": "oved to Rome."},
                    {"index": 1, "predicate": "preference", "quote": changed},
                    {"index": 1, "predicate": "state", "quote": question},
                ]}
            indices = {row["text"]: row["index"] for row in data["reports"]}
            return {"pairs": [
                {"indices": [indices[preference], indices[state]], "topic": "Unsupported", "relation": "change"},
                {"indices": [indices[preference], indices[changed]], "topic": "Format", "relation": "change"},
            ]}

        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = classify_or_link
        registry = builtin_registry()
        registry.add("host.model", "model", EmptyConfig, lambda cfg: model)
        registry.add("host.embedding", "embedding", EmptyConfig, lambda cfg: AsyncMock(spec=EmbeddingModel))
        base = advanced_config()
        config = replace(base, bindings=tuple(
            replace(b, plugin_id="profile.span.review", options={**b.options, "confirm_self_reports": True})
            if b.name == "statements" else b for b in base.bindings
        ))
        async with BestMemory(config, registry, environ={}) as app:
            engine = app.engine
            await engine.observe(access, space, reports)
            reader = app.runtime.get("facts", FactReader)
            preferences = await reader.query(engine, access, "user", "preference")
            self.assertEqual({hit.value for hit in preferences}, {preference, changed})
            (location,) = await reader.query(engine, access, "user", "state")
            self.assertEqual(location.value, state)
            (selector,) = location.source_selectors
            self.assertEqual(selector.source, reports[0].ref)
            self.assertEqual(reports[0].text[selector.locator["start_char"]:selector.locator["end_char"]], state)
            (receipt,) = await engine.run_processor(access, space, "evolution")
            link = await engine.read_evidence(access, receipt.ref)
            self.assertEqual(link.sources, tuple(row.ref for row in reports))
            self.assertEqual(json.loads(link.text)["earlier"], preference)
            await engine.observe(access, space, [replace(reports[0], ref=replace(reports[0].ref, source_version="2"),
                                                         text=None, withdrawn=True)])
            self.assertIsNone(await engine.read_evidence(access, receipt.ref))
            self.assertFalse(await reader.query(engine, access, "user", "state"))

    async def test_profile_evolution_uses_session_order_without_replacing_conditional_facts(self):
        from unittest.mock import AsyncMock
        from best_memory.plugins.facts.reader import FactReader
        from best_memory.ports import EmbeddingModel

        space = SpaceRef("t", "a")
        access = AccessContext("t", "person", {space}, {space})
        reports = [
            Source(SourceRef(space, "inline", str(i), "1"), {"session": session, "ordinal": pos},
                   "user", None, text)
            for i, (session, pos, text) in enumerate([
                ("a", 8, "Use CSV for exports over 10 MB."),
                ("b", 4, "I prefer HTML."),
                ("a", 1, "I prefer PDF."),
            ])
        ]
        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = [
            {"reports": [{"index": 0, "predicate": "preference"}]} for _ in reports
        ] + [{"pairs": [{"indices": [1, 0], "topic": "Format", "relation": "exception"}]}]
        async with BestMemory.advanced(AsyncMock(spec=EmbeddingModel), model) as app:
            engine = app.engine
            await engine.observe(access, space, reports[:2])
            self.assertFalse(await engine.run_processor(access, space, "evolution"))
            await engine.observe(access, space, reports[2:])
            receipt, = await engine.run_processor(access, space, "evolution")
            self.assertFalse(await engine.run_processor(access, space, "evolution"))
            self.assertNotIn(reports[1].text, model.complete_json.await_args.args[1])
            hit = await engine.read_evidence(access, receipt.ref)
            body = json.loads(hit.text)
            self.assertEqual((body["earlier"], body["later"]), (reports[2].text, reports[0].text))
            self.assertEqual(set(hit.sources), {reports[0].ref, reports[2].ref})
            reader = app.runtime.get("facts", FactReader)
            self.assertEqual(len(await reader.query(engine, access, "user", "preference")), 3)
            await engine.observe(access, space, [
                replace(reports[2], ref=replace(reports[2].ref, source_version="2"), text=None, withdrawn=True)
            ])
            self.assertIsNone(await engine.read_evidence(access, receipt.ref))

    async def test_profile_history_can_find_older_reports_inside_a_busy_space(self):
        from unittest.mock import AsyncMock
        from best_memory import advanced_config
        from best_memory.ports import EmbeddingModel

        space = SpaceRef("t", "group")
        access = AccessContext("t", "person", {space}, {space})
        earlier, unrelated, namesake, later = [
            Source(SourceRef(space, "inline", str(i), "1"), {"session": session, "ordinal": i},
                   person, None, statement)
            for i, (session, person, statement) in enumerate((
                ("settings", "a", "I prefer CSV."),
                ("other", "a", "I prefer HTML."),
                ("settings", "b", "I prefer TXT."),
                ("settings", "a", "I now prefer PDF."),
            ))
        ]

        async def form(system, prompt, *, schema):
            data = json.loads(prompt)
            if "messages" in data:
                return {"reports": [{"index": row["index"], "predicate": "preference"} for row in data["messages"]]}
            self.assertEqual([row["text"] for row in data["reports"]], [earlier.text, later.text])
            return {"pairs": [{"indices": [0, 1], "topic": "Export format", "relation": "change"}]}

        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = form
        registry = builtin_registry()
        registry.add("host.model", "model", EmptyConfig, lambda cfg: model)
        registry.add("host.embedding", "embedding", EmptyConfig, lambda cfg: AsyncMock(spec=EmbeddingModel))
        base = advanced_config()
        for scan, recovered in ((None, False), (2, False), (30, True)):
            with self.subTest(scan=scan):
                options = {"statements": {"speaker": None}, "changes": {
                    "lookback_events": 1, "lookback_scan_events": scan,
                }}
                config = replace(base, bindings=tuple(
                    replace(binding, options={**binding.options, **options[binding.name]})
                    if binding.name in options else binding for binding in base.bindings
                ))
                async with BestMemory(config, registry, environ={}) as app:
                    engine = app.engine
                    for event in (earlier, unrelated, namesake):
                        await engine.observe(access, space, [event])
                        self.assertFalse(await engine.run_processor(access, space, "evolution"))
                    await engine.observe(access, space, [later])
                    receipts = await engine.run_processor(access, space, "evolution")
                    if not recovered:
                        self.assertEqual(receipts, [])
                    else:
                        receipt, = receipts
                        link = await engine.read_evidence(access, receipt.ref)
                        self.assertEqual(set(link.sources), {earlier.ref, later.ref})
                        self.assertFalse(await engine.run_processor(access, space, "evolution"))

    def test_profile_history_keeps_independent_limits_for_session_and_timeline(self):
        from unittest.mock import AsyncMock
        from best_memory.plugins.facts.contracts import MemoryAtom
        from best_memory.plugins.facts.profile import ProfileEvolutionConfig, ProfileEvolutionCurator

        space = SpaceRef("t", "group")
        curator = ProfileEvolutionCurator(
            ProfileEvolutionConfig(lookback_events=1, lookback_scan_events=30, cross_sessions=True),
            AsyncMock(spec=Model),
        )

        def report(session, ordinal):
            key = str(ordinal)
            row = MemoryAtom(
                MemoryRef(space, key, 1), "participant", "preference", key,
                (SourceRef(space, "inline", key, "1"),),
            ).revision(key).record
            claim, = row.claims
            return replace(row, claims=(replace(claim, qualifiers={
                "profile_session": session, "profile_ordinal": ordinal,
            }),))

        # 两个已有版本分别来自跨会话名额和当前会话名额。
        pending = ((report("settings", 3), object()), (report("other", 2), None), (report("settings", 1), None))
        self.assertEqual([[row.ref.memory_id for row, _ in group] for group in curator.groups(pending)],
                         [["1", "3"], ["2", "3"]])

    async def test_profile_evolution_can_use_host_ordinals_across_sessions(self):
        from unittest.mock import AsyncMock
        from best_memory import advanced_config
        from best_memory.ports import EmbeddingModel

        space = SpaceRef("t", "a")
        access = AccessContext("t", "person", {space}, {space})
        later = Source(SourceRef(space, "inline", "new", "1"), {"session": "june", "ordinal": 20},
                       "user", None, "I now prefer CSV.")
        earlier = Source(SourceRef(space, "inline", "old", "1"), {"session": "may", "ordinal": 10},
                         "user", None, "I prefer PDF.")
        exception = Source(SourceRef(space, "inline", "exception", "1"), {"session": "may", "ordinal": 15},
                           "user", None, "For accounting, I prefer XLSX.")
        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = [
            {"reports": [{"index": 0, "predicate": "preference"}]},
            {"reports": [{"index": i, "predicate": "preference"} for i in (0, 1)]},
            {"pairs": [{"indices": [1, 0], "topic": "Format", "relation": "exception"}]},
            {"pairs": [{"indices": [0, 1], "topic": "Format", "relation": "conflict"},
                       {"indices": [2, 0], "topic": "Format", "relation": "change"}]},
            {"reports": [{"index": 0, "predicate": "preference"}]},
        ]
        registry = builtin_registry()
        registry.add("host.model", "model", EmptyConfig, lambda cfg: model)
        registry.add("host.embedding", "embedding", EmptyConfig, lambda cfg: AsyncMock(spec=EmbeddingModel))
        base = advanced_config()
        config = replace(base, bindings=tuple(
            replace(binding, options={"cross_sessions": True}) if binding.name == "changes" else binding
            for binding in base.bindings
        ))
        async with BestMemory(config, registry, environ={}) as app:
            engine = app.engine
            await engine.observe(access, space, [later])
            self.assertFalse(await engine.run_processor(access, space, "evolution"))
            await engine.observe(access, space, [earlier, exception])
            receipts = await engine.run_processor(access, space, "evolution")
            evidence = [await engine.read_evidence(access, receipt.ref) for receipt in receipts]
            by_sources = {frozenset(hit.sources): json.loads(hit.text) for hit in evidence}
            self.assertEqual(set(by_sources), {frozenset({earlier.ref, ref})
                                               for ref in (exception.ref, later.ref)})
            body = by_sources[frozenset({earlier.ref, later.ref})]
            self.assertEqual((body["earlier"], body["later"]), (earlier.text, later.text))
            self.assertEqual(by_sources[frozenset({earlier.ref, exception.ref})]["possible_relation"], "exception")
            inputs = json.loads(model.complete_json.await_args.args[1])["reports"]
            self.assertEqual([row["session"] for row in inputs], [0, 0, 1])
            collision = replace(earlier, ref=SourceRef(space, "inline", "collision", "1"),
                                locator={"session": "other", "ordinal": 10})
            await engine.observe(access, space, [collision])
            self.assertFalse(await engine.run_processor(access, space, "evolution"))
            self.assertEqual(model.complete_json.await_count, 5)

    async def test_profile_conflicting_categories_do_not_block_other_reports(self):
        from unittest.mock import AsyncMock
        from best_memory.plugins.facts.reader import FactReader
        from best_memory.ports import EmbeddingModel

        space = SpaceRef("t", "reports")
        access = AccessContext("t", "person", {space}, {space})
        sources = [
            Source(SourceRef(space, "inline", str(i), "1"), {"session": "one", "ordinal": i},
                   "user", None, statement)
            for i, statement in enumerate(("I like the new team and start Monday.", "I prefer CSV."))
        ]
        model = AsyncMock(spec=Model)
        model.complete_json.return_value = {"reports": [
            {"index": 0, "predicate": "preference"},
            {"index": 0, "predicate": "state"},
            {"index": 0, "predicate": "preference"},
            {"index": 1, "predicate": "preference"},
        ]}
        async with BestMemory.advanced(AsyncMock(spec=EmbeddingModel), model) as app:
            await app.engine.observe(access, space, sources)
            reader = app.runtime.get("facts", FactReader)
            hits = await reader.query(app.engine, access, "user", "preference")
            self.assertEqual([hit.sources for hit in hits], [(sources[1].ref,)])
            self.assertEqual(await reader.query(app.engine, access, "user", "state"), ())
            self.assertIsNotNone(await app.engine.read_evidence(access, sources[0].ref))
            self.assertFalse(await app.engine.run_processor(access, space, "profile"))
            model.complete_json.assert_awaited_once()

    async def test_profile_evolution_orders_cross_session_pairs_by_distinct_source_times(self):
        from unittest.mock import AsyncMock
        from best_memory import advanced_config
        from best_memory.ports import EmbeddingModel

        space = SpaceRef("t", "a")
        access = AccessContext("t", "person", {space}, {space})
        later, first, exception, tied, undated = [
            Source(SourceRef(space, "inline", key, "1"),
                   {"session": session} if ordinal is None else {"session": session, "ordinal": ordinal},
                   "user", None if day is None else datetime(2025, 7, day, tzinfo=UTC), text)
            for key, session, ordinal, day, text in (
                ("later", "north", None, 2, "I now prefer CSV."),
                ("first", "south", 1, 1, "I prefer PDF."),
                ("exception", "south", 2, 1, "For accounting, I prefer XLSX."),
                ("tied", "west", None, 1, "I prefer HTML."),
                ("undated", "east", 1, None, "I prefer plain text."),
            )
        ]
        model = AsyncMock(spec=Model)

        async def classify_or_link(system, prompt, *, schema):
            data = json.loads(prompt)
            if "messages" in data:
                return {"reports": [{"index": m["index"], "predicate": "preference"} for m in data["messages"]]}
            reports = data["reports"]
            if "session" not in reports[0]:
                return {"pairs": [{"indices": [0, 1], "topic": "Format", "relation": "exception"}]}
            self.assertEqual([r["time_group"] for r in reports], [0, 0, 0, 1])
            index = {r["text"]: r["index"] for r in reports}
            return {"pairs": [
                {"indices": [index[later.text], index[first.text]], "topic": "Format", "relation": "change"},
                {"indices": [index[first.text], index[tied.text]], "topic": "Format", "relation": "conflict"},
            ]}

        model.complete_json.side_effect = classify_or_link
        registry = builtin_registry()
        registry.add("host.model", "model", EmptyConfig, lambda cfg: model)
        registry.add("host.embedding", "embedding", EmptyConfig, lambda cfg: AsyncMock(spec=EmbeddingModel))
        base = advanced_config()
        options = {"cross_sessions": True, "cross_session_order": "occurred_at", "include_observation_times": True}
        config = replace(base, bindings=tuple(replace(b, options=options) if b.name == "changes" else b
                                              for b in base.bindings))
        async with BestMemory(config, registry, environ={}) as app:
            engine = app.engine
            await engine.observe(access, space, [later])
            self.assertFalse(await engine.run_processor(access, space, "evolution"))
            await engine.observe(access, space, [first, exception, tied, undated])
            receipts = await engine.run_processor(access, space, "evolution")
            hits = [await engine.read_evidence(access, receipt.ref) for receipt in receipts]
            self.assertEqual({frozenset(hit.sources) for hit in hits},
                             {frozenset((first.ref, later.ref)), frozenset((first.ref, exception.ref))})
            cross, = [json.loads(hit.text) for hit in hits if later.ref in hit.sources]
            self.assertEqual((cross["earlier"], cross["later"]), (first.text, later.text))
            self.assertEqual((cross["earlier_observed_at"], cross["later_observed_at"]),
                             (first.occurred_at.isoformat(), later.occurred_at.isoformat()))

    async def test_profile_evolution_recovers_an_earlier_report_across_a_batch_boundary(self):
        from unittest.mock import AsyncMock
        from best_memory import advanced_config
        from best_memory.ports import EmbeddingModel

        space = SpaceRef("t", "profiles")
        access = AccessContext("t", "person", {space}, {space})
        earlier, intervening, later = [
            Source(SourceRef(space, "inline", str(day), "1"), {"session": session},
                   "user", datetime(2025, 7, day, tzinfo=UTC), text)
            for day, session, text in (
                (1, "one", "I prefer PDF."),
                (2, "two", "I usually export the settings list as plain text."),
                (3, "two", "I now prefer CSV for exports."),
            )
        ]

        async def form(system, prompt, *, schema):
            data = json.loads(prompt)
            if "messages" in data:
                return {"reports": [{"index": row["index"], "predicate": "preference"} for row in data["messages"]]}
            texts = [row["text"] for row in data["reports"]]
            if later.text not in texts:
                return {"pairs": []}
            self.assertEqual(texts, [earlier.text, later.text])
            return {"pairs": [{"indices": [0, 1], "topic": "Export format", "relation": "change"}]}

        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = form
        registry = builtin_registry()
        registry.add("host.model", "model", EmptyConfig, lambda cfg: model)
        registry.add("host.embedding", "embedding", EmptyConfig, lambda cfg: AsyncMock(spec=EmbeddingModel))
        base = advanced_config()
        options = {"batch_chars": 115, "cross_sessions": True, "cross_session_order": "occurred_at"}
        config = replace(base, bindings=tuple(replace(b, options=options) if b.name == "changes" else b
                                              for b in base.bindings))
        async with BestMemory(config, registry, environ={}) as app:
            engine = app.engine
            await engine.observe(access, space, [earlier, intervening])
            self.assertFalse(await engine.run_processor(access, space, "evolution"))
            await engine.observe(access, space, [later])
            receipt, = await engine.run_processor(access, space, "evolution")
            evidence = await engine.read_evidence(access, receipt.ref)
            self.assertEqual(evidence.sources, (earlier.ref, later.ref))
            self.assertFalse(await engine.run_processor(access, space, "evolution"))

    async def test_profile_evolution_bridge_can_choose_a_relevant_earlier_report(self):
        from unittest.mock import AsyncMock
        from best_memory import advanced_config
        from best_memory.ports import EmbeddingModel

        space = SpaceRef("t", "profile-overlap")
        access = AccessContext("t", "person", {space}, {space})
        earlier, other, later = [
            Source(SourceRef(space, "inline", str(day), "1"), {"session": str(day)},
                   "user", datetime(2025, 7, day, tzinfo=UTC), text)
            for day, text in enumerate((
                "Quarterly invoice exports use PDF.",
                "I schedule late team meetings.",
                "Quarterly invoice exports use CSV.",
            ), 1)
        ]

        async def form(system, prompt, *, schema):
            data = json.loads(prompt)
            if "messages" in data:
                return {"reports": [{"index": row["index"], "predicate": "preference"} for row in data["messages"]]}
            texts = [row["text"] for row in data["reports"]]
            if later.text not in texts:
                return {"pairs": []}
            self.assertEqual(texts, [earlier.text, later.text])
            return {"pairs": [{"indices": [0, 1], "topic": "Invoice export format", "relation": "change"}]}

        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = form
        registry = builtin_registry()
        registry.add("host.model", "model", EmptyConfig, lambda cfg: model)
        registry.add("host.embedding", "embedding", EmptyConfig, lambda cfg: AsyncMock(spec=EmbeddingModel))
        base = advanced_config()
        options = {"batch_chars": 115, "cross_sessions": True, "cross_session_order": "occurred_at",
                   "bridge_by_lexical_overlap": True}
        config = replace(base, bindings=tuple(replace(b, options=options) if b.name == "changes" else b
                                              for b in base.bindings))
        async with BestMemory(config, registry, environ={}) as app:
            engine = app.engine
            await engine.observe(access, space, [earlier, other])
            self.assertFalse(await engine.run_processor(access, space, "evolution"))
            await engine.observe(access, space, [later])
            receipt, = await engine.run_processor(access, space, "evolution")
            evidence = await engine.read_evidence(access, receipt.ref)
            self.assertEqual(evidence.sources, (earlier.ref, later.ref))
            self.assertFalse(await engine.run_processor(access, space, "evolution"))

    async def test_profile_evolution_bridges_a_relevant_report_even_when_current_batch_is_comparable(self):
        from unittest.mock import AsyncMock
        from best_memory import advanced_config
        from best_memory.ports import EmbeddingModel

        space = SpaceRef("t", "profile-bridge")
        access = AccessContext("t", "person", {space}, {space})
        earlier, other, newer = [
            Source(SourceRef(space, "inline", str(day), "1"), {"session": str(day)},
                   "user", datetime(2025, 7, day, tzinfo=UTC), text)
            for day, text in enumerate((
                "For quarterly invoices, I have always exported documents as PDF.",
                "I hold team planning meetings near the end of every month.",
                "I now export quarterly invoices as CSV.",
            ), 1)
        ]
        base = advanced_config()

        for bridge in (False, True):
            calls = []

            async def form(system, prompt, *, schema):
                data = json.loads(prompt)
                if "messages" in data:
                    return {"reports": [{"index": row["index"], "predicate": "preference"} for row in data["messages"]]}
                texts = [row["text"] for row in data["reports"]]
                calls.append(texts)
                return {"pairs": [{"indices": [0, 1], "topic": "Invoice format", "relation": "change"}]
                        if texts == [earlier.text, newer.text] else []}

            model = AsyncMock(spec=Model)
            model.complete_json.side_effect = form
            registry = builtin_registry()
            registry.add("host.model", "model", EmptyConfig, lambda cfg: model)
            registry.add("host.embedding", "embedding", EmptyConfig, lambda cfg: AsyncMock(spec=EmbeddingModel))
            options = {"batch_chars": 156, "cross_sessions": True, "cross_session_order": "occurred_at",
                       "bridge_by_lexical_overlap": bridge}
            config = replace(base, bindings=tuple(replace(b, options=options) if b.name == "changes" else b
                                                  for b in base.bindings))
            async with BestMemory(config, registry, environ={}) as app:
                engine = app.engine
                await engine.observe(access, space, [earlier, other])
                self.assertFalse(await engine.run_processor(access, space, "evolution"))
                calls.clear()
                await engine.observe(access, space, [newer])
                receipts = await engine.run_processor(access, space, "evolution")
                expected = [[other.text, newer.text]]
                if bridge:
                    expected.append([earlier.text, newer.text])
                self.assertEqual(calls, expected)
                if bridge:
                    receipt, = receipts
                    self.assertEqual((await engine.read_evidence(access, receipt.ref)).sources, (earlier.ref, newer.ref))
                else:
                    self.assertFalse(receipts)

    async def test_profile_conflicting_relations_do_not_block_independent_pairs(self):
        from unittest.mock import AsyncMock
        from best_memory.ports import EmbeddingModel

        space = SpaceRef("t", "reports")
        access = AccessContext("t", "person", {space}, {space})
        reports = [
            Source(SourceRef(space, "inline", str(i), "1"), {"session": "one", "ordinal": i},
                   "user", None, text)
            for i, text in enumerate(("I prefer PDF.", "Use CSV for invoices.",
                                      "I take meetings at 9.", "I moved my meetings to 10."))
        ]
        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = [
            {"reports": [{"index": i, "predicate": "preference"} for i in range(len(reports))]},
            {"pairs": [
                {"indices": [0, 1], "topic": "File format", "relation": "change"},
                {"indices": [1, 0], "topic": "File format", "relation": "exception"},
                {"indices": [0, 1], "topic": "File format", "relation": "change"},
                {"indices": [2, 3], "topic": "Meeting time", "relation": "change"},
            ]},
        ]
        async with BestMemory.advanced(AsyncMock(spec=EmbeddingModel), model) as app:
            engine = app.engine
            await engine.observe(access, space, reports)
            receipt, = await engine.run_processor(access, space, "evolution")
            evidence = await engine.read_evidence(access, receipt.ref)
            self.assertEqual(evidence.sources, (reports[2].ref, reports[3].ref))
            self.assertFalse(await engine.run_processor(access, space, "evolution"))
            self.assertEqual(model.complete_json.await_count, 2)

    async def test_profile_revision_selector_confirms_independently_and_rechecks_sources(self):
        from unittest.mock import AsyncMock
        from best_memory import advanced_config
        from best_memory.ports import EmbeddingModel

        space = SpaceRef("t", "policies")
        access = AccessContext("t", "person", {space}, {space})
        rows = [
            Source(SourceRef(space, "inline", str(i), "1"), {"session": "one", "ordinal": i},
                   "user", None, text)
            for i, text in enumerate(("Please use PDF.", "Switch from PDF to CSV.", "Keep using CSV.", "Try TSV next."))
        ]
        model = AsyncMock(spec=Model)
        reviewed = []

        async def propose(system, prompt, *, schema):
            data = json.loads(prompt)
            if "messages" in data:
                return {"reports": [{"index": row["index"], "predicate": "preference"} for row in data["messages"]]}
            if any(row["text"] == rows[3].text for row in data["reports"]):
                await engine.observe(access, space, [
                    replace(rows[1], ref=replace(rows[1].ref, source_version="2"), text=None, withdrawn=True)
                ], wait_for=WaitFor.ACCEPTED)
                return {"pairs": [{"indices": [1, 3], "topic": "Format", "relation": "change"}]}
            return {"pairs": [
                {"indices": [0, 1], "topic": "Format", "relation": "change"},
                {"indices": [1, 2], "topic": "Format", "relation": "conflict"},
            ]}

        async def review(system, prompt, *, schema):
            reviewed.append(json.loads(prompt))
            return {"decisions": [{"index": 1, "relation": "none"}, {"index": 0, "relation": "change"}]}

        model.complete_json.side_effect = propose
        verifier = AsyncMock(spec=Model)
        verifier.complete_json.side_effect = review
        registry = builtin_registry()
        registry.add("host.model", "model", EmptyConfig, lambda cfg: model)
        registry.add("host.verifier", "model", EmptyConfig, lambda cfg: verifier)
        registry.add("host.embedding", "embedding", EmptyConfig, lambda cfg: AsyncMock(spec=EmbeddingModel))
        base = advanced_config()
        config = replace(base, bindings=(
            *[replace(b, dependencies={**b.dependencies, "revision_selector": "relations"})
              if b.name == "evolution" else b for b in base.bindings],
            PluginBinding("verifier", "host.verifier"),
            PluginBinding("relations", "profile.relation.review", dependencies={"model": "verifier"}),
        ))
        async with BestMemory(config, registry, environ={}) as app:
            engine = app.engine
            await engine.observe(access, space, rows[:3])
            receipt, = await engine.run_processor(access, space, "evolution")
            hit = await engine.read_evidence(access, receipt.ref)
            self.assertEqual(set(hit.sources), {rows[0].ref, rows[1].ref})
            self.assertEqual(reviewed, [{
                "reports": [{"index": i, "text": row.text} for i, row in enumerate(rows[:3])],
                "pairs": [{"index": 0, "earlier": 0, "later": 1}, {"index": 1, "earlier": 1, "later": 2}],
            }])
            await engine.observe(access, space, [rows[3]])
            with self.assertRaises(PermissionError):
                await engine.run_processor(access, space, "evolution")
            verifier.complete_json.assert_awaited_once()
            self.assertIsNone(await engine.read_evidence(access, receipt.ref))

    async def test_recommended_uses_both_channels_without_ambient_overrides(self):
        from best_memory.ports import EmbeddingModel

        class Directions(EmbeddingModel):
            """用互相正交的向量区分语义匹配和词面匹配。"""

            async def embed(self, texts):
                return [(1.0, 0.0) if text in ("harbor", "dock") else (0.0, 1.0) for text in texts]

        space = SpaceRef("t", "a")
        access = AccessContext("t", "u", frozenset({space}), frozenset({space}))
        rows = [Source(SourceRef(space, "inline", str(i), "1"), {}, "u", None, text)
                for i, text in enumerate(("dock", "harbor timetable"))]
        with patch.dict("os.environ", {"BEST_MEMORY_CONFIG_FILE": "missing.toml"}):
            async with BestMemory.recommended(Directions()) as app:
                await app.engine.observe(access, space, rows, wait_for=WaitFor.INDEXED)
                hits = await app.engine.recall(access, "harbor", 100)
                self.assertEqual({hit.text for hit in hits}, {row.text for row in rows})
                self.assertEqual(hits[0].text, "harbor timetable")
                self.assertFalse(app.engine.processors)

    async def test_bare_best_memory_observes_and_recalls_raw_sources(self):
        space = SpaceRef("t", "bare")
        access = AccessContext("t", "u", frozenset({space}), frozenset({space}))
        source = Source(SourceRef(space, "inline", "msg", "1"), {}, "u", utcnow(), "report PDF")
        async with BestMemory(environ={}) as runtime:
            engine = runtime.engine
            receipts = await engine.observe(access, space, [source])
            self.assertEqual([item.ref for item in receipts], [source.ref])
            self.assertEqual((await engine.read_evidence(access, source.ref)).text, source.text)
            self.assertEqual([item.ref for item in await engine.recall(access, "PDF", 100)], [source.ref])
            self.assertEqual(engine.processors, {})
        config = {"bindings": [
            {"name": "store", "plugin_id": "memory.store"},
            {"name": "source", "plugin_id": "inline.source"},
        ], "recall": None}
        async with BestMemory(config, core_registry(), environ={}) as runtime:
            engine = runtime.engine
            await engine.observe(access, space, [source])
            self.assertEqual((await engine.read_evidence(access, source.ref)).text, source.text)
            self.assertEqual(await engine.recall(access, "PDF", 100), ())

    async def test_model_retrieval_options_reach_plugin_instances(self):
        registry = builtin_registry()
        registry.register(
            PluginSpec("host.test-model", 1, "model", EmptyConfig), lambda cfg: FormationModel()
        )
        config = {
            "bindings": {
                "chat": {"plugin_id": "host.test-model"},
                "expanded": {
                    "plugin_id": "model.query",
                    "options": {"max_queries": 2, "expansion_timeout_seconds": 1.5},
                    "dependencies": {"retriever": "search", "model": "chat"},
                },
                "ranker": {
                    "plugin_id": "model.rank",
                    "options": {"max_candidates": 10},
                    "dependencies": {"model": "chat"},
                },
                "recall": {"dependencies": {"retrievers": ["expanded"]}},
            },
        }
        async with assemble(config, registry, environ={}) as runtime:
            self.assertEqual(runtime.engine.recall_strategy.retrievers[0].max_queries, 2)
            self.assertEqual(runtime.engine.recall_strategy.retrievers[0].expansion_timeout_seconds, 1.5)
            self.assertEqual(runtime.engine.recall_strategy.ranker.max_candidates, 10)

    async def test_support_selection_preserves_exact_parents_and_separate_revision_targets(self):
        from best_memory.plugins.support import SupportSelector

        class Pick(Model):
            """按筛选后的编号引用额外依据，修订目标仍用独立编号。"""

            async def complete(self, system, prompt):
                return json.dumps({"memories": [{"title": "Office", "content": "Open weekdays",
                                                 "parents": [1], "replace": 0, "operation": "correct"}]})

        class WrongVersion(SupportSelector):
            """同一标识的其他版本不具备本次提案资格。"""

            async def select(self, parent, candidates):
                return [replace(candidates[0].ref, version=2)]

        registry = builtin_registry()
        registry.add("host.pick", "model", EmptyConfig, lambda cfg: Pick())
        config = {"bindings": {
            "chat": {"plugin_id": "host.pick"},
            "cap": {"plugin_id": "support.budget", "options": {"max_chars": 3}},
            "curator": {"plugin_id": "evidence.curate", "dependencies": {
                "store": "store", "model": "chat", "support_selector": "cap"}},
            "form": {"plugin_id": "curate.processor", "dependencies": {"curator": "curator"}},
        }, "processors": ["form"]}
        space = SpaceRef("t", "office")
        access = AccessContext("t", "u", frozenset({space}), frozenset({space}))
        source = Source(SourceRef(space, "inline", "schedule", "1"), {}, "u", None, "Office hours")
        parent = MemoryRecord(MemoryRef(space, "current", 1), Layer.EPISODE, "Opening", "u", "u",
                              None, "Weekdays", sources=(source.ref,))
        oversized = replace(parent, ref=MemoryRef(space, "long", 1))
        short = replace(parent, ref=MemoryRef(space, "short", 1), content="9am")
        target = replace(parent, ref=MemoryRef(space, "target", 1), layer=Layer.KNOWLEDGE)
        async with BestMemory(config, registry, environ={}) as runtime:
            engine = runtime.engine
            await engine.observe(access, space, [source])
            await engine.publish(access, Revision(parent, 0, "current"))
            event = (await engine.store.changes(space, 0, 100))[-1]
            curator = engine.processors["form"].curator
            scope = access.narrow((space,))
            (revision,) = await curator.curate(scope, parent, event, [oversized, target, short])
            self.assertEqual(revision.record.parents, (parent.ref, short.ref))
            self.assertEqual(revision.record.ref, replace(target.ref, version=2))
            curator.support_selector = WrongVersion()
            with self.assertRaisesRegex(ValueError, "candidate versions"):
                await curator.curate(scope, parent, event, [short, target])

    async def test_observed_outcome_forms_skill_without_recalling_failed_raw_trace(self):
        payloads = []

        class OutcomeModel(Model):
            """记录收到的结构化执行反馈，并返回固定的可验证技能。"""

            async def complete(self, system, prompt):
                payloads.append(json.loads(prompt))
                return json.dumps({"memories": [{"title": "Report format", "content": "Verify report format",
                                                 "parents": [], "replace": None, "operation": "create"}]})

        registry = builtin_registry()
        registry.register(PluginSpec("host.outcome-model", 1, "model", EmptyConfig), lambda cfg: OutcomeModel())
        config = {"bindings": {
            "chat": {"plugin_id": "host.outcome-model"},
            "curator": {"plugin_id": "evidence.curate",
                        "options": {"transitions": {"episode": "skill"}, "outcome_claim": "trajectory.outcome",
                                    "include_related_support": False, "allow_revisions": False},
                        "dependencies": {"store": "store", "model": "chat"}},
            "formation": {"plugin_id": "curate.processor", "dependencies": {"curator": "curator"}},
            "search": {"plugin_id": "lexical.bm25", "options": {"layers": ["skill"], "include_sources": False},
                       "dependencies": {"store": "store"}},
        }, "processors": ["formation"]}
        space = SpaceRef("t", "outcome")
        access = AccessContext("t", "u", frozenset({space}), frozenset({space}))
        source = Source(SourceRef(space, "inline", "failed", "1"), {}, "u", utcnow(), "Report format failed")
        episode = MemoryRecord(MemoryRef(space, "attempt", 1), Layer.EPISODE, "Report attempt", "u", "u", None,
                               source.text, sources=(source.ref,),
                               claims=(Claim("trajectory.outcome", False, {"status": "completed"}),))
        async with BestMemory(config, registry, environ={}) as runtime:
            await runtime.engine.observe(access, space, [source])
            await runtime.engine.publish(access, Revision(episode, 0, "failed-attempt"))
            await runtime.engine.run_processor(access, space, "formation")
            (skill,) = await runtime.engine.recall(access, "report format", 1000)
            self.assertEqual(skill.layer, Layer.SKILL)
            self.assertEqual(skill.text, "Verify report format")
            self.assertEqual(skill.sources, (source.ref,))
            self.assertEqual((await runtime.engine.read_evidence(access, source.ref)).text, source.text)
            another = replace(episode, ref=MemoryRef(space, "retry", 1))
            await runtime.engine.publish(access, Revision(another, 0, "retry"))
            await runtime.engine.run_processor(access, space, "formation")
        self.assertEqual([(len(p["supports"]), p["targets"]) for p in payloads], [(1, []), (1, [])])
        self.assertEqual(payloads[0]["supports"][0]["observed_outcomes"],
                         [{"value": False, "qualifiers": {"status": "completed"}}])

    async def test_outcome_routing_isolates_failure_supports_and_revision_targets(self):
        from unittest.mock import AsyncMock

        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = [
            {"memories": [{"title": "Export", "content": content, "operation": "create",
                           "replace": None, "parents": []}]}
            for content in ("Export completed", "Format rejected")
        ]
        registry = builtin_registry()
        registry.add("host.execution", "model", EmptyConfig, lambda cfg: model)
        config = {"bindings": {
            "chat": {"plugin_id": "host.execution"},
            "curator": {"plugin_id": "evidence.curate", "dependencies": {"store": "store", "model": "chat"},
                        "options": {"transitions": {"episode": "skill"}, "outcome_claim": "done",
                                    "failure_layer": "caution"}},
            "learn": {"plugin_id": "curate.processor", "dependencies": {"curator": "curator"}},
        }, "processors": ["learn"]}
        space = SpaceRef("t", "jobs")
        access = AccessContext("t", "agent", {space}, {space})
        async with BestMemory(config, registry, environ={}) as app:
            engine = app.engine
            for key, outcome in (("ok", True), ("unknown", None), ("failed", False)):
                src = Source(SourceRef(space, "inline", key, "1"), {}, "agent", None, "Export report " + key)
                await engine.observe(access, space, [src])
                claims = () if outcome is None else (Claim("done", outcome),)
                episode = MemoryRecord(MemoryRef(space, key, 1), "episode", "Export", "u", "agent", None,
                                       src.text, sources=(src.ref,), claims=claims)
                await engine.publish(access, Revision(episode, 0, key))
                receipts = await engine.run_processor(access, space, "learn")
                if outcome is None:
                    self.assertFalse(receipts)
                    continue
                hit = await engine.read_evidence(access, receipts[0].ref)
                self.assertEqual(hit.layer, "skill" if outcome else "caution")
                self.assertEqual(hit.sources, (src.ref,))
            self.assertEqual(model.complete_json.await_count, 2)
            payload = json.loads(model.complete_json.await_args.args[1])
            self.assertEqual((len(payload["supports"]), payload["targets"]), (1, []))
            await engine.observe(access, space, [replace(src, ref=replace(src.ref, source_version="2"),
                                                        withdrawn=True, text=None)])
            self.assertIsNone(await engine.read_evidence(access, hit.ref))

    async def test_layered_config_drives_real_storage(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            toml = root / "memory.toml"
            toml.write_text(
                'processors = []\n[bindings.store]\nplugin_id = "sqlite.store"\n'
                '[bindings.store.options]\npath = "file.db"\n'
                "[connections.inline.policy]\nindex_content = false\n"
            )
            env = {
                "BEST_MEMORY_CONFIG_FILE": str(toml),
                "BEST_MEMORY_CONFIG": json.dumps(
                    {
                        "bindings": {"store": {"options": {"path": str(root / "env.db")}}},
                        "connections": {"inline": {"policy": {"persist_derivations": False}}},
                    }
                ),
            }
            with patch.dict("os.environ", env):
                async with BestMemory() as runtime:
                    self.assertTrue((root / "env.db").is_file())
                    self.assertFalse(runtime.config.connections[0].policy.index_content)
                async with assemble(
                    {"bindings": {"store": {"options": {"path": str(root / "code.db")}}}}
                ) as runtime:
                    self.assertTrue((root / "code.db").is_file())
                    self.assertEqual(runtime.config.processors, ())
                    self.assertFalse(runtime.config.connections[0].policy.persist_derivations)
                    self.assertEqual(runtime.config.providers, ("source",))

    def test_typed_config_and_environment_supply_options_for_same_plugin(self):
        cfg = default_config()
        store = PluginBinding("store", "sqlite.store")
        typed = replace(cfg, bindings=(store, *(b for b in cfg.bindings if b.name != "store")))
        env = {
            "BEST_MEMORY_CONFIG": '{"bindings":{"store":{"plugin_id":"sqlite.store","options":{"path":":memory:"}}}}'
        }
        runtime = BestMemory(typed, environ=env)
        self.assertEqual(runtime.config.bindings[0].options, {"path": ":memory:"})
        self.assertEqual(store.options, {})
        self.assertEqual(BestMemory(cfg, environ=env).config.bindings[0].options, {})

    def test_source_policy_rejects_string_false_from_environment(self):
        env = {
            "BEST_MEMORY_CONFIG": '{"connections":{"inline":{"policy":{"persist_content":"false"}}}}'
        }
        with self.assertRaisesRegex(ValueError, "persist_content must be a boolean"):
            BestMemory(environ=env)

    def test_invalid_environment_rejected_without_echoing_value(self):
        with self.assertRaisesRegex(ValueError, "^BEST_MEMORY_CONFIG must contain a JSON object$"):
            resolve_config(environ={"BEST_MEMORY_CONFIG": "invalid input with deployment values"})

    async def test_background_limit_waits_before_authorization_and_preserves_foreground_writes(self):
        spaces = (SpaceRef("t", "first"), SpaceRef("t", "second"))
        access = AccessContext("t", "u", frozenset(spaces), frozenset(spaces))
        entered = asyncio.Queue()
        release = asyncio.Event()

        async def authorize(space):
            await entered.put(space)
            await release.wait()
            return access

        cfg = default_config()
        cfg = replace(cfg, bindings=cfg.bindings + (
            PluginBinding("reviewer", "episode.review", dependencies={"store": "store"}),
            PluginBinding("review", "review.processor", dependencies={"reviewer": "reviewer"}),
            PluginBinding("background", "interval.scheduler", {"max_concurrent_runs": 1}),
        ), processors=("review",), scheduler="background",
            schedules=tuple(ProcessingSchedule(space, "review", 60) for space in spaces))
        async with BestMemory(cfg, authorize=authorize) as app:
            first = await asyncio.wait_for(entered.get(), timeout=1)
            second, = (space for space in spaces if space != first)
            try:
                source = Source(SourceRef(second, "inline", "report", "1"), {}, "u", None, "New report")
                await app.engine.observe(access, second, [source], wait_for=WaitFor.ACCEPTED)
                self.assertEqual((await app.engine.read_evidence(access, source.ref)).text, source.text)
                self.assertTrue(entered.empty())
            finally:
                release.set()
            self.assertEqual(await asyncio.wait_for(entered.get(), timeout=1), second)

    async def test_configured_view_fusion_and_event_trigger(self):
        spaces = tuple(SpaceRef("t", f"s{i}") for i in range(4))
        access = AccessContext("t", "u", frozenset(spaces[:3]), frozenset(spaces[:3]))
        registry = builtin_registry()
        registry.register(
            PluginSpec("host.view", 1, "view", EmptyConfig), lambda cfg: HostViewStrategy()
        )
        config = default_config()
        config = replace(
            config,
            bindings=config.bindings
            + (
                PluginBinding("strategy", "host.view"),
                PluginBinding("directory", "sql.directory", dependencies={"store": "store"}),
                PluginBinding("renderer", "markdown.index"),
                PluginBinding("view", "view.service", dependencies={"strategy": "strategy", "providers": ["directory"], "renderer": "renderer"}),
                PluginBinding("reviewer", "episode.review", dependencies={"store": "store"}),
                PluginBinding("review", "review.processor", dependencies={"reviewer": "reviewer"}),
            ),
            processors=("review",), eager_processors=("review",),
            views={"workbench": "view"},
            schedules=(
                ProcessingSchedule(spaces[0], "review", 120, "on_change"),
                ProcessingSchedule(spaces[1], "review", 0.01, "interval"),
            ),
        )

        async def authorize(space):
            self.assertIn(space, access.write_spaces)
            return access

        async with assemble(config, registry, authorize=authorize) as runtime:
            engine = runtime.engine
            for i, space in enumerate(spaces[:3]):
                source = Source(
                    SourceRef(space, "inline", "msg", "1"), {}, "u", utcnow(), f"Report {i}"
                )
                await engine.observe(
                    access,
                    space,
                    [source],
                    wait_for=WaitFor.ACCEPTED if i < 2 else WaitFor.PUBLISHED,
                )

            async def wait():
                for space in spaces[:2]:
                    while await engine.store.offset(space, "processor:review") == 0:
                        await asyncio.sleep(0.01)

            await asyncio.wait_for(wait(), 1)
            view = await runtime.open_view("workbench", access, spaces)
            entries = await view.list("/reports")
            self.assertEqual(len([entry for entry in entries if entry.file]), 3)
            refs = await view.references("/reports")
            self.assertEqual(len(refs), 3)
            chosen = frozenset(ref for ref in refs if ref.space == spaces[0])
            selected = await runtime.open_view("workbench", access, spaces, allowed_refs=chosen)
            self.assertEqual(await selected.references("/reports"), chosen)
            self.assertEqual(len(await selected.find(".md")), 1)
            self.assertIn("index.md", [entry.name for entry in entries])
            empty = await runtime.open_view("workbench", access, (spaces[3],))
            self.assertEqual(await empty.list(), ())
            self.assertEqual(await empty.search("Report", 1000), ())

    async def test_model_formation_across_layers(self):
        space = SpaceRef("t", "s")
        access = AccessContext("t", "u", frozenset({space}), frozenset({space}))
        registry = builtin_registry()
        registry.register(
            PluginSpec("host.formation-model", 1, "model", EmptyConfig),
            lambda cfg: FormationModel(),
        )
        config = {
            "bindings": {
                "chat": {"plugin_id": "host.formation-model"},
                "episode-model": {"plugin_id": "model.review", "dependencies": {"store": "store", "model": "chat"}},
                "knowledge-model": {"plugin_id": "evidence.curate", "dependencies": {"store": "store", "model": "chat"}},
                "episode": {"plugin_id": "review.processor", "dependencies": {"reviewer": "episode-model"}},
                "evidence": {"plugin_id": "curate.processor", "dependencies": {"curator": "knowledge-model"}},
            },
            "processors": ["episode", "evidence"],
            "eager_processors": ["episode"],
        }
        async with BestMemory(config, registry, environ={}) as runtime:
            engine = runtime.engine
            first = Source(
                SourceRef(space, "inline", "1", "1"), {}, "u", utcnow(), "Report format PDF"
            )
            await engine.observe(access, space, [first], processors=["episode", "evidence"])
            refs = [
                ref for ref in await engine.store.candidates(access) if isinstance(ref, MemoryRef)
            ]
            layers = {(await engine.store.record(ref)).layer for ref in refs}
            self.assertEqual(layers, set(Layer))
            second = Source(
                SourceRef(space, "inline", "2", "1"), {}, "u", utcnow(), "Report format HTML"
            )
            await engine.observe(access, space, [second], processors=["episode", "evidence"])
            knowledge = [
                await engine.store.record(ref)
                for ref in await engine.store.candidates(access)
                if isinstance(ref, MemoryRef)
            ]
            self.assertTrue(
                any(
                    row.layer == Layer.KNOWLEDGE and row.ref.version == 2 and "HTML" in row.content
                    for row in knowledge
                )
            )

        # 同一官方 Curator 可配置直接从经历形成技能，依赖仍引用经历的精确版本。
        config["bindings"]["knowledge-model"]["options"] = {"transitions": {"episode": "skill"}}
        async with BestMemory(config, registry, environ={}) as runtime:
            engine = runtime.engine
            await engine.observe(access, space, [first], processors=["episode", "evidence"])
            records = [
                await engine.store.record(ref)
                for ref in await engine.store.candidates(access) if isinstance(ref, MemoryRef)
            ]
            self.assertEqual({row.layer for row in records}, {Layer.EPISODE, Layer.SKILL})
            skill = next(row for row in records if row.layer == Layer.SKILL)
            episode = next(row for row in records if row.layer == Layer.EPISODE)
            self.assertEqual(skill.parents, (episode.ref,))
            self.assertEqual((await engine.read_evidence(access, skill.ref)).sources, (first.ref,))
