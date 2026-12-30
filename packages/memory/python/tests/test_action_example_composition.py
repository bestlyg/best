"""验证 action.example.replace_sources 与 keep_sources 的多示例上限、预算与权限契约。"""

from dataclasses import asdict, replace
import json
from pathlib import Path
import tomllib
import unittest

from best_memory import AccessContext, BestMemory, Candidate, RecallTrace, Source, SourceRef, SpaceRef, advanced_config
from best_memory.config import merge_engine_config
from best_memory.plugins.experience.completion import ExecutionMemory
from best_memory.plugins.experience.composition import ActionExampleCompositionConfig
from best_memory.plugins.experience.feedback import ExecutionFeedback
from best_memory.plugins.retrieval.composition import EvidenceComposer
from best_memory.plugins.retrieval.retrievers import LexicalRetriever
from best_memory.ports import Retriever


def _trajectory(space: SpaceRef, prefix: str, goal: str, action: str) -> tuple[list[Source], Source]:
    rows = [
        {"role": "user", "content": f"Workspace context for {prefix}. {goal}"},
        {"role": "assistant", "tool_calls": [{"id": f"{prefix}-call", "function": {"name": action, "arguments": "{}"}}]},
        {"role": "tool", "tool_call_id": f"{prefix}-call", "content": f"Observed {prefix}. " * 25},
    ]
    sources = [
        Source(SourceRef(space, "inline", f"{prefix}:{i}", "1"), {"session": prefix, "ordinal": i}, row["role"],
               None, json.dumps(row))
        for i, row in enumerate(rows)
    ]
    outcome = Source(SourceRef(space, "inline", f"{prefix}:outcome", "1"), {}, "environment", None, f"{prefix} ok")
    return sources, outcome


class MultiActionExampleCompositionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.space = SpaceRef("tenant", "exec")
        self.access = AccessContext("tenant", "agent", frozenset({self.space}), frozenset({self.space}))

    def test_config_rejects_invalid_max_examples(self) -> None:
        for invalid in (0, -2, True, False, 1.5, "2"):
            with self.subTest(max_examples=invalid), self.assertRaises(ValueError):
                ActionExampleCompositionConfig(max_examples=invalid)  # type: ignore[arg-type]
        for invalid in (-1, True, False, 1.5, "100"):
            with self.subTest(max_background_chars=invalid), self.assertRaises(ValueError):
                ActionExampleCompositionConfig(max_examples=1, max_background_chars=invalid)  # type: ignore[arg-type]

    async def test_background_source_budget_trims_only_when_examples_delivered(self) -> None:
        offered: tuple = ()

        class FixedRetriever(Retriever):
            async def search(self, access, query, limit):
                return [Candidate(ref, 1.0, "fixture") for ref in offered]

        config = {"processors": ["examples"], "bindings": {
            "actions": {"plugin_id": "action.trace"},
            "extract": {"plugin_id": "action.example.curate", "dependencies": {"store": "store"},
                        "options": {"outcome_claim": "execution.succeeded", "from_trace": True, "compact_request": True}},
            "examples": {"plugin_id": "curate.processor", "dependencies": {"curator": "extract"}},
            "execution": {"plugin_id": "action.complete", "options": {"processors": ["examples"]},
                          "dependencies": {"recorder": "actions"}},
            "base_composer": {"plugin_id": "budget.compose", "options": {"layer_limits": {"example": 0}}},
            "trim_bg": {
                "plugin_id": "action.example.replace_sources",
                "options": {"max_examples": 2, "max_background_chars": 80},
                "dependencies": {"delegate": "base_composer"},
            },
            "recall": {"dependencies": {"composer": "trim_bg"}},
        }}
        s1, o1 = _trajectory(self.space, "ep1", "Clean the mug.", "clean")
        short_note = Source(SourceRef(self.space, "inline", "note:short", "1"), {}, "user", None, "Short note.")
        long_noise = Source(SourceRef(self.space, "inline", "note:long", "1"), {}, "user", None, "Stale room " * 30)

        async with BestMemory(config, environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [*s1, o1, short_note, long_noise])
            execution = app.runtime.unique("execution_memory", ExecutionMemory)
            await execution.complete(engine, self.access, [s.ref for s in s1],
                                     ExecutionFeedback("ep1", True, (o1.ref,)), task_intent="Clean the mug.")
            search = LexicalRetriever(engine.store, layers=("example",), include_sources=False, memory_title_only=True)
            ex1, = await search.search(self.access, "Clean", 5)
            engine.recall_strategy.retrievers = (FixedRetriever(),)

            # 无成功示例入模时，保留全部原文（对对话/文档零影响）
            offered = (short_note.ref, long_noise.ref)
            without_example = await engine.recall(self.access, "query", budget=4000, limit=10)
            self.assertEqual([item.ref for item in without_example], [short_note.ref, long_noise.ref])

            # 交付成功示例后，保留示例和预算内高相关短背景，裁剪超额冗余原文
            offered = (s1[2].ref, short_note.ref, long_noise.ref, ex1.ref)
            trace = RecallTrace(composition=True)
            with_example = await engine.recall(self.access, "query", budget=4000, limit=10, trace=trace)
            self.assertEqual([item.ref for item in with_example], [ex1.ref, short_note.ref])
            self.assertTrue(any(d.reason == "example_background_budget" for d in trace.composition))

    async def test_replaces_multiple_examples_respecting_budget_limit_withdrawal_and_scope(self) -> None:
        offered: tuple = ()

        class FixedRetriever(Retriever):
            async def search(self, access, query, limit):
                return [Candidate(ref, 1.0, "fixture") for ref in offered]

        config = {"processors": ["examples"], "bindings": {
            "actions": {"plugin_id": "action.trace"},
            "extract": {"plugin_id": "action.example.curate", "dependencies": {"store": "store"},
                        "options": {"outcome_claim": "execution.succeeded", "from_trace": True, "compact_request": True}},
            "examples": {"plugin_id": "curate.processor", "dependencies": {"curator": "extract"}},
            "execution": {"plugin_id": "action.complete", "options": {"processors": ["examples"]},
                          "dependencies": {"recorder": "actions"}},
            "base_composer": {"plugin_id": "budget.compose", "options": {"layer_limits": {"example": 0}}},
            "replace_two": {"plugin_id": "action.example.replace_sources", "options": {"max_examples": 2},
                            "dependencies": {"delegate": "base_composer"}},
            "keep_two": {"plugin_id": "action.example.keep_sources", "options": {"max_examples": 2},
                         "dependencies": {"delegate": "base_composer"}},
            "recall": {"dependencies": {"composer": "replace_two"}},
        }}

        s1, o1 = _trajectory(self.space, "ep1", "Clean the mug.", "clean")
        s2, o2 = _trajectory(self.space, "ep2", "Heat the mug.", "heat")
        s3, o3 = _trajectory(self.space, "ep3", "Cool the mug.", "cool")
        unrelated = Source(SourceRef(self.space, "inline", "note:0", "1"), {}, "user", None, "Unrelated note.")

        async with BestMemory(config, environ={}) as app:
            engine = app.engine
            await engine.observe(self.access, self.space, [*s1, o1, *s2, o2, *s3, o3, unrelated])
            execution = app.runtime.unique("execution_memory", ExecutionMemory)
            await execution.complete(engine, self.access, [s.ref for s in s1],
                                     ExecutionFeedback("ep1", True, (o1.ref,)), task_intent="Clean the mug.")
            await execution.complete(engine, self.access, [s.ref for s in s2],
                                     ExecutionFeedback("ep2", True, (o2.ref,)), task_intent="Heat the mug.")
            await execution.complete(engine, self.access, [s.ref for s in s3],
                                     ExecutionFeedback("ep3", True, (o3.ref,)), task_intent="Cool the mug.")

            search = LexicalRetriever(engine.store, layers=("example",), include_sources=False, memory_title_only=True)
            ex1, = await search.search(self.access, "Clean", 5)
            ex2, = await search.search(self.access, "Heat", 5)
            ex3, = await search.search(self.access, "Cool", 5)
            engine.recall_strategy.retrievers = (FixedRetriever(),)

            # 1) replace_two 替换前两条同源轨迹，第三条受 max_examples=2 限制保持原文
            offered = (s1[2].ref, unrelated.ref, s2[2].ref, s3[2].ref, ex1.ref, ex2.ref, ex3.ref)
            trace = RecallTrace(composition=True)
            hits = await engine.recall(self.access, "mug", budget=4000, trace=trace)
            self.assertEqual([h.ref for h in hits], [ex1.ref, unrelated.ref, ex2.ref, s3[2].ref])
            self.assertEqual(sum(r.reason == "example_replaced_source" for r in trace.composition), 2)
            self.assertEqual(sum(r.reason == "selected" and r.layer == "example" for r in trace.composition), 2)

            # 2) allowed_refs 收窄后仅允许授权示例替换
            allowed = frozenset((s1[2].ref, unrelated.ref, s2[2].ref, s3[2].ref, ex2.ref))
            narrowed = await engine.recall(self.access, "mug", budget=4000, allowed_refs=allowed)
            self.assertEqual([h.ref for h in narrowed], [s1[2].ref, unrelated.ref, ex2.ref, s3[2].ref])

            # 3) 无示例候选时原样返回委托选择
            offered = (s1[2].ref, unrelated.ref)
            plain = await engine.recall(self.access, "mug", budget=4000)
            self.assertEqual([h.ref for h in plain], [s1[2].ref, unrelated.ref])

            # 4) keep_two 在条数上限下只插入能放进 limit 的示例
            offered = (s1[2].ref, s2[2].ref, ex1.ref, ex2.ref)
            engine.recall_strategy.composer = app.runtime.get("keep_two", EvidenceComposer)
            kept_all = await engine.recall(self.access, "mug", budget=4000, limit=4)
            self.assertEqual([h.ref for h in kept_all], [ex1.ref, s1[2].ref, ex2.ref, s2[2].ref])
            kept_one = await engine.recall(self.access, "mug", budget=4000, limit=3)
            self.assertEqual([h.ref for h in kept_one], [ex1.ref, s1[2].ref, s2[2].ref])

            # 5) 撤回 ep1 结果来源后，ex1 自动失效，ep2 与 ep3 依次递补两个席位
            engine.recall_strategy.composer = app.runtime.get("replace_two", EvidenceComposer)
            await engine.observe(
                self.access, self.space,
                [replace(o1, ref=replace(o1.ref, source_version="2"), text=None, withdrawn=True)],
            )
            offered = (s1[2].ref, unrelated.ref, s2[2].ref, s3[2].ref, ex1.ref, ex2.ref, ex3.ref)
            after_withdraw = await engine.recall(self.access, "mug", budget=4000)
            self.assertEqual([h.ref for h in after_withdraw], [s1[2].ref, unrelated.ref, ex2.ref, ex3.ref])

    def test_unified_action_candidate_toml_merges_into_execution_advanced_config(self) -> None:
        toml_path = Path(__file__).resolve().parents[2] / "examples/configs/advanced_unified_action_candidate.toml"
        merged = merge_engine_config(
            asdict(advanced_config(host_ranker=True, execution_examples=3)),
            tomllib.loads(toml_path.read_text()),
        )
        bindings = {row["name"]: row for row in merged["bindings"]}
        self.assertEqual(bindings["example_delivery"]["plugin_id"], "action.example.replace_sources")
        self.assertEqual(bindings["example_delivery"]["options"]["max_examples"], 2)
        self.assertEqual(bindings["action_examples"]["options"]["compact_request"], True)
        self.assertEqual(bindings["composer"]["options"]["layer_limits"], {"example": 0, "action_trace": 0})
        self.assertEqual(bindings["session_cohesion"]["plugin_id"], "session_cohesion.compose")
        self.assertEqual(bindings["focused_passage_shortlist"]["plugin_id"], "cross_encoder.passages")
        self.assertEqual(bindings["ranker"]["plugin_id"], "host.ranker")

    def test_unified_v2_toml_merges_with_tool_gated_session_cohesion(self) -> None:
        toml_path = Path(__file__).resolve().parents[2] / "examples/advanced_unified_v2.toml"
        merged = merge_engine_config(
            asdict(advanced_config(host_ranker=True, execution_examples=3)),
            tomllib.loads(toml_path.read_text()),
        )
        bindings = {row["name"]: row for row in merged["bindings"]}
        self.assertEqual(bindings["example_delivery"]["plugin_id"], "action.example.replace_sources")
        self.assertEqual(bindings["example_delivery"]["options"]["max_examples"], 2)
        self.assertEqual(bindings["example_delivery"]["dependencies"]["delegate"], "session_cohesion")
        self.assertEqual(bindings["session_cohesion"]["plugin_id"], "session_cohesion.compose")
        self.assertEqual(bindings["session_cohesion"]["options"]["require_tool_result"], True)
        self.assertEqual(bindings["session_cohesion"]["dependencies"]["delegate"], "composer")
        self.assertEqual(bindings["session_cohesion"]["dependencies"]["passthrough"], "ordered_excerpts")
        self.assertEqual(bindings["ordered_excerpts"]["options"]["projected_sources_only"], True)
        self.assertEqual(bindings["ordered_excerpts"]["dependencies"]["delegate"], "adjacent_messages")
        self.assertEqual(bindings["adjacent_messages"]["plugin_id"], "session.compose")
        self.assertEqual(bindings["adjacent_messages"]["options"]["group_adjacent"], True)
        self.assertEqual(bindings["adjacent_messages"]["dependencies"]["delegate"], "retained_neighbors")
        self.assertEqual(bindings["retained_neighbors"]["plugin_id"], "retained_neighbor.compose")
        self.assertEqual(bindings["retained_neighbors"]["options"]["retain_percent"], 85)
        self.assertEqual(bindings["retained_neighbors"]["dependencies"]["delegate"], "projected_sources")
        self.assertEqual(bindings["projected_sources"]["plugin_id"], "source_projection.compose")
        self.assertEqual(bindings["projected_sources"]["dependencies"]["delegate"], "composer")


if __name__ == "__main__":
    unittest.main()
