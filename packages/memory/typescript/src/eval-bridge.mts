/**
 * NDJSON stdio bridge so Python benchmark harnesses can evaluate the real
 * TypeScript BestMemory engine (Node 24 + node:sqlite) under identical
 * host models, embeddings, pair scorers, datasets, and official evaluators.
 */
import { createInterface } from "node:readline";
import { mkdirSync, readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { isAbsolute, relative, sep } from "node:path";
import {
  AccessContext,
  MemoryRef,
  ReadScope,
  SourceRef,
  SpaceRef,
  WaitFor,
  assemble,
  compactFrontier,
  planBuiltinPreset,
  presetRegistry,
  ActionCompletion,
  ActionTraceRecorder,
  EvidenceFeedback,
  isSource,
  type EmbeddingModel,
  type Evidence,
  type Json,
  type MemoryRecord,
  type Model,
  type PairScorer,
  type PluginBinding,
  type PluginConfig,
  type Ref,
  type RecallTrace,
  type Source,
} from "./index.mjs";
import { captureRecallEvidence } from "./recall-diagnostics.mjs";

type RpcRequest = {
  id: number;
  method: string;
  params?: Record<string, unknown>;
};

type RpcResponse = {
  id: number;
  result?: unknown;
  error?: { type: string; message: string; host_operation?: string };
};

class HostCallbackError extends Error {
  constructor(type: string, message: string, readonly operation: string) {
    super(message);
    this.name = type;
  }
}

let nextHostCallId = 1;
const pendingHostCalls = new Map<
  number,
  { operation: string; resolve: (value: unknown) => void; reject: (err: Error) => void }
>();

const NL = String.fromCharCode(10);

function sendLine(msg: unknown) {
  process.stdout.write(JSON.stringify(msg) + NL);
}

function callHost(
  method: string,
  params: Record<string, unknown>,
): Promise<unknown> {
  const id = nextHostCallId++;
  return new Promise((resolve, reject) => {
    pendingHostCalls.set(id, { operation: method, resolve, reject });
    sendLine({ host_call: id, method, params });
  });
}

function createHostEmbedding(): EmbeddingModel {
  return {
    async embed(texts: readonly string[]) {
      const res = (await callHost("embedding.embed", {
        texts: [...texts],
      })) as number[][];
      return res;
    },
    async embedQuery(query: string) {
      const res = (await callHost("embedding.embed_query", {
        query,
      })) as number[];
      return res;
    },
  };
}

function createHostScorer(): PairScorer {
  return {
    async score(query: string, texts: readonly string[]) {
      const res = (await callHost("scorer.score", {
        query,
        texts: [...texts],
      })) as number[];
      return res;
    },
  };
}

function createHostModel(): Model {
  return {
    async complete(system: string, prompt: string) {
      return (await callHost("model.complete", { system, prompt })) as string;
    },
    async completeJson(
      system: string,
      prompt: string,
      schema: Record<string, unknown>,
    ) {
      return (await callHost("model.complete_json", {
        system,
        prompt,
        schema,
      })) as Json;
    },
  };
}

function toSpaceRef(raw: Record<string, unknown>): SpaceRef {
  return new SpaceRef(String(raw.tenant_id), String(raw.space_id));
}

function toRef(raw: Record<string, unknown>): Ref {
  const space = toSpaceRef(raw.space as Record<string, unknown>);
  if ("source_id" in raw) {
    return new SourceRef(
      space,
      String(raw.connection_id),
      String(raw.source_id),
      String(raw.source_version),
    );
  }
  return new MemoryRef(space, String(raw.memory_id), Number(raw.version));
}

function fromSpaceRef(space: SpaceRef) {
  return { tenant_id: space.tenantId, space_id: space.spaceId };
}

function fromRef(ref: Ref) {
  if (isSource(ref)) {
    return {
      kind: "source",
      space: fromSpaceRef(ref.space),
      connection_id: ref.connectionId,
      source_id: ref.sourceId,
      source_version: ref.sourceVersion,
    };
  }
  return {
    kind: "memory",
    space: fromSpaceRef(ref.space),
    memory_id: ref.memoryId,
    version: ref.version,
  };
}

function toScope(raw: Record<string, unknown>): ReadScope {
  const readSpaces = (
    (raw.read_spaces as Record<string, unknown>[]) ?? []
  ).map(toSpaceRef);
  const writeSpaces = (
    (raw.write_spaces as Record<string, unknown>[]) ?? []
  ).map(toSpaceRef);
  if (writeSpaces.length > 0 || raw.is_access_context) {
    return new AccessContext(
      String(raw.tenant_id),
      String(raw.principal_id),
      readSpaces,
      writeSpaces,
    );
  }
  return new ReadScope(
    String(raw.tenant_id),
    String(raw.principal_id),
    readSpaces,
  );
}

function toSource(raw: Record<string, unknown>): Source {
  return {
    ref: toRef(raw.ref as Record<string, unknown>) as SourceRef,
    speaker: String(raw.speaker ?? ""),
    text: raw.text === null || raw.text === undefined ? null : String(raw.text),
    occurredAt:
      raw.occurred_at === null || raw.occurred_at === undefined
        ? undefined
        : String(raw.occurred_at),
    locator: (raw.locator as Record<string, Json> | undefined) ?? undefined,
    withdrawn: Boolean(raw.withdrawn),
  };
}

function fromEvidence(item: Evidence) {
  return {
    ref: fromRef(item.ref),
    title: item.title,
    text: item.text,
    subject: item.subject,
    speaker: item.speaker,
    layer: item.layer ?? "source",
    occurred_at: item.occurredAt ?? null,
    valid_from: item.validFrom ?? null,
    valid_until: item.validUntil ?? null,
    score: item.score,
    sources: (item.sources ?? []).map(fromRef),
    spans: (item.spans ?? []).map((s) => ({
      start_char: s.startChar,
      end_char: s.endChar,
    })),
    delivery_group: (item.deliveryGroup ?? []).map(fromRef),
    source_selectors: (item.sourceSelectors ?? []).map((sel) => ({
      source: fromRef(sel.source),
      locator: sel.locator,
    })),
    request_only: Boolean(item.requestOnly),
    channel: (item as Evidence & { channel?: string }).channel ?? null,
  };
}

async function applyTomlOverlay(
  base: PluginConfig,
  tomlPath: string | undefined,
): Promise<PluginConfig> {
  if (!tomlPath) return base;
  const { parse } = await import("smol-toml");
  const raw = parse(readFileSync(tomlPath, "utf8")) as Record<string, unknown>;
  for (const key of Object.keys(raw)) {
    if (!["bindings", "processors", "eager_processors"].includes(key))
      throw Error("Unknown evaluation override field: " + key);
  }
  const byName = new Map<string, PluginBinding>(
    base.bindings.map((b) => [b.name, structuredClone(b)]),
  );
  const rawBindings = raw.bindings;
  if (rawBindings && typeof rawBindings === "object" && !Array.isArray(rawBindings)) {
    for (const [name, patch] of Object.entries(
      rawBindings as Record<string, Record<string, unknown>>,
    )) {
      for (const key of Object.keys(patch)) {
        if (!["plugin_id", "options", "dependencies"].includes(key))
          throw Error("Unknown binding field: " + name + "." + key);
      }
      const prior = byName.get(name);
      const nextPluginId =
        typeof patch.plugin_id === "string"
          ? patch.plugin_id
          : prior?.pluginId;
      if (!nextPluginId) {
        throw new Error(`Missing plugin_id for TOML binding ${name}`);
      }
      const samePlugin = prior && prior.pluginId === nextPluginId;
      const mergedOptions = {
        ...(samePlugin ? prior.options : undefined),
        ...((patch.options as Record<string, unknown> | undefined) ?? {}),
      };
      const mergedDeps = {
        ...(samePlugin ? prior.dependencies : undefined),
        ...((patch.dependencies as
          | Record<string, string | readonly string[]>
          | undefined) ?? {}),
      };
      byName.set(name, {
        name,
        pluginId: nextPluginId,
        ...(Object.keys(mergedOptions).length ? { options: mergedOptions } : {}),
        ...(Object.keys(mergedDeps).length ? { dependencies: mergedDeps } : {}),
      });
    }
  }
  const nextProcessors = Array.isArray(raw.processors)
    ? (raw.processors as string[])
    : base.processors;
  return {
    ...base,
    bindings: [...byName.values()],
    ...(nextProcessors ? { processors: nextProcessors } : {}),
  };
}

let activeSession: Awaited<ReturnType<typeof assemble>> | null = null;
let activeExecution: ActionCompletion | null = null;
let activeRecorder: ActionTraceRecorder | null = null;
let activeFeedback: EvidenceFeedback | null = null;
let activeMeta: Record<string, unknown> = {};

function sha256Json(value: unknown): string {
  const canonical = JSON.stringify(value, (_, input) => {
    if (!input || typeof input !== "object" || Array.isArray(input)) return input;
    return Object.fromEntries(Object.keys(input).sort().map((key) => [key, input[key]]));
  });
  return createHash("sha256").update(canonical).digest("hex");
}

async function handleInit(params: Record<string, unknown>) {
  const presetRaw = String(params.preset ?? "qwen38-27b");
  const hasEmbedding = Boolean(params.has_embedding);
  const hasModel = Boolean(params.has_model);
  const hasScorer = Boolean(params.has_scorer);
  const hostRanker = Boolean(params.host_ranker ?? hasScorer);
  const storageRoot =
    typeof params.storage_root === "string" && params.storage_root
      ? params.storage_root
      : undefined;
  if (storageRoot) {
    mkdirSync(storageRoot, { recursive: true, mode: 0o700 });
  }
  const configFile =
    typeof params.config_file === "string" && params.config_file
      ? params.config_file
      : undefined;

  const embedding = hasEmbedding ? createHostEmbedding() : undefined;
  const model = hasModel ? createHostModel() : undefined;
  const scorer = hasScorer ? createHostScorer() : undefined;
  const registry = presetRegistry({ embedding, model, scorer });
  const plan = planBuiltinPreset(presetRaw, {
    model: hasModel, embedding: hasEmbedding, scorer: hasScorer, hostRanker,
  }, { storageRoot, allowDegraded: params.allow_degraded === true || (!hasModel && !hasEmbedding) });
  let pluginConfig = plan.config;
  let eagerProcessors = plan.eagerProcessors;

  pluginConfig = await applyTomlOverlay(pluginConfig, configFile);
  if (configFile) {
    const { parse } = await import("smol-toml");
    const raw = parse(readFileSync(configFile, "utf8")) as Record<string, unknown>;
    if (Array.isArray(raw.eager_processors)) {
      eagerProcessors = raw.eager_processors as string[];
    }
  }

  const session = await assemble(
    pluginConfig,
    {
      preset: presetRaw,
      eagerProcessors,
      onEvent: (event) => {
        if (event.name === "processor.completed") {
          sendLine({ event });
        }
      },
    },
    registry,
  );

  await activeSession?.close();
  activeSession = session;

  try {
    activeExecution = activeSession.runtime.get<ActionCompletion>("execution");
  } catch {
    activeExecution = null;
  }
  try {
    activeRecorder = activeSession.runtime.get<ActionTraceRecorder>("actions");
  } catch {
    activeRecorder = new ActionTraceRecorder();
  }
  try {
    activeFeedback = activeSession.runtime.get<EvidenceFeedback>("feedback");
  } catch {
    activeFeedback = new EvidenceFeedback();
  }

  const desc = activeSession.app.describe();
  const stripStoragePaths = (pluginId: string, options: unknown): unknown => {
    const value = options ?? {};
    if (!storageRoot || !["sqlite.store", "sqlite.vector", "local.files"].includes(pluginId)) return value;
    const normalizePath = (path: string) => {
      const child = relative(storageRoot, path);
      if (isAbsolute(child) || child === ".." || child.startsWith(".." + sep)) return path;
      return child ? "<storage_root>/" + child.split(sep).join("/") : "<storage_root>";
    };
    if (typeof value === "string") return normalizePath(value);
    if (typeof value === "object" && "path" in value && typeof value.path === "string")
      return { ...value, path: normalizePath(value.path) };
    return value;
  };
  const normalizedBindings = desc.bindings.map((b) => ({
    name: b.name,
    plugin_id: b.pluginId,
    options: stripStoragePaths(b.pluginId, b.options),
    dependencies: b.dependencies ?? {},
  }));
  const settingsHash = sha256Json({
    engine_runtime: "typescript",
    node_version: process.version,
    preset: desc.preset,
    version: desc.version,
    eager_processors: eagerProcessors,
    processors: pluginConfig.processors ?? [],
    bindings: normalizedBindings,
  });

  activeMeta = {
    engine_runtime: "typescript",
    node_version: process.version,
    requested_preset: presetRaw,
    degradation: plan.diagnostics,
    preset: desc.preset,
    preset_version: desc.version,
    target_model: desc.targetModel,
    storage: pluginConfig.storage ?? "store",
    recall: pluginConfig.recall ?? "recall",
    processors: pluginConfig.processors ?? [],
    eager_processors: eagerProcessors,
    scheduled_processors: [],
    settings_sha256: settingsHash,
    has_execution: Boolean(activeExecution),
    bindings: normalizedBindings.map((b) => ({
      name: b.name,
      plugin_id: b.plugin_id,
      port: registry.plugins.get(b.plugin_id)?.port ?? "unknown",
      version: 1,
      depends_on: b.dependencies,
      implementation: `best-memory-ts:${b.plugin_id}`,
      source_sha256: null,
      options_sha256: sha256Json(b.options),
    })),
  };

  return activeMeta;
}

async function handleRequest(req: RpcRequest): Promise<unknown> {
  const { method, params = {} } = req;
  if (method === "init") {
    return handleInit(params);
  }
  if (!activeSession) {
    throw new Error("TS BestMemory bridge not initialized");
  }
  const engine = activeSession.engine;

  if (method === "close") {
    await activeSession.close();
    activeSession = null;
    return { ok: true };
  }

  if (method === "compact_frontier") {
    const access = toScope(params.access as Record<string, unknown>) as AccessContext;
    const refs = (params.refs as Record<string, unknown>[]).map(toRef);
    const frontier = await compactFrontier(
      engine, access, refs, createHostModel(),
      {
        generation: String(params.generation),
        fanout: Number(params.fanout),
        maxInputChars: Number(params.max_input_chars),
      },
      {
        limit: Number(params.limit),
        maxChars: Number(params.max_chars),
        groupByCharacterBudget: params.group_by_character_budget === true,
      },
    );
    return (await engine.readEvidenceBatch(access, frontier)).map(fromEvidence);
  }

  if (method === "observe") {
    const access = toScope(params.access as Record<string, unknown>) as AccessContext;
    const space = toSpaceRef(params.space as Record<string, unknown>);
    const sources = ((params.sources as Record<string, unknown>[]) ?? []).map(
      toSource,
    );
    const waitForRaw = String(params.wait_for ?? "published");
    const waitFor =
      waitForRaw === "accepted"
        ? WaitFor.ACCEPTED
        : waitForRaw === "indexed"
          ? WaitFor.INDEXED
          : WaitFor.PUBLISHED;
    const receipts = await engine.observe(access, space, sources, { waitFor });
    return receipts.map((r) => ({
      ref: fromRef(r.ref),
      operation_id: r.operationId,
      seq: r.seq,
    }));
  }

  if (method === "recall") {
    const scope = toScope(params.scope as Record<string, unknown>);
    const query = String(params.query ?? "");
    const budget = Number(params.budget ?? 8000);
    const limit = params.limit === undefined ? undefined : Number(params.limit);
    const allowedRefs = Array.isArray(params.allowed_refs)
      ? (params.allowed_refs as Record<string, unknown>[]).map(toRef)
      : undefined;
    const at = typeof params.at === "string" ? params.at : undefined;
    const historical = Boolean(params.historical);
    const attributes =
      params.attributes && typeof params.attributes === "object"
        ? Object.fromEntries(
            Object.entries(params.attributes as Record<string, unknown>).map(
              ([k, v]) => [k, String(v)],
            ),
          )
        : undefined;
    const overheadBytes =
      typeof params.item_overhead === "number" ? params.item_overhead : 0;
    const separatorOverhead =
      typeof params.separator_overhead === "number"
        ? params.separator_overhead
        : 0;
    const trace: RecallTrace | undefined = params.trace === true
      ? { stages: [], ...(params.trace_composition === true ? { composition: [] } : {}) }
      : undefined;
    const archive = trace && params.archive_evidence_stages === true;
    // Pre-delivery membership is only exportable from an unrestricted, stable archive snapshot.
    const captureDetails = trace && archive && engine.store.restrictionRecords(scope).next().done
      ? trace : undefined;
    const startSequences = captureDetails ? scope.readSpaces.map((space) => engine.store.seq(space)) : [];
    const stages = captureDetails ? captureRecallEvidence(captureDetails) : undefined;
    const started = performance.now();
    const evidence = await engine.recall(scope, query, budget, {
      limit,
      allowedRefs,
      at,
      historical,
      attributes,
      trace,
      spanOffsets: "codePoint",
      ...(overheadBytes > 0 || separatorOverhead > 0
        ? {
            overhead: (_item: Evidence, index: number) =>
              overheadBytes + (index > 0 ? separatorOverhead : 0),
          }
        : {}),
    });
    const elapsedMs = performance.now() - started;
    const safeSnapshot = stages && !trace?.hasRequestOnlyCandidates &&
      scope.readSpaces.every((space, index) => startSequences[index] === engine.store.seq(space));
    const evidenceStages = safeSnapshot ? stages.map(({ name, items }) => ({
      name,
      items: items.flatMap((item, index) => {
        if (!scope.permits(item.ref, allowedRefs) || !engine.store.active(item.ref, historical) ||
            !engine.sources.allowsModel(item.sources) ||
            item.sources.some((ref) => engine.sources.get(ref.connectionId).policy.recheckAccessOnUse)) return [];
        return [{
          rank: index + 1,
          ref: fromRef(item.ref),
          score: Number.isFinite(item.score) ? item.score : null,
          layer: item.layer ?? null,
          text_utf16_units: item.text.length,
          span_count: item.spans?.length ?? 0,
        }];
      }),
    })) : undefined;
    return {
      evidence: evidence.map(fromEvidence),
      timings_ms: { total: [elapsedMs] },
      ...(trace && {
        trace: {
          stages: trace.stages,
          channels: trace.channels,
          has_request_only_candidates: trace.hasRequestOnlyCandidates === true,
          composition: trace.composition?.map(({ selectionPass, inputRank, ...decision }) => ({
            ...decision, selection_pass: selectionPass, input_rank: inputRank,
          })),
          ...(archive && { evidence_stages: evidenceStages }),
        },
      }),
    };
  }

  if (method === "sync_index") {
    const access = toScope(params.access as Record<string, unknown>) as AccessContext;
    const space = toSpaceRef(params.space as Record<string, unknown>);
    await engine.syncIndex(access, space);
    return { ok: true };
  }

  if (method === "run_processor") {
    const access = toScope(params.access as Record<string, unknown>) as AccessContext;
    const space = toSpaceRef(params.space as Record<string, unknown>);
    const name = String(params.name);
    const receipts = await engine.runProcessor(access, space, name);
    return receipts.map((r) => ({
      ref: fromRef(r.ref),
      operation_id: r.operationId,
      seq: r.seq,
    }));
  }

  if (method === "read_evidence") {
    const scope = toScope(params.scope as Record<string, unknown>);
    const ref = toRef(params.ref as Record<string, unknown>);
    const query = typeof params.query === "string" ? params.query : undefined;
    const item = await engine.readEvidence(scope, ref, { query });
    return item ? fromEvidence(item) : null;
  }

  if (method === "read_evidence_batch") {
    const scope = toScope(params.scope as Record<string, unknown>);
    const refs = ((params.refs as Record<string, unknown>[]) ?? []).map(toRef);
    const query = typeof params.query === "string" ? params.query : undefined;
    const items = await engine.readEvidenceBatch(scope, refs, { query });
    return items.map(fromEvidence);
  }

  if (method === "store.candidates") {
    const scope = toScope(params.scope as Record<string, unknown>);
    const refs = engine.store.candidates(scope);
    return refs.map(fromRef);
  }

  if (method === "store.source") {
    const ref = toRef(params.ref as Record<string, unknown>) as SourceRef;
    const row = engine.store.get(ref);
    if (!row || !isSource(row.ref)) return null;
    const src = row as Source;
    return {
      ref: fromRef(src.ref),
      speaker: src.speaker,
      occurred_at: src.occurredAt ?? null,
      locator: src.locator ?? {},
      withdrawn: Boolean(src.withdrawn),
    };
  }

  if (method === "store.record") {
    const ref = toRef(params.ref as Record<string, unknown>) as MemoryRef;
    const row = engine.store.get(ref);
    if (!row || isSource(row.ref)) return null;
    const rec = row as MemoryRecord;
    return {
      ref: fromRef(rec.ref),
      layer: rec.layer,
      title: rec.title,
      subject: rec.subject,
      speaker: rec.speaker,
      sources: (rec.sources ?? []).map(fromRef),
      parents: (rec.parents ?? []).map(fromRef),
      file_key: rec.fileKey ?? null,
      withdrawn: Boolean(rec.withdrawn),
    };
  }

  if (method === "execution.complete") {
    const access = toScope(params.access as Record<string, unknown>) as AccessContext;
    const messages = ((params.messages as Record<string, unknown>[]) ?? []).map(
      (r) => toRef(r) as SourceRef,
    );
    const fbRaw = params.feedback as Record<string, unknown> | undefined;
    const feedback = fbRaw
      ? {
          executionId: String(fbRaw.execution_id),
          succeeded: Boolean(fbRaw.succeeded),
          observations: (
            (fbRaw.observations as Record<string, unknown>[]) ?? []
          ).map((r) => toRef(r) as SourceRef),
          reward:
            typeof fbRaw.reward === "number" ? fbRaw.reward : undefined,
          environmentId:
            typeof fbRaw.environment_id === "string"
              ? fbRaw.environment_id
              : undefined,
        }
      : undefined;
    const executionReceipts = Array.isArray(params.execution_receipts)
      ? (params.execution_receipts as Record<string, unknown>[]).map(
          (r) => toRef(r) as SourceRef,
        )
      : undefined;
    const taskIntent =
      typeof params.task_intent === "string" ? params.task_intent : undefined;
    const receipt = activeExecution
      ? await activeExecution.complete(engine, access, messages, {
          taskIntent,
          feedback,
          executionReceipts,
        })
      : await activeRecorder!.record(engine, access, messages, {
          taskIntent,
          feedback,
          executionReceipts,
        });
    return receipt
      ? {
          ref: fromRef(receipt.ref),
          operation_id: receipt.operationId,
          seq: receipt.seq,
        }
      : null;
  }

  if (method === "execution.feedback") {
    const access = toScope(params.access as Record<string, unknown>) as AccessContext;
    const usageRaw = params.usage as Record<string, unknown>;
    const fbRaw = params.feedback as Record<string, unknown>;
    const receipt = await activeFeedback!.record(
      engine,
      access,
      {
        ref: toRef(usageRaw.ref as Record<string, unknown>) as MemoryRef,
        stage: String(usageRaw.stage) as "retrieved" | "injected" | "applied",
      },
      {
        executionId: String(fbRaw.execution_id),
        succeeded: Boolean(fbRaw.succeeded),
        observations: (
          (fbRaw.observations as Record<string, unknown>[]) ?? []
        ).map((r) => toRef(r) as SourceRef),
        reward: typeof fbRaw.reward === "number" ? fbRaw.reward : undefined,
        environmentId:
          typeof fbRaw.environment_id === "string"
            ? fbRaw.environment_id
            : undefined,
      },
    );
    return receipt
      ? {
          ref: fromRef(receipt.ref),
          operation_id: receipt.operationId,
          seq: receipt.seq,
        }
      : null;
  }

  if (method === "describe") {
    return activeMeta;
  }

  throw new Error(`Unknown TS eval-bridge method: ${method}`);
}

const rl = createInterface({ input: process.stdin, crlfDelay: Infinity });
rl.on("line", (line) => {
  const trimmed = line.trim();
  if (!trimmed) return;
  let parsed: Record<string, unknown>;
  try {
    parsed = JSON.parse(trimmed) as Record<string, unknown>;
  } catch (err) {
    sendLine({
      id: 0,
      error: { type: "SyntaxError", message: String(err) },
    });
    return;
  }

  if ("host_result" in parsed) {
    const id = Number(parsed.host_result);
    const pending = pendingHostCalls.get(id);
    if (!pending) return;
    pendingHostCalls.delete(id);
    if (parsed.error) {
      const e = parsed.error as { type?: string; message?: string };
      pending.reject(new HostCallbackError(e.type ?? "Error", e.message ?? "Host callback error", pending.operation));
    } else {
      pending.resolve(parsed.result);
    }
    return;
  }

  const req = parsed as unknown as RpcRequest;
  void handleRequest(req)
    .then((result) => {
      const resp: RpcResponse = { id: req.id, result };
      sendLine(resp);
    })
    .catch((err) => {
      const resp: RpcResponse = {
        id: req.id,
        error: {
          type: err instanceof Error ? err.name : "Error",
          message: err instanceof Error ? err.message : String(err),
          ...(err instanceof HostCallbackError ? { host_operation: err.operation } : {}),
        },
      };
      sendLine(resp);
    });
});
