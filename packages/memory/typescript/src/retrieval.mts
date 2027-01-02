import { isDeepStrictEqual } from "node:util";
import { factPaths, FactPathLimitExceeded, type FactEvidence } from "./facts.mjs";
import { type Candidate, ReciprocalRankFusion } from "./fusion.mjs";
import { eligible as checkEligibility } from "./eligibility.mjs";
import type { MemoryEngine } from "./engine.mjs";
import {
  type CompositionDecision,
  type Evidence,
  type ReadScope,
  type RecallOptions,
  type Ref,
  createRecallRequest,
  refKey,
  spaceKey,
  positive,
  PermissionDenied,
  unique,
  time,
} from "./models.mjs";
import { recallStage } from "./recall-diagnostics.mjs";
import type { PreparedFactPath } from "./plugins/composers.mjs";
import { codePointBoundaries, compose } from "./text.mjs";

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
  const index = engine.config.vectors;
  if (!index || (index.hasChunks && !(await index.hasChunks(scope)))) return [];
  const vectors = await engine.config.embedding!.embed([query]);
  if (vectors.length !== 1) throw Error("Embedding count mismatch");
  const hits = await index.search(
    scope,
    vectors[0],
    Math.max(limit * 4, 64),
    options.historical ? options.allowedRefs : engine.store.candidates(scope, options.allowedRefs),
  );
  return hits
    .filter(
      (h) =>
        h.score > 0 &&
        scope.permits(h.ref, options.allowedRefs) &&
        engine.store.active(h.ref, options.historical),
    )
    .slice(0, limit)
    .map((h) => ({ ref: h.ref, score: h.score, channel: "vector" }));
}
function pathAssertions(path: readonly FactEvidence[]) {
  return path.map(({ ref, subject, claim, evidence }) => [
    spaceKey(ref.space),
    subject,
    claim.predicate,
    claim.value,
    claim.qualifiers?.conditions ?? {},
    evidence.validFrom,
    evidence.validUntil,
  ]);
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
  const trace = options.trace;
  if (trace && transient.size) trace.hasRequestOnlyCandidates = true;
  const decisions = trace?.composition;
  const composition = decisions && {
    composition: (decision: CompositionDecision) => { decisions.push(decision); },
  };
  const pipeline = engine.config.recallPipeline;
  if (pipeline) {
    const request = createRecallRequest({
      access: scope,
      query,
      budget,
      limit,
      allowedRefs: options.allowedRefs,
      at: options.at ?? new Date().toISOString(),
      historical: Boolean(options.historical),
      sourceQueries: options.sourceQueries ?? [],
      overhead: options.overhead,
      attributes: options.attributes,
      ...composition,
    });
    const resolvedCache = new Map<string, ReturnType<typeof engine.reader.read> extends Promise<infer U> ? U extends (infer V)[] ? V : never : never>();
    const supplementAnchors = new Map<string, ReadonlySet<string>>();
    let activeRefs: readonly Ref[] | undefined;
    let prepared:
      | { path: PreparedFactPath; fallback: () => Promise<Evidence[]> }
      | undefined;
    let delivered = await pipeline.run(
      request,
      async (refs) => {
        const rows = await engine.reader.read(scope, refs, options);
        for (const r of rows) {
          resolvedCache.set(refKey(r.evidence.ref), r);
          if (trace && r.evidence.requestOnly) trace.hasRequestOnlyCandidates = true;
        }
        return rows
          .map((r) => r.evidence)
          .filter((e) => !options.layers || options.layers.includes(e.layer ?? "source"));
      },
      [...transient.values()],
      {
        trace: options.trace,
        get activeRefs() {
          if (options.historical) return;
          return activeRefs ??= engine.store.candidates(scope, options.allowedRefs);
        },
        supplement: {
          async eligible(items) {
            const complete = items.map((item) => resolvedCache.get(refKey(item.ref))?.evidence ?? item);
            const approved = await checkEligibility(engine, scope, query, complete);
            return new Set(approved.map((item) => refKey(item.ref)));
          },
          canUseModel(item) {
            return !item.requestOnly && engine.sources.allowsModel(item.sources);
          },
          checkpoint() {
            const sequences = scope.readSpaces.map((space) => engine.store.seq(space));
            return () => scope.readSpaces.every(
              (space, index) => sequences[index] === engine.store.seq(space),
            );
          },
          record(ref, anchors) {
            supplementAnchors.set(refKey(ref), anchors);
          },
        },
        readFactPath: options.layers && !options.layers.includes("fact")
          ? undefined
          : async (plan, resolver, signal) => {
            if (signal.aborted || plan.hops.length > limit) return;
            const sequences = scope.readSpaces.map((space) => engine.store.seq(space));
            const current = () => scope.readSpaces.every(
              (space, index) => sequences[index] === engine.store.seq(space),
            );
            const pathLimit = 41;
            let paths;
            try {
              paths = await factPaths(engine, scope, plan.subject, plan.hops, {
                at: request.at,
                allowedRefs: request.allowedRefs,
                query: request.query,
                context: request.attributes,
                resolver,
                limit: pathLimit,
              });
            } catch (error) {
              if (error instanceof FactPathLimitExceeded) return "ambiguous";
              throw error;
            }
            if (signal.aborted || !paths.length || !current()) return;
            if (paths.length === pathLimit) return "ambiguous";
            const assertions = pathAssertions(paths[0]);
            if (!paths.every((path) => isDeepStrictEqual(pathAssertions(path), assertions)))
              return "ambiguous";
            for (const path of paths) {
              const evidence = path.map((node) => node.evidence);
              const cost = evidence.reduce((total, item, i) => total + request.cost(item, i), 0);
              if (cost <= budget) {
                return {
                  evidence,
                  current,
                  modelEligible: evidence.every((item) =>
                    !item.requestOnly && engine.sources.allowsModel(item.sources),
                  ),
                };
              }
            }
          },
        deliverFactPath(path, fallback) {
          prepared = { path, fallback };
          return path.evidence;
        },
      },
    );
    if (prepared?.path.evidence === delivered) {
      if (prepared.path.current()) {
        if (trace) trace.channels = { fact_path: delivered.length };
        recallStage(trace, "visible", delivered);
        return delivered;
      }
      delivered = await prepared.fallback();
    }
    const filtered = await checkEligibility(engine, scope, query, delivered);
    let visible = filtered.filter((e) => {
      const resolved = resolvedCache.get(refKey(e.ref));
      return resolved
        ? engine.reader.valid(resolved, options.historical)
        : !engine.store.current(e.ref);
    });
    if (supplementAnchors.size) {
      const visibleRefs = new Set(visible.map((item) => refKey(item.ref)));
      visible = visible.filter((item) => {
        const anchors = supplementAnchors.get(refKey(item.ref));
        return !anchors || [...anchors].some((anchor) => visibleRefs.has(anchor));
      });
    }
    recallStage(trace, "visible", visible);
    if (options.spanOffsets !== "codePoint") return visible;
    return visible.map((item) => {
      if (!item.spans?.length) return item;
      const key = refKey(item.ref);
      const original = resolvedCache.get(key)?.evidence ?? transient.get(key);
      if (!original) throw Error("Cannot locate source text for recalled spans");
      const boundaries = codePointBoundaries(original.text);
      const spans = item.spans.map((span) => {
        const startChar = boundaries.indexOf(span.startChar);
        const endChar = boundaries.indexOf(span.endChar);
        if (startChar < 0 || endChar <= startChar)
          throw new RangeError("Recall span does not align with Unicode source boundaries");
        return { startChar, endChar };
      });
      return { ...item, spans };
    });
  }
  const channels: Record<string, readonly Candidate[]> = {
    lexical: engine.store.search(scope, query, cap, options.historical),
  };
  if (transient.size)
    channels.live = Array.from(transient.values(), (r) => ({
      ref: r.ref,
      score: 1,
      channel: "live",
    }));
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
  const scoped = Object.values(channels).map((hits) =>
    hits.filter((c) => scope.permits(c.ref, options.allowedRefs)),
  );
  const candidates = new Set(scoped.flat().map((c) => refKey(c.ref)));
  const ranked = (engine.config.fusion ?? new ReciprocalRankFusion())
    .fuse(scoped)
    .sort((a, b) => b.score - a.score);
  for (const c of ranked) {
    if (!Number.isFinite(c.score) || !candidates.delete(refKey(c.ref)))
      throw new PermissionDenied("Invalid fusion candidate");
  }
  trace?.stages?.push(["fused", ranked.length]);
  const refs = ranked.map((r) => r.ref);
  const resolved = await engine.reader.read(scope, refs, options);
  if (trace && resolved.some(({ evidence }) => evidence.requestOnly)) trace.hasRequestOnlyCandidates = true;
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
  recallStage(trace, "resolved", authorized);
  if (options.expand) {
    const seen = new Set(authorized.map((e) => refKey(e.ref)));
    const extra = unique(authorized.flatMap((e) => e.sources)).filter(
      (r) => !seen.has(refKey(r)),
    );
    for (const row of await engine.reader.read(scope, extra, options)) {
      if (trace && row.evidence.requestOnly) trace.hasRequestOnlyCandidates = true;
      items.set(refKey(row.evidence.ref), row);
      if (!options.layers || options.layers.includes("source"))
        authorized.push(row.evidence);
    }
  }
  // An episode and its source often carry the same quotation. Preserve independent sources.
  const seen = new Set<string>();
  let ordered = authorized.filter((e) => {
    const key = JSON.stringify([
      e.ref.space.tenantId,
      e.ref.space.spaceId,
      e.subject,
      e.speaker,
      e.text,
      e.occurredAt,
      e.sources.map(refKey),
    ]);
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
  const { reranker } = engine.config;
  const eligible = ordered.filter(
    (e) => !e.requestOnly && engine.sources.allowsModel(e.sources),
  );
  if (reranker && eligible.length) {
    const allowed = new Map(eligible.map((e) => [refKey(e.ref), e]));
    const selected = await reranker.rank(query, structuredClone(eligible));
    const rankedEligible = selected.map((entry) => {
      const ref = "ref" in entry ? entry.ref : entry;
      const e = allowed.get(refKey(ref));
      if (!e)
        throw new PermissionDenied(
          "Ranker expanded or duplicated candidate set",
        );
      allowed.delete(refKey(ref));
      return e;
    });
    rankedEligible.push(...allowed.values());
    const accepted = new Set(eligible);
    let idx = 0;
    ordered = ordered.map((e) => (accepted.has(e) ? rankedEligible[idx++] : e));
  }
  recallStage(trace, "ranked", ordered);
  ordered = await checkEligibility(engine, scope, query, ordered);
  // External hooks may have awaited a withdrawal or promoted a transient source.
  const current = (e: Evidence) => {
    const resolved = items.get(refKey(e.ref));
    return resolved
      ? engine.reader.valid(resolved, options.historical)
      : !engine.store.current(e.ref);
  };
  const activeOrdered = ordered.filter(current);
  recallStage(trace, "composition_input", activeOrdered);
  const result = engine.config.composer
    ? [
        ...(await engine.config.composer.compose(
          createRecallRequest({
            access: scope,
            query,
            budget,
            limit,
            allowedRefs: options.allowedRefs,
            at: options.at ?? new Date().toISOString(),
            historical: Boolean(options.historical),
            sourceQueries: options.sourceQueries ?? [],
            overhead: options.overhead,
            attributes: options.attributes,
            ...composition,
          }),
          activeOrdered,
        )),
      ]
    : compose(
        query,
        activeOrdered,
        budget,
        options,
        engine.config.excerpt,
      );
  recallStage(trace, "composed", result);
  const visible = result.filter(current);
  recallStage(trace, "visible", visible);
  return visible;
}
