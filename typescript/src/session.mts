/**
 * Own one session's execution queue, live callbacks and staged writes.
 */
import { type SandboxLifecycle } from "./lifecycle.mjs";
import { runtimeNames, type RuntimeKind } from "./runtimes.mjs";
import { executionLimits, limitDefaults } from "./limits.mjs";
import { processPipe, type SandboxProcess } from "./process.mjs";
import { Budget } from "./budget.mjs";
import { DirectoryCache } from "./metadata.mjs";
import {
  StagedFiles,
  executionResult,
  type WorkspaceSyncResult,
} from "./staging.mjs";
import { WORKSPACE, decodeBlock, encodedSize } from "./workspace.mjs";
import { environment } from "./environment.mjs";
import {
  invalidations,
  type SandboxEvent,
  type ExecutionEndEvent,
  type ExecutionResources,
  type SandboxPlugin,
  type SessionInvalidatedEvent,
} from "./plugins.mjs";
import { checkOptions } from "./options.mjs";
import { VirtualFileSystem, parts, mergeMounts } from "./vfs.mjs";
import {
  type BackendFrame,
  type BackendDispatch,
  type BackendExecution,
  type SessionScope,
  Command,
  type SandboxServices,
  SandboxBackend,
  type SandboxResult,
  createSandboxId,
  validateSandboxId,
} from "./contracts.mjs";
import {
  VOLUME_MAX_BYTES,
  MemoryVolume,
  VolumeFileNotFoundError,
  type VolumeMounts,
  type VolumeEntry,
  Volume,
  VolumeCapabilities,
} from "./volumes.mjs";
import { storagePaths } from "./views.mjs";
import { DirectoryVolume } from "./directory.mjs";
import { sep } from "node:path";
import { DockerSandboxBackend, LinuxSandboxBackend } from "./backends.mjs";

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
export function cleanupWarning() {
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
  private pending?: StagedFiles;
  private syncResult?: WorkspaceSyncResult;
  get lastSync() {
    return this.syncResult;
  }
  private async publish(staged: StagedFiles, signal: AbortSignal) {
    try {
      await staged.commit(signal);
    } catch (error) {
      this.syncResult = staged.report("failed");
      throw error;
    }
    this.syncResult = staged.report("committed");
  }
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
    private plugins: readonly SandboxPlugin[] = [],
  ) {
    this.runtimes = runtimeNames(runtimes);
    if (workspaceMode === "incremental") this.token = createSandboxId();
    this.vfs = new VirtualFileSystem(mounts, scope.permissions);
    if (!Object.hasOwn(mounts, WORKSPACE))
      this.vfs.mount(
        WORKSPACE,
        new MemoryVolume({}, { capabilities: VolumeCapabilities.readWrite() }),
      );
    this.volumes = this.vfs.bind(
      () => this.ensure(),
      () => this.begin(),
      scope.limits,
    );
    this.planMounts(this.volumes);
    if (
      scope.permissions.network !== "deny" &&
      backend.supportsNetwork !== true
    )
      throw Error("Backend only supports offline execution");
    if (handlers.size && backend.supportsCommands !== true)
      throw Error("Host commands unavailable");
  }
  private planMounts(volumes: VolumeMounts): BackendFrame["mounts"] {
    const permissions = this.scope.permissions;
    const mode = this.backend.volumeMode ?? "sync";
    const mounts: BackendFrame["mounts"] = Object.create(null);
    for (const [target, v] of Object.entries(volumes)) {
      const name = target.slice(1);
      const c = v.capabilities;
      const writable = c.writable && !permissions.denies(target, true);
      if (!(v instanceof DirectoryVolume) || v.mode !== "bind") {
        const live =
          target !== WORKSPACE &&
          !(v instanceof DirectoryVolume) &&
          !permissions.denies(target) &&
          (mode === "fuse" ||
            ((mode === "webdav" || mode === "projfs") &&
              !writable &&
              c.read &&
              c.listDir));
        if (live && writable && this.backend.readOnlyFuse)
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
      if (target === WORKSPACE)
        throw Error("bind is unavailable for " + WORKSPACE);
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
      void this.invalidate("instance_expired").catch(cleanupWarning);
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
    handlers: Map<string, Command>,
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
      const command = handlers.get(f.name);
      if (
        !command ||
        !Array.isArray(f.args) ||
        f.args.length > 256 ||
        !f.args.every((s: unknown) => typeof s === "string" && s.length <= 8192)
      )
        throw Error("Invalid command");
      let file: string | undefined;
      if (f.file !== undefined) {
        const buf = decodeBlock(f.file, 2 << 20);
        file = new TextDecoder("utf-8", { fatal: true }).decode(buf);
      }
      directories.clear();
      const r = await command.dispatch(scope, f.args, file);
      // The worker splits the reassembled bytes at field boundaries before decoding UTF-8.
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
        const [v, p] = directories.reader(
          ...directories.vfs.resolve(path, "read"),
        );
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
          v.rangeMode === "whole"
            ? (await directories.whole(path, v, p)).subarray(
                offset,
                offset + length,
              )
            : await v.readRange(p, offset, length);
        if (data.byteLength > length) budget.fail("Oversized volume read");
        return Buffer.from(data).toString("base64");
      }
      case "create":
        return directories.vfs.upload(path, new Uint8Array(), {
          exclusive: true,
        });
      case "write":
      case "truncate": {
        const [volume, p] = directories.vfs.resolve(path, "read");
        const old = await directories.whole(path, volume, p);
        const offset = f.offset ?? f.size;
        if (
          !Number.isSafeInteger(offset) ||
          offset < 0 ||
          offset > VOLUME_MAX_BYTES
        )
          throw Error("Invalid offset");
        const encoded = f.data === undefined ? "" : f.data;
        if (
          encodedSize(encoded) >
          Math.min(budget.chunk, budget.fallback - offset)
        )
          budget.fail("Volume write exceeds whole-file fallback limit");
        const extra = Buffer.from(encoded, "base64");
        const buf = Buffer.alloc(
          op === "write" ? Math.max(old.length, offset + extra.length) : offset,
        );
        buf.set(old.subarray(0, buf.length));
        buf.set(extra, offset);
        return directories.vfs.upload(path, buf);
      }
      case "mkdir":
        return directories.vfs.mkdir(path);
      case "rmdir":
      case "unlink":
        return directories.vfs.remove(path, op === "rmdir");
      case "rename":
        return directories.vfs.rename(path, f.to);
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
      await this.publish(this.pending, new AbortController().signal);
      this.pending = undefined;
    });
  }
  /** Drop a pending staged result without writing any files. */
  discard() {
    return this.serialize(async () => {
      this.ensure();
      if (this.pending) this.syncResult = this.pending.report("discarded");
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
    exchange?: BackendDispatch,
  ) {
    if (this.pending) throw Error("Commit or discard pending changes first");
    this.syncResult = undefined;
    let volumes = this.volumes,
      vfs = this.vfs,
      handlers = this.handlers;
    for (const plugin of this.plugins) {
      if (!plugin.onBeforeExecute) continue;
      // A provider that ignores cancellation must not keep the session queue pinned.
      const pending = plugin.onBeforeExecute(scope, signal);
      const extra = await new Promise<ExecutionResources>((resolve, reject) => {
        const abort = () => reject(signal.reason);
        signal.addEventListener("abort", abort, { once: true });
        if (signal.aborted) abort();
        Promise.resolve(pending)
          .then(resolve, reject)
          .finally(() => signal.removeEventListener("abort", abort));
      });
      signal.throwIfAborted();
      this.ensure();
      if (
        !extra ||
        typeof extra !== "object" ||
        Array.isArray(extra) ||
        (extra.commands !== undefined && !Array.isArray(extra.commands))
      )
        throw TypeError("Expected ExecutionResources");
      checkOptions(extra, ["mounts", "env", "commands"]);
      scope = Object.freeze({
        ...scope,
        env: environment(scope.env, extra.env),
      });
      if (extra.commands?.length) {
        if (!this.backend.supportsCommands)
          throw Error("Host commands unavailable");
        handlers = new Map(handlers);
        for (const command of extra.commands) {
          if (!(command instanceof Command) || handlers.has(command.name))
            throw Error("Invalid or duplicate command");
          handlers.set(command.name, command);
        }
      }
      if (extra.mounts !== undefined) {
        const additions = mergeMounts(extra.mounts);
        if (Object.values(additions).some((v) => v.capabilities.writable))
          throw Error("Execution resources must be read-only");
        volumes = mergeMounts(volumes, additions);
      }
    }
    if (volumes !== this.volumes) {
      vfs = new VirtualFileSystem(volumes, scope.permissions);
      vfs.bind(
        () => this.ensure(),
        () => this.begin(),
        scope.limits,
      );
    }
    if (entry !== undefined) vfs.resolve(entry, "read");
    const mounts = this.planMounts(volumes);
    const staged = new StagedFiles(
      vfs,
      this.scope.limits,
      !!this.token,
      this.backend.sharedSyncInput,
    );
    this.live = await staged.prepare(mounts);
    const { transfer } = staged;
    const directories = new DirectoryCache(vfs, budget);
    signal.throwIfAborted();
    if (args.cwd !== undefined) {
      vfs.resolve(args.cwd, "listDir");
      const cwd = args.cwd;
      if (this.live.has(parts(cwd)[0]))
        await budget.io(budget.directoryBytes, () =>
          directories.get(cwd, undefined, 1),
        );
      else if (mounts[parts(cwd)[0].slice(1)].mode !== "bind")
        await vfs.listDir(cwd);
    }
    if (entry !== undefined) {
      const [root, rel] = parts(entry);
      const mount = mounts[root.slice(1)];
      if (mount?.mode === "bind") vfs.resolve(entry, "read");
      else if (this.live.has(root)) {
        const [v, p] = directories.reader(...vfs.resolve(entry, "read"));
        await budget.io(budget.fallback, async () => {
          if (v.stat === Volume.prototype.stat) {
            if ((await v.metadataSize(p)) === undefined)
              await directories.whole(entry, v, p);
          } else if ((await v.stat(p)).isDir)
            throw Error("Expected a script file");
        });
      } else if (
        mount?.mode !== "sync" ||
        !Object.hasOwn(mount.files, rel) ||
        mount.files[rel] == null
      )
        throw new VolumeFileNotFoundError(entry);
    }
    const h = await this.start(signal);
    signal.throwIfAborted();
    const request: BackendFrame = {
      protocol: 9,
      ...(exchange ? { duplex: true } : {}),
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
      commands: [...handlers.keys()],
      commandFiles: Object.fromEntries(
        [...handlers]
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
    };
    let active = true;
    const dispatch: BackendDispatch = async (f) => {
      if (!active) throw Error("Execution callback expired");
      if (exchange && f.op === "pipe") return exchange(f);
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
      if (f.op !== "volume")
        return this.dispatch(f, scope, directories, handlers);
      let amount = 0;
      if (f.method === "list" || f.method === "stat")
        amount = budget.directoryBytes;
      else if (f.method === "read") {
        const [source] = directories.reader(
          ...vfs.resolve(f.path as string, "read"),
        );
        amount = budget.chunk;
        if (source.rangeMode !== "range")
          amount = Math.max(amount, budget.fallback);
      } else if (f.method === "write" || f.method === "truncate")
        amount = budget.fallback;
      return budget.io(amount, () =>
        this.dispatch(f, scope, directories, handlers),
      );
    };
    let reply;
    try {
      reply = await h.run(request, dispatch, signal);
    } finally {
      active = false;
    }
    signal.throwIfAborted();
    if (budget.error) throw budget.error;
    if (transfer)
      this.emit({
        ...this.eventBase,
        op: "workspace.transfer",
        sentBytes: transfer.sentBytes,
        receivedBytes: transfer.receivedBytes,
      });
    const result = executionResult(
      reply,
      maxOutput,
      this.scope.limits.stderrBytes,
    );
    const collectFailure =
      this.workspaceCommit !== "success" && result.exitCode > 0;
    if (
      (result.exitCode === 0 || collectFailure) &&
      (!result.timedOut || reply.trees !== undefined) &&
      !result.outputLimited
    ) {
      try {
        staged.accept(reply.trees);
      } catch (error) {
        this.syncResult = staged.report("failed");
        throw error;
      }
      if (this.workspaceCommit === "manual") {
        this.pending = staged;
        this.syncResult = staged.report("pending");
      } else await this.publish(staged, signal);
    } else this.syncResult = staged.report("skipped");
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
    executionLimits(this.scope.limits, timeout, maxOutputBytes);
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
    parts(path);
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

  /** Keep the execution view mounted until the process exits. No host shell is used. */
  startProcess(
    argv: readonly string[],
    opts: Omit<SandboxRunOptions, "argv" | "stdin"> = {},
  ): SandboxProcess {
    this.ensure();
    if (!this.backend.supportsProcess || !this.runtimes.includes("bash"))
      throw Error("Backend or runtime does not support interactive processes");
    if (!Array.isArray(argv) || !argv[0]) throw Error("Expected an executable");
    return processPipe((exchange, signal) =>
      this.enqueue(
        "bash",
        'exec -- "$@"',
        {
          ...opts,
          argv,
          stdin: "",
          signal: opts.signal ? AbortSignal.any([signal, opts.signal]) : signal,
        },
        undefined,
        async (frame) => exchange(frame),
      ),
    );
  }
  private async enqueue(
    kind: RuntimeKind,
    code: string,
    opts: SandboxRunOptions,
    entry?: string,
    exchange?: BackendDispatch,
  ): Promise<SandboxResult> {
    this.ensure();
    if (!this.runtimes.includes(kind))
      throw Error("Unknown or disabled runtime");
    const { callId = createSandboxId() } = opts;
    const { timeout, maxOutputBytes } = executionLimits(
      this.scope.limits,
      opts.timeout,
      opts.maxOutputBytes,
    );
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
    if (this.states.has(callId)) throw Error("Duplicate call ID");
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
          exchange,
        );
        status = r.timedOut ? "timed_out" : r.exitCode ? "failed" : "succeeded";
        return { ...r, callId };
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
  /** Revoke this session once and stop outstanding calls. */
  invalidate(reason: SessionInvalidatedEvent["reason"]) {
    if (!invalidations.includes(reason)) throw Error("Invalid session reason");
    if (!this.closing) {
      this.closing = Promise.resolve().then(() => this.release(true));
      this.emit({ ...this.eventBase, op: "session.invalidated", reason });
    }
    return this.closing;
  }
  private async release(retire = false) {
    this.stop.abort();
    for (const c of this.jobs.values()) c.abort();
    try {
      await this.tail;
      if (this.opening) await this.opening.catch(() => {});
      if (this.pending) this.syncResult = this.pending.report("discarded");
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
        if (retire) this.handle?.retire?.();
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
