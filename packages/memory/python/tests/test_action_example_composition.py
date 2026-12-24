"""验证 action.example.replace_sources 与 keep_sources 的多示例上限、预算与权限契约。"""

from dataclasses import replace
import json
import unittest

from best_memory import AccessContext, BestMemory, Candidate, RecallTrace, Source, SourceRef, SpaceRef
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


if __name__ == "__main__":
    unittest.main()
