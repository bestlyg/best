/** JSON vocabulary shared with the Python HTTP adapter. Tenant IDs come only from the resolver. */
import { z } from "zod";
import {
  type ReadScope,
  type Ref,
  type Source,
  type CommitReceipt,
  type Evidence,
  SourceRef,
  SpaceRef,
  MemoryRef,
  isSource,
  PermissionDenied,
} from "./models.mjs";

export const id = z.string().min(1).max(512);
export const count = z.number().int().positive();
export const dateTime = z.iso.datetime({ offset: true });
export const memory = z.strictObject({
  kind: z.literal("memory"),
  space_id: id,
  memory_id: id,
  version: count,
});
export const source = z.strictObject({
  kind: z.literal("source"),
  space_id: id,
  connection_id: id,
  source_id: id,
  source_version: id,
});
export const identity = z.discriminatedUnion("kind", [memory, source]);
export const scoped = {
  spaces: z.array(id).nullish(),
  allowed_refs: z.array(identity).nullish(),
};
export const attributes = z.record(id, z.string().min(1)).nullish();
export const request = {
  ...scoped,
  request_id: id.nullish(),
  query: z.string().default(""),
  task: id.nullish(),
  session_id: id.nullish(),
  data: z.record(z.string(), z.json()).nullish(),
  attributes,
};
export const batch = {
  sources: z
    .array(
      z.strictObject({
        connection_id: id.default("inline"),
        source_id: id,
        source_version: id,
        locator: z.record(z.string(), z.json()).default({}),
        speaker: z.string().default(""),
        occurred_at: dateTime.nullish(),
        text: z.string().nullish(),
        withdrawn: z.boolean().default(false),
        expected_previous_version: id.nullish(),
      }),
    )
    .min(1),
  wait_for: z.enum(["accepted", "published", "indexed"]).default("published"),
};
export const temporal = {
  historical: z.boolean().default(false),
  at: dateTime.nullish(),
};
export const outcome = {
  execution_id: id,
  succeeded: z.boolean(),
  observations: z.array(source).min(1),
  reward: z.number().nullish(),
  environment_id: id.nullish(),
};
export const recall = z.strictObject({
  ...scoped,
  ...temporal,
  query: z.string(),
  budget: count,
  limit: count.default(40),
  layout: z.enum(["body", "timestamped_lines"]).default("body"),
  attributes,
  include_trace: z.boolean().default(false),
  include_composition: z.boolean().default(false),
  source_queries: z
    .array(
      z.strictObject({
        space_id: id,
        connection_id: id,
        parameters: z.record(z.string(), z.json()).default({}),
      }),
    )
    .default([]),
});
type Identity = z.output<typeof identity>;
export function sourceRef(t: string, r: z.output<typeof source>) {
  return new SourceRef(
    new SpaceRef(t, r.space_id),
    r.connection_id,
    r.source_id,
    r.source_version,
  );
}
export function refOf(t: string, r: Identity) {
  return r.kind === "source"
    ? sourceRef(t, r)
    : new MemoryRef(new SpaceRef(t, r.space_id), r.memory_id, r.version);
}
export function payload(r: Ref): Identity {
  return isSource(r)
    ? {
        kind: "source",
        space_id: r.space.spaceId,
        connection_id: r.connectionId,
        source_id: r.sourceId,
        source_version: r.sourceVersion,
      }
    : {
        kind: "memory",
        space_id: r.space.spaceId,
        memory_id: r.memoryId,
        version: r.version,
      };
}
export function receipt(r: CommitReceipt) {
  return { operation_id: r.operationId, ref: payload(r.ref), seq: r.seq };
}
export function evidence(e: Evidence) {
  const pos = (p: { startChar: number; endChar: number }) => ({
    start_char: p.startChar,
    end_char: p.endChar,
  });
  return {
    ref: payload(e.ref),
    text: e.text,
    title: e.title,
    subject: e.subject,
    speaker: e.speaker,
    occurred_at: e.occurredAt ?? null,
    score: e.score,
    layer: e.layer ?? null,
    ...(e.data && { data: e.data }),
    ...(e.layerStatus && { layer_status: e.layerStatus }),
    valid_from: e.validFrom ?? null,
    valid_until: e.validUntil ?? null,
    spans: e.spans?.map(pos) ?? [],
    request_only: !!e.requestOnly,
    sources: e.sources.map(payload),
    source_selectors:
      e.sourceSelectors?.map((s) => ({
        source: payload(s.source),
        locator: pos(s.locator),
      })) ?? [],
    delivery_group: e.deliveryGroup?.map(payload) ?? [],
  };
}
export function narrow(
  access: ReadScope,
  b: { spaces?: string[] | null; allowed_refs?: Identity[] | null },
) {
  const selected =
    b.spaces?.map((s) => new SpaceRef(access.tenantId, s)) ?? access.readSpaces;
  if (selected.some((s) => !access.canRead(s))) throw new PermissionDenied();
  return {
    scope: access.narrow(selected),
    allowedRefs: b.allowed_refs?.map((r) => refOf(access.tenantId, r)),
  };
}
export function observations(
  space: SpaceRef,
  b: {
    sources: z.output<typeof batch.sources>;
    wait_for: z.output<typeof batch.wait_for>;
  },
) {
  const expectedPreviousVersions = new Map<SourceRef, string | null>();
  const events: Source[] = b.sources.map((row) => {
    const ref = new SourceRef(
      space,
      row.connection_id,
      row.source_id,
      row.source_version,
    );
    if (row.expected_previous_version !== undefined)
      expectedPreviousVersions.set(ref, row.expected_previous_version);
    return {
      ref,
      locator: row.locator,
      speaker: row.speaker,
      occurredAt: row.occurred_at,
      text: row.text,
      withdrawn: row.withdrawn,
    };
  });
  return { events, options: { expectedPreviousVersions, waitFor: b.wait_for } };
}
