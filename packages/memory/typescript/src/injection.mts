import type { MemoryEngine } from "./engine.mjs";
import {
  type ReadScope,
  type Ref,
  type SpaceRef,
  type Evidence,
  type SourceRef,
  type SourceQuery,
  type Position,
  type Timestamp,
  nonempty,
  positive,
  time,
  refKey,
  isSource,
  spaceKey,
} from "./models.mjs";
export interface ContextRequest {
  requestId: string;
  query: string;
  sessionId?: string;
  task?: string;
  attributes?: Record<string, string>;
}
export interface CurrentMemory {
  space: SpaceRef;
  memoryId: string;
}
export interface InjectionRule {
  key: string;
  target: string | CurrentMemory | SourceRef | SourceQuery;
  lifetime?: "persistent" | "session" | "request";
  owner?: string;
  task?: string;
  required?: boolean;
  startsAt?: Timestamp;
  endsAt?: Timestamp;
  onRecallHit?: boolean;
  sourceSpans?: Position[];
}
export interface ContextItem {
  key: string;
  text: string;
  evidence?: Evidence;
}
export interface ResolvedContext {
  items: ContextItem[];
  missing: {
    key: string;
    reason: "budget" | "unavailable";
    required: boolean;
  }[];
}
const priority = { persistent: 0, session: 1, request: 2 };
function matches(rule: InjectionRule, req: ContextRequest, now: number) {
  const lifetime = rule.lifetime ?? "persistent";
  nonempty(rule.key);
  if (
    !Object.hasOwn(priority, lifetime) ||
    (lifetime === "persistent" ? rule.owner !== undefined : !rule.owner)
  )
    throw Error("Invalid injection rule owner");
  if (rule.startsAt && rule.endsAt && time(rule.startsAt) >= time(rule.endsAt))
    throw Error("Invalid rule window");
  if (
    rule.onRecallHit &&
    (typeof rule.target === "string" || !("memoryId" in rule.target))
  )
    throw Error("Recall trigger requires memory");
  if (
    rule.sourceSpans?.length &&
    (typeof rule.target === "string" || !("sourceId" in rule.target))
  )
    throw Error("Expected source target");
  return (
    (lifetime !== "session" || req.sessionId === rule.owner) &&
    (lifetime !== "request" || req.requestId === rule.owner) &&
    (!rule.task || rule.task === req.task) &&
    (!rule.startsAt || time(rule.startsAt) <= now) &&
    (!rule.endsAt || time(rule.endsAt) > now)
  );
}
function project(e: Evidence, spans?: Position[]): Evidence | undefined {
  if (!spans?.length) return e;
  const chars = Array.from(e.text);
  let previous = 0;
  const excerpts = [];
  for (const { startChar, endChar } of spans) {
    if (
      !Number.isSafeInteger(startChar) ||
      !Number.isSafeInteger(endChar) ||
      startChar < previous ||
      startChar >= endChar ||
      endChar > chars.length
    )
      return;
    excerpts.push(chars.slice(startChar, endChar).join(""));
    previous = endChar;
  }
  return { ...e, spans, text: excerpts.join("\n…\n") };
}
export async function resolveContext(
  engine: MemoryEngine,
  scope: ReadScope,
  request: ContextRequest,
  rules: readonly InjectionRule[],
  budget: number,
  allowedRefs?: readonly Ref[],
  visible?: readonly Ref[],
): Promise<ResolvedContext> {
  return engine.request(async () => {
    nonempty(request.requestId);
    positive(budget);
    const now = Date.now();
    const active = structuredClone(rules).filter((rule) =>
      matches(rule, request, now),
    );
    const hits = active.some((r) => r.onRecallHit)
      ? await engine.recall(scope, request.query, budget, { allowedRefs })
      : [];
    const groups = new Map<string, InjectionRule[]>();
    for (const rule of active) {
      const t = rule.target;
      if (
        rule.onRecallHit &&
        typeof t !== "string" &&
        "memoryId" in t &&
        !hits.some(
          (e) =>
            !isSource(e.ref) &&
            e.ref.memoryId === t.memoryId &&
            spaceKey(e.ref.space) === spaceKey(t.space),
        )
      )
        continue;
      const group = groups.get(rule.key) ?? [];
      group.push(rule);
      groups.set(rule.key, group);
    }
    const winners = [...groups.values()]
      .map((g) => {
        const order = (r: InjectionRule) =>
          priority[r.lifetime ?? "persistent"];
        g.sort((a, b) => order(b) - order(a));
        if (g.length > 1 && order(g[0]) === order(g[1]))
          throw Error("Ambiguous injection rule");
        return g[0];
      })
      .sort((a, b) => Number(!!b.required) - Number(!!a.required));
    const targets = new Map<string, Ref>(),
      live = new Map<string, Evidence[]>();
    for (const { key, target: t } of winners) {
      if (typeof t === "string") {
        nonempty(t);
        continue;
      }
      if (!scope.canRead(t.space)) continue;
      if ("memoryId" in t) {
        const ref = engine.store.current({ ...t, version: 1 })?.ref;
        if (ref && scope.permits(ref, visible)) targets.set(key, ref);
      } else if ("sourceId" in t) targets.set(key, t);
      else
        live.set(
          key,
          (
            await engine.recall(scope, t.query, Number.MAX_SAFE_INTEGER, {
              sourceQueries: [t],
              allowedRefs,
            })
          ).filter(
            (e) =>
              e.requestOnly &&
              isSource(e.ref) &&
              e.ref.connectionId === t.connectionId &&
              spaceKey(e.ref.space) === spaceKey(t.space),
          ),
        );
    }
    const evidence = await engine.readEvidenceBatch(
      scope,
      [...targets.values()],
      { allowedRefs, query: request.query },
    );
    const out: ResolvedContext = { items: [], missing: [] };
    for (const { key, target, required = false, sourceSpans } of winners) {
      const ref = targets.get(key);
      const items: ContextItem[] = [];
      if (typeof target === "string") items.push({ key, text: target });
      else
        for (const e of live.get(key) ??
          evidence.filter((e) => ref && refKey(ref) === refKey(e.ref))) {
          if (e.requestOnly && live.has(key) && engine.store.current(e.ref))
            continue;
          const selected = project(e, sourceSpans);
          if (selected)
            items.push({ key, text: selected.text, evidence: selected });
        }
      const cost = items.reduce((n, t) => n + Array.from(t.text).length, 0);
      if (!items.length || cost > budget)
        out.missing.push({
          key,
          required,
          reason: items.length ? "budget" : "unavailable",
        });
      else {
        out.items.push(...items);
        budget -= cost;
      }
    }
    return out;
  });
}
