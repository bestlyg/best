import {
  type ChangeEvent,
  type Json,
  type MemoryRecord,
  type RecallRequest,
  type Source,
  type SourceRef,
  spaceKey,
} from "../models.mjs";
import type {
  DependencyPolicy,
  Model,
  OverflowStrategy,
  RecallRouting,
  Retriever,
  SummaryGrouping,
  SupportSelector,
} from "../ports.mjs";
import { compact, type SummaryConfig } from "../consolidation.mjs";
import type { MemoryEngine } from "../engine.mjs";
import { type AccessContext, type Ref } from "../models.mjs";

export function opt<T>(
  raw: Record<string, unknown>,
  camel: string,
  snake: string,
  fallback: T,
): T {
  if (Object.hasOwn(raw, camel) && raw[camel] !== undefined)
    return raw[camel] as T;
  if (Object.hasOwn(raw, snake) && raw[snake] !== undefined)
    return raw[snake] as T;
  return fallback;
}

export function validateAllowedKeys(
  raw: Record<string, unknown>,
  allowed: readonly string[],
) {
  const set = new Set(allowed);
  for (const key of Object.keys(raw)) {
    if (!set.has(key)) throw Error(`Unexpected plugin option: ${key}`);
  }
}

export function sessionLocator(
  ref: SourceRef,
  locator: Readonly<Record<string, Json>>,
): { sessionKey: string; ordinal: number | null } | null {
  const session = locator.session;
  if (typeof session !== "string" && typeof session !== "number") return null;
  if (typeof session === "string" && !session.trim()) return null;
  const ordinal = locator.ordinal;
  if (ordinal !== undefined && ordinal !== null) {
    if (typeof ordinal !== "number" || !Number.isSafeInteger(ordinal))
      return null;
    return {
      sessionKey: JSON.stringify([spaceKey(ref.space), ref.connectionId, session]),
      ordinal,
    };
  }
  return {
    sessionKey: JSON.stringify([spaceKey(ref.space), ref.connectionId, session]),
    ordinal: null,
  };
}

export function sourcePosition(
  source: Source | undefined,
): { key: string; ordinal: number } | null {
  if (!source || source.withdrawn) return null;
  const loc = sessionLocator(source.ref, source.locator ?? {});
  if (!loc || loc.ordinal === null) return null;
  return { key: loc.sessionKey, ordinal: loc.ordinal };
}

export class TypePolicy implements DependencyPolicy {
  constructor(readonly allowedParents: Readonly<Record<string, readonly string[]>> = {}) {}

  validate(record: MemoryRecord, parents: readonly MemoryRecord[]): void {
    const allowed = this.allowedParents[record.layer];
    if (!allowed) return;
    for (const parent of parents) {
      if (!allowed.includes(parent.layer)) {
        throw Error(
          `Forbidden dependency: ${record.layer} cannot depend on ${parent.layer}`,
        );
      }
    }
  }
}

export class BalancedGrouping implements SummaryGrouping {
  width(remaining: number, groupsLeft: number, fanout: number): number {
    return Math.min(fanout, Math.ceil(remaining / Math.max(1, groupsLeft)));
  }
}

export class TreeConsolidator {
  constructor(
    readonly config: SummaryConfig,
    readonly model: Model,
    readonly grouping: SummaryGrouping = new BalancedGrouping(),
  ) {}

  async compact(
    engine: MemoryEngine,
    access: AccessContext,
    refs: readonly Ref[],
  ) {
    return compact(engine, access, refs, this.model, this.config);
  }
}

export class BudgetedSupportSelector implements SupportSelector {
  constructor(
    readonly maxChars = 4000,
    readonly maxItems = 12,
  ) {}

  select(
    _anchor: MemoryRecord,
    candidates: readonly MemoryRecord[],
    budget = this.maxChars,
  ): MemoryRecord[] {
    const out: MemoryRecord[] = [];
    let used = 0;
    const cap = Math.min(budget, this.maxChars);
    for (const row of candidates) {
      if (out.length >= this.maxItems) break;
      const len = (row.content ?? row.title).length;
      if (used + len > cap) continue;
      out.push(row);
      used += len;
    }
    return out;
  }
}

export class AdaptiveRouting implements RecallRouting {
  #longSourcesSeen = 0;
  #totalSourcesSeen = 0;

  constructor(
    readonly overflow: OverflowStrategy,
    readonly vector?: Retriever,
  ) {}

  observe(event: ChangeEvent): void {
    if (event.eventType.startsWith("source.")) {
      this.#totalSourcesSeen++;
    }
  }

  shouldUseVector(_request: RecallRequest): boolean {
    return this.vector !== undefined;
  }

  shouldUseOverflow(
    request: RecallRequest,
    candidates: readonly { text: string }[],
  ): boolean {
    if (this.#longSourcesSeen > 0 && this.#totalSourcesSeen > 0) return true;
    return candidates.some((c) => c.text.length > request.budget);
  }
}

export class IntervalSchedulerFactory {
  constructor(readonly intervalSeconds = 30) {
    if (!Number.isFinite(intervalSeconds) || intervalSeconds <= 0) {
      throw RangeError("intervalSeconds must be positive");
    }
  }
  get intervalMs() {
    return Math.round(this.intervalSeconds * 1000);
  }
}
