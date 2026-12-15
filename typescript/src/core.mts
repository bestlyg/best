import {
  runtimeNames,
  type RuntimeKind,
  type BashRuntime,
  type PythonRuntime,
  type NodeRuntime,
} from "./runtimes.mjs";
import { environment } from "./environment.mjs";
import { resolveIdentity } from "./identity.mjs";
import { zipSync } from "fflate";
import {
  type Logger,
  type Observer,
  type Tree,
  type SandboxIdentity,
  type Execution,
  type SessionScope,
  type Command,
  type Services,
  type SandboxBackend,
  type SandboxResult,
  id,
  valid,
  SandboxStorage,
} from "./contracts.mjs";
import {
  check,
  limit,
  MemoryVolume,
  MissingFile,
  type Mount,
  Volume,
  VolumeCapabilities,
  type Capability,
} from "./volumes.mjs";
import { DirectoryVolume } from "./directory.mjs";
import { localBackend } from "./backends.mjs";
import { type Policy, SandboxPermissions } from "./policy.mjs";

type Shared<T extends Services> = {
  /** Explicit, script-readable variables. Never pass host credentials. */
  env?: Readonly<Record<string, string>>;
  mounts?: Mount[];
  commands?: Command[];
  // Preserve inferred service names and input types while contextually typing scope.
  services?: T & Services;
  permissions?: Policy;
};
/** Trusted identity, shared mounts and instrumentation for one isolation key. */
export type SandboxOptions<T extends Services = Services> = Shared<T> & {
  /** Ordered SDK entry points. Defaults to Bash and TypeScript. */
  runtimes?: readonly (
    RuntimeKind | BashRuntime | PythonRuntime | NodeRuntime
  )[];
  backend?: SandboxBackend;
  identity?: SandboxIdentity | string;
  observer?: Observer;
  logger?: Logger;
  plugins?: Observer[];
};
/** Additional capabilities and restrictions scoped to a single execution session. */
export type SpawnOptions<T extends Services = Services> = Shared<T> & {
  /** Group storage across runs. Each spawn still opens a fresh handle and default workspace. */
  sessionId?: string;
  executionId?: string;
  deferCompute?: boolean;
};
type RunOptions = {
  /** Override session variables only for this call and its command callbacks. */
  env?: Readonly<Record<string, string>>;
  timeout?: number;
  maxOutputBytes?: number;
  callId?: string;
  signal?: AbortSignal;
};
type Snapshot = { tree: Tree; versions: Map<string, string | undefined> };
function commands(items: Command[]) {
  const map = new Map(items.map((cmd) => [cmd.name, cmd.handler]));
  if (map.size !== items.length) throw Error("Duplicate command");
  return map;
}
function parts(path: string) {
  if (!path.startsWith("/")) throw Error("Expected absolute path");
  const [name, ...rest] = check(path.slice(1)).split("/");
  return ["/" + name, rest.join("/")];
}
/** Own the backend and shared capabilities for one identity. Close after all sessions have ended. */
export class Sandbox<T extends Services = Services> {
  readonly identity: Required<SandboxIdentity>;
  readonly env: Readonly<Record<string, string>>;
  readonly backend: SandboxBackend;
  readonly runtimes: readonly RuntimeKind[];
  private active = new Map<string, SandboxSession<any>>();
  private constructor(private options: SandboxOptions<T>) {
    this.identity = resolveIdentity(
      options.identity === undefined ? id() : options.identity,
    );
    this.runtimes = runtimeNames(options.runtimes);
    this.env = environment(options.env);
    this.backend = options.backend ?? localBackend();
    if (options.mounts?.some((m) => m.target === "/workspace"))
      throw Error("Workspace must belong to a session");
    commands(options.commands ?? []);
  }
  /** Configure shared defaults without starting a worker or allocating a virtual machine. */
  static create<T extends Services = {}>(options: SandboxOptions<T> = {}) {
    return new Sandbox<T>(options);
  }
  /** Open a private session with additional mounts and restrictions. Compute starts on the first command by default. */
  async spawn<U extends Services = {}>(opts: SpawnOptions<U> = {}) {
    if ("conversationId" in opts)
      throw Error("Use sessionId instead of conversationId in spawn()");
    const { sessionId = id(), executionId = id() } = opts;
    const sandboxId = id();
    const scope = Object.freeze({
      identity: this.identity,
      env: environment(this.env, opts.env),
      sessionId,
      executionId,
      sandboxId,
      storage: new SandboxStorage(this.identity, sessionId, executionId),
      permissions: new SandboxPermissions(this.options.permissions).intersect(
        opts.permissions,
      ),
    });
    const emit = (op: string, fields: Record<string, unknown> = {}) => {
      const event = Object.freeze({
        op,
        backend: this.backend.name,
        sandboxId,
        ...fields,
      });
      for (const plugin of [
        this.options.observer,
        ...(this.options.plugins ?? []),
      ]) {
        try {
          plugin?.record(event);
        } catch {}
      }
      try {
        this.options.logger?.info(JSON.stringify(event));
      } catch {}
      if (op === "session.close") this.active.delete(sandboxId);
    };
    const session = new SandboxSession<T & U>(
      scope,
      this.backend,
      [...(this.options.mounts ?? []), ...(opts.mounts ?? [])],
      commands([...(this.options.commands ?? []), ...(opts.commands ?? [])]),
      { ...this.options.services, ...opts.services } as T & U,
      emit,
      this.runtimes,
    );
    this.active.set(sandboxId, session);
    emit("session.open");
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
export class SandboxSession<T extends Services = Services> {
  readonly runtimes: readonly RuntimeKind[];
  private handle?: Execution;
  private closed = false;
  private volumes = new Map<string, Volume>();
  private live = new Set<string>();
  private jobs = new Map<string, AbortController>();
  private states = new Map<string, string>();
  private tail = Promise.resolve();
  constructor(
    readonly scope: SessionScope,
    private backend: SandboxBackend,
    mounts: Mount[],
    private handlers: Map<string, Command["handler"]>,
    private services: T,
    private emit: (op: string, fields?: Record<string, unknown>) => void,
    runtimes?: readonly RuntimeKind[],
  ) {
    this.runtimes = runtimeNames(runtimes);
    for (const m of mounts) {
      if (this.volumes.has(m.target)) throw Error("Duplicate mount");
      this.volumes.set(m.target, m.source);
    }
    if (!this.volumes.has("/workspace"))
      this.volumes.set(
        "/workspace",
        new MemoryVolume({}, { capabilities: VolumeCapabilities.readWrite() }),
      );
    for (const path of [
      ...scope.permissions.denyRead,
      ...scope.permissions.denyWrite,
    ])
      if (!this.volumes.has(parts(path)[0]))
        throw Error("Permission refers to unmounted volume");
    if (scope.permissions.network !== "deny" && !backend.supportsNetwork)
      throw Error("Backend only supports offline execution");
    if (handlers.size && backend.supportsCommands === false)
      throw Error("Host commands unavailable");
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
      mounts: [...this.volumes.keys()],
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
      this.emit("instance.open", { instanceId: this.instanceId });
    }
    return this.handle;
  }
  /** Check both permissions and provider capabilities before returning a volume-relative path. */
  private resolve(path: string, op: Capability): [Volume, string] {
    this.ensure();
    const [root, rel] = parts(path),
      v = this.volumes.get(root);
    if (
      !v ||
      !v.capabilities[op] ||
      this.scope.permissions.denies(path, !["read", "listDir"].includes(op))
    )
      throw Error("Permission denied");
    if (!rel && op !== "listDir") throw Error("File path required");
    return [v, rel];
  }
  /** List the visible children of a logical directory, excluding denied paths. */
  async listDir(path: string) {
    this.ensure();
    if (path === "/")
      return [...this.volumes.keys()]
        .filter((k) => !this.scope.permissions.denies(k))
        .map((k) => k.slice(1) + "/");
    const [v, p] = this.resolve(path, "listDir");
    return (await v.listDir(p)).filter((s) => {
      const name = check(s.replace(/\/$/, ""));
      if (name.includes("/")) throw Error("Invalid directory entry");
      return !this.scope.permissions.denies(path + "/" + name);
    });
  }
  /** Read a logical file as bytes, rejecting content above the supplied byte limit. */
  async download(path: string, maxBytes = limit) {
    const [v, p] = this.resolve(path, "read"),
      data = await v.read(p, { maxBytes });
    if (data.length > maxBytes) throw Error("File exceeds limit");
    return data;
  }
  /** Decode a logical file as UTF-8. */
  async readFile(path: string) {
    return new TextDecoder("utf-8", { fatal: true }).decode(
      await this.download(path),
    );
  }
  /** Conditionally replace a file or create it. Exclusive mode always requests a new file. */
  async upload(path: string, data: Uint8Array, { exclusive = false } = {}) {
    this.ensure();
    const [root, rel] = parts(path),
      v = this.volumes.get(root);
    if (
      !v ||
      !rel ||
      data.byteLength > limit ||
      this.scope.permissions.denies(path, true)
    )
      throw Error("Write denied");
    let version: string | null = null;
    if (v.capabilities.write && !exclusive) {
      try {
        const stat = await v.stat(rel);
        if (!stat.version) throw Error("Missing version");
        version = stat.version;
      } catch (e) {
        if (!(e instanceof MissingFile)) throw e;
      }
    }
    this.resolve(path, version === null ? "create" : "write");
    return v.commit(rel, data, { version });
  }
  /** Encode text as UTF-8 and apply the same version checks as a binary upload. */
  async writeFile(path: string, text: string, opts = {}) {
    return this.upload(path, new TextEncoder().encode(text), opts);
  }
  async mkdir(path: string) {
    const [v, p] = this.resolve(path, "mkdir");
    await v.mkdir(p);
  }
  async remove(path: string, directory = false) {
    const [v, p] = this.resolve(path, directory ? "rmdir" : "delete");
    if (directory) await v.rmdir(p);
    else await v.unlink(p);
  }
  /** Move an entry within a single volume after checking both paths. */
  async rename(path: string, to: string) {
    const [v, p] = this.resolve(path, "rename"),
      [w, q] = this.resolve(to, "rename");
    if (v !== w || parts(path)[0] !== parts(to)[0])
      throw Error("Cross-volume rename");
    await v.rename(p, q);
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
  ): Promise<unknown> {
    if (f.op === "command") {
      const h = this.handlers.get(f.name);
      if (
        !h ||
        !Array.isArray(f.args) ||
        f.args.length > 256 ||
        !f.args.every((s: unknown) => typeof s === "string" && s.length <= 8192)
      )
        throw Error("Invalid command");
      const r = await h(scope, f.args);
      return {
        stderr: "",
        exitCode: 0,
        ...(typeof r === "string" ? { stdout: r } : r),
      };
    }
    if (f.op !== "volume") throw Error("Invalid runtime frame");
    const path = (f.path as string).replace(/\/$/, ""),
      op = f.method;
    if (!this.live.has(parts(path)[0])) throw Error("Volume unavailable");
    switch (op) {
      case "list":
        return this.listDir(path);
      case "stat": {
        const i = path.lastIndexOf("/");
        if (
          (await this.listDir(path.slice(0, i))).includes(
            path.slice(i + 1) + "/",
          )
        )
          return { dir: true };
        const [v, p] = this.resolve(path, "read");
        return { size: (await v.stat(p)).size };
      }
      case "read": {
        const [v, p] = this.resolve(path, "read");
        return Buffer.from(await v.readRange(p, f.offset, f.length)).toString(
          "base64",
        );
      }
      case "create":
        return this.upload(path, new Uint8Array(), { exclusive: true });
      case "write":
      case "truncate": {
        const old = await this.download(path);
        const offset = f.offset ?? f.size;
        if (!Number.isSafeInteger(offset) || offset < 0 || offset > limit)
          throw Error("Invalid offset");
        const extra = Buffer.from(f.data ?? "", "base64");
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
  /** Stage the permitted view and remember the versions needed for write-back. */
  private async snapshot(root: string): Promise<Snapshot> {
    const tree: Tree = Object.create(null),
      versions = new Map<string, string | undefined>();
    const v = this.volumes.get(root)!;
    let size = 0,
      count = 0;
    const visit = async (path: string) => {
      for (const item of await this.listDir(path)) {
        if (++count > 4096) throw Error("Too many files");
        const full = path + "/" + item.replace(/\/$/, ""),
          rel = full.slice(root.length + 1);
        if (item.endsWith("/")) {
          tree[rel] = null;
          await visit(full);
        } else {
          if (v.capabilities.write)
            versions.set(rel, (await v.stat(rel)).version);
          const bytes = await this.download(full, limit - size);
          size += bytes.length;
          tree[rel] = Buffer.from(bytes).toString("base64");
        }
      }
    };
    if (!this.scope.permissions.denies(root)) await visit(root);
    return { tree, versions };
  }
  /** Build an in-memory ZIP of the visible workspace. */
  async archive() {
    const { tree } = await this.snapshot("/workspace");
    const files: Record<string, Uint8Array> = Object.create(null);
    for (const [k, data] of Object.entries(tree))
      files[data === null ? k + "/" : k] = Buffer.from(data ?? "", "base64");
    return zipSync(files);
  }
  /** Validate the staged diff before writing. Each commit is independent and failures can leave partial changes. */
  private async publish(
    changes: Record<string, Tree>,
    snapshots: Map<string, Snapshot>,
    signal: AbortSignal,
  ) {
    const jobs: { rank: number; action: () => Promise<unknown> }[] = [];
    for (const [name, after] of Object.entries(changes)) {
      const { tree: before, versions } = snapshots.get(name)!;
      for (const rel of new Set([
        ...Object.keys(before),
        ...Object.keys(after),
      ])) {
        check(rel);
        const prev = before[rel],
          now = Object.hasOwn(after, rel) ? after[rel] : undefined;
        if (prev === now) continue;
        if (
          prev !== undefined &&
          now !== undefined &&
          (prev === null || now === null)
        )
          throw Error("Type change");
        const op =
          now === undefined
            ? prev === null
              ? "rmdir"
              : "delete"
            : now === null
              ? "mkdir"
              : prev === undefined
                ? "create"
                : "write";
        const [v, p] = this.resolve("/" + name + "/" + rel, op);
        const version = versions.get(rel) ?? null;
        if (
          ["delete", "write"].includes(op) &&
          (!version || (await v.stat(p)).version !== version)
        )
          throw Error("Version conflict");
        const data = Buffer.from(now ?? "", "base64");
        if (data.length > limit) throw Error("File exceeds limit");
        jobs.push({
          rank:
            op === "mkdir" ? -p.length : op === "rmdir" ? 1e8 - p.length : 0,
          action: () => {
            switch (op) {
              case "mkdir":
                return v.mkdir(p);
              case "rmdir":
                return v.rmdir(p);
              case "delete":
                return v.unlink(p);
              default:
                return v.commit(p, data, { version });
            }
          },
        });
      }
    }
    for (const job of jobs.sort((a, b) => a.rank - b.rank)) {
      signal.throwIfAborted();
      await job.action();
    }
  }
  /** Keep private workspaces staged. Only eligible service volumes can stream through FUSE. */
  private async execute(
    kind: RuntimeKind,
    code: string,
    timeout: number,
    maxOutput: number,
    scope: SessionScope,
    signal: AbortSignal,
  ) {
    const snapshots = new Map<string, Snapshot>(),
      trees: Record<string, Tree> = Object.create(null),
      writable: string[] = [];
    this.live.clear();
    for (const [root, v] of this.volumes) {
      const name = root.slice(1);
      if (v.capabilities.writable && !this.scope.permissions.denies(root, true))
        writable.push(name);
      if (
        this.backend.volumeMode === "fuse" &&
        root !== "/workspace" &&
        !(v instanceof DirectoryVolume) &&
        !this.scope.permissions.denies(root)
      ) {
        if (this.backend.name === "macos" && writable.includes(name))
          throw Error("Writable service volumes require sync");
        this.live.add(root);
        trees[name] = {};
      } else {
        const snap = await this.snapshot(root);
        snapshots.set(name, snap);
        trees[name] = { ...snap.tree };
      }
    }
    signal.throwIfAborted();
    const h = await this.start(signal);
    signal.throwIfAborted();
    const { trees: updates, ...result } = await h.run(
      {
        ...(kind === "ts"
          ? { protocol: 3 as const, kind }
          : kind === "js"
            ? { protocol: 2 as const, kind }
            : { protocol: 1 as const, kind }),
        env: scope.env,
        code,
        timeout,
        maxOutput,
        commands: [...this.handlers.keys()],
        trees,
        live: [...this.live].map((k) => k.slice(1)),
        writable,
        denyWrite: [
          ...this.scope.permissions.denyRead,
          ...this.scope.permissions.denyWrite,
        ],
      },
      (f) => this.dispatch(f, scope),
      signal,
    );
    signal.throwIfAborted();
    if (!result.exitCode) await this.publish(updates ?? {}, snapshots, signal);
    return result;
  }
  /** Serialize commands per session. The execution timeout excludes time spent waiting in the queue. */
  async run(
    kind: RuntimeKind,
    code: string,
    opts: RunOptions = {},
  ): Promise<SandboxResult> {
    this.ensure();
    if (!this.runtimes.includes(kind))
      throw Error("Unknown or disabled runtime");
    const { callId = id(), timeout = 30, maxOutputBytes = 1048576 } = opts;
    valid(callId);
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
      !(maxOutputBytes > 0 && maxOutputBytes <= limit)
    )
      throw Error("Invalid call or limits");
    const ac = new AbortController();
    this.jobs.set(callId, ac);
    this.states.set(callId, "queued");
    this.emit("execution.start", { callId, kind });
    const started = performance.now();
    const job = this.tail.then(async () => {
      const deadline = AbortSignal.timeout(Math.ceil(timeout * 1000));
      const signal = AbortSignal.any([
        ac.signal,
        deadline,
        ...(opts.signal ? [opts.signal] : []),
      ]);
      try {
        signal.throwIfAborted();
        this.states.set(callId, "running");
        const r = await this.execute(
          kind,
          code,
          timeout,
          maxOutputBytes,
          scope,
          signal,
        );
        this.states.set(
          callId,
          r.timedOut ? "timed_out" : r.exitCode ? "failed" : "succeeded",
        );
        return { ...r, timedOut: r.timedOut ?? false, callId };
      } catch (e) {
        if (deadline.aborted) {
          this.states.set(callId, "timed_out");
          return {
            stdout: "",
            stderr: "Timeout",
            exitCode: 124,
            timedOut: true,
            callId,
          };
        }
        this.states.set(callId, signal.aborted ? "cancelled" : "failed");
        throw e;
      } finally {
        this.jobs.delete(callId);
        this.emit("execution.end", {
          callId,
          elapsedMs: Math.round(performance.now() - started),
          status: this.states.get(callId),
        });
      }
    });
    this.tail = job.then(
      () => {},
      () => {},
    );
    return job;
  }
  /** Run Bash with a timeout in seconds. Inspect the returned exit status even when the call resolves. */
  bash(code: string, opts: RunOptions = {}) {
    return this.run("bash", code, opts);
  }
  /** Run a fresh Python interpreter. Files persist across commands in this session, interpreter globals do not. */
  python(code: string, opts: RunOptions = {}) {
    return this.run("python", code, opts);
  }
  /** Execute an ES module using Node's TypeScript type stripping. This does not type-check. */
  ts(code: string, opts: RunOptions = {}) {
    return this.run("ts", code, opts);
  }
  /** Run a fresh Node.js ES module. Enable js in Sandbox.create before use. */
  js(code: string, opts: RunOptions = {}) {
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
      await this.handle?.close();
    } finally {
      this.emit("session.close");
    }
  }
  [Symbol.asyncDispose]() {
    return this.close();
  }
}
