import { createServer, type IncomingMessage } from "node:http";
import { randomUUID } from "node:crypto";
import { VolumeFileNotFoundError } from "best-vfs";
import { z } from "zod";
import {
  BestMemory,
  ReadScope,
  AccessContext,
  SpaceRef,
  MemoryRef,
  VersionConflict,
  PermissionDenied,
  ProviderUnavailable,
  type RecallTrace,
  type ExecutionFeedback,
  recordFeedback,
  recordActionTrace,
  compact,
  type Model,
  type SummaryConfig,
  positive,
} from "./index.mjs";
import * as wire from "./wire.mjs";

export interface ServerOptions {
  resolveAccess: (token: string) => Promise<ReadScope | undefined>;
  maxBodyBytes?: number;
  summary?: { model: Model; config: SummaryConfig };
}
class Failure extends Error {
  constructor(readonly status: number) {
    super();
  }
}
async function body(req: IncomingMessage, limit: number) {
  if (req.headers["content-type"]?.split(";")[0].trim() !== "application/json")
    throw new Failure(415);
  if (Number(req.headers["content-length"]) > limit) throw new Failure(413);
  const parts: Buffer[] = [];
  let size = 0;
  for await (const part of req) {
    if ((size += part.length) > limit) throw new Failure(413);
    parts.push(part);
  }
  try {
    return JSON.parse(
      new TextDecoder("utf8", { fatal: true }).decode(Buffer.concat(parts)),
    ) as unknown;
  } catch {
    throw new Failure(422);
  }
}
function write(access: ReadScope, space: SpaceRef) {
  if (!(access instanceof AccessContext)) throw new PermissionDenied();
  access.requireWrite(space);
  return new AccessContext(
    access.tenantId,
    access.principalId,
    access.narrow([space]).readSpaces,
    [space],
  );
}
async function dispatch(
  app: BestMemory,
  options: ServerOptions,
  access: ReadScope,
  path: string,
  input: unknown,
) {
  const tenant = access.tenantId,
    engine = app.engine;
  const {
    id,
    count,
    identity,
    scoped,
    temporal,
    request,
    refOf,
    receipt,
    evidence,
    narrow,
  } = wire;
  const space = (name: string) => new SpaceRef(tenant, name);
  if (path === "/v1/status") {
    const info = app.describe();
    return {
      preset: info.preset,
      preset_version: info.version,
      state: engine.state,
      tenant_id: tenant,
      principal_id: access.principalId,
      read_spaces: access.readSpaces.map((s) => s.spaceId).sort(),
      write_spaces:
        access instanceof AccessContext
          ? access.writeSpaces.map((s) => s.spaceId).sort()
          : [],
    };
  }
  if (path === "/v1/observations") {
    const b = z.strictObject({ ...wire.batch, space_id: id }).parse(input),
      target = space(b.space_id);
    const { events, options } = wire.observations(target, b);
    return {
      receipts: (
        await engine.observe(write(access, target), target, events, options)
      ).map(receipt),
    };
  }
  if (path === "/v1/recall") {
    const b = wire.recall.parse(input),
      { scope, allowedRefs } = narrow(access, b);
    const trace: RecallTrace = {};
    const started = performance.now();
    const result = await engine.recall(scope, b.query, b.budget, {
      allowedRefs,
      at: b.at ?? undefined,
      historical: b.historical,
      limit: b.limit,
      attributes: b.attributes ?? undefined,
      trace,
      sourceQueries: b.source_queries.map((q) => ({
        space: space(q.space_id),
        connectionId: q.connection_id,
        query: b.query,
        parameters: q.parameters,
      })),
      overhead:
        b.layout === "timestamped_lines"
          ? (e) => Array.from((e.occurredAt ?? "") + e.speaker).length + 4
          : undefined,
    });
    return {
      evidence: result.map(evidence),
      ...(b.include_trace
        ? { trace, timings_ms: { recall: performance.now() - started } }
        : {}),
      ...(b.include_composition ? { composition_decisions: null } : {}),
    };
  }
  if (path === "/v1/evidence") {
    const b = z
      .strictObject({
        ...scoped,
        ...temporal,
        ref: identity,
        query: z.string().default(""),
      })
      .parse(input);
    const { scope, allowedRefs } = narrow(access, b);
    const item = await engine.readEvidence(scope, refOf(tenant, b.ref), {
      allowedRefs,
      at: b.at ?? undefined,
      historical: b.historical,
      query: b.query,
    });
    if (!item) throw new Failure(404);
    return evidence(item);
  }
  if (path === "/v1/evidence/batch") {
    const b = z
      .strictObject({
        ...scoped,
        ordered_refs: z.array(identity),
        query: z.string().default(""),
      })
      .parse(input);
    const { scope, allowedRefs } = narrow(access, b);
    return {
      evidence: (
        await engine.readEvidenceBatch(
          scope,
          b.ordered_refs.map((r) => refOf(tenant, r)),
          { allowedRefs, query: b.query },
        )
      ).map(evidence),
    };
  }
  if (path === "/v1/processors/run") {
    const b = z.strictObject({ space_id: id, processor: id }).parse(input);
    const target = space(b.space_id),
      grant = write(access, target);
    if (!app.describe().processors.includes(b.processor))
      throw new Failure(404);
    return {
      receipts: (await engine.runProcessor(grant, target, b.processor)).map(
        receipt,
      ),
    };
  }
  if (path === "/v1/operations/status") {
    const b = z
      .strictObject({ ...scoped, space_id: id, operation_id: id })
      .parse(input);
    const { scope, allowedRefs } = narrow(access, b);
    const state = await engine.status(scope, space(b.space_id), b.operation_id);
    if (!state || !scope.permits(state.receipt.ref, allowedRefs))
      throw new Failure(404);
    return {
      receipt: receipt(state.receipt),
      consumer_offsets: state.consumerOffsets,
    };
  }
  if (path === "/v1/summaries/compact") {
    const b = z
      .strictObject({
        ordered_refs: z.array(identity).min(1),
        budget: count,
        limit: count,
        subject: id.nullish(),
      })
      .parse(input);
    const refs = b.ordered_refs.map((r) => refOf(tenant, r)),
      target = refs[0].space,
      grant = write(access, target);
    if (
      !grant.canRead(target) ||
      refs.some((r) => r.space.spaceId !== target.spaceId)
    )
      throw new PermissionDenied();
    if (!options.summary) throw new Failure(404);
    const frontier = await compact(engine, grant, refs, options.summary.model, {
      ...options.summary.config,
      subject: b.subject ?? options.summary.config.subject,
      nodeTargetChars: Math.min(
        options.summary.config.nodeTargetChars ?? b.budget,
        b.budget,
      ),
    });
    return { refs: [wire.payload(frontier)] };
  }
  if (path === "/v1/feedback" || path === "/v1/executions") {
    const b =
      path === "/v1/feedback"
        ? z
            .strictObject({
              ...wire.outcome,
              target: wire.memory,
              stage: z.enum(["retrieved", "injected", "applied"]),
            })
            .parse(input)
        : z
            .strictObject({
              ...wire.outcome,
              messages: z.array(wire.source).min(1),
              task_intent: id.nullish(),
              execution_receipts: z.array(wire.source).default([]),
            })
            .parse(input);
    const feedback: ExecutionFeedback = {
      executionId: b.execution_id,
      succeeded: b.succeeded,
      observations: b.observations.map((s) => wire.sourceRef(tenant, s)),
      reward: b.reward ?? undefined,
      environmentId: b.environment_id ?? undefined,
    };
    if ("target" in b) {
      const ref = new MemoryRef(
        space(b.target.space_id),
        b.target.memory_id,
        b.target.version,
      );
      return {
        receipt: receipt(
          await recordFeedback(
            engine,
            write(access, ref.space),
            { ref, stage: b.stage },
            feedback,
          ),
        ),
      };
    }
    const result = await recordActionTrace(
      engine,
      write(access, space(b.messages[0].space_id)),
      b.messages.map((s) => wire.sourceRef(tenant, s)),
      {
        taskIntent: b.task_intent ?? undefined,
        executionReceipts: b.execution_receipts.map((s) =>
          wire.sourceRef(tenant, s),
        ),
        feedback,
      },
    );
    return { receipt: result ? receipt(result) : null };
  }
  const match = /^\/v1\/views\/([^/]+)\/(list|file|search|observations)$/.exec(
    path,
  );
  if (!match && path !== "/v1/context") throw new Failure(404);
  const action = match?.[2];
  const b =
    action === "observations"
      ? {
          kind: "observe" as const,
          ...z
            .strictObject({ ...request, ...wire.batch, path: z.string() })
            .parse(input),
        }
      : action === "search"
        ? {
            kind: "search" as const,
            ...z
              .strictObject({
                ...request,
                path: z.string().nullish(),
                budget: count,
                limit: count.default(40),
              })
              .parse(input),
          }
        : action
          ? {
              kind: "read" as const,
              ...z
                .strictObject({ ...request, path: z.string().default("/") })
                .parse(input),
            }
          : {
              kind: "context" as const,
              ...z
                .strictObject({
                  ...request,
                  profile: id.optional(),
                  view: id.optional(),
                  budget: count,
                  include_trace: z.boolean().default(false),
                })
                .parse(input),
            };
  const { scope, allowedRefs } = narrow(access, b);
  const req = {
    requestId: b.request_id ?? randomUUID(),
    task: b.task ?? undefined,
    sessionId: b.session_id ?? undefined,
    query: b.query,
    attributes: b.attributes ?? undefined,
    data: b.data,
  };
  if (b.kind === "context") {
    const profile = b.profile ?? b.view ?? "default";
    const desc = app.describe();
    if (!desc.injections.includes(profile)) throw new Failure(404);
    if (b.view && !desc.views.includes(b.view)) throw new Failure(404);
    const start = performance.now();
    const result = await app.resolveContext(scope, req, b.budget, {
      profile,
      view: b.view,
      allowedRefs,
    });
    return {
      items: result.items.map((i) => ({
        ...i,
        evidence: i.evidence ? evidence(i.evidence) : null,
      })),
      missing: result.missing,
      ...(b.include_trace
        ? { timings_ms: { resolve: performance.now() - start } }
        : {}),
    };
  }
  const name = match![1];
  if (!app.describe().views.includes(name)) throw new Failure(404);
  if (b.kind === "observe") {
    if (
      !(access instanceof AccessContext) ||
      b.spaces != null ||
      allowedRefs !== undefined
    )
      throw new PermissionDenied();
    const view = await app.openView(name, access, req);
    const { events, options } = wire.observations(view.writeTarget(b.path), b);
    return {
      receipts: (await view.observe(b.path, events, options)).map(receipt),
    };
  }
  const view = await app.openView(name, scope, req, { allowedRefs });
  if (b.kind === "search")
    return {
      evidence: (
        await view.search(b.query, b.budget, b.path ?? undefined, {
          limit: b.limit,
          attributes: req.attributes,
        })
      ).map(evidence),
    };
  if (action === "file") return view.read(b.path);
  return {
    entries: (await view.list(b.path)).map((e) => ({
      name: e.name,
      description: e.description ?? "",
      kind: e.synthetic ? "index" : e.type,
      ref: e.ref ? wire.payload(e.ref) : null,
    })),
  };
}

/** The host starts and closes both app and listener. No port or access policy is selected implicitly. */
export function createMemoryServer(app: BestMemory, options: ServerOptions) {
  const limit = positive(options.maxBodyBytes ?? 1 << 20);
  return createServer(async (req, res) => {
    res.setHeader("Cache-Control", "no-store");
    res.setHeader("X-Content-Type-Options", "nosniff");
    res.setHeader("Content-Type", "application/json; charset=utf-8");
    try {
      const path = req.url?.split("?")[0] ?? "";
      if (app.engine.state !== "ready") throw new Failure(503);
      if (req.method === "GET" && path === "/healthz") {
        res.end(JSON.stringify({ status: "ready" }));
        return;
      }
      const token = /^Bearer ([^\s,]+)$/i.exec(
        req.headers.authorization ?? "",
      )?.[1];
      if (!token) throw new Failure(401);
      let scope: ReadScope | undefined;
      try {
        scope = await options.resolveAccess(token);
      } catch {
        throw new Failure(401);
      }
      if (!(scope instanceof ReadScope)) throw new Failure(401);
      if (req.method !== (path === "/v1/status" ? "GET" : "POST"))
        throw new Failure(405);
      const result = await dispatch(
        app,
        options,
        scope,
        path,
        req.method === "GET" ? null : await body(req, limit),
      );
      if (typeof result === "string") {
        res.setHeader("Content-Type", "text/plain; charset=utf-8");
        res.end(result);
      } else res.end(JSON.stringify(result));
    } catch (e) {
      const status =
        e instanceof Failure
          ? e.status
          : e instanceof PermissionDenied
            ? 403
            : e instanceof VersionConflict
              ? 409
              : e instanceof VolumeFileNotFoundError
                ? 404
                : e instanceof z.ZodError
                  ? 422
                  : e instanceof ProviderUnavailable
                    ? 503
                    : e instanceof RangeError || e instanceof TypeError
                      ? 400
                      : 500;
      if (status === 401) res.setHeader("WWW-Authenticate", "Bearer");
      res.statusCode = status;
      res.end(JSON.stringify({ detail: "Memory request failed" }));
    }
  });
}
