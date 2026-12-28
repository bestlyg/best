import { factLayer } from "./plugins/layers.mjs";
import type { MemoryEngine } from "./engine.mjs";
import type { FactResolver } from "./ports.mjs";
import {
  type MemoryRecord,
  type ReadOptions,
  type ReadScope,
  type Evidence,
  type Claim,
  MemoryRef,
  nonempty,
  refKey,
  spaceKey,
  positive,
  time,
} from "./models.mjs";

export interface FactQuery extends ReadOptions {
  subject?: string;
  predicate?: string;
  context?: Record<string, string>;
  resolver?: FactResolver;
}
export interface FactEvidence {
  ref: MemoryRef;
  subject: string;
  claim: Claim;
  evidence: Evidence;
}
function applicable(claim: Claim, context: Record<string, string>) {
  const constraints = claim.qualifiers?.conditions;
  if (constraints == null) return true;
  return (
    typeof constraints === "object" &&
    !Array.isArray(constraints) &&
    Object.entries(constraints).every(
      ([k, v]) => Object.hasOwn(context, k) && context[k] === v,
    )
  );
}
/** A correction must be explicit and itself visible. Cyclic disputes retain both sides. */
export function resolveFacts(
  rows: MemoryRecord[],
  context: Record<string, string> = {},
) {
  const groups = new Map<string, MemoryRecord[]>();
  for (const row of rows) {
    const claim = row.claims?.[0];
    if (!claim || !applicable(claim, context)) continue;
    const key = JSON.stringify([
      spaceKey(row.ref.space),
      row.subject,
      claim.predicate,
      claim.qualifiers?.conditions ?? {},
    ]);
    const group = groups.get(key) ?? [];
    group.push(row);
    groups.set(key, group);
  }
  const selected: MemoryRecord[] = [];
  for (const group of groups.values()) {
    const links = new Map<string, Set<string>>();
    for (const row of group) {
      const targets = new Set<string>();
      const q = row.claims![0].qualifiers ?? {};
      if (Array.isArray(q.links))
        for (const link of q.links) {
          if (!Array.isArray(link)) continue;
          const [kind, id, version] = link;
          if (
            typeof kind === "string" &&
            ["corrects", "invalidates", "supersedes"].includes(kind) &&
            typeof id === "string" &&
            typeof version === "number"
          ) {
            targets.add(refKey(new MemoryRef(row.ref.space, id, version)));
          }
        }
      if (q.corrects_value != null && row.effectiveFrom) {
        for (const other of group)
          if (
            other.effectiveFrom &&
            time(other.effectiveFrom) < time(row.effectiveFrom) &&
            JSON.stringify(other.claims![0].value) ===
              JSON.stringify(q.corrects_value)
          )
            targets.add(refKey(other.ref));
      }
      links.set(refKey(row.ref), targets);
    }
    function reaches(start: string, end: string) {
      const todo = [start],
        seen = new Set<string>();
      while (todo.length) {
        const r = todo.pop()!;
        if (r === end) return true;
        if (seen.has(r)) continue;
        seen.add(r);
        todo.push(...(links.get(r) ?? []));
      }
      return false;
    }
    const hidden = new Set<string>();
    for (const [key, edges] of links)
      for (const to of edges) if (!reaches(to, key)) hidden.add(to);
    selected.push(...group.filter((r) => !hidden.has(refKey(r.ref))));
  }
  return selected;
}
export async function readFacts(
  engine: MemoryEngine,
  scope: ReadScope,
  options: FactQuery = {},
): Promise<FactEvidence[]> {
  return readSelectedFacts(engine, scope, options);
}

async function readSelectedFacts(
  engine: MemoryEngine,
  scope: ReadScope,
  options: FactQuery,
  predicates?: ReadonlySet<string>,
  selectRows?: (rows: MemoryRecord[]) => MemoryRecord[],
): Promise<FactEvidence[]> {
  return engine.request(async () => {
    const { context, resolver, ...readOptions } = options;
    const filter = options.predicate
      ? new Set(
          predicates && !predicates.has(options.predicate)
            ? []
            : [options.predicate],
        )
      : predicates;
    const fieldFilter = filter && { field: "predicate", values: filter };
    const candidates = [...engine.store.layerRecords(scope, factLayer, fieldFilter)].filter(
      (r) => factLayer.accepts(r) && (!options.subject || options.subject === r.subject),
    );
    const rows = selectRows ? selectRows(candidates) : candidates;
    const evidence = await engine.readEvidenceBatch(
      scope,
      rows.map((r) => r.ref),
      readOptions,
    );
    const byRef = new Map(evidence.map((e) => [refKey(e.ref), e]));
    const visible = rows.filter((row) => byRef.has(refKey(row.ref)));
    const selected = resolver
      ? resolver.select(visible, context)
      : resolveFacts(visible, context);
    const authorized = new Map(visible.map((row) => [refKey(row.ref), row]));
    const verified = [
      ...new Set(selected.map((row) => refKey(row.ref))),
    ].flatMap((ref) => {
      const row = authorized.get(ref);
      return row?.claims?.length ? [row] : [];
    });
    return verified.map((row) => ({
      ref: row.ref,
      subject: row.subject,
      claim: row.claims![0],
      evidence: byRef.get(refKey(row.ref))!,
    }));
  });
}
export interface FactHop {
  predicate: string;
  reverse?: boolean;
}

export interface FactPathPlan {
  subject: string;
  hops: readonly FactHop[];
}

export class FactPathLimitExceeded extends RangeError {}

function reachableFactRows(
  rows: MemoryRecord[],
  scope: ReadScope,
  start: string,
  steps: readonly FactHop[],
): MemoryRecord[] {
  // Use metadata only to bound the evidence read. All included versions still pass the normal reader.
  const located = rows.flatMap((row) => {
    const claim = row.claims?.[0];
    if (!claim) return [];
    const space = spaceKey(row.ref.space);
    return [
      {
        row,
        claim,
        space,
        group: JSON.stringify([space, row.subject, claim.predicate]),
      },
    ];
  });
  const groups = new Set<string>();
  let frontier = new Map(
    scope.readSpaces.map((space) => [spaceKey(space), new Set([start])]),
  );
  for (const { predicate, reverse } of steps) {
    const next = new Map<string, Set<string>>();
    for (const { row, claim, space, group } of located) {
      if (claim.predicate !== predicate) continue;
      const here = reverse ? claim.value : row.subject;
      if (typeof here !== "string" || !frontier.get(space)?.has(here)) continue;
      // Reverse lookups must also read conflicting values for the same subject and predicate.
      groups.add(group);
      const there = reverse ? row.subject : claim.value;
      if (typeof there !== "string") continue;
      let endpoints = next.get(space);
      if (!endpoints) {
        endpoints = new Set();
        next.set(space, endpoints);
      }
      endpoints.add(there);
    }
    if (!next.size) break;
    frontier = next;
  }
  return located.filter(({ group }) => groups.has(group)).map(({ row }) => row);
}

/** Traverse authorized facts within one space. The result limit applies to complete paths. */
export async function factPaths(
  engine: MemoryEngine,
  scope: ReadScope,
  start: string,
  hops: readonly (string | FactHop)[],
  options: FactQuery & { limit?: number; maxVisits?: number } = {},
): Promise<FactEvidence[][]> {
  const limit = positive(options.limit ?? 40);
  const maxVisits = positive(options.maxVisits ?? 100_000);
  nonempty(start);
  if (!hops.length) throw Error("Empty path");
  const indexes = new Map<string, Map<string, FactEvidence[]>>();
  const predicates = new Set<string>();
  const key = (predicate: string, reverse: boolean) =>
    JSON.stringify([predicate, reverse]);
  const steps = hops.map((hop) => {
    const step =
      typeof hop === "string" ? { predicate: hop, reverse: false } : hop;
    nonempty(step.predicate);
    predicates.add(step.predicate);
    if (step.reverse !== undefined && typeof step.reverse !== "boolean")
      throw new TypeError("Invalid fact hop direction");
    const kind = key(step.predicate, step.reverse === true);
    let edges = indexes.get(kind);
    if (!edges) {
      edges = new Map();
      indexes.set(kind, edges);
    }
    return { predicate: step.predicate, reverse: step.reverse === true, edges };
  });
  const selectRows =
    !options.resolver || options.resolver.selectionScope === "subject-predicate"
      ? (rows: MemoryRecord[]) => reachableFactRows(rows, scope, start, steps)
      : undefined;
  for (const fact of await readSelectedFacts(
    engine,
    scope,
    options,
    predicates,
    selectRows,
  )) {
    for (const [index, endpoint] of [
      [indexes.get(key(fact.claim.predicate, false)), fact.subject],
      [indexes.get(key(fact.claim.predicate, true)), fact.claim.value],
    ] as const) {
      if (!index || typeof endpoint !== "string") continue;
      let edges = index.get(endpoint);
      if (!edges) {
        edges = [];
        index.set(endpoint, edges);
      }
      edges.push(fact);
    }
  }

  const matches: FactEvidence[][] = [];
  const path: FactEvidence[] = [];
  const visited = new Set<string>();
  const pending = [(steps[0].edges.get(start) ?? []).values()];
  let visits = 0;
  while (pending.length) {
    const depth = pending.length - 1;
    const { value: fact, done } = pending[depth].next();
    if (done) {
      pending.pop();
      const leaving = path.pop();
      if (leaving) visited.delete(refKey(leaving.ref));
      continue;
    }
    if (++visits > maxVisits)
      throw new FactPathLimitExceeded("Fact path visit limit exceeded");
    const ref = refKey(fact.ref);
    if (
      visited.has(ref) ||
      (path.length && spaceKey(path[0].ref.space) !== spaceKey(fact.ref.space))
    )
      continue;
    if (depth === steps.length - 1) {
      matches.push([...path, fact]);
      if (matches.length === limit) break;
      continue;
    }
    const endpoint = steps[depth].reverse ? fact.subject : fact.claim.value;
    if (typeof endpoint !== "string") continue;
    const next = steps[depth + 1].edges.get(endpoint);
    if (!next?.length) continue;
    path.push(fact);
    visited.add(ref);
    pending.push(next.values());
  }
  return matches;
}
