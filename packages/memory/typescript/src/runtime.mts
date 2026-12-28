import {
  advancedConfig,
  defaultConfig,
  qwen38Config,
  recommendedConfig,
} from "./presets.mjs";
import { CrossEncoderRanker } from "./plugins/retrieval-base.mjs";
import type { PairScorer } from "./ports.mjs";
import {
  BestMemory,
  resolvePreset,
  type BestMemoryOptions,
} from "./configuration.mjs";
import { type MaybePromise, nonempty } from "./models.mjs";
import { SQLiteSemanticStore } from "./storage.mjs";
import type {
  DependencyPolicy,
  EmbeddingModel,
  EvidenceComposer,
  MemoryFileStore,
  Model,
  Ranker,
  Retriever,
  SourceProvider,
  SpaceProcessor,
  VectorIndex,
} from "./ports.mjs";
import type { RecallPipeline } from "./plugins/composers.mjs";
import {
  registerBuiltinPlugins,
  registerCorePlugins,
} from "./plugins/registry.mjs";

export interface PluginBinding {
  name: string;
  pluginId: string;
  options?: Record<string, unknown>;
  dependencies?: Record<string, string | readonly string[]>;
}
export interface PluginSpec<T> {
  pluginId: string;
  port: string;
  contractVersion?: 1;
  hostOwned?: boolean;
  requires?: readonly string[];
  optional?: readonly string[];
  many?: readonly string[];
  validate: (raw: Record<string, unknown>) => T;
}
type Dependencies = Readonly<Record<string, unknown>>;
type Factory<T> = (options: T, deps: Dependencies) => MaybePromise<unknown>;
type Registered = { spec: PluginSpec<unknown>; build: Factory<unknown> };

export class PluginRegistry {
  readonly #registry = new Map<string, Registered>();

  get plugins(): ReadonlyMap<string, PluginSpec<unknown>> {
    return new Map(
      [...this.#registry.entries()].map(([id, entry]) => [id, entry.spec]),
    );
  }

  has(pluginId: string): boolean {
    return this.#registry.has(pluginId);
  }

  list(): PluginSpec<unknown>[] {
    return [...this.#registry.values()].map((r) => r.spec);
  }

  register<T>(spec: PluginSpec<T>, factory: Factory<T>) {
    nonempty(spec.pluginId);
    nonempty(spec.port);
    const names = [...(spec.requires ?? []), ...(spec.optional ?? [])];
    if (
      this.#registry.has(spec.pluginId) ||
      (spec.contractVersion !== undefined && spec.contractVersion !== 1) ||
      new Set(names).size !== names.length ||
      spec.many?.some((k) => !names.includes(k))
    )
      throw Error("Invalid or duplicate plugin");
    this.#registry.set(spec.pluginId, {
      spec,
      build: factory as Factory<unknown>,
    });
    return this;
  }

  plan(bindings: readonly PluginBinding[]) {
    const keys = new Set(bindings.map((b) => b.name));
    if (keys.size !== bindings.length) throw Error("Duplicate plugin binding");
    const pending = new Map(
      structuredClone(bindings).map((b) => {
        nonempty(b.name);
        const entry = this.#registry.get(b.pluginId);
        if (!entry) throw Error("Unknown plugin " + b.pluginId);
        const { spec } = entry,
          deps = b.dependencies ?? {};
        if (spec.requires?.some((k) => !Object.hasOwn(deps, k)))
          throw Error("Missing required dependency");
        const refs: string[] = [];
        for (const [name, value] of Object.entries(deps)) {
          if (!spec.requires?.includes(name) && !spec.optional?.includes(name))
            throw Error("Unknown dependency");
          if (!!spec.many?.includes(name) !== Array.isArray(value))
            throw Error("Wrong dependency cardinality");
          const targets = typeof value === "string" ? [value] : value;
          if (targets.some((k) => !keys.has(k)))
            throw Error("Missing dependency target");
          refs.push(...targets);
        }
        return [
          b.name,
          {
            name: b.name,
            entry,
            options: spec.validate(b.options ?? {}),
            refs,
            deps,
          },
        ] as const;
      }),
    );
    const ordered = [];
    while (pending.size) {
      const ready = [...pending.values()].filter((p) =>
        p.refs.every((ref) => !pending.has(ref)),
      );
      if (!ready.length) throw Error("Cyclic plugin dependency");
      for (const p of ready) {
        pending.delete(p.name);
        ordered.push(p);
      }
    }
    return ordered;
  }
}

/** Own only resources returned by registered factories, and unwind them in reverse creation order. */
export class PluginRuntime {
  readonly #instances = new Map<
    string,
    { value: unknown; port: string; owned: boolean }
  >();
  readonly #plan: ReturnType<PluginRegistry["plan"]>;
  #started = false;
  constructor(registry: PluginRegistry, bindings: readonly PluginBinding[]) {
    this.#plan = registry.plan(bindings);
  }
  async start() {
    if (this.#started) throw Error("Plugin runtime cannot be reused");
    this.#started = true;
    try {
      for (const { name, entry, options, deps } of this.#plan) {
        const args = Object.fromEntries(
          Object.entries(deps).map(([key, refs]) => [
            key,
            typeof refs === "string"
              ? this.get(refs)
              : refs.map((r) => this.get(r)),
          ]),
        );
        const value = await entry.build(options, Object.freeze(args));
        if (value == null) throw Error("Empty plugin instance");
        this.#instances.set(name, {
          value,
          port: entry.spec.port,
          owned: entry.spec.hostOwned !== true,
        });
      }
      return this;
    } catch (error) {
      await this.close();
      throw error;
    }
  }
  describe() {
    return this.#plan.map(({ name, entry, options, deps }) => ({
      name,
      pluginId: entry.spec.pluginId,
      port: entry.spec.port,
      version: entry.spec.contractVersion ?? 1,
      options: structuredClone(options),
      dependencies: structuredClone(deps),
    }));
  }
  get<T = unknown>(name: string, port?: string): T {
    const item = this.#instances.get(name);
    if (!item || (port && item.port !== port))
      throw Error("Missing binding or wrong plugin port: " + name);
    return item.value as T;
  }
  async close() {
    const errors: unknown[] = [];
    const owned = [
      ...new Set(
        [...this.#instances.values()]
          .filter((i) => i.owned)
          .map((i) => i.value),
      ),
    ].reverse();
    this.#instances.clear();
    for (const value of owned) {
      const instance = value as Partial<AsyncDisposable & Disposable> & {
        close?: () => MaybePromise<void>;
      };
      try {
        const release =
          instance[Symbol.asyncDispose] ??
          instance[Symbol.dispose] ??
          instance.close;
        if (typeof release === "function") await release.call(instance);
      } catch (e) {
        errors.push(e);
      }
    }
    if (errors.length)
      throw new AggregateError(errors, "Plugin release failed");
  }
  async [Symbol.asyncDispose]() {
    await this.close();
  }
}

export function coreRegistry(): PluginRegistry {
  return registerCorePlugins(new PluginRegistry());
}

export function builtinRegistry(): PluginRegistry {
  return registerBuiltinPlugins(new PluginRegistry());
}

export interface PluginConfig {
  bindings: PluginBinding[];
  storage?: string;
  files?: string;
  recall?: string;
  processors?: string[];
  providers?: string[];
  retrievers?: string[];
  model?: string;
  embedding?: string;
  ranker?: string;
  composer?: string;
  vectors?: string;
  dependencyPolicy?: string;
}

/** Select built-in bindings using capabilities explicitly supplied by the host. */
export function planBuiltinPreset(
  requested: string,
  capabilities: {
    model?: boolean;
    embedding?: boolean;
    scorer?: boolean;
    hostRanker?: boolean;
  },
  options: { storageRoot?: string; allowDegraded?: boolean } = {},
) {
  const { name, version } = resolvePreset(requested).at(-1)!;
  const { model, embedding, scorer, hostRanker = scorer } = capabilities;
  const diagnostics: string[] = [];
  if (name !== "default" && !embedding) diagnostics.push("missing embedding");
  if ((name === "advanced" || name === "qwen38-27b") && !model)
    diagnostics.push("missing model");
  if (diagnostics.length && !options.allowDegraded)
    throw Error("Preset " + requested + ": " + diagnostics.join(", "));
  const common = {
    storageRoot: options.storageRoot,
    hostRanker: Boolean(hostRanker && scorer),
  };
  const config =
    name === "default"
      ? defaultConfig(common)
      : name === "recommended"
        ? embedding
          ? recommendedConfig(common)
          : defaultConfig(common)
        : name === "advanced"
          ? advancedConfig({ ...common, offline: !embedding || !model })
          : qwen38Config({
              ...common,
              hostScorer: Boolean(scorer),
              offline: !embedding || !model,
            });
  return {
    requested,
    name,
    version,
    config,
    diagnostics,
    eagerProcessors: config.processors?.includes("profile")
      ? ["profile"]
      : config.processors?.includes("episodes")
        ? ["episodes"]
        : [],
  };
}

/** Bind host-supplied services without transferring their lifecycle to the plugin runtime. */
export function presetRegistry(services: {
  model?: Model;
  embedding?: EmbeddingModel;
  scorer?: PairScorer;
  store?: SQLiteSemanticStore;
  vectors?: VectorIndex;
}) {
  const registry = builtinRegistry();
  const host = <T,>(pluginId: string, port: string, value: T | undefined) => {
    if (value !== undefined)
      registry.register(
        { pluginId, port, hostOwned: true, validate: (x) => x },
        () => value,
      );
  };
  host("host.model", "model", services.model);
  host("host.embedding", "embedding", services.embedding);
  host("host.scorer", "scorer", services.scorer);
  host(
    "host.ranker",
    "ranker",
    services.scorer
      ? new CrossEncoderRanker(services.scorer, { maxCandidates: 160 })
      : undefined,
  );
  host("host.store", "storage", services.store);
  host("host.vectors", "vectors", services.vectors);
  return registry;
}

/** Resolve configured names once, before accepting requests. Supplied host instances remain host-owned. */
export async function assemble(
  config: PluginConfig,
  options: BestMemoryOptions = {},
  registry = builtinRegistry(),
) {
  const runtime = await new PluginRuntime(registry, config.bindings).start();
  try {
    const select = <T,>(
      name: string | undefined,
      port: string,
      provided?: T,
    ) => {
      if (name === undefined) return provided;
      if (provided != null) throw Error("Duplicate port " + port);
      return runtime.get<T>(name, port);
    };
    const processors = { ...options.processors };
    for (const key of config.processors ?? []) {
      if (Object.hasOwn(processors, key)) throw Error("Duplicate processor");
      Object.defineProperty(processors, key, {
        enumerable: true,
        value: runtime.get<SpaceProcessor>(key, "processor"),
      });
    }
    const recallPipeline = select<RecallPipeline>(
      config.recall,
      "recall",
      options.recallPipeline,
    );
    const pipelineDeps = recallPipeline?.options;
    const resolvedEmbedding =
      select<EmbeddingModel>(
        config.embedding,
        "embedding",
        options.embedding,
      ) ?? pipelineDeps?.embedding;
    const resolvedVectors =
      select<VectorIndex>(config.vectors, "vectors", options.vectors) ??
      pipelineDeps?.vectors;
    const app = new BestMemory(
      {
        ...options,
        processors,
        // Factories also resolve dependencies from host bindings.
        storageRoot: config.storage ? undefined : options.storageRoot,
        path: config.storage ? undefined : options.path,
        store: select<SQLiteSemanticStore>(
          config.storage,
          "storage",
          options.store,
        ),
        files: select<MemoryFileStore>(config.files, "files", options.files),
        model: select<Model>(config.model, "model", options.model),
        embedding: resolvedEmbedding,
        reranker: select<Ranker>(config.ranker, "ranker", options.reranker),
        composer: select<EvidenceComposer>(
          config.composer,
          "composer",
          options.composer,
        ),
        vectors: resolvedVectors,
        chunker: options.chunker ?? pipelineDeps?.chunker,
        dependencyPolicy: select<DependencyPolicy>(
          config.dependencyPolicy,
          "dependency_policy",
          options.dependencyPolicy,
        ),
        recallPipeline,
        providers: [
          ...(options.providers ?? []),
          ...(config.providers ?? []).map((p) =>
            runtime.get<SourceProvider>(p, "source"),
          ),
        ],
        retrievers: [
          ...(options.retrievers ?? []),
          ...(config.retrievers ?? []).map((p) =>
            runtime.get<Retriever>(p, "retriever"),
          ),
        ],
      },
      runtime.describe(),
    );
    try {
      await app.start();
      return {
        app,
        runtime,
        engine: app.engine,
        async close() {
          try {
            await app.close();
          } finally {
            await runtime.close();
          }
        },
        async [Symbol.asyncDispose]() {
          await this.close();
        },
      };
    } catch (error) {
      await app.close();
      throw error;
    }
  } catch (error) {
    await runtime.close();
    throw error;
  }
}
