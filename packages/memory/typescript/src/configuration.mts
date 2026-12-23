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
export interface Preset {
  name: string;
  version: string;
  extends: string;
  overrides?: EngineConfig;
}
export interface BestMemoryOptions extends EngineConfig {
  storageRoot?: string;
  preset?: string;
  presets?: Preset[];
  formation?: boolean;
  schedules?: ProcessingSchedule[];
  authorize?: Authorize;
  views?: Record<string, ViewPlan | ViewStrategy>;
  onScheduleError?: (error: unknown) => void;
}
function resolve(options: BestMemoryOptions) {
  const builtins = ["default", "recommended", "advanced"];
  const catalog = new Map<string, Preset>(
    builtins.map((name) => [name, { name, version: "1.0.0", extends: "" }]),
  );
  for (const p of options.presets ?? []) {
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
  let cursor = options.preset ?? "default";
  do {
    const p = catalog.get(cursor.split("@")[0]);
    if (!p || ![p.name, p.name + "@" + p.version].includes(cursor))
      throw Error("Unknown preset or version");
    if (chain.includes(p)) throw Error("Cyclic preset");
    chain.unshift(p);
    cursor = p.extends;
  } while (cursor);
  const root = chain[0].name;
  const config: BestMemoryOptions = {
    ...Object.assign({}, ...chain.map((p) => p.overrides)),
    ...options,
  };
  if (root === "recommended" && !config.embedding)
    throw Error("Recommended requires an embedding model");
  if (root === "recommended" || root === "advanced") {
    config.chunkSize ??= 800;
    config.overlap ??= Math.min(160, Math.floor(config.chunkSize / 5));
  }
  if (root === "advanced") config.excerpt ??= true;
  if (config.formation || root === "advanced") {
    config.processors = {
      episodes: new EpisodeProcessor(),
      ...(config.model ? { facts: new FactProcessor(config.model) } : {}),
      ...config.processors,
    };
    config.eagerProcessors ??= ["episodes"];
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
    config.path = join(config.storageRoot, "memory.node.sqlite3");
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
export function createMemory(
  options: EngineConfig & { formation?: boolean } = {},
) {
  return new MemoryEngine(
    options.formation
      ? {
          ...options,
          processors: {
            episode: new EpisodeProcessor(),
            ...options.processors,
          },
          eagerProcessors: options.eagerProcessors ?? ["episode"],
        }
      : options,
  );
}
export class BestMemory {
  readonly engine: MemoryEngine;
  readonly #resolved: ReturnType<typeof resolve>;
  readonly #timers: NodeJS.Timeout[] = [];
  readonly #active = new Set<Promise<void>>();
  #stopped = false;
  constructor(options: BestMemoryOptions = {}) {
    this.#resolved = resolve(options);
    this.engine = new MemoryEngine(this.#resolved.config);
  }
  static recommended(embedding: EmbeddingModel, storageRoot?: string) {
    return new BestMemory({ preset: "recommended", embedding, storageRoot });
  }
  describe() {
    const { config, chain } = this.#resolved;
    return {
      preset: chain.at(-1)!.name,
      version: chain.at(-1)!.version,
      extends: chain.slice(0, -1).map((p) => p.name + "@" + p.version),
      processors: Object.keys(config.processors ?? {}),
      scheduledProcessors: config.schedules?.map((s) => s.processor) ?? [],
      views: Object.keys(config.views ?? {}),
    };
  }
  async start() {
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
  async close() {
    this.#stopped = true;
    this.#timers.forEach(clearInterval);
    await Promise.allSettled(this.#active);
    await this.engine.close();
  }
  async [Symbol.asyncDispose]() {
    await this.close();
  }
}
