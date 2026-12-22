import { lifecycleOptions, type SandboxLifecycle } from "./lifecycle.mjs";
import { runtimeNames, type RuntimeKind } from "./runtimes.mjs";
import {
  type SandboxPlugin,
  type SandboxEvent,
  dispatch,
  preparePlugins,
} from "./plugins.mjs";
import { type ResourceLimits, resourceLimits } from "./limits.mjs";
import { checkOptions } from "./options.mjs";
import { environment } from "./environment.mjs";
import { resolveIdentity } from "./identity.mjs";
import { fileSystemConfig } from "best-vfs/extension";
import type { VirtualFileSystem } from "best-vfs";
import { mergeMounts } from "./vfs.mjs";
import {
  type SandboxIdentity,
  Command,
  type SandboxServices,
  SandboxBackend,
  createSandboxId,
  validateSandboxId,
} from "./contracts.mjs";
import { type VolumeMounts } from "best-vfs";
import { localBackend } from "./backends.mjs";
import { type SandboxPolicy, SandboxPermissions } from "./policy.mjs";

import { SandboxSession, cleanupWarning } from "./session.mjs";
export { SandboxSession, type RuntimeExecutor } from "./session.mjs";
const sharedOptions = [
  "env",
  "mounts",
  "vfs",
  "commands",
  "services",
  "permissions",
] as const;
type SharedSandboxOptions<T extends SandboxServices> = {
  /** Explicit, script-readable variables. Never pass host credentials. */
  env?: Readonly<Record<string, string>>;
  /** Creation mounts are shared. Spawn mounts belong to the session. */
  mounts?: VolumeMounts;
  vfs?: VirtualFileSystem;
  commands?: Command[];
  // Preserve inferred service names and input types while contextually typing scope.
  services?: T & SandboxServices;
  permissions?: SandboxPolicy;
};
/** Trusted identity, shared mounts and instrumentation for one isolation key. */
export type SandboxOptions<T extends SandboxServices = SandboxServices> =
  SharedSandboxOptions<T> & {
    /** Ordered SDK entry points. Defaults to Bash and TypeScript. */
    runtimes?: readonly RuntimeKind[];
    limits?: ResourceLimits;
    lifecycle?: SandboxLifecycle;
    workspaceMode?: "sync" | "incremental";
    workspaceCommit?: "success" | "completed" | "manual";
    backend?: SandboxBackend;
    identity?: SandboxIdentity | string;
    plugins?: readonly SandboxPlugin[];
  };
/** Additional capabilities and restrictions scoped to a single execution session. */
export type SandboxSpawnOptions<T extends SandboxServices = SandboxServices> =
  SharedSandboxOptions<T> & {
    /** Group related runs. Each spawn opens a fresh handle with only explicit mounts. */
    sessionId?: string;
    executionId?: string;
    deferCompute?: boolean;
  };
function commands(items: Command[]) {
  const map = new Map<string, Command>();
  for (const cmd of items) {
    if (!(cmd instanceof Command))
      throw TypeError("Expected a Command instance");
    if (map.has(cmd.name)) throw Error("Duplicate command");
    map.set(cmd.name, cmd);
  }
  return map;
}
/** Own the backend and shared capabilities for one identity. Closing also closes all active sessions. */
export class Sandbox<T extends SandboxServices = SandboxServices> {
  readonly identity: Required<SandboxIdentity>;
  readonly env: Readonly<Record<string, string>>;
  readonly backend: SandboxBackend;
  readonly runtimes: readonly RuntimeKind[];
  private readonly lifecycle: Required<SandboxLifecycle>;
  private timer?: NodeJS.Timeout;
  private closing?: Promise<void>;
  private active = new Map<string, SandboxSession<any>>();
  private readonly plugins: readonly SandboxPlugin[];
  private readonly permissions: SandboxPermissions;
  private readonly limits: ResourceLimits;
  private readonly mounts: VolumeMounts;
  private readonly sharedCommands: readonly Command[];
  private readonly services: SandboxServices;
  private readonly workspaceMode?: SandboxOptions["workspaceMode"];
  private readonly workspaceCommit?: SandboxOptions["workspaceCommit"];
  private constructor(options: SandboxOptions<T>) {
    checkOptions(options, [
      ...sharedOptions,
      "runtimes",
      "backend",
      "identity",
      "plugins",
      "limits",
      "lifecycle",
      "workspaceMode",
      "workspaceCommit",
    ]);
    this.lifecycle = lifecycleOptions(options.lifecycle);
    this.plugins = preparePlugins(options.plugins);
    this.identity = resolveIdentity(
      options.identity === undefined ? createSandboxId() : options.identity,
    );
    this.runtimes = runtimeNames(options.runtimes);
    this.env = environment(options.env);
    this.backend = options.backend ?? localBackend();
    if (
      typeof this.backend.open !== "function" ||
      (this.backend.open === SandboxBackend.prototype.open &&
        typeof this.backend.run !== "function")
    )
      throw TypeError("Backend must implement run or open");
    if (
      (options.workspaceMode !== undefined &&
        !["sync", "incremental"].includes(options.workspaceMode)) ||
      (options.workspaceCommit !== undefined &&
        !["success", "completed", "manual"].includes(options.workspaceCommit))
    )
      throw Error("Invalid workspace options");
    if (
      options.workspaceMode === "incremental" &&
      this.backend.supportsIncremental !== true
    )
      throw Error("Backend cannot stream workspace blocks");
    const mounts = mergeMounts(
      options.vfs && fileSystemConfig(options.vfs).mounts,
      options.mounts,
    );
    const permissions = new SandboxPermissions(options.permissions);
    this.permissions = restrict(options.vfs, permissions);
    this.limits = resourceLimits(options.limits);
    this.mounts = Object.freeze(mounts);
    this.sharedCommands = [...commands(options.commands ?? []).values()];
    this.services = { ...options.services };
    this.workspaceMode = options.workspaceMode;
    this.workspaceCommit = options.workspaceCommit;
  }
  /** Configure shared defaults without starting a worker or allocating a virtual machine. */
  static create<T extends SandboxServices = {}>(
    options: SandboxOptions<T> = {},
  ) {
    return new Sandbox<T>(options);
  }
  /** Open a private session with additional mounts and restrictions. Compute starts on the first command by default. */
  async spawn<U extends SandboxServices = {}>(
    opts: SandboxSpawnOptions<U> = {},
  ) {
    if (this.closing) throw Error("Sandbox closed");
    checkOptions(opts, [
      ...sharedOptions,
      "sessionId",
      "executionId",
      "deferCompute",
    ]);
    const { sessionId = createSandboxId(), executionId = createSandboxId() } =
      opts;
    const sandboxId = createSandboxId();
    const permissions = this.permissions.intersect(opts.permissions);
    const scope = Object.freeze({
      identity: this.identity,
      env: environment(this.env, opts.env),
      limits: this.limits,
      sessionId: validateSandboxId(sessionId),
      executionId: validateSandboxId(executionId),
      sandboxId,
      permissions: restrict(opts.vfs, permissions),
    });
    const emit = (event: SandboxEvent) => {
      if (event.op === "session.close") {
        this.active.delete(sandboxId);
        if (!this.active.size) {
          clearTimeout(this.timer);
          this.timer = undefined;
        }
      }
      dispatch(this.plugins, event);
    };
    const session = new SandboxSession<T & U>(
      scope,
      this.backend,
      mergeMounts(
        this.mounts,
        opts.vfs && fileSystemConfig(opts.vfs).mounts,
        opts.mounts,
      ),
      commands([...this.sharedCommands, ...(opts.commands ?? [])]),
      { ...this.services, ...opts.services } as T & U,
      emit,
      this.runtimes,
      this.workspaceMode,
      this.workspaceCommit,
      this.plugins,
    );
    session.lifecycle = this.lifecycle;
    this.active.set(sandboxId, session);
    this.schedule();
    emit({ op: "session.open", sandboxId, backend: this.backend.name });
    try {
      if (opts.deferCompute === false) await session.start();
      return session;
    } catch (e) {
      await session.close();
      throw e;
    }
  }
  /** Return metadata for the currently open sessions. */
  list() {
    return [...this.active.values()].map((s) => s.inspect());
  }
  /** Inspect one active session by its sandbox ID. */
  get(sandboxId: string) {
    return this.active.get(sandboxId)?.inspect();
  }
  private schedule(delay = this.lifecycle.cleanupIntervalSeconds) {
    if (this.timer || this.closing || !this.active.size) return;
    const { sessionIdleSeconds: idle, sessionMaxSeconds: max } = this.lifecycle;
    if (!idle && !max) return;
    const tick = Math.min(delay, idle || Infinity, max || Infinity);
    this.timer = setTimeout(
      () => {
        this.timer = undefined;
        let next = this.lifecycle.cleanupIntervalSeconds;
        const now = performance.now();
        for (const session of this.active.values()) {
          const remaining = session.remaining(now);
          if (remaining <= 0)
            void session.invalidate("instance_expired").catch(cleanupWarning);
          else next = Math.min(next, remaining);
        }
        this.schedule(next);
      },
      Math.ceil(tick * 1000),
    ).unref();
  }
  /** Stop accepting sessions, close every session, then release backend resources. */
  close() {
    if (!this.closing) {
      clearTimeout(this.timer);
      this.closing = this.shutdown();
    }
    return this.closing;
  }
  private async shutdown() {
    const results = await Promise.allSettled(
      [...this.active.values()].map((s) => s.close()),
    );
    await this.backend.close();
    for (const result of results)
      if (result.status === "rejected") throw result.reason;
  }
  [Symbol.asyncDispose]() {
    return this.close();
  }
}

function restrict(
  fs: VirtualFileSystem | undefined,
  policy: SandboxPermissions,
) {
  if (!fs) return policy;
  const { denyRead, denyWrite } = fileSystemConfig(fs).permissions;
  return policy.intersect({ denyRead, denyWrite, network: "allow" });
}
