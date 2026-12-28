/**
 * Offline Dreaming consolidation loop:
 * - Data plane: synthesizes evidence-backed `knowledge` topic pages from scattered
 *   episodes/facts (with exact `parents` and `sources` so revoking any L0 source
 *   automatically invalidates dependent pages).
 * - Control plane: writes `authority="auto"` entries to `delivery_states` to set
 *   topic pages to `index_only`, demote absorbed episodes or completed goals to
 *   `pull_only`, and never overrides user `authority="manual"` decisions.
 */
import type { MemoryEngine } from "./engine.mjs";
import {
  DEFAULT_DELIVERY_POLICY,
  resolveEffectiveDelivery,
  type DeliveryPolicy,
} from "./delivery.mjs";
import {
  type AccessContext,
  type Evidence,
  type MemoryRecord,
  type MemoryRef,
  type Revision,
  type SourceRef,
  MemoryRef as MemoryRefClass,
  identity,
  isSource,
  refKey,
  spaceKey,
  unique,
} from "./models.mjs";
import {
  type Model,
  type ProcessorContext,
  type SpaceProcessor,
  callModelJson,
} from "./ports.mjs";
import { terms } from "./text.mjs";

export interface DreamingOptions {
  model?: Model;
  policy?: DeliveryPolicy;
  minEpisodesPerTopic?: number;
  maxTopics?: number;
  maxEpisodesPerRun?: number;
}

export interface DreamingReport {
  topicsCreated: number;
  topicsUpdated: number;
  episodesAbsorbed: number;
  demotedToPull: number;
  promotedToIndex: number;
  skippedManualOverrides: number;
  notes: string[];
}

function collectSources(records: readonly MemoryRecord[]): SourceRef[] {
  const all: SourceRef[] = [];
  for (const r of records) {
    for (const s of r.sources ?? []) {
      all.push(s);
    }
  }
  return unique(all) as SourceRef[];
}

function clusterDeterministic(
  items: { record: MemoryRecord; evidence: Evidence }[],
  minSize: number,
  maxTopics: number,
): { topic: string; summary: string; body: string; members: { record: MemoryRecord; evidence: Evidence }[] }[] {
  const stop = new Set([
    "the", "and", "for", "with", "that", "this", "from", "have", "been", "will",
    "into", "about", "user", "assistant", "system", "message", "memory", "source",
    "可以", "需要", "已经", "现在", "一个", "我们", "这个", "那个", "进行", "使用",
  ]);
  const df = new Map<string, number>();
  const itemTokens = items.map((item) => {
    const raw = terms(`${item.record.title} ${item.evidence.text.slice(0, 260)}`);
    const uniq = [...new Set(raw.filter((t) => t.length >= 3 && !stop.has(t)))];
    for (const t of uniq) df.set(t, (df.get(t) ?? 0) + 1);
    return uniq;
  });

  // Group by most informative recurring keyword
  const buckets = new Map<string, number[]>();
  const maxFreq =
    items.length <= minSize + 2
      ? items.length
      : Math.max(minSize + 2, Math.floor(items.length * 0.85));
  for (let i = 0; i < items.length; i++) {
    const candidates = itemTokens[i]
      .filter((t) => {
        const freq = df.get(t) ?? 0;
        return freq >= minSize && freq <= maxFreq;
      })
      .sort((a, b) => (df.get(b) ?? 0) - (df.get(a) ?? 0));
    if (!candidates.length) continue;
    const key = candidates[0];
    const list = buckets.get(key) ?? [];
    list.push(i);
    buckets.set(key, list);
  }

  const used = new Set<number>();
  const out: {
    topic: string;
    summary: string;
    body: string;
    members: { record: MemoryRecord; evidence: Evidence }[];
  }[] = [];

  const sortedBuckets = [...buckets.entries()].sort(
    (a, b) => b[1].length - a[1].length,
  );
  const nl = String.fromCharCode(10);
  for (const [kw, indices] of sortedBuckets) {
    if (out.length >= maxTopics) break;
    const fresh = indices.filter((idx) => !used.has(idx));
    if (fresh.length < minSize) continue;
    for (const idx of fresh) used.add(idx);
    const members = fresh.map((idx) => items[idx]);
    const topic = `Topic: ${kw}`;
    const summary = `Consolidated ${members.length} related episodes around "${kw}".`;
    const lines = [
      `## Summary`,
      summary,
      "",
      `## Evidence Points (${members.length})`,
      ...members.slice(0, 12).map((m) => {
        const snippet = m.evidence.text.replace(/\s+/g, " ").trim().slice(0, 180);
        return `- [${m.record.ref.memoryId.slice(0, 8)}] ${snippet}`;
      }),
    ];
    out.push({ topic, summary, body: lines.join(nl), members });
  }
  return out;
}

async function clusterWithModel(
  model: Model,
  items: { record: MemoryRecord; evidence: Evidence }[],
  minSize: number,
  maxTopics: number,
): Promise<
  {
    topic: string;
    summary: string;
    body: string;
    members: { record: MemoryRecord; evidence: Evidence }[];
  }[]
> {
  const byId = new Map(items.map((x) => [x.record.ref.memoryId, x]));
  const compact = items.map((x) => ({
    id: x.record.ref.memoryId,
    title: x.record.title.slice(0, 80),
    text: x.evidence.text.slice(0, 220),
  }));
  const out = await callModelJson(
    model,
    `You consolidate scattered episodic memories into concise, durable topic knowledge pages. Group only genuinely related items (at least ${minSize} items per topic, at most ${maxTopics} topics). Cite exact item IDs from the input; never invent IDs or facts. Return JSON {topics: [{title, summary, body, item_ids}]}.`,
    JSON.stringify({ episodes: compact }),
    {
      type: "object",
      properties: {
        topics: {
          type: "array",
          items: {
            type: "object",
            properties: {
              title: { type: "string" },
              summary: { type: "string" },
              body: { type: "string" },
              item_ids: { type: "array", items: { type: "string" } },
            },
            required: ["title", "summary", "body", "item_ids"],
          },
        },
      },
      required: ["topics"],
    },
    "dreaming_consolidate",
  );
  if (!out || typeof out !== "object" || Array.isArray(out)) return [];
  const rawTopics = (out as Record<string, unknown>).topics;
  if (!Array.isArray(rawTopics)) return [];
  const result: {
    topic: string;
    summary: string;
    body: string;
    members: { record: MemoryRecord; evidence: Evidence }[];
  }[] = [];
  for (const t of rawTopics.slice(0, maxTopics)) {
    if (!t || typeof t !== "object" || Array.isArray(t)) continue;
    const obj = t as Record<string, unknown>;
    const topic = typeof obj.title === "string" ? obj.title.trim() : "";
    const summary = typeof obj.summary === "string" ? obj.summary.trim() : "";
    const body = typeof obj.body === "string" ? obj.body.trim() : "";
    const ids = Array.isArray(obj.item_ids)
      ? obj.item_ids.filter((id): id is string => typeof id === "string")
      : [];
    const members = [...new Set(ids)]
      .map((id) => byId.get(id))
      .filter((x): x is { record: MemoryRecord; evidence: Evidence } => Boolean(x));
    if (!topic || !body || members.length < minSize) continue;
    result.push({
      topic,
      summary: summary || body.slice(0, 120),
      body,
      members,
    });
  }
  return result;
}

async function auditStaleFactsWithModel(
  model: Model,
  facts: { record: MemoryRecord; evidence: Evidence }[],
  recentEpisodes: { record: MemoryRecord; evidence: Evidence }[],
): Promise<Map<string, string>> {
  const demote = new Map<string, string>();
  if (!facts.length || !recentEpisodes.length) return demote;
  const out = await callModelJson(
    model,
    "Review active always-on facts/goals against recent episodes. Return JSON {demote: [{id, reason}]} ONLY for goals that are clearly completed or facts explicitly superseded/obsolete. Keep ongoing preferences and active rules.",
    JSON.stringify({
      active_facts: facts.map((f) => ({
        id: f.record.ref.memoryId,
        subject: f.record.subject,
        claims: f.record.claims ?? [],
        text: f.evidence.text.slice(0, 220),
      })),
      recent_episodes: recentEpisodes.slice(-25).map((e) => ({
        id: e.record.ref.memoryId,
        text: e.evidence.text.slice(0, 200),
      })),
    }),
    {
      type: "object",
      properties: {
        demote: {
          type: "array",
          items: {
            type: "object",
            properties: {
              id: { type: "string" },
              reason: { type: "string" },
            },
            required: ["id", "reason"],
          },
        },
      },
      required: ["demote"],
    },
    "dreaming_audit_facts",
  );
  if (!out || typeof out !== "object" || Array.isArray(out)) return demote;
  const rows = (out as Record<string, unknown>).demote;
  if (!Array.isArray(rows)) return demote;
  for (const r of rows) {
    if (!r || typeof r !== "object" || Array.isArray(r)) continue;
    const obj = r as Record<string, unknown>;
    if (typeof obj.id === "string" && typeof obj.reason === "string" && obj.reason.trim()) {
      demote.set(obj.id, obj.reason.trim());
    }
  }
  return demote;
}

/**
 * Execute one offline Dreaming consolidation pass for a single authorized space.
 */
export async function runDreamingConsolidation(
  engine: MemoryEngine,
  access: AccessContext,
  space: MemoryRef["space"],
  options: DreamingOptions = {},
): Promise<DreamingReport> {
  access.requireWrite(space);
  const policy = options.policy ?? DEFAULT_DELIVERY_POLICY;
  const minEpisodesPerTopic = options.minEpisodesPerTopic ?? 3;
  const maxTopics = options.maxTopics ?? 6;
  const maxEpisodesPerRun = options.maxEpisodesPerRun ?? 60;

  const report: DreamingReport = {
    topicsCreated: 0,
    topicsUpdated: 0,
    episodesAbsorbed: 0,
    demotedToPull: 0,
    promotedToIndex: 0,
    skippedManualOverrides: 0,
    notes: [],
  };

  const narrowed = access.narrow([space]);
  const allRecords = [...engine.store.records(narrowed)];
  if (!allRecords.length) {
    report.notes.push("空间暂无活跃记忆，跳过整理。");
    return report;
  }

  const visibleRefs = await engine.visibleRefs(
    narrowed,
    allRecords.map((r) => r.ref),
  );
  const visibleSet = new Set(visibleRefs.map(refKey));
  const activeRecords = allRecords.filter((r) => visibleSet.has(refKey(r.ref)));

  // Collect delivery states to respect manual overrides
  const statesById = new Map<string, ReturnType<MemoryEngine["store"]["listDeliveryStates"]>>();
  for (const st of engine.store.listDeliveryStates(narrowed, {
    targetKind: "memory",
  })) {
    const list = statesById.get(st.targetId) ?? [];
    list.push(st);
    statesById.set(st.targetId, list);
  }
  const hasManualOverride = (memoryId: string) =>
    (statesById.get(memoryId) ?? []).some((s) => s.authority === "manual");

  // Track episodes already referenced as parents by existing knowledge pages
  const absorbedEpisodeIds = new Set<string>();
  for (const r of activeRecords) {
    if (r.layer === "knowledge") {
      for (const p of r.parents ?? []) absorbedEpisodeIds.add(p.memoryId);
    }
  }

  const unabsorbedEpisodes = activeRecords
    .filter((r) => r.layer === "episode" && !absorbedEpisodeIds.has(r.ref.memoryId))
    .slice(-maxEpisodesPerRun);
  const activeFacts = activeRecords.filter((r) => r.layer === "fact");

  const toRead = [...unabsorbedEpisodes, ...activeFacts];
  const evidenceList = toRead.length
    ? await engine.readEvidenceBatch(
        narrowed,
        toRead.map((r) => r.ref),
      )
    : [];
  const evidenceMap = new Map(evidenceList.map((e) => [refKey(e.ref), e]));

  const epItems = unabsorbedEpisodes
    .map((record) => ({ record, evidence: evidenceMap.get(refKey(record.ref))! }))
    .filter((x) => Boolean(x.evidence));
  const factItems = activeFacts
    .map((record) => ({ record, evidence: evidenceMap.get(refKey(record.ref))! }))
    .filter((x) => Boolean(x.evidence));

  // 1. Consolidate scattered episodes into evidence-backed `knowledge` topic pages
  let clusters: {
    topic: string;
    summary: string;
    body: string;
    members: { record: MemoryRecord; evidence: Evidence }[];
  }[] = [];

  if (epItems.length >= minEpisodesPerTopic) {
    if (options.model) {
      try {
        clusters = await clusterWithModel(
          options.model,
          epItems,
          minEpisodesPerTopic,
          maxTopics,
        );
      } catch (err) {
        report.notes.push(
          `模型聚类降级为确定性聚类：${err instanceof Error ? err.message : String(err)}`,
        );
      }
    }
    if (!clusters.length) {
      clusters = clusterDeterministic(epItems, minEpisodesPerTopic, maxTopics);
    }
  }

  for (const cluster of clusters) {
    const memberRecords = cluster.members.map((m) => m.record);
    const parents = memberRecords.map((r) => r.ref);
    const sources = collectSources(memberRecords);
    if (!sources.length) continue;

    const topicSlug = cluster.topic
      .toLowerCase()
      .replace(/[^\p{L}\p{N}]+/gu, "-")
      .replace(/^-+|-+$/g, "")
      .slice(0, 48);
    const memoryId = identity("dreaming-knowledge", spaceKey(space), topicSlug || cluster.topic);
    const prev = engine.store.current(new MemoryRefClass(space, memoryId, 1)) as
      | MemoryRecord
      | undefined;
    const expectedVersion = prev && !isSource(prev.ref) ? prev.ref.version : 0;
    const opId = identity(
      "dreaming-knowledge-op",
      memoryId,
      String(expectedVersion + 1),
      ...parents.map(refKey),
    );
    const revision: Revision = {
      operationId: opId,
      expectedVersion,
      record: {
        ref: new MemoryRefClass(space, memoryId, expectedVersion + 1),
        layer: "knowledge",
        title: cluster.topic,
        subject: access.principalId,
        speaker: access.principalId,
        content: cluster.body,
        parents,
        sources,
      },
    };
    await engine.publish(access, revision);
    if (expectedVersion === 0) report.topicsCreated++;
    else report.topicsUpdated++;

    // Control plane: tag topic page as index_only (unless manually overridden)
    if (hasManualOverride(memoryId)) {
      report.skippedManualOverrides++;
    } else {
      engine.store.setDeliveryState({
        space,
        targetKind: "memory",
        targetId: memoryId,
        mode: "index_only",
        authority: "auto",
        lifetime: "persistent",
        summary: cluster.summary,
        reason: `dreaming: consolidated ${memberRecords.length} episodes`,
      });
      report.promotedToIndex++;
    }

    // Control plane: demote absorbed episodes to pull_only (respecting manual locks)
    for (const ep of memberRecords) {
      if (hasManualOverride(ep.ref.memoryId)) {
        report.skippedManualOverrides++;
        continue;
      }
      engine.store.setDeliveryState({
        space,
        targetKind: "memory",
        targetId: ep.ref.memoryId,
        mode: "pull_only",
        authority: "auto",
        lifetime: "persistent",
        reason: `dreaming: absorbed into knowledge "${cluster.topic}"`,
      });
      report.episodesAbsorbed++;
      report.demotedToPull++;
    }
  }

  // 2. Audit always-on facts/goals for completion, staleness, or excessive length
  let staleMap = new Map<string, string>();
  if (options.model && factItems.length && epItems.length) {
    try {
      staleMap = await auditStaleFactsWithModel(options.model, factItems, epItems);
    } catch (err) {
      report.notes.push(
        `模型事实复核跳过：${err instanceof Error ? err.message : String(err)}`,
      );
    }
  }

  for (const item of factItems) {
    const id = item.record.ref.memoryId;
    if (hasManualOverride(id)) {
      if (staleMap.has(id)) report.skippedManualOverrides++;
      continue;
    }
    const staleReason = staleMap.get(id);
    if (staleReason) {
      engine.store.setDeliveryState({
        space,
        targetKind: "memory",
        targetId: id,
        mode: "pull_only",
        authority: "auto",
        lifetime: "persistent",
        reason: `dreaming: ${staleReason}`,
      });
      report.demotedToPull++;
      continue;
    }
    const currentDelivery = resolveEffectiveDelivery({
      targetKind: "memory",
      layer: item.record.layer,
      textLength: Array.from(item.evidence.text).length,
      states: statesById.get(id) ?? [],
      policy,
    });
    if (currentDelivery.downgradedFrom === "always_on") {
      engine.store.setDeliveryState({
        space,
        targetKind: "memory",
        targetId: id,
        mode: currentDelivery.mode,
        authority: "auto",
        lifetime: "persistent",
        reason: `dreaming: exceeds always-on length cap (${policy.budgets.alwaysOnItemMaxChars})`,
      });
      report.demotedToPull++;
    }
  }

  if (
    !report.topicsCreated &&
    !report.topicsUpdated &&
    !report.demotedToPull &&
    !report.notes.length
  ) {
    report.notes.push("已完成巡检，当前无需新增专题页或调整投递档位。");
  }
  return report;
}

/**
 * Standard SpaceProcessor facade registered as `dreaming.consolidate` so hosts
 * can declare Dreaming in plugin bindings & verify layer contracts.
 */
export class DreamingProcessor implements SpaceProcessor {
  readonly sourceOnly = false;
  readonly consumesLayers = ["episode", "fact", "skill"] as const;
  readonly producesLayers = ["knowledge"] as const;

  constructor(readonly options: DreamingOptions = {}) {}

  async process(_context: ProcessorContext): Promise<Revision[]> {
    // Dreaming operates on space-wide batches via runDreamingConsolidation().
    return [];
  }
}
