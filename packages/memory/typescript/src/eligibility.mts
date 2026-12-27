import type { MemoryEngine } from "./engine.mjs";
import {
  type ReadScope,
  type Evidence,
  type SourceTimeWindow,
  refKey,
  spaceKey,
  time,
} from "./models.mjs";

function snapshot(engine: MemoryEngine, scope: ReadScope) {
  const now = Date.now();
  return [...engine.store.records(scope)].filter(
    (row) =>
      row.useRestrictions?.length && engine.reader.lineage(scope, row.ref, now),
  );
}
/** Verify restrictions against complete bodies before any truncation or prompt injection. */
export async function eligible(
  engine: MemoryEngine,
  scope: ReadScope,
  query: string,
  items: Evidence[],
) {
  const guards = snapshot(engine, scope);
  if (!guards.length || !items.length) return items;
  const windows = new Map<string, SourceTimeWindow[]>();
  const natural: string[] = [];
  const key = (s: string, connection: string) =>
    JSON.stringify([s, connection]);
  for (const row of guards) {
    for (const rule of row.useRestrictions!) {
      if (typeof rule === "string") natural.push(rule);
      else {
        const k = key(spaceKey(row.ref.space), rule.connectionId);
        const group = windows.get(k) ?? [];
        group.push(rule);
        windows.set(k, group);
      }
    }
  }
  const permitted = items.filter((e) =>
    e.sources.every((ref) => {
      const rules = windows.get(key(spaceKey(ref.space), ref.connectionId));
      if (!rules) return true;
      const at = engine.store.get(ref)?.occurredAt;
      return (
        !!at &&
        rules.every(
          (rule) =>
            (!rule.start || time(at) >= time(rule.start)) &&
            (!rule.stop || time(at) < time(rule.stop)),
        )
      );
    }),
  );
  if (!natural.length || !permitted.length) return permitted;
  const { model } = engine.config;
  if (!model) return [];
  const visible = await engine.reader.read(
    scope,
    guards.map((r) => r.ref),
  );
  if (
    visible.length !== guards.length ||
    visible.some((r) => !engine.sources.allowsModel(r.evidence.sources))
  )
    return [];
  const available = permitted.filter(
    (e) => !e.requestOnly && engine.sources.allowsModel(e.sources),
  );
  if (!available.length) return [];
  const keep = model.generate
    ? await model.generate("eligibility", {
        query,
        restrictions: natural,
        texts: available.map((e) => e.text),
      })
    : await callModelJson(
        model,
        "Return a JSON array of 0-based integer indices of candidate texts that comply with all restrictions.",
        JSON.stringify({
          query,
          restrictions: natural,
          texts: available.map((e) => e.text),
        }),
        { type: "array", items: { type: "integer" } },
        "eligibility",
      );
  if (
    !Array.isArray(keep) ||
    keep.some(
      (i) =>
        typeof i !== "number" ||
        !Number.isInteger(i) ||
        i < 0 ||
        i >= available.length,
    )
  )
    throw Error("Invalid eligibility decision");
  const after = snapshot(engine, scope);
  if (
    guards.length !== after.length ||
    after.some((g, i) => refKey(g.ref) !== refKey(guards[i].ref))
  )
    return [];
  return available.filter((_, i) => keep.includes(i));
}
import { callModelJson } from "./ports.mjs";
