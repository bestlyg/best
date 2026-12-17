import { lifecycleOptions, type SandboxLifecycle } from "./lifecycle.mjs";
import { tomlLimits, type ResourceLimits } from "./limits.mjs";
import { readFile } from "node:fs/promises";
import { isAbsolute } from "node:path";
import { parse } from "smol-toml";
import { runtimeNames, type RuntimeKind } from "./runtimes.mjs";
import { environment } from "./environment.mjs";
import { localPlatform } from "./options.mjs";
import { Sandbox, type SandboxOptions } from "./core.mjs";
import { DirectoryVolume } from "./directory.mjs";
import { VolumeCapabilities } from "./volumes.mjs";
import { mergeMounts, validatePaths } from "./vfs.mjs";
import { SandboxPermissions } from "./policy.mjs";
import type { SandboxBackend, SandboxServices } from "./contracts.mjs";
import {
  MacOSSandboxBackend,
  LinuxSandboxBackend,
  DockerSandboxBackend,
  ProjFSBackend,
  WinFspBackend,
  WSLBackend,
  E2BSandboxBackend,
  CubeSandboxBackend,
  AgentEnvBackend,
  MicroVMBackend,
} from "./backends.mjs";
type TomlTable = Record<string, any>;
function table(v: any): v is TomlTable {
  return v !== null && typeof v === "object" && !Array.isArray(v);
}
function keys(v: TomlTable, allowed: string[]) {
  if (!table(v) || Object.keys(v).some((k) => !allowed.includes(k)))
    throw Error("Invalid configuration keys");
}
function merge(base: TomlTable, layer: TomlTable) {
  const data: TomlTable = Object.assign(Object.create(null), base);
  for (const [k, v] of Object.entries(layer)) {
    data[k] = table(data[k]) && table(v) ? merge(data[k], v) : v;
  }
  return data;
}
function policy(v: TomlTable) {
  keys(v, ["network", "filesystem"]);
  const f = v.filesystem ?? {},
    n = v.network ?? {};
  keys(f, ["deny_read", "deny_write"]);
  keys(n, ["mode", "allowed_domains"]);
  return new SandboxPermissions({
    denyRead: f.deny_read,
    denyWrite: f.deny_write,
    network: n.mode,
    allowedDomains: n.allowed_domains,
  });
}
function directories(items: TomlTable = {}) {
  if (!table(items)) throw TypeError("Expected a mounts table");
  return Object.fromEntries(
    Object.entries(items).map(([name, spec]) => {
      keys(spec, ["type", "path", "mode", "writable"]);
      if (
        spec.type !== "directory" ||
        typeof spec.path !== "string" ||
        !isAbsolute(spec.path) ||
        (spec.writable !== undefined && typeof spec.writable !== "boolean")
      )
        throw Error(
          "Expected directory mount with absolute path and boolean writable",
        );
      return [
        "/" + name,
        new DirectoryVolume(spec.path, {
          mode: spec.mode,
          capabilities: spec.writable
            ? VolumeCapabilities.readWrite()
            : VolumeCapabilities.readOnly(),
        }),
      ];
    }),
  );
}
/** Load trusted TOML layers and intersect the selected permission profile with administrator limits. */
export class SandboxConfig {
  private profiles = new Map<string | undefined, SandboxPermissions>();
  private readonly mounts: Record<string, DirectoryVolume>;
  private config: TomlTable;
  private readonly runtimes: readonly RuntimeKind[];
  private readonly env: Readonly<Record<string, string>>;
  private name?: string;
  private lifecycle?: SandboxLifecycle;
  private limits?: ResourceLimits;
  private workspace: Pick<
    SandboxOptions,
    "workspaceCommit" | "workspaceMode" | "workspacePath" | "tempPath"
  >;
  constructor(data: TomlTable, requirements?: TomlTable) {
    keys(data, [
      "mounts",
      "backend",
      "permissions",
      "default_permissions",
      "env",
      "runtimes",
      "limits",
      "lifecycle",
      "workspace_path",
      "temp_path",
      "workspace_mode",
      "workspace_commit",
    ]);
    this.runtimes = runtimeNames(data.runtimes);
    this.env = environment(data.env);
    if (data.limits !== undefined) this.limits = tomlLimits(data.limits);
    if (data.lifecycle !== undefined)
      this.lifecycle = lifecycleOptions(data.lifecycle, true);
    validatePaths(data.workspace_path, data.temp_path);
    this.workspace = {
      workspacePath: data.workspace_path,
      tempPath: data.temp_path,
      workspaceMode: data.workspace_mode,
      workspaceCommit: data.workspace_commit,
    };
    this.mounts = directories(data.mounts);
    this.config = data.backend ?? {};
    this.name = data.default_permissions;
    const profiles = data.permissions ?? {};
    function build(k: string, seen: string[]): TomlTable {
      if (!Object.hasOwn(profiles, k) || seen.includes(k))
        throw Error("Missing or cyclic profile");
      const { extends: parent, ...settings } = profiles[k];
      return parent !== undefined
        ? merge(build(parent, [...seen, k]), settings)
        : settings;
    }
    const cap = requirements ? policy(requirements) : undefined;
    for (const k of Object.keys(profiles))
      this.profiles.set(k, policy(build(k, [])).intersect(cap));
    this.profiles.set(undefined, new SandboxPermissions().intersect(cap));
    this.permissions();
  }
  permissions(profile = this.name) {
    if (!this.profiles.has(profile)) throw Error("Unknown permission profile");
    return this.profiles.get(profile)!;
  }
  static async fromFiles(
    paths: string[],
    options: { requirements?: string } = {},
  ) {
    let data = {};
    if (!paths.length) throw Error("Expected configuration files");
    for (const [i, path] of paths.entries()) {
      const layer = parse(await readFile(path, "utf8"));
      if (Object.hasOwn(layer, "env"))
        environment(layer.env as Record<string, string>);
      if (
        i &&
        [
          "limits",
          "lifecycle",
          "workspace_path",
          "temp_path",
          "workspace_mode",
          "workspace_commit",
        ].some((k) => Object.hasOwn(layer, k))
      )
        throw Error(
          "Only the first layer sets workspace options, lifecycle and limits",
        );
      if (i && Object.hasOwn(layer, "runtimes"))
        throw Error("Only first layer may specify runtimes");
      if (i && Object.hasOwn(layer, "mounts"))
        throw Error("Only first layer may specify mounts");
      if (i && Object.hasOwn(layer, "backend"))
        throw Error("Only first layer may specify a backend");
      data = merge(data, layer);
    }
    return new SandboxConfig(
      data,
      options.requirements
        ? parse(await readFile(options.requirements, "utf8"))
        : undefined,
    );
  }
  static fromFile(path: string, options: { requirements?: string } = {}) {
    return this.fromFiles([path], options);
  }
  async backend(): Promise<SandboxBackend> {
    const config = this.config;
    const allowed: Record<string, string[]> = {
      macos: ["volume_mode", "python", "runtime_paths"],
      linux: ["volume_mode"],
      docker: ["image", "lifecycle"],
      wsl: ["distribution", "volume_mode"],
      projfs: ["volume_mode", "python"],
      winfsp: ["volume_mode", "python"],
      cube: [
        "template",
        "api_key_file",
        "volume_mode",
        "max_instances",
        "idle_seconds",
        "endpoint",
        "sandbox_url",
      ],
      e2b: [
        "template",
        "api_key_file",
        "volume_mode",
        "max_instances",
        "idle_seconds",
      ],
      microvm: ["host", "port", "ssh", "identity_file", "volume_mode"],
      agentenv: ["template", "cli"],
    };
    keys(config, ["type", ...Object.keys(allowed)]);
    const kind = config.type ?? "local";
    const key = kind === "local" ? localPlatform() : kind;
    if (!Object.hasOwn(allowed, key)) throw Error("Unknown backend");
    // Check every table without reading credentials or instantiating inactive backends.
    for (const [name, fields] of Object.entries(allowed))
      if (Object.hasOwn(config, name)) keys(config[name], fields);
    const v = config[key] ?? {};
    const local = { volumeMode: v.volume_mode, python: v.python };
    switch (key) {
      case "wsl":
        return new WSLBackend({
          distribution: v.distribution,
          volumeMode: v.volume_mode,
        });
      case "projfs":
        return new ProjFSBackend(local);
      case "winfsp":
        return new WinFspBackend(local);
      case "macos":
        return new MacOSSandboxBackend({
          ...local,
          runtimePaths: v.runtime_paths,
        });
      case "linux":
        return new LinuxSandboxBackend({ volumeMode: v.volume_mode });
      case "docker":
        return new DockerSandboxBackend(v.image, { lifecycle: v.lifecycle });
      case "microvm":
        return new MicroVMBackend(v.host, {
          volumeMode: v.volume_mode,
          port: v.port,
          identityFile: v.identity_file,
          ssh: v.ssh,
        });
      case "agentenv":
        return new AgentEnvBackend(v.template, v.cli);
      case "cube":
      case "e2b": {
        if (!isAbsolute(v.api_key_file))
          throw Error("Expected absolute credential path");
        const options = {
          apiKey: (await readFile(v.api_key_file, "utf8")).trim(),
          template: v.template,
          maxInstances: v.max_instances,
          idleSeconds: v.idle_seconds,
        };
        return key === "cube"
          ? new CubeSandboxBackend({
              ...options,
              endpoint: v.endpoint,
              sandboxUrl: v.sandbox_url,
              volumeMode: v.volume_mode ?? "fuse",
            })
          : new E2BSandboxBackend({ ...options, volumeMode: v.volume_mode });
      }
      default:
        throw Error("Unknown backend");
    }
  }
  async create<T extends SandboxServices = {}>(
    options: Omit<SandboxOptions<T>, "backend" | "permissions"> & {
      profile?: string;
    } = {},
  ) {
    const { profile, ...opts } = options;
    if (this.lifecycle && opts.lifecycle !== undefined)
      throw Error("Lifecycle already configured");
    if (this.limits && opts.limits) throw Error("Limits already configured");
    return Sandbox.create<T>({
      ...this.workspace,
      ...opts,
      workspacePath:
        opts.workspacePath === undefined
          ? this.workspace.workspacePath
          : opts.workspacePath,
      tempPath:
        opts.tempPath === undefined ? this.workspace.tempPath : opts.tempPath,
      mounts: mergeMounts(this.mounts, opts.mounts),
      lifecycle: this.lifecycle ?? opts.lifecycle,
      limits: this.limits ?? opts.limits,
      runtimes: opts.runtimes === undefined ? this.runtimes : opts.runtimes,
      env: environment(this.env, opts.env),
      backend: await this.backend(),
      permissions: this.permissions(profile),
    });
  }
}
