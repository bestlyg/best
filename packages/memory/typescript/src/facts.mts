import type { MemoryEngine } from "./engine.mjs";
import {
  type MemoryRecord,
  type ReadOptions,
  type ReadScope,
  type Evidence,
  type Ref,
  type Claim,
  MemoryRef,
  refKey,
  spaceKey,
  positive,
  time,
} from "./models.mjs";

export interface FactQuery extends ReadOptions {
  subject?: string;
  predicate?: string;
  context?: Record<string, string>;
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
  return engine.request(async () => {
    const rows = [...engine.store.records(scope, "fact")].filter(
      (r) =>
        (!options.subject || options.subject === r.subject) &&
        (!options.predicate || options.predicate === r.claims?.[0]?.predicate),
    );
    const evidence = await engine.readEvidenceBatch(
      scope,
      rows.map((r) => r.ref),
      options,
    );
    const byRef = new Map(evidence.map((e) => [refKey(e.ref), e]));
    const selected = resolveFacts(
      rows.filter((row) => byRef.has(refKey(row.ref))),
      options.context,
    );
    return selected.map((row) => ({
      ref: row.ref,
      subject: row.subject,
      claim: row.claims![0],
      evidence: byRef.get(refKey(row.ref))!,
    }));
  });
}
/** Traverse only verified facts in a single space; each returned path contains its citations. */
export async function factPaths(
  engine: MemoryEngine,
  scope: ReadScope,
  start: string,
  predicates: string[],
  options: FactQuery & { limit?: number } = {},
) {
  const limit = positive(options.limit ?? 40);
  if (!predicates.length) throw Error("Empty path");
  const facts = await readFacts(engine, scope, options);
  let paths: FactEvidence[][] = [[]];
  for (const predicate of predicates) {
    const next: FactEvidence[][] = [];
    for (const path of paths) {
      const prior = path.at(-1);
      const subject = prior ? prior.claim.value : start;
      for (const f of facts) {
        if (
          f.subject !== subject ||
          f.claim.predicate !== predicate ||
          path.some((node) => refKey(node.ref) === refKey(f.ref))
        )
          continue;
        if (prior && spaceKey(prior.ref.space) !== spaceKey(f.ref.space))
          continue;
        next.push([...path, f]);
        if (next.length >= limit) break;
      }
      if (next.length >= limit) break;
    }
    paths = next;
  }
  return paths;
}
