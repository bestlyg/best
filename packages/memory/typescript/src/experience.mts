import { actionTraceLayer, feedbackLayer } from "./plugins/layers.mjs";
import {
  type AccessContext,
  type SourceRef,
  type Ref,
  type Claim,
  type ReadScope,
  MemoryRef,
  identity,
  nonempty,
  unique,
  spaceKey,
  PermissionDenied,
  refKey,
} from "./models.mjs";
import type { MemoryEngine } from "./engine.mjs";
export interface ExecutionFeedback {
  executionId: string;
  succeeded: boolean;
  observations: SourceRef[];
  reward?: number;
  environmentId?: string;
}
export interface MemoryUsage {
  ref: MemoryRef;
  stage: "retrieved" | "injected" | "applied";
}
function outcome(feedback: ExecutionFeedback): Claim {
  nonempty(feedback.executionId);
  if (
    typeof feedback.succeeded !== "boolean" ||
    (feedback.reward !== undefined && !Number.isFinite(feedback.reward))
  )
    throw Error("Invalid execution outcome");
  if (feedback.environmentId !== undefined) nonempty(feedback.environmentId);
  return {
    predicate: "execution.succeeded",
    value: feedback.succeeded,
    qualifiers: {
      execution_id: feedback.executionId,
      reward: feedback.reward ?? null,
      execution_environment: feedback.environmentId ?? null,
    },
  };
}
/** An outcome is about the execution. It never changes the score or content of a memory. */
export async function recordFeedback(
  engine: MemoryEngine,
  access: AccessContext,
  usage: MemoryUsage,
  feedback: ExecutionFeedback,
) {
  const { ref, stage } = usage;
  access.requireWrite(ref.space);
  if (!["retrieved", "injected", "applied"].includes(stage))
    throw Error("Invalid usage stage");
  const evidence = await engine.readEvidence(access, ref);
  if (!evidence || evidence.layer === "feedback")
    throw new PermissionDenied("Ineligible feedback target");
  const claim = outcome(feedback);
  const key = identity(
    "feedback",
    feedback.executionId,
    ref.memoryId,
    String(ref.version),
  );
  return engine.publish(access, {
    operationId: key,
    expectedVersion: 0,
    record: {
      ref: new MemoryRef(ref.space, key, 1),
      layer: feedbackLayer.id,
      title: evidence.title,
      subject: evidence.subject,
      speaker: access.principalId,
      content:
        evidence.title +
        " [" +
        stage +
        "] execution succeeded=" +
        String(feedback.succeeded),
      parents: [ref],
      sources: feedback.observations,
      claims: [{ ...claim, qualifiers: { ...claim.qualifiers, stage } }],
    },
  });
}
export interface TraceOptions {
  allowedRefs?: readonly Ref[];
  taskIntent?: string;
  feedback?: ExecutionFeedback;
  executionReceipts?: SourceRef[];
}
export async function recordActionTrace(
  engine: MemoryEngine,
  access: AccessContext,
  messages: SourceRef[],
  options: TraceOptions = {},
) {
  const sources = [...messages, ...(options.feedback?.observations ?? [])];
  const receipts = options.executionReceipts ?? [];
  if (
    !messages.length ||
    unique(sources).length !== sources.length ||
    unique(receipts).length !== receipts.length ||
    receipts.some((r) => !messages.some((s) => refKey(s) === refKey(r)))
  )
    throw Error("Invalid action sources");
  const space = sources[0].space;
  access.requireWrite(space);
  if (
    sources.some(
      (s) =>
        spaceKey(s.space) !== spaceKey(space) ||
        !access.permits(s, options.allowedRefs),
    )
  )
    throw new PermissionDenied("Trajectory requires one authorized space");
  const evidence = await engine.readEvidenceBatch(access, sources, {
    allowedRefs: options.allowedRefs,
  });
  if (evidence.length !== sources.length || evidence.some((e) => e.requestOnly))
    throw new PermissionDenied("Ineligible trajectory source");
  const rows = evidence
    .slice(0, messages.length)
    .map((e) => JSON.parse(e.text));
  const request = rows.find((m) => m.role === "user")?.content;
  nonempty(request);
  if (
    options.taskIntent !== undefined &&
    (!options.taskIntent.trim() || !request.includes(options.taskIntent))
  )
    throw Error("Task intent must be a request excerpt");
  const calls = new Map<
    string,
    { call: number; name: string; args: string; returns: number[] }
  >();
  for (const [i, row] of rows.entries()) {
    if (row.role === "assistant")
      for (const tool of row.tool_calls ?? []) {
        nonempty(tool.id);
        nonempty(tool.function?.name);
        if (calls.has(tool.id)) throw Error("Duplicate tool call ID");
        calls.set(tool.id, {
          call: i,
          name: tool.function.name,
          args: tool.function.arguments,
          returns: [],
        });
      }
    if (row.role === "tool") calls.get(row.tool_call_id)?.returns.push(i);
  }
  const actions = [...calls.values()].filter((c) => c.returns.length);
  if (!actions.length) return;
  const key = identity(
    "action-trace",
    ...sources.map((s) =>
      identity(s.connectionId, s.sourceId, s.sourceVersion),
    ),
  );
  const claims: Claim[] = [
    {
      predicate: "execution.action_sources",
      value: actions.map((a) => [a.call, ...a.returns]),
    },
  ];
  if (receipts.length)
    claims.push({
      predicate: "execution.action_receipts",
      value: receipts.map((r) =>
        messages.findIndex((s) => refKey(r) === refKey(s)),
      ),
    });
  if (options.feedback) claims.push(outcome(options.feedback));
  return engine.publish(access, {
    expectedVersion: 0,
    operationId: key,
    record: {
      ref: new MemoryRef(space, key, 1),
      sources,
      claims,
      layer: actionTraceLayer.id,
      subject: access.principalId,
      speaker: access.principalId,
      title: options.taskIntent ?? request,
      content: JSON.stringify({
        request,
        observed_actions: actions.map((a) => ({
          name: a.name,
          arguments: a.args,
        })),
        task_succeeded: options.feedback?.succeeded,
      }),
    },
  });
}
export async function readActionStep(
  engine: MemoryEngine,
  scope: ReadScope,
  ref: MemoryRef,
  index: number,
  allowedRefs?: readonly Ref[],
) {
  const trace = await engine.readEvidence(scope, ref, { allowedRefs });
  if (trace?.layer !== "action_trace") return [];
  const record = engine.store.get(ref);
  if (!record || !("claims" in record)) return [];
  const steps = record.claims?.find(
    (c) => c.predicate === "execution.action_sources",
  )?.value;
  if (!Array.isArray(steps) || !Array.isArray(steps[index])) return [];
  const refs = steps[index].map((i) => trace.sources[Number(i)]);
  const result = await engine.readEvidenceBatch(scope, [ref, ...refs], {
    allowedRefs,
  });
  return result.length === refs.length + 1 ? result.slice(1) : [];
}
