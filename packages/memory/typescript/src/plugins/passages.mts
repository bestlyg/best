import {
  type Ref,
  type Source,
  type TextSpan,
  isSource,
  positive,
  refKey,
} from "../models.mjs";
import {
  type LexicalLocator,
  type Model,
  type PairScorer,
  type PassageChunk,
  type PassageEntry,
  type PassageFeatures,
  type PassageFilter,
  callModelJson,
} from "../ports.mjs";
import type { SQLiteSemanticStore } from "../storage.mjs";
import {
  SPAN_SEPARATOR,
  codePointLength,
  inverseFrequencyQueryScores,
  jsonObjectFields,
  mergeTextSpans,
  terms,
} from "../text.mjs";
import { sessionLocator } from "./common.mjs";
import { TermFeatures } from "./retrieval-base.mjs";

const NL = String.fromCharCode(10);
const CR = String.fromCharCode(13);
const BS = String.fromCharCode(92);
const PASSAGE_BOUNDARY_RE = new RegExp(
  NL + "+|(?<=[。！？!?])|(?<=[" + BS + "p{L}]{2}" + BS + ".)" + BS + "s+",
  "gu",
);

function* linkedPassageRanges(body: string): Generator<TextSpan> {
  let start = 0;
  const text = body + NL;
  PASSAGE_BOUNDARY_RE.lastIndex = 0;
  for (const m of text.matchAll(PASSAGE_BOUNDARY_RE)) {
    const end = m.index ?? 0;
    const resume = end + m[0].length;
    if (end > start && body.slice(start, end).trim()) {
      yield { startChar: start, endChar: end };
    }
    start = resume;
  }
  if (start < body.length && body.slice(start).trim()) {
    yield { startChar: start, endChar: body.length };
  }
}

function median(values: readonly number[]): number {
  if (!values.length) return 0;
  const sorted = [...values].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
}

function allSpansOf(
  passages: ReadonlyMap<string, PassageEntry>,
): Map<string, TextSpan[]> {
  const out = new Map<string, TextSpan[]>();
  for (const [k, entry] of passages) {
    const spans = entry.chunks
      .filter((c) => c.text)
      .map((c) => ({ startChar: c.startChar, endChar: c.endChar }));
    if (spans.length) out.set(k, spans);
  }
  return out;
}

export class LexicalWindowFilter implements PassageFilter {
  readonly maxChars: number;
  readonly maxWindows: number;
  readonly connectionIds?: ReadonlySet<string>;

  constructor(
    readonly locator: LexicalLocator,
    options: {
      maxChars?: number;
      maxWindows?: number;
      connectionIds?: readonly string[];
    } = {},
  ) {
    this.maxChars = positive(options.maxChars ?? 800);
    this.maxWindows = positive(options.maxWindows ?? 1);
    this.connectionIds = options.connectionIds
      ? new Set(options.connectionIds)
      : undefined;
  }

  async select(
    query: string,
    passages: ReadonlyMap<string, PassageEntry>,
  ): Promise<ReadonlyMap<string, readonly TextSpan[]> | null> {
    const weights = new Map(terms(query).map((t) => [t, 1]));
    if (!weights.size) return null;
    const windows = new Map<string, readonly TextSpan[]>();
    for (const [k, { ref, chunks }] of passages) {
      if (
        !isSource(ref) ||
        (this.connectionIds && !this.connectionIds.has(ref.connectionId)) ||
        chunks.length !== 1 ||
        chunks[0].coversSource === false ||
        chunks[0].text.length <= this.maxChars
      )
        continue;
      const spans = this.locator.locate(chunks[0].text, weights, {
        width: this.maxChars,
        overlap: 0,
        limit: this.maxWindows,
      });
      if (spans.length) windows.set(k, spans);
    }
    if (!windows.size) return null;
    const out = allSpansOf(passages);
    for (const [k, spans] of windows) out.set(k, [...spans]);
    return out;
  }
}

export interface LongSourcePassageOptions {
  minChars: number;
  lengthBasis?: "available" | "source";
  sourceSpeakers?: readonly string[];
  preserveLeading?: number;
  maxSources?: number;
  minSources?: number;
}

export class LongSourcePassageFilter implements PassageFilter {
  readonly usesModel?: boolean;
  readonly minChars: number;
  readonly lengthBasis: "available" | "source";
  readonly preserveLeading: number;
  readonly maxSources?: number;
  readonly minSources: number;
  readonly speakers?: ReadonlySet<string>;

  constructor(
    readonly options: LongSourcePassageOptions,
    readonly delegate: PassageFilter,
  ) {
    this.minChars = positive(options.minChars);
    this.lengthBasis = options.lengthBasis ?? "available";
    this.preserveLeading = options.preserveLeading ?? 0;
    this.maxSources = options.maxSources;
    this.minSources = positive(options.minSources ?? 1);
    this.speakers = options.sourceSpeakers
      ? new Set(options.sourceSpeakers)
      : undefined;
    this.usesModel = delegate.usesModel;
  }

  async select(
    query: string,
    passages: ReadonlyMap<string, PassageEntry>,
  ): Promise<ReadonlyMap<string, readonly TextSpan[]> | null> {
    const longSources = new Map<string, PassageEntry>();
    let remaining = this.preserveLeading;
    for (const [key, entry] of passages) {
      if (!isSource(entry.ref)) continue;
      if (
        this.speakers &&
        entry.chunks.some((c) => !c.speaker || !this.speakers!.has(c.speaker))
      )
        continue;
      const length =
        this.lengthBasis === "source"
          ? Math.max(0, ...entry.chunks.map((c) => c.sourceChars ?? c.text.length))
          : entry.chunks.reduce((s, c) => s + c.text.length, 0);
      if (length < this.minChars) continue;
      if (remaining > 0) {
        remaining--;
      } else {
        longSources.set(key, entry);
        if (this.maxSources !== undefined && longSources.size === this.maxSources)
          break;
      }
    }
    if (longSources.size < this.minSources) return null;
    const chosen = await this.delegate.select(query, longSources);
    if (!chosen) return null;
    const out = new Map<string, readonly TextSpan[]>();
    for (const [key, entry] of passages) {
      if (!longSources.has(key)) {
        out.set(
          key,
          entry.chunks.map((c) => ({ startChar: c.startChar, endChar: c.endChar })),
        );
      }
    }
    for (const [key, spans] of chosen) {
      if (!longSources.has(key)) {
        throw Error("Long source filter selected an unoffered reference");
      }
      out.set(key, spans);
    }
    return out;
  }
}

function requireSectionHeading(heading: string): void {
  if (
    typeof heading !== "string" ||
    !heading.trim() ||
    heading.includes(NL) ||
    heading.includes(CR)
  ) {
    throw Error("Expected a nonempty single-line section heading");
  }
}

export class BeforeSectionFilter implements PassageFilter {
  constructor(readonly heading: string) {
    requireSectionHeading(heading);
  }

  async select(
    _query: string,
    passages: ReadonlyMap<string, PassageEntry>,
  ): Promise<ReadonlyMap<string, readonly TextSpan[]>> {
    const out = new Map<string, readonly TextSpan[]>();
    for (const [key, entry] of passages) {
      const prefix = entry.chunks.find((c) => c.startChar === 0)?.text ?? "";
      if (!prefix || prefix.startsWith(this.heading)) continue;
      const marker = prefix.indexOf(NL + this.heading);
      const end = marker < 0 ? prefix.length : marker + 1;
      if (prefix.slice(0, end).trim()) {
        out.set(key, [{ startChar: 0, endChar: end }]);
      }
    }
    return out;
  }
}

export class RelevantSectionFilter implements PassageFilter {
  readonly connectionIds?: ReadonlySet<string>;
  readonly maxSections: number;
  readonly scoring: "presence" | "bm25";

  constructor(
    readonly heading: string | undefined,
    options: {
      connectionIds?: readonly string[];
      maxSections?: number;
      scoring?: "presence" | "bm25";
      boundary?: "heading" | "paragraph";
    } = {},
  ) {
    const boundary = options.boundary ?? "heading";
    if (boundary === "heading") {
      requireSectionHeading(heading ?? "");
    } else if (boundary !== "paragraph" || heading !== undefined) {
      throw new RangeError("Paragraph sections cannot specify a heading");
    }
    this.maxSections = positive(options.maxSections ?? 1);
    this.scoring = options.scoring ?? "presence";
    if (this.scoring !== "presence" && this.scoring !== "bm25") {
      throw new RangeError("Unknown section scoring");
    }
    const ids = options.connectionIds;
    if (ids !== undefined) {
      if (
        !Array.isArray(ids) ||
        ids.some((id) => typeof id !== "string" || !id.trim()) ||
        new Set(ids).size !== ids.length
      ) {
        throw Error("Expected distinct source connection IDs");
      }
      this.connectionIds = new Set(ids);
    }
  }

  private sectionStarts(text: string): number[] {
    const starts: number[] = [];
    if (this.heading !== undefined) {
      if (text.startsWith(this.heading)) starts.push(0);
      const marker = NL + this.heading;
      for (let match = text.indexOf(marker); match >= 0; match = text.indexOf(marker, match + 1)) {
        starts.push(match + 1);
      }
      return starts;
    }
    let start = 0;
    for (const separator of text.matchAll(/\r?\n(?:[ \t]*\r?\n)+/g)) {
      if (text.slice(start, separator.index).trim()) starts.push(start);
      start = separator.index + separator[0].length;
    }
    if (text.slice(start).trim()) starts.push(start);
    return starts;
  }

  async select(
    query: string,
    passages: ReadonlyMap<string, PassageEntry>,
  ): Promise<ReadonlyMap<string, readonly TextSpan[]> | null> {
    const queryTerms = new Set(terms(query));
    if (!queryTerms.size) return null;

    const sections = new Map<string, { span: TextSpan; counts: Map<string, number>; length: number }[]>();
    const frequency = new Map<string, number>();
    let sectionCount = 0;
    let sectionTerms = 0;
    for (const [key, { ref, chunks }] of passages) {
      if (
        this.connectionIds &&
        (!isSource(ref) || !this.connectionIds.has(ref.connectionId))
      ) {
        continue;
      }
      const [chunk] = chunks;
      if (chunks.length !== 1 || chunk.startChar !== 0 || chunk.coversSource === false) {
        continue;
      }

      const text = chunk.text;
      const starts = this.sectionStarts(text);
      if (starts.length < 2) continue;
      if (starts[0] > 0 && text.slice(0, starts[0]).trim()) starts.unshift(0);

      sectionCount += starts.length;
      sections.set(
        key,
        starts.map((startChar, index) => {
          const span = { startChar, endChar: starts[index + 1] ?? text.length };
          const words = terms(text, span);
          sectionTerms += words.length;
          const counts = new Map<string, number>();
          for (const term of words) {
            if (queryTerms.has(term)) counts.set(term, (counts.get(term) ?? 0) + 1);
          }
          for (const term of counts.keys()) {
            frequency.set(term, (frequency.get(term) ?? 0) + 1);
          }
          return { span, counts, length: words.length };
        }),
      );
    }
    if (!frequency.size) return null;

    const weights = new Map(
      [...frequency].map(([term, count]) => [
        term,
        Math.log1p((sectionCount - count + 0.5) / (count + 0.5)),
      ]),
    );
    const averageLength = sectionTerms / sectionCount;
    const k1 = 1.5;
    const b = 0.75;
    const selected = allSpansOf(passages);
    for (const [key, candidates] of sections) {
      const ranked = candidates
        .filter(({ counts }) => counts.size)
        .map(({ span, counts, length }) => {
          const normalization = k1 * (1 - b + b * length / averageLength);
          const score = [...counts.keys()].sort().reduce((sum, term) => {
            const count = counts.get(term)!;
            const weight = weights.get(term)!;
            return sum + (this.scoring === "bm25"
              ? weight * count * (k1 + 1) / (count + normalization)
              : weight);
          }, 0);
          return { span, score };
        })
        .sort((left, right) => right.score - left.score)
        .slice(0, this.maxSections)
        .map(({ span }) => span);
      if (ranked.length) selected.set(key, ranked);
    }
    return selected;
  }
}

export class JsonFieldFilter implements PassageFilter {
  readonly connectionIds?: ReadonlySet<string>;
  constructor(
    readonly fields: readonly string[],
    options: { connectionIds?: readonly string[] } = {},
  ) {
    this.connectionIds = options.connectionIds
      ? new Set(options.connectionIds)
      : undefined;
  }

  async select(
    _query: string,
    passages: ReadonlyMap<string, PassageEntry>,
  ): Promise<ReadonlyMap<string, readonly TextSpan[]>> {
    const out = new Map<string, readonly TextSpan[]>();
    for (const [key, { ref, chunks }] of passages) {
      if (
        !isSource(ref) ||
        (this.connectionIds && !this.connectionIds.has(ref.connectionId))
      ) {
        out.set(
          key,
          chunks.map((c) => ({ startChar: c.startChar, endChar: c.endChar })),
        );
        continue;
      }
      if (chunks.length !== 1) continue;
      try {
        const found = jsonObjectFields(chunks[0].text, this.fields);
        const spans = [...found.values()].map(([, span]) => ({
          startChar: chunks[0].startChar + span.startChar,
          endChar: chunks[0].startChar + span.endChar,
        }));
        if (spans.length) out.set(key, mergeTextSpans(spans));
      } catch {
        // non-JSON source skipped
      }
    }
    return out;
  }
}

export class JsonFirstLineFilter implements PassageFilter {
  readonly allFields: readonly string[];
  readonly connectionIds?: ReadonlySet<string>;

  constructor(
    readonly field: string,
    options: {
      includeFields?: readonly string[];
      connectionIds?: readonly string[];
    } = {},
  ) {
    this.allFields = [...new Set([field, ...(options.includeFields ?? [])])];
    this.connectionIds = options.connectionIds
      ? new Set(options.connectionIds)
      : undefined;
  }

  async select(
    _query: string,
    passages: ReadonlyMap<string, PassageEntry>,
  ): Promise<ReadonlyMap<string, readonly TextSpan[]>> {
    const out = new Map<string, readonly TextSpan[]>();
    for (const [key, { ref, chunks }] of passages) {
      if (
        !isSource(ref) ||
        (this.connectionIds && !this.connectionIds.has(ref.connectionId))
      ) {
        out.set(
          key,
          chunks.map((c) => ({ startChar: c.startChar, endChar: c.endChar })),
        );
        continue;
      }
      if (chunks.length !== 1) continue;
      const text = chunks[0].text;
      try {
        const fields = jsonObjectFields(text, this.allFields);
        if (fields.size !== this.allFields.length) continue;
        const main = fields.get(this.field);
        if (!main || typeof main[0] !== "string") continue;
        const firstLine = main[0]
          .split(new RegExp("[" + CR + NL + "]"))[0]
          .trim();
        if (!firstLine) continue;
        const spans: TextSpan[] = [];
        for (const [name, [, span]] of fields) {
          if (name === this.field) {
            const rawField = text.slice(span.startChar, span.endChar);
            const colon = rawField.indexOf(":");
            const qStart = rawField.indexOf('"', colon + 1);
            const valStart = span.startChar + qStart + 1;
            const rawVal = text.slice(valStart, span.endChar - 1);
            const escRe = new RegExp(
              String.fromCharCode(92) + "(?:[nr]|u000[aAdD])",
            );
            const nlEsc = rawVal.search(escRe);
            const valEnd =
              nlEsc >= 0 ? valStart + nlEsc : span.endChar - 1;
            spans.push({
              startChar: chunks[0].startChar + valStart,
              endChar: chunks[0].startChar + valEnd,
            });
          } else {
            spans.push({
              startChar: chunks[0].startChar + span.startChar,
              endChar: chunks[0].startChar + span.endChar,
            });
          }
        }
        out.set(key, mergeTextSpans(spans));
      } catch {
        // skip
      }
    }
    return out;
  }
}

export interface LinkedPassageOptions {
  anchors?: number;
  links?: number;
  hops?: number;
  diversifyLinks?: boolean;
  rrfK?: number;
  diversifyAnchors?: boolean;
  diversifyLinkOrigins?: boolean;
  lineContextChars?: number;
  shortPassageChars?: number;
  shortContextMaxChars?: number;
  maxPathPassages?: number;
  pathScoreMaxChars?: number;
}

export class LinkedPassageFilter implements PassageFilter {
  readonly usesModel?: boolean;
  readonly anchors: number;
  readonly links: number;
  readonly hops: number;
  readonly diversifyAnchors: boolean;
  readonly diversifyLinks: boolean;
  readonly diversifyLinkOrigins: boolean;
  readonly features: PassageFeatures;
  readonly lineContextChars: number;
  readonly maxPathPassages?: number;
  readonly pathScoreMaxChars: number;

  constructor(
    options: LinkedPassageOptions = {},
    readonly deps: {
      anchorFilter?: PassageFilter;
      feedbackFilter?: PassageFilter;
      features?: PassageFeatures;
      linkScorer?: PairScorer;
      pathScorer?: PairScorer;
    } = {},
  ) {
    this.anchors = positive(options.anchors ?? 8);
    this.links = options.links ?? 16;
    this.hops = positive(options.hops ?? 1);
    this.diversifyAnchors = options.diversifyAnchors ?? false;
    this.diversifyLinks = options.diversifyLinks ?? false;
    this.diversifyLinkOrigins = options.diversifyLinkOrigins ?? false;
    this.lineContextChars = options.lineContextChars ?? 0;
    if (!Number.isSafeInteger(this.lineContextChars) || this.lineContextChars < 0) {
      throw new RangeError("Passage line context must be a nonnegative character limit");
    }
    this.maxPathPassages = options.maxPathPassages;
    this.pathScoreMaxChars = options.pathScoreMaxChars ?? 0;
    if ((deps.pathScorer !== undefined) !== (this.maxPathPassages !== undefined)) {
      throw new RangeError("Path scoring requires both a scorer and a passage budget");
    }
    if (this.maxPathPassages !== undefined && positive(this.maxPathPassages) > this.anchors + this.links) {
      throw new RangeError("Expected a path budget within the passage pool");
    }
    if (!Number.isSafeInteger(this.pathScoreMaxChars) || this.pathScoreMaxChars < 0 ||
        (this.pathScoreMaxChars > 0 && this.maxPathPassages === undefined)) {
      throw new RangeError("Expected a nonnegative path scoring text budget with a passage limit");
    }
    this.features = deps.features ?? new TermFeatures();
    this.usesModel =
      deps.linkScorer !== undefined ||
      deps.pathScorer !== undefined ||
      deps.anchorFilter?.usesModel ||
      deps.feedbackFilter?.usesModel;
  }

  async select(
    query: string,
    passages: ReadonlyMap<string, PassageEntry>,
  ): Promise<ReadonlyMap<string, readonly TextSpan[]> | null> {
    const queryTerms = this.features.extract(query);
    if (!queryTerms.size) return null;
    const units: {
      key: string;
      ref: Ref;
      span: TextSpan;
      tokens: Set<string>;
      text: string;
      chunk: PassageChunk;
    }[] = [];
    const frequency = new Map<string, number>();

    for (const [key, { ref, chunks }] of passages) {
      for (const chunk of chunks) {
        for (const local of linkedPassageRanges(chunk.text)) {
          const text = chunk.text.slice(local.startChar, local.endChar);
          const tokens = this.features.extract(text);
          if (!tokens.size) continue;
          units.push({
            key,
            ref,
            span: {
              startChar: chunk.startChar + local.startChar,
              endChar: chunk.startChar + local.endChar,
            },
            tokens,
            text,
            chunk,
          });
          for (const t of tokens) frequency.set(t, (frequency.get(t) ?? 0) + 1);
        }
      }
    }
    if (!units.length) return null;

    const weights = new Map<string, number>();
    for (const [t, n] of frequency) {
      weights.set(t, Math.log1p(units.length / n) ** 2);
    }

    const anchorScores = new Map<number, number>();
    units.forEach((u, i) => {
      let sum = 0;
      for (const t of u.tokens) {
        if (queryTerms.has(t)) sum += weights.get(t) ?? 0;
      }
      if (sum > 0) anchorScores.set(i, sum / Math.sqrt(u.tokens.size));
    });
    if (!anchorScores.size) return null;

    const pickDiverse = (
      scores: Map<number, number>,
      termWeights: ReadonlyMap<string, number>,
      quota: number,
      origins?: Map<number, number>,
    ) => {
      const covered = new Map<string, number>();
      const usedOrigins = new Map<number, number>();
      const ordered = [...scores.entries()].sort(
        (a, b) => b[1] - a[1] || a[0] - b[0],
      );
      const removed = new Set<number>();
      const chosen: number[] = [];
      const hasTermWeights = termWeights.size > 0;
      while (chosen.length < quota && removed.size < ordered.length) {
        let bestIdx = -1;
        let bestScore = -1;
        for (let pos = 0; pos < ordered.length; pos++) {
          const [i, raw] = ordered[pos];
          if (removed.has(i)) continue;
          if (raw <= bestScore) break;
          let score = raw;
          if (hasTermWeights) {
            let denom = 0;
            let disc = 0;
            for (const t of units[i].tokens) {
              const w = termWeights.get(t);
              if (w !== undefined && w > 0) {
                denom += w;
                disc += w / (1 + (covered.get(t) ?? 0));
              }
            }
            if (denom > 0) score *= disc / denom;
          }
          if (origins) {
            score /= 1 + (usedOrigins.get(origins.get(i) ?? i) ?? 0);
          }
          if (score > bestScore) {
            bestScore = score;
            bestIdx = i;
          }
        }
        if (bestIdx < 0) break;
        removed.add(bestIdx);
        chosen.push(bestIdx);
        if (hasTermWeights) {
          for (const t of units[bestIdx].tokens) {
            if (termWeights.has(t)) {
              covered.set(t, (covered.get(t) ?? 0) + 1);
            }
          }
        }
        if (origins) {
          const orig = origins.get(bestIdx) ?? bestIdx;
          usedOrigins.set(orig, (usedOrigins.get(orig) ?? 0) + 1);
        }
      }
      return chosen;
    };

    const queryWeights = new Map<string, number>();
    for (const t of queryTerms) {
      const w = weights.get(t);
      if (w !== undefined) queryWeights.set(t, w);
    }
    const anchors = this.diversifyAnchors
      ? pickDiverse(anchorScores, queryWeights, this.anchors)
      : [...anchorScores.entries()]
          .sort((a, b) => b[1] - a[1] || a[0] - b[0])
          .slice(0, this.anchors)
          .map(([i]) => i);

    let selected = new Set<number>(anchors);
    const seen = new Set(queryTerms);
    let frontier = new Map<number, number>(
      anchors.map((i) => [i, anchorScores.get(i) ?? 1]),
    );
    const origins = new Map<number, number>(anchors.map((i) => [i, i]));
    const parents = new Map<number, number>();
    const pathScorer = this.deps.pathScorer;
    let remainingLinks = this.links;

    for (let rounds = this.hops; rounds > 0 && remainingLinks > 0 && frontier.size; rounds--) {
      const linkTerms = new Map<string, { weight: number; origin: number; parent: number }>();
      for (const [idx, frontierScore] of frontier) {
        for (const t of units[idx].tokens) {
          if (seen.has(t)) continue;
          if ((frequency.get(t) ?? 0) <= 1) continue;
          const w = frontierScore * (weights.get(t) ?? 0);
          const cur = linkTerms.get(t);
          if (!cur || w > cur.weight) {
            linkTerms.set(t, { weight: w, origin: origins.get(idx) ?? idx, parent: idx });
          }
        }
      }
      for (const t of linkTerms.keys()) seen.add(t);
      if (!linkTerms.size) break;
      const related = new Map<number, number>();
      const candOrigin = new Map<number, number>();
      units.forEach((u, i) => {
        if (selected.has(i)) return;
        let sum = 0;
        let bestW = -1;
        let bestOrig = i;
        let bestParent = i;
        for (const t of u.tokens) {
          const info = linkTerms.get(t);
          if (info) {
            sum += info.weight;
            const earlierParent = this.diversifyLinkOrigins && info.origin !== bestOrig
              ? info.origin < bestOrig
              : info.parent < bestParent;
            if (info.weight > bestW || (pathScorer && info.weight === bestW && earlierParent)) {
              bestW = info.weight;
              bestOrig = info.origin;
              bestParent = info.parent;
            }
          }
        }
        if (sum > 0) {
          related.set(
            i,
            (sum * (1 + (anchorScores.get(i) ?? 0))) / Math.sqrt(u.tokens.size),
          );
          candOrigin.set(i, bestOrig);
          if (pathScorer) parents.set(i, bestParent);
        }
      });
      if (!related.size) break;
      const quota = Math.min(Math.ceil(remainingLinks / rounds), related.size);
      const bridgeWeights = this.diversifyLinks
        ? new Map([...linkTerms.entries()].map(([t, info]) => [t, info.weight]))
        : new Map<string, number>();
      const picked =
        this.diversifyLinks || this.diversifyLinkOrigins
          ? pickDiverse(
              related,
              bridgeWeights,
              quota,
              this.diversifyLinkOrigins ? candOrigin : undefined,
            )
          : [...related.entries()]
              .sort((a, b) => b[1] - a[1] || a[0] - b[0])
              .slice(0, quota)
              .map(([i]) => i);
      if (!picked.length) break;
      const topScore = related.get(picked[0]) || 1;
      const nextFrontier = new Map<number, number>();
      for (const i of picked) {
        selected.add(i);
        origins.set(i, candOrigin.get(i) ?? i);
        nextFrontier.set(i, (related.get(i) ?? 0) / topScore);
      }
      frontier = nextFrontier;
      remainingLinks -= picked.length;
    }

    if (pathScorer && this.maxPathPassages !== undefined && selected.size > this.maxPathPassages) {
      selected = await this.selectPaths(query, selected, parents, units, pathScorer, this.maxPathPassages);
    }

    const out = new Map<string, TextSpan[]>();
    for (const i of [...selected].sort((a, b) => a - b)) {
      const u = units[i];
      const list = out.get(u.key) ?? [];
      list.push(this.lineContextChars ? this.withLineContext(u.span, u.chunk) : u.span);
      out.set(u.key, list);
    }
    return out;
  }

  private withLineContext(span: TextSpan, chunk: PassageChunk): TextSpan {
    const localStart = span.startChar - chunk.startChar;
    const localEnd = span.endChar - chunk.startChar;
    const start = localStart > 0 ? chunk.text.lastIndexOf(NL, localStart - 1) + 1 : 0;
    const newline = chunk.text.indexOf(NL, localEnd);
    const end = newline === -1 ? chunk.text.length : newline;
    if (codePointLength(chunk.text.slice(start, end)) > this.lineContextChars) return span;
    return { startChar: chunk.startChar + start, endChar: chunk.startChar + end };
  }

  private async selectPaths(
    query: string,
    selected: ReadonlySet<number>,
    parents: ReadonlyMap<number, number>,
    units: readonly { text: string }[],
    scorer: PairScorer,
    limit: number,
  ): Promise<Set<number>> {
    const indices = [...selected];
    const paths = indices.map((index) => {
      const path = [index];
      for (let parent = parents.get(index); parent !== undefined; parent = parents.get(parent)) {
        path.push(parent);
      }
      return path.reverse();
    });
    const documents = paths.map((path, i) => {
      if (this.pathScoreMaxChars && path.length > 1) {
        const context = path.map((index) => units[index].text).join(NL);
        if (codePointLength(context) <= this.pathScoreMaxChars) return context;
      }
      return units[indices[i]].text;
    });
    const scores = await scorer.score(query, documents);
    if (scores.length !== indices.length || scores.some((score) => !Number.isFinite(score))) {
      throw new Error("Invalid path relevance scores");
    }
    const rank = scores.map((score, i) => ({ score, i })).sort((a, b) => b.score - a.score);
    const chosen = new Set<number>();
    for (const { i } of rank) {
      const additions = paths[i].filter((index) => !chosen.has(index));
      if (chosen.size + additions.length > limit) continue;
      for (const index of additions) chosen.add(index);
      if (chosen.size === limit) break;
    }
    return chosen;
  }
}

function preferQueryCoverage(
  query: string,
  texts: readonly string[],
  picked: number[],
  remaining: readonly number[],
): void {
  const queryTerms = new Set(terms(query));
  if (queryTerms.size === 0 || picked.length < 2) return;

  const tail = picked[picked.length - 1];
  const tailLength = codePointLength(texts[tail]);
  const inHead = new Set(picked.slice(0, -1).flatMap((index) => terms(texts[index])));
  const required = new Set(terms(texts[tail]).filter((term) =>
    queryTerms.has(term) && !inHead.has(term)
  ));
  const replacement = remaining.find((index) => {
    if (codePointLength(texts[index]) > tailLength) return false;
    const candidate = new Set(terms(texts[index]));
    return [...required].every((term) => candidate.has(term)) &&
      [...candidate].some((term) =>
        queryTerms.has(term) && !inHead.has(term) && !required.has(term)
      );
  });
  if (replacement !== undefined) picked[picked.length - 1] = replacement;
}

export interface CrossEncoderPassageOptions {
  maxPairs?: number;
  maxPassages?: number;
  overflowPrefilter?: boolean;
  timeoutSeconds?: number;
  minTopScore?: number;
  minScoreMargin?: number;
  maxCutoffScore?: number;
  expandBeforeChars?: number;
  expandAfterChars?: number;
  expandMinUnitChars?: number;
  improveQueryCoverage?: boolean;
}

export class CrossEncoderPassageFilter implements PassageFilter {
  readonly usesModel = true;
  readonly maxPairs: number;
  readonly maxPassages: number;
  readonly overflowPrefilter: boolean;
  readonly timeoutSeconds?: number;
  readonly minTopScore?: number;
  readonly minScoreMargin?: number;
  readonly maxCutoffScore?: number;
  readonly expandBeforeChars: number;
  readonly expandAfterChars: number;
  readonly expandMinUnitChars: number;
  readonly improveQueryCoverage: boolean;

  constructor(
    options: CrossEncoderPassageOptions,
    readonly scorer: PairScorer,
    readonly candidateFilter?: PassageFilter,
  ) {
    this.maxPairs = positive(options.maxPairs ?? 64);
    this.maxPassages = positive(options.maxPassages ?? 12);
    if (this.maxPassages > this.maxPairs) {
      throw RangeError("maxPassages cannot exceed maxPairs");
    }
    this.overflowPrefilter = options.overflowPrefilter ?? true;
    this.timeoutSeconds = options.timeoutSeconds;
    this.minTopScore = options.minTopScore;
    this.minScoreMargin = options.minScoreMargin;
    this.maxCutoffScore = options.maxCutoffScore;
    this.expandBeforeChars = options.expandBeforeChars ?? 0;
    this.expandAfterChars = options.expandAfterChars ?? 0;
    this.expandMinUnitChars = options.expandMinUnitChars ?? 0;
    this.improveQueryCoverage = options.improveQueryCoverage ?? false;
    if (typeof this.improveQueryCoverage !== "boolean") {
      throw new TypeError("Expected a boolean query coverage option");
    }
  }

  async select(
    query: string,
    passagesInput: ReadonlyMap<string, PassageEntry>,
  ): Promise<ReadonlyMap<string, readonly TextSpan[]> | null> {
    const approved = passagesInput;
    let passages = passagesInput;
    if (this.candidateFilter) {
      const narrowed = await this.candidateFilter.select(query, passagesInput);
      if (!narrowed) return null;
      const sliced = new Map<string, PassageEntry>();
      for (const [key, spans] of narrowed) {
        const entry = passagesInput.get(key);
        if (!entry) throw Error("Candidate filter selected unoffered reference");
        const parts: PassageChunk[] = [];
        for (const span of spans) {
          const match = entry.chunks.find(
            (c) => c.startChar <= span.startChar && span.endChar <= c.endChar,
          );
          if (!match || span.startChar >= span.endChar) {
            throw Error("Candidate filter returned out-of-bounds span");
          }
          const offset = span.startChar - match.startChar;
          const len = span.endChar - span.startChar;
          parts.push({
            startChar: span.startChar,
            endChar: span.endChar,
            text: match.text.slice(offset, offset + len),
            speaker: match.speaker,
            sourceChars: match.sourceChars,
          });
        }
        if (parts.length) sliced.set(key, { ref: entry.ref, chunks: parts });
      }
      passages = sliced;
    }

    let units: { key: string; ref: Ref; chunk: PassageChunk }[] = [];
    for (const [key, entry] of passages) {
      for (const chunk of entry.chunks) {
        units.push({ key, ref: entry.ref, chunk });
      }
    }
    if (
      units.length <= this.maxPassages ||
      (units.length > this.maxPairs && !this.overflowPrefilter)
    ) {
      return null;
    }

    if (units.length > this.maxPairs) {
      const lexical = inverseFrequencyQueryScores(
        query,
        units.map((u) => u.chunk.text),
      );
      if (!lexical.some((v) => v > 0)) return null;
      const half = Math.ceil(this.maxPairs / 2);
      const anchors = lexical
        .map((v, i) => ({ v, i }))
        .filter((x) => x.v > 0)
        .sort((a, b) => b.v - a.v)
        .slice(0, half)
        .map((x) => x.i);
      const offered = new Set<number>(anchors);
      for (let i = 0; i < units.length && offered.size < this.maxPairs; i++) {
        offered.add(i);
      }
      units = [...offered].sort((a, b) => a - b).map((i) => units[i]);
    }

    const texts = units.map((u) => u.chunk.text);
    const scores = await this.scorer.score(query, texts);
    if (scores.length !== units.length || scores.some((s) => !Number.isFinite(s))) {
      throw Error("Invalid passage pair scores");
    }
    const topScore = Math.max(...scores);
    if (this.minTopScore !== undefined && topScore < this.minTopScore) return null;
    if (
      this.minScoreMargin !== undefined &&
      topScore - median(scores) < this.minScoreMargin
    ) {
      return null;
    }

    const ranked = scores
      .map((s, i) => ({ s, i }))
      .sort((a, b) => b.s - a.s)
      .map((x) => x.i);
    const picked = ranked.slice(0, this.maxPassages);
    if (
      this.maxCutoffScore !== undefined &&
      scores[picked[picked.length - 1]] > this.maxCutoffScore
    ) {
      return null;
    }

    if (this.improveQueryCoverage) {
      preferQueryCoverage(query, texts, picked, ranked.slice(this.maxPassages));
    }
    const sortedUnitLens = units
      .map((u) => u.chunk.text.length)
      .sort((a, b) => a - b);
    const p75UnitLen = sortedUnitLens.length
      ? sortedUnitLens[Math.floor((sortedUnitLens.length - 1) * 0.75)]
      : 0;
    const expand =
      (this.expandBeforeChars > 0 || this.expandAfterChars > 0) &&
      (this.expandMinUnitChars === 0 || p75UnitLen >= this.expandMinUnitChars);

    const chosen = new Map<string, TextSpan[]>();
    for (const idx of [...picked].sort((a, b) => a - b)) {
      const { key, chunk } = units[idx];
      let start = chunk.startChar;
      let end = chunk.endChar;
      if (expand) {
        const parent = approved
          .get(key)
          ?.chunks.find((p) => p.startChar <= start && end <= p.endChar);
        if (parent) {
          start = Math.max(parent.startChar, start - this.expandBeforeChars);
          end = Math.min(parent.endChar, end + this.expandAfterChars);
        }
      }
      const list = chosen.get(key) ?? [];
      list.push({ startChar: start, endChar: end });
      chosen.set(key, list);
    }

    const out = new Map<string, readonly TextSpan[]>();
    for (const [key, spans] of chosen) {
      out.set(key, expand ? mergeTextSpans(spans) : spans);
    }
    return out;
  }
}

export class ModelPassageFilter implements PassageFilter {
  readonly usesModel = true;
  readonly maxChars: number;
  readonly maxBatches: number;

  constructor(
    readonly model: Model,
    options: { maxChars?: number; maxBatches?: number } = {},
  ) {
    this.maxChars = positive(options.maxChars ?? 16000);
    this.maxBatches = positive(options.maxBatches ?? 1);
  }

  async select(
    query: string,
    passages: ReadonlyMap<string, PassageEntry>,
  ): Promise<ReadonlyMap<string, readonly TextSpan[]> | null> {
    const units: { key: string; chunk: PassageChunk }[] = [];
    let total = 0;
    for (const [key, entry] of passages) {
      for (const chunk of entry.chunks) {
        units.push({ key, chunk });
        total += chunk.text.length;
      }
    }
    if (!units.length || total > this.maxChars * this.maxBatches) return null;
    const out = await callModelJson(
      this.model,
      "Select passage IDs relevant to the query. Return JSON {ids: number[]}.",
      JSON.stringify({
        query,
        passages: units.map((u, id) => ({ id, text: u.chunk.text })),
      }),
      {
        type: "object",
        properties: { ids: { type: "array", items: { type: "integer" } } },
        required: ["ids"],
      },
    );
    if (!out || typeof out !== "object" || Array.isArray(out) || !Array.isArray(out.ids)) {
      return null;
    }
    const chosen = new Map<string, TextSpan[]>();
    for (const id of out.ids) {
      if (typeof id === "number" && Number.isInteger(id) && id >= 0 && id < units.length) {
        const u = units[id];
        const list = chosen.get(u.key) ?? [];
        list.push({ startChar: u.chunk.startChar, endChar: u.chunk.endChar });
        chosen.set(u.key, list);
      }
    }
    return chosen;
  }
}

export class SupportingPassageFilter implements PassageFilter {
  readonly usesModel?: boolean;
  readonly extraPerAnchor: number;
  readonly features: PassageFeatures;

  constructor(
    readonly anchorFilter: PassageFilter,
    options: {
      extraPerAnchor?: number;
      features?: PassageFeatures;
      reviewFilter?: PassageFilter;
    } = {},
  ) {
    this.extraPerAnchor = positive(options.extraPerAnchor ?? 1);
    this.features = options.features ?? new TermFeatures();
    this.usesModel =
      anchorFilter.usesModel || options.reviewFilter?.usesModel;
  }

  async select(
    query: string,
    passages: ReadonlyMap<string, PassageEntry>,
  ): Promise<ReadonlyMap<string, readonly TextSpan[]> | null> {
    const selected = await this.anchorFilter.select(query, passages);
    if (!selected || !selected.size) return selected;
    const units: {
      key: string;
      span: TextSpan;
      tokens: Set<string>;
      anchor: boolean;
    }[] = [];
    for (const [key, entry] of passages) {
      const sel = selected.get(key) ?? [];
      for (const c of entry.chunks) {
        const span = { startChar: c.startChar, endChar: c.endChar };
        const anchor = sel.some(
          (s) => s.startChar === span.startChar && s.endChar === span.endChar,
        );
        units.push({ key, span, tokens: this.features.extract(c.text), anchor });
      }
    }
    const qTerms = this.features.extract(query);
    const links = new Set<string>();
    let anchorCount = 0;
    for (const u of units) {
      if (u.anchor) {
        anchorCount++;
        for (const t of u.tokens) if (!qTerms.has(t)) links.add(t);
      }
    }
    const extra = units
      .map((u, i) => {
        if (u.anchor) return { i, score: -1 };
        let overlap = 0;
        for (const t of u.tokens) if (links.has(t)) overlap++;
        return { i, score: overlap / Math.sqrt(Math.max(1, u.tokens.size)) };
      })
      .filter((x) => x.score > 0)
      .sort((a, b) => b.score - a.score)
      .slice(0, anchorCount * this.extraPerAnchor)
      .map((x) => x.i);
    const chosen = new Map<string, TextSpan[]>();
    for (const [key, spans] of selected) chosen.set(key, [...spans]);
    for (const i of extra) {
      const u = units[i];
      const list = chosen.get(u.key) ?? [];
      list.push(u.span);
      chosen.set(u.key, list);
    }
    const out = new Map<string, readonly TextSpan[]>();
    for (const [key, spans] of chosen) out.set(key, mergeTextSpans(spans));
    return out;
  }
}

export class SessionOrderedFilter implements PassageFilter {
  readonly usesModel?: boolean;

  constructor(
    readonly store: SQLiteSemanticStore,
    readonly delegate: PassageFilter,
    readonly context: "none" | "neighbors" | "session" = "none",
  ) {
    this.usesModel = delegate.usesModel;
  }

  async select(
    query: string,
    passages: ReadonlyMap<string, PassageEntry>,
  ): Promise<ReadonlyMap<string, readonly TextSpan[]> | null> {
    const selected = await this.delegate.select(query, passages);
    if (!selected || !selected.size || this.context === "none") return selected;
    const positions = new Map<string, { sessionKey: string; ordinal: number }>();
    for (const [key, { ref }] of passages) {
      if (!isSource(ref)) continue;
      const row = this.store.get(ref);
      const loc =
        row && isSource(row.ref) && !row.withdrawn
          ? sessionLocator(ref, (row as Source).locator ?? {})
          : null;
      if (loc && loc.ordinal !== null) {
        positions.set(key, { sessionKey: loc.sessionKey, ordinal: loc.ordinal });
      }
    }
    const anchorSessions = new Set<string>();
    const neighborTargets = new Set<string>();
    for (const key of selected.keys()) {
      const pos = positions.get(key);
      if (!pos) continue;
      anchorSessions.add(pos.sessionKey);
      neighborTargets.add(`${pos.sessionKey}#${pos.ordinal - 1}`);
      neighborTargets.add(`${pos.sessionKey}#${pos.ordinal + 1}`);
    }
    const out = new Map<string, readonly TextSpan[]>(selected);
    for (const [key, entry] of passages) {
      if (out.has(key)) continue;
      const pos = positions.get(key);
      if (!pos) continue;
      const keep =
        this.context === "session"
          ? anchorSessions.has(pos.sessionKey)
          : neighborTargets.has(`${pos.sessionKey}#${pos.ordinal}`);
      if (keep) {
        out.set(
          key,
          entry.chunks.map((c) => ({ startChar: c.startChar, endChar: c.endChar })),
        );
      }
    }
    return out;
  }
}

export class TransitionOverlapFilter implements PassageFilter {
  constructor(
    readonly store: SQLiteSemanticStore,
    readonly field = "state",
  ) {}

  async select(
    query: string,
    passages: ReadonlyMap<string, PassageEntry>,
  ): Promise<ReadonlyMap<string, readonly TextSpan[]> | null> {
    const qTerms = new Set(terms(query));
    if (!qTerms.size) return null;
    const out = new Map<string, readonly TextSpan[]>();
    for (const [key, entry] of passages) {
      const row = isSource(entry.ref) ? this.store.get(entry.ref) : undefined;
      const marker =
        row && isSource(row.ref) ? (row as Source).locator?.[this.field] : undefined;
      if (typeof marker === "string" && terms(marker).some((t) => qTerms.has(t))) {
        out.set(
          key,
          entry.chunks.map((c) => ({ startChar: c.startChar, endChar: c.endChar })),
        );
      } else if (
        entry.chunks.some((c) => terms(c.text).some((t) => qTerms.has(t)))
      ) {
        out.set(
          key,
          entry.chunks.map((c) => ({ startChar: c.startChar, endChar: c.endChar })),
        );
      }
    }
    return out.size ? out : null;
  }
}

export function passagesFromEvidence(
  items: readonly { ref: Ref; text: string; speaker: string; spans?: readonly TextSpan[] }[],
  sourceLengths?: ReadonlyMap<string, number>,
): Map<string, PassageEntry> {
  const out = new Map<string, PassageEntry>();
  for (const item of items) {
    const key = refKey(item.ref);
    const projected = item.spans?.length ? item.spans : undefined;
    const spans = projected ?? [{ startChar: 0, endChar: item.text.length }];
    const sourceChars = sourceLengths?.get(key) ?? (projected ? undefined : item.text.length);
    let textStart = 0;
    const chunks = spans.map((span) => {
      const textEnd = textStart + span.endChar - span.startChar;
      const text = item.text.slice(textStart, textEnd);
      textStart = textEnd + SPAN_SEPARATOR.length;
      return { ...span, text, coversSource: !projected, sourceChars, speaker: item.speaker };
    });
    out.set(key, { ref: item.ref, chunks });
  }
  return out;
}


export class SourceFallbackPassageFilter implements PassageFilter {
  readonly usesModel: boolean;

  constructor(
    readonly primary: PassageFilter,
    readonly fallback: PassageFilter,
  ) {
    this.usesModel = Boolean(primary.usesModel || fallback.usesModel);
  }

  async select(query: string, passages: ReadonlyMap<string, PassageEntry>) {
    const primary = await this.primary.select(query, passages);
    if (!primary?.size) return this.fallback.select(query, passages);

    const available = allSpansOf(passages);
    const narrowed = new Map<string, readonly TextSpan[]>();
    for (const [key, spans] of primary) {
      if (!passages.has(key)) throw Error("Primary filter selected an unoffered reference");
      if (!spans.length) continue;
      const original = mergeTextSpans(available.get(key) ?? []);
      const selected = mergeTextSpans(spans);
      if (spans.some(({ startChar, endChar }) =>
        !Number.isSafeInteger(startChar) || !Number.isSafeInteger(endChar) || startChar >= endChar,
      ) || selected.some(({ startChar, endChar }) =>
        !original.some((span) => span.startChar <= startChar && endChar <= span.endChar),
      )) {
        throw RangeError("Primary filter selected text outside the offered passages");
      }
      if (original.length !== selected.length || original.some((span, index) =>
        span.startChar !== selected[index].startChar || span.endChar !== selected[index].endChar,
      )) {
        narrowed.set(key, spans);
      }
    }
    if (!narrowed.size) return this.fallback.select(query, passages);

    const remaining = new Map([...passages].filter(([key]) => !narrowed.has(key)));
    const fallback = remaining.size ? await this.fallback.select(query, remaining) : null;
    for (const key of fallback?.keys() ?? []) {
      if (!remaining.has(key)) throw Error("Fallback filter selected an unoffered reference");
    }
    const out = new Map<string, readonly TextSpan[]>();
    for (const key of passages.keys()) {
      const spans = narrowed.get(key) ?? (fallback ? fallback.get(key) : available.get(key));
      if (spans?.length) out.set(key, spans);
    }
    return out;
  }
}
