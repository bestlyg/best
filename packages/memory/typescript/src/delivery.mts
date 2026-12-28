import { MemoryView } from "./views.mjs";
/**
 * Decoupled delivery control plane & first-class ContextAssembler.
 *
 * Separates immutable semantic layers (MemoryRecord.layer / L0-L3 data plane)
 * from mutable delivery modes (always_on / index_only / per_turn / pull_only / hidden),
 * resolved deterministically via:
 *   1. Manual / host override (request > session > persistent)
 *   2. Automated consolidation tag (Dreaming, authority="auto", never overrides manual)
 *   3. Configurable layer default policy (fallbackMode for open custom layers)
 *
 * All channels share the same ReadScope & visibleRefs() revocation boundary.
 */
import { createHash } from "node:crypto";
import type { MemoryEngine } from "./engine.mjs";
import {
  resolveContext,
  type ContextRequest,
  type InjectionRule,
} from "./injection.mjs";
import {
  type AccessContext,
  type Evidence,
  type MemoryRecord,
  type MemoryRef,
  type ReadScope,
  type Ref,
  type SpaceRef,
  isSource,
  refKey,
  spaceKey,
} from "./models.mjs";
import type {
  DeliveryAuthority,
  DeliveryLifetime,
  DeliveryMode,
  DeliveryStateRecord,
} from "./storage.mjs";

export type { DeliveryAuthority, DeliveryLifetime, DeliveryMode, DeliveryStateRecord };

export interface DeliveryBudgets {
  alwaysOnMaxChars: number;
  alwaysOnItemMaxChars: number;
  indexMaxChars: number;
  perTurnMaxChars: number;
  perTurnMaxItems: number;
  perTurnItemMaxChars: number;
}

export interface DeliveryPolicy {
  layerDefaults: Readonly<Record<string, DeliveryMode>>;
  sourceDefault: DeliveryMode;
  fallbackMode: DeliveryMode;
  budgets: DeliveryBudgets;
}

export const DEFAULT_DELIVERY_POLICY: DeliveryPolicy = {
  layerDefaults: {
    fact: "always_on",
    knowledge: "index_only",
    episode: "per_turn",
    skill: "per_turn",
    caution: "per_turn",
    example: "per_turn",
    action_trace: "hidden",
    feedback: "hidden",
    profile_evolution: "pull_only",
  },
  sourceDefault: "pull_only",
  fallbackMode: "per_turn",
  budgets: {
    alwaysOnMaxChars: 2400,
    alwaysOnItemMaxChars: 240,
    indexMaxChars: 1400,
    perTurnMaxChars: 6000,
    perTurnMaxItems: 8,
    perTurnItemMaxChars: 900,
  },
};

export interface EffectiveDelivery {
  mode: DeliveryMode;
  source: "manual" | "auto" | "layer_default";
  authority?: DeliveryAuthority;
  lifetime?: DeliveryLifetime;
  priority: number;
  summary?: string;
  reason?: string;
  downgradedFrom?: DeliveryMode;
}

const LIFETIME_RANK: Record<DeliveryLifetime, number> = {
  persistent: 0,
  session: 1,
  request: 2,
};

function shortHash(value: string, len = 8): string {
  return createHash("sha256").update(value).digest("hex").slice(0, len);
}

/**
 * Produce a safe, human- and AI-readable filename `<slug>-<8hex>.md` (or `<16hex>.md`
 * if title has no usable ASCII/CJK characters) while preserving strict POSIX path safety.
 */
export function readableMemoryFileName(
  title: string,
  memoryId: string,
  spaceTag?: string,
): string {
  const hash8 = shortHash(memoryId, 8);
  const cleaned = (title ?? "")
    .normalize("NFKC")
    .trim()
    .replace(/[^\p{L}\p{N}\s_-]+/gu, " ")
    .replace(/[\s_]+/g, "-")
    .replace(/^-+|-+$/g, "");
  const chars = Array.from(cleaned).slice(0, 42).join("").replace(/-+$/g, "");
  const stem = chars && chars.toLowerCase() !== "index" ? `${chars}-${hash8}` : shortHash(memoryId, 16);
  return `${stem}${spaceTag ? "@" + spaceTag : ""}.md`;
}

export function mergeDeliveryPolicy(
  override?: Partial<Omit<DeliveryPolicy, "budgets">> & {
    budgets?: Partial<DeliveryBudgets>;
  },
): DeliveryPolicy {
  if (!override) return DEFAULT_DELIVERY_POLICY;
  return {
    layerDefaults: {
      ...DEFAULT_DELIVERY_POLICY.layerDefaults,
      ...(override.layerDefaults ?? {}),
    },
    sourceDefault: override.sourceDefault ?? DEFAULT_DELIVERY_POLICY.sourceDefault,
    fallbackMode: override.fallbackMode ?? DEFAULT_DELIVERY_POLICY.fallbackMode,
    budgets: {
      ...DEFAULT_DELIVERY_POLICY.budgets,
      ...(override.budgets ?? {}),
    },
  };
}

function pickBestState(
  states: readonly DeliveryStateRecord[],
  authority: DeliveryAuthority,
  sessionId?: string,
  requestId?: string,
): DeliveryStateRecord | undefined {
  let best: DeliveryStateRecord | undefined;
  let bestRank = -1;
  for (const s of states) {
    if (s.authority !== authority) continue;
    if (s.lifetime === "session" && s.owner !== sessionId) continue;
    if (s.lifetime === "request" && s.owner !== requestId) continue;
    const rank = LIFETIME_RANK[s.lifetime];
    if (
      !best ||
      rank > bestRank ||
      (rank === bestRank && s.updatedAt > best.updatedAt)
    ) {
      best = s;
      bestRank = rank;
    }
  }
  return best;
}

export function resolveEffectiveDelivery(params: {
  targetKind: "memory" | "source";
  layer?: string;
  textLength?: number;
  states: readonly DeliveryStateRecord[];
  policy?: DeliveryPolicy;
  sessionId?: string;
  requestId?: string;
}): EffectiveDelivery {
  const policy = params.policy ?? DEFAULT_DELIVERY_POLICY;
  const manual = pickBestState(
    params.states,
    "manual",
    params.sessionId,
    params.requestId,
  );
  if (manual) {
    return {
      mode: manual.mode,
      source: "manual",
      authority: "manual",
      lifetime: manual.lifetime,
      priority: manual.priority,
      summary: manual.summary,
      reason: manual.reason ?? "manual override",
    };
  }

  const auto = pickBestState(
    params.states,
    "auto",
    params.sessionId,
    params.requestId,
  );
  let resolved: EffectiveDelivery;
  if (auto) {
    resolved = {
      mode: auto.mode,
      source: "auto",
      authority: "auto",
      lifetime: auto.lifetime,
      priority: auto.priority,
      summary: auto.summary,
      reason: auto.reason ?? "dreaming auto-classification",
    };
  } else {
    const mode =
      params.targetKind === "source"
        ? policy.sourceDefault
        : (params.layer && Object.hasOwn(policy.layerDefaults, params.layer)
            ? policy.layerDefaults[params.layer]
            : policy.fallbackMode);
    resolved = {
      mode,
      source: "layer_default",
      priority: 0,
      reason:
        params.targetKind === "source"
          ? "default for L0 sources"
          : `default for layer "${params.layer ?? "unknown"}"`,
    };
  }

  // Automatic length guardrail: prevent oversized non-manual records from consuming always-on budget
  if (
    resolved.mode === "always_on" &&
    typeof params.textLength === "number" &&
    params.textLength > policy.budgets.alwaysOnItemMaxChars
  ) {
    return {
      ...resolved,
      mode: params.layer === "knowledge" ? "index_only" : "per_turn",
      downgradedFrom: "always_on",
      reason: `${resolved.reason}; downgraded (length ${params.textLength} > ${policy.budgets.alwaysOnItemMaxChars})`,
    };
  }
  return resolved;
}

export interface AssembledAlwaysOnItem {
  key: string;
  ref?: Ref;
  layer?: string;
  text: string;
  source: "manual" | "auto" | "layer_default" | "host_rule";
  evidence?: Evidence;
}

export interface AssembledIndexEntry {
  ref: MemoryRef;
  layer: string;
  title: string;
  summary: string;
  viewPath: string;
  source: "manual" | "auto" | "layer_default";
}

export interface AssembledPerTurnItem {
  ref: Ref;
  layer: string;
  speaker: string;
  occurredAt?: string | null;
  text: string;
  truncated: boolean;
  score: number;
}

export interface AssembledContext {
  alwaysOn: AssembledAlwaysOnItem[];
  indexEntries: AssembledIndexEntry[];
  perTurn: AssembledPerTurnItem[];
  inventory: Record<string, number>;
  sourceCount: number;
  missing: {
    key: string;
    reason: "budget" | "unavailable";
    required: boolean;
  }[];
  policy: DeliveryPolicy;
}

export interface AssembleContextParams {
  engine: MemoryEngine;
  scope: ReadScope;
  request: ContextRequest;
  policy?: DeliveryPolicy;
  hostRules?: readonly InjectionRule[];
  precomputedRecall?: readonly Evidence[];
  runRecall?: boolean;
  mountPrefix?: string | null;
  view?: MemoryView;
  readableFileNames?: boolean;
  allowedRefs?: readonly Ref[];
}

function indexKey(space: SpaceRef, kind: "memory" | "source", id: string) {
  return `${spaceKey(space)}|${kind}|${id}`;
}

function formatFactLine(rec: MemoryRecord, ev: Evidence): string {
  const claim = rec.claims?.[0];
  if (rec.layer === "fact" && claim) {
    const val =
      typeof claim.value === "string" ? claim.value : JSON.stringify(claim.value);
    return `[${rec.subject || ev.speaker} · ${claim.predicate}] ${val}`;
  }
  const title = (ev.title || rec.title || "").trim();
  const body = ev.text.trim();
  if (title && body && !body.startsWith(title)) {
    return `${title}: ${body}`;
  }
  return body || title;
}

/**
 * First-class SDK ContextAssembler: unifies always-on push, index-only topic links,
 * per-turn recall push, and pull inventory under a single ReadScope + revocation boundary.
 */
export async function assembleContext(
  params: AssembleContextParams,
): Promise<AssembledContext> {
  const {
    engine,
    scope,
    request,
    hostRules = [],
    precomputedRecall,
    runRecall = false,
    mountPrefix = "/memory",
    readableFileNames = true,
    allowedRefs,
  } = params;
  const policy = params.policy ?? DEFAULT_DELIVERY_POLICY;
  const normalizedMount = mountPrefix?.replace(/[/]+$/, "");
  const view = params.view ?? new MemoryView(engine, scope, {
    mounts: [{ path: "/", sources: scope.readSpaces.map((space) => ({ space })) }],
  }, { allowedRefs, deliveryPolicy: policy, readableFileNames,
    sessionId: request.sessionId, requestId: request.requestId });


  // 1. Load all delivery_states for authorized spaces once
  const allStates = engine.store.listDeliveryStates(scope);
  const statesByTarget = new Map<string, DeliveryStateRecord[]>();
  for (const st of allStates) {
    const k = indexKey(st.space, st.targetKind, st.targetId);
    const list = statesByTarget.get(k) ?? [];
    list.push(st);
    statesByTarget.set(k, list);
  }

  // 2. Enumerate active memory records and verify visibility/revocation in one batch
  const rawRecords = [...engine.store.records(scope)];
  const visibleMemRefs = rawRecords.length
    ? await engine.visibleRefs(
        scope,
        rawRecords.map((r) => r.ref),
        { allowedRefs },
      )
    : [];
  const visibleMemSet = new Set(visibleMemRefs.map(refKey));
  const activeRecords = rawRecords.filter((r) => visibleMemSet.has(refKey(r.ref)));

  // Batch read evidence for records that might enter always_on or index_only
  const classified: {
    record: MemoryRecord;
    delivery: EffectiveDelivery;
  }[] = [];
  const candidateForPush: MemoryRecord[] = [];
  const hiddenKeys = new Set<string>();
  const pullOnlyKeys = new Set<string>();

  for (const rec of activeRecords) {
    const states =
      statesByTarget.get(indexKey(rec.ref.space, "memory", rec.ref.memoryId)) ?? [];
    // Initial check before reading full body (length guardrail re-checked after read)
    const delivery = resolveEffectiveDelivery({
      targetKind: "memory",
      layer: rec.layer,
      states,
      policy,
      sessionId: request.sessionId,
      requestId: request.requestId,
    });
    classified.push({ record: rec, delivery });
    if (delivery.mode === "hidden") {
      hiddenKeys.add(refKey(rec.ref));
      continue;
    }
    if (delivery.mode === "pull_only") {
      pullOnlyKeys.add(refKey(rec.ref));
    }
    if (delivery.mode === "always_on" || delivery.mode === "index_only") {
      candidateForPush.push(rec);
    }
  }

  const pushEvidenceList = candidateForPush.length
    ? await engine.readEvidenceBatch(
        scope,
        candidateForPush.map((r) => r.ref),
        { allowedRefs, query: request.query },
      )
    : [];
  const pushEvidenceMap = new Map<string, Evidence>(
    pushEvidenceList.map((e) => [refKey(e.ref), e]),
  );

  // Re-evaluate length guardrail using real evidence text
  const alwaysOnRecords: {
    record: MemoryRecord;
    evidence: Evidence;
    delivery: EffectiveDelivery;
    rendered: string;
  }[] = [];
  const indexRecords: {
    record: MemoryRecord;
    evidence: Evidence;
    delivery: EffectiveDelivery;
  }[] = [];

  for (const { record } of classified) {
    const ev = pushEvidenceMap.get(refKey(record.ref));
    if (!ev) continue;
    const rendered = formatFactLine(record, ev);
    const states =
      statesByTarget.get(indexKey(record.ref.space, "memory", record.ref.memoryId)) ?? [];
    const finalDelivery = resolveEffectiveDelivery({
      targetKind: "memory",
      layer: record.layer,
      textLength: Array.from(rendered).length,
      states,
      policy,
      sessionId: request.sessionId,
      requestId: request.requestId,
    });
    if (finalDelivery.mode === "always_on") {
      alwaysOnRecords.push({ record, evidence: ev, delivery: finalDelivery, rendered });
    } else if (finalDelivery.mode === "index_only") {
      indexRecords.push({ record, evidence: ev, delivery: finalDelivery });
    }
  }

  // Sort always-on: manual first, then higher priority, then shorter/stable
  alwaysOnRecords.sort((a, b) => {
    const authDiff =
      Number(b.delivery.source === "manual") - Number(a.delivery.source === "manual");
    if (authDiff !== 0) return authDiff;
    if (b.delivery.priority !== a.delivery.priority) {
      return b.delivery.priority - a.delivery.priority;
    }
    return refKey(a.record.ref).localeCompare(refKey(b.record.ref));
  });

  // 3. Resolve host static InjectionRules first so required rules keep strict precedence
  const alwaysOn: AssembledAlwaysOnItem[] = [];
  const missing: AssembledContext["missing"] = [];
  let remainingAlwaysOn = policy.budgets.alwaysOnMaxChars;

  if (hostRules.length) {
    const resolvedHost = await resolveContext(
      engine,
      scope,
      request,
      hostRules,
      remainingAlwaysOn,
      allowedRefs,
      visibleMemRefs,
    );
    missing.push(...resolvedHost.missing);
    for (const item of resolvedHost.items) {
      const cost = Array.from(item.text).length;
      remainingAlwaysOn = Math.max(0, remainingAlwaysOn - cost);
      alwaysOn.push({
        key: item.key,
        ref: item.evidence?.ref,
        layer: item.evidence?.layer,
        text: item.text,
        source: "host_rule",
        evidence: item.evidence,
      });
    }
  }

  const injectedRefs = new Set<string>(
    alwaysOn
      .map((item) => (item.ref && !isSource(item.ref) ? refKey(item.ref) : ""))
      .filter(Boolean),
  );

  for (const item of alwaysOnRecords) {
    if (injectedRefs.has(refKey(item.record.ref))) continue;
    const cost = Array.from(item.rendered).length;
    if (cost > remainingAlwaysOn) {
      missing.push({
        key: `${item.record.layer}:${item.record.ref.memoryId}`,
        reason: "budget",
        required: false,
      });
      continue;
    }
    remainingAlwaysOn -= cost;
    injectedRefs.add(refKey(item.record.ref));
    alwaysOn.push({
      key: `${item.record.layer}:${item.record.ref.memoryId}`,
      ref: item.record.ref,
      layer: item.record.layer,
      text: item.rendered,
      source: item.delivery.source,
      evidence: item.evidence,
    });
  }

  // 4. Build index_only topic map lines (within indexMaxChars budget)
  indexRecords.sort((a, b) => {
    const authDiff =
      Number(b.delivery.source === "manual") - Number(a.delivery.source === "manual");
    if (authDiff !== 0) return authDiff;
    if (b.delivery.priority !== a.delivery.priority) {
      return b.delivery.priority - a.delivery.priority;
    }
    return a.record.title.localeCompare(b.record.title) || refKey(a.record.ref).localeCompare(refKey(b.record.ref));
  });

  const indexEntries: AssembledIndexEntry[] = [];
  let remainingIndex = policy.budgets.indexMaxChars;
  for (const item of indexRecords) {
    const path = view.pathFor(item.record.ref, item.record.layer);
    if (!path) continue;
    const viewPath = normalizedMount !== undefined ? normalizedMount + path : "";
    const rawSummary =
      item.delivery.summary?.trim() ||
      item.evidence.text
        .split(String.fromCharCode(10))
        .map((l) => l.trim())
        .find((l) => l && !l.startsWith("#")) ||
      item.record.title;
    const summary =
      rawSummary.length > 140 ? rawSummary.slice(0, 140) + "…" : rawSummary;
    const cost = viewPath.length + item.record.title.length + summary.length + 12;
    if (cost > remainingIndex) break;
    remainingIndex -= cost;
    indexEntries.push({
      ref: item.record.ref,
      layer: item.record.layer,
      title: item.record.title,
      summary,
      viewPath,
      source: item.delivery.source,
    });
  }

  // 5. Per-turn recall items (re-verify visibility, skip hidden/pull_only/already always_on)
  const rawRecall: readonly Evidence[] =
    precomputedRecall !== undefined
      ? precomputedRecall
      : runRecall && request.query.trim()
        ? await engine.recall(scope, request.query, policy.budgets.perTurnMaxChars, {
            limit: policy.budgets.perTurnMaxItems,
            allowedRefs,
          })
        : [];

  let verifiedRecall = rawRecall;
  if (rawRecall.length) {
    const valid = await engine.visibleRefs(
      scope,
      rawRecall.map((h) => h.ref),
      { allowedRefs },
    );
    const validSet = new Set(valid.map(refKey));
    verifiedRecall = rawRecall.filter((h) => validSet.has(refKey(h.ref)));
  }

  const perTurn: AssembledPerTurnItem[] = [];
  let remainingPerTurn = policy.budgets.perTurnMaxChars;
  for (const hit of verifiedRecall) {
    if (perTurn.length >= policy.budgets.perTurnMaxItems) break;
    const rk = refKey(hit.ref);
    if (hiddenKeys.has(rk)) continue;
    if (!isSource(hit.ref)) {
      if (injectedRefs.has(rk)) continue;
      if (pullOnlyKeys.has(rk)) continue;
    } else {
      // Check if source was manually marked hidden
      const srcStates =
        statesByTarget.get(indexKey(hit.ref.space, "source", hit.ref.sourceId)) ?? [];
      const srcDelivery = resolveEffectiveDelivery({
        targetKind: "source",
        states: srcStates,
        policy,
        sessionId: request.sessionId,
        requestId: request.requestId,
      });
      if (srcDelivery.mode === "hidden") continue;
    }
    const maxItem = Math.min(policy.budgets.perTurnItemMaxChars, remainingPerTurn);
    if (maxItem < 64) break;
    const rawText = hit.text.trim();
    const truncated = rawText.length > maxItem;
    const text = truncated ? rawText.slice(0, maxItem) : rawText;
    remainingPerTurn -= text.length;
    perTurn.push({
      ref: hit.ref,
      layer: hit.layer ?? "source",
      speaker: hit.speaker,
      occurredAt: hit.occurredAt,
      text,
      truncated,
      score: hit.score,
    });
  }

  // Recheck every delivery channel after asynchronous providers and recall have returned.
  const delivered = [
    ...alwaysOn.flatMap((item) => item.ref ? [item.ref] : []),
    ...indexEntries.map((item) => item.ref),
    ...perTurn.map((item) => item.ref),
    ...visibleMemRefs,
  ];
  const valid = new Set((await engine.visibleRefs(scope, delivered, { allowedRefs })).map(refKey));
  const currentStates = new Map<string, DeliveryStateRecord[]>();
  for (const state of engine.store.listDeliveryStates(scope)) {
    const key = indexKey(state.space, state.targetKind, state.targetId);
    const all = currentStates.get(key) ?? [];
    all.push(state);
    currentStates.set(key, all);
  }
  const modeFor = (ref: Ref, layer?: string) => {
    const source = isSource(ref);
    const kind = source ? "source" : "memory";
    return resolveEffectiveDelivery({
      targetKind: kind, layer, policy, sessionId: request.sessionId, requestId: request.requestId,
      states: currentStates.get(indexKey(ref.space, kind, source ? ref.sourceId : ref.memoryId)) ?? [],
    }).mode;
  };
  const deliverable = (ref: Ref, layer?: string) =>
    valid.has(refKey(ref)) && modeFor(ref, layer) !== "hidden";
  const liveInventory: Record<string, number> = {};
  for (const record of activeRecords) {
    if (deliverable(record.ref, record.layer))
      liveInventory[record.layer] = (liveInventory[record.layer] ?? 0) + 1;
  }
  const sourceCount = engine.store.candidates(scope, allowedRefs)
    .filter((ref) => isSource(ref) && modeFor(ref) !== "hidden").length;

  return {
    alwaysOn: alwaysOn.filter((item) => !item.ref || deliverable(item.ref, item.layer)),
    indexEntries: indexEntries.filter((item) => deliverable(item.ref, item.layer) &&
      (!item.viewPath || view.pathFor(item.ref, item.layer) === item.viewPath.slice(normalizedMount?.length ?? 0))),
    perTurn: perTurn.filter((item) => deliverable(item.ref, item.layer) &&
      (isSource(item.ref) || modeFor(item.ref, item.layer) !== "pull_only")),
    inventory: liveInventory,
    sourceCount,
    missing,
    policy,
  };
}

export function setDeliveryMode(
  engine: MemoryEngine,
  access: AccessContext,
  input: {
    space: SpaceRef;
    targetKind: "memory" | "source";
    targetId: string;
    mode: DeliveryMode;
    authority?: DeliveryAuthority;
    lifetime?: DeliveryLifetime;
    owner?: string;
    priority?: number;
    summary?: string;
    reason?: string;
  },
): DeliveryStateRecord {
  access.requireWrite(input.space);
  return engine.store.setDeliveryState(input);
}

export function clearDeliveryMode(
  engine: MemoryEngine,
  access: AccessContext,
  filter: {
    space: SpaceRef;
    targetKind: "memory" | "source";
    targetId: string;
    authority?: DeliveryAuthority;
    lifetime?: DeliveryLifetime;
    owner?: string;
  },
): number {
  access.requireWrite(filter.space);
  return engine.store.clearDeliveryState(filter);
}
