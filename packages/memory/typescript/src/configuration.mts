import { mergeDeliveryPolicy } from "./delivery-policy.mjs";
import { presetDeliveryDefaults } from "./presets.mjs";
import type { PluginRuntime } from "./runtime.mjs";
import { mkdirSync } from "node:fs";
import { join } from "node:path";
import { DirectoryVolume, VolumeCapabilities } from "best-vfs";
import { MemoryEngine, type EngineConfig } from "./engine.mjs";
import { type ReadScope, type Ref, spaceKey, positive } from "./models.mjs";
import type {
  Authorize,
  EmbeddingModel,
  ProcessingSchedule,
} from "./ports.mjs";
import { EpisodeProcessor, FactProcessor } from "./formation.mjs";
import { VolumeMemoryFileStore } from "./vfs.mjs";
import { MemoryView, type ViewPlan, type ViewStrategy } from "./views.mjs";
import { validateLayerContracts } from "./layer-graph.mjs";
import type { Model, PairScorer } from "./ports.mjs";
import { CrossEncoderRanker } from "./plugins/retrieval-base.mjs";
export interface Preset {
  name: string;
  version: string;
  extends: string;
  overrides?: EngineConfig;
  targetModel?: string;
}
export interface BestMemoryOptions extends EngineConfig {
  scorer?: PairScorer;
  allowDegraded?: boolean;
  storageRoot?: string;
  sqlitePath?: string;
  preset?: string;
  presets?: Preset[];
  formation?: boolean;
  schedules?: ProcessingSchedule[];
  authorize?: Authorize;
  views?: Record<string, ViewPlan | ViewStrategy>;
  /** Optional named or default context injection rule providers (decoupled from VFS ViewPlan). */
  injections?: Record<
    string,
    | readonly InjectionRule[]
    | ((
        request: ContextRequest,
        scope: ReadScope,
      ) => readonly InjectionRule[] | Promise<readonly InjectionRule[]>)
  >;
  onScheduleError?: (error: unknown) => void;
}
export function resolvePreset(
  preset = "default",
  extensions: readonly Preset[] = [],
) {
  const builtins = ["default", "recommended", "advanced"];
  const catalog = new Map<string, Preset>(
    builtins.map((name) => [name, { name, version: "1.0.0", extends: "" }]),
  );
  catalog.set("qwen38-27b", {
    name: "qwen38-27b",
    version: "2.0.1",
    extends: "advanced@1.0.0",
    targetModel: "qwen38_27b_junlian_tp4",
  });
  for (const p of extensions) {
    if (
      !p.name ||
      p.name.includes("@") ||
      !p.version ||
      p.version.includes("@") ||
      !p.extends ||
      catalog.has(p.name)
    )
      throw Error("Invalid or duplicate preset");
    catalog.set(p.name, p);
  }
  const chain: Preset[] = [];
  let cursor = preset;
  do {
    const p = catalog.get(cursor.split("@")[0]);
    if (!p || ![p.name, p.name + "@" + p.version].includes(cursor))
      throw Error("Unknown preset or version");
    if (chain.includes(p)) throw Error("Cyclic preset");
    chain.unshift(p);
    cursor = p.extends;
  } while (cursor);
  return chain;
}
function resolve(options: BestMemoryOptions, assembled = false) {
  const chain = resolvePreset(options.preset, options.presets);
  const root = chain[0].name;
  const config: BestMemoryOptions = {
    ...Object.assign({}, ...chain.map((p) => p.overrides)),
    ...options,
  };
  let policy = mergeDeliveryPolicy(presetDeliveryDefaults);
  for (const preset of chain) policy = mergeDeliveryPolicy(preset.overrides?.deliveryPolicy, policy);
  config.deliveryPolicy = mergeDeliveryPolicy(options.deliveryPolicy, policy);
  config.layers = [...chain.flatMap(p => p.overrides?.layers ?? []), ...(options.layers ?? [])];
  if (root === "recommended" && !config.embedding)
    throw Error("Recommended requires an embedding model");
  if (root === "recommended" || root === "advanced") {
    config.chunkSize ??= 800;
    config.overlap ??= Math.min(160, Math.floor(config.chunkSize / 5));
  }
  if (root === "advanced") config.excerpt ??= true;
  if (!assembled && (config.formation || root === "advanced")) {
    config.processors = {
      episodes: new EpisodeProcessor(),
      ...(config.model ? { facts: new FactProcessor(config.model) } : {}),
      ...config.processors,
    };
    config.eagerProcessors ??= config.model ? ["facts"] : ["episodes"];
  }
  const seen = new Set<string>();
  for (const s of config.schedules ?? []) {
    const key = JSON.stringify([spaceKey(s.space), s.processor]);
    if (seen.has(key)) throw Error("Duplicate schedule");
    seen.add(key);
    positive(s.intervalMs);
    if (
      s.intervalMs > 2147483647 ||
      !config.authorize ||
      !Object.hasOwn(config.processors ?? {}, s.processor)
    )
      throw Error("Invalid processor schedule or missing authorization");
  }
  if (config.storageRoot) {
    if (config.path || config.store)
      throw Error("Conflicting storage locations");
    mkdirSync(config.storageRoot, { recursive: true, mode: 0o700 });
    config.path = config.sqlitePath?.trim()
      ? config.sqlitePath.trim()
      : join(config.storageRoot, "memory.node.sqlite3");
    if (!config.files) {
      const dir = join(config.storageRoot, "bodies");
      mkdirSync(dir, { recursive: true, mode: 0o700 });
      config.files = new VolumeMemoryFileStore(
        new DirectoryVolume(dir, {
          capabilities: new VolumeCapabilities({ create: true }),
        }),
      );
    }
  }
  return { config, chain };
}
export class BestMemory {
  #engine?: MemoryEngine;
  #delegate?: { engine: MemoryEngine; app: BestMemory; close(): Promise<void> };
  #starting?: Promise<this>;
  #presetDiagnostics: readonly string[] = [];
  get engine(): MemoryEngine {
    return (
      this.#delegate?.engine ??
      (this.#engine ??= new MemoryEngine(this.#resolved.config))
    );
  }
  readonly #resolved: ReturnType<typeof resolve>;
  readonly #timers: NodeJS.Timeout[] = [];
  readonly #active = new Set<Promise<void>>();
  #stopped = false;
  constructor(
    private readonly options: BestMemoryOptions = {},
    private readonly bindings?: ReturnType<PluginRuntime["describe"]>,
  ) {
    this.#resolved = resolve(options, bindings !== undefined);
  }
  static recommended(embedding: EmbeddingModel, storageRoot?: string) {
    return new BestMemory({ preset: "recommended", embedding, storageRoot });
  }
  static advanced(
    embedding?: EmbeddingModel,
    model?: Model,
    options: Omit<BestMemoryOptions, "preset" | "embedding" | "model"> & {
      scorer?: PairScorer;
    } = {},
  ) {
    const { scorer, ...rest } = options;
    return new BestMemory({
      preset: "advanced",
      embedding,
      model,
      ...(scorer && !rest.reranker
        ? { reranker: new CrossEncoderRanker(scorer) }
        : {}),
      ...rest,
    });
  }
  layerContracts(
    options: { externalLayers?: readonly string[]; strict?: boolean } = {},
  ) {
    return validateLayerContracts({
      processors: this.engine.config.processors ?? {},
      eagerProcessors: this.engine.config.eagerProcessors,
      externalLayers: options.externalLayers,
      strict: options.strict,
    });
  }
  describe(): {
    preset: string;
    version: string;
    extends: string[];
    targetModel: string | null;
    processors: string[];
    scheduledProcessors: string[];
    views: string[];
    injections: string[];
    bindings: ReturnType<PluginRuntime["describe"]>;
    diagnostics: string[];
  } {
    if (this.#delegate)
      return {
        ...this.#delegate.app.describe(),
        diagnostics: [...this.#presetDiagnostics],
      };
    const { config, chain } = this.#resolved;
    const targetModel =
      [...chain].reverse().find((p) => p.targetModel)?.targetModel ?? null;
    return {
      preset: chain.at(-1)!.name,
      version: chain.at(-1)!.version,
      extends: chain.slice(0, -1).map((p) => p.name + "@" + p.version),
      targetModel,
      processors: Object.keys(config.processors ?? {}),
      scheduledProcessors: config.schedules?.map((s) => s.processor) ?? [],
      views: Object.keys(config.views ?? {}),
      injections: Object.keys(config.injections ?? {}),
      bindings: structuredClone(this.bindings ?? []),
      diagnostics: [],
    };
  }
  async start() {
    if (this.#starting || this.#stopped)
      throw Error("Memory is already started or closed");
    this.#starting = this.#start();
    return this.#starting;
  }
  async #start() {
    const preset = this.#resolved.chain.at(-1)!;
    const standard = resolvePreset(preset.name + "@" + preset.version, this.options.presets);
    const manualPipeline = this.options.recallPipeline || this.options.retrievers ||
      this.options.fusion || this.options.reranker || this.options.composer ||
      this.options.formation || this.options.processors || this.options.preset === undefined ||
      this.options.embedding && preset.name === "default" ||
      this.options.model && !this.options.embedding && preset.name === "advanced";
    const builtIn = standard.every((entry) =>
      ["default", "recommended", "advanced", "qwen38-27b"].includes(entry.name));
    if (!this.bindings && builtIn && (!manualPipeline ||
        (preset.name === "qwen38-27b" && !this.options.recallPipeline))) {
      const { assemble, planBuiltinPreset, presetRegistry } =
        await import("./runtime.mjs");
      const {
        model,
        embedding,
        scorer,
        storageRoot,
        store,
        files,
        path,
        sqlitePath,
        vectors,
        ...rest
      } = this.options;
      const requested = this.options.preset ?? preset.name;
      const plan = planBuiltinPreset(
        requested,
        { model: !!model, embedding: !!embedding, scorer: !!scorer },
        {
          storageRoot,
          allowDegraded: this.options.allowDegraded ?? true,
        },
      );
      if (this.options.formation === false) plan.config.processors = [];
      if (rest.chunkSize !== undefined || rest.overlap !== undefined)
        for (const binding of plan.config.bindings) {
          if (binding.pluginId !== "sliding_text.chunk") continue;
          binding.options = {
            ...binding.options,
            ...(rest.chunkSize !== undefined && { max_chars: rest.chunkSize }),
            ...(rest.overlap !== undefined && { overlap: rest.overlap }),
          };
        }
      if (store)
        plan.config.bindings = plan.config.bindings.map((b) =>
          b.name === "store" ? { name: "store", pluginId: "host.store" } : b,
        );
      else if (path || sqlitePath)
        plan.config.bindings = plan.config.bindings.map((b) =>
          b.name === "store"
            ? {
                name: "store",
                pluginId: "sqlite.store",
                options: { path: path ?? sqlitePath },
              }
            : b,
        );
      if (vectors)
        plan.config.bindings = plan.config.bindings.map((b) =>
          b.name === "vectors"
            ? { name: "vectors", pluginId: "host.vectors" }
            : b,
        );
      if (files) {
        plan.config.files = undefined;
        plan.config.bindings = plan.config.bindings.filter(
          (b) => b.name !== "files",
        );
        for (const b of plan.config.bindings) {
          if (b.dependencies?.files === "files") delete b.dependencies.files;
        }
      }
      if (this.#engine) await this.#engine.close();
      this.#delegate = await assemble(
        plan.config,
        {
          ...rest,
          files,
          eagerProcessors: rest.eagerProcessors ?? (this.options.formation === false ? [] : plan.eagerProcessors),
        },
        presetRegistry({ model, embedding, scorer, store, vectors }),
      );
      this.#presetDiagnostics = plan.diagnostics;
      return this;
    }
    await this.engine.start();
    const { config } = this.#resolved;
    for (const schedule of config.schedules ?? []) {
      const { space, intervalMs, processor } = schedule;
      let busy = false;
      const tick = () => {
        if (busy || this.#stopped) return;
        busy = true;
        const run = (async () => {
          const access = await config.authorize!(space);
          if (this.#stopped) return;
          if (
            schedule.mode === "on_change" &&
            this.engine.store.offset(space, "processor:" + processor) ===
              this.engine.store.seq(space)
          )
            return;
          await this.engine.runProcessor(access, space, processor);
        })()
          .catch((e) => {
            config.onScheduleError?.(e);
          })
          .finally(() => {
            busy = false;
            this.#active.delete(run);
          });
        this.#active.add(run);
      };
      tick();
      this.#timers.push(setInterval(tick, intervalMs).unref());
    }
    return this;
  }
  async openView(
    name: string,
    access: ReadScope,
    request?: { task?: string; [k: string]: unknown },
    options?: { allowedRefs?: readonly Ref[] },
  ) {
    return this.engine.request(async () => {
      const views = this.#resolved.config.views;
      if (!views || !Object.hasOwn(views, name)) throw Error("Unknown view");
      const v = views[name];
      const plan =
        typeof v === "function"
          ? await v(request, access.narrow(access.readSpaces))
          : v;
      return new MemoryView(this.engine, access, plan, {
        ...options,
        task: request?.task,
      });
    });
  }
  async resolveContext(
    access: ReadScope,
    request: ContextRequest,
    budget: number,
    options: {
      rules?: readonly InjectionRule[];
      profile?: string;
      view?: string;
      allowedRefs?: readonly Ref[];
    } = {},
  ) {
    return this.engine.request(async () => {
      const scoped = access.narrow(access.readSpaces);
      let rules: readonly InjectionRule[];
      if (options.rules !== undefined) {
        rules = options.rules;
      } else {
        const key = options.profile ?? "default";
        const injections = this.#resolved.config.injections;
        if (!injections || !Object.hasOwn(injections, key)) {
          throw Error("Unknown injection rule set: " + key);
        }
        const provider = injections[key];
        rules =
          typeof provider === "function"
            ? await provider(request, scoped)
            : provider;
      }
      let visible: readonly Ref[] | undefined;
      if (options.view) {
        const view = await this.openView(
          options.view,
          scoped,
          { ...request },
          { allowedRefs: options.allowedRefs },
        );
        visible = await view.references("/");
      }
      return resolveContext(
        this.engine,
        scoped,
        request,
        rules,
        budget,
        options.allowedRefs,
        visible,
      );
    });
  }
  async close() {
    this.#stopped = true;
    this.#timers.forEach(clearInterval);
    await Promise.allSettled(this.#active);
    await this.#starting?.catch(() => {});
    if (this.#delegate) await this.#delegate.close();
    else await this.#engine?.close();
  }
  async [Symbol.asyncDispose]() {
    await this.close();
  }
}
import {
  resolveContext,
  type ContextRequest,
  type InjectionRule,
} from "./injection.mjs";
