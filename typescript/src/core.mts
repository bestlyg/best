import { lifecycleOptions, type SandboxLifecycle } from "./lifecycle.mjs";
import { runtimeNames, type RuntimeKind } from "./runtimes.mjs";
import {
  type SandboxPlugin,
  type SandboxEvent,
  type ExecutionEndEvent,
  dispatch,
  preparePlugins,
} from "./plugins.mjs";
import {
  limitDefaults,
  type ResourceLimits,
  resourceLimits,
} from "./limits.mjs";
import { Budget } from "./budget.mjs";
import { DirectoryCache } from "./metadata.mjs";
import { Transfer } from "./workspace.mjs";
import { checkOptions } from "./options.mjs";
import { environment } from "./environment.mjs";
import { resolveIdentity } from "./identity.mjs";
import {
  VirtualFileSystem,
  mergeMounts,
  validatePaths,
  defaultWorkspacePath,
  defaultTempPath,
  parts,
  type Snapshot,
} from "./vfs.mjs";
import {
  type RunnerFrame,
  type SandboxIdentity,
  type BackendExecution,
  type SessionScope,
  Command,
  type SandboxServices,
  type SandboxBackend,
  type SandboxResult,
  createSandboxId,
  validateSandboxId,
} from "./contracts.mjs";
import {
  VOLUME_MAX_BYTES,
  HttpVolume,
  MemoryVolume,
  VolumeFileNotFoundError,
  type VolumeMounts,
  type VolumeEntry,
  Volume,
  VolumeCapabilities,
} from "./volumes.mjs";
import { reader, storagePaths } from "./views.mjs";
import { DirectoryVolume } from "./directory.mjs";
import { sep } from "node:path";
import {
  DockerSandboxBackend,
  LinuxSandboxBackend,
  localBackend,
} from "./backends.mjs";
import { type SandboxPolicy, SandboxPermissions } from "./policy.mjs";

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
  /** Bind shared inputs at creation and a private workspace at spawn. */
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
    workspacePath?: string;
    tempPath?: string;
    workspaceMode?: "sync" | "incremental";
    workspaceCommit?: "success" | "completed" | "manual";
    backend?: SandboxBackend;
    identity?: SandboxIdentity | string;
    plugins?: readonly SandboxPlugin[];
  };
/** Additional capabilities and restrictions scoped to a single execution session. */
export type SandboxSpawnOptions<T extends SandboxServices = SandboxServices> =
  SharedSandboxOptions<T> & {
    /** Group related runs. Each spawn still opens a fresh handle and default workspace. */
    sessionId?: string;
    executionId?: string;
    deferCompute?: boolean;
  };
/** A session-bound callback. The application controls its tool name, schema and output. */
export type RuntimeExecutor = (
  code: string,
  context?: { callId?: string; signal?: AbortSignal },
) => Promise<SandboxResult>;

type SandboxRunOptions = {
  argv?: readonly string[];
  cwd?: string;
  stdin?: string;
  /** Override session variables only for this call and its command callbacks. */
  env?: Readonly<Record<string, string>>;
  timeout?: number;
  maxOutputBytes?: number;
  callId?: string;
  signal?: AbortSignal;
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
  readonly workspacePath: string;
  readonly tempPath: string;
  private readonly lifecycle: Required<SandboxLifecycle>;
  private timer?: NodeJS.Timeout;
  private closing?: Promise<void>;
  private active = new Map<string, SandboxSession<any>>();
  private readonly plugins: readonly SandboxPlugin[];
  private constructor(private options: SandboxOptions<T>) {
    checkOptions(options, [
      ...sharedOptions,
      "runtimes",
      "backend",
      "identity",
      "plugins",
      "limits",
      "lifecycle",
      "workspacePath",
      "tempPath",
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
      (options.workspaceMode !== undefined &&
        !["sync", "incremental"].includes(options.workspaceMode)) ||
      (options.workspaceCommit !== undefined &&
        !["success", "completed", "manual"].includes(options.workspaceCommit))
    )
      throw Error("Invalid workspace options");
    if (
      options.workspaceMode === "incremental" &&
      this.backend.name === "agentenv"
    )
      throw Error("AgentEnv cannot stream workspace blocks");
    const { workspacePath = defaultWorkspacePath, tempPath = defaultTempPath } =
      options;
    validatePaths(workspacePath, tempPath);
    this.workspacePath = workspacePath;
    this.tempPath = tempPath;
    const mounts = mergeMounts(options.vfs?.bindings(), options.mounts);
    if (Object.hasOwn(mounts, tempPath))
      throw Error("Cannot mount the temporary path");
    if (Object.hasOwn(mounts, workspacePath))
      throw Error("Workspace must belong to a session");
    this.options = {
      ...options,
      limits: resourceLimits(options.limits),
      mounts: Object.freeze(mounts),
      permissions:
        options.vfs?.restrict(new SandboxPermissions(options.permissions)) ??
        options.permissions,
    };
    commands(options.commands ?? []);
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
    const permissions = new SandboxPermissions(
      this.options.permissions,
    ).intersect(opts.permissions);
    const scope = Object.freeze({
      identity: this.identity,
      env: environment(this.env, opts.env),
      limits: this.options.limits!,
      workspacePath: this.workspacePath,
      tempPath: this.tempPath,
      sessionId: validateSandboxId(sessionId),
      executionId: validateSandboxId(executionId),
      sandboxId,
      permissions: opts.vfs?.restrict(permissions) ?? permissions,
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
      mergeMounts(this.options.mounts, opts.vfs?.bindings(), opts.mounts),
      commands([...(this.options.commands ?? []), ...(opts.commands ?? [])]),
      { ...this.options.services, ...opts.services } as T & U,
      emit,
      this.runtimes,
      this.options.workspaceMode,
      this.options.workspaceCommit,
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
          if (remaining <= 0) void session.close().catch(cleanupWarning);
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
    await this.backend.close?.();
    for (const result of results)
      if (result.status === "rejected") throw result.reason;
  }
  [Symbol.asyncDispose]() {
    return this.close();
  }
}

function cleanupWarning() {
  process.emitWarning("Expired sandbox session cleanup failed");
}

/** A private workspace and a serial queue of executions. Host file and service calls can run independently. */
export class SandboxSession<T extends SandboxServices = SandboxServices> {
  readonly runtimes: readonly RuntimeKind[];
  private handle?: BackendExecution;
  private allocatedId?: string;
  private chunk?: { offset: number; data: Buffer };
  private resources = new Set<string>();
  private token?: string;
  private pending?: () => Promise<void>;
  private closing?: Promise<void>;
  private opening?: Promise<BackendExecution>;
  private readonly stop = new AbortController();
  private readonly created = performance.now();
  private last = this.created;
  private busy = 0;
  /** @internal */
  lifecycle?: Required<SandboxLifecycle>;
  readonly vfs: VirtualFileSystem;
  private readonly volumes: VolumeMounts;
  private live = new Set<string>();
  private jobs = new Map<string, AbortController>();
  private states = new Map<string, string>();
  private tail = Promise.resolve();
  constructor(
    readonly scope: SessionScope,
    private backend: SandboxBackend,
    mounts: VolumeMounts,
    private handlers: Map<string, Command>,
    private services: T,
    private emit: (event: SandboxEvent) => void,
    runtimes?: readonly RuntimeKind[],
    workspaceMode: "sync" | "incremental" = "sync",
    private workspaceCommit: "success" | "completed" | "manual" = "success",
  ) {
    this.runtimes = runtimeNames(runtimes);
    if (workspaceMode === "incremental") this.token = createSandboxId();
    this.vfs = new VirtualFileSystem(
      mounts,
      scope.permissions,
      scope.workspacePath,
    );
    if (!Object.hasOwn(mounts, scope.workspacePath))
      this.vfs.mount(
        scope.workspacePath,
        new MemoryVolume({}, { capabilities: VolumeCapabilities.readWrite() }),
      );
    this.volumes = this.vfs.bind(
      () => this.ensure(),
      () => this.begin(),
    );
    this.planMounts(this.volumes);
    if (scope.permissions.network !== "deny" && !backend.supportsNetwork)
      throw Error("Backend only supports offline execution");
    if (handlers.size && backend.supportsCommands === false)
      throw Error("Host commands unavailable");
  }
  private planMounts(volumes: VolumeMounts): RunnerFrame["mounts"] {
    const permissions = this.scope.permissions;
    const mode = this.backend.volumeMode ?? "sync";
    const mounts: RunnerFrame["mounts"] = Object.create(null);
    if (Object.hasOwn(volumes, this.scope.tempPath))
      throw Error("Cannot mount the temporary path");
    for (const [target, v] of Object.entries(volumes)) {
      const name = target.slice(1);
      const c = v.capabilities;
      const writable = c.writable && !permissions.denies(target, true);
      if (!(v instanceof DirectoryVolume) || v.mode !== "bind") {
        const live =
          target !== this.scope.workspacePath &&
          !(v instanceof DirectoryVolume) &&
          !permissions.denies(target) &&
          (mode === "fuse" ||
            ((mode === "webdav" || mode === "projfs") &&
              !writable &&
              c.read &&
              c.listDir));
        if (live && this.backend.name === "macos" && writable)
          throw Error("Writable service volumes require sync");
        mounts[name] = live
          ? { mode, writable }
          : { mode: "sync", writable, files: {} };
        continue;
      }
      if (
        this.backend.constructor !== LinuxSandboxBackend &&
        this.backend.constructor !== DockerSandboxBackend
      )
        throw Error("bind requires a local Linux or Docker backend");
      if (target === this.scope.workspacePath)
        throw Error("bind is unavailable for " + this.scope.workspacePath);
      if (
        v.constructor !== DirectoryVolume ||
        !c.read ||
        !c.listDir ||
        (c.writable &&
          !(c.write && c.create && c.delete && c.rename && c.mkdir && c.rmdir))
      )
        throw Error(
          "bind requires a complete read-only or read-write directory",
        );
      if (
        permissions.denies(target) ||
        [...permissions.denyRead, ...permissions.denyWrite].some((path) =>
          path.startsWith(target + "/"),
        )
      )
        throw Error("bind cannot filter paths inside a directory");
      if (writable && this.workspaceCommit === "manual")
        throw Error("Writable bind cannot use manual commit");
      for (const [other, mounted] of Object.entries(volumes)) {
        if (other === target) continue;
        for (const root of storagePaths(mounted))
          if (
            v.root === root ||
            v.root.startsWith(root + sep) ||
            root.startsWith(v.root + sep)
          )
            throw Error("Overlapping bind directories");
      }
      mounts[name] = { mode: "bind", source: v.root, writable };
    }
    return mounts;
  }
  private get eventBase() {
    return { sandboxId: this.sandboxId, backend: this.backend.name };
  }
  get sandboxId() {
    return this.scope.sandboxId;
  }
  get instanceId() {
    return this.allocatedId;
  }
  /** Return execution states and mount names without exposing script text or file data. */
  inspect() {
    return {
      sandboxId: this.sandboxId,
      instanceId: this.instanceId,
      mounts: Object.keys(this.volumes),
      executions: Object.fromEntries(this.states),
    };
  }
  /** @internal */
  remaining(now: number) {
    if (this.closing || !this.lifecycle) return Infinity;
    const { sessionIdleSeconds: idle, sessionMaxSeconds: max } = this.lifecycle;
    const deadline = Math.min(
      max ? this.created + max * 1000 : Infinity,
      idle && !this.busy ? this.last + idle * 1000 : Infinity,
    );
    return (deadline - now) / 1000;
  }
  private ensure() {
    if (this.closing) throw Error("Session closed");
    if (this.remaining(performance.now()) <= 0) {
      void this.close().catch(cleanupWarning);
      throw Error("Session closed");
    }
  }
  private begin() {
    this.ensure();
    this.busy++;
    return () => {
      this.last = performance.now();
      this.busy--;
    };
  }
  async start(signal: AbortSignal = this.stop.signal) {
    this.ensure();
    if (this.handle) return this.handle;
    const done = this.begin();
    try {
      this.opening ??= this.backend.open(
        this.scope,
        AbortSignal.any([signal, this.stop.signal]),
      );
      const handle = await this.opening;
      if (!this.handle) {
        this.handle = handle;
        this.allocatedId = handle.instanceId;
        this.emit({
          ...this.eventBase,
          op: "instance.open",
          instanceId: this.instanceId,
        });
      }
      this.ensure();
      return handle;
    } finally {
      this.opening = undefined;
      done();
    }
  }
  /** @internal */
  workspaceJob<R>(job: () => Promise<R>) {
    return this.serialize(async () => {
      this.ensure();
      if (this.pending) throw Error("Commit or discard pending changes first");
      return job();
    });
  }
  private async serialize<R>(fn: () => Promise<R>) {
    const done = this.begin();
    const job = this.tail.then(fn).finally(done);
    this.tail = job.then(
      () => {},
      () => {},
    );
    return job;
  }
  /** Capture a workspace ZIP after previously queued scripts finish. */
  snapshot() {
    return this.serialize(() => this.vfs.snapshot());
  }
  /** Serialize a workspace restore with scripts. Replacing visible files requires explicit opt-in. */
  restore(data: Uint8Array, opts: { replace?: boolean } = {}) {
    return this.serialize(() => this.vfs.restore(data, opts));
  }
  /** Invoke a trusted host service without booting compute or registering a shell command. */
  async call<K extends keyof T>(
    name: K,
    input: Parameters<T[K]>[1],
  ): Promise<Awaited<ReturnType<T[K]>>> {
    this.ensure();
    if (!Object.hasOwn(this.services, name)) throw Error("Unknown service");
    const done = this.begin();
    try {
      return await this.services[name](this.scope, input);
    } finally {
      done();
    }
  }
  /** Resolve runtime callbacks against the current session only. */
  private async dispatch(
    f: Record<string, any>,
    scope: SessionScope,
    directories: DirectoryCache,
  ): Promise<unknown> {
    if (f.op === "commandChunk") {
      if (!this.chunk || f.offset !== this.chunk.offset)
        throw Error("Unexpected block");
      const { offset, data } = this.chunk,
        end = Math.min(offset + (256 << 10), data.length);
      this.chunk = end < data.length ? { offset: end, data } : undefined;
      return data.subarray(offset, end).toString("base64");
    }
    if (f.op === "command") {
      const command = this.handlers.get(f.name);
      if (
        !command ||
        !Array.isArray(f.args) ||
        f.args.length > 256 ||
        !f.args.every((s: unknown) => typeof s === "string" && s.length <= 8192)
      )
        throw Error("Invalid command");
      let file: string | undefined;
      if (f.file !== undefined) {
        const buf = Buffer.from(f.file, "base64");
        if (buf.length > 2 << 20) throw Error("File exceeds limit");
        file = new TextDecoder("utf-8", { fatal: true }).decode(buf);
      }
      directories.clear();
      const r = await command.dispatch(scope, f.args, file);
      // The Runner splits the reassembled bytes at field boundaries before decoding UTF-8.
      const parts = [Buffer.from(r.stdout), Buffer.from(r.stderr)];
      if (r.file !== undefined) parts.push(Buffer.from(r.file));
      if (command.resultMode === "value" && parts[0].length > 8 << 20)
        return {
          exitCode: 1,
          stderr: "Command output too large\n",
          stdout: "",
        };
      const bytes = parts.map((p) => p.length);
      if (bytes.reduce((n, size) => n + size, 0) > 256 << 10) {
        this.chunk = { offset: 0, data: Buffer.concat(parts) };
        return { exitCode: r.exitCode, bytes };
      }
      return r;
    }
    if (f.op !== "volume") throw Error("Invalid runtime frame");
    const path = (f.path as string).replace(/\/$/, ""),
      op = f.method;
    if (!this.live.has(parts(path)[0])) throw Error("Volume unavailable");
    const { budget } = directories;
    switch (op) {
      case "list":
        return directories.page(path, f.offset ?? 0, !!f.details);
      case "stat":
      case "read": {
        let child: VolumeEntry | undefined;
        if (op === "stat") {
          const i = path.lastIndexOf("/");
          const { index } = await directories.get(
            path.slice(0, i),
            path.slice(i + 1),
          );
          child = index.get(path.slice(i + 1));
          if (!child) throw new VolumeFileNotFoundError(path);
          if (child.type === "directory") return { dir: true };
        }
        const [v, p] = directories.reader(...this.vfs.resolve(path, "read"));
        if (op === "stat") {
          const size = child?.size ?? (await directories.size(path, v, p));
          return { size };
        }
        const { offset, length } = f;
        if (
          !Number.isSafeInteger(offset) ||
          offset < 0 ||
          !Number.isSafeInteger(length) ||
          length < 0 ||
          length > budget.chunk
        )
          budget.fail("Volume chunk limit exceeded");
        const data =
          Object.getPrototypeOf(v) === MemoryVolume.prototype
            ? (v as MemoryVolume).slice(p, offset, length)
            : v.readRange === Volume.prototype.readRange
              ? (await directories.whole(path, v, p)).subarray(
                  offset,
                  offset + length,
                )
              : await v.readRange(p, offset, length);
        if (data.byteLength > length) budget.fail("Oversized volume read");
        return Buffer.from(data).toString("base64");
      }
      case "create":
        return this.vfs.upload(path, new Uint8Array(), { exclusive: true });
      case "write":
      case "truncate": {
        const [volume, p] = this.vfs.resolve(path, "read");
        const old = await directories.whole(path, volume, p);
        const offset = f.offset ?? f.size;
        if (
          !Number.isSafeInteger(offset) ||
          offset < 0 ||
          offset > VOLUME_MAX_BYTES
        )
          throw Error("Invalid offset");
        const extra = Buffer.from(f.data ?? "", "base64");
        if (
          extra.length > budget.chunk ||
          offset + extra.length > budget.fallback
        )
          budget.fail("Volume write exceeds whole-file fallback limit");
        const buf = Buffer.alloc(
          op === "write" ? Math.max(old.length, offset + extra.length) : offset,
        );
        buf.set(old.subarray(0, buf.length));
        buf.set(extra, offset);
        return this.vfs.upload(path, buf);
      }
      case "mkdir":
        return this.vfs.mkdir(path);
      case "rmdir":
      case "unlink":
        return this.vfs.remove(path, op === "rmdir");
      case "rename":
        return this.vfs.rename(path, f.to);
      default:
        throw Error("Unknown volume operation");
    }
  }
  /** Queue a read-only resource for later scripts. Pass null to revoke it. */
  setResource(target: string, source: Volume | null): Promise<void> {
    return this.serialize(async () => {
      this.ensure();
      if (this.pending) throw Error("Commit or discard pending changes first");
      if (
        !this.resources.has(target) &&
        (Object.hasOwn(this.volumes, target) || source === null)
      )
        throw Error("Cannot modify a static or unknown mount");
      this.vfs.resource(target, source, (volumes) => this.planMounts(volumes));
      if (source === null) this.resources.delete(target);
      else this.resources.add(target);
    });
  }
  /** Apply pending staged changes after checking the original versions. */
  commit() {
    return this.serialize(async () => {
      this.ensure();
      if (!this.pending) throw Error("No pending changes");
      await this.pending();
      this.pending = undefined;
    });
  }
  /** Drop a pending staged result without writing any files. */
  discard() {
    return this.serialize(async () => {
      this.ensure();
      this.pending = undefined;
    });
  }
  /** Keep private workspaces staged. Serve eligible service volumes on demand. */
  private async execute(
    kind: RuntimeKind,
    code: string,
    timeout: number,
    maxOutput: number,
    scope: SessionScope,
    signal: AbortSignal,
    args: Pick<SandboxRunOptions, "argv" | "cwd" | "stdin">,
    reset: (seconds: number) => void,
    budget: Budget,
    entry?: string,
  ) {
    if (this.pending) throw Error("Commit or discard pending changes first");
    const transfer = this.token
      ? new Transfer(
          this.vfs,
          Math.min(
            this.scope.limits.fileBytes ?? VOLUME_MAX_BYTES,
            VOLUME_MAX_BYTES,
          ),
          this.scope.limits.workspaceBytes,
          this.scope.limits.files,
        )
      : undefined;
    const snapshots = new Map<string, Snapshot>();
    this.live.clear();
    const workspace = scope.workspacePath.slice(1);
    const mounts = this.planMounts(this.volumes);
    const directories = new DirectoryCache(this.vfs, budget);
    for (const [name, mount] of Object.entries(mounts)) {
      const root = `/${name}` as const;
      if (mount.mode === "sync") {
        const snap = await this.vfs.stage(
          root,
          name === workspace ? transfer : undefined,
        );
        snapshots.set(name, snap);
        mount.files = { ...snap.tree };
      } else if (mount.mode !== "bind") {
        this.live.add(root);
      }
    }
    signal.throwIfAborted();
    if (args.cwd !== undefined) {
      this.vfs.resolve(args.cwd, "listDir");
      const cwd = args.cwd;
      if (this.live.has(parts(cwd)[0]))
        await budget.io(budget.directoryBytes, () =>
          directories.get(cwd, undefined, 1),
        );
      else if (mounts[parts(cwd)[0].slice(1)].mode !== "bind")
        await this.vfs.listDir(cwd);
    }
    if (entry !== undefined) {
      const [root, rel] = parts(entry);
      if (mounts[root.slice(1)]?.mode === "bind")
        this.vfs.resolve(entry, "read");
      else if (this.live.has(root)) {
        const [v, p] = directories.reader(...this.vfs.resolve(entry, "read"));
        await budget.io(budget.fallback, async () => {
          if (v.stat === Volume.prototype.stat) {
            if ((await v.metadataSize(p)) === undefined)
              await directories.whole(entry, v, p);
          } else if ((await v.stat(p)).isDir)
            throw Error("Expected a script file");
        });
      } else if (snapshots.get(root.slice(1))?.tree[rel] == null)
        throw new VolumeFileNotFoundError(entry);
    }
    const h = await this.start(signal);
    signal.throwIfAborted();
    const {
      trees: updates,
      outputLimited,
      ...result
    } = await h.run(
      {
        protocol: 9,
        ...args,
        workspacePath: scope.workspacePath,
        tempPath: scope.tempPath,
        ...(this.token ? { workspaceCache: this.token } : {}),
        collectOnFailure: this.workspaceCommit !== "success",
        kind,
        ...(entry === undefined ? {} : { entry }),
        env: scope.env,
        code,
        timeout,
        maxOutput,
        limits: this.scope.limits,
        commands: [...this.handlers.keys()],
        commandFiles: Object.fromEntries(
          [...this.handlers]
            .filter(([, c]) => c.fileInput || c.fileOutput)
            .map(([k, c]) => [
              k,
              [c.fileInput ?? "", c.fileOutput ?? ""] as [string, string],
            ]),
        ),
        mounts,
        denyWrite: [
          ...this.scope.permissions.denyRead,
          ...this.scope.permissions.denyWrite,
        ],
      },
      async (f) => {
        if (transfer && f.op === "phase") {
          if (f.stage !== "execute" && f.stage !== "collect")
            throw Error("Invalid phase");
          reset(
            f.stage === "execute"
              ? timeout + 10
              : (this.scope.limits.transferSeconds ??
                  limitDefaults.transferSeconds),
          );
          return true;
        }
        if (transfer && f.op === "workspace") return transfer.dispatch(f);
        if (f.op !== "volume") return this.dispatch(f, scope, directories);
        let amount = 0;
        if (f.method === "list" || f.method === "stat")
          amount = budget.directoryBytes;
        else if (f.method === "read") {
          const [source] = reader(
            ...this.vfs.resolve(f.path as string, "read"),
          );
          amount = budget.chunk;
          if (
            source instanceof HttpVolume ||
            (Object.getPrototypeOf(source) !== MemoryVolume.prototype &&
              source.readRange === Volume.prototype.readRange)
          )
            amount = Math.max(amount, budget.fallback);
        } else if (f.method === "write" || f.method === "truncate")
          amount = budget.fallback;
        return budget.io(amount, () => this.dispatch(f, scope, directories));
      },
      signal,
    );
    signal.throwIfAborted();
    if (budget.error) throw budget.error;
    if (transfer)
      this.emit({
        ...this.eventBase,
        op: "workspace.transfer",
        sentBytes: transfer.sentBytes,
        receivedBytes: transfer.receivedBytes,
      });
    if (
      (result.exitCode === 0 ||
        (result.exitCode > 0 && this.workspaceCommit !== "success")) &&
      (!result.timedOut ||
        (this.workspaceCommit !== "success" &&
          result.exitCode === 124 &&
          updates)) &&
      !outputLimited
    ) {
      if (transfer && mounts[workspace].writable)
        transfer.verify(snapshots.get(workspace)!.tree, updates?.[workspace]!);
      if (this.workspaceCommit === "manual")
        this.pending = () =>
          this.vfs.publish(
            updates ?? {},
            snapshots,
            new AbortController().signal,
            transfer,
          );
      else await this.vfs.publish(updates ?? {}, snapshots, signal, transfer);
    }
    return result;
  }
  /** Bind one enabled runtime and host limits without creating tools or changing the agent. */
  bindRuntime(
    kind: RuntimeKind,
    {
      timeout = 30,
      maxOutputBytes = 65536,
    }: { timeout?: number; maxOutputBytes?: number } = {},
  ): RuntimeExecutor {
    this.ensure();
    if (!this.runtimes.includes(kind))
      throw Error("Unknown or disabled runtime");
    if (
      !(timeout > 0 && timeout <= 3600) ||
      !(maxOutputBytes > 0 && maxOutputBytes <= 32 << 20)
    )
      throw Error("Invalid execution limits");
    return async (code, { callId, signal } = {}) => {
      if (typeof code !== "string" || !code.trim())
        throw Error("Expected nonempty code");
      signal?.throwIfAborted();
      return this.run(kind, code, { timeout, maxOutputBytes, callId, signal });
    };
  }

  /** Serialize commands per session. The execution timeout excludes time spent waiting in the queue. */
  async run(
    kind: RuntimeKind,
    code: string,
    opts: SandboxRunOptions = {},
  ): Promise<SandboxResult> {
    return this.enqueue(kind, code, opts);
  }

  /** Run a mounted file with its real filename, selecting an enabled runtime by extension. */
  async runFile(
    path: string,
    opts: SandboxRunOptions = {},
  ): Promise<SandboxResult> {
    this.vfs.resolve(path, "read");
    const ext = path.slice(path.lastIndexOf("."));
    const kind = [".sh", ".bash"].includes(ext)
      ? "bash"
      : ext === ".py"
        ? "python"
        : [".js", ".mjs", ".cjs"].includes(ext)
          ? "js"
          : [".ts", ".mts", ".cts"].includes(ext)
            ? "ts"
            : undefined;
    if (!kind) throw Error("Unsupported script extension");
    return this.enqueue(kind, "", opts, path);
  }

  private async enqueue(
    kind: RuntimeKind,
    code: string,
    opts: SandboxRunOptions,
    entry?: string,
  ): Promise<SandboxResult> {
    this.ensure();
    if (!this.runtimes.includes(kind))
      throw Error("Unknown or disabled runtime");
    const { callId = createSandboxId() } = opts;
    const timeout = Math.min(
        opts.timeout ?? 30,
        this.scope.limits.timeout ?? 3600,
      ),
      maxOutputBytes = Math.min(
        opts.maxOutputBytes ?? 1048576,
        this.scope.limits.outputBytes ?? 32 << 20,
      );
    if (
      (opts.timeout ?? 30) > 3600 ||
      (opts.maxOutputBytes ?? 1048576) > 32 << 20
    )
      throw Error("Invalid call or limits");
    validateSandboxId(callId);
    const { argv = [], cwd, stdin } = opts;
    if (
      !Array.isArray(argv) ||
      argv.length > 256 ||
      argv.some(
        (a) =>
          typeof a !== "string" ||
          a.includes("\0") ||
          Buffer.byteLength(a) > 8192,
      ) ||
      argv.reduce((n, a) => n + 1 + Buffer.byteLength(a), 0) > 65536
    )
      throw Error("Invalid arguments");
    if (
      stdin !== undefined &&
      (typeof stdin !== "string" || Buffer.byteLength(stdin) > 8 << 20)
    )
      throw Error("Invalid stdin");
    const args = {
      argv: [...argv],
      ...(cwd === undefined ? {} : { cwd }),
      ...(stdin === undefined ? {} : { stdin }),
    };
    const scope =
      opts.env === undefined
        ? this.scope
        : Object.freeze({
            ...this.scope,
            env: environment(this.scope.env, opts.env),
          });
    if (
      this.states.has(callId) ||
      !(timeout > 0 && timeout <= 3600) ||
      !(maxOutputBytes > 0 && maxOutputBytes <= 32 << 20)
    )
      throw Error("Invalid call or limits");
    const ac = new AbortController();
    this.jobs.set(callId, ac);
    this.states.set(callId, "queued");
    const started = performance.now();
    this.emit({ ...this.eventBase, op: "execution.start", callId, kind });
    return this.serialize(async () => {
      let status: ExecutionEndEvent["status"] = "failed";
      const transfer =
        this.scope.limits.transferSeconds ?? limitDefaults.transferSeconds;
      const clock = new AbortController();
      let timer: NodeJS.Timeout;
      function reset(seconds: number) {
        clearTimeout(timer);
        timer = setTimeout(
          () => clock.abort(),
          Math.ceil(seconds * 1000),
        ).unref();
      }
      reset(this.token ? transfer : timeout + transfer);
      const deadline = clock.signal;
      const signal = AbortSignal.any([
        ac.signal,
        deadline,
        ...(opts.signal ? [opts.signal] : []),
      ]);
      let volumeBudget: Budget | undefined;
      try {
        signal.throwIfAborted();
        volumeBudget = new Budget(this.scope.limits);
        this.states.set(callId, "running");
        const r = await this.execute(
          kind,
          code,
          timeout,
          maxOutputBytes,
          scope,
          signal,
          args,
          reset,
          volumeBudget,
          entry,
        );
        status = r.timedOut ? "timed_out" : r.exitCode ? "failed" : "succeeded";
        return { ...r, timedOut: r.timedOut ?? false, callId };
      } catch (e) {
        if (deadline.aborted)
          throw new DOMException("Sandbox transfer timed out", "TimeoutError");
        status = signal.aborted ? "cancelled" : "failed";
        throw e;
      } finally {
        clearTimeout(timer!);
        volumeBudget?.close();
        this.chunk = undefined;
        this.states.set(callId, status);
        this.jobs.delete(callId);
        this.emit({
          ...this.eventBase,
          op: "execution.end",
          callId,
          elapsedMs: Math.round(performance.now() - started),
          status,
        });
      }
    });
  }
  /** Run Bash with a timeout in seconds. Inspect the returned exit status even when the call resolves. */
  bash(code: string, opts: SandboxRunOptions = {}) {
    return this.run("bash", code, opts);
  }
  /** Run a fresh Python interpreter. Files persist across commands in this session, interpreter globals do not. */
  python(code: string, opts: SandboxRunOptions = {}) {
    return this.run("python", code, opts);
  }
  /** Execute an ES module using Node's TypeScript type stripping. This does not type-check. */
  ts(code: string, opts: SandboxRunOptions = {}) {
    return this.run("ts", code, opts);
  }
  /** Run a fresh Node.js ES module. Enable js in Sandbox.create before use. */
  js(code: string, opts: SandboxRunOptions = {}) {
    return this.run("js", code, opts);
  }
  /** Request cancellation by call ID. Return false when that call is no longer pending. */
  cancel(id: string) {
    const ctl = this.jobs.get(id);
    ctl?.abort();
    return !!ctl;
  }
  /** Cancel queued and running scripts, discard pending changes and release this session once. */
  close() {
    this.closing ??= Promise.resolve().then(() => this.release());
    return this.closing;
  }
  private async release() {
    this.stop.abort();
    for (const c of this.jobs.values()) c.abort();
    try {
      await this.tail;
      if (this.opening) await this.opening.catch(() => {});
      this.pending = undefined;
      try {
        if (this.token && this.handle)
          await this.handle.run(
            {
              protocol: 9,
              kind: "bash",
              code: "",
              timeout: 5,
              maxOutput: 1,
              commands: [],
              mounts: {},
              denyWrite: [],
              workspaceCache: this.token,
              purgeCache: true,
            },
            async () => {
              throw Error("Unexpected callback");
            },
            AbortSignal.timeout(10000),
          );
      } finally {
        await this.handle?.close();
      }
    } finally {
      this.handle = this.chunk = undefined;
      this.vfs.detach();
      this.emit({ ...this.eventBase, op: "session.close" });
    }
  }
  [Symbol.asyncDispose]() {
    return this.close();
  }
}
