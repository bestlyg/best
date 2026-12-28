/** Optional deployment adapter. Only a trusted host may select the file and environment. */
import { readFileSync } from "node:fs";
import { parse } from "smol-toml";
import { z } from "zod";
import {
  SpaceRef,
  type SourcePolicy,
  type SourceConnection,
} from "./models.mjs";
import {
  assemble,
  planBuiltinPreset,
  presetRegistry,
  type PluginConfig,
  type PluginRegistry,
} from "./runtime.mjs";
import type { BestMemoryOptions } from "./configuration.mjs";

type Input = Record<string, unknown>;
const id = z.string().min(1);
const obj = z.record(z.string(), z.json());
const refs = z.array(id);
const connection = z.strictObject({
  connection_id: id,
  provider_id: id,
  config: obj.optional(),
  policy: z
    .strictObject({
      persist_reference: z.boolean().optional(),
      persist_content: z.boolean().optional(),
      index_content: z.boolean().optional(),
      persist_derivations: z.boolean().optional(),
      recheck_access_on_use: z.boolean().optional(),
    })
    .optional(),
});
const binding = z.strictObject({
  name: id,
  plugin_id: id,
  options: obj.optional(),
  dependencies: z.record(id, z.union([id, refs])).optional(),
});
const config = z.strictObject({
  preset: id.optional(),
  connections: z.array(connection),
  bindings: z.array(binding),
  eager_processors: refs.optional(),
  providers: refs.optional(),
  processors: refs.optional(),
  retrievers: refs.optional(),
  storage: id.optional(),
  files: id.optional(),
  recall: id.optional(),
  ranker: id.optional(),
  composer: id.optional(),
  model: id.optional(),
  embedding: id.optional(),
  vectors: id.optional(),
  dependency_policy: id.optional(),
  schedules: z
    .array(
      z.strictObject({
        space: z.strictObject({ tenant_id: id, space_id: id }),
        processor: id,
        interval_seconds: z.number().positive(),
        trigger: z.enum(["interval", "on_change"]).default("interval"),
      }),
    )
    .optional(),
});
function object(v: unknown): v is Input {
  return !!v && typeof v === "object" && !Array.isArray(v);
}
function merge(a: Input, b: Input) {
  const out: Input = Object.assign(Object.create(null), a);
  for (const [k, v] of Object.entries(b)) {
    if (["constructor", "prototype", "__proto__"].includes(k))
      throw Error("Invalid configuration key");
    const left = out[k];
    out[k] = object(left) && object(v) ? merge(left, v) : v;
  }
  return out;
}
function overlay(base: Input, patch: Input) {
  const next = { ...patch };
  for (const [kind, key] of [
    ["bindings", "name"],
    ["connections", "connection_id"],
  ]) {
    const updates = patch[kind];
    if (!object(updates)) continue;
    const original = base[kind];
    if (!Array.isArray(original)) throw Error("Expected named rows");
    const byName = new Map<string, Input>();
    for (const row of original) {
      if (!object(row) || typeof row[key] !== "string" || byName.has(row[key]))
        throw Error("Invalid or duplicate named row");
      byName.set(row[key], row);
    }
    for (const [name, change] of Object.entries(updates)) {
      if (!object(change) || Object.hasOwn(change, key))
        throw Error("Invalid named entry");
      let prior = byName.get(name) ?? { [key]: name };
      if (
        kind === "bindings" &&
        change.plugin_id &&
        prior.plugin_id !== change.plugin_id
      )
        prior = { [key]: name };
      if (
        kind === "connections" &&
        change.provider_id &&
        prior.provider_id !== change.provider_id
      ) {
        prior = { ...prior };
        delete prior.config;
      }
      byName.set(name, merge(prior, change));
    }
    next[kind] = [...byName.values()];
  }
  return merge(base, next);
}
export interface ConfigSources {
  configFile?: string;
  environ?: Readonly<Record<string, string | undefined>>;
  config?: Input;
}
export function resolveConfig({
  configFile,
  environ = process.env,
  config: explicit = {},
}: ConfigSources = {}) {
  const path = configFile ?? environ.BEST_MEMORY_CONFIG_FILE;
  const raw = environ.BEST_MEMORY_CONFIG;
  let env: unknown = {};
  try {
    if (raw !== undefined) env = JSON.parse(raw);
  } catch {
    throw Error("Invalid BEST_MEMORY_CONFIG");
  }
  if (!object(env)) throw Error("Invalid BEST_MEMORY_CONFIG");
  const base: Input = {
    connections: [{ connection_id: "inline", provider_id: "inline" }],
    bindings: [],
  };
  let file: Input = {};
  if (path !== undefined) {
    const text = readFileSync(path, "utf8");
    try {
      file = parse(text);
    } catch {
      throw Error("Invalid memory TOML");
    }
  }
  const data = config.parse([file, env, explicit].reduce(overlay, base));
  const connections: SourceConnection[] = data.connections.map((c) => {
    const p = c.policy ?? {};
    const policy: SourcePolicy = {
      persistReference: p.persist_reference ?? true,
      persistContent: p.persist_content ?? true,
      indexContent: p.index_content ?? true,
      persistDerivations: p.persist_derivations ?? true,
      recheckAccessOnUse: p.recheck_access_on_use ?? false,
    };
    return {
      connectionId: c.connection_id,
      providerId: c.provider_id,
      config: c.config,
      policy,
    };
  });
  const options: BestMemoryOptions = {
    preset: data.preset,
    connections,
    eagerProcessors: data.eager_processors,
    schedules: data.schedules?.map((s) => ({
      space: new SpaceRef(s.space.tenant_id, s.space.space_id),
      processor: s.processor,
      intervalMs: s.interval_seconds * 1000,
      mode: s.trigger === "interval" ? "always" : "on_change",
    })),
  };
  const plugins: PluginConfig = {
    bindings: data.bindings.map((b) => ({
      name: b.name,
      pluginId: b.plugin_id,
      options: b.options,
      dependencies: b.dependencies,
    })),
    storage: data.storage,
    files: data.files,
    recall: data.recall,
    ranker: data.ranker,
    composer: data.composer,
    model: data.model,
    embedding: data.embedding,
    vectors: data.vectors,
    dependencyPolicy: data.dependency_policy,
    providers: data.providers,
    processors: data.processors,
    retrievers: data.retrievers,
  };
  return { options, plugins };
}
export function openMemory(
  sources: ConfigSources,
  hosts: BestMemoryOptions = {},
  registry?: PluginRegistry,
) {
  const { options, plugins } = resolveConfig(sources);
  const opts = { ...options, ...hosts };
  const plan = planBuiltinPreset(opts.preset ?? "default", {
    model: Boolean(hosts.model),
    embedding: Boolean(hosts.embedding),
    scorer: Boolean(hosts.scorer),
  }, { allowDegraded: opts.allowDegraded ?? true });
  const bindings = new Map(plan.config.bindings.map((binding) => [binding.name, binding]));
  if (hosts.store) bindings.set("store", { name: "store", pluginId: "host.store" });
  else if (hosts.path) bindings.set("store", { name: "store", pluginId: "sqlite.store", options: { path: hosts.path } });
  if (hosts.vectors && bindings.has("vectors")) bindings.set("vectors", { name: "vectors", pluginId: "host.vectors" });
  for (const binding of plugins.bindings) bindings.set(binding.name, binding);
  if (plugins.storage && plugins.storage !== "store") {
    bindings.delete("store");
    for (const binding of bindings.values()) {
      for (const [key, dependency] of Object.entries(binding.dependencies ?? {})) {
        if (dependency === "store") binding.dependencies![key] = plugins.storage;
      }
    }
  }
  const effective = {
    ...plan.config,
    ...Object.fromEntries(Object.entries(plugins).filter(([, value]) => value !== undefined)),
    bindings: [...bindings.values()],
  };
  return assemble(effective, {
    ...opts,
    store: undefined,
    eagerProcessors: opts.eagerProcessors ?? plan.eagerProcessors,
  }, registry ?? presetRegistry(hosts));
}
