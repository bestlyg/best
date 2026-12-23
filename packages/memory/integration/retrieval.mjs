import {
  BestRankFusion,
  ContextualChunker,
  embeddingText,
  InterleavedRankFusion,
  MeasuredChunker,
  ReciprocalRankFusion,
  RelativeScoreFusion,
  SlidingTextChunker,
  SourceRef,
  SpaceRef,
  WholeTextChunker,
} from "best-memory";
import { readFileSync } from "node:fs";
const { batches, texts } = JSON.parse(readFileSync(0, "utf8"));
const space = new SpaceRef("t", "s");
const candidates = (batch) =>
  batch.map((channel) =>
    channel.map(([id, score, offset]) => ({
      ref: new SourceRef(space, "inline", id, "1"),
      score,
      channel: "test",
      spans: [{ startChar: offset, endChar: offset + 1 }],
    })),
  );
const channels = batches.map(candidates);
const result = (items) =>
  items.map((v) => [
    v.ref.sourceId,
    v.score,
    v.channel,
    v.spans.map((p) => [p.startChar, p.endChar]),
  ]);
const strategies = [
  new ReciprocalRankFusion(60, true),
  new BestRankFusion(60, true),
  new RelativeScoreFusion(),
];
const scores = channels.map((c) => strategies.map((f) => result(f.fuse(c))));
const interleaved = result(
  new InterleavedRankFusion(60, true).fuseRounds(channels),
);
const chunkers = [
  new WholeTextChunker(),
  new SlidingTextChunker(6, 2),
  new ContextualChunker(new SlidingTextChunker(6, 2)),
  new MeasuredChunker(
    new WholeTextChunker(),
    (text) => Array.from(text).length <= 3,
  ),
];
const pieces = texts.map((text) =>
  chunkers.map((f) =>
    f
      .chunks({ text, speaker: "u", subject: "u", title: "Source" })
      .map((p) => [p.startChar, p.endChar, p.text, embeddingText(p)]),
  ),
);
console.log(JSON.stringify({ scores, interleaved, pieces }));
