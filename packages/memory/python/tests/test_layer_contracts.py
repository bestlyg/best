"""验证声明式记忆层契约（consumes_layers / produces_layers）静态校验与拓扑排序。"""

from __future__ import annotations

import unittest

from best_memory import BestMemory
from best_memory.ports import EmbeddingModel, Model, Ranker


class _DummyEmbedding(EmbeddingModel):
    async def embed(self, texts):
        return [(1.0, 0.0) for _ in texts]


class _DummyModel(Model):
    async def complete(self, system, prompt):
        return "{}"


class _DummyRanker(Ranker):
    async def rank(self, query, candidates, budget):
        return candidates


class LayerContractTests(unittest.IsolatedAsyncioTestCase):
    async def test_knowledge_curator_without_episode_producer_reports_and_blocks_strict(self) -> None:
        config = {
            "bindings": {
                "model": {"plugin_id": "host.model"},
                "curator": {
                    "plugin_id": "evidence.curate",
                    "dependencies": {"store": "store", "model": "model"},
                },
                "knowledge": {
                    "plugin_id": "curate.processor",
                    "dependencies": {"curator": "curator"},
                },
            },
            "processors": ["knowledge"],
            "eager_processors": ["knowledge"],
        }
        # 默认模式：不崩溃但准确报告缺失 episode 上游
        async with BestMemory(config, model=_DummyModel(), environ={}) as app:
            report = app.layer_contracts()
            self.assertFalse(report.ok)
            self.assertEqual(len(report.missing_upstream), 1)
            self.assertEqual(report.missing_upstream[0].processor, "knowledge")
            self.assertEqual(report.missing_upstream[0].missing_layers, ("episode",))
            self.assertEqual(report.eager_order_issues, ())

        # 严格模式：启动即拦截，防止静默空转
        with self.assertRaisesRegex(ValueError, r"episode"):
            async with BestMemory(
                config,
                model=_DummyModel(),
                environ={},
                strict_layer_contracts=True,
            ):
                pass

        # 显式声明宿主手动发布 episode：严格校验立即通过
        async with BestMemory(
            config,
            model=_DummyModel(),
            environ={},
            external_layers=("episode",),
            strict_layer_contracts=True,
        ) as app:
            report = app.layer_contracts()
            self.assertTrue(report.ok)
            self.assertIn("episode", report.produced_layers)

    async def test_any_episode_producer_satisfies_knowledge_and_checks_eager_order(self) -> None:
        # 无论上游用 window.processor 还是 episode.review，都能满足 episode 契约
        reversed_config = {
            "bindings": {
                "model": {"plugin_id": "host.model"},
                "episodes": {
                    "plugin_id": "window.processor",
                    "options": {"size": 2},
                },
                "curator": {
                    "plugin_id": "evidence.curate",
                    "dependencies": {"store": "store", "model": "model"},
                },
                "knowledge": {
                    "plugin_id": "curate.processor",
                    "dependencies": {"curator": "curator"},
                },
            },
            "processors": ["knowledge", "episodes"],
            "eager_processors": ["knowledge", "episodes"],
        }
        # eager 顺序把下游排在前面：检出顺序错误并给出正确拓扑顺序
        async with BestMemory(reversed_config, model=_DummyModel(), environ={}) as app:
            report = app.layer_contracts()
            self.assertFalse(report.ok)
            self.assertEqual(report.missing_upstream, ())
            self.assertEqual(len(report.eager_order_issues), 1)
            issue = report.eager_order_issues[0]
            self.assertEqual((issue.consumer, issue.producer, issue.layer), ("knowledge", "episodes", "episode"))
            self.assertEqual(report.topological_order, ("episodes", "knowledge"))

        with self.assertRaisesRegex(ValueError, r"before producer 'episodes'"):
            async with BestMemory(
                reversed_config,
                model=_DummyModel(),
                environ={},
                strict_layer_contracts=True,
            ):
                pass

        # 修正 eager 顺序后严格校验通过
        fixed_config = {**reversed_config, "eager_processors": ["episodes", "knowledge"]}
        async with BestMemory(
            fixed_config,
            model=_DummyModel(),
            environ={},
            strict_layer_contracts=True,
        ) as app:
            report = app.layer_contracts()
            self.assertTrue(report.ok)
            self.assertEqual(report.topological_order, ("episodes", "knowledge"))

    async def test_all_builtin_presets_satisfy_strict_layer_contracts_and_preserve_sha(self) -> None:
        cases = [
            ("default", {}),
            ("recommended", {"embedding": _DummyEmbedding()}),
            ("advanced", {}),
            ("advanced", {"embedding": _DummyEmbedding(), "model": _DummyModel(), "reranker": _DummyRanker()}),
            ("qwen38-27b", {"embedding": _DummyEmbedding(), "model": _DummyModel(), "reranker": _DummyRanker()}),
        ]
        for preset, kwargs in cases:
            with self.subTest(preset=preset, online="model" in kwargs):
                async with BestMemory(
                    preset=preset,
                    environ={},
                    strict_layer_contracts=True,
                    **kwargs,
                ) as app:
                    report = app.layer_contracts()
                    self.assertTrue(report.ok, report.summary())
                    if preset == "qwen38-27b":
                        self.assertEqual(
                            app.describe()["config_sha256"],
                            "aa0b9ad3e57e1a92b05f8de993d6dcef1919c9952623d3d669500681463e056d",
                        )
                        self.assertIn("fact", report.produced_layers)
                        self.assertIn("profile_evolution", report.produced_layers)
                        self.assertIn("action_trace", report.produced_layers)
                        self.assertIn("feedback", report.produced_layers)
                        self.assertIn("skill", report.produced_layers)
                        self.assertIn("caution", report.produced_layers)
                        # profile 产出 fact，evolution 消费 fact，拓扑顺序确保 profile 在 evolution 之前
                        self.assertLess(
                            report.topological_order.index("profile"),
                            report.topological_order.index("evolution"),
                        )


if __name__ == "__main__":
    unittest.main()
