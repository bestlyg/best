"""Compare candidate scores, stable order, passage coordinates and exact model input."""

import json
import random
import subprocess
from pathlib import Path

import pytest
from best_memory import Candidate, Evidence, SourceRef, SpaceRef, TextSpan
from best_memory.plugins.retrieval.chunking import (
    ContextualChunker,
    MeasuredChunker,
    PassageMeter,
    SlidingTextChunker,
    WholeTextChunker,
)
from best_memory.plugins.retrieval.fusion import (
    BestRankFusion,
    InterleavedRankFusion,
    ReciprocalRankFusion,
)
from best_memory.plugins.retrieval.scoring import RelativeScoreFusion


class Meter(PassageMeter):
    def fits(self, text):
        return len(text) <= 3


@pytest.mark.asyncio
async def test_cross_language_retrieval_strategies():
    rnd = random.Random(123)
    batches = [
        [
            [
                [rnd.choice("abcde"), rnd.randrange(-4, 5), i]
                for i in range(rnd.randrange(0, 10))
            ]
            for _ in range(rnd.randrange(1, 5))
        ]
        for _ in range(32)
    ]
    texts = ["", "🧭", "a\n中文🚀b:中 English", "123456", "1234567890", "a" * 41]
    run = subprocess.run(
        ["node", str(Path(__file__).with_name("retrieval.mjs"))],
        input=json.dumps({"batches": batches, "texts": texts}),
        capture_output=True,
        text=True,
        timeout=20,
        check=True,
    )
    actual = json.loads(run.stdout)
    space = SpaceRef("t", "s")

    def ref(id):
        return SourceRef(space, "inline", id, "1")

    def normalized(items):
        return [
            [
                hit.ref.source_id,
                hit.score,
                hit.channel,
                [[s.start_char, s.end_char] for s in hit.spans],
            ]
            for hit in items
        ]

    strategies = [
        ReciprocalRankFusion(merge_channel_spans=True),
        BestRankFusion(merge_channel_spans=True),
        RelativeScoreFusion(),
    ]
    rounds = []
    for i, batch in enumerate(batches):
        channels = [
            [
                Candidate(ref(id), score, "test", (TextSpan(offset, offset + 1),))
                for id, score, offset in channel
            ]
            for channel in batch
        ]
        rounds.append(("test", channels))
        for j, strategy in enumerate(strategies):
            assert (
                normalized(await strategy.fuse("test", channels))
                == actual["scores"][i][j]
            )
    interleave = InterleavedRankFusion(merge_channel_spans=True)
    assert normalized(await interleave.fuse_rounds(rounds)) == actual["interleaved"]
    slide = SlidingTextChunker(max_chars=6, overlap=2)
    chunkers = [
        WholeTextChunker(),
        slide,
        ContextualChunker(slide),
        MeasuredChunker(WholeTextChunker(), Meter()),
    ]
    for i, text in enumerate(texts):
        e = Evidence(ref("m"), text, "Source", "u", "u", None, 1.0)
        for j, chunker in enumerate(chunkers):
            chunks = await chunker.chunks(e)
            assert [
                [p.start_char, p.end_char, p.text, p.embedding_text] for p in chunks
            ] == actual["pieces"][i][j]
