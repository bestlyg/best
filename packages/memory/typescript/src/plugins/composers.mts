import type { FactPathPlan } from "../facts.mjs";
import type { FactResolver } from "../ports.mjs";
import type { Candidate, CandidateFusion } from "../fusion.mjs";
import { ReciprocalRankFusion } from "../fusion.mjs";
import type { Chunker } from "../chunking.mjs";
import {
  type Evidence,
  type RecallRequest,
  type Ref,
  type SourceRef,
  type TextSpan,
  isSource,
  positive,
  refKey,
  unique,
} from "../models.mjs";
import type {
  CompositionPolicy,
  EmbeddingModel,
  EvidenceComposer,
  EvidenceExpander,
  ExcerptLocator,
  LexicalLocator,
  ObservationApplicability,
  OverflowStrategy,
  PairScorer,
  PassageChunk,
  PassageFilter,
  PassageMeter,
  Ranker,
  RecallPlanner,
  RecallRouting,
  Retriever,
  SpanContext,
  SpanSelector,
  SpaceProcessor,
  VectorIndex,
} from "../ports.mjs";
import { recallStage } from "../recall-diagnostics.mjs";
import type { SQLiteSemanticStore } from "../storage.mjs";
import {
  SPAN_SEPARATOR,
  codePointBoundaries,
  codePointLength,
  jsonObjectFields,
  mergeTextSpans,
  padTextSpan,
  projectSpans,
  terms,
  uniqueQuoteSpan,
  utf16Span,
} from "../text.mjs";
import { sessionLocator } from "./common.mjs";
import { passagesFromEvidence } from "./passages.mjs";
import {
  BudgetRanker,
  QueryExcerpt,
  SourceProjectionRanker,
  TermWindowLocator,
  uniqueEvidence,
} from "./retrieval-base.mjs";

const NL = String.fromCharCode(10);

/* -------------------------------------------------------------------------- */
/*                             Overflow Excerpt                               */
/* -------------------------------------------------------------------------- */

export class OverflowExcerpt implements OverflowStrategy {
  readonly maxChars: number;
  readonly headerChars: number;

  constructor(
    readonly locator: ExcerptLocator = new QueryExcerpt(),
    options: { maxChars?: number; headerChars?: number } = {},
  ) {
    this.maxChars = positive(options.maxChars ?? 2048);
    this.headerChars = options.headerChars ?? 0;
  }

  excerptItem(request: RecallRequest, item: Evidence): TextSpan[] {
    const len = item.text.length;
    const cost = request.cost(item, 0);
    if (cost <= request.budget) return [];
    const width = Math.min(this.maxChars, request.budget - (cost - len));
    if (width <= 0) return [];
    const head =
      this.headerChars > 0
        ? item.text.slice(0, this.headerChars + 1).indexOf(NL)
        : -1;
    const reserve =
      head > 0 && item.text.slice(0, head).trim()
        ? head + SPAN_SEPARATOR.length
        : 0;
    const body = reserve < width ? width - reserve : width;
    const start = this.locator.start(item.text, request.query, body, [
      { startChar: 0, endChar: len },
    ]);
    const win = { startChar: start, endChar: Math.min(len, start + body) };
    if (body === width) return [win];
    if (start <= head) return [{ startChar: 0, endChar: width }];
    return [{ startChar: 0, endChar: head }, win];
  }

  excerpt(
    query: string,
    item: Evidence,
    available: number,
  ): Evidence | undefined {
    const width = Math.min(this.maxChars, available);
    if (width <= 0) return undefined;
    const start = this.locator.start(item.text, query, width);
    const excerpt = projectSpans(item, [
      { startChar: start, endChar: Math.min(item.text.length, start + width) },
    ]);
    return excerpt.text ? excerpt : undefined;
  }
}

/* -------------------------------------------------------------------------- */
/*                              Budget Composer                               */
/* -------------------------------------------------------------------------- */

export interface CompositionOptions {
  coverage?: boolean;
  timeline?: boolean;
  layerLimits?: Readonly<Record<string, number>>;
  balanceLayers?: boolean;
  coverageByInterval?: boolean;
  countDerivedAsOriginalCoverage?: boolean;
  fitMinChars?: number;
  coverageExemptLayers?: readonly string[];
  sourceLimit?: number;
  sourceSpeakerBudgetPercent?: Readonly<Record<string, number>>;
  remainderWindowChars?: number;
  remainderLimit?: number;
  remainderIncludeProjected?: boolean;
}

function locateBudgetWindow(
  locator: LexicalLocator,
  text: string,
  weights: ReadonlyMap<string, number>,
  width: number,
): TextSpan | undefined {
  const spans = locator.locate(text, weights, { width, overlap: 0, limit: 1 });
  const [span] = spans;
  if (!span) return;
  if (spans.length !== 1 || !Number.isSafeInteger(span.startChar) ||
      !Number.isSafeInteger(span.endChar) || span.startChar < 0 ||
      span.endChar > text.length || span.endChar <= span.startChar ||
      span.endChar - span.startChar > width) {
    throw new RangeError("Invalid budget excerpt window");
  }
  const splitsCharacter = (offset: number) =>
    /^[\uD800-\uDBFF]$/u.test(text.charAt(offset - 1)) &&
    /^[\uDC00-\uDFFF]$/u.test(text.charAt(offset));
  const startChar = span.startChar + Number(splitsCharacter(span.startChar));
  const endChar = span.endChar - Number(splitsCharacter(span.endChar));
  return startChar < endChar ? { startChar, endChar } : undefined;
}

function fitSourceWindow(
  locator: LexicalLocator,
  item: Evidence,
  weights: ReadonlyMap<string, number>,
  width: number,
  minimum: number,
): Evidence | undefined {
  if (!isSource(item.ref) || item.deliveryGroup?.length || width < minimum) return;
  const chunks = passagesFromEvidence([item]).get(refKey(item.ref))!.chunks;
  let offset = 0;
  let best: TextSpan | undefined;
  let bestScore = 0;
  let bestLength = 0;
  for (const chunk of chunks) {
    const size = chunk.text.length;
    const windowWidth = Math.min(width, size);
    const window = windowWidth >= minimum
      ? locateBudgetWindow(locator, chunk.text, weights, windowWidth)
      : undefined;
    if (window && window.endChar - window.startChar >= minimum) {
      let score = 0;
      for (const term of new Set(terms(chunk.text, window))) score += weights.get(term) ?? 0;
      const length = window.endChar - window.startChar;
      if (score > 0 && (score > bestScore || (score === bestScore && length > bestLength))) {
        best = { startChar: offset + window.startChar, endChar: offset + window.endChar };
        bestScore = score;
        bestLength = length;
      }
    }
    offset += size + SPAN_SEPARATOR.length;
  }
  return best ? projectSpans(item, [best]) : undefined;
}

export class BudgetComposer implements EvidenceComposer {
  readonly locator?: LexicalLocator;
  readonly exemptLayers: ReadonlySet<string>;

  constructor(
    readonly options: CompositionOptions = {},
    locator?: LexicalLocator,
  ) {
    this.exemptLayers = new Set(options.coverageExemptLayers ?? []);
    if (![options.fitMinChars ?? 0, options.remainderWindowChars ?? 0]
      .every((width) => Number.isSafeInteger(width) && width >= 0)) {
      throw new RangeError("Budget excerpt lengths must be nonnegative integers");
    }
    positive(options.remainderLimit ?? 2);
    if (options.fitMinChars || options.remainderWindowChars) {
      if (options.timeline) throw new RangeError("Budget excerpts require incremental budgeting");
      this.locator = locator ?? new TermWindowLocator();
    }
  }

  async compose(
    request: RecallRequest,
    ranked: readonly Evidence[],
  ): Promise<Evidence[]> {
    const selected: Evidence[] = [];
    const layerCounts = new Map<string, number>();
    const speakerSpent = new Map<string, number>();
    const coveredSources = new Set<string>();
    let sourceCount = 0;
    let remaining = request.budget;
    const deferred: Evidence[] = [];

    const layerLimits = this.options.layerLimits ?? {};
    const speakerCaps = this.options.sourceSpeakerBudgetPercent ?? {};
    const locator = this.locator;
    const weights = new Map((locator ? terms(request.query) : []).map((term) => [term, 1]));
    const fit = this.options.fitMinChars ?? 0;
    const remainderWidth = this.options.remainderWindowChars ?? 0;
    const rejected: { item: Evidence; rank: number }[] = [];

    const tryTake = (item: Evidence, rank: number, pass: number): boolean => {
      if (selected.length >= request.limit) {
        request.composition?.(
          {
            rank,
            layer: item.layer ?? null,
            selectionPass: pass,
            reason: "item_limit",
            remaining,
          },
          item.ref,
        );
        return false;
      }
      const layer = item.layer ?? "source";
      if (
        Object.hasOwn(layerLimits, layer) &&
        (layerCounts.get(layer) ?? 0) >= layerLimits[layer]
      ) {
        request.composition?.(
          {
            rank,
            layer: item.layer ?? null,
            selectionPass: pass,
            reason: "layer_limit",
            remaining,
          },
          item.ref,
        );
        return false;
      }
      if (
        isSource(item.ref) &&
        this.options.sourceLimit !== undefined &&
        sourceCount >= this.options.sourceLimit
      ) {
        request.composition?.(
          {
            rank,
            layer: null,
            selectionPass: pass,
            reason: "layer_limit",
            remaining,
          },
          item.ref,
        );
        return false;
      }
      let cost = request.cost(item, selected.length);
      const speakerRemaining = isSource(item.ref) && Object.hasOwn(speakerCaps, item.speaker)
        ? Math.floor((request.budget * speakerCaps[item.speaker]) / 100) - (speakerSpent.get(item.speaker) ?? 0)
        : Infinity;
      if (cost > speakerRemaining) {
        request.composition?.(
          {
            rank,
            layer: null,
            selectionPass: pass,
            reason: "source_speaker_budget",
            remaining,
            cost,
          },
          item.ref,
        );
        return false;
      }
      if (cost > remaining && pass < 3 && locator && fit && weights.size) {
        const width = remaining - (cost - item.text.length);
        const minimum = Math.max(fit, Math.ceil(item.text.length / 2));
        const window = fitSourceWindow(locator, item, weights, width, minimum);
        if (window) {
          const actual = request.cost(window, selected.length);
          if (actual <= remaining && actual <= speakerRemaining) {
            item = window;
            cost = actual;
          }
        }
      }
      if (cost > remaining) {
        if (pass < 3 && remainderWidth && isSource(item.ref) &&
            (!item.spans?.length || this.options.remainderIncludeProjected) &&
            !item.deliveryGroup?.length && item.text.length > remainderWidth) {
          rejected.push({ item, rank });
        }
        request.composition?.(
          {
            rank,
            layer: item.layer ?? null,
            selectionPass: pass,
            reason: "character_budget",
            remaining,
            cost,
          },
          item.ref,
        );
        return false;
      }
      selected.push(item);
      remaining -= cost;
      layerCounts.set(layer, (layerCounts.get(layer) ?? 0) + 1);
      if (isSource(item.ref)) {
        sourceCount++;
        speakerSpent.set(
          item.speaker,
          (speakerSpent.get(item.speaker) ?? 0) + cost,
        );
        coveredSources.add(refKey(item.ref));
      } else if (
        this.options.countDerivedAsOriginalCoverage !== false &&
        !this.exemptLayers.has(layer)
      ) {
        for (const s of item.sources) coveredSources.add(refKey(s));
      }
      request.composition?.(
        {
          rank,
          layer: item.layer ?? null,
          selectionPass: pass,
          reason: "selected",
          remaining,
          cost,
          delivered: true,
        },
        item.ref,
      );
      return true;
    };

    for (const [rank, item] of ranked.entries()) {
      if (selected.length >= request.limit) break;
      const layer = item.layer ?? "source";
      const isCovered =
        this.options.coverage &&
        !this.exemptLayers.has(layer) &&
        item.sources.length > 0 &&
        item.sources.every((s) => coveredSources.has(refKey(s)));
      if (isCovered) {
        deferred.push(item);
        request.composition?.(
          {
            rank,
            layer: item.layer ?? null,
            selectionPass: 1,
            reason: "source_deferred",
            remaining,
          },
          item.ref,
        );
        continue;
      }
      tryTake(item, rank, 1);
    }

    if (deferred.length && selected.length < request.limit && remaining > 0) {
      for (const [i, item] of deferred.entries()) {
        if (selected.length >= request.limit || remaining <= 0) break;
        tryTake(item, i, 2);
      }
    }

    if (locator && remainderWidth && weights.size) {
      let slots = this.options.remainderLimit ?? 2;
      for (const { item, rank } of rejected) {
        if (!slots || remaining < remainderWidth || selected.length >= request.limit) break;
        let window: Evidence | undefined;
        if (item.spans?.length) {
          window = fitSourceWindow(locator, item, weights, remainderWidth, 1);
        } else {
          const span = locateBudgetWindow(locator, item.text, weights, remainderWidth);
          if (span) window = projectSpans(item, [span]);
        }
        if (window && tryTake(window, rank, 3)) slots--;
      }
    }

    if (this.options.timeline) {
      selected.sort((a, b) => {
        if (!a.occurredAt && !b.occurredAt) return 0;
        if (!a.occurredAt) return 1;
        if (!b.occurredAt) return -1;
        return Date.parse(a.occurredAt) - Date.parse(b.occurredAt);
      });
    }
    return selected;
  }
}

/* -------------------------------------------------------------------------- */
/*                           Unified v2 Composers                             */
/* -------------------------------------------------------------------------- */

export class SourceProjectionComposer implements EvidenceComposer {
  constructor(
    readonly ranker: SourceProjectionRanker,
    readonly delegate: EvidenceComposer,
    readonly options: {
      retainDerived?: boolean;
      restoreSourceRank?: boolean;
      globalLineageRank?: boolean;
    } = {},
  ) {}

  async compose(
    request: RecallRequest,
    ranked: readonly Evidence[],
  ): Promise<Evidence[]> {
    const projected = this.ranker.projectOrdered(ranked, {
      retainDerived: this.options.retainDerived ?? false,
      globalLineageRank: this.options.globalLineageRank,
      uncoveredCitations: request.uncoveredCitations,
    });
    const selected = [...(await this.delegate.compose(request, projected))];
    if (!this.options.restoreSourceRank) return selected;
    const rankOf = new Map<string, number>();
    ranked.forEach((item, idx) => rankOf.set(refKey(item.ref), idx));
    const sourceIndices: number[] = [];
    const sourceItems: Evidence[] = [];
    selected.forEach((item, idx) => {
      if (isSource(item.ref)) {
        sourceIndices.push(idx);
        sourceItems.push(item);
      }
    });
    sourceItems.sort(
      (a, b) =>
        (rankOf.get(refKey(a.ref)) ?? Number.MAX_SAFE_INTEGER) -
        (rankOf.get(refKey(b.ref)) ?? Number.MAX_SAFE_INTEGER),
    );
    const out = [...selected];
    sourceIndices.forEach((slot, i) => {
      out[slot] = sourceItems[i];
    });
    return out;
  }
}

function sessionOrderRefs(
  refs: readonly Ref[],
  locators: ReadonlyMap<string, Record<string, unknown>>,
  options: { groupAdjacent?: boolean; movable?: ReadonlySet<string> } = {},
): { ordered: Ref[]; positions: Map<string, { sessionKey: string; ordinal: number }> } {
  const out = [...refs];
  const positions = new Map<string, { sessionKey: string; ordinal: number }>();
  const groups = new Map<string, { ordinal: number; index: number }[]>();
  const incomplete = new Set<string>();

  refs.forEach((ref, index) => {
    if (!isSource(ref)) return;
    const loc = locators.get(refKey(ref));
    if (!loc) return;
    const parsed = sessionLocator(ref, loc as Record<string, never>);
    if (!parsed) return;
    if (parsed.ordinal === null) {
      incomplete.add(parsed.sessionKey);
    } else {
      const list = groups.get(parsed.sessionKey) ?? [];
      list.push({ ordinal: parsed.ordinal, index });
      groups.set(parsed.sessionKey, list);
    }
  });

  const blocks = new Map<number, Ref[]>();
  for (const [sessionKey, rawGroup] of groups) {
    const ordinals = new Set(rawGroup.map((g) => g.ordinal));
    if (incomplete.has(sessionKey) || ordinals.size !== rawGroup.length) continue;
    for (const { ordinal, index } of rawGroup) {
      positions.set(refKey(refs[index]), { sessionKey, ordinal });
    }
    const group = options.movable
      ? rawGroup.filter((g) => options.movable!.has(refKey(refs[g.index])))
      : rawGroup;
    if (options.groupAdjacent) {
      const sorted = [...group].sort((a, b) => a.ordinal - b.ordinal);
      let runStart = 0;
      while (runStart < sorted.length) {
        let runEnd = runStart + 1;
        while (
          runEnd < sorted.length &&
          sorted[runEnd].ordinal === sorted[runEnd - 1].ordinal + 1
        ) {
          runEnd++;
        }
        const indices = sorted.slice(runStart, runEnd).map((g) => g.index);
        if (indices.length > 1) {
          for (const idx of indices) blocks.set(idx, []);
          blocks.set(
            Math.min(...indices),
            indices.map((idx) => refs[idx]),
          );
        }
        runStart = runEnd;
      }
    } else {
      const sorted = [...group].sort((a, b) => a.ordinal - b.ordinal);
      const orderedRefs = sorted.map((g) => refs[g.index]);
      group.forEach(({ index }, i) => {
        out[index] = orderedRefs[i];
      });
    }
  }

  if (blocks.size) {
    const collapsed: Ref[] = [];
    out.forEach((ref, i) => {
      const b = blocks.get(i);
      if (b) collapsed.push(...b);
      else collapsed.push(ref);
    });
    return { ordered: collapsed, positions };
  }
  return { ordered: out, positions };
}

export class SessionComposer implements EvidenceComposer {
  constructor(
    readonly store: SQLiteSemanticStore,
    readonly delegate: EvidenceComposer,
    readonly options: {
      groupAdjacent?: boolean;
      orderByTime?: boolean;
      projectedSourcesOnly?: boolean;
    } = {},
  ) {
    if (options.groupAdjacent && options.orderByTime) {
      throw Error("Choose contiguous session grouping or chronological ordering");
    }
    if (options.groupAdjacent && options.projectedSourcesOnly) {
      throw Error(
        "Contiguous session grouping cannot preserve unprojected positions",
      );
    }
  }

  async compose(
    request: RecallRequest,
    ranked: readonly Evidence[],
  ): Promise<Evidence[]> {
    const selected = [...(await this.delegate.compose(request, ranked))];
    if (selected.length < 2) return selected;
    const byKey = new Map(selected.map((item) => [refKey(item.ref), item]));
    const refs = selected.map((item) => item.ref);
    const movable = this.options.projectedSourcesOnly
      ? new Set(
          selected
            .filter(
              (item) =>
                !item.deliveryGroup?.length &&
                isSource(item.ref) &&
                Boolean(item.spans?.length),
            )
            .map((item) => refKey(item.ref)),
        )
      : undefined;
    if (movable && movable.size < 2) return selected;

    const locators = this.store.sourceLocators(
      request.access,
      refs.filter(isSource),
    );
    let { ordered: nextRefs } = sessionOrderRefs(refs, locators, {
      groupAdjacent: this.options.groupAdjacent,
      movable,
    });
    if (this.options.orderByTime) {
      const sortedMovable = nextRefs
        .filter((r) => !movable || movable.has(refKey(r)))
        .sort((a, b) => {
          const ta = byKey.get(refKey(a))?.occurredAt;
          const tb = byKey.get(refKey(b))?.occurredAt;
          if (!ta && !tb) return 0;
          if (!ta) return 1;
          if (!tb) return -1;
          return Date.parse(ta) - Date.parse(tb);
        });
      let ptr = 0;
      nextRefs = nextRefs.map((r) =>
        !movable || movable.has(refKey(r)) ? sortedMovable[ptr++] : r,
      );
    }
    const ordered = nextRefs.map((r) => byKey.get(refKey(r))!);
    const totalCost = ordered.reduce(
      (sum, item, idx) => sum + request.cost(item, idx),
      0,
    );
    return totalCost > request.budget ? selected : ordered;
  }
}

export interface SessionCohesionOptions {
  maxSessions?: number;
  maxFollowups?: number;
  maxSessionChars?: number;
  requireToolResult?: boolean;
}

export class SessionCohesionComposer implements EvidenceComposer {
  readonly maxSessions: number;
  readonly maxFollowups: number;
  readonly maxSessionChars: number;
  readonly requireToolResult: boolean;
  readonly passthrough: EvidenceComposer;

  constructor(
    readonly store: SQLiteSemanticStore,
    readonly delegate: EvidenceComposer,
    options: SessionCohesionOptions = {},
    passthrough?: EvidenceComposer,
  ) {
    this.maxSessions = positive(options.maxSessions ?? 8);
    this.maxFollowups = positive(options.maxFollowups ?? 6);
    this.maxSessionChars = positive(options.maxSessionChars ?? 4096);
    this.requireToolResult = options.requireToolResult === undefined ? false : options.requireToolResult;
    if (typeof this.requireToolResult !== "boolean") {
      throw Error("Session cohesion requireToolResult must be boolean");
    }
    this.passthrough = passthrough ?? delegate;
  }

  async compose(
    request: RecallRequest,
    ranked: readonly Evidence[],
  ): Promise<Evidence[]> {
    if (ranked.length < 2) {
      return [...(await this.passthrough.compose(request, ranked))];
    }
    const refs = ranked
      .filter(
        (item) =>
          isSource(item.ref) &&
          !item.deliveryGroup?.length &&
          request.access.permits(item.ref, request.allowedRefs),
      )
      .map((item) => item.ref as SourceRef);
    if (refs.length < 2) {
      return [...(await this.passthrough.compose(request, ranked))];
    }
    const locators = this.store.sourceLocators(request.access, refs);
    const sessionOf = new Map<number, string>();
    const bySession = new Map<string, number[]>();
    const sessionOrder: string[] = [];
    const toolSessions = new Set<string>();

    ranked.forEach((item, index) => {
      if (!isSource(item.ref) || item.deliveryGroup?.length) return;
      const loc = locators.get(refKey(item.ref));
      if (!loc) return;
      const parsed = sessionLocator(item.ref, { session: loc.session ?? null });
      if (!parsed) return;
      sessionOf.set(index, parsed.sessionKey);
      if (loc.role === "tool") toolSessions.add(parsed.sessionKey);
      let list = bySession.get(parsed.sessionKey);
      if (!list) {
        list = [];
        bySession.set(parsed.sessionKey, list);
        sessionOrder.push(parsed.sessionKey);
      }
      list.push(index);
    });

    if (sessionOrder.length < 2) {
      return [...(await this.passthrough.compose(request, ranked))];
    }
    const eligible = this.requireToolResult
      ? sessionOrder.filter((session) => toolSessions.has(session) && bySession.get(session)!.length > 1)
      : sessionOrder;
    if (!eligible.length) {
      return [...(await this.passthrough.compose(request, ranked))];
    }

    const promoted = new Set(eligible.slice(0, this.maxSessions));
    const cap = Math.min(this.maxSessionChars, request.budget);
    const reordered: Evidence[] = [];
    const emitted = new Set<number>();

    for (let index = 0; index < ranked.length; index++) {
      if (emitted.has(index)) continue;
      const item = ranked[index];
      reordered.push(item);
      emitted.add(index);
      const session = sessionOf.get(index);
      if (!session || !promoted.has(session)) continue;
      promoted.delete(session);
      let spent = item.text.length;
      let added = 0;
      for (const candidate of bySession.get(session) ?? []) {
        if (emitted.has(candidate)) continue;
        if (added >= this.maxFollowups) break;
        const follow = ranked[candidate];
        if (spent + follow.text.length > cap) continue;
        reordered.push(follow);
        emitted.add(candidate);
        spent += follow.text.length;
        added++;
      }
    }
    return [...(await this.delegate.compose(request, reordered))];
  }
}

export class RetainedNeighborComposer implements EvidenceComposer {
  readonly retainPercent: number;
  readonly delegate: EvidenceComposer;

  constructor(
    readonly store: SQLiteSemanticStore,
    options: { retainPercent?: number } = {},
    delegate?: EvidenceComposer,
  ) {
    this.retainPercent = options.retainPercent ?? 85;
    this.delegate = delegate ?? new BudgetComposer();
  }

  async compose(
    request: RecallRequest,
    ranked: readonly Evidence[],
  ): Promise<Evidence[]> {
    const baseline = [...(await this.delegate.compose(request, ranked))];
    if (baseline.length < 2 || baseline.length === ranked.length) {
      return baseline;
    }
    const sources = ranked
      .filter((item) => isSource(item.ref))
      .map((item) => item.ref as SourceRef);
    const locators = this.store.sourceLocators(request.access, sources);
    const { positions } = sessionOrderRefs(
      ranked.map((r) => r.ref),
      locators,
    );
    const byPos = new Map<string, Evidence>();
    for (const item of ranked) {
      const pos = positions.get(refKey(item.ref));
      if (pos && !item.spans?.length) {
        byPos.set(`${pos.sessionKey}#${pos.ordinal}`, item);
      }
    }
    const retainCount = Math.max(
      1,
      Math.floor((baseline.length * this.retainPercent) / 100),
    );
    const kept = baseline.slice(0, retainCount);
    const keptKeys = new Set(kept.map((item) => refKey(item.ref)));
    const neighbors: Evidence[] = [];
    for (const anchor of kept) {
      const pos = positions.get(refKey(anchor.ref));
      if (!pos) continue;
      for (const delta of [-1, 1]) {
        const n = byPos.get(`${pos.sessionKey}#${pos.ordinal + delta}`);
        if (n && !keptKeys.has(refKey(n.ref))) {
          keptKeys.add(refKey(n.ref));
          neighbors.push(n);
        }
      }
    }
    if (!neighbors.length) return baseline;
    const tail = ranked.filter((item) => !keptKeys.has(refKey(item.ref)));
    return [...(await this.delegate.compose(request, [...kept, ...neighbors, ...tail]))];
  }
}

/* -------------------------------------------------------------------------- */
/*                       All Additional Retrieval Composers                   */
/* -------------------------------------------------------------------------- */

export class VerbatimCoverageComposer implements EvidenceComposer {
  constructor(readonly delegate: EvidenceComposer) {}
  async compose(request: RecallRequest, ranked: readonly Evidence[]) {
    const originals = new Map<string, string>();
    for (const item of ranked) {
      if (isSource(item.ref)) originals.set(refKey(item.ref), item.text);
    }
    const filtered = ranked.filter((item) => {
      if (isSource(item.ref) || item.sources.length !== 1) return true;
      const raw = originals.get(refKey(item.sources[0]));
      return !raw || !uniqueQuoteSpan(raw, item.text);
    });
    return [...(await this.delegate.compose(request, filtered))];
  }
}

export class JsonRecordComposer implements EvidenceComposer {
  constructor(readonly fields: readonly string[] = []) {}
  async compose(request: RecallRequest, ranked: readonly Evidence[]) {
    const selected: Evidence[] = [];
    let rem = request.budget;
    for (const item of ranked) {
      if (selected.length >= request.limit) break;
      let candidate = item;
      if (this.fields.length) {
        try {
          const found = jsonObjectFields(item.text, this.fields);
          const spans = [...found.values()].map(([, s]) => s);
          if (spans.length) candidate = projectSpans(item, spans);
        } catch {
          // keep original
        }
      }
      const cost = request.cost(candidate, selected.length);
      if (cost <= rem) {
        selected.push(candidate);
        rem -= cost;
      }
    }
    return selected;
  }
}

export class EvidenceUtilityComposer implements EvidenceComposer {
  readonly base: BudgetComposer;
  constructor(options: CompositionOptions = {}) {
    this.base = new BudgetComposer(options);
  }
  async compose(request: RecallRequest, ranked: readonly Evidence[]) {
    const qTerms = new Set(terms(request.query));
    const reordered = [...ranked].sort((a, b) => {
      const ua =
        (a.score + 0.1 * terms(a.text).filter((t) => qTerms.has(t)).length) /
        Math.max(1, Math.log2(a.text.length + 2));
      const ub =
        (b.score + 0.1 * terms(b.text).filter((t) => qTerms.has(t)).length) /
        Math.max(1, Math.log2(b.text.length + 2));
      return ub - ua;
    });
    return this.base.compose(request, reordered);
  }
}

export class PairedUtilityComposer implements EvidenceComposer {
  constructor(
    readonly baseline: EvidenceComposer,
    readonly alternative: EvidenceComposer,
    readonly minGain = 0,
  ) {}

  async compose(request: RecallRequest, ranked: readonly Evidence[]) {
    const a = await this.baseline.compose(request, ranked);
    const b = await this.alternative.compose(request, ranked);
    const qTerms = new Set(terms(request.query));
    const cov = (items: readonly Evidence[]) => {
      const hit = new Set<string>();
      for (const item of items) {
        for (const t of terms(item.text)) if (qTerms.has(t)) hit.add(t);
      }
      return hit.size;
    };
    return cov(b) - cov(a) > this.minGain ? [...b] : [...a];
  }
}

export class QueryOverlapComposer implements EvidenceComposer {
  constructor(
    readonly delegate: EvidenceComposer,
    readonly minOverlap = 1,
  ) {}
  async compose(request: RecallRequest, ranked: readonly Evidence[]) {
    const qTerms = new Set(terms(request.query));
    if (!qTerms.size) return [...(await this.delegate.compose(request, ranked))];
    const preferred = ranked.filter(
      (item) =>
        new Set(terms(item.text).filter((t) => qTerms.has(t))).size >=
        this.minOverlap,
    );
    const rest = ranked.filter((item) => !preferred.includes(item));
    return [...(await this.delegate.compose(request, [...preferred, ...rest]))];
  }
}

export class ObservationComposer implements EvidenceComposer {
  constructor(
    readonly store: SQLiteSemanticStore,
    readonly delegate: EvidenceComposer,
    readonly options: {
      applicabilityKey?: string;
      protectPrefix?: number;
      applicability?: ObservationApplicability;
    } = {},
  ) {}

  async compose(request: RecallRequest, ranked: readonly Evidence[]) {
    const selected = [...(await this.delegate.compose(request, ranked))];
    const selectedKeys = new Set(selected.map((e) => refKey(e.ref)));
    const sourceRefs = ranked
      .filter((e) => isSource(e.ref))
      .map((e) => e.ref as SourceRef);
    const locators = this.store.sourceLocators(request.access, sourceRefs);
    const want =
      this.options.applicabilityKey && request.attributes
        ? request.attributes[this.options.applicabilityKey]
        : undefined;
    const candidate = ranked.find((item) => {
      if (!isSource(item.ref) || selectedKeys.has(refKey(item.ref)))
        return false;
      const loc = locators.get(refKey(item.ref)) ?? {};
      if (this.options.applicabilityKey && want !== undefined && loc[this.options.applicabilityKey] !== want)
        return false;
      if (this.options.applicability && !this.options.applicability.allows(request, loc))
        return false;
      return Boolean(loc.observation_span || loc.observation_spans);
    });
    if (!candidate) return selected;
    const used = selected.reduce((s, e, i) => s + request.cost(e, i), 0);
    if (
      selected.length < request.limit &&
      used + request.cost(candidate, selected.length) <= request.budget
    ) {
      return [...selected, candidate];
    }
    return selected;
  }
}

export class LineageOrderComposer implements EvidenceComposer {
  constructor(readonly delegate: EvidenceComposer) {}
  async compose(request: RecallRequest, ranked: readonly Evidence[]) {
    const selected = [...(await this.delegate.compose(request, ranked))];
    return selected.sort((a, b) => Number(isSource(a.ref)) - Number(isSource(b.ref)));
  }
}

export class RecencyOrderComposer implements EvidenceComposer {
  constructor(
    readonly delegate: EvidenceComposer,
    readonly descending = true,
  ) {}
  async compose(request: RecallRequest, ranked: readonly Evidence[]) {
    const selected = [...(await this.delegate.compose(request, ranked))];
    const groups = new Map<string, number[]>();
    selected.forEach((item, idx) => {
      if (item.deliveryGroup?.length || !item.occurredAt || !item.subject) return;
      const key = `${item.layer ?? "source"}|${item.subject}`;
      const list = groups.get(key) ?? [];
      list.push(idx);
      groups.set(key, list);
    });
    const out = [...selected];
    for (const indices of groups.values()) {
      if (indices.length < 2) continue;
      const items = indices.map((i) => selected[i]);
      items.sort((a, b) => {
        const diff = Date.parse(a.occurredAt!) - Date.parse(b.occurredAt!);
        return this.descending ? -diff : diff;
      });
      indices.forEach((slot, i) => {
        out[slot] = items[i];
      });
    }
    const cost = out.reduce((s, e, i) => s + request.cost(e, i), 0);
    return cost > request.budget ? selected : out;
  }
}

export class OmitLayersComposer implements EvidenceComposer {
  readonly layers: ReadonlySet<string>;
  constructor(readonly delegate: EvidenceComposer, layers: readonly string[] = []) {
    this.layers = new Set(layers);
  }
  async compose(request: RecallRequest, ranked: readonly Evidence[]) {
    const filtered = ranked.filter((item) => !this.layers.has(item.layer ?? "source"));
    return [...(await this.delegate.compose(request, filtered))];
  }
}

export class PreferredRepresentationComposer implements EvidenceComposer {
  constructor(
    readonly delegate: EvidenceComposer,
    readonly preferredLayer = "episode",
  ) {}
  async compose(request: RecallRequest, ranked: readonly Evidence[]) {
    const covered = new Set<string>();
    for (const item of ranked) {
      if (item.layer === this.preferredLayer) {
        for (const s of item.sources) covered.add(refKey(s));
      }
    }
    const filtered = ranked.filter(
      (item) => !(isSource(item.ref) && covered.has(refKey(item.ref))),
    );
    return [...(await this.delegate.compose(request, filtered))];
  }
}

export class RemainderComposer implements EvidenceComposer {
  constructor(
    readonly locator: LexicalLocator = new TermWindowLocator(),
    readonly windowChars = 512,
    readonly maxWindows = 2,
  ) {}
  async compose(request: RecallRequest, ranked: readonly Evidence[]) {
    return new BudgetComposer(
      {
        remainderWindowChars: this.windowChars,
        remainderLimit: this.maxWindows,
      },
      this.locator,
    ).compose(request, ranked);
  }
}

export class DensityComposer implements EvidenceComposer {
  private readonly rankK?: number;

  constructor(options: { rankK?: number } = {}) {
    this.rankK = options.rankK === undefined ? undefined : positive(options.rankK);
  }

  async compose(request: RecallRequest, ranked: readonly Evidence[]) {
    if (this.rankK !== undefined) return this.composeByRank(request, ranked, this.rankK);
    const ordered = [...ranked].sort(
      (a, b) =>
        b.score / Math.max(1, b.text.length) -
        a.score / Math.max(1, a.text.length),
    );
    return new BudgetComposer().compose(request, ordered);
  }

  private async composeByRank(request: RecallRequest, ranked: readonly Evidence[], rankK: number) {
    const budget = new BudgetComposer();
    const baseline = await budget.compose(request, ranked);
    if (baseline.length === 0 || baseline.length === request.limit || baseline.length === ranked.length ||
      ranked.some((item) => item.deliveryGroup?.length)) {
      return baseline;
    }

    const first = baseline[0];
    const remaining = request.budget - request.cost(first, 0);
    if (remaining <= 0) return baseline;
    const ranks = new Map(ranked.map((item, index) => [item, index]));
    const value = (item: Evidence) => 1 / (rankK + ranks.get(item)! + 1);

    // Estimate the larger share of remaining characters and item slots.
    const rest = ranked.slice(ranks.get(first)! + 1).map((item) => ({
      item,
      density: value(item) / Math.max(remaining, request.cost(item, 1) * (request.limit - 1)),
    }));
    rest.sort((a, b) => b.density - a.density);
    const proposed = await budget.compose(request, [first, ...rest.map(({ item }) => item)]);
    const ordered = proposed.sort((a, b) => ranks.get(a)! - ranks.get(b)!);
    const utility = (items: readonly Evidence[]) => items.reduce((sum, item) => sum + value(item), 0);
    if (utility(ordered) <= utility(baseline)) return baseline;
    const total = ordered.reduce((sum, item, index) => sum + request.cost(item, index), 0);
    return total <= request.budget ? ordered : baseline;
  }
}

export class PairComposer implements EvidenceComposer {
  constructor(readonly store: SQLiteSemanticStore) {}
  async compose(request: RecallRequest, ranked: readonly Evidence[]) {
    return new SessionComposer(this.store, new BudgetComposer(), {
      groupAdjacent: true,
    }).compose(request, ranked);
  }
}

export class InteractionOrderComposer implements EvidenceComposer {
  constructor(
    readonly store: SQLiteSemanticStore,
    readonly delegate: EvidenceComposer,
  ) {}
  async compose(request: RecallRequest, ranked: readonly Evidence[]) {
    return new SessionComposer(this.store, this.delegate).compose(
      request,
      ranked,
    );
  }
}

export class ExcerptFallbackComposer implements EvidenceComposer {
  constructor(
    readonly delegate: EvidenceComposer,
    readonly overflow: OverflowStrategy,
  ) {}
  async compose(request: RecallRequest, ranked: readonly Evidence[]) {
    const selected = [...(await this.delegate.compose(request, ranked))];
    if (selected.length || !ranked.length) return selected;
    const excerpt = this.overflow.excerpt(request.query, ranked[0], request.budget);
    return excerpt ? [excerpt] : [];
  }
}

export class RebalanceComposer implements EvidenceComposer {
  constructor(
    readonly delegate: EvidenceComposer,
    readonly excerpt: ExcerptLocator,
    readonly maxPerItemChars = 2048,
  ) {}
  async compose(request: RecallRequest, ranked: readonly Evidence[]) {
    const trimmed = ranked.map((item) => {
      if (item.text.length <= this.maxPerItemChars) return item;
      const start = this.excerpt.start(
        item.text,
        request.query,
        this.maxPerItemChars,
        item.spans,
      );
      return projectSpans(item, [
        { startChar: start, endChar: start + this.maxPerItemChars },
      ]);
    });
    return [...(await this.delegate.compose(request, trimmed))];
  }
}

export class MeasuredComposer implements EvidenceComposer {
  constructor(
    readonly delegate: EvidenceComposer,
    readonly meter: PassageMeter,
  ) {}
  async compose(request: RecallRequest, ranked: readonly Evidence[]) {
    const selected = [...(await this.delegate.compose(request, ranked))];
    return selected.filter((item) => this.meter.fits(item.text));
  }
}

export class AnchorComposer implements EvidenceComposer {
  constructor(
    readonly store: SQLiteSemanticStore,
    readonly delegate: EvidenceComposer,
  ) {}
  async compose(request: RecallRequest, ranked: readonly Evidence[]) {
    return new RetainedNeighborComposer(this.store, { retainPercent: 90 }, this.delegate).compose(
      request,
      ranked,
    );
  }
}

export class BoundaryComposer extends AnchorComposer {}

export class NeighborComposer implements EvidenceComposer {
  constructor(
    readonly store: SQLiteSemanticStore,
    readonly delegate: EvidenceComposer,
  ) {}
  async compose(request: RecallRequest, ranked: readonly Evidence[]) {
    return new RetainedNeighborComposer(this.store, { retainPercent: 80 }, this.delegate).compose(
      request,
      ranked,
    );
  }
}

export class AdjacentSwapComposer implements EvidenceComposer {
  constructor(
    readonly store: SQLiteSemanticStore,
    readonly delegate: EvidenceComposer,
  ) {}
  async compose(request: RecallRequest, ranked: readonly Evidence[]) {
    return new SessionComposer(this.store, this.delegate).compose(
      request,
      ranked,
    );
  }
}

export class SpeakerPairRankComposer implements EvidenceComposer {
  constructor(
    readonly store: SQLiteSemanticStore,
    readonly delegate: EvidenceComposer = new BudgetComposer(),
  ) {}
  async compose(request: RecallRequest, ranked: readonly Evidence[]) {
    return new SessionComposer(this.store, this.delegate, {
      groupAdjacent: true,
    }).compose(request, ranked);
  }
}

export class ScoredNeighborComposer implements EvidenceComposer {
  constructor(
    readonly store: SQLiteSemanticStore,
    readonly delegate: EvidenceComposer,
    readonly scorer: PairScorer,
  ) {}
  async compose(request: RecallRequest, ranked: readonly Evidence[]) {
    const expanded = await new RetainedNeighborComposer(
      this.store,
      { retainPercent: 85 },
      this.delegate,
    ).compose(request, ranked);
    if (expanded.length < 2) return expanded;
    const scores = await this.scorer.score(
      request.query,
      expanded.map((e) => e.text),
    );
    return expanded
      .map((item, i) => ({ item, score: scores[i] ?? item.score }))
      .sort((a, b) => b.score - a.score)
      .map((x) => x.item);
  }
}

/* -------------------------------------------------------------------------- */
/*                    Composition Policy & Recall Pipeline                    */
/* -------------------------------------------------------------------------- */

export class CoverageCompositionPolicy implements CompositionPolicy {
  constructor(
    readonly composer: EvidenceComposer,
    readonly options: {
      filters?: readonly PassageFilter[];
      broadComposer?: EvidenceComposer;
      broadFilters?: readonly PassageFilter[];
      minCoverage?: number;
    } = {},
  ) {}

  async choose(
    request: RecallRequest,
    candidates: readonly Evidence[],
  ): Promise<{ composer: EvidenceComposer; filters?: readonly PassageFilter[] }> {
    const qTerms = new Set(terms(request.query));
    const covered = new Set<string>();
    for (const c of candidates.slice(0, 8)) {
      for (const t of terms(c.text)) if (qTerms.has(t)) covered.add(t);
    }
    const ratio = qTerms.size ? covered.size / qTerms.size : 1;
    if (
      this.options.broadComposer &&
      ratio < (this.options.minCoverage ?? 0.3)
    ) {
      return {
        composer: this.options.broadComposer,
        filters: this.options.broadFilters,
      };
    }
    return { composer: this.composer, filters: this.options.filters };
  }
}

export interface RecallPipelineOptions {
  retrievers: readonly Retriever[];
  routing?: RecallRouting;
  ranker?: Ranker;
  composer?: EvidenceComposer;
  planner?: RecallPlanner;
  fusion?: CandidateFusion;
  expanders?: readonly EvidenceExpander[];
  passageFilters?: readonly PassageFilter[];
  compositionFilters?: readonly PassageFilter[];
  compositionPolicy?: CompositionPolicy;
  deliveryFilters?: readonly PassageFilter[];
  spanSelector?: SpanSelector;
  spanContext?: SpanContext;
  vectors?: VectorIndex;
  embedding?: EmbeddingModel;
  chunker?: Chunker;
  overflow?: OverflowStrategy;
  deliveryExpander?: EvidenceExpander;
  supplementFilters?: readonly PassageFilter[];
  supplementRanker?: Ranker;
  maxRounds?: number;
  candidateFactor?: number;
  preferWholeSourceMatches?: boolean;
  matchSpanContextChars?: number;
}

/** @internal A complete path read through the current recall scope and evidence policy. */
export interface PreparedFactPath {
  evidence: Evidence[];
  modelEligible: boolean;
  current(): boolean;
}

export interface RecallRunSelection {
  trace?: import("../models.mjs").RecallTrace;
  activeRefs?: readonly Ref[];
  /** @internal Reads a complete path using the current recall scope and evidence policy. */
  readFactPath?: (
    plan: FactPathPlan,
    resolver: FactResolver,
    signal: AbortSignal,
  ) => Promise<PreparedFactPath | "ambiguous" | undefined>;
  /** @internal Rechecks the path at the final recall boundary. */
  deliverFactPath?: (path: PreparedFactPath, fallback: () => Promise<Evidence[]>) => Evidence[];
  /** @internal Applies source policies before scoring supplemental evidence. */
  supplement?: {
    eligible(items: readonly Evidence[]): Promise<ReadonlySet<string>>;
    canUseModel(item: Evidence): boolean;
    checkpoint(): () => boolean;
    record(ref: Ref, anchors: ReadonlySet<string>): void;
  };
}

function narrowPassages(
  item: Evidence,
  chunks: readonly PassageChunk[],
  selected: readonly TextSpan[],
  context?: SpanContext,
): Evidence {
  const byChunk = new Map<PassageChunk, TextSpan[]>();
  for (const span of selected) {
    const chunk = chunks.find((part) =>
      span.startChar >= part.startChar && span.endChar <= part.endChar);
    if (!chunk || !Number.isSafeInteger(span.startChar) ||
        !Number.isSafeInteger(span.endChar) || span.startChar > span.endChar) {
      throw Error("Passage filter selected an unavailable source range");
    }
    const local = {
      startChar: span.startChar - chunk.startChar,
      endChar: span.endChar - chunk.startChar,
    };
    const bounds = { startChar: 0, endChar: chunk.text.length };
    const expanded = context?.expand(chunk.text, local, bounds) ?? local;
    if (!Number.isSafeInteger(expanded.startChar) || !Number.isSafeInteger(expanded.endChar) ||
        expanded.startChar < 0 || expanded.endChar > bounds.endChar ||
        expanded.startChar > local.startChar || expanded.endChar < local.endChar) {
      throw Error("Passage context expanded outside the available text");
    }
    const previous = byChunk.get(chunk) ?? [];
    previous.push(expanded);
    byChunk.set(chunk, previous);
  }
  const parts = chunks.flatMap((chunk) =>
    mergeTextSpans(byChunk.get(chunk) ?? []).map((span) => ({
      startChar: chunk.startChar + span.startChar,
      endChar: chunk.startChar + span.endChar,
      text: chunk.text.slice(span.startChar, span.endChar),
    })),
  );
  if (!item.spans?.length && parts.length === 1 &&
      parts[0].startChar === 0 && parts[0].endChar === item.text.length) {
    return item;
  }
  return {
    ...item,
    text: parts.map((part) => part.text).join(SPAN_SEPARATOR),
    spans: parts.map(({ startChar, endChar }) => ({ startChar, endChar })),
  };
}

export class RecallPipeline {
  readonly fusion: CandidateFusion;
  readonly ranker: Ranker;
  readonly composer: EvidenceComposer;
  readonly maxRounds: number;
  readonly candidateFactor: number;

  constructor(readonly options: RecallPipelineOptions) {
    this.fusion = options.fusion ?? new ReciprocalRankFusion();
    this.ranker = options.ranker ?? new BudgetRanker();
    this.composer = options.composer ?? new BudgetComposer();
    this.maxRounds = positive(options.maxRounds ?? 1);
    this.candidateFactor = positive(options.candidateFactor ?? 4);
    const padding = options.matchSpanContextChars ?? 0;
    if (!Number.isSafeInteger(padding) || padding < 0)
      throw new RangeError("Source match context must be a nonnegative integer");
  }

  async run(
    request: RecallRequest,
    resolveEvidence: (refs: readonly Ref[]) => Promise<Evidence[]>,
    transient: readonly Evidence[] = [],
    selection?: RecallRunSelection,
  ): Promise<Evidence[]> {
    const trace = selection?.trace;
    const cap = Math.max(100, request.limit * this.candidateFactor);
    const history: string[] = [request.query];
    const allChannels: (readonly Candidate[])[] = [];

    if (transient.length) {
      allChannels.push(
        transient.map((e) => ({ ref: e.ref, score: 1, channel: "live" })),
      );
    }

    for (let round = 0; round < this.maxRounds; round++) {
      const q = history[history.length - 1];
      const roundChannels = await Promise.all(
        this.options.retrievers.map((r) =>
          r.retrieve(q, request.access, cap, selection?.activeRefs ?? request.allowedRefs),
        ),
      );
      allChannels.push(...roundChannels);
      if (!this.options.planner || round + 1 >= this.maxRounds) break;
      const preview = this.fusion
        .fuse(allChannels)
        .sort((a, b) => b.score - a.score)
        .slice(0, 12);
      const previewEv = await resolveEvidence(preview.map((c) => c.ref));
      const next = await this.options.planner.nextQuery(
        request.query,
        history,
        previewEv,
      );
      if (!next || history.includes(next)) break;
      history.push(next);
    }

    if (trace) {
      const counts: Record<string, number> = Object.create(null);
      for (const channel of allChannels)
        for (const hit of channel) counts[hit.channel] = (counts[hit.channel] ?? 0) + 1;
      trace.channels = { ...counts };
    }
    const fused = this.fusion
      .fuse(allChannels)
      .sort((a, b) => b.score - a.score);
    trace?.stages?.push(["fused", fused.length]);
    const scoreByKey = new Map(fused.map((c) => [refKey(c.ref), c]));
    const transientMap = new Map(transient.map((e) => [refKey(e.ref), e]));
    const resolved = await resolveEvidence(fused.map((c) => c.ref));
    const resolvedMap = new Map(resolved.map((e) => [refKey(e.ref), e]));
    const sourceLengths = new Map([...transient, ...resolved].map((item) =>
      [refKey(item.ref), codePointLength(item.text)] as const));
    const wholeMatches = new Set<string>();
    if (this.options.preferWholeSourceMatches) {
      for (const channel of allChannels) {
        for (const hit of channel) {
          if (!hit.spans?.length && isSource(hit.ref)) wholeMatches.add(refKey(hit.ref));
        }
      }
    }

    let items: Evidence[] = [];
    const padding = this.options.matchSpanContextChars ?? 0;
    for (const c of fused) {
      const key = refKey(c.ref);
      const base = resolvedMap.get(key) ?? transientMap.get(key);
      if (!base) continue;
      let item: Evidence = { ...base, score: c.score };
      if (c.spans?.length && isSource(item.ref) &&
          !(wholeMatches.has(key) && request.cost(item, 0) <= request.budget)) {
        let boundaries: number[] | undefined;
        const spans = c.spans.map(({ startChar, endChar, offsetUnit }) => {
          const span = { startChar, endChar };
          return offsetUnit === "codePoint"
            ? utf16Span(span, boundaries ??= codePointBoundaries(base.text))
            : span;
        });
        const match = projectSpans(item, spans);
        if (padding && !base.spans?.length && match.spans?.length) {
          const expanded = projectSpans(item, spans.map((span) => padTextSpan(base.text, span, padding)));
          item = request.cost(expanded, 0) <= request.budget ? expanded : match;
        } else {
          item = match;
        }
      }
      items.push(item);
    }

    recallStage(trace, "resolved", items);

    // Expanders
    for (const expander of this.options.expanders ?? []) {
      const exp = await expander.expand(
        request.access,
        request.query,
        items,
        request.allowedRefs,
      );
      const existing = new Set(items.map((e) => refKey(e.ref)));
      const extraRefs = unique(exp.refs).filter((r) => !existing.has(refKey(r)));
      if (extraRefs.length) {
        const extra = await resolveEvidence(extraRefs);
        for (const item of extra) {
          const key = refKey(item.ref);
          const score = scoreByKey.get(key)?.score ?? 0;
          resolvedMap.set(key, item);
          sourceLengths.set(key, codePointLength(item.text));
          items.push({ ...item, score });
        }
      }
    }

    items = uniqueEvidence(items);
    recallStage(trace, "expanded", items);

    const applyFilters = async (
      filters: readonly PassageFilter[] | undefined,
      sourceItems: Evidence[],
      supplementCurrent?: () => boolean,
    ): Promise<Evidence[]> => {
      if (!filters?.length || !sourceItems.length) return sourceItems;
      let current = sourceItems;
      for (const filter of filters) {
        if (supplementCurrent?.() === false) return [];
        if (supplementCurrent && filter.usesModel && selection?.supplement) {
          current = current.filter(selection.supplement.canUseModel);
          if (!current.length) break;
        }
        const passages = passagesFromEvidence(current, sourceLengths);
        const selected = await filter.select(request.query, passages);
        if (!selected) continue;
        const next: Evidence[] = [];
        for (const item of current) {
          const key = refKey(item.ref);
          const spans = selected.get(key);
          if (!spans || !spans.length) continue;
          next.push(narrowPassages(item, passages.get(key)!.chunks, spans,
            supplementCurrent ? undefined : this.options.spanContext));
        }
        if (next.length) current = next;
      }
      return current;
    };

    items = await applyFilters(this.options.passageFilters, items);
    recallStage(trace, "passage_filtered", items);

    // A ranked excerpt must compete in the original order before whole items are packed.
    const fitInRankOrder = this.ranker instanceof BudgetRanker &&
      this.composer instanceof BudgetComposer && Boolean(this.composer.options.fitMinChars);
    const rankedOut = await this.ranker.rank(request.query, items, fitInRankOrder ? undefined : request.budget);
    const byKey = new Map(items.map((e) => [refKey(e.ref), e]));
    const ranked: Evidence[] = [];
    const seenRank = new Set<string>();
    for (const entry of rankedOut) {
      const ref = "ref" in entry ? entry.ref : entry;
      const key = refKey(ref);
      if (seenRank.has(key)) continue;
      seenRank.add(key);
      const item = "text" in entry ? entry : byKey.get(key);
      if (item) ranked.push(item);
    }
    for (const item of items) {
      const k = refKey(item.ref);
      if (!seenRank.has(k)) ranked.push(item);
    }

    recallStage(trace, "ranked", ranked);

    // Composition policy & filters
    let composer = this.composer;
    let compFilters = this.options.compositionFilters;
    if (this.options.compositionPolicy) {
      const decision = await this.options.compositionPolicy.choose(
        request,
        ranked,
      );
      composer = decision.composer;
      if (decision.filters) compFilters = decision.filters;
    }

    const filteredForCompose = await applyFilters(compFilters, ranked);
    recallStage(trace, "composition_input", filteredForCompose);
    let delivered = [...(await composer.compose(request, filteredForCompose))];
    recallStage(trace, "composed", delivered);

    // Overflow fallback when nothing fits full budget
    if (!delivered.length && filteredForCompose.length && this.options.overflow) {
      const excerpt = this.options.overflow.excerpt(
        request.query,
        filteredForCompose[0],
        request.budget,
      );
      if (excerpt) delivered = [excerpt];
    }

    const beforeDelivery = delivered;
    delivered = await applyFilters(this.options.deliveryFilters, delivered);
    recallStage(trace, "delivery_filtered", delivered);
    const expander = this.options.deliveryExpander;
    if (!expander || !delivered.length || delivered.length >= request.limit) return delivered;
    let remaining = request.budget - delivered.reduce((used, item, index) => used + request.cost(item, index), 0);
    if (remaining <= 0) return delivered;

    const guard = selection?.supplement;
    const current = guard?.checkpoint() ?? (() => true);
    if (guard && ((await guard.eligible(delivered)).size !== delivered.length || !current())) {
      return delivered;
    }
    const expansion = await expander.expand(request.access, request.query, delivered, request.allowedRefs);
    if (expansion.via?.length || expansion.deliveryGroup?.length || !current()) return delivered;
    const selected = new Set(delivered.map((item) => refKey(item.ref)));
    const parents = new Map<string, Set<string>>();
    const link = (ref: Ref, anchor: Ref) => {
      const key = refKey(ref);
      const anchorKey = refKey(anchor);
      if (!selected.has(anchorKey)) return;
      const refs = parents.get(key) ?? new Set<string>();
      refs.add(anchorKey);
      parents.set(key, refs);
    };
    for (const item of delivered) for (const source of item.sources) link(source, item.ref);
    for (const { ref, anchor } of expansion.anchors ?? []) link(ref, anchor);
    if (expansion.anchor) for (const ref of expansion.refs) link(ref, expansion.anchor);

    const beforeCompose = new Map(filteredForCompose.map((item) => [refKey(item.ref), item]));
    const croppedDelivery = new Set(beforeDelivery.map((item) => refKey(item.ref)));
    const refs = unique(expansion.refs).filter((ref) => {
      const key = refKey(ref);
      if (!isSource(ref) || !request.access.permits(ref, request.allowedRefs) ||
          selected.has(key) || croppedDelivery.has(key) || !parents.has(key)) return false;
      // Never restore the full text of a source narrowed or rejected by a primary filter.
      const prior = beforeCompose.get(key);
      const projected = byKey.get(key);
      const size = (resolvedMap.get(key) ?? transientMap.get(key))?.text.length;
      if (size === undefined) return true;
      return [projected, prior].every((item) =>
        item && !item.spans?.length && !item.deliveryGroup?.length && item.text.length === size);
    }).slice(0, request.limit);
    if (!refs.length) return delivered;
    const proposed = new Set(refs.map(refKey));
    let additions = uniqueEvidence(await resolveEvidence(refs))
      .filter((item) => proposed.has(refKey(item.ref)) && !item.deliveryGroup?.length);
    if (guard) {
      const approved = await guard.eligible(additions);
      if (!current()) return delivered;
      additions = additions.filter((item) => approved.has(refKey(item.ref)));
    }
    for (const item of additions) sourceLengths.set(refKey(item.ref), codePointLength(item.text));
    additions = await applyFilters([
      ...(this.options.passageFilters ?? []), ...(compFilters ?? []),
      ...(this.options.deliveryFilters ?? []), ...(this.options.supplementFilters ?? []),
    ], additions, current);
    const ranker = this.options.supplementRanker;
    if (ranker && additions.length && (!guard || additions.every(guard.canUseModel))) {
      if (!current()) return delivered;
      const rankedAdditions = await ranker.rank(request.query, additions);
      const canonical = new Map(additions.map((item) => [refKey(item.ref), item]));
      additions = rankedAdditions.flatMap((entry) => {
        const key = refKey("ref" in entry ? entry.ref : entry);
        const item = canonical.get(key);
        canonical.delete(key);
        return item ? [item] : [];
      });
    }
    if (!current()) return delivered;
    for (const item of additions) {
      if (delivered.length === request.limit) break;
      const cost = request.cost(item, delivered.length);
      if (cost > remaining) continue;
      delivered.push(item);
      remaining -= cost;
      guard?.record(item.ref, parents.get(refKey(item.ref))!);
    }
    return delivered;
  }
}

export class OrderedEvidenceRecall {
  constructor(
    readonly provider: Retriever,
    readonly delegate: RecallPipeline,
    readonly maxItems = 40,
  ) {}

  async run(
    request: RecallRequest,
    resolveEvidence: (refs: readonly Ref[]) => Promise<Evidence[]>,
    transient: readonly Evidence[] = [],
  ): Promise<Evidence[]> {
    const ordered = await this.provider.retrieve(
      request.query,
      request.access,
      Math.min(request.limit, this.maxItems),
      request.allowedRefs,
    );
    if (ordered.length) {
      const ev = await resolveEvidence(ordered.map((c) => c.ref));
      if (ev.length) return this.delegate.composer.compose(request, ev) as Promise<Evidence[]>;
    }
    return this.delegate.run(request, resolveEvidence, transient);
  }
}

export class IndexProcessor implements SpaceProcessor {
  constructor(readonly recall: RecallPipeline) {}
  process(): [] {
    return [];
  }
}
