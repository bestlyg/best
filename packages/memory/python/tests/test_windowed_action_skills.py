"""验证跨轨迹周期技能归纳、槽位更新与撤回安全，以及技能前置交付契约。"""

from __future__ import annotations

import json
import unittest

from best_memory import (
    AccessContext,
    BestMemory,
    Layer,
    Source,
    SourceRef,
    SpaceRef,
    WaitFor,
)
from best_memory.plugins.experience.completion import ExecutionMemory
from best_memory.plugins.experience.feedback import ExecutionFeedback
from best_memory.ports import EmbeddingModel, Model, PairScorer
from best_memory.presets.qwen38_27b import QWEN_PRESET


class FakeEmbedding(EmbeddingModel):
    dimension = 4

    async def embed(self, texts):
        return tuple((1.0, 0.0, 0.0, 0.0) for _ in texts)


class FakeScorer(PairScorer):
    async def score(self, query, texts):
        return [0.5 for _ in texts]


class FakeConsolidationModel(Model):
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    async def complete(self, system: str, prompt: str) -> str:
        raise AssertionError("Expected complete_json")

    async def complete_json(self, system: str, prompt: str, *, schema: dict[str, object]):
        self.calls.append((system, prompt, schema))
        return self.responses[len(self.calls) - 1]


def _make_config(window_size: int = 3, max_skills: int = 2) -> dict:
    return {
        "preset": f"{QWEN_PRESET.name}@{QWEN_PRESET.version}",
        "processors": (
            "profile", "evolution", "episodes", "skills", "lessons", "examples", "windowed_skills",
        ),
        "bindings": {
            "recall": {
                "dependencies": {
                    "retrievers": ["search", "vector", "example_search", "active_skills"],
                    "composer": "example_delivery",
                },
            },
            "active_skills": {
                "plugin_id": "action.skills.active",
                "options": {"max_skills": max_skills},
                "dependencies": {"store": "store"},
            },
            "windowed_skills": {
                "plugin_id": "action.skill_window.processor",
                "options": {"window_size": window_size, "max_skills": max_skills},
                "dependencies": {"model": "model"},
            },
            "execution": {
                "plugin_id": "action.complete",
                "options": {"processors": ("examples", "windowed_skills")},
                "dependencies": {"recorder": "actions"},
            },
            "example_delivery": {
                "plugin_id": "action.example.replace_sources",
                "options": {"max_examples": 2, "max_skills": max_skills},
                "dependencies": {"delegate": "session_cohesion"},
            },
        },
    }


async def _record_episode(app: BestMemory, access: AccessContext, space: SpaceRef, idx: int, succeeded: bool):
    msgs = [
        {"role": "user", "content": f"Complete task number {idx}."},
        {"role": "assistant", "content": "", "tool_calls": [
            {"id": f"call-{idx}-1", "type": "function", "function": {"name": "act", "arguments": f'{{"step": "a{idx}"}}'}}
        ]},
        {"role": "tool", "tool_call_id": f"call-{idx}-1", "content": f"observed outcome {idx}"},
    ]
    sources = [
        Source(
            SourceRef(space, "inline", f"ep-{idx}-m-{pos}", "1"),
            {"session": f"ep-{idx}", "ordinal": pos},
            msg["role"],
            None,
            json.dumps(msg),
        )
        for pos, msg in enumerate(msgs)
    ]
    fb = Source(
        SourceRef(space, "inline", f"ep-{idx}-fb", "1"),
        {},
        "environment",
        None,
        json.dumps({"reward": int(succeeded)}),
    )
    await app.engine.observe(access, space, [*sources, fb], wait_for=WaitFor.ACCEPTED)
    execution = app.runtime.unique("execution_memory", ExecutionMemory)
    refs = [s.ref for s in sources]
    await execution.complete(
        app.engine, access, refs,
        ExecutionFeedback(f"exec-{idx}", succeeded, (fb.ref,), float(succeeded)),
    )
    return refs, fb.ref


class WindowedActionSkillsTests(unittest.IsolatedAsyncioTestCase):
    async def test_window_trigger_revision_retirement_and_withdrawal(self) -> None:
        model = FakeConsolidationModel([
            {
                "skills": [
                    {
                        "title": "Check high-probability locations first",
                        "content": "Inspect open surfaces before sequential containers.",
                        "evidence_traces": [1, 2],
                    },
                    {
                        "title": "Avoid repeating failed actions",
                        "content": "Change strategy immediately when an action produces no state change.",
                        "evidence_traces": [3],
                    },
                ]
            },
            {
                "skills": [
                    {
                        "title": "Check high-probability locations first (refined)",
                        "content": "Inspect open surfaces before scanning containers sequentially.",
                        "evidence_traces": [1],
                        "existing_slot": 0,
                    },
                ]
            },
        ])
        space = SpaceRef("t", "s")
        access = AccessContext("t", "u", (space,), (space,))
        async with BestMemory(
            config=_make_config(window_size=3, max_skills=2),
            model=model,
            embedding=FakeEmbedding(),
            strict_layer_contracts=True,
        ) as app:
            contracts = app.layer_contracts()
            self.assertTrue(contracts.ok)

            # Episodes 1 and 2: below window_size=3 -> zero model calls!
            ep1_refs, _ = await _record_episode(app, access, space, 1, True)
            await _record_episode(app, access, space, 2, False)
            self.assertEqual(len(model.calls), 0)

            # Episode 3: reaches window_size=3 -> exactly 1 consolidation call, creates 2 skills!
            await _record_episode(app, access, space, 3, False)
            self.assertEqual(len(model.calls), 1)

            recalled = await app.engine.recall(access, "solve a new task", budget=4000, limit=10)
            skill_items = [item for item in recalled if item.layer == Layer.SKILL]
            self.assertEqual(len(skill_items), 2)
            self.assertEqual(recalled[0].layer, Layer.SKILL)
            self.assertEqual(recalled[1].layer, Layer.SKILL)

            # Permission narrowing: another space or empty allowed_refs must NOT see these skills
            other = SpaceRef("t", "other")
            other_access = AccessContext("t", "u2", (other,), ())
            recalled_other = await app.engine.recall(other_access, "solve a new task", budget=4000, limit=10)
            self.assertEqual(recalled_other, ())
            recalled_narrow = await app.engine.recall(
                access, "solve a new task", budget=4000, limit=10, allowed_refs=frozenset()
            )
            self.assertEqual(recalled_narrow, ())

            # Episodes 4 and 5: below next window -> still only 1 call
            await _record_episode(app, access, space, 4, True)
            await _record_episode(app, access, space, 5, True)
            self.assertEqual(len(model.calls), 1)

            # Episode 6: triggers 2nd consolidation -> updates slot 0 and retires slot 1!
            await _record_episode(app, access, space, 6, False)
            self.assertEqual(len(model.calls), 2)

            recalled2 = await app.engine.recall(access, "solve another task", budget=4000, limit=10)
            skill_items2 = [item for item in recalled2 if item.layer == Layer.SKILL]
            self.assertEqual(len(skill_items2), 1)
            self.assertIn("scanning containers sequentially", skill_items2[0].text)

            # Withdraw episode 1's first source -> refined skill inherited ep1 provenance, so it MUST disappear!
            withdrawn_src = Source(
                SourceRef(space, "inline", ep1_refs[0].source_id, "2"),
                {"session": "ep-1", "ordinal": 0},
                "user",
                None,
                None,
                withdrawn=True,
            )
            await app.engine.observe(access, space, [withdrawn_src], wait_for=WaitFor.ACCEPTED)
            recalled3 = await app.engine.recall(access, "solve another task", budget=4000, limit=10)
            self.assertEqual([item for item in recalled3 if item.layer == Layer.SKILL], [])

    async def test_windowed_skills_example_toml_loads_with_strict_layer_contracts(self) -> None:
        from dataclasses import asdict
        from pathlib import Path
        import tomllib
        from best_memory.config import merge_engine_config
        from best_memory.config.loader import _resolve

        toml_path = Path(__file__).resolve().parents[2] / "examples/configs/advanced_v2_windowed_skills.toml"
        override = tomllib.loads(toml_path.read_text(encoding="utf-8"))
        base, _, _ = _resolve(None, None, None, f"{QWEN_PRESET.name}@{QWEN_PRESET.version}", (), None, (), None)
        merged = merge_engine_config(asdict(base), override)
        async with BestMemory(
            config=merged,
            model=FakeConsolidationModel([]),
            embedding=FakeEmbedding(),
            scorer=FakeScorer(),
            strict_layer_contracts=True,
        ) as app:
            self.assertTrue(app.layer_contracts().ok)

    async def test_skill_gated_background_budget_orders_skills_examples_and_trims_only_when_skills_present(self) -> None:
        model = FakeConsolidationModel([
            {
                "skills": [
                    {
                        "title": "Prioritize reliable locations",
                        "content": "Check directly visible surfaces before scanning enclosed containers.",
                        "evidence_traces": [1, 2, 3],
                    }
                ]
            }
        ])
        cfg = _make_config(window_size=3, max_skills=2)
        cfg["bindings"]["example_delivery"]["options"]["max_background_chars_with_skills"] = 180
        space = SpaceRef("t", "s")
        access = AccessContext("t", "u", (space,), (space,))
        async with BestMemory(
            config=cfg, model=model, embedding=FakeEmbedding(), strict_layer_contracts=True
        ) as app:
            # Record two successful episodes + extra background sources so trailing sources remain after 2 examples.
            await _record_episode(app, access, space, 1, True)
            await _record_episode(app, access, space, 2, True)
            extra = [
                Source(
                    SourceRef(space, "inline", f"bg-{i}", "1"),
                    {"session": f"bg-{i}", "ordinal": 0},
                    "user",
                    None,
                    f"Complete task number 1 background note {i}: " + ("detailed context " * 12),
                )
                for i in range(3)
            ]
            await app.engine.observe(access, space, extra, wait_for=WaitFor.ACCEPTED)
            before = await app.engine.recall(access, "Complete task number 1", budget=8000, limit=20)
            before_src_chars = sum(len(item.text) for item in before if isinstance(item.ref, SourceRef))
            self.assertGreater(before_src_chars, 180)

            # After episode 3: skill consolidated -> skills first, examples second, trailing sources <= 180 chars.
            await _record_episode(app, access, space, 3, False)
            after = await app.engine.recall(access, "Complete task number 1", budget=8000, limit=20)
            layers = [item.layer for item in after]
            self.assertEqual(layers[0], Layer.SKILL)
            self.assertIn("example", layers)
            self.assertLess(layers.index(Layer.SKILL), layers.index("example"))
            if "source" in layers:
                self.assertLess(layers.index("example"), layers.index("source"))
            after_src_chars = sum(len(item.text) for item in after if isinstance(item.ref, SourceRef))
            self.assertLessEqual(after_src_chars, 180)

    async def test_qwen38_27b_2_0_1_preset_matches_advanced_unified_v2_toml_and_strict_contracts(self) -> None:
        from dataclasses import asdict
        from pathlib import Path
        import tomllib
        from best_memory import advanced_config
        from best_memory.config import merge_engine_config
        from best_memory.plugins.retrieval.ranking import CrossEncoderRanker

        scorer = FakeScorer()
        reranker = CrossEncoderRanker(scorer, max_candidates=160)
        toml_path = Path(__file__).resolve().parents[2] / "examples/advanced_unified_v2.toml"
        base = advanced_config(host_ranker=True, execution_examples=3)
        merged = merge_engine_config(asdict(base), tomllib.loads(toml_path.read_text(encoding="utf-8")))

        async with BestMemory(
            preset="qwen38-27b@2.0.1",
            embedding=FakeEmbedding(),
            model=FakeConsolidationModel([]),
            reranker=reranker,
            environ={},
            strict_layer_contracts=True,
        ) as app_preset, BestMemory(
            config=merged,
            embedding=FakeEmbedding(),
            model=FakeConsolidationModel([]),
            reranker=reranker,
            scorer=scorer,
            environ={},
            strict_layer_contracts=True,
        ) as app_toml:
            self.assertTrue(app_preset.layer_contracts().ok)
            self.assertEqual(app_preset.config.processors, app_toml.config.processors)
            b_preset = {b.name: (b.plugin_id, b.options, b.dependencies) for b in app_preset.config.bindings}
            b_toml = {b.name: (b.plugin_id, b.options, b.dependencies) for b in app_toml.config.bindings}
            self.assertEqual(b_preset, b_toml)

    async def test_rank_by_score_and_allow_direct_insert_selects_highest_fused_example(self) -> None:
        from best_memory import Evidence, MemoryRef
        from best_memory.plugins.experience.composition import ActionExampleComposer
        from best_memory.plugins.retrieval.composition import BudgetComposer
        from best_memory.recall_session import RecallRequest

        space = SpaceRef("t", "s")
        access = AccessContext("t", "u", (space,), (space,))
        s1 = SourceRef(space, "inline", "s1", "1")
        s2 = SourceRef(space, "inline", "s2", "1")
        e_low = Evidence(
            ref=MemoryRef(space, "ex-low", 1), layer="example", title="ex-low",
            text="low-score-example-first-in-rerank",
            subject="u", speaker="u", occurred_at=None, score=0.02, sources=(s1,),
        )
        e_high = Evidence(
            ref=MemoryRef(space, "ex-high", 1), layer="example", title="ex-high",
            text="high-score-example-not-in-selected-sources",
            subject="u", speaker="u", occurred_at=None, score=0.05, sources=(s2,),
        )
        src1 = Evidence(
            ref=s1, layer="source", title="src1", text="source-1-body",
            subject="u", speaker="u", occurred_at=None, score=0.03, sources=(s1,),
        )

        composer = ActionExampleComposer(
            BudgetComposer(),
            replace_sources=True,
            max_examples=1,
            rank_by_score=True,
            allow_direct_insert=True,
        )
        # Delegate only selects src1 (via layer_limits or budget), ranked puts e_low before e_high.
        from best_memory.plugins.retrieval.composition import CompositionConfig
        composer_inner = ActionExampleComposer(
            BudgetComposer(CompositionConfig(layer_limits={"example": 0})),
            replace_sources=True,
            max_examples=1,
            rank_by_score=True,
            allow_direct_insert=True,
        )
        from datetime import UTC, datetime
        req = RecallRequest(access, "query", 4000, 5, None, datetime.now(UTC), False, ())
        out = await composer_inner.compose(req, [src1, e_low, e_high])
        examples = [item for item in out if item.layer == "example"]
        self.assertEqual([item.ref for item in examples], [e_high.ref])


if __name__ == "__main__":
    unittest.main()
