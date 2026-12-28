import type { LayerDefinition } from "../layers.mjs";
import type { Claim, MemoryRecord } from "../models.mjs";
import { isJson } from "../models.mjs";

function isAtomicFact(
  row: Readonly<MemoryRecord>,
): row is MemoryRecord & { claims: [Claim] } {
  const claim = row.claims?.[0];
  return (
    typeof row.subject === "string" &&
    !!row.subject.trim() &&
    Array.isArray(row.claims) &&
    row.claims.length === 1 &&
    !!claim &&
    typeof claim.predicate === "string" &&
    !!claim.predicate.trim() &&
    isJson(claim.value) &&
    (claim.qualifiers === undefined ||
      (!!claim.qualifiers &&
        typeof claim.qualifiers === "object" &&
        !Array.isArray(claim.qualifiers) &&
        isJson(claim.qualifiers)))
  );
}

export const factLayer = {
  id: "fact",
  indexes: { predicate: "claims[0].predicate" },
  accepts: isAtomicFact,
  render(record) {
    const { predicate, value } = record.claims![0];
    return `[${record.subject} · ${predicate}] ${typeof value === "string" ? value : JSON.stringify(value)}`;
  },
} as const satisfies LayerDefinition;

export const actionTraceLayer = {
  id: "action_trace",
  accepts(record) {
    const count = record.sources?.length ?? 0;
    const index = (n: unknown) =>
      typeof n === "number" && Number.isSafeInteger(n) && n >= 0 && n < count;
    const claims = record.claims;
    if (
      !Array.isArray(claims) ||
      !claims.every(
        (c) => c && typeof c.predicate === "string" && isJson(c.value),
      )
    )
      return false;
    const steps = claims.filter(
      (c) => c.predicate === "execution.action_sources",
    );
    const receipts = claims.filter(
      (c) => c.predicate === "execution.action_receipts",
    );
    const outcomes = claims.filter(
      (c) => c.predicate === "execution.succeeded",
    );
    return (
      steps.length === 1 &&
      Array.isArray(steps[0].value) &&
      steps[0].value.length > 0 &&
      steps[0].value.every(
        (s) => Array.isArray(s) && s.length >= 2 && s.every(index),
      ) &&
      receipts.length <= 1 &&
      receipts.every((c) => Array.isArray(c.value) && c.value.every(index)) &&
      outcomes.length <= 1 &&
      outcomes.every((c) => typeof c.value === "boolean")
    );
  },
} as const satisfies LayerDefinition;

export const feedbackLayer = {
  id: "feedback",
  accepts(record) {
    const result = record.claims?.[0];
    const stage = result?.qualifiers?.stage;
    const executionId = result?.qualifiers?.execution_id;
    return (
      record.parents?.length === 1 &&
      record.claims?.length === 1 &&
      result?.predicate === "execution.succeeded" &&
      typeof result.value === "boolean" &&
      typeof executionId === "string" &&
      !!executionId &&
      (stage === "retrieved" || stage === "injected" || stage === "applied")
    );
  },
} as const satisfies LayerDefinition;

export const builtinLayers: readonly LayerDefinition[] = [
  factLayer,
  actionTraceLayer,
  feedbackLayer,
  ...[
    "episode",
    "knowledge",
    "skill",
    "caution",
    "example",
    "profile_evolution",
    "summary",
    "scene",
    "lesson",
  ].map((id) => ({ id })),
];
