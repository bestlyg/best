import type { Candidate, CandidateFusion } from "../fusion.mjs";
import { ReciprocalRankFusion } from "../fusion.mjs";
import { SlidingTextChunker } from "../chunking.mjs";
import {
  type ClaimQuery,
  type Evidence,
  type Expansion,
  type MemoryRecord,
  type ReadScope,
  type Ref,
  type Source,
  type SourcePositionRange,
  type SourceRef,
  type TextSpan,
  type UseRestriction,
  isSource,
  positive,
  refKey,
  spaceKey,
  unique,
} from "../models.mjs";
import {
  type ClaimQueryPlanner,
  type EligibilityPolicy,
  type EmbeddingModel,
  type EvidenceExpander,
  type ExcerptLocator,
  type LexicalLocator,
  type MemoryFileStore,
  type Model,
  type PairScorer,
  type PassageFeatures,
  type PassageMeter,
  type Ranker,
  type RecallPlanner,
  type Retriever,
  type SpanContext,
  type SpanSelector,
  type VectorIndex,
  callModelJson,
} from "../ports.mjs";
import type { SQLiteSemanticStore } from "../storage.mjs";
import {
  codePointBoundaries,
  cosine,
  inverseFrequencyQueryScores,
  mergeTextSpans,
  scoringText,
  sourcePassageSpans,
  termPositions,
  terms,
  uncoveredTextCitations,
  utf16Span,
} from "../text.mjs";
import { sessionLocator, sourcePosition } from "./common.mjs";

const NL = String.fromCharCode(10);

/* -------------------------------------------------------------------------- */
/*                                 Locators                                   */
/* -------------------------------------------------------------------------- */

function rollingTermScore(
  text: string,
  weights: ReadonlyMap<string, number>,
  hits: readonly [string, number, number][],
): ((start: number, end: number) => number) | undefined {
  let totalWeight = 0;
  for (const weight of weights.values()) {
    if (!Number.isSafeInteger(weight) || weight < 0) return undefined;
    totalWeight += weight;
    if (!Number.isSafeInteger(totalWeight)) return undefined;
  }
  // Word boundaries agree with the whole-source token scan when case folding
  // only changes ASCII letters. Keep slice-based matching for other folds.
  if (text.replace(/[A-Z]/g, (letter) => letter.toLowerCase()) !== text.toLowerCase())
    return undefined;

  let first = 0;
  let next = 0;
  let score = 0;
  const counts = new Map<string, number>();
  return (start, end) => {
    while (next < hits.length && hits[next][2] <= end) {
      const [term] = hits[next++];
      const count = counts.get(term) ?? 0;
      if (count === 0) score += weights.get(term)!;
      counts.set(term, count + 1);
    }
    while (first < next && hits[first][1] < start) {
      const [term] = hits[first++];
      const count = counts.get(term)! - 1;
      if (count === 0) {
        counts.delete(term);
        score -= weights.get(term)!;
      } else {
        counts.set(term, count);
      }
    }
    return score;
  };
}

export class TermWindowLocator implements LexicalLocator {
  locate(
    text: string,
    weights: ReadonlyMap<string, number>,
    { width, overlap, limit }: { width: number; overlap: number; limit: number },
  ): TextSpan[] {
    if (!text || !weights.size || width < 1 || limit < 1) return [];
    const vocab = new Set(weights.keys());
    const hits: [string, number, number][] = [...termPositions(text, vocab)];
    if (!hits.length) return [];
    const candidates: { score: number; span: TextSpan }[] = [];
    const step = Math.max(1, width - Math.min(overlap, width - 1));
    const scoreWindow = Number.isSafeInteger(width) ? rollingTermScore(text, weights, hits) : undefined;
    let previousStart = -1;
    for (const [, start] of hits) {
      const winStart = Math.max(
        0,
        Math.min(text.length - width, start - Math.floor(width / 3)),
      );
      if (winStart === previousStart && step >= 1) continue;
      previousStart = winStart;
      const winEnd = Math.min(text.length, winStart + width);
      let score: number;
      if (scoreWindow) {
        score = scoreWindow(winStart, winEnd);
      } else {
        score = 0;
        for (const term of new Set(terms(text, { startChar: winStart, endChar: winEnd }))) {
          score += weights.get(term) ?? 0;
        }
      }
      if (score > 0) {
        candidates.push({ score, span: { startChar: winStart, endChar: winEnd } });
      }
    }
    candidates.sort((a, b) => b.score - a.score || a.span.startChar - b.span.startChar);
    const chosen: TextSpan[] = [];
    for (const c of candidates) {
      if (chosen.length >= limit) break;
      if (
        chosen.some(
          (s) => Math.abs(s.startChar - c.span.startChar) < Math.max(1, step / 2),
        )
      )
        continue;
      chosen.push(c.span);
    }
    return chosen;
  }
}

export class WordWindowLocator extends TermWindowLocator {
  override locate(
    text: string,
    weights: ReadonlyMap<string, number>,
    opts: { width: number; overlap: number; limit: number },
  ): TextSpan[] {
    return super.locate(text, weights, opts).map((span) => {
      let s = span.startChar;
      let e = span.endChar;
      if (s > 0 && /[a-z0-9]/i.test(text[s - 1]) && /[a-z0-9]/i.test(text[s])) {
        const nextSpace = text.indexOf(" ", s);
        if (nextSpace > s && nextSpace < e) s = nextSpace + 1;
      }
      if (e < text.length && /[a-z0-9]/i.test(text[e - 1]) && /[a-z0-9]/i.test(text[e])) {
        const prevSpace = text.lastIndexOf(" ", e - 1);
        if (prevSpace > s) e = prevSpace;
      }
      return e > s ? { startChar: s, endChar: e } : span;
    });
  }
}

export class SentenceWindowLocator implements LexicalLocator {
  locate(
    text: string,
    weights: ReadonlyMap<string, number>,
    { width, limit }: { width: number; overlap: number; limit: number },
  ): TextSpan[] {
    if (!text || !weights.size || width < 1 || limit < 1) return [];
    const sentences = [...sourcePassageSpans(text)];
    if (!sentences.length) return [];
    const scored = sentences
      .map((span, idx) => {
        const present = new Set(terms(text, span));
        let score = 0;
        for (const t of present) score += weights.get(t) ?? 0;
        return { idx, span, score };
      })
      .filter((s) => s.score > 0)
      .sort((a, b) => b.score - a.score || a.idx - b.idx);
    const out: TextSpan[] = [];
    for (const anchor of scored) {
      if (out.length >= limit) break;
      let start = anchor.span.startChar;
      let end = Math.min(text.length, Math.max(anchor.span.endChar, start + Math.min(width, anchor.span.endChar - start)));
      for (let i = anchor.idx + 1; i < sentences.length; i++) {
        if (sentences[i].endChar - start <= width) end = sentences[i].endChar;
        else break;
      }
      if (end - start > width) end = start + width;
      if (out.some((s) => !(end <= s.startChar || start >= s.endChar))) continue;
      out.push({ startChar: start, endChar: end });
    }
    return out;
  }
}

/* -------------------------------------------------------------------------- */
/*                                 Features                                   */
/* -------------------------------------------------------------------------- */

export class TermFeatures implements PassageFeatures {
  extract(text: string): Set<string> {
    return new Set(terms(text));
  }
}

export class BigramFeatures implements PassageFeatures {
  extract(text: string): Set<string> {
    const result = new Set<string>();
    let previous: [string, number] | undefined;
    for (const [token, start, end] of termPositions(text)) {
      result.add(token);
      if (previous !== undefined) {
        const gap = text.slice(previous[1], start);
        if (!gap.replace(/[ 	]/g, "")) {
          result.add(previous[0] + " " + token);
        }
      }
      previous = [token, end];
    }
    return result;
  }
}

/* -------------------------------------------------------------------------- */
/*                            Excerpts & Planners                             */
/* -------------------------------------------------------------------------- */

export class MatchExcerpt implements ExcerptLocator {
  start(
    text: string,
    query: string,
    budget: number,
    spans?: readonly TextSpan[],
  ): number {
    if (spans?.length) {
      const first = spans[0].startChar;
      return Math.max(0, Math.min(Math.max(0, text.length - budget), first));
    }
    const lower = text.toLowerCase();
    const offsets = terms(query)
      .map((t) => lower.indexOf(t))
      .filter((i) => i >= 0);
    if (!offsets.length) return 0;
    const hit = Math.min(...offsets);
    return Math.max(
      0,
      Math.min(Math.max(0, text.length - budget), hit - Math.floor(budget / 3)),
    );
  }
}

export class QueryExcerpt implements ExcerptLocator {
  start(text: string, query: string, budget: number): number {
    const qTerms = new Set(terms(query));
    if (!qTerms.size || text.length <= budget) return 0;
    const weights = new Map([...qTerms].map((t) => [t, 1]));
    const spans = new TermWindowLocator().locate(text, weights, {
      width: budget,
      overlap: 0,
      limit: 1,
    });
    return spans[0]?.startChar ?? 0;
  }
}

export class ProximityPlanner implements RecallPlanner {
  constructor(readonly maxRounds = 2) {
    positive(maxRounds);
  }

  async nextQuery(
    query: string,
    history: readonly string[],
    evidence: readonly Evidence[],
  ): Promise<string | null> {
    if (history.length >= this.maxRounds || !evidence.length) return null;
    const qTerms = new Set(terms(query));
    const seen = new Set(history.flatMap((h) => terms(h)));
    const freq = new Map<string, number>();
    for (const item of evidence.slice(0, 6)) {
      for (const tok of new Set(terms(item.text))) {
        if (tok.length >= 3 && !qTerms.has(tok) && !seen.has(tok)) {
          freq.set(tok, (freq.get(tok) ?? 0) + 1);
        }
      }
    }
    const top = [...freq.entries()]
      .sort((a, b) => b[1] - a[1])
      .slice(0, 4)
      .map(([w]) => w);
    if (!top.length) return null;
    return `${query} ${top.join(" ")}`;
  }
}

export class ModelPlanner implements RecallPlanner {
  constructor(
    readonly model: Model,
    readonly maxRounds = 2,
    readonly maxEvidenceChars = 4000,
    readonly excerpt: ExcerptLocator = new QueryExcerpt(),
  ) {
    positive(maxRounds);
    positive(maxEvidenceChars);
  }

  async nextQuery(
    query: string,
    history: readonly string[],
    evidence: readonly Evidence[],
  ): Promise<string | null> {
    if (history.length >= this.maxRounds) return null;
    const budgetPerItem = Math.max(
      128,
      Math.floor(this.maxEvidenceChars / Math.max(1, evidence.length)),
    );
    const snippets = evidence.slice(0, 10).map((e) => {
      const start = this.excerpt.start(e.text, query, budgetPerItem, e.spans);
      return e.text.slice(start, start + budgetPerItem);
    });
    const out = await callModelJson(
      this.model,
      "Decide if another memory search query is needed. Return JSON {next_query: string | null}.",
      JSON.stringify({ query, history, evidence: snippets }),
      {
        type: "object",
        properties: { next_query: { type: ["string", "null"] } },
        required: ["next_query"],
      },
    );
    if (
      out &&
      typeof out === "object" &&
      !Array.isArray(out) &&
      typeof out.next_query === "string" &&
      out.next_query.trim()
    ) {
      return out.next_query.trim();
    }
    return null;
  }
}

/* -------------------------------------------------------------------------- */
/*                               Span Selectors                               */
/* -------------------------------------------------------------------------- */

export class SentenceSpanContext implements SpanContext {
  expand(text: string, span: TextSpan, window?: TextSpan): TextSpan {
    const minPos = window ? window.startChar : 0;
    const maxPos = window ? window.endChar : text.length;
    let start = span.startChar;
    let end = span.endChar;
    for (const sentence of sourcePassageSpans(text, {
      startChar: minPos,
      endChar: maxPos,
    })) {
      if (sentence.startChar <= span.startChar && span.startChar < sentence.endChar) {
        start = Math.min(start, sentence.startChar);
      }
      if (sentence.startChar < span.endChar && span.endChar <= sentence.endChar) {
        end = Math.max(end, sentence.endChar);
      }
    }
    return { startChar: Math.max(minPos, start), endChar: Math.min(maxPos, end) };
  }
}

export class AllSpansSelector implements SpanSelector {
  async select(
    _query: string,
    _item: Evidence,
    spans: readonly TextSpan[],
    _budget: number,
  ): Promise<TextSpan[]> {
    return mergeTextSpans(spans);
  }
}

export class CoverageSpanSelector implements SpanSelector {
  constructor(readonly maxSpans = 6) {
    positive(maxSpans);
  }

  async select(
    query: string,
    item: Evidence,
    spans: readonly TextSpan[],
    budget: number,
  ): Promise<TextSpan[]> {
    const merged = mergeTextSpans(spans);
    const qTerms = new Set(terms(query));
    const covered = new Set<string>();
    const chosen: TextSpan[] = [];
    let used = 0;
    const remaining = [...merged];
    while (remaining.length && chosen.length < this.maxSpans) {
      let bestIdx = -1;
      let bestGain = -1;
      for (let i = 0; i < remaining.length; i++) {
        const s = remaining[i];
        const len = s.endChar - s.startChar;
        if (used + len > budget) continue;
        const toks = new Set(terms(item.text, s));
        let gain = 0;
        for (const t of toks) if (qTerms.has(t) && !covered.has(t)) gain++;
        if (gain > bestGain) {
          bestGain = gain;
          bestIdx = i;
        }
      }
      if (bestIdx < 0) break;
      const picked = remaining.splice(bestIdx, 1)[0];
      chosen.push(picked);
      used += picked.endChar - picked.startChar;
      for (const t of terms(item.text, picked)) if (qTerms.has(t)) covered.add(t);
    }
    return mergeTextSpans(chosen);
  }
}

export class WholeFirstSpanSelector extends CoverageSpanSelector {
  override async select(
    query: string,
    item: Evidence,
    spans: readonly TextSpan[],
    budget: number,
  ): Promise<TextSpan[]> {
    if (item.text.length <= budget) {
      return [{ startChar: 0, endChar: item.text.length }];
    }
    return super.select(query, item, spans, budget);
  }
}

export class CompactSpanSelector implements SpanSelector {
  async select(
    _query: string,
    _item: Evidence,
    spans: readonly TextSpan[],
    budget: number,
  ): Promise<TextSpan[]> {
    const out: TextSpan[] = [];
    let used = 0;
    for (const s of mergeTextSpans(spans)) {
      const len = s.endChar - s.startChar;
      if (used + len <= budget) {
        out.push(s);
        used += len;
      }
    }
    return out;
  }
}

export class AnchorSpanSelector implements SpanSelector {
  async select(
    _query: string,
    _item: Evidence,
    spans: readonly TextSpan[],
    budget: number,
  ): Promise<TextSpan[]> {
    const first = spans[0];
    if (!first) return [];
    if (first.endChar - first.startChar <= budget) return [first];
    return [{ startChar: first.startChar, endChar: first.startChar + budget }];
  }
}

export class CrossEncoderSpanSelector implements SpanSelector {
  constructor(
    readonly scorer: PairScorer,
    readonly maxPairs = 32,
  ) {
    positive(maxPairs);
  }

  async select(
    query: string,
    item: Evidence,
    spans: readonly TextSpan[],
    budget: number,
  ): Promise<TextSpan[]> {
    const merged = mergeTextSpans(spans).slice(0, this.maxPairs);
    if (!merged.length) return [];
    const texts = merged.map((s) => item.text.slice(s.startChar, s.endChar));
    const scores = await this.scorer.score(query, texts);
    const ranked = merged
      .map((s, i) => ({ s, score: scores[i] ?? 0 }))
      .sort((a, b) => b.score - a.score);
    const chosen: TextSpan[] = [];
    let used = 0;
    for (const { s } of ranked) {
      const len = s.endChar - s.startChar;
      if (used + len <= budget) {
        chosen.push(s);
        used += len;
      }
    }
    return mergeTextSpans(chosen);
  }
}

/* -------------------------------------------------------------------------- */
/*                                 Retrievers                                 */
/* -------------------------------------------------------------------------- */

export class SQLiteFTSRetriever implements Retriever {
  constructor(readonly store: SQLiteSemanticStore) {}

  async retrieve(
    query: string,
    scope: ReadScope,
    limit: number,
    allowedRefs?: readonly Ref[],
  ): Promise<Candidate[]> {
    const hits = this.store.search(scope, query, limit, false);
    if (!allowedRefs) return hits;
    const allowed = new Set(allowedRefs.map(refKey));
    return hits.filter((h) => allowed.has(refKey(h.ref)));
  }
}

export class IndexedSourceRetriever implements Retriever {
  constructor(readonly store: SQLiteSemanticStore) {}

  async retrieve(
    _query: string,
    scope: ReadScope,
    limit: number,
    allowedRefs?: readonly Ref[],
  ): Promise<Candidate[]> {
    const refs = this.store.candidates(scope, allowedRefs).filter(isSource);
    return refs
      .slice(-limit)
      .reverse()
      .map((ref, i) => ({
        ref,
        score: 1 / (i + 1),
        channel: "timeline",
      }));
  }
}

export interface LexicalSearchOptions {
  layers?: readonly string[];
  includeSources?: boolean;
  spanChars?: number;
  spanOverlap?: number;
  maxSpansPerRef?: number;
  scoringUnit?: "document" | "passage";
  files?: MemoryFileStore;
  locator?: LexicalLocator;
  memoryTitleOnly?: boolean;
  includeSpeaker?: boolean;
  features?: PassageFeatures;
}

export class LexicalRetriever implements Retriever {
  readonly layers?: ReadonlySet<string>;
  readonly includeSources: boolean;
  readonly spanChunker?: SlidingTextChunker;
  readonly maxSpansPerRef: number;
  readonly scoringUnit: "document" | "passage";
  readonly files?: MemoryFileStore;
  readonly locator?: LexicalLocator;
  readonly memoryTitleOnly: boolean;
  readonly includeSpeaker: boolean;
  readonly features?: PassageFeatures;

  constructor(
    readonly store: SQLiteSemanticStore,
    options: LexicalSearchOptions = {},
  ) {
    this.layers = options.layers ? new Set(options.layers) : undefined;
    this.includeSources = options.includeSources ?? true;
    this.maxSpansPerRef = options.maxSpansPerRef ?? 1;
    this.scoringUnit = options.scoringUnit ?? "document";
    this.files = options.files;
    this.locator = options.locator;
    this.memoryTitleOnly = options.memoryTitleOnly ?? false;
    this.includeSpeaker = options.includeSpeaker ?? false;
    this.features = options.features;
    if (options.spanChars !== undefined) {
      this.spanChunker = new SlidingTextChunker(
        options.spanChars,
        options.spanOverlap ?? 0,
      );
    }
  }

  async retrieve(
    query: string,
    scope: ReadScope,
    limit: number,
    allowedRefs?: readonly Ref[],
  ): Promise<Candidate[]> {
    if (allowedRefs && !allowedRefs.length) return [];
    const tokens = [...new Set(terms(query))].sort();
    const extra = this.features
      ? [...this.features.extract(query)].filter((t) => !tokens.includes(t))
      : [];
    const refs = this.store.candidates(scope, allowedRefs);
    const sourceTexts = new Map<string, string>();
    const docs: {
      ref: Ref;
      counts: Map<string, number>;
      size: number;
      span?: TextSpan;
    }[] = [];

    const countWords = (fields: readonly string[], words: string[]) => {
      const counts = new Map<string, number>();
      for (const w of words) counts.set(w, (counts.get(w) ?? 0) + 1);
      if (extra.length && this.features) {
        const extraSet = new Set(extra);
        const found = new Set<string>();
        for (const f of fields) {
          for (const feat of this.features.extract(f)) {
            if (extraSet.has(feat)) found.add(feat);
          }
        }
        for (const key of found) {
          counts.set("\0" + key, (counts.get("\0" + key) ?? 0) + 1);
        }
      }
      return counts;
    };

    const indexed =
      this.includeSources &&
      !this.spanChunker &&
      !this.includeSpeaker &&
      !this.features
        ? this.store.indexedSourceTerms(scope, refs.filter(isSource))
        : new Map<string, string>();

    for (const ref of refs) {
      let speaker = "";
      let fields: string[] = [];
      let text = "";
      if (isSource(ref)) {
        if (!this.includeSources) continue;
        const cached = indexed.get(refKey(ref));
        if (cached !== undefined) {
          const words = cached ? cached.split(" ") : [];
          docs.push({
            ref,
            counts: countWords([], words),
            size: words.length,
          });
          continue;
        }
        const row = this.store.get(ref);
        if (!row || !isSource(row.ref) || row.withdrawn) continue;
        const src = row as Source;
        if (!src.text) continue;
        text = src.text;
        fields = [text];
        if (this.includeSpeaker) speaker = src.speaker;
      } else {
        const record = this.store.get(ref) as MemoryRecord | undefined;
        if (!record || record.withdrawn) continue;
        if (this.layers && !this.layers.has(record.layer)) continue;
        if (this.memoryTitleOnly) {
          const words = terms(record.title);
          docs.push({
            ref,
            counts: countWords([record.title], words),
            size: words.length,
          });
          continue;
        }
        let body = record.content ?? undefined;
        if (body == null) {
          if (!this.files || !record.fileKey || !record.contentHash) continue;
          body = await this.files.read(record.fileKey, record.contentHash);
        }
        fields = [
          record.title,
          body,
          record.subject,
          ...(record.claims ?? []).map((c) => String(c.value)),
        ];
        text = fields.join(" ");
      }
      if (this.spanChunker && isSource(ref)) {
        if (this.scoringUnit === "passage") {
          const dummy: Evidence = {
            ref,
            text,
            title: "Source",
            subject: "",
            speaker,
            score: 0,
            sources: [ref],
          };
          const boundaries = codePointBoundaries(text);
          for (const part of this.spanChunker.chunks(dummy)) {
            const span = utf16Span(part, boundaries);
            const words = terms(text, span);
            docs.push({
              ref,
              counts: countWords([], words),
              size: words.length,
              span,
            });
          }
          continue;
        }
        sourceTexts.set(refKey(ref), text);
      }
      const words = terms(text);
      const counts = countWords(fields, words);
      if (speaker) {
        for (const w of terms(speaker)) counts.set(w, (counts.get(w) ?? 0) + 1);
      }
      docs.push({ ref, counts, size: words.length });
    }

    const scoringTokens = [...tokens, ...extra.sort().map((k) => "\0" + k)];
    const n = docs.length;
    const avg = docs.reduce((s, d) => s + d.size, 0) / Math.max(n, 1) || 1;
    const df = new Map<string, number>();
    for (const t of scoringTokens) {
      let c = 0;
      for (const d of docs) if (d.counts.has(t)) c++;
      df.set(t, c);
    }
    const idf = new Map<string, number>();
    for (const [t, c] of df) {
      idf.set(t, Math.log1p((n - c + 0.5) / (c + 0.5)));
    }

    const result: Candidate[] = [];
    for (const d of docs) {
      let score = 0;
      for (const t of scoringTokens) {
        const tf = d.counts.get(t);
        if (!tf) continue;
        score +=
          (idf.get(t)! * tf * 2.2) / (tf + 1.2 * (0.25 + (0.75 * d.size) / avg));
      }
      if (score > 0) {
        result.push({
          ref: d.ref,
          score,
          channel: "lexical",
          spans: d.span ? [d.span] : [],
        });
      }
    }
    result.sort((a, b) => b.score - a.score);

    if (this.scoringUnit === "passage") {
      const grouped = new Map<string, Candidate>();
      for (const hit of result) {
        const k = refKey(hit.ref);
        const existing = grouped.get(k);
        if (!existing) {
          if (grouped.size < limit) grouped.set(k, hit);
        } else if ((existing.spans?.length ?? 0) < this.maxSpansPerRef) {
          grouped.set(k, {
            ...existing,
            spans: [...(existing.spans ?? []), ...(hit.spans ?? [])],
          });
        }
      }
      return [...grouped.values()];
    }

    const ranked = result.slice(0, limit);
    if (!this.spanChunker) return ranked;
    const tokIdf = new Map(tokens.map((t) => [t, idf.get(t) ?? 0]));
    return ranked.map((candidate) => {
      const text = sourceTexts.get(refKey(candidate.ref));
      if (!text) return candidate;
      if (this.locator) {
        const spans = this.locator.locate(text, tokIdf, {
          width: this.spanChunker!.maxChars,
          overlap: this.spanChunker!.overlap,
          limit: this.maxSpansPerRef,
        });
        return { ...candidate, spans };
      }
      const dummy: Evidence = {
        ref: candidate.ref,
        text,
        title: "Source",
        subject: "",
        speaker: "",
        score: 0,
        sources: isSource(candidate.ref) ? [candidate.ref] : [],
      };
      const boundaries = codePointBoundaries(text);
      const matches = this.spanChunker!
        .chunks(dummy)
        .map((part) => {
          const span = utf16Span(part, boundaries);
          const present = new Set(terms(text, span));
          let weight = 0;
          for (const tok of tokens) {
            if (present.has(tok)) weight += tokIdf.get(tok) ?? 0;
          }
          return { weight, span };
        })
        .filter((m) => m.weight > 0)
        .sort((a, b) => b.weight - a.weight)
        .slice(0, this.maxSpansPerRef)
        .map((m) => m.span);
      return { ...candidate, spans: matches };
    });
  }
}

export class VectorRetriever implements Retriever {
  constructor(
    readonly index: VectorIndex,
    readonly embedding: EmbeddingModel,
    readonly options: {
      projectMatches?: boolean;
      queryTimeoutSeconds?: number;
    } = {},
  ) {}

  async retrieve(
    query: string,
    scope: ReadScope,
    limit: number,
    allowedRefs?: readonly Ref[],
  ): Promise<Candidate[]> {
    if (!scope.readSpaces.length || allowedRefs?.length === 0) return [];
    if (this.index.hasChunks && !(await this.index.hasChunks(scope))) return [];
    const embed = async () => {
      if (this.embedding.embedQuery) return this.embedding.embedQuery(query);
      const vecs = await this.embedding.embed([query]);
      if (vecs.length !== 1) throw Error("Embedding count mismatch");
      return vecs[0];
    };
    let vector: readonly number[];
    if (this.options.queryTimeoutSeconds && this.options.queryTimeoutSeconds > 0) {
      let timer: NodeJS.Timeout | undefined;
      try {
        vector = await Promise.race([
          embed(),
          new Promise<never>((_, reject) => {
            timer = setTimeout(
              () => reject(Error("Vector query timeout")),
              this.options.queryTimeoutSeconds! * 1000,
            );
            timer.unref?.();
          }),
        ]);
      } catch (err) {
        if (err instanceof Error && err.message === "Vector query timeout") {
          return [];
        }
        throw err;
      } finally {
        if (timer) clearTimeout(timer);
      }
    } else {
      vector = await embed();
    }
    const hits = await this.index.search(scope, vector, limit, allowedRefs);
    if (this.options.projectMatches === false) {
      return hits.map((h) => ({ ...h, spans: [] }));
    }
    return hits.map((hit) => ({
      ...hit,
      spans: hit.spans?.map((span) => ({ ...span, offsetUnit: span.offsetUnit ?? "codePoint" })),
    }));
  }
}

export class MeasuredQueryEmbedding implements EmbeddingModel {
  constructor(
    readonly delegate: EmbeddingModel,
    readonly meter: PassageMeter,
    readonly maxParts = 8,
  ) {
    positive(maxParts);
  }

  async embed(texts: readonly string[]): Promise<readonly (readonly number[])[]> {
    return this.delegate.embed(texts);
  }

  async embedQuery(query: string): Promise<readonly number[]> {
    const parts = splitMeasured(query, this.meter, this.maxParts);
    const vecs = await this.delegate.embed(parts);
    if (!vecs.length) throw Error("Empty query embedding");
    const dim = vecs[0].length;
    const avg = new Array<number>(dim).fill(0);
    for (const v of vecs) for (let i = 0; i < dim; i++) avg[i] += v[i] / vecs.length;
    return avg;
  }
}

function splitMeasured(text: string, meter: PassageMeter, maxParts: number): string[] {
  if (!text || meter.fits(text)) return [text];
  const parts: string[] = [];
  const pending = [text];
  while (pending.length && parts.length + pending.length <= maxParts) {
    const cur = pending.pop()!;
    if (meter.fits(cur) || cur.length <= 1) {
      parts.push(cur);
    } else {
      const mid = Math.floor(cur.length / 2);
      pending.push(cur.slice(mid), cur.slice(0, mid));
    }
  }
  return parts.length ? parts : [text];
}

export class MeasuredQueryRetriever implements Retriever {
  constructor(
    readonly retriever: Retriever,
    readonly meter: PassageMeter,
    readonly fusion: CandidateFusion = new ReciprocalRankFusion(),
    readonly maxParts = 8,
  ) {}

  async retrieve(
    query: string,
    scope: ReadScope,
    limit: number,
    allowedRefs?: readonly Ref[],
  ): Promise<Candidate[]> {
    const parts = splitMeasured(query, this.meter, this.maxParts);
    if (parts.length <= 1) {
      return [...(await this.retriever.retrieve(query, scope, limit, allowedRefs))];
    }
    const lists = await Promise.all(
      parts.map((q) => this.retriever.retrieve(q, scope, limit, allowedRefs)),
    );
    return this.fusion.fuse(lists).sort((a, b) => b.score - a.score).slice(0, limit);
  }
}

export class ModelQueryRetriever implements Retriever {
  constructor(
    readonly retriever: Retriever,
    readonly model: Model,
    readonly maxQueries = 3,
  ) {
    positive(maxQueries);
  }

  async retrieve(
    query: string,
    scope: ReadScope,
    limit: number,
    allowedRefs?: readonly Ref[],
  ): Promise<Candidate[]> {
    const res = await callModelJson(
      this.model,
      "Expand the query into concise search queries. Return JSON {queries: string[]}.",
      JSON.stringify({ query, max_queries: this.maxQueries }),
      {
        type: "object",
        properties: { queries: { type: "array", items: { type: "string" } } },
        required: ["queries"],
      },
    );
    const extra =
      res &&
      typeof res === "object" &&
      !Array.isArray(res) &&
      Array.isArray(res.queries)
        ? res.queries
            .filter((q): q is string => typeof q === "string" && !!q.trim())
            .slice(0, this.maxQueries)
        : [];
    const queries = [query, ...extra];
    const channels = await Promise.all(
      queries.map((q) => this.retriever.retrieve(q, scope, limit, allowedRefs)),
    );
    return new ReciprocalRankFusion()
      .fuse(channels)
      .sort((a, b) => b.score - a.score)
      .slice(0, limit);
  }
}

export class SemanticClaimRetriever implements Retriever {
  constructor(
    readonly store: SQLiteSemanticStore,
    readonly planner: ClaimQueryPlanner,
  ) {}

  async retrieve(
    query: string,
    scope: ReadScope,
    limit: number,
    allowedRefs?: readonly Ref[],
  ): Promise<Candidate[]> {
    const plans: readonly ClaimQuery[] = await this.planner.plan(query);
    const allowed = allowedRefs ? new Set(allowedRefs.map(refKey)) : undefined;
    const seen = new Set<string>();
    const out: Candidate[] = [];
    for (const plan of plans) {
      for (const ref of this.store.searchClaims(scope, plan, limit)) {
        const key = refKey(ref);
        if (seen.has(key) || (allowed && !allowed.has(key))) continue;
        seen.add(key);
        out.push({ ref, score: 1 / (out.length + 1), channel: "claim" });
        if (out.length >= limit) return out;
      }
    }
    return out;
  }
}

export class OverviewRetriever implements Retriever {
  constructor(
    readonly store: SQLiteSemanticStore,
    readonly maxItems = 40,
  ) {
    positive(maxItems);
  }

  async retrieve(
    _query: string,
    scope: ReadScope,
    limit: number,
    allowedRefs?: readonly Ref[],
  ): Promise<Candidate[]> {
    const cap = Math.min(limit, this.maxItems);
    const refs = this.store.candidates(scope, allowedRefs);
    if (refs.length <= cap) {
      return refs.map((ref, i) => ({
        ref,
        score: 1 / (i + 1),
        channel: "overview",
      }));
    }
    const sampled: Ref[] = [];
    for (let i = 0; i < cap; i++) {
      const idx = Math.floor((i * (refs.length - 1)) / Math.max(1, cap - 1));
      sampled.push(refs[idx]);
    }
    return sampled.map((ref, i) => ({
      ref,
      score: 1 / (i + 1),
      channel: "overview",
    }));
  }
}

/* -------------------------------------------------------------------------- */
/*                             Rankers & Scorers                              */
/* -------------------------------------------------------------------------- */

export function uniqueEvidence(candidates: readonly Evidence[]): Evidence[] {
  const seen = new Set<string>();
  const out: Evidence[] = [];
  for (const item of candidates) {
    const key = JSON.stringify([
      item.ref.space.tenantId,
      item.ref.space.spaceId,
      item.subject,
      item.speaker,
      item.text,
      item.occurredAt,
      item.sources.map(refKey),
    ]);
    if (seen.has(key)) continue;
    seen.add(key);
    out.push(item);
  }
  return out;
}

export class EmbeddingPairScorer implements PairScorer {
  constructor(readonly embedding: EmbeddingModel) {}

  async score(query: string, texts: readonly string[]): Promise<number[]> {
    if (!texts.length) return [];
    const queryVec = this.embedding.embedQuery
      ? await this.embedding.embedQuery(query)
      : (await this.embedding.embed([query]))[0];
    const docVecs = await this.embedding.embed(texts);
    if (docVecs.length !== texts.length) {
      throw Error("Embedding count mismatch");
    }
    return docVecs.map((v) => cosine(queryVec, v));
  }
}

export class WindowedPairScorer implements PairScorer {
  readonly chunker: SlidingTextChunker;
  readonly locator?: TermWindowLocator;

  constructor(
    readonly scorer: PairScorer,
    options: {
      maxChars?: number;
      overlap?: number;
      maxWindowsPerText?: number;
      focusQuery?: boolean;
    } = {},
  ) {
    this.chunker = new SlidingTextChunker(
      options.maxChars ?? 800,
      options.overlap ?? 160,
    );
    this.maxWindowsPerText = options.maxWindowsPerText ?? 32;
    this.locator = options.focusQuery ? new TermWindowLocator() : undefined;
  }

  readonly maxWindowsPerText: number;

  async score(query: string, texts: readonly string[]): Promise<number[]> {
    if (!texts.length) return [];
    const windows: string[] = [];
    const counts: number[] = [];
    const cap = this.maxWindowsPerText;
    const width = this.chunker.maxChars;
    const step = Math.max(1, width - this.chunker.overlap);
    const weights = this.locator
      ? new Map(terms(query).map((t) => [t, 1]))
      : undefined;

    for (const text of texts) {
      const starts: number[] = [];
      for (let i = 0; i < text.length; i += step) {
        starts.push(i);
        if (i + width >= text.length) break;
      }
      if (!starts.length) starts.push(0);
      let selected = starts;
      let focus: TextSpan | undefined;
      if (starts.length > cap) {
        const last = starts.length - 1;
        selected = Array.from({ length: cap }, (_, i) =>
          starts[Math.floor((i * last) / (cap - 1))],
        );
        if (this.locator && weights?.size) {
          const focused = this.locator.locate(text, weights, {
            width,
            overlap: 0,
            limit: 1,
          });
          if (focused[0] && !selected.includes(focused[0].startChar)) {
            focus = focused[0];
          }
        }
      }
      const parts = selected.map((s) => text.slice(s, s + width));
      if (focus && cap >= 3) {
        let nearest = 1;
        let bestDist = Infinity;
        for (let i = 1; i < cap - 1; i++) {
          const d = Math.abs(selected[i] - focus.startChar);
          if (d < bestDist) {
            bestDist = d;
            nearest = i;
          }
        }
        parts[nearest] = text.slice(focus.startChar, focus.endChar);
      }
      windows.push(...parts);
      counts.push(parts.length);
    }
    const scores = await this.scorer.score(query, windows);
    if (scores.length !== windows.length || scores.some((s) => !Number.isFinite(s))) {
      throw Error("Invalid window pair scores");
    }
    const out: number[] = [];
    let offset = 0;
    for (const count of counts) {
      let best = -Infinity;
      for (let i = 0; i < count; i++) best = Math.max(best, scores[offset + i]);
      offset += count;
      out.push(best);
    }
    return out;
  }
}

export class BudgetRanker implements Ranker {
  async rank(
    _query: string,
    candidates: readonly Evidence[],
    budget?: number,
  ): Promise<Evidence[]> {
    const ordered = uniqueEvidence(
      [...candidates].sort((a, b) => b.score - a.score),
    );
    if (budget === undefined) return ordered;
    const out: Evidence[] = [];
    let remaining = budget;
    for (const item of ordered) {
      if (item.text.length <= remaining) {
        out.push(item);
        remaining -= item.text.length;
      }
    }
    return out;
  }
}

export class SourceProjectionRanker implements Ranker {
  constructor(readonly k = 60) {
    positive(k);
  }

  projectOrdered(
    orderedInput: readonly Evidence[],
    options: {
      retainDerived?: boolean;
      globalLineageRank?: boolean;
      uncoveredCitations?: ReadonlySet<string>;
    } = {},
  ): Evidence[] {
    const ordered = uniqueEvidence(orderedInput);
    const originals = ordered.filter((item) => isSource(item.ref));
    const directScores = new Map<string, number>();
    originals.forEach((item, idx) =>
      directScores.set(refKey(item.ref), 1 / (this.k + idx + 1)),
    );
    const windows = new Map<string, readonly TextSpan[]>();
    for (const item of ordered) {
      if (isSource(item.ref) && item.spans?.length) {
        windows.set(refKey(item.ref), item.spans);
      }
    }
    const lineageScores = new Map<string, number>();
    let derivedRank = 0;
    ordered.forEach((item, idx) => {
      if (isSource(item.ref)) return;
      derivedRank += 1;
      const rank = options.globalLineageRank ? idx + 1 : derivedRank;
      const uncovered = windows.size
        ? uncoveredTextCitations(windows, item.sourceSelectors)
        : new Set<string>();
      for (const sRef of item.sources) {
        const sKey = refKey(sRef);
        const pairKey = `${refKey(item.ref)}|${sKey}`;
        if (
          directScores.has(sKey) &&
          !uncovered.has(sKey) &&
          !options.uncoveredCitations?.has(pairKey) &&
          !lineageScores.has(sKey)
        ) {
          lineageScores.set(sKey, 1 / (this.k + rank));
        }
      }
    });
    const projected = [...originals].sort((a, b) => {
      const ka = refKey(a.ref);
      const kb = refKey(b.ref);
      const sa = (directScores.get(ka) ?? 0) + (lineageScores.get(ka) ?? 0);
      const sb = (directScores.get(kb) ?? 0) + (lineageScores.get(kb) ?? 0);
      return sb - sa;
    });
    if (options.retainDerived) {
      let ptr = 0;
      return ordered.map((item) =>
        isSource(item.ref) ? projected[ptr++] : item,
      );
    }
    return projected;
  }

  async rank(
    _query: string,
    candidates: readonly Evidence[],
    budget?: number,
  ): Promise<Evidence[]> {
    const ordered = [...candidates].sort((a, b) => b.score - a.score);
    const projected = this.projectOrdered(ordered);
    if (budget === undefined) return projected;
    const out: Evidence[] = [];
    let rem = budget;
    for (const item of projected) {
      if (item.text.length <= rem) {
        out.push(item);
        rem -= item.text.length;
      }
    }
    return out;
  }
}

export class NeighborhoodRanker implements Ranker {
  constructor(
    readonly store: SQLiteSemanticStore,
    readonly radius = 2,
  ) {
    positive(radius);
  }

  async rank(
    _query: string,
    candidates: readonly Evidence[],
    budget = Number.MAX_SAFE_INTEGER,
  ): Promise<Evidence[]> {
    const ordered = uniqueEvidence(
      [...candidates].sort((a, b) => b.score - a.score),
    );
    const positions = new Map<string, { key: string; ordinal: number }>();
    const byPos = new Map<string, Evidence>();
    for (const item of ordered) {
      for (const sRef of item.sources) {
        const sKey = refKey(sRef);
        if (!positions.has(sKey)) {
          const row = this.store.get(sRef);
          const pos = sourcePosition(
            row && isSource(row.ref) ? (row as Source) : undefined,
          );
          if (pos) positions.set(sKey, pos);
        }
      }
      if (isSource(item.ref)) {
        const pos = positions.get(refKey(item.ref));
        if (pos) byPos.set(`${pos.key}#${pos.ordinal}`, item);
      }
    }
    const selected = new Map<string, Evidence>();
    let remaining = budget;
    for (const anchor of ordered) {
      const aKey = refKey(anchor.ref);
      if (selected.has(aKey) || anchor.text.length > remaining) continue;
      selected.set(aKey, anchor);
      remaining -= anchor.text.length;
      const related = new Map<string, { dist: number; item: Evidence }>();
      for (const sRef of anchor.sources) {
        const pos = positions.get(refKey(sRef));
        if (!pos) continue;
        for (let offset = -this.radius; offset <= this.radius; offset++) {
          if (offset === 0) continue;
          const neighbor = byPos.get(`${pos.key}#${pos.ordinal + offset}`);
          if (!neighbor) continue;
          const nKey = refKey(neighbor.ref);
          if (selected.has(nKey)) continue;
          const dist = Math.abs(offset);
          const prior = related.get(nKey);
          if (!prior || dist < prior.dist) {
            related.set(nKey, { dist, item: neighbor });
          }
        }
      }
      for (const { item } of [...related.values()].sort(
        (a, b) => a.dist - b.dist || b.item.score - a.item.score,
      )) {
        if (item.text.length <= remaining) {
          selected.set(refKey(item.ref), item);
          remaining -= item.text.length;
        }
      }
      if (remaining <= 0) break;
    }
    return [...selected.values()];
  }
}

export interface CrossEncoderRankOptions {
  maxCandidates?: number;
  batchSize?: number;
  batchMaxChars?: number;
  timeoutSeconds?: number;
  queryWindowChars?: number;
  contextStore?: SQLiteSemanticStore;
  contextRadius?: number;
}

export class CrossEncoderRanker implements Ranker {
  private readonly queryWindow?: { width: number; locator: TermWindowLocator };

  constructor(
    readonly scorer: PairScorer,
    readonly options: CrossEncoderRankOptions = {},
  ) {
    if (options.queryWindowChars !== undefined) {
      this.queryWindow = {
        width: positive(options.queryWindowChars),
        locator: new TermWindowLocator(),
      };
    }
  }

  async rank(
    query: string,
    candidates: readonly Evidence[],
  ): Promise<Evidence[]> {
    const ordered = uniqueEvidence(
      [...candidates].sort((a, b) => b.score - a.score),
    );
    const maxCandidates = this.options.maxCandidates ?? ordered.length;
    const head = ordered.slice(0, maxCandidates);
    const tail = ordered.slice(maxCandidates);
    if (!head.length) return [];

    const queryWindow = this.queryWindow;
    let texts: string[];
    if (queryWindow) {
      const { width, locator } = queryWindow;
      const weights = new Map(terms(query).map((term) => [term, 1]));
      texts = head.map((item) => {
        if (item.text.length <= width) return scoringText(item);
        const [span] = locator.locate(item.text, weights, { width, overlap: 0, limit: 1 });
        const window = item.text
          .slice(span?.startChar ?? 0, span?.endChar ?? width)
          .replace(/^[\uDC00-\uDFFF]|[\uD800-\uDBFF]$/gu, "");
        return scoringText({ ...item, text: window });
      });
    } else {
      texts = head.map(scoringText);
    }
    const batchSize = this.options.batchSize ?? texts.length;
    const deadline = this.options.timeoutSeconds
      ? Date.now() + this.options.timeoutSeconds * 1000
      : undefined;
    const scores = new Map<number, number>();

    for (let start = 0; start < texts.length; start += batchSize) {
      if (deadline !== undefined && Date.now() >= deadline) break;
      const slice = texts.slice(start, start + batchSize);
      const batchScores = await this.scorer.score(query, slice);
      if (
        batchScores.length !== slice.length ||
        batchScores.some((s) => !Number.isFinite(s))
      ) {
        throw Error("Invalid cross-encoder scores");
      }
      batchScores.forEach((s, i) => scores.set(start + i, s));
    }

    const scoredHead = head
      .map((item, idx) => ({
        item,
        idx,
        hasScore: scores.has(idx),
        score: scores.get(idx) ?? item.score,
      }))
      .sort((a, b) => {
        if (a.hasScore !== b.hasScore) return a.hasScore ? -1 : 1;
        return b.score - a.score || a.idx - b.idx;
      })
      // Preserve pre-rerank fused item.score on Evidence objects (matching Python CrossEncoderRanker)
      // so downstream composers like ActionExampleComposer(rankByScore=true) can still read the
      // full-context fused score without being distorted by 512-token cross-encoder truncation.
      .map(({ item }) => item);
    return [...scoredHead, ...tail];
  }
}

export class SessionCrossEncoderRanker implements Ranker {
  constructor(
    readonly scorer: PairScorer,
    readonly store: SQLiteSemanticStore,
    readonly options: { maxSessions?: number; maxCharsPerSession?: number } = {},
  ) {}

  async rank(
    query: string,
    candidates: readonly Evidence[],
  ): Promise<Evidence[]> {
    const ordered = uniqueEvidence(
      [...candidates].sort((a, b) => b.score - a.score),
    );
    const bySession = new Map<string, Evidence[]>();
    const standalone: Evidence[] = [];
    for (const item of ordered) {
      if (isSource(item.ref)) {
        const row = this.store.get(item.ref);
        const loc =
          row && isSource(row.ref)
            ? sessionLocator(item.ref, (row as Source).locator ?? {})
            : null;
        if (loc) {
          const list = bySession.get(loc.sessionKey) ?? [];
          list.push(item);
          bySession.set(loc.sessionKey, list);
          continue;
        }
      }
      standalone.push(item);
    }
    const entries = [...bySession.entries()].slice(
      0,
      this.options.maxSessions ?? bySession.size,
    );
    if (!entries.length) return ordered;
    const cap = this.options.maxCharsPerSession ?? 4000;
    const texts = entries.map(([, items]) =>
      items
        .map((e) => e.text)
        .join(NL)
        .slice(0, cap),
    );
    const scores = await this.scorer.score(query, texts);
    const rankedSessions = entries
      .map(([, items], i) => ({ items, score: scores[i] ?? 0 }))
      .sort((a, b) => b.score - a.score);
    return [...rankedSessions.flatMap((s) => s.items), ...standalone];
  }
}

export class ModelEvidenceRanker implements Ranker {
  constructor(
    readonly model: Model,
    readonly maxCandidates = 24,
  ) {
    positive(maxCandidates);
  }

  async rank(
    query: string,
    candidates: readonly Evidence[],
  ): Promise<Evidence[]> {
    const head = candidates.slice(0, this.maxCandidates);
    const tail = candidates.slice(this.maxCandidates);
    const out = await callModelJson(
      this.model,
      "Rank the evidence indices from most to least relevant. Return JSON {order: number[]}.",
      JSON.stringify({
        query,
        candidates: head.map((e, i) => ({ i, title: e.title, text: e.text })),
      }),
      {
        type: "object",
        properties: { order: { type: "array", items: { type: "integer" } } },
        required: ["order"],
      },
    );
    const order =
      out && typeof out === "object" && !Array.isArray(out) && Array.isArray(out.order)
        ? out.order.filter(
            (n): n is number =>
              typeof n === "number" &&
              Number.isInteger(n) &&
              n >= 0 &&
              n < head.length,
          )
        : [];
    const seen = new Set<number>();
    const result: Evidence[] = [];
    for (const idx of order) {
      if (seen.has(idx)) continue;
      seen.add(idx);
      result.push(head[idx]);
    }
    for (let i = 0; i < head.length; i++) {
      if (!seen.has(i)) result.push(head[i]);
    }
    return [...result, ...tail];
  }
}

export class ModelEligibilityPolicy implements EligibilityPolicy {
  constructor(readonly model: Model) {}

  async filter(
    query: string,
    restrictions: readonly UseRestriction[],
    candidates: readonly Evidence[],
  ): Promise<Evidence[]> {
    const natural = restrictions.filter((r): r is string => typeof r === "string");
    if (!natural.length || !candidates.length) return [...candidates];
    const out = await callModelJson(
      this.model,
      "Return JSON array of 0-based integer indices of candidate texts that comply with all restrictions.",
      JSON.stringify({
        query,
        restrictions: natural,
        texts: candidates.map((e) => e.text),
      }),
      { type: "array", items: { type: "integer" } },
    );
    if (!Array.isArray(out)) throw Error("Invalid eligibility decision");
    const keep = new Set<number>();
    for (const idx of out) {
      if (
        typeof idx !== "number" ||
        !Number.isInteger(idx) ||
        idx < 0 ||
        idx >= candidates.length
      ) {
        throw Error("Invalid eligibility index");
      }
      keep.add(idx);
    }
    return candidates.filter((_, i) => keep.has(i));
  }
}

/* -------------------------------------------------------------------------- */
/*                                 Expanders                                  */
/* -------------------------------------------------------------------------- */

export class SourceLineageExpander implements EvidenceExpander {
  constructor(
    readonly options: { maxRefs?: number; retriever?: Retriever } = {},
  ) {}

  async expand(
    _access: ReadScope,
    _query: string,
    evidence: readonly Evidence[],
  ): Promise<Expansion> {
    const existing = new Set(evidence.map((e) => refKey(e.ref)));
    const extra: Ref[] = [];
    for (const item of evidence) {
      for (const s of item.sources) {
        if (!existing.has(refKey(s))) {
          existing.add(refKey(s));
          extra.push(s);
          if (this.options.maxRefs && extra.length >= this.options.maxRefs) {
            return { refs: extra };
          }
        }
      }
    }
    return { refs: extra };
  }
}

export class RequestExpander implements EvidenceExpander {
  constructor(readonly store: SQLiteSemanticStore) {}

  async expand(
    access: ReadScope,
    _query: string,
    evidence: readonly Evidence[],
  ): Promise<Expansion> {
    const ranges: SourcePositionRange[] = [];
    for (const item of evidence) {
      for (const s of item.sources) {
        const row = this.store.get(s);
        const src = row && isSource(row.ref) ? (row as Source) : undefined;
        const pos = sourcePosition(src);
        if (pos && src) {
          const session = src.locator?.session;
          if (typeof session === "string" || typeof session === "number") {
            ranges.push({
              space: s.space,
              connectionId: s.connectionId,
              session,
              start: Math.max(0, pos.ordinal - 1),
              stop: pos.ordinal + 1,
            });
          }
        }
      }
    }
    const found = this.store.sourcesAtPositions(access, ranges);
    return { refs: [...found.values()].map((v) => v.ref) };
  }
}

export class AdjacentSourceExpander implements EvidenceExpander {
  constructor(
    readonly store: SQLiteSemanticStore,
    readonly options: { before?: number; after?: number; maxAnchors?: number } = {},
  ) {}

  async expand(
    access: ReadScope,
    _query: string,
    evidence: readonly Evidence[],
  ): Promise<Expansion> {
    const before = this.options.before ?? 1;
    const after = this.options.after ?? 1;
    const anchors = evidence
      .filter((e) => isSource(e.ref))
      .slice(0, this.options.maxAnchors ?? 8);
    const ranges: (SourcePositionRange & { anchor: SourceRef })[] = [];
    for (const item of anchors) {
      const ref = item.ref as SourceRef;
      const row = this.store.get(ref);
      const src = row && isSource(row.ref) ? (row as Source) : undefined;
      const pos = sourcePosition(src);
      if (pos && src) {
        const session = src.locator?.session;
        if (typeof session === "string" || typeof session === "number") {
          ranges.push({
            anchor: ref,
            space: ref.space,
            connectionId: ref.connectionId,
            session,
            start: Math.max(0, pos.ordinal - before),
            stop: pos.ordinal + after + 1,
          });
        }
      }
    }
    const found = this.store.sourcesAtPositions(access, ranges);
    const neighbors = [...found.values()];
    return {
      refs: neighbors.map(({ ref }) => ref),
      anchors: neighbors.flatMap(({ ref, locator }) =>
        ranges
          .filter((range) =>
            spaceKey(range.space) === spaceKey(ref.space) && range.connectionId === ref.connectionId &&
            range.session === locator.session && typeof locator.ordinal === "number" &&
            range.start <= locator.ordinal && locator.ordinal < range.stop,
          )
          .map(({ anchor }) => ({ ref, anchor })),
      ),
    };
  }
}

export class SemanticSceneExpander implements EvidenceExpander {
  constructor(
    readonly store: SQLiteSemanticStore,
    readonly options: { maxScenes?: number } = {},
  ) {}

  async expand(
    access: ReadScope,
    query: string,
    evidence: readonly Evidence[],
    allowedRefs?: readonly Ref[],
  ): Promise<Expansion> {
    const allowed = allowedRefs ? new Set(allowedRefs.map(refKey)) : undefined;
    const scenes = [...this.store.records(access, "scene")].filter(
      (r) => !allowed || allowed.has(refKey(r.ref)),
    );
    if (!scenes.length) return { refs: [] };
    const sourceSet = new Set(evidence.flatMap((e) => e.sources.map(refKey)));
    const matched = scenes.filter((scene) =>
      (scene.sources ?? []).some((s) => sourceSet.has(refKey(s))),
    );
    const scores = inverseFrequencyQueryScores(
      query,
      matched.map((s) => `${s.title} ${s.content ?? ""}`),
    );
    const picked = matched
      .map((scene, i) => ({ scene, score: scores[i] ?? 0 }))
      .sort((a, b) => b.score - a.score)
      .slice(0, this.options.maxScenes ?? 4)
      .map((x) => x.scene);
    const refs = unique(picked.flatMap((s) => [s.ref, ...(s.sources ?? [])]));
    return { refs };
  }
}
