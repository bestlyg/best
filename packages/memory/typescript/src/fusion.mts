import { type Ref, type TextSpan, refKey, positive } from "./models.mjs";
export interface CandidateSpan extends TextSpan {
  offsetUnit?: "codePoint" | "utf16";
}
export interface Candidate {
  ref: Ref;
  score: number;
  channel: string;
  spans?: readonly CandidateSpan[];
}
export type Channels = readonly (readonly Candidate[])[];
export interface CandidateFusion {
  fuse(channels: Channels): Candidate[];
}
interface Vote {
  ref: Ref;
  score: number;
  best: number;
  hits: { rank: number; spans: readonly CandidateSpan[] }[];
}
function selectSpans(v: Vote, merge: boolean) {
  const hits = v.hits.sort((a, b) => a.rank - b.rank);
  if (!merge) return hits[0]?.spans ?? [];
  const spans = new Map<string, CandidateSpan>();
  for (let i = 0; hits.some((h) => h.spans.length > i); i++) {
    for (const hit of hits) {
      const span = hit.spans[i];
      if (span) spans.set(`${span.offsetUnit ?? "utf16"}:${span.startChar}:${span.endChar}`, span);
    }
  }
  return [...spans.values()];
}
export class ReciprocalRankFusion implements CandidateFusion {
  constructor(
    readonly k = 60,
    readonly mergeChannelSpans = false,
  ) {
    positive(k);
  }
  protected votes(channels: Channels, relative = false) {
    const votes = new Map<string, Vote>();
    for (const channel of channels) {
      const best = new Map<string, number>();
      for (const [i, hit] of channel.entries()) {
        const key = refKey(hit.ref);
        const vote = votes.get(key) ?? {
          ref: hit.ref,
          score: 0,
          best: i + 1,
          hits: [],
        };
        if (relative && !Number.isFinite(hit.score))
          throw Error("Expected finite retrieval scores");
        if (!best.has(key)) {
          vote.best = Math.min(vote.best, i + 1);
          if (!relative) vote.score += 1 / (this.k + i + 1);
        }
        if (hit.spans?.length && (relative || !best.has(key)))
          vote.hits.push({ rank: i, spans: hit.spans });
        best.set(key, Math.max(best.get(key) ?? -Infinity, hit.score));
        votes.set(key, vote);
      }
      if (!relative || !best.size) continue;
      let low = Infinity,
        high = -Infinity;
      for (const n of best.values()) {
        low = Math.min(n, low);
        high = Math.max(n, high);
      }
      if (!Number.isFinite(high - low)) throw Error("Score range overflow");
      for (const [key, score] of best)
        votes.get(key)!.score +=
          high === low ? 1 : (score - low) / (high - low);
    }
    return [...votes.values()];
  }
  fuse(channels: Channels): Candidate[] {
    return this.votes(channels).map((v) => ({
      ref: v.ref,
      score: v.score,
      channel: "rrf",
      spans: selectSpans(v, this.mergeChannelSpans),
    }));
  }
}
export class BestRankFusion extends ReciprocalRankFusion {
  override fuse(channels: Channels) {
    return this.votes(channels)
      .sort((a, b) => a.best - b.best || b.score - a.score)
      .map((v, i) => ({
        ref: v.ref,
        score: 1 / (this.k + i + 1),
        channel: "best_rank",
        spans: selectSpans(v, this.mergeChannelSpans),
      }));
  }
}
export class RelativeScoreFusion extends ReciprocalRankFusion {
  override fuse(channels: Channels) {
    return this.votes(channels, true).map((v) => ({
      ref: v.ref,
      score: v.score,
      channel: "relative",
      spans: selectSpans(v, false),
    }));
  }
}
export class InterleavedRankFusion extends ReciprocalRankFusion {
  fuseRounds(rounds: readonly Channels[]): Candidate[] {
    if (rounds.length === 1) return this.fuse(rounds[0]);
    const ranked = rounds.map((c) =>
      this.fuse(c).sort((a, b) => b.score - a.score),
    );
    const remaining = new Map(this.fuse(ranked).map((c) => [refKey(c.ref), c]));
    const queue = ranked.map((c) => c.values());
    const result: Candidate[] = [];
    while (queue.length) {
      const iter = queue.shift()!;
      for (let current = iter.next(); !current.done; current = iter.next()) {
        const key = refKey(current.value.ref),
          candidate = remaining.get(key);
        if (!candidate) continue;
        remaining.delete(key);
        result.push({
          ...candidate,
          channel: "interleave",
          score: 1 / (this.k + result.length + 1),
        });
        queue.push(iter);
        break;
      }
    }
    return result;
  }
}
