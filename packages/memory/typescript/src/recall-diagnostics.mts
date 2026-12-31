import type { Evidence, RecallTrace } from "./models.mjs";

interface EvidenceStage {
  name: string;
  items: readonly Evidence[];
}

// Evaluation-only observation. The SDK's RecallTrace stays anonymous.
const evidenceStages = new WeakMap<RecallTrace, EvidenceStage[]>();

export function captureRecallEvidence(trace: RecallTrace): readonly EvidenceStage[] {
  const stages: EvidenceStage[] = [];
  evidenceStages.set(trace, stages);
  return stages;
}

export function recallStage(trace: RecallTrace | undefined, name: string, items: readonly Evidence[]) {
  if (!trace) return;
  trace.stages?.push([name, items.length]);
  if (items.some((item) => item.requestOnly)) trace.hasRequestOnlyCandidates = true;
  evidenceStages.get(trace)?.push({ name, items: [...items] });
}
