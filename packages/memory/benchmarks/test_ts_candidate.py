"""End-to-end tests for the Python -> TypeScript (Node 24) BestMemory evaluation bridge."""

from __future__ import annotations

import asyncio
from argparse import Namespace
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from httpx import ConnectError

MEMORY_ROOT = Path(__file__).resolve().parents[1]
if str(MEMORY_ROOT / "benchmarks") not in sys.path:
    sys.path.insert(0, str(MEMORY_ROOT / "benchmarks"))

import configured_candidate as candidate
from best_memory import AccessContext, MemoryRef, RecallTrace, Source, SourceRef, SpaceRef, WaitFor
from best_memory.plugins.experience.feedback import ExecutionFeedback
from best_memory.ports import EmbeddingModel, PairScorer
from formation_snapshot import formation_identity, freeze_sdk, restore_tree, snapshot_root, tree_digest
from generation_gate import GenerationGate
from local_evaluation import RecallArchive
from official_memoryarena_search import search_arm_failure
from replay_dialogue_composition import archived_misses
from ts_candidate import TsBestMemoryApp, TsBridgeError


class _FakeEmbeddingAndScorer(EmbeddingModel, PairScorer):
    def __init__(self) -> None:
        self.embed_calls = 0
        self.score_calls = 0

    async def embed(self, texts):
        self.embed_calls += 1
        out = []
        for text in texts:
            t = text.lower()
            out.append([
                1.0 if "aurora" in t else 0.1,
                1.0 if "release" in t else 0.1,
                1.0 if "alfworld" in t else 0.1,
                0.5,
            ])
        return out

    async def score(self, query, texts):
        self.score_calls += 1
        q_tokens = set(query.lower().split())
        scores = []
        for text in texts:
            overlap = len(q_tokens & set(text.lower().split()))
            scores.append(min(1.0, 0.2 + 0.3 * overlap))
        return scores


class _FakeModel:
    def __init__(self) -> None:
        self.calls = 0

    async def complete(self, system: str, prompt: str) -> str:
        self.calls += 1
        return "ok"

    async def complete_json(self, system: str, prompt: str, schema: dict) -> dict:
        self.calls += 1
        return {
            "facts": [
                {
                    "predicate": "preference",
                    "value": "uses pnpm run test:memory before release",
                    "quote": "release uses pnpm run test:memory",
                }
            ]
        }

    async def generate(self, task: str, input_data):
        self.calls += 1
        return {"ok": True}


class TsCandidateBridgeTests(unittest.IsolatedAsyncioTestCase):
    async def test_archive_records_actual_typescript_recall_stages(self) -> None:
        space = SpaceRef("evaluation", "trace")
        access = AccessContext("evaluation", "trace", {space}, {space})
        sources = [
            Source(SourceRef(space, "inline", f"turn-{i}", "1"), {"session": "planning", "ordinal": i},
                   "user", None, f"Aurora release checklist for milestone {i}.")
            for i in range(3)
        ]
        refs = frozenset(item.ref for item in sources[:2])
        async with TsBestMemoryApp(packages_root=MEMORY_ROOT.parent) as app:
            await app.engine.observe(access, space, sources, wait_for=WaitFor.INDEXED)
            query = "aurora release checklist"
            options = {"budget": 800, "limit": 1, "allowed_refs": refs}
            expected = await app.engine.recall(access, query, **options)
            archive = RecallArchive(app.engine.recall_strategy)
            with archive.capture() as (trace, state):
                actual = await app.engine.recall(access, query, trace=trace, **options)
            self.assertEqual(actual, expected)
            self.assertEqual(len(actual), 1)
            self.assertEqual(dict(state["stages"])["resolved"], 2)
            self.assertEqual(dict(state["stages"])["visible"], 1)
            self.assertTrue(state["typescript"]["channels"])
            self.assertTrue(any(row["reason"] == "selected" for row in state["composition_decisions"]))
            stages = {row["name"]: row["items"] for row in state["typescript"]["evidence_stages"]}
            self.assertNotIn("turn-2", {item["ref"].get("source_id") for rows in stages.values() for item in rows})
            self.assertEqual([item["ref"]["source_id"] for item in stages["visible"]], [actual[0].ref.source_id])
            self.assertNotIn("text", stages["resolved"][0])
            omitted, = refs.difference(item.ref for item in actual)
            misses = archived_misses(state, space, {omitted.source_id})
            self.assertIn("composition_input", [row["stage"] for row in misses[0]["stages"]])
            self.assertNotIn("visible", [row["stage"] for row in misses[0]["stages"]])

            anonymous = RecallTrace(composition=True)
            await app.engine.recall(access, query, trace=anonymous, **options)
            self.assertEqual(anonymous.stages, trace.stages)
            self.assertEqual(anonymous.composition, trace.composition)
            self.assertFalse(hasattr(anonymous, "typescript"))

            await app.engine.observe(access, space, [
                replace(sources[0], ref=replace(sources[0].ref, source_version="2"), withdrawn=True, text=None),
            ], wait_for=WaitFor.ACCEPTED)
            with archive.capture() as (trace, current):
                await app.engine.recall(access, query, trace=trace, **options)
            current_refs = {item["ref"].get("source_id")
                            for stage in current["typescript"]["evidence_stages"] for item in stage["items"]}
            self.assertNotIn(sources[0].ref.source_id, current_refs)

    async def test_typescript_formation_snapshot_restores_without_model_formation(self) -> None:
        space = SpaceRef("evaluation", "snapshot")
        access = AccessContext("evaluation", "snapshot", frozenset({space}), frozenset({space}))
        query = "What does project aurora release use?"
        source = Source(
            ref=SourceRef(space, "inline", "turn-1", "1"),
            locator={"session": "s1", "ordinal": 0},
            speaker="user",
            occurred_at=datetime(2026, 12, 28, 3, 0, tzinfo=UTC),
            text="Project aurora release uses pnpm run test:memory for verification.",
        )
        with tempfile.TemporaryDirectory(prefix="ts-formation-snapshot-") as directory:
            root = Path(directory).resolve()
            receipt = root / "archive.json"
            settings = {"packages_root": MEMORY_ROOT.parent, "preset": "qwen38-27b",
                        "embedding": _FakeEmbeddingAndScorer(), "host_ranker": True}
            cold_model = _FakeModel()
            async with TsBestMemoryApp(**settings, storage_root=root / "cold", model=cold_model) as cold:
                formed = await cold.engine.observe(access, space, [source], wait_for=WaitFor.INDEXED)
                self.assertTrue(any(isinstance(item.ref, MemoryRef) for item in formed))
                self.assertGreater(cold_model.calls, 0)
                saved = freeze_sdk(receipt, space.space_id, root / "cold", cold.assembly)
                expected = await cold.engine.recall(access, query, budget=8000, limit=10)
                self.assertTrue(expected)
                with self.assertRaises(FileExistsError):
                    freeze_sdk(receipt, space.space_id, root / "cold", cold.assembly)

            snapshot = snapshot_root(receipt, space.space_id, "sdk")
            self.assertTrue((snapshot / "memory.node.sqlite3").is_file())
            self.assertTrue((snapshot / "vectors.node.sqlite3").is_file())
            restored = root / "restored"
            restore_tree(receipt, space.space_id, "sdk", saved["sha256"], restored)
            replay_model = _FakeModel()
            async with TsBestMemoryApp(**settings, storage_root=restored, model=replay_model) as app:
                self.assertEqual(formation_identity(app.assembly), saved["writer"])
                hits = await app.engine.recall(access, query, budget=8000, limit=10)
                self.assertEqual([(h.ref, h.text, h.spans) for h in hits],
                                 [(h.ref, h.text, h.spans) for h in expected])
                self.assertEqual(replay_model.calls, 0)
            self.assertEqual(tree_digest(snapshot), saved["sha256"])

    async def test_ts_bridge_preserves_unicode_line_and_paragraph_separators(self) -> None:
        space = SpaceRef("eval", "unicode-separators")
        access = AccessContext("eval", "user", frozenset({space}), frozenset({space}))
        ref = SourceRef(space, "inline", "turn-1", "1")
        content = "第一行\u2028第二行\u2029新段落"
        source = Source(ref=ref, locator={}, speaker="user", occurred_at=None, text=content)

        async with TsBestMemoryApp(packages_root=MEMORY_ROOT.parent) as app:
            receipts = await app.engine.observe(access, space, [source], wait_for=WaitFor.ACCEPTED)
            self.assertEqual([receipt.ref for receipt in receipts], [ref])
            evidence = await app.engine.read_evidence(access, ref)
            self.assertEqual(evidence.text, content)

    async def test_search_receipt_keeps_host_failure_provenance_without_the_message(self) -> None:
        class IntermittentEmbedding(_FakeEmbeddingAndScorer):
            unavailable = True

            async def embed_query(self, query):
                if self.unavailable:
                    raise ConnectError("unrecorded fixture detail")
                return (await self.embed([query]))[0]

        embedding = IntermittentEmbedding()
        space = SpaceRef("eval", "bridge-recovery")
        access = AccessContext("eval", "user", frozenset({space}), frozenset({space}))
        ref = SourceRef(space, "inline", "turn-1", "1")
        source = Source(ref=ref, locator={}, speaker="user", occurred_at=None, text="Aurora release checklist")

        async with TsBestMemoryApp(packages_root=MEMORY_ROOT.parent, embedding=embedding, model=_FakeModel()) as app:
            self.assertEqual(list(await app.engine.recall(access, "aurora release", budget=1000)), [])
            self.assertEqual(embedding.embed_calls, 0)
            self.assertEqual(embedding.score_calls, 0)
            await app.engine.observe(access, space, [source], wait_for=WaitFor.INDEXED)
            try:
                await app.engine.recall(access, "aurora release", budget=1000)
            except TsBridgeError as error:
                self.assertIn("unrecorded fixture detail", str(error))
                receipt = search_arm_failure(error)
            else:
                self.fail("Expected the embedding failure to cross the bridge")
            self.assertEqual(receipt["error"], "RuntimeError")
            self.assertEqual(receipt["bridge_failure"], {
                "operation": "recall", "stage": "host_callback", "error_type": "ConnectError",
                "host_operation": "embedding.embed_query",
            })
            self.assertNotIn("unrecorded fixture detail", str(receipt))
            embedding.unavailable = False
            recovered = await app.engine.recall(access, "aurora release", budget=1000)
            self.assertEqual([item.ref for item in recovered], [ref])

            with self.assertRaises(TsBridgeError) as engine_error:
                await app._rpc("fixture.unknown", {})
            self.assertEqual(engine_error.exception.details, {
                "operation": "fixture.unknown", "stage": "engine", "error_type": "Error",
            })

    async def test_malformed_bridge_output_fails_pending_request_while_child_is_alive(self) -> None:
        spawn = asyncio.create_subprocess_exec
        script = (
            "import sys\n"
            "sys.stdin.readline()\n"
            "sys.stderr.write('diagnostic on stderr\\n')\n"
            "sys.stderr.flush()\n"
            "print(sys.argv[1], flush=True)\n"
            "sys.stdin.read()\n"
        )

        for output, failure in (
            ("{malformed", "reader failed.*JSONDecodeError"),
            ("[]", "reader failed.*ValueError"),
            ("{}", "reader failed.*ValueError"),
            ('{"id": 1, "error": "malformed"}', "reader failed.*AttributeError"),
            ('{"id": 0, "error": {"type": "SyntaxError"}}', "rejected a request frame"),
        ):
            async def spawn_fixture(*_command, **options):
                return await spawn(sys.executable, "-u", "-c", script, output, **options)

            app = TsBestMemoryApp(packages_root=MEMORY_ROOT.parent)
            with (
                self.subTest(output=output),
                patch("ts_candidate.ensure_ts_built", return_value=("node", "bridge", "loader", None)),
                patch("ts_candidate.asyncio.create_subprocess_exec", new=spawn_fixture),
                self.assertRaisesRegex(TsBridgeError, f"TS BestMemory bridge {failure}") as raised,
            ):
                await asyncio.wait_for(app.__aenter__(), timeout=2)
            self.assertEqual(raised.exception.details, {"operation": "init", "stage": "transport"})
            self.assertIsNone(app._proc)
            self.assertFalse(app._pending)

    async def test_bridge_failure_releases_an_active_host_callback_slot(self) -> None:
        spawn = asyncio.create_subprocess_exec
        script = (
            "import json, sys\n"
            "sys.stdin.readline()\n"
            "print(json.dumps({'host_call': 1, 'method': 'model.complete', "
            "'params': {'system': '', 'prompt': ''}}), flush=True)\n"
            "sys.stdin.readline()\n"
            "print('[]', flush=True)\n"
            "sys.stdin.read()\n"
        )

        async def spawn_fixture(*_command, **options):
            return await spawn(sys.executable, "-u", "-c", script, **options)

        started = asyncio.Event()
        released = asyncio.Event()
        callback = None
        with tempfile.TemporaryDirectory(prefix="ts-bridge-host-gate-") as temporary:
            gate = GenerationGate(Path(temporary), max_wait_seconds=0.5)
            gate.set_limit(1)

            class WaitingModel:
                async def complete(self, system, prompt):
                    nonlocal callback
                    callback = asyncio.current_task()
                    async with gate.request_async():
                        started.set()
                        try:
                            await asyncio.Future()
                        finally:
                            released.set()

            app = TsBestMemoryApp(packages_root=MEMORY_ROOT.parent, model=WaitingModel())
            with (
                patch("ts_candidate.ensure_ts_built", return_value=("node", "bridge", "loader", None)),
                patch("ts_candidate.asyncio.create_subprocess_exec", new=spawn_fixture),
            ):
                opening = asyncio.create_task(app.__aenter__())
                try:
                    await asyncio.wait_for(started.wait(), timeout=2)
                    await app._send({"fixture": "close bridge"})
                    with self.assertRaisesRegex(RuntimeError, "TS BestMemory bridge reader failed"):
                        await asyncio.wait_for(opening, timeout=2)
                    self.assertTrue(released.is_set())
                    async with gate.request_async():
                        pass
                finally:
                    if not opening.done():
                        opening.cancel()
                        await asyncio.gather(opening, return_exceptions=True)
                    if callback is not None and not callback.done():
                        callback.cancel()
                        await asyncio.gather(callback, return_exceptions=True)

    async def test_ts_bridge_observe_recall_storage_and_execution(self) -> None:
        packages_root = MEMORY_ROOT.parent
        embedding = _FakeEmbeddingAndScorer()
        model = _FakeModel()
        with tempfile.TemporaryDirectory(prefix="ts-bridge-test-") as tmp:
            storage_root = Path(tmp) / "store"
            app = TsBestMemoryApp(
                packages_root=packages_root,
                preset="qwen38-27b",
                embedding=embedding,
                model=model,
                host_ranker=True,
                storage_root=storage_root,
            )
            async with app:
                self.assertEqual(app.assembly["engine_runtime"], "typescript")
                self.assertEqual(app.assembly["preset"], "qwen38-27b")
                self.assertEqual(app.assembly["preset_version"], "2.0.2")
                self.assertIn("execution_memory", app.runtime.ports)

                space = SpaceRef("eval", "ts-smoke")
                access = AccessContext("eval", "user", frozenset({space}), frozenset({space}))
                now = datetime(2026, 12, 28, 3, 0, tzinfo=UTC)
                sources = [
                    Source(
                        ref=SourceRef(space, "inline", "turn-1", "1"),
                        locator={"session": "s1", "ordinal": 0},
                        speaker="user",
                        occurred_at=now,
                        text="Project aurora release uses pnpm run test:memory for verification.",
                    ),
                    Source(
                        ref=SourceRef(space, "inline", "turn-2", "1"),
                        locator={"session": "s1", "ordinal": 1},
                        speaker="assistant",
                        occurred_at=now,
                        text="Understood, project aurora release gate runs pnpm run test:memory.",
                    ),
                ]
                receipts = await app.engine.observe(access, space, sources, wait_for=WaitFor.INDEXED)
                self.assertGreaterEqual(len(receipts), 2)
                self.assertTrue(any(isinstance(r.ref, MemoryRef) for r in receipts))
                self.assertGreater(model.calls, 0)
                self.assertGreater(embedding.embed_calls, 0)

                hits = await app.engine.recall(
                    access,
                    "What does project aurora release use?",
                    budget=8000,
                    limit=10,
                )
                self.assertTrue(hits)
                self.assertTrue(any("aurora" in h.text.lower() for h in hits))
                self.assertGreater(embedding.score_calls, 0)

                # Store proxy & execution completion work across the bridge (real tool trajectory format)
                candidates = await app.engine.store.candidates(access)
                self.assertGreaterEqual(len(candidates), 2)
                traj_sources = [
                    Source(
                        ref=SourceRef(space, "inline", "act-1", "1"),
                        locator={"session": "s2", "ordinal": 0},
                        speaker="user",
                        occurred_at=now,
                        text='{"role":"user","content":"Verify aurora release"}',
                    ),
                    Source(
                        ref=SourceRef(space, "inline", "act-2", "1"),
                        locator={"session": "s2", "ordinal": 1},
                        speaker="assistant",
                        occurred_at=now,
                        text='{"role":"assistant","tool_calls":[{"id":"c1","function":{"name":"run","arguments":"pnpm test"}}]}',
                    ),
                    Source(
                        ref=SourceRef(space, "inline", "act-3", "1"),
                        locator={"session": "s2", "ordinal": 2},
                        speaker="tool",
                        occurred_at=now,
                        text='{"role":"tool","tool_call_id":"c1","content":"all tests passed"}',
                    ),
                    Source(
                        ref=SourceRef(space, "inline", "act-4", "1"),
                        locator={"session": "s2", "ordinal": 3},
                        speaker="system",
                        occurred_at=now,
                        text="Task succeeded",
                    ),
                ]
                await app.engine.observe(access, space, traj_sources, wait_for=WaitFor.ACCEPTED)
                exec_mem = app.runtime.unique("execution_memory")
                trace_receipt = await exec_mem.complete(
                    app.engine,
                    access,
                    [traj_sources[0].ref, traj_sources[1].ref, traj_sources[2].ref],
                    task_intent="Verify aurora release",
                    feedback=ExecutionFeedback(
                        execution_id="exec-1",
                        succeeded=True,
                        observations=(traj_sources[3].ref,),
                    ),
                )
                self.assertIsNotNone(trace_receipt)

            self.assertTrue((storage_root / "memory.node.sqlite3").is_file())
            self.assertTrue((storage_root / "vectors.node.sqlite3").is_file())

    async def test_open_candidate_routes_to_ts_runtime(self) -> None:
        embedding = _FakeEmbeddingAndScorer()
        model = _FakeModel()
        args = Namespace(
            candidate_preset="qwen38-27b",
            candidate_factory=None,
            candidate_config=None,
            candidate_runtime="ts",
            local_archive=False,
            model="qwen38_27b_junlian_tp4",
            budget=8000,
            limit=12,
        )
        selection = candidate.request(args)
        self.assertEqual(selection["runtime"], "ts")
        async with candidate.open_candidate(args, selection, embedding, model=model) as (app, _, assembly):
            self.assertEqual(assembly["engine_runtime"], "typescript")
            self.assertEqual(assembly["preset"], "qwen38-27b")
            self.assertEqual(assembly["preset_version"], "2.0.2")


    async def test_frozen_candidate_requires_the_realized_typescript_assembly(self) -> None:
        from product_baseline import fingerprint

        args = Namespace(candidate_runtime="ts", candidate_preset=None, candidate_config=None,
                         candidate_factory=candidate.SHARED_ADVANCED_FACTORY, local_archive=True)
        embedding, model = _FakeEmbeddingAndScorer(), _FakeModel()
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            selection = candidate.request(args)
            async with candidate.open_candidate(
                args, selection, embedding, model=model, storage_root=Path(first),
            ) as (_, _, measured):
                self.assertEqual(measured["engine_runtime"], "typescript")
            frozen = {"assembly_sha256": fingerprint(measured)}
            with patch.object(candidate, "active_freeze", return_value=("freeze", frozen)):
                async with candidate.open_candidate(
                    args, selection, embedding, model=model, storage_root=Path(second),
                ) as (_, _, current):
                    self.assertEqual(current, measured)
                frozen["assembly_sha256"] = fingerprint({**measured, "node_version": "different"})
                with self.assertRaisesRegex(ValueError, "differs from the frozen"):
                    async with candidate.open_candidate(
                        args, selection, embedding, model=model, storage_root=Path(second),
                    ):
                        self.fail("The mismatched assembly reached the evaluator")


if __name__ == "__main__":
    unittest.main()
