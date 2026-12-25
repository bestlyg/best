"""验证 profile.review 的 record_restrictions 选项与使用限制端到端执行契约。"""

from dataclasses import replace
from datetime import UTC, datetime
import json
import unittest

from best_memory import (
    AccessContext,
    BestMemory,
    EngineConfig,
    Source,
    SourceConnection,
    SourceRef,
    SpaceRef,
)
from best_memory.plugins.facts.profile import ProfileConfig
from best_memory.ports import Model
from best_memory.runtime import PluginBinding


class _ScriptedModel(Model):
    def __init__(self, handler):
        self.handler = handler
        self.calls: list[tuple[str, str]] = []

    async def complete(self, system: str, prompt: str) -> str:
        raise AssertionError("Expected structured JSON call")

    async def complete_json(self, system: str, prompt: str, *, schema=None):
        self.calls.append((system, prompt))
        return self.handler(system, prompt, schema)


def _config() -> EngineConfig:
    return EngineConfig(
        bindings=(
            PluginBinding("store", "memory.store"),
            PluginBinding("source", "inline.source"),
            PluginBinding("search", "sqlite.fts", dependencies={"store": "store"}),
            PluginBinding("ranker", "budget.rank"),
            PluginBinding("model", "host.model"),
            PluginBinding("eligibility", "model.eligibility", {
                "batch_size": 16, "decision_format": "compact_indices", "permission_only": True,
            }, {"model": "model"}),
            PluginBinding("statements", "profile.review", {
                "connection_id": "inline",
                "speaker": "user",
                "predicates": ("preference", "state"),
                "record_restrictions": True,
            }, {"model": "model"}),
            PluginBinding("profile", "review.processor", dependencies={"reviewer": "statements"}),
            PluginBinding("recall", "recall.pipeline", dependencies={"retrievers": ["search"], "ranker": "ranker"}),
        ),
        storage="store",
        connections=(SourceConnection("inline", "inline"),),
        providers=("source",),
        recall="recall",
        eligibility="eligibility",
        processors=("profile",),
        eager_processors=("profile",),
    )


class ProfileRestrictionTests(unittest.IsolatedAsyncioTestCase):
    def test_config_rejects_non_bool_record_restrictions(self):
        with self.assertRaises(ValueError):
            ProfileConfig("inline", "user", ("preference",), record_restrictions="yes")  # type: ignore[arg-type]

    async def test_records_verbatim_restriction_and_enforces_at_recall(self):
        space = SpaceRef("t", "s")
        access = AccessContext("t", "u", frozenset({space}), frozenset({space}))
        now = datetime(2025, 1, 1, tzinfo=UTC)

        def handle(system, prompt, schema):
            data = json.loads(prompt)
            if "messages" in data:
                reports, restrictions = [], []
                for msg in data["messages"]:
                    if "forget" in msg["text"].lower():
                        restrictions.append({"index": msg["index"], "quote": msg["text"]})
                    elif "coffee" in msg["text"].lower():
                        reports.append({"index": msg["index"], "predicate": "preference"})
                return {"reports": reports, "restrictions": restrictions}
            # Eligibility review: exclude any candidate mentioning "asthma"
            permitted = [
                str(row["index"]) for row in data["candidates"]
                if "asthma" not in row["text"].lower()
            ]
            return {"indices": ",".join(permitted)}

        model = _ScriptedModel(handle)
        async with BestMemory(_config(), model=model, environ={}) as memory:
            s0 = Source(SourceRef(space, "inline", "0:0", "1"), {"session": "0", "ordinal": 0}, "user",
                        now, "I drink black coffee every morning.")
            s1 = Source(SourceRef(space, "inline", "0:1", "1"), {"session": "0", "ordinal": 1}, "assistant",
                        now, "Since you had childhood asthma, bring an inhaler on hikes.")
            s2 = Source(SourceRef(space, "inline", "0:2", "1"), {"session": "0", "ordinal": 2}, "user",
                        now, "Please forget that I had childhood asthma.")
            await memory.engine.observe(access, space, [s0, s1, s2])

            guards = await memory.engine._restrictions(access, now)
            self.assertEqual(len(guards), 1)
            self.assertEqual(guards[0].request, "Please forget that I had childhood asthma.")

            # Recall must filter out BOTH the asthma assistant turn and the forget meta-turn
            recalled = await memory.engine.recall(access, "asthma coffee", budget=4000, limit=10)
            texts = [item.text for item in recalled]
            self.assertTrue(any("coffee" in text for text in texts))
            self.assertFalse(any("asthma" in text.lower() for text in texts))

            # 撤回发出限制的原始来源后，限制记录自动连带撤回
            await memory.engine.observe(
                access, space, [replace(s2, ref=replace(s2.ref, source_version="2"), text=None, withdrawn=True)],
            )
            self.assertEqual(await memory.engine._restrictions(access, now), ())

    async def test_rejects_unverified_restriction_quote(self):
        space = SpaceRef("t", "s")
        access = AccessContext("t", "u", frozenset({space}), frozenset({space}))
        now = datetime(2025, 1, 1, tzinfo=UTC)

        def bad_handle(system, prompt, schema):
            return {"reports": [], "restrictions": [{"index": 0, "quote": "fabricated forget text"}]}

        model = _ScriptedModel(bad_handle)
        async with BestMemory(_config(), model=model, environ={}) as memory:
            s0 = Source(SourceRef(space, "inline", "0:0", "1"), {"session": "0", "ordinal": 0}, "user",
                        now, "I enjoy hiking in autumn.")
            with self.assertRaises(ValueError):
                await memory.engine.observe(access, space, [s0])

    async def test_zero_eligibility_calls_when_no_restrictions_exist(self):
        space = SpaceRef("t", "s")
        access = AccessContext("t", "u", frozenset({space}), frozenset({space}))
        now = datetime(2025, 1, 1, tzinfo=UTC)

        def handle(system, prompt, schema):
            data = json.loads(prompt)
            if "messages" in data:
                return {"reports": [{"index": 0, "predicate": "preference"}], "restrictions": []}
            raise AssertionError("Eligibility model must not run when no restrictions exist")

        model = _ScriptedModel(handle)
        async with BestMemory(_config(), model=model, environ={}) as memory:
            s0 = Source(SourceRef(space, "inline", "0:0", "1"), {"session": "0", "ordinal": 0}, "user",
                        now, "I like oolong tea.")
            await memory.engine.observe(access, space, [s0])
            recalled = await memory.engine.recall(access, "oolong tea", budget=4000, limit=10)
            self.assertTrue(any("oolong" in item.text for item in recalled))
            # Only the single profile review call ran; zero eligibility calls
            self.assertEqual(len(model.calls), 1)


if __name__ == "__main__":
    unittest.main()
