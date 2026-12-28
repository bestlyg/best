"""用真实回环 HTTP 核对可选服务的身份和 SDK 证据契约。"""

import asyncio
from contextlib import asynccontextmanager
from dataclasses import asdict, replace
from datetime import UTC, datetime
from importlib.util import find_spec
import json
import os
import secrets
import socket
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen


@asynccontextmanager
async def loopback(app):
    """在私有端口驱动真实 ASGI lifespan，退出时排空服务。"""
    import uvicorn

    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        address = f"http://127.0.0.1:{listener.getsockname()[1]}"
        server = uvicorn.Server(uvicorn.Config(app, log_level="error", access_log=False))
        task = asyncio.create_task(server.serve(sockets=[listener]))
        try:
            async with asyncio.timeout(10):
                while not server.started:
                    if task.done():
                        await task
                        raise RuntimeError("HTTP test server exited during startup")
                    await asyncio.sleep(0.01)
            yield address
        finally:
            server.should_exit = True
            await task


async def call(address, route, body=None, *, token=None):
    """跨套接字发送 JSON，返回状态码、反序列化结果和缓存策略。"""
    headers = {} if token is None else {"Authorization": f"Bearer {token}"}
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode()
    request = Request(address + route, data=data, headers=headers)

    def send():
        try:
            result = urlopen(request, timeout=8)
        except HTTPError as error:
            result = error
        with result:
            return result.status, json.load(result), result.headers.get("Cache-Control")

    return await asyncio.to_thread(send)


@unittest.skipUnless(find_spec("fastapi") and find_spec("uvicorn"), "Requires the server extra")
class HTTPServiceTests(unittest.IsolatedAsyncioTestCase):
    """以真实协议复用 SDK，并验证授权来自服务端。"""

    async def test_http_fact_path_replans_from_only_model_eligible_current_evidence(self):
        from time import monotonic
        from unittest.mock import AsyncMock

        from best_memory import AccessContext, BestMemory, MemoryRef, Source, SourceRef, SpaceRef
        from best_memory.plugins.facts.contracts import FactHop, MemoryAtom
        from best_memory.plugins.facts.path_recall import FactPathRecall
        from best_memory.plugins.facts.planning import FactAnchorHints, FactAnchorProvider
        from best_memory.ports import Model
        from best_memory.runtime import EmptyConfig
        from best_memory_server import create_app, server_registry
        from best_memory_server.contracts import ref_payload

        class Anchors(FactAnchorProvider):
            async def first_hops(self, request):
                return FactAnchorHints(
                    {key: (FactHop("owner"),) for key in ("Atlas", "Zephyr")},
                    {"Atlas": "current project", "Zephyr": "archived project"},
                )

        model = AsyncMock(spec=Model)
        registry = server_registry()
        registry.add("host.chat", "model", EmptyConfig, lambda _: model)
        registry.add("host.anchors", "fact_anchors", EmptyConfig, lambda _: Anchors())
        memory = BestMemory({
            "recall": "path",
            "connections": {"local": {"provider_id": "inline", "policy": {"index_content": False}}},
            "bindings": {
                "model": {"plugin_id": "host.chat"},
                "anchors": {"plugin_id": "host.anchors"},
                "planner": {"plugin_id": "fact.question", "dependencies": {"model": "model"}, "options": {
                    "predicates": {"owner": "person responsible for the project", "office": "workspace location"},
                }},
                "latest": {"plugin_id": "fact.latest", "options": {"predicates": ["owner", "office"]}},
                "reader": {"plugin_id": "fact.reader", "dependencies": {"resolver": "latest"}},
                "path": {"plugin_id": "fact.path.recall", "dependencies": {
                    "planner": "planner", "reader": "reader", "delegate": "recall", "anchors": "anchors",
                }},
                "anchor_first": {"plugin_id": "fact.path.recall", "options": {"prefer_verified_anchors": True},
                                 "dependencies": {
                                     "planner": "planner", "reader": "reader", "delegate": "recall", "anchors": "anchors",
                                 }},
                "anchor_cached": {"plugin_id": "fact.path.recall",
                                  "options": {"prefer_verified_anchors": True, "fallback_plan_ttl_seconds": 30},
                                  "dependencies": {
                                      "planner": "planner", "reader": "reader", "delegate": "recall", "anchors": "anchors",
                                  }},
            },
        }, registry, environ={})
        token = secrets.token_urlsafe(32)
        space = SpaceRef("local", "default")
        access = AccessContext("local", "service", {space}, {space})
        edges = (
            ("inline", "atlas-owner", "Atlas", "owner", "Mira"),
            ("inline", "mira-office", "Mira", "office", "B7"),
            ("local", "zephyr-owner", "Zephyr", "owner", "Cara"),
        )
        no_plan = {"subject": None, "hops": []}
        steps = [{"predicate": "owner", "reverse": False}, {"predicate": "office", "reverse": False}]
        with patch.dict(os.environ, {"BEST_MEMORY_SERVER_TOKEN": token}):
            async with loopback(create_app(memory)) as address:
                refs = {}
                for connection, key, subject, predicate, value in edges:
                    source = Source(SourceRef(space, connection, key, "1"), {}, "editor", None,
                                    f"{subject} {predicate} {value}")
                    await memory.engine.observe(access, space, [source])
                    ref = refs[key] = MemoryRef(space, key, 1)
                    await memory.engine.publish(access, MemoryAtom(
                        ref, subject, predicate, value, (source.ref,),
                    ).revision(key))
                query = {"query": "Where is the office of the current project owner?",
                         "budget": 1000, "include_trace": True}
                model.complete_json.side_effect = [no_plan, {"subject": "Atlas", "hops": steps}]
                status, reply, _ = await call(address, "/v1/recall", query, token=token)
                self.assertEqual(status, 200)
                self.assertEqual([item["ref"] for item in reply["evidence"]],
                                 [ref_payload(refs[key]) for key in ("atlas-owner", "mira-office")])
                self.assertIn(["fact_path_replanned", 1], reply["trace"])
                payload = json.loads(model.complete_json.call_args.args[1])
                self.assertEqual(payload["first_hops"], {"Atlas": [steps[0]]})
                self.assertEqual(payload["contextual_subjects"], {"Atlas": "current project"})

                model.complete_json.reset_mock()
                model.complete_json.side_effect = [no_plan]
                limited = {**query, "allowed_refs": [ref_payload(refs["zephyr-owner"])]}
                status, reply, _ = await call(address, "/v1/recall", limited, token=token)
                self.assertEqual(status, 200)
                self.assertNotIn(["fact_path_replanned", 1], reply["trace"])
                model.complete_json.assert_awaited_once()

                memory.engine.recall_strategy = memory.runtime.get("anchor_first", FactPathRecall)
                model.complete_json.reset_mock()
                model.complete_json.side_effect = [{"subject": "Atlas", "hops": steps}]
                status, reply, _ = await call(address, "/v1/recall", query, token=token)
                self.assertEqual(status, 200)
                self.assertEqual([item["ref"] for item in reply["evidence"]],
                                 [ref_payload(refs[key]) for key in ("atlas-owner", "mira-office")])
                self.assertIn(["fact_path_anchor_planned", 1], reply["trace"])
                model.complete_json.assert_awaited_once()
                self.assertEqual(json.loads(model.complete_json.call_args.args[1])["first_hops"],
                                 {"Atlas": [steps[0]]})

                model.complete_json.reset_mock()
                model.complete_json.side_effect = [no_plan]
                status, reply, _ = await call(address, "/v1/recall", limited, token=token)
                self.assertEqual(status, 200)
                self.assertNotIn(["fact_path_anchor_planned", 1], reply["trace"])
                model.complete_json.assert_awaited_once()
                self.assertNotIn("first_hops", json.loads(model.complete_json.call_args.args[1]))

                model.complete_json.reset_mock()
                model.is_temporarily_unavailable.side_effect = lambda error: isinstance(error, TimeoutError)
                model.complete_json.side_effect = TimeoutError("Model transport timed out")
                status, reply, _ = await call(address, "/v1/recall", query, token=token)
                original_status, original, _ = await call(
                    address, "/v1/recall", {**query, "historical": True}, token=token,
                )
                self.assertEqual((status, reply["evidence"]), (original_status, original["evidence"]))
                self.assertTrue(reply["evidence"])
                self.assertIn(["fact_path_unavailable", 1], reply["trace"])
                model.complete_json.assert_awaited_once()

                model.complete_json.side_effect = ValueError("Unexpected response contract")
                with self.assertRaisesRegex(ValueError, "Unexpected response contract"):
                    await memory.engine.recall(access, query["query"], query["budget"])

                memory.engine.recall_strategy = memory.runtime.get("anchor_cached", FactPathRecall)
                model.complete_json.side_effect = [{"subject": "Atlas", "hops": steps}]
                status, warm, _ = await call(address, "/v1/recall", query, token=token)
                self.assertEqual(status, 200)
                self.assertIn(["fact_path_selected", 1], warm["trace"])
                self.assertNotIn(["fact_path_plan_reused", 1], warm["trace"])

                newer_source = Source(SourceRef(space, "inline", "mira-new-office", "1"), {}, "editor", None,
                                      "Mira's current office is C2.")
                await memory.engine.observe(access, space, [newer_source])
                new_office = replace(refs["mira-office"], version=2)
                await memory.engine.publish(access, MemoryAtom(
                    new_office, "Mira", "office", "C2", (newer_source.ref,),
                ).revision("new-office"))
                model.complete_json.side_effect = TimeoutError("Model transport timed out")
                status, reused, _ = await call(address, "/v1/recall", query, token=token)
                self.assertEqual(status, 200)
                self.assertEqual([item["ref"] for item in reused["evidence"]],
                                 [ref_payload(refs["atlas-owner"]), ref_payload(new_office)])
                self.assertIn(["fact_path_plan_reused", 1], reused["trace"])

                status, restricted, _ = await call(address, "/v1/recall", limited, token=token)
                self.assertEqual(status, 200)
                self.assertNotIn(["fact_path_plan_reused", 1], restricted["trace"])

                with patch("best_memory.plugins.facts.path_recall.monotonic", return_value=monotonic() + 31):
                    status, expired, _ = await call(address, "/v1/recall", query, token=token)
                self.assertEqual(status, 200)
                self.assertIn(["fact_path_unavailable", 1], expired["trace"])
                self.assertNotIn(["fact_path_plan_reused", 1], expired["trace"])

    async def test_http_compaction_preserves_summary_order_and_applies_current_scope(self):
        from unittest.mock import AsyncMock

        from best_memory import AccessContext, BestMemory, Source, SourceRef, SpaceRef
        from best_memory.plugins.consolidation import Consolidator
        from best_memory.plugins.retrieval.ordered_evidence import OrderedEvidenceAlternatives, OrderedEvidenceProvider
        from best_memory.ports import Model
        from best_memory.runtime import EmptyConfig
        from best_memory_server import create_app, server_registry
        from best_memory_server.contracts import evidence_payload, ref_payload

        publications = {}
        lookups = []

        class PublishedNotes(OrderedEvidenceProvider):
            async def locate(self, request):
                key = (request.attributes or {}).get("document_summary")
                lookups.append(key)
                return publications.get(key, ())

        token = secrets.token_urlsafe(32)
        space = SpaceRef("local", "default")
        access = AccessContext("local", "service", {space}, {space})
        sources = [Source(SourceRef(space, "inline", key, "1"), {}, "reader", None, text)
                   for key, text in (("first", "The meeting started."), ("last", "The meeting ended."),
                                     ("appendix", "Follow up on Friday."))]
        model = AsyncMock(spec=Model)
        model.complete.return_value = "The meeting started and ended."
        registry = server_registry()
        registry.add("host.test_model", "model", EmptyConfig, lambda _: model)
        registry.add("host.notes", "ordered_evidence_provider", EmptyConfig, lambda _: PublishedNotes())
        sdk = BestMemory({"recall": "notes_first", "bindings": {
            "notes": {"plugin_id": "host.notes"},
            "notes_first": {"plugin_id": "ordered_evidence.recall",
                            "dependencies": {"provider": "notes", "delegate": "recall"}},
            "background": {"plugin_id": "host.test_model"},
            "summaries": {"plugin_id": "tree.summary", "options": {"generation": "notes"},
                          "dependencies": {"model": "background"}},
        }}, registry, environ={})
        with patch.dict(os.environ, {"BEST_MEMORY_SERVER_TOKEN": token}):
            async with loopback(create_app(sdk)) as address:
                await sdk.engine.observe(access, space, sources)
                compact = "/v1/summaries/compact"
                selected = [ref_payload(item.ref) for item in sources[:2]]
                request = {"ordered_refs": selected, "limit": 1, "budget": 1000}
                mixed = {**request, "ordered_refs": [selected[0], {**selected[1], "space_id": "other"}]}
                self.assertEqual((await call(address, compact, mixed, token=token))[0], 403)
                model.complete.assert_not_awaited()
                status, compacted, cache = await call(address, compact, request, token=token)
                self.assertEqual((status, cache), (200, "no-store"))
                tree = sdk.runtime.get("summaries", Consolidator)
                summary = await tree.consolidate(sdk.engine, access, [item.ref for item in sources[:2]])
                self.assertEqual(compacted, {"refs": [ref_payload(summary)]})
                model.complete.assert_awaited_once()
                ordered = (sources[2].ref, summary, sources[2].ref)
                body = {"ordered_refs": [ref_payload(ref) for ref in ordered]}
                route = "/v1/evidence/batch"
                status, response, cache = await call(address, route, body, token=token)
                expected = await sdk.engine.read_evidence_batch(access, ordered)
                self.assertEqual((status, cache), (200, "no-store"))
                self.assertEqual(response, {"evidence": [evidence_payload(item) for item in expected]})
                scoped = {**body, "allowed_refs": [ref_payload(summary)]}
                self.assertEqual((await call(address, route, scoped, token=token))[1],
                                 {"evidence": [evidence_payload(expected[1])]})
                publications["meeting"] = ordered[:2]
                recall = {"query": "started", "budget": 1000, "include_trace": True}
                attributes = {"document_summary": "meeting"}
                chosen = {**recall, "attributes": attributes}
                status, response, _ = await call(address, "/v1/recall", chosen, token=token)
                self.assertEqual(status, 200)
                self.assertEqual([item["ref"] for item in response["evidence"]],
                                 [ref_payload(ref) for ref in ordered[:2]])
                self.assertIn(["ordered_evidence_selected", 2], response["trace"])
                sdk_result = await sdk.engine.recall(access, "started", 1000, attributes=attributes)
                self.assertEqual(response["evidence"], [evidence_payload(item) for item in sdk_result])
                delivery_group = [ref_payload(ref) for ref in ordered[:2]]
                self.assertEqual([item["delivery_group"] for item in response["evidence"]], [delivery_group] * 2)

                lookups_before = len(lookups)
                focused = {**attributes, "evidence_coverage": "focused"}
                status, precise, _ = await call(address, "/v1/recall", {**recall, "attributes": focused},
                                                 token=token)
                self.assertEqual(status, 200)
                self.assertEqual(len(lookups), lookups_before)
                self.assertIn(["ordered_evidence_delegated", 1], precise["trace"])
                self.assertIn(ref_payload(sources[0].ref), [item["ref"] for item in precise["evidence"]])
                sdk_precise = await sdk.engine.recall(access, "started", 1000, attributes=focused)
                self.assertEqual(precise["evidence"], [evidence_payload(item) for item in sdk_precise])
                self.assertEqual(len(lookups), lookups_before)

                invalid = {**attributes, "evidence_coverage": "wide"}
                status, _, _ = await call(address, "/v1/recall", {**recall, "attributes": invalid}, token=token)
                self.assertEqual(status, 400)
                with self.assertRaisesRegex(ValueError, "Evidence coverage must be focused or broad"):
                    await sdk.engine.recall(access, "started", 1000, attributes=invalid)
                self.assertEqual(len(lookups), lookups_before)

                limited = {"allowed_refs": [ref_payload(sources[0].ref)]}
                scoped_recall = await call(address, "/v1/recall", {**chosen, **limited}, token=token)
                self.assertEqual([item["ref"] for item in scoped_recall[1]["evidence"]], [selected[0]])
                self.assertIn(["ordered_evidence_delegated", 1], scoped_recall[1]["trace"])

                publications["meeting-with-backup"] = OrderedEvidenceAlternatives((ordered[:2], ordered[:1]))
                preferred = {**recall, "attributes": {"document_summary": "meeting-with-backup"}}
                status, bundled, _ = await call(address, "/v1/recall", preferred, token=token)
                self.assertEqual(status, 200)
                self.assertEqual(bundled["evidence"], response["evidence"])
                status, within_budget, _ = await call(address, "/v1/recall",
                                                      {**preferred, "budget": len(sources[2].text)}, token=token)
                self.assertEqual(status, 200)
                self.assertEqual(within_budget["evidence"], [evidence_payload(expected[0])])
                self.assertIn(["ordered_evidence_alternative", 1], within_budget["trace"])

                # 业务范围追加了原文，旧原文仍有权读取，但文档代际已经变化。
                verifying, continue_delivery = asyncio.Event(), asyncio.Event()
                generation = 1

                async def current_generation():
                    verifying.set()
                    await continue_delivery.wait()
                    return generation == 1

                publications["changing"] = OrderedEvidenceAlternatives((ordered[:2],), current_generation)
                selected_generation = {**recall, "attributes": {"document_summary": "changing"}}
                pending = asyncio.create_task(call(address, "/v1/recall", selected_generation, token=token))
                try:
                    await asyncio.wait_for(verifying.wait(), timeout=1)
                    appended = Source(SourceRef(space, "inline", "new-minute", "1"), {}, "reader", None,
                                      "The meeting continued in the afternoon.")
                    await sdk.engine.observe(access, space, [appended])
                    generation = 2
                finally:
                    continue_delivery.set()
                    status, stale, _ = await pending
                self.assertEqual(status, 200)
                self.assertEqual(stale["evidence"], [])
                self.assertIn(["ordered_evidence_publication_unavailable", 1], stale["trace"])
                self.assertEqual(await sdk.engine.read_evidence_batch(access, ordered), expected)
                publications["changing"] = (appended.ref,)
                status, current, _ = await call(address, "/v1/recall", selected_generation, token=token)
                self.assertEqual(status, 200)
                self.assertEqual([item["ref"] for item in current["evidence"]], [ref_payload(appended.ref)])

                stalled, cancelled = asyncio.Event(), asyncio.Event()

                async def unavailable_catalog():
                    try:
                        await stalled.wait()
                    finally:
                        cancelled.set()

                publications["changing"] = OrderedEvidenceAlternatives(((appended.ref,),), unavailable_catalog)
                status, timed_out, _ = await asyncio.wait_for(
                    call(address, "/v1/recall", selected_generation, token=token), timeout=2,
                )
                self.assertTrue(cancelled.is_set())
                self.assertEqual(status, 200)
                self.assertEqual(timed_out["evidence"], [])
                self.assertIn(["ordered_evidence_publication_unavailable", 1], timed_out["trace"])

                revised = replace(sources[0], ref=replace(sources[0].ref, source_version="2"),
                                  text="The meeting started late.")
                await sdk.engine.observe(access, space, [revised])
                newest = await call(address, "/v1/recall", chosen, token=token)
                self.assertEqual([item["ref"] for item in newest[1]["evidence"]], [ref_payload(revised.ref)])
                self.assertIn(["ordered_evidence_delegated", 1], newest[1]["trace"])

                status, alternate, _ = await call(address, "/v1/recall", preferred, token=token)
                self.assertEqual(status, 200)
                self.assertEqual(alternate["evidence"], [evidence_payload(expected[0])])
                self.assertIn(["ordered_evidence_alternative", 1], alternate["trace"])
                scoped_alternate = await call(address, "/v1/recall", {**preferred, **limited}, token=token)
                self.assertEqual(scoped_alternate[1]["evidence"], [])
                self.assertIn(["ordered_evidence_delegated", 1], scoped_alternate[1]["trace"])

                revoked = replace(revised, ref=replace(sources[0].ref, source_version="3"), withdrawn=True)
                await sdk.engine.observe(access, space, [revoked])
                self.assertEqual((await call(address, route, body, token=token))[1],
                                 {"evidence": [evidence_payload(expected[0])]})
                self.assertEqual((await call(address, compact, request, token=token))[0], 403)
                model.complete.assert_awaited_once()

    async def test_real_http_matches_sdk_and_keeps_tenants_separate(self):
        from best_memory import AccessContext, BestMemory, MemoryRef, RecallTrace, Source, SourceRef, SpaceRef
        from best_memory.plugins.facts.contracts import MemoryAtom
        from best_memory_server import create_app, server_registry
        from best_memory_server.contracts import evidence_payload, ref_payload

        token_a, token_b = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        grants = [{"token_env": variable, "tenant_id": tenant, "principal_id": "agent",
                   "read_spaces": ["inbox"], "write_spaces": ["inbox"]}
                  for variable, tenant in (("BEST_MEMORY_TEST_A", "a"), ("BEST_MEMORY_TEST_B", "b"))]
        config = {
            "bindings": {"auth": {"plugin_id": "http.bearer", "options": {"grants": grants}}},
            "access": "auth",
        }
        sdk = BestMemory(config, server_registry(), environ={})
        expected_space = SpaceRef("a", "inbox")
        sdk_access = AccessContext("a", "agent", {expected_space}, {expected_space})
        text = "Use the blue ledger for invoices."
        with patch.dict(os.environ, {"BEST_MEMORY_TEST_A": token_a, "BEST_MEMORY_TEST_B": token_b}):
            async with BestMemory(environ={}) as independent, loopback(create_app(sdk)) as address:
                self.assertEqual((await call(address, "/healthz"))[:2], (200, {"status": "ready"}))
                observation = {"space_id": "inbox", "sources": [
                    {"source_id": "invoice", "source_version": "v1", "text": text, "speaker": "user"},
                ]}
                self.assertEqual((await call(address, "/v1/observations", observation))[0], 401)
                denied = {**observation, "space_id": "other"}
                self.assertEqual((await call(address, "/v1/observations", denied, token=token_a))[0], 403)
                unknown = {**observation, "tenant_id": "b"}
                self.assertEqual((await call(address, "/v1/observations", unknown, token=token_a))[0], 422)
                status, result, _ = await call(address, "/v1/observations", observation, token=token_a)
                self.assertEqual(status, 200)
                ref = result["receipts"][0]["ref"]
                await independent.engine.observe(sdk_access, expected_space, [
                    Source(SourceRef(expected_space, "inline", "invoice", "v1"), {}, "user", None, text),
                ])
                for budget in (len(text), len(text) - 1):
                    request = {"query": "invoices", "budget": budget, "limit": 1}
                    status, result, cache = await call(address, "/v1/recall", request, token=token_a)
                    expected = await independent.engine.recall(sdk_access, "invoices", budget, limit=1)
                    self.assertEqual((status, cache), (200, "no-store"))
                    wire = json.loads(json.dumps([evidence_payload(item) for item in expected], default=str))
                    self.assertEqual(result["evidence"], wire)
                timestamped = {"query": "invoices", "budget": len(text) + len("user") + 3, "limit": 1,
                               "layout": "timestamped_lines", "include_trace": True, "include_composition": True}
                response = (await call(address, "/v1/recall", timestamped, token=token_a))[1]
                self.assertEqual(response["evidence"], [])
                self.assertIn(["delivered", 0], response["trace"])
                trace = RecallTrace(composition=True)
                await independent.engine.recall(sdk_access, "invoices", timestamped["budget"], limit=1,
                                                overhead=lambda item, _: len(item.speaker) + 4, trace=trace)
                decisions = response["composition_decisions"]
                self.assertTrue(decisions)
                self.assertEqual(decisions, [asdict(decision) for decision in trace.composition])
                timings = response["timings_ms"]
                self.assertGreaterEqual(timings["strategy"][0], timings["stored_retrieval"][0])
                self.assertGreaterEqual(timings["finalize"][0], 0)
                request = {"query": "invoices", "budget": 300}
                self.assertEqual((await call(address, "/v1/recall", request, token=token_b))[1], {"evidence": []})
                self.assertEqual((await call(address, "/v1/evidence", {"ref": ref}, token=token_b))[0], 404)
                self.assertEqual((await call(address, "/v1/evidence", {"ref": ref}, token=token_a))[1]["text"], text)
                self.assertEqual((await call(address, "/v1/recall", {**request, "spaces": []},
                                             token=token_a))[1], {"evidence": []})
                origin = SourceRef(expected_space, "inline", "invoice", "v1")
                observed, start, end = (datetime(2025, 1, day, tzinfo=UTC) for day in (2, 5, 8))
                atom = MemoryAtom(MemoryRef(expected_space, "invoice-ledger", 1), "Invoices", "ledger",
                                  "blue ledger", (origin,), occurred_at=observed, valid_from=start, valid_until=end)
                await sdk.engine.publish(sdk_access, atom.revision("invoice-ledger"))
                fact = ref_payload(atom.ref)
                lookup = {"ref": fact, "at": start.isoformat()}
                focus = {**request, "at": lookup["at"], "allowed_refs": [fact]}
                status, direct, _ = await call(address, "/v1/evidence", lookup, token=token_a)
                self.assertEqual(status, 200)
                at = datetime.fromisoformat
                self.assertEqual(tuple(at(direct[key]) for key in ("occurred_at", "valid_from", "valid_until")),
                                 (observed, start, end))
                recalled, = (await call(address, "/v1/recall", focus, token=token_a))[1]["evidence"]
                self.assertEqual(tuple(recalled[key] for key in ("valid_from", "valid_until")),
                                 (direct["valid_from"], direct["valid_until"]))
                self.assertEqual((await call(address, "/v1/evidence", {**lookup, "at": end.isoformat()},
                                             token=token_a))[0], 404)
                await sdk.engine.observe(sdk_access, expected_space, [
                    Source(replace(origin, source_version="v2"), {}, "user", observed, withdrawn=True),
                ])
                self.assertEqual((await call(address, "/v1/evidence", {**lookup, "historical": True},
                                             token=token_a))[0], 404)
                restored = {"source_id": "invoice", "source_version": "v3", "text": "New invoice format."}
                registration = {"space_id": expected_space.space_id, "sources": [restored]}
                for attempt in (restored, {**restored, "expected_previous_version": None}):
                    status, _, _ = await call(address, "/v1/observations", {**registration, "sources": [attempt]},
                                              token=token_a)
                    self.assertEqual(status, 409)
                allowed = {**restored, "expected_previous_version": "v2"}
                status, result, _ = await call(address, "/v1/observations", {**registration, "sources": [allowed]},
                                               token=token_a)
                self.assertEqual(status, 200)
                restored_ref = result["receipts"][0]["ref"]
                for ref_to_check in (lookup["ref"], ref):
                    status, _, _ = await call(address, "/v1/evidence", {
                        "ref": ref_to_check, "at": lookup["at"], "historical": True,
                    }, token=token_a)
                    self.assertEqual(status, 404)
                status, payload, _ = await call(address, "/v1/evidence", {
                    "ref": restored_ref, "historical": True,
                }, token=token_a)
                self.assertEqual((status, payload["text"]), (200, "New invoice format."))
        self.assertIsNone(sdk.engine)

    async def test_background_profile_skips_superseded_source_and_withdraws_evidence(self):
        from dataclasses import replace
        from unittest.mock import AsyncMock

        from best_memory import AccessContext, BestMemory, SpaceRef, advanced_config
        from best_memory.events import EventBus
        from best_memory.ports import EmbeddingModel, Model
        from best_memory.runtime import EmptyConfig, PluginBinding, ProcessingSchedule
        from best_memory_server import create_app, server_registry
        from best_memory_server.contracts import ref_payload

        space = SpaceRef("a", "inbox")
        access = AccessContext("a", "agent", {space}, {space})
        pending, resume, formed = asyncio.Event(), asyncio.Event(), asyncio.Event()
        facts = []

        async def classify(system, prompt, *, schema):
            if not pending.is_set():
                pending.set()
                await resume.wait()
            return {"reports": [{"index": 0, "predicate": "preference"}]}

        async def authorize(target):
            self.assertEqual(target, space)
            return access

        async def completed(event):
            if event.processor == "profile" and event.refs:
                facts.extend(event.refs)
                formed.set()

        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = classify
        class FixedEmbedding(EmbeddingModel):
            async def embed(self, texts):
                return [[1.0, 0.0] for _ in texts]

        registry = server_registry()
        registry.add("host.model", "model", EmptyConfig, lambda _: model)
        registry.add("host.embedding", "embedding", EmptyConfig, lambda _: FixedEmbedding())
        config = advanced_config()
        auth = PluginBinding("auth", "http.bearer", {"grants": [
            {"token_env": "BEST_MEMORY_BACKGROUND_TEST", "tenant_id": "a", "principal_id": "agent",
             "read_spaces": ["inbox"], "write_spaces": ["inbox"]},
        ]})
        config = replace(
            config, access="auth", eager_processors=(), processors=(*config.processors, "index"),
            bindings=(*config.bindings, auth,
                      PluginBinding("index", "index.processor", dependencies={"recall": "recall"})),
            schedules=tuple(ProcessingSchedule(space, name, 0.05, "on_change") for name in ("profile", "index")),
        )
        events = EventBus()
        events.subscribe("processor.completed", completed)
        sdk = BestMemory(config, registry, environ={}, authorize=authorize, events=events)
        token = secrets.token_urlsafe(32)
        request = {"query": "invoice format", "budget": 1000}
        first = {"source_id": "invoice", "source_version": "1", "text": "I prefer PDF invoice format.",
                 "speaker": "user"}
        revised = {**first, "source_version": "2", "text": "I prefer CSV invoice format."}
        tombstone = {**revised, "source_version": "3", "text": None, "withdrawn": True}
        with patch.dict(os.environ, {"BEST_MEMORY_BACKGROUND_TEST": token}):
            async with loopback(create_app(sdk)) as address:
                async def submit(row):
                    status, body, _ = await call(address, "/v1/observations",
                                                 {"space_id": "inbox", "sources": [row], "wait_for": "accepted"},
                                                 token=token)
                    self.assertEqual(status, 200)
                    return body["receipts"][0]["ref"]

                try:
                    old = await submit(first)
                    await asyncio.wait_for(pending.wait(), 3)
                    status, early, _ = await call(address, "/v1/recall", request, token=token)
                    self.assertEqual(status, 200)
                    self.assertEqual([item["ref"] for item in early["evidence"]], [old])
                    new = await submit(revised)
                    self.assertEqual((await call(address, "/v1/evidence", {"ref": old}, token=token))[0], 404)
                finally:
                    resume.set()

                await asyncio.wait_for(formed.wait(), 3)
                fact, = facts
                fact_ref = ref_payload(fact)
                status, payload, _ = await call(address, "/v1/evidence", {"ref": fact_ref}, token=token)
                self.assertEqual(status, 200)
                self.assertEqual(payload["sources"], [new])
                self.assertEqual(model.complete_json.await_count, 2)

                await submit(tombstone)
                for ref in (new, fact_ref):
                    status, _, _ = await call(address, "/v1/evidence", {"ref": ref}, token=token)
                    self.assertEqual(status, 404)
                _, result, _ = await call(address, "/v1/recall", request, token=token)
                self.assertEqual(result["evidence"], [])

    async def test_process_feedback_and_resolve_fused_directory(self):
        from best_memory import BestMemory, MemoryRef, SpaceRef
        from best_memory.plugins.injection import InjectionRule
        from best_memory.plugins.views.contracts import DirectoryRef, Mount, ViewPlan
        from best_memory.plugins.views.planning import StaticViewStrategy
        from best_memory.runtime import EmptyConfig
        from best_memory_server import create_app, server_registry

        token = secrets.token_urlsafe(32)
        read = ("inbox", "project")
        registry = server_registry()
        plan = ViewPlan(
            (Mount("/notes", tuple(DirectoryRef("sql-memory", SpaceRef("a", key), "episode") for key in read),
                   tasks=("lookup",), write_space=SpaceRef("a", "inbox")),),
        )
        registry.add("host.strategy", "view_strategy", EmptyConfig, lambda _: StaticViewStrategy(plan))
        config = {
            "bindings": {
                "auth": {"plugin_id": "http.bearer", "options": {"grants": [
                    {"token_env": "BEST_MEMORY_TEST_VIEW", "tenant_id": "a", "principal_id": "agent",
                     "read_spaces": list(read), "write_spaces": list(read)},
                ]}},
                "strategy": {"plugin_id": "host.strategy"},
                "directory": {"plugin_id": "sql.directory", "dependencies": {"store": "store"}},
                "view": {"plugin_id": "view.service",
                         "dependencies": {"strategy": "strategy", "providers": ["directory"]}},
                "episodes": {"plugin_id": "episode.review", "dependencies": {"store": "store"}},
                "review": {"plugin_id": "review.processor", "dependencies": {"reviewer": "episodes"}},
                "feedback": {"plugin_id": "evidence.feedback"},
                "actions": {"plugin_id": "action.trace"},
                "execution": {"plugin_id": "action.complete", "dependencies": {"recorder": "actions"}},
            },
            "access": "auth", "views": {"all": "view"}, "processors": ["review"],
        }
        runtime = BestMemory(
            config, registry,
            injections={"all": (InjectionRule("guide", "Consult the policy."),)},
            environ={},
        )
        with patch.dict(os.environ, {"BEST_MEMORY_TEST_VIEW": token}):
            async with loopback(create_app(runtime)) as address:
                targets = []
                feedback_source = None
                for space in read:
                    _, observed, _ = await call(address, "/v1/observations", {
                        "space_id": space, "sources": [
                            {"source_id": "note", "source_version": "1", "text": f"Policy in {space}."},
                        ],
                    }, token=token)
                    _, formed, _ = await call(address, "/v1/processors/run", {
                        "space_id": space, "processor": "review",
                    }, token=token)
                    target = formed["receipts"][0]
                    targets.append(target["ref"])
                    _, progress, _ = await call(address, "/v1/operations/status", {
                        "space_id": space, "operation_id": observed["receipts"][0]["operation_id"],
                    }, token=token)
                    self.assertGreaterEqual(progress["consumer_offsets"]["processor:review"],
                                            observed["receipts"][0]["seq"])
                    if space == "inbox":
                        _, outcome, _ = await call(address, "/v1/observations", {
                            "space_id": space, "wait_for": "accepted", "sources": [
                                {"source_id": "success", "source_version": "1", "text": "Action succeeded."},
                            ],
                        }, token=token)
                        feedback_source = outcome["receipts"][0]["ref"]
                route = "/v1/views/all/observations"
                note = {"path": "/notes", "sources": [{"source_id": "extra", "source_version": "1", "text": "new"}]}
                for constraint in ({"spaces": ["project"]}, {"allowed_refs": []}, {"path": "/"}):
                    denied, _, _ = await call(address, route, {**note, **constraint}, token=token)
                    self.assertEqual(denied, 403)
                code, written, _ = await call(address, route, note, token=token)
                self.assertEqual(code, 200)
                self.assertEqual(written["receipts"][0]["ref"]["space_id"], "inbox")
                code, found, _ = await call(address, "/v1/views/all/search", {
                    "query": "Policy", "task": "lookup", "budget": 300, "spaces": ["project"],
                }, token=token)
                self.assertEqual(code, 200)
                self.assertEqual([item["ref"] for item in found["evidence"]], targets[1:])
                _, directory, _ = await call(address, "/v1/views/all/list", {"path": "/notes"}, token=token)
                self.assertEqual(
                    {entry["ref"]["space_id"] for entry in directory["entries"] if entry["ref"]},
                    set(read),
                )
                self.assertTrue(any(entry["name"] == "index.md" for entry in directory["entries"]))
                _, narrow, _ = await call(address, "/v1/views/all/list",
                                          {"path": "/notes", "spaces": ["inbox"]}, token=token)
                self.assertEqual([entry["ref"] for entry in narrow["entries"] if entry["ref"]], targets[:1])
                index = Request(address + "/v1/views/all/file", data=b'{"path":"/notes/index.md"}',
                                headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})

                def read_index():
                    with urlopen(index, timeout=8) as response:
                        return response.read().decode()

                page = await asyncio.to_thread(read_index)
                for entry in directory["entries"]:
                    if entry["kind"] == "file":
                        self.assertIn(entry["name"], page)
                context_request = {"profile": "all", "view": "all", "budget": 30}
                _, context, _ = await call(address, "/v1/context", context_request, token=token)
                self.assertEqual(context["items"][0]["text"], "Consult the policy.")
                code, traced, cache = await call(address, "/v1/context", {
                    **context_request, "include_trace": True,
                }, token=token)
                self.assertEqual((code, cache), (200, "no-store"))
                timings = traced.pop("timings_ms")
                self.assertEqual(context, traced)
                self.assertEqual(set(timings), {"context.view", "context.targets", "context.compose"})
                self.assertTrue(all(len(values) == 1 and values[0] >= 0 for values in timings.values()))
                code, result, _ = await call(address, "/v1/feedback", {
                    "target": targets[0], "stage": "applied", "execution_id": "execution-1",
                    "succeeded": True, "observations": [feedback_source], "environment_id": "workspace:before-export",
                }, token=token)
                self.assertEqual(code, 200)
                saved = result["receipt"]["ref"]
                self.assertEqual(saved["space_id"], "inbox")
                record = await runtime.engine.store.record(
                    MemoryRef(SpaceRef("a", saved["space_id"]), saved["memory_id"], saved["version"]),
                )
                self.assertEqual(record.claims[0].qualifiers["execution_environment"], "workspace:before-export")
                messages = [
                    {"role": "user", "content": "The dashboard shows pending items. Mark the invoice processed."},
                    {"role": "assistant", "tool_calls": [
                        {"id": "step", "function": {"name": "mark_invoice", "arguments": "{}"}},
                    ]},
                    {"role": "tool", "tool_call_id": "step", "content": "Done",
                     "executed_call": {"name": "mark_invoice", "arguments": '{"state":"processed"}'}},
                ]
                _, stored, _ = await call(address, "/v1/observations", {
                    "space_id": "inbox", "sources": [
                        {"source_id": f"trajectory-{index}", "source_version": "1", "text": json.dumps(message)}
                        for index, message in enumerate(messages)
                    ],
                }, token=token)
                code, recorded, _ = await call(address, "/v1/executions", {
                    "execution_id": "execution-2", "succeeded": True,
                    "messages": [receipt["ref"] for receipt in stored["receipts"]],
                    "observations": [feedback_source],
                    "task_intent": "Mark the invoice processed.",
                    "execution_receipts": [stored["receipts"][2]["ref"]],
                }, token=token)
                self.assertEqual(code, 200)
                _, action, _ = await call(address, "/v1/evidence", {"ref": recorded["receipt"]["ref"]}, token=token)
                self.assertEqual((action["layer"], len(action["sources"])), ("action_trace", 4))
                self.assertEqual(action["title"], "Mark the invoice processed.")
                self.assertEqual(json.loads(action["text"])["observed_actions"], [{
                    "name": "mark_invoice", "arguments": '{"state":"processed"}', "execution_confirmed": True,
                    "proposed": {"name": "mark_invoice", "arguments": "{}"},
                }])

    async def test_http_live_source_is_request_only(self):
        from best_memory import BestMemory, Source, SourceRef
        from best_memory.ports import QueryableSourceProvider
        from best_memory.runtime import EmptyConfig
        from best_memory_server import create_app, server_registry

        class LiveProvider(QueryableSourceProvider):
            """模拟允许当前主体使用且禁止落库的外部文本。"""

            provider_id = "live"

            async def search(self, connection, request, access, query, limit):
                ref = SourceRef(request.space, connection.connection_id, "real-message-id", "v1")
                return (Source(ref, {}, "user", None, "A live invoice update"),)

        token = secrets.token_urlsafe(32)
        registry = server_registry()
        registry.add("host.live", "source", EmptyConfig, lambda _: LiveProvider())
        runtime = BestMemory({
            "bindings": {"live": {"plugin_id": "host.live"}},
            "providers": ["source", "live"],
            "connections": {"live": {"provider_id": "live", "policy": {
                "persist_reference": False, "persist_content": False, "index_content": False,
                "persist_derivations": False,
            }}},
        }, registry, environ={})
        with patch.dict(os.environ, {"BEST_MEMORY_SERVER_TOKEN": token}):
            async with loopback(create_app(runtime)) as address:
                query = {"query": "invoice", "budget": 2000}
                code, result, _ = await call(address, "/v1/recall", {**query, "include_composition": True, "source_queries": [
                    {"space_id": "default", "connection_id": "live"},
                ]}, token=token)
                item, = result["evidence"]
                self.assertEqual((code, item["request_only"], item["text"]), (200, True, "A live invoice update"))
                self.assertIsNone(result["composition_decisions"])
                self.assertNotEqual(item["ref"]["source_id"], "real-message-id")
                self.assertEqual((await call(address, "/v1/evidence", {"ref": item["ref"]}, token=token))[0], 404)
                self.assertEqual((await call(address, "/v1/recall", query, token=token))[1], {"evidence": []})
                deny = {"space_id": "default", "sources": [
                    {"connection_id": "live", "source_id": "real-message-id", "source_version": "v1"},
                ]}
                self.assertEqual((await call(address, "/v1/observations", deny, token=token))[0], 403)
