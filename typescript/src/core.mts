import {
  runtimeNames,
  type RuntimeKind,
  type BashRuntime,
  type PythonRuntime,
  type NodeRuntime,
} from "./runtimes.mjs";
import {
  type SandboxPlugin,
  type SandboxEvent,
  type ExecutionEndEvent,
  dispatch,
  preparePlugins,
} from "./plugins.mjs";
import { type ResourceLimits, resourceLimits } from "./limits.mjs";
import { Budget } from "./budget.mjs";
import { DirectoryCache } from "./metadata.mjs";
import { Transfer } from "./workspace.mjs";
import { checkOptions } from "./options.mjs";
import { environment } from "./environment.mjs";
import { resolveIdentity } from "./identity.mjs";
import {
  VirtualFileSystem,
  mergeMounts,
  parts,
  type Snapshot,
} from "./vfs.mjs";
import {
  type RunnerFileTree,
  type SandboxIdentity,
  type BackendExecution,
  type SessionScope,
  Command,
  type SandboxServices,
  type SandboxBackend,
  type SandboxResult,
  createSandboxId,
  validateSandboxId,
  SandboxStorage,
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
  /** Bind shared inputs at creation and a private /workspace at spawn. */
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
    runtimes?: readonly (
      RuntimeKind | BashRuntime | PythonRuntime | NodeRuntime
    )[];
    limits?: ResourceLimits;
    workspaceMode?: "sync" | "incremental";
    workspaceCommit?: "success" | "completed" | "manual";
    backend?: SandboxBackend;
    identity?: SandboxIdentity | string;
    plugins?: readonly SandboxPlugin[];
  };
/** Additional capabilities and restrictions scoped to a single execution session. */
export type SandboxSpawnOptions<T extends SandboxServices = SandboxServices> =
  SharedSandboxOptions<T> & {
    /** Group storage across runs. Each spawn still opens a fresh handle and default workspace. */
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
/** Own the backend and shared capabilities for one identity. Close after all sessions have ended. */
export class Sandbox<T extends SandboxServices = SandboxServices> {
  readonly identity: Required<SandboxIdentity>;
  readonly env: Readonly<Record<string, string>>;
  readonly backend: SandboxBackend;
  readonly runtimes: readonly RuntimeKind[];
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
      "workspaceMode",
      "workspaceCommit",
    ]);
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
    const mounts = mergeMounts(options.vfs?.bindings(), options.mounts);
    if (Object.hasOwn(mounts, "/workspace"))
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
      sessionId,
      executionId,
      sandboxId,
      storage: new SandboxStorage(this.identity, sessionId, executionId),
      permissions: opts.vfs?.restrict(permissions) ?? permissions,
    });
    const emit = (event: SandboxEvent) => {
      if (event.op === "session.close") this.active.delete(sandboxId);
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
    this.active.set(sandboxId, session);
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
  /** Release retained backend resources after all session handles have been closed. */
  async close() {
    if (this.active.size) throw Error("Close active sessions first");
    await this.backend.close?.();
  }
  [Symbol.asyncDispose]() {
    return this.close();
  }
}

/** A private workspace and a serial queue of executions. Host file and service calls can run independently. */
export class SandboxSession<T extends SandboxServices = SandboxServices> {
  readonly runtimes: readonly RuntimeKind[];
  private handle?: BackendExecution;
  private chunk?: { offset: number; data: Buffer };
  private resources = new Set<string>();
  private http = new Map<string, HttpVolume>();
  private token?: string;
  private pending?: () => Promise<void>;
  private closed = false;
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
    this.vfs = new VirtualFileSystem(mounts, scope.permissions);
    if (!Object.hasOwn(mounts, "/workspace"))
      this.vfs.mount(
        "/workspace",
        new MemoryVolume({}, { capabilities: VolumeCapabilities.readWrite() }),
      );
    this.volumes = this.vfs.bind(() => this.ensure());
    this.directoryBinds();
    if (scope.permissions.network !== "deny" && !backend.supportsNetwork)
      throw Error("Backend only supports offline execution");
    if (handlers.size && backend.supportsCommands === false)
      throw Error("Host commands unavailable");
  }
  private directoryBinds() {
    const permissions = this.scope.permissions;
    const binds: Record<string, string> = Object.create(null);
    for (const [target, v] of Object.entries(this.volumes)) {
      if (!(v instanceof DirectoryVolume) || v.mode !== "bind") continue;
      if (
        this.backend.constructor !== LinuxSandboxBackend &&
        this.backend.constructor !== DockerSandboxBackend
      )
        throw Error("bind requires a local Linux or Docker backend");
      if (target === "/workspace")
        throw Error("bind is unavailable for /workspace");
      const c = v.capabilities;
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
      if (
        c.writable &&
        !permissions.denies(target, true) &&
        this.workspaceCommit === "manual"
      )
        throw Error("Writable bind cannot use manual commit");
      for (const [other, source] of Object.entries(this.volumes)) {
        if (
          other !== target &&
          source instanceof DirectoryVolume &&
          (v.root === source.root ||
            v.root.startsWith(source.root + sep) ||
            source.root.startsWith(v.root + sep))
        )
          throw Error("Overlapping bind directories");
      }
      binds[target.slice(1)] = v.root;
    }
    return binds;
  }
  private get eventBase() {
    return { sandboxId: this.sandboxId, backend: this.backend.name };
  }
  get sandboxId() {
    return this.scope.sandboxId;
  }
  get instanceId() {
    return this.handle?.instanceId;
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
  private ensure() {
    if (this.closed) throw Error("Session closed");
  }
  async start(signal: AbortSignal = new AbortController().signal) {
    this.ensure();
    if (!this.handle) {
      this.handle = await this.backend.open(this.scope, signal);
      this.emit({
        ...this.eventBase,
        op: "instance.open",
        instanceId: this.instanceId,
      });
    }
    return this.handle;
  }
  /** List the visible children of a logical directory, excluding denied paths. */
  async listDir(path: string) {
    return this.vfs.listDir(path);
  }
  /** Read a logical file as bytes, rejecting content above the supplied byte limit. */
  async download(path: string, maxBytes = VOLUME_MAX_BYTES) {
    return this.vfs.download(path, maxBytes);
  }
  /** Decode a logical file as UTF-8. */
  async readFile(path: string) {
    return this.vfs.readFile(path);
  }
  /** Conditionally replace a file or create it. Exclusive mode always requests a new file. */
  async upload(path: string, data: Uint8Array, { exclusive = false } = {}) {
    return this.vfs.upload(path, data, { exclusive });
  }
  /** Encode text as UTF-8 and apply the same version checks as a binary upload. */
  async writeFile(
    path: string,
    text: string,
    opts: { exclusive?: boolean } = {},
  ) {
    return this.vfs.writeFile(path, text, opts);
  }
  async mkdir(path: string) {
    return this.vfs.mkdir(path);
  }
  async remove(path: string, directory = false) {
    return this.vfs.remove(path, directory);
  }
  /** Move an entry within a single volume after checking both paths. */
  async rename(path: string, to: string) {
    return this.vfs.rename(path, to);
  }
  /** Immediately export the visible workspace without waiting for queued scripts. */
  archive() {
    return this.vfs.snapshot();
  }
  /** @internal */
  workspaceJob<R>(job: () => Promise<R>) {
    return this.serialize(async () => {
      this.ensure();
      if (this.pending) throw Error("Commit or discard pending changes first");
      return job();
    });
  }
  private serialize<R>(fn: () => Promise<R>) {
    const job = this.tail.then(fn);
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
    return this.services[name](this.scope, input);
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
        return directories.page(
          path,
          f.offset ?? 0,
          !!f.details,
          this.http.get(parts(path)[0]),
        );
      case "stat":
      case "read": {
        let child: VolumeEntry | undefined;
        if (op === "stat") {
          const i = path.lastIndexOf("/");
          const { index } = await directories.get(path.slice(0, i));
          child = index.get(path.slice(i + 1));
          if (!child) throw new VolumeFileNotFoundError(path);
          if (child.type === "directory") return { dir: true };
        }
        const [volume, p] = this.vfs.resolve(path, "read");
        const v = this.http.get(parts(path)[0]) ?? volume;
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
        return this.upload(path, new Uint8Array(), { exclusive: true });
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
        return this.upload(path, buf);
      }
      case "mkdir":
        return this.mkdir(path);
      case "rmdir":
      case "unlink":
        return this.remove(path, op === "rmdir");
      case "rename":
        return this.rename(path, f.to);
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
      this.vfs.resource(target, source);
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
    const snapshots = new Map<string, Snapshot>(),
      trees: Record<string, RunnerFileTree> = Object.create(null),
      writable: string[] = [];
    this.http.clear();
    this.live.clear();
    const binds = this.directoryBinds();
    const readOnlyLive =
      this.backend.volumeMode === "webdav" ||
      this.backend.volumeMode === "projfs";
    const directories = new DirectoryCache(this.vfs, budget);
    for (const [root, v] of Object.entries(this.volumes)) {
      const name = root.slice(1);
      if (v.capabilities.writable && !this.scope.permissions.denies(root, true))
        writable.push(name);
      if (Object.hasOwn(binds, name)) {
        trees[name] = {};
        continue;
      }
      if (
        (this.backend.volumeMode === "fuse" ||
          (readOnlyLive &&
            !writable.includes(name) &&
            v.capabilities.read &&
            v.capabilities.listDir)) &&
        root !== "/workspace" &&
        !(v instanceof DirectoryVolume) &&
        !this.scope.permissions.denies(root)
      ) {
        if (this.backend.name === "macos" && writable.includes(name))
          throw Error("Writable service volumes require sync");
        if (v.constructor === HttpVolume)
          this.http.set(root, (v as HttpVolume).view(budget, root));
        this.live.add(root);
        trees[name] = {};
      } else {
        const snap = await this.vfs.stage(
          root,
          name === "workspace" ? transfer : undefined,
        );
        snapshots.set(name, snap);
        trees[name] = { ...snap.tree };
      }
    }
    signal.throwIfAborted();
    if (args.cwd !== undefined) {
      this.vfs.resolve(args.cwd, "listDir");
      const cwd = args.cwd;
      if (this.live.has(parts(cwd)[0]))
        await budget.io(budget.directoryBytes, () => directories.get(cwd));
      else if (!Object.hasOwn(binds, parts(cwd)[0].slice(1)))
        await this.listDir(cwd);
    }
    if (entry !== undefined) {
      const [root, rel] = parts(entry);
      if (Object.hasOwn(binds, root.slice(1))) this.vfs.resolve(entry, "read");
      else if (this.live.has(root)) {
        const [volume, p] = this.vfs.resolve(entry, "read"),
          v = this.http.get(root) ?? volume;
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
        protocol: 7,
        ...args,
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
        trees,
        ...(Object.keys(binds).length ? { binds } : {}),
        live: [...this.live].map((k) => k.slice(1)),
        writable,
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
              : (this.scope.limits.transferSeconds ?? 120),
          );
          return true;
        }
        if (transfer && f.op === "workspace") return transfer.dispatch(f);
        if (f.op !== "volume") return this.dispatch(f, scope, directories);
        let amount = 0;
        if (f.method === "list" || f.method === "stat")
          amount = budget.directoryBytes;
        else if (f.method === "read") {
          const [source] = this.vfs.resolve(f.path as string, "read");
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
      if (transfer && writable.includes("workspace"))
        transfer.verify(snapshots.get("workspace")!.tree, updates?.workspace!);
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
      const transfer = this.scope.limits.transferSeconds ?? 120;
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
        this.http.clear();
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
  /** Cancel queued and running work, then release the execution handle. */
  async close() {
    if (this.closed) return;
    this.closed = true;
    for (const c of this.jobs.values()) c.abort();
    try {
      await this.tail;
      this.pending = undefined;
      try {
        if (this.token && this.handle)
          await this.handle.run(
            {
              protocol: 7,
              kind: "bash",
              code: "",
              timeout: 5,
              maxOutput: 1,
              commands: [],
              trees: {},
              writable: [],
              live: [],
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
      this.emit({ ...this.eventBase, op: "session.close" });
    }
  }
  [Symbol.asyncDispose]() {
    return this.close();
  }
}
