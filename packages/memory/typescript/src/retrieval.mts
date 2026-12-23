import { eligible as checkEligibility } from "./eligibility.mjs";
import type { MemoryEngine } from "./engine.mjs";
import {
  type Evidence,
  type ReadScope,
  type RecallOptions,
  type Ref,
  type Source,
  refKey,
  positive,
  PermissionDenied,
  isSource,
  unique,
  spaceKey,
  time,
} from "./models.mjs";
import { compose, cosine, fuse } from "./text.mjs";

async function live(
  engine: MemoryEngine,
  scope: ReadScope,
  options: RecallOptions,
) {
  const results = new Map<string, Evidence>();
  if (options.sourceQueries?.length && (options.historical || options.at))
    throw Error("Live queries require current recall");
  for (const query of options.sourceQueries ?? []) {
    const rows = await engine.querySource(scope, query);
    const selected = rows.filter(
      (row) =>
        scope.permits(row.ref, options.allowedRefs) &&
        !engine.store.current(row.ref),
    );
    const texts = await engine.sources.read(
      scope,
      selected.map((r) => ({ ...r, text: null })),
    );
    for (const row of selected) {
      const key = refKey(row.ref);
      const text = texts.get(key);
      if (text != null && !engine.store.current(row.ref))
        results.set(key, {
          ref: row.ref,
          title: "Source",
          text,
          subject: row.speaker,
          speaker: row.speaker,
          occurredAt: row.occurredAt,
          score: 1,
          sources: [row.ref],
          requestOnly: true,
        });
    }
  }
  return results;
}
async function dense(
  engine: MemoryEngine,
  scope: ReadScope,
  query: string,
  limit: number,
  options: RecallOptions,
) {
  const embedding = engine.config.embedding!;
  const vectors = await embedding.embed([query]);
  if (vectors.length !== 1) throw Error("Embedding count mismatch");
  const best = new Map<string, { score: number; ref: Ref }>();
  for (const part of engine.store.vectors(scope)) {
    if (
      !scope.permits(part.ref, options.allowedRefs) ||
      !engine.store.active(part.ref, options.historical)
    )
      continue;
    const score = cosine(part.vector, vectors[0]);
    const key = refKey(part.ref);
    if (score > 0 && score > (best.get(key)?.score ?? 0))
      best.set(key, { ref: part.ref, score });
  }
  return [...best.values()]
    .sort((a, b) => b.score - a.score)
    .slice(0, limit)
    .map((v) => v.ref);
}
export async function recall(
  engine: MemoryEngine,
  scope: ReadScope,
  query: string,
  budget: number,
  options: RecallOptions,
) {
  positive(budget);
  const limit = positive(options.limit ?? 40),
    cap = Math.max(100, limit * 4);
  if (options.at) time(options.at);
  if (!scope.readSpaces.length || options.allowedRefs?.length === 0) return [];
  const transient = await live(engine, scope, options);
  const channels: Record<string, readonly Ref[]> = {
    lexical: engine.store.search(scope, query, cap, options.historical),
  };
  if (transient.size)
    channels.live = Array.from(transient.values(), (r) => r.ref);
  if (engine.config.embedding)
    channels.vector = await dense(engine, scope, query, cap, options);
  for (const [n, retriever] of (engine.config.retrievers ?? []).entries()) {
    channels["custom" + n] = (
      await retriever.retrieve(query, scope, cap)
    ).slice(0, cap);
  }
  if (options.trace)
    options.trace.channels = Object.fromEntries(
      Object.entries(channels).map(([key, v]) => [key, v.length]),
    );
  const ranked = fuse(Object.values(channels)).filter((c) =>
    scope.permits(c.ref, options.allowedRefs),
  );
  const refs = ranked.map((r) => r.ref);
  const resolved = await engine.reader.read(scope, refs, options);
  const items = new Map(resolved.map((r) => [refKey(r.evidence.ref), r]));
  const authorized: Evidence[] = [];
  for (const { ref, score } of ranked) {
    const key = refKey(ref),
      stored = items.get(key)?.evidence,
      e = stored ?? transient.get(key);
    if (!e || (options.layers && !options.layers.includes(e.layer ?? "source")))
      continue;
    if (
      stored &&
      e.sources.some(
        (r) => !engine.sources.get(r.connectionId).policy.indexContent,
      )
    )
      continue;
    authorized.push({ ...e, score });
  }
  if (options.expand) {
    const seen = new Set(authorized.map((e) => refKey(e.ref)));
    const extra = unique(authorized.flatMap((e) => e.sources)).filter(
      (r) => !seen.has(refKey(r)),
    );
    for (const row of await engine.reader.read(scope, extra, options)) {
      items.set(refKey(row.evidence.ref), row);
      if (!options.layers || options.layers.includes("source"))
        authorized.push(row.evidence);
    }
  }
  let ordered = authorized;
  const { reranker } = engine.config;
  const eligible = authorized.filter(
    (e) => !e.requestOnly && engine.sources.allowsModel(e.sources),
  );
  if (reranker && eligible.length) {
    const allowed = new Map(eligible.map((e) => [refKey(e.ref), e]));
    const selected = await reranker.rank(query, structuredClone(eligible));
    ordered = selected.map((ref) => {
      const e = allowed.get(refKey(ref));
      if (!e)
        throw new PermissionDenied(
          "Ranker expanded or duplicated candidate set",
        );
      allowed.delete(refKey(ref));
      return e;
    });
    ordered.push(...authorized.filter((e) => !eligible.includes(e)));
  }
  ordered = await checkEligibility(engine, scope, query, ordered);
  // External hooks may have awaited a withdrawal or promoted a transient source.
  const current = (e: Evidence) => {
    const resolved = items.get(refKey(e.ref));
    return resolved
      ? engine.reader.valid(resolved, options.historical)
      : !engine.store.current(e.ref);
  };
  const result = compose(
    query,
    ordered.filter(current),
    budget,
    options,
    engine.config.excerpt,
  );
  return result.filter(current);
}
