"""验证 cross_encoder.passages 的置信门槛弃权与 candidate_filter 宽证据回退契约。"""

from dataclasses import asdict
from pathlib import Path
import tomllib
import unittest

from best_memory import SourceRef, SpaceRef
from best_memory.models import TextChunk, TextSpan
from best_memory.config import merge_engine_config
from best_memory.plugins.retrieval.passages import (
    CrossEncoderPassageConfig,
    CrossEncoderPassageFilter,
    LongSourcePassageConfig,
    LongSourcePassageFilter,
)
from best_memory.ports import PairScorer, PassageFilter
from best_memory.presets import advanced_config


class _StaticScorer(PairScorer):
    def __init__(self, scores: list[float]) -> None:
        self.scores = scores
        self.calls: list[tuple[str, list[str]]] = []

    async def score(self, query: str, texts: list[str]) -> list[float]:
        self.calls.append((query, list(texts)))
        return list(self.scores[:len(texts)])


class _SliceFilter(PassageFilter):
    def __init__(self, mapping) -> None:
        self.mapping = mapping

    async def select(self, query, passages):
        return self.mapping(passages) if callable(self.mapping) else self.mapping


class FocusedShortlistTests(unittest.IsolatedAsyncioTestCase):
    def test_config_rejects_invalid_thresholds(self):
        for kwargs in (
            {"min_top_score": float("nan")},
            {"min_top_score": True},
            {"min_score_margin": -0.01},
            {"min_score_margin": float("inf")},
            {"min_score_margin": False},
            {"max_cutoff_score": float("nan")},
            {"max_cutoff_score": float("-inf")},
            {"max_cutoff_score": True},
            {"expand_before_chars": -1},
            {"expand_before_chars": True},
            {"expand_after_chars": -5},
            {"expand_after_chars": False},
            {"expand_min_unit_chars": -1},
            {"expand_min_unit_chars": True},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                CrossEncoderPassageConfig(**kwargs)

    async def test_query_coverage_replaces_only_the_tail_with_no_loss_in_coverage(self):
        space = SpaceRef("t", "coverage")
        texts = ["valve log", "pressure readout", "sensor", "sensor pressure long", "sensor pressure"]
        refs = [SourceRef(space, "inline", str(index), "1") for index in range(len(texts))]
        passages = {ref: (TextChunk(0, len(text), text),) for ref, text in zip(refs, texts, strict=True)}
        scorer = _StaticScorer([.95, .85, .75, .65, .55])
        baseline = CrossEncoderPassageFilter(CrossEncoderPassageConfig(max_passages=2), scorer)
        coverage = CrossEncoderPassageFilter(
            CrossEncoderPassageConfig(max_passages=2, improve_query_coverage=True), scorer,
        )
        query = "valve pressure sensor"
        self.assertEqual(list(await baseline.select(query, passages)), refs[:2])
        self.assertEqual(list(await coverage.select(query, passages)), [refs[0], refs[4]])
        self.assertEqual(scorer.calls, [(query, texts), (query, texts)])
        self.assertEqual(list(await coverage.select("valve pressure", passages)), refs[:2])
        winner = CrossEncoderPassageFilter(
            CrossEncoderPassageConfig(max_passages=1, improve_query_coverage=True), scorer,
        )
        self.assertEqual(list(await winner.select(query, passages)), refs[:1])

    async def test_abstains_on_diffuse_scores_and_preserves_original_wide_source(self):
        space = SpaceRef("t", "s")
        ref = SourceRef(space, "inline", "book:0", "1")
        body = " ".join(f"Chapter {i} introduces events across the valley." for i in range(120))
        passages = {ref: (TextChunk(0, len(body), body, source_chars=len(body)),)}
        spans = tuple(TextSpan(i * 40, i * 40 + 35) for i in range(6))
        candidate_filter = _SliceFilter({ref: spans})

        # 1) 分数平坦（margin = 0.015 - 0.004 = 0.011 < 0.12）：弃权，LongSourcePassageFilter 保留整篇宽原文
        diffuse = _StaticScorer([0.015, 0.011, 0.005, 0.003, 0.002, 0.001])
        gate = CrossEncoderPassageFilter(
            CrossEncoderPassageConfig(max_pairs=16, max_passages=2, min_score_margin=0.12),
            diffuse,
            candidate_filter=candidate_filter,
        )
        wrapped = LongSourcePassageFilter(LongSourcePassageConfig(min_chars=500), gate)
        self.assertIsNone(await wrapped.select("summarize the whole book", passages))
        self.assertEqual(len(diffuse.calls), 1)
        self.assertEqual(len(diffuse.calls[0][1]), 6)

        # 2) 分数集中（margin = 0.995 - 0.003 = 0.992 >= 0.12）：输出前 2 条精确片段
        peaked = _StaticScorer([0.002, 0.995, 0.004, 0.850, 0.001, 0.002])
        focused = CrossEncoderPassageFilter(
            CrossEncoderPassageConfig(max_pairs=16, max_passages=2, min_score_margin=0.12),
            peaked,
            candidate_filter=candidate_filter,
        )
        wrapped_focused = LongSourcePassageFilter(LongSourcePassageConfig(min_chars=500), focused)
        result = await wrapped_focused.select("who lives in chapter 1", passages)
        self.assertEqual(result, {ref: (spans[1], spans[3])})

        # 3) min_top_score 门槛独立生效
        low_peak = _StaticScorer([0.08, 0.01, 0.01, 0.01, 0.01, 0.01])
        top_gated = CrossEncoderPassageFilter(
            CrossEncoderPassageConfig(max_pairs=16, max_passages=2, min_top_score=0.20),
            low_peak,
            candidate_filter=candidate_filter,
        )
        self.assertIsNone(await top_gated.select("q", passages))

        # 4) max_cutoff_score 截断溢出保护：高分候选多于 max_passages 时自动弃权保宽，稀疏高分正常收窄
        dense = _StaticScorer([0.99, 0.92, 0.81, 0.05, 0.04, 0.02])
        cutoff_gated = CrossEncoderPassageFilter(
            CrossEncoderPassageConfig(max_pairs=16, max_passages=2, min_score_margin=0.12, max_cutoff_score=0.35),
            dense,
            candidate_filter=candidate_filter,
        )
        self.assertIsNone(await cutoff_gated.select("recommend movies across preferences", passages))
        sparse = _StaticScorer([0.99, 0.25, 0.03, 0.02, 0.01, 0.01])
        cutoff_sparse = CrossEncoderPassageFilter(
            CrossEncoderPassageConfig(max_pairs=16, max_passages=2, min_score_margin=0.12, max_cutoff_score=0.35),
            sparse,
            candidate_filter=candidate_filter,
        )
        self.assertEqual(await cutoff_sparse.select("single fact lookup", passages), {ref: (spans[0], spans[1])})

    async def test_local_window_expansion_clamps_to_approved_chunk_and_merges_overlaps(self):
        space = SpaceRef("t", "s")
        ref = SourceRef(space, "inline", "story:0", "1")
        body = "x" * 1000
        # 仅批准 [100, 300) 与 [600, 900) 两段原文，测试绝不跨出已获准边界
        approved = {ref: (
            TextChunk(100, 300, body[100:300], source_chars=len(body)),
            TextChunk(600, 900, body[600:900], source_chars=len(body)),
        )}
        spans = (
            TextSpan(110, 140),  # 靠近左边界 100
            TextSpan(160, 190),  # 扩展后与第一段重叠合并
            TextSpan(260, 290),
            TextSpan(620, 650),
            TextSpan(850, 880),  # 靠近右边界 900
            TextSpan(700, 730),
        )
        scorer = _StaticScorer([0.95, 0.90, 0.01, 0.01, 0.85, 0.01])
        gate = CrossEncoderPassageFilter(
            CrossEncoderPassageConfig(
                max_pairs=16, max_passages=3, min_score_margin=0.12,
                expand_before_chars=30, expand_after_chars=60,
            ),
            scorer,
            candidate_filter=_SliceFilter({ref: spans}),
        )
        result = await gate.select("what happened next", approved)
        # spans[0] [110,140] -> [100,200]; spans[1] [160,190] -> [130,250] => 合并为 [100,250]
        # spans[4] [850,880] -> [820,900]（严格截在 900）
        self.assertEqual(result, {ref: (TextSpan(100, 250), TextSpan(820, 900))})

        # 当候选片段本身为短原子行（p75 长度 30 < expand_min_unit_chars=140）时，不扩展，避免扫入无关行
        short_guarded = CrossEncoderPassageFilter(
            CrossEncoderPassageConfig(
                max_pairs=16, max_passages=3, min_score_margin=0.12,
                expand_before_chars=30, expand_after_chars=60, expand_min_unit_chars=140,
            ),
            scorer,
            candidate_filter=_SliceFilter({ref: spans}),
        )
        self.assertEqual(
            await short_guarded.select("atomic fact lookup", approved),
            {ref: (spans[0], spans[1], spans[4])},
        )

        # 混合长叙事与短对白（中位 95 < 140，但 p75 达 160 >= 140）时应正常触发局部扩展
        mixed_spans = (
            TextSpan(110, 140), TextSpan(160, 190), TextSpan(600, 760),
            TextSpan(620, 780), TextSpan(710, 890), TextSpan(850, 880),
        )
        mixed_scorer = _StaticScorer([0.95, 0.90, 0.10, 0.20, 0.15, 0.85])
        mixed_gate = CrossEncoderPassageFilter(
            CrossEncoderPassageConfig(
                max_pairs=16, max_passages=3, min_score_margin=0.12,
                expand_before_chars=30, expand_after_chars=60, expand_min_unit_chars=140,
            ),
            mixed_scorer,
            candidate_filter=_SliceFilter({ref: mixed_spans}),
        )
        self.assertEqual(
            await mixed_gate.select("dialogue rich narrative", approved),
            {ref: (TextSpan(100, 250), TextSpan(820, 900))},
        )

    async def test_long_source_min_sources_skips_scorer_for_isolated_long_turns(self):
        space = SpaceRef("t", "s")
        r1 = SourceRef(space, "inline", "turn:1", "1")
        r2 = SourceRef(space, "inline", "turn:2", "1")
        body = "x" * 600
        passages = {
            r1: (TextChunk(0, len(body), body, source_chars=len(body)),),
            r2: (TextChunk(0, len(body), body, source_chars=len(body)),),
        }
        scorer = _StaticScorer([0.99, 0.01, 0.01, 0.01])
        gate = CrossEncoderPassageFilter(
            CrossEncoderPassageConfig(max_pairs=8, max_passages=1, min_score_margin=0.12),
            scorer,
            candidate_filter=_SliceFilter({r1: (TextSpan(0, 100), TextSpan(100, 200))}),
        )
        wrapped = LongSourcePassageFilter(LongSourcePassageConfig(min_chars=500, min_sources=4), gate)
        self.assertIsNone(await wrapped.select("q", passages))
        self.assertEqual(scorer.calls, [])
        with self.assertRaises(ValueError):
            LongSourcePassageConfig(min_chars=500, min_sources=0)
        with self.assertRaises(ValueError):
            LongSourcePassageConfig(min_chars=500, min_sources=5, max_sources=4)

    async def test_rejects_unoffered_refs_and_out_of_bounds_spans_from_candidate_filter(self):
        space = SpaceRef("t", "s")
        offered = SourceRef(space, "inline", "doc:0", "1")
        foreign = SourceRef(space, "inline", "doc:other", "1")
        passages = {offered: (TextChunk(10, 40, "x" * 30, source_chars=100),)}
        scorer = _StaticScorer([0.9, 0.1, 0.1])

        bad_ref = CrossEncoderPassageFilter(
            CrossEncoderPassageConfig(max_pairs=8, max_passages=1),
            scorer,
            candidate_filter=_SliceFilter({foreign: (TextSpan(0, 5),)}),
        )
        with self.assertRaisesRegex(ValueError, "unoffered"):
            await bad_ref.select("q", passages)

        bad_span = CrossEncoderPassageFilter(
            CrossEncoderPassageConfig(max_pairs=8, max_passages=1),
            scorer,
            candidate_filter=_SliceFilter({offered: (TextSpan(0, 20),)}),
        )
        with self.assertRaisesRegex(ValueError, "out-of-bounds"):
            await bad_span.select("q", passages)
        self.assertEqual(scorer.calls, [])

    def test_unified_candidate_toml_merges_into_advanced_config(self):
        toml_path = Path(__file__).resolve().parents[2] / "examples/configs/advanced_unified_candidate.toml"
        merged = merge_engine_config(asdict(advanced_config(host_ranker=True)), tomllib.loads(toml_path.read_text()))
        bindings = {row["name"]: row for row in merged["bindings"]}
        self.assertEqual(bindings["long_focused_shortlist"]["plugin_id"], "long_source.passages")
        self.assertEqual(bindings["focused_passage_shortlist"]["plugin_id"], "cross_encoder.passages")
        self.assertEqual(bindings["focused_passage_shortlist"]["dependencies"]["candidate_filter"],
                         "ranked_passage_links")
        self.assertEqual(bindings["ordered_excerpts"]["plugin_id"], "session.compose")
        self.assertEqual(bindings["projected_session_cohesion"]["plugin_id"], "source_projection.compose")
        self.assertEqual(bindings["session_cohesion"]["plugin_id"], "session_cohesion.compose")
        # 保持宿主重排器不变，确保对话与交互任务排序质量不退化
        self.assertEqual(bindings["ranker"]["plugin_id"], "host.ranker")


if __name__ == "__main__":
    unittest.main()
