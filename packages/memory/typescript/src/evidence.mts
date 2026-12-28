import type { LayerRegistry } from "./layers.mjs";
import {
  type Evidence,
  type MemoryRecord,
  type Ref,
  type ReadOptions,
  type SourceRef,
  type Source,
  type ReadScope,
  refKey,
  isSource,
  time,
  unique,
  PermissionDenied,
} from "./models.mjs";
import type { MemoryFileStore } from "./ports.mjs";
import type { SQLiteSemanticStore } from "./storage.mjs";
import type { Sources } from "./sources.mjs";

export interface Resolved {
  evidence: Evidence;
  dependencies: Ref[];
}
interface Chain {
  sources: SourceRef[];
  dependencies: Ref[];
}
export class EvidenceReader {
  constructor(
    readonly store: SQLiteSemanticStore,
    readonly sources: Sources,
    readonly files?: MemoryFileStore,
    readonly layers?: LayerRegistry,
  ) {}
  lineage(
    scope: ReadScope,
    ref: Ref,
    at: number,
    historical = false,
    cache = new Map<string, Chain | null>(),
  ): Chain | null {
    if (!scope.canRead(ref.space) || !this.store.active(ref, historical))
      return null;
    if (isSource(ref)) return { sources: [ref], dependencies: [ref] };
    const key = refKey(ref);
    if (cache.has(key)) return cache.get(key)!;
    cache.set(key, null);
    const row = this.store.get(ref) as MemoryRecord;
    if (
      (row.effectiveFrom && time(row.effectiveFrom) > at) ||
      (row.effectiveUntil && time(row.effectiveUntil) <= at)
    )
      return null;
    const sources = [...(row.sources ?? [])],
      dependencies: Ref[] = [ref, ...sources];
    for (const parent of row.parents ?? []) {
      const prior = this.lineage(scope, parent, at, historical, cache);
      if (!prior) return null;
      sources.push(...prior.sources);
      dependencies.push(...prior.dependencies);
    }
    if (
      sources.some(
        (s) =>
          !this.sources.get(s.connectionId).policy.persistDerivations ||
          !this.store.active(s, historical),
      )
    )
      return null;
    const result = {
      sources: unique(sources),
      dependencies: unique(dependencies),
    };
    cache.set(key, result);
    return result;
  }
  valid(item: Resolved, historical = false) {
    return item.dependencies.every((r) => this.store.active(r, historical));
  }
  async read(
    scope: ReadScope,
    refs: readonly Ref[],
    opts: ReadOptions = {},
    strict = false,
  ) {
    const at = opts.at ? time(opts.at) : Date.now();
    const cache = new Map<string, Chain | null>();
    const chains = new Map<string, Chain>();
    for (const ref of unique(refs)) {
      if (!scope.permits(ref, opts.allowedRefs)) continue;
      const chain = this.lineage(scope, ref, at, opts.historical, cache);
      if (chain) chains.set(refKey(ref), chain);
    }
    const rows = unique([...chains.values()].flatMap((c) => c.sources)).map(
      (r) => this.store.get(r) as Source,
    );
    const texts = await this.sources.read(scope, rows, strict);
    const results: Resolved[] = [];
    for (const ref of unique(refs)) {
      const chain = chains.get(refKey(ref));
      if (!chain || chain.sources.some((s) => !texts.has(refKey(s)))) continue;
      const row = this.store.get(ref)!;
      const base = {
        ref,
        speaker: row.speaker,
        occurredAt: row.occurredAt,
        score: 0,
        sources: chain.sources,
      };
      let evidence: Evidence;
      if (isSource(ref)) {
        const policy = this.sources.get(ref.connectionId).policy;
        evidence = {
          ...base,
          title: "Source",
          subject: row.speaker,
          text: texts.get(refKey(ref))!,
          requestOnly: !policy.persistContent || !policy.persistReference,
        };
      } else {
        const r = row as MemoryRecord;
        const text =
          r.content ??
          (this.files && r.fileKey && r.contentHash
            ? await this.files.read(r.fileKey, r.contentHash)
            : undefined);
        if (text === undefined) throw Error("Missing memory body");
        const layerStatus = this.layers?.status({ ...r, content: text });
        evidence = {
          ...base,
          ...(layerStatus && { layerStatus }),
          text,
          title: r.title,
          subject: r.subject,
          layer: r.layer,
          ...(r.data && { data: r.data }),
          sourceSelectors: r.sourceSelectors,
          validFrom: r.effectiveFrom,
          validUntil: r.effectiveUntil,
        };
      }
      results.push({ evidence, dependencies: chain.dependencies });
    }
    return results.filter((r) => this.valid(r, opts.historical));
  }
  async forDerivation(scope: ReadScope, row: MemoryRecord) {
    const refs = [...(row.sources ?? []), ...(row.parents ?? [])];
    const reads = await this.read(scope, refs, {}, true);
    if (reads.length !== unique(refs).length)
      throw new PermissionDenied("Evidence no longer available");
    const sources = unique(reads.flatMap((r) => r.evidence.sources));
    for (const s of sources) {
      const p = this.sources.get(s.connectionId).policy;
      if (!p.persistDerivations)
        throw new PermissionDenied("Derivation forbidden");
      if (!p.persistContent) {
        const raw =
          reads.find((r) => refKey(r.evidence.ref) === refKey(s)) ??
          (await this.read(scope, [s], {}, true))[0];
        const sensitive = raw?.evidence.text;
        if (
          !sensitive ||
          row.useRestrictions?.length ||
          contains(row, sensitive)
        )
          throw new PermissionDenied("Source policy forbids raw content");
      }
    }
    for (const selector of row.sourceSelectors ?? []) {
      const src = reads.find(
        (r) => refKey(r.evidence.ref) === refKey(selector.source),
      );
      if (
        !src ||
        selector.locator.endChar > Array.from(src.evidence.text).length
      )
        throw Error("Selector outside source");
    }
    return sources.every(
      (s) => this.sources.get(s.connectionId).policy.indexContent,
    );
  }
}
function contains(value: unknown, raw: string): boolean {
  return typeof value === "string"
    ? value.includes(raw)
    : !!value &&
        typeof value === "object" &&
        Object.entries(value).some(
          ([k, v]) => k.includes(raw) || contains(v, raw),
        );
}
