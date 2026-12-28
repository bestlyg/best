import type { DeliveryOverrides } from "./delivery-policy.mjs";
import { join } from "node:path";
import type { PluginBinding, PluginConfig } from "./runtime.mjs";
import type { Preset } from "./configuration.mjs";

/** Initial delivery settings for the shipped application presets. */
export const presetDeliveryDefaults: DeliveryOverrides = {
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
  oversizedAlwaysOn: { knowledge: "index_only" },
};

export const PROFILE_PREDICATES = [
  "preference",
  "state",
  "relationship",
  "goal",
] as const;

export const ADVANCED_COVERAGE_EXEMPT_LAYERS = ["fact"] as const;

export const QWEN_PRESET: Preset = {
  name: "qwen38-27b",
  version: "2.0.1",
  extends: "advanced@1.0.0",
  targetModel: "qwen38_27b_junlian_tp4",
};

export interface QwenPresetConfigOptions {
  offline?: boolean;
  hostRanker?: boolean;
  hostScorer?: boolean;
  storageRoot?: string;
}

/** Aligned with Python presets/qwen38_27b.py (qwen38-27b@2.0.1). */
export function qwen38Config(
  options: QwenPresetConfigOptions = {},
): PluginConfig {
  const base = advancedConfig({
    offline: options.offline ?? false,
    hostRanker: options.hostRanker ?? false,
    storageRoot: options.storageRoot,
  });
  if (options.offline) return base;
  const byName = new Map<string, PluginBinding>(
    base.bindings.map((b) => [b.name, structuredClone(b)]),
  );
  const recall = byName.get("recall")!;
  byName.set("recall", {
    ...recall,
    dependencies: {
      ...(recall.dependencies ?? {}),
      retrievers: ["search", "vector", "example_search"],
      composer: "example_delivery",
      ...(options.hostScorer
        ? { composition_filters: ["long_focused_shortlist"] }
        : {}),
    },
  });
  byName.set("example_search", {
    name: "example_search",
    pluginId: "lexical.bm25",
    options: { layers: ["example"], include_sources: false, memory_title_only: true },
    dependencies: { store: "store" },
  });
  byName.set("action_examples", {
    name: "action_examples",
    pluginId: "action.example.curate",
    options: {
      outcome_claim: "execution.succeeded",
      from_trace: true,
      compact_request: true,
    },
    dependencies: { store: "store" },
  });
  byName.set("examples", {
    name: "examples",
    pluginId: "curate.processor",
    dependencies: { curator: "action_examples" },
  });
  byName.set("execution", {
    name: "execution",
    pluginId: "action.complete",
    options: { processors: ["examples"] },
    dependencies: { recorder: "actions" },
  });
  const baseComposer = byName.get("composer")!;
  byName.set("composer", {
    ...baseComposer,
    options: {
      ...(baseComposer.options ?? {}),
      layer_limits: { example: 0, action_trace: 0 },
    },
  });
  byName.set("example_delivery", {
    name: "example_delivery",
    pluginId: "action.example.replace_sources",
    options: { max_examples: 2 },
    dependencies: { delegate: "session_cohesion" },
  });
  byName.set("session_cohesion", {
    name: "session_cohesion",
    pluginId: "session_cohesion.compose",
    options: {
      max_sessions: 8,
      max_followups: 6,
      max_session_chars: 4096,
      min_opening_ratio: 0.4,
    },
    dependencies: {
      store: "store",
      delegate: "composer",
      passthrough: "ordered_excerpts",
    },
  });
  byName.set("ordered_excerpts", {
    name: "ordered_excerpts",
    pluginId: "session.compose",
    options: { projected_sources_only: true },
    dependencies: { store: "store", delegate: "adjacent_messages" },
  });
  byName.set("adjacent_messages", {
    name: "adjacent_messages",
    pluginId: "session.compose",
    options: { group_adjacent: true },
    dependencies: { store: "store", delegate: "retained_neighbors" },
  });
  byName.set("retained_neighbors", {
    name: "retained_neighbors",
    pluginId: "retained_neighbor.compose",
    options: { retain_percent: 85 },
    dependencies: { store: "store", delegate: "projected_sources" },
  });
  byName.set("projected_sources", {
    name: "projected_sources",
    pluginId: "source_projection.compose",
    options: { k: 60, retain_derived: true, restore_source_rank: true },
    dependencies: { delegate: "composer" },
  });
  if (options.hostScorer) {
    byName.set("long_focused_shortlist", {
      name: "long_focused_shortlist",
      pluginId: "long_source.passages",
      options: { min_chars: 4096, min_sources: 4 },
      dependencies: { delegate: "focused_passage_shortlist" },
    });
    byName.set("focused_passage_shortlist", {
      name: "focused_passage_shortlist",
      pluginId: "cross_encoder.passages",
      options: {
        max_pairs: 64,
        max_passages: 12,
        min_score_margin: 0.12,
        expand_before_chars: 300,
        expand_after_chars: 600,
        expand_min_unit_chars: 140,
      },
      dependencies: {
        scorer: "passage_scorer",
        candidate_filter: "ranked_passage_links",
      },
    });
    byName.set("ranked_passage_links", {
      name: "ranked_passage_links",
      pluginId: "linked.passages",
      options: {
        anchors: 12,
        links: 52,
        hops: 2,
        diversify_anchors: true,
        diversify_link_origins: true,
      },
    });
    byName.set("passage_scorer", {
      name: "passage_scorer",
      pluginId: "host.scorer",
    });
  }
  const processors = [
    ...new Set([...(base.processors ?? []), "examples"]),
  ];
  return {
    ...base,
    bindings: [...byName.values()],
    processors,
  };
}

function withLocalStorage(
  config: PluginConfig,
  storageRoot?: string,
): PluginConfig {
  if (!storageRoot) return config;
  const byName = new Map<string, PluginBinding>(
    config.bindings.map((b) => [b.name, structuredClone(b)]),
  );
  byName.set("store", {
    name: "store",
    pluginId: "sqlite.store",
    options: { path: join(storageRoot, "memory.node.sqlite3") },
  });
  byName.set("files", {
    name: "files",
    pluginId: "local.files",
    options: { path: join(storageRoot, "bodies") },
  });
  const vec = byName.get("vectors");
  if (vec) {
    byName.set("vectors", {
      ...vec,
      pluginId: "sqlite.vector",
      options: {
        ...(vec.options ?? {}),
        path: join(storageRoot, "vectors.node.sqlite3"),
      },
    });
  }
  for (const [name, b] of byName) {
    if (b.pluginId === "lexical.bm25" || b.pluginId === "speaker.bm25") {
      byName.set(name, {
        ...b,
        dependencies: { ...(b.dependencies ?? {}), files: "files" },
      });
    }
  }
  return {
    ...config,
    bindings: [...byName.values()],
    files: "files",
  };
}

export function defaultConfig(options: { storageRoot?: string } = {}): PluginConfig {
  return withLocalStorage(
    {
      bindings: [
        { name: "store", pluginId: "memory.store" },
        { name: "source", pluginId: "inline.source" },
        { name: "search", pluginId: "sqlite.fts", dependencies: { store: "store" } },
        { name: "ranker", pluginId: "budget.rank" },
        {
          name: "recall",
          pluginId: "recall.pipeline",
          dependencies: { retrievers: ["search"], ranker: "ranker" },
        },
      ],
      storage: "store",
      providers: ["source"],
      recall: "recall",
    },
    options.storageRoot,
  );
}

export function recommendedConfig(
  options: { storageRoot?: string } = {},
): PluginConfig {
  return withLocalStorage(
    {
      bindings: [
        { name: "store", pluginId: "memory.store" },
        { name: "source", pluginId: "inline.source" },
        { name: "search", pluginId: "lexical.bm25", dependencies: { store: "store" } },
        { name: "embedding", pluginId: "host.embedding" },
        { name: "vectors", pluginId: "memory.vector" },
        {
          name: "vector",
          pluginId: "vector.search",
          options: { project_matches: false },
          dependencies: { index: "vectors", embedding: "embedding" },
        },
        {
          name: "chunker",
          pluginId: "sliding_text.chunk",
          options: { max_chars: 800, overlap: 160 },
        },
        { name: "fusion", pluginId: "rrf.fusion" },
        { name: "ranker", pluginId: "budget.rank" },
        { name: "composer", pluginId: "budget.compose" },
        {
          name: "recall",
          pluginId: "recall.pipeline",
          dependencies: {
            retrievers: ["search", "vector"],
            fusion: "fusion",
            ranker: "ranker",
            composer: "composer",
            vectors: "vectors",
            embedding: "embedding",
            chunker: "chunker",
          },
        },
      ],
      storage: "store",
      providers: ["source"],
      recall: "recall",
    },
    options.storageRoot,
  );
}

export interface AdvancedConfigOptions {
  offline?: boolean;
  hostRanker?: boolean;
  profileUpdates?: boolean;
  executionLessons?: boolean;
  executionExamples?: number;
  storageRoot?: string;
}

export function advancedConfig(
  options: AdvancedConfigOptions = {},
): PluginConfig {
  const offline = options.offline ?? false;
  const base = offline ? defaultConfig() : recommendedConfig();
  const byName = new Map<string, PluginBinding>(
    base.bindings.map((b) => [b.name, structuredClone(b)]),
  );
  if (options.hostRanker) {
    byName.set("ranker", { name: "ranker", pluginId: "host.ranker" });
  }
  const compositionOpts: Record<string, unknown> = {
    coverage: true,
    coverage_exempt_layers: [...ADVANCED_COVERAGE_EXEMPT_LAYERS],
  };
  if (options.executionExamples && options.executionExamples > 0) {
    compositionOpts.layer_limits = { example: options.executionExamples };
  }
  byName.set("composer", {
    name: "composer",
    pluginId: "budget.compose",
    options: compositionOpts,
  });
  byName.set("query_window", { name: "query_window", pluginId: "query.excerpt" });
  byName.set("long_source", {
    name: "long_source",
    pluginId: "overflow.excerpt",
    dependencies: { excerpt: "query_window" },
  });
  byName.set("routing", {
    name: "routing",
    pluginId: "adaptive.routing",
    dependencies: offline
      ? { overflow: "long_source" }
      : { overflow: "long_source", vector: "vector" },
  });
  const recall = byName.get("recall")!;
  byName.set("recall", {
    ...recall,
    dependencies: {
      ...(recall.dependencies ?? {}),
      routing: "routing",
      composer: "composer",
    },
  });
  byName.set("episode", {
    name: "episode",
    pluginId: "episode.review",
    dependencies: { store: "store" },
  });
  byName.set("episodes", {
    name: "episodes",
    pluginId: "review.processor",
    dependencies: offline
      ? { reviewer: "episode", routing: "routing" }
      : { reviewer: "episode" },
  });

  if (offline) {
    byName.set("search", {
      name: "search",
      pluginId: "lexical.bm25",
      dependencies: { store: "store" },
    });
    return withLocalStorage(
      {
        ...base,
        bindings: [...byName.values()],
        processors: ["episodes"],
      },
      options.storageRoot,
    );
  }

  const vec = byName.get("vector")!;
  byName.set("vector", {
    ...vec,
    options: { ...(vec.options ?? {}), query_timeout_seconds: 4.0 },
  });
  const processors = ["profile", "evolution", "episodes", "skills", "lessons"];
  if (options.profileUpdates) {
    const r = byName.get("recall")!;
    byName.set("recall", {
      ...r,
      dependencies: { ...(r.dependencies ?? {}), expanders: ["updates"] },
    });
    byName.set("updates", {
      name: "updates",
      pluginId: "profile.updates.expand",
      dependencies: { store: "store" },
    });
  }
  if (options.executionExamples && options.executionExamples > 0) {
    const r = byName.get("recall")!;
    byName.set("recall", {
      ...r,
      dependencies: {
        ...(r.dependencies ?? {}),
        retrievers: ["search", "vector", "example_search"],
      },
    });
    byName.set("example_search", {
      name: "example_search",
      pluginId: "lexical.bm25",
      options: { layers: ["example"], include_sources: false, memory_title_only: true },
      dependencies: { store: "store" },
    });
    byName.set("action_examples", {
      name: "action_examples",
      pluginId: "action.example.curate",
      options: { outcome_claim: "execution.succeeded", from_trace: true },
      dependencies: { store: "store" },
    });
    byName.set("examples", {
      name: "examples",
      pluginId: "curate.processor",
      dependencies: { curator: "action_examples" },
    });
    processors.push("examples");
  }
  byName.set("model", { name: "model", pluginId: "host.model" });
  byName.set("statements", {
    name: "statements",
    pluginId: "profile.review",
    options: {
      connection_id: "inline",
      speaker: "user",
      predicates: [...PROFILE_PREDICATES],
    },
    dependencies: { model: "model" },
  });
  byName.set("profile", {
    name: "profile",
    pluginId: "review.processor",
    dependencies: { reviewer: "statements", routing: "routing" },
  });
  byName.set("changes", {
    name: "changes",
    pluginId: "profile.evolution",
    options: options.profileUpdates ? { index_parent_links: true } : {},
    dependencies: { model: "model" },
  });
  byName.set("evolution", {
    name: "evolution",
    pluginId: "curate.processor",
    dependencies: { curator: "changes" },
  });
  byName.set("resolver", { name: "resolver", pluginId: "fact.corrections" });
  byName.set("facts", {
    name: "facts",
    pluginId: "fact.reader",
    dependencies: { resolver: "resolver" },
  });
  byName.set("actions", { name: "actions", pluginId: "action.trace" });
  byName.set("feedback", { name: "feedback", pluginId: "evidence.feedback" });
  byName.set("outcomes", {
    name: "outcomes",
    pluginId: "evidence.curate",
    options: {
      transitions: { feedback: "skill", action_trace: "skill" },
      outcome_claim: "execution.succeeded",
      failure_layer: "caution",
    },
    dependencies: { store: "store", model: "model" },
  });
  byName.set("skills", {
    name: "skills",
    pluginId: "curate.processor",
    dependencies: { curator: "outcomes" },
  });
  byName.set("lesson_curator", {
    name: "lesson_curator",
    pluginId: "action.lesson",
    dependencies: { model: "model" },
  });
  byName.set("lessons", {
    name: "lessons",
    pluginId: "curate.processor",
    dependencies: { curator: "lesson_curator" },
  });

  return withLocalStorage(
    {
      ...base,
      bindings: [...byName.values()],
      processors,
    },
    options.storageRoot,
  );
}
