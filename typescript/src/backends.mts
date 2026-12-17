import {
  limitDefaults,
  resourceLimits,
  type ResourceLimits,
} from "./limits.mjs";
import { prepareCloud, prepareGuest } from "./guest.mjs";
import { checkOptions, localPlatform } from "./options.mjs";
import { spawn, execFile } from "node:child_process";
import { promisify } from "node:util";
import { setTimeout as delay } from "node:timers/promises";
import { promises as fs } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { createServer, request as httpRequest } from "node:http";
import { request as httpsRequest } from "node:https";
import { once } from "node:events";
import { createInterface } from "node:readline";
import {
  createSandboxId,
  SandboxBackend,
  type SessionScope,
  type BackendFrame,
  type BackendFileTree,
  type BackendReply,
  type BackendDispatch,
  BackendExecution,
} from "./contracts.mjs";
const worker = [
  process.execPath,
  fileURLToPath(new URL("./execution.mjs", import.meta.url)),
];
const wire = (v: unknown) => JSON.stringify(v) + "\n";
async function reply(dispatch: BackendDispatch, msg: Record<string, unknown>) {
  try {
    const data = wire({ value: (await dispatch(msg)) ?? null });
    if (Buffer.byteLength(data) < 4194304) return data;
  } catch {}
  return '{"error":true}\n';
}
function connect(argv: string[], persistent: boolean, stopOnEof: boolean) {
  const child = spawn(argv[0], argv.slice(1), { stdio: "pipe" });
  const closed = new Promise<number | null>((resolve, reject) => {
    child.on("error", reject);
    child.on("close", resolve);
  });
  // A missing executable can reject before the line reader ends.
  void closed.catch(() => {});
  let error = "";
  child.stderr.on("data", (chunk) => {
    if (error.length < 8192) error += chunk;
  });
  child.stdin.on("error", () => {});
  const lines = createInterface({ input: child.stdout, crlfDelay: Infinity });
  const iterator = lines[Symbol.asyncIterator]();
  let stopped = false;
  const stop = () => {
    if (stopped) return;
    stopped = true;
    if (!stopOnEof && !persistent && process.platform !== "win32")
      child.kill("SIGTERM");
    // An execution worker blocked on a callback needs EOF to unwind and drop its view.
    child.stdin.end();
    setTimeout(() => child.kill("SIGKILL"), 4000).unref();
  };
  return {
    child,
    closed,
    iterator,
    stop,
    diagnostic: () => error.slice(0, 300),
  };
}

/** A single serialized execution channel. Broken requests are never replayed. */
export class ExecutionPipe extends BackendExecution {
  private pipe?: ReturnType<typeof connect>;
  private readonly argv: string[];
  private readonly persistent: boolean;
  private readonly stopOnEof: boolean;
  private busy = false;

  constructor(
    argv: readonly string[],
    options: { persistent?: boolean; stopOnEof?: boolean } = {},
  ) {
    super();
    checkOptions(options, ["persistent", "stopOnEof"]);
    for (const value of [options.persistent, options.stopOnEof])
      if (value !== undefined && typeof value !== "boolean")
        throw TypeError("Expected boolean pipe options");
    if (
      !Array.isArray(argv) ||
      !argv[0] ||
      argv.some((arg) => typeof arg !== "string" || arg.includes("\0"))
    )
      throw TypeError("Expected a trusted executable and argument list");
    this.argv = [...argv];
    this.persistent = options.persistent ?? false;
    this.stopOnEof = options.stopOnEof ?? false;
  }
  override async close(): Promise<void> {
    await this.stop(true);
  }
  private async stop(check: boolean) {
    const active = this.pipe;
    this.pipe = undefined;
    if (active) {
      if (active.child.exitCode === null && !active.child.signalCode)
        active.stop();
      const status = await active.closed.catch(() => null);
      if (check && this.persistent && status !== 0)
        throw Error("Execution pipe cleanup could not be confirmed");
    }
  }
  async run<T extends BackendFrame>(
    frame: T,
    dispatch: BackendDispatch,
    signal: AbortSignal,
  ): Promise<BackendReply> {
    signal.throwIfAborted();
    if (this.busy) throw Error("Execution pipe busy");
    const current = (this.pipe ??= connect(
      this.argv,
      this.persistent,
      this.stopOnEof,
    ));
    this.busy = true;
    const { child, closed, iterator, stop } = current;
    signal.addEventListener("abort", stop, { once: true });
    let keep = false;
    try {
      child.stdin.write(wire(frame));
      for (;;) {
        const { value: line, done } = await iterator.next();
        if (done) break;
        if (line.length > 67108864) throw Error("Response limit");
        const msg = JSON.parse(line);
        if (msg.result) {
          if (!this.persistent && (await closed)) break;
          signal.throwIfAborted();
          keep = this.persistent;
          return msg.result;
        }
        // A host callback can outlive its execution. Never deliver a late
        // response to a cancelled or subsequently reopened pipe.
        signal.throwIfAborted();
        let cancel!: () => void;
        const aborted = new Promise<never>((_, reject) => {
          cancel = () => reject(signal.reason);
          signal.addEventListener("abort", cancel, { once: true });
        });
        try {
          const response = await Promise.race([reply(dispatch, msg), aborted]);
          signal.throwIfAborted();
          child.stdin.write(response);
        } finally {
          signal.removeEventListener("abort", cancel);
        }
      }
      await closed;
      signal.throwIfAborted();
      throw Error("Runtime failed: " + current.diagnostic());
    } finally {
      signal.removeEventListener("abort", stop);
      try {
        if (!keep) await this.stop(false);
      } finally {
        this.busy = false;
      }
    }
  }
}

/** Exchange one frame with a trusted protocol process, without a shell or retry. */
export async function executeProcess<T extends BackendFrame>(
  argv: readonly string[],
  frame: T,
  dispatch: BackendDispatch,
  signal: AbortSignal,
  options: { stopOnEof?: boolean } = {},
): Promise<BackendReply> {
  checkOptions(options, ["stopOnEof"]);
  return new ExecutionPipe(argv, { stopOnEof: options.stopOnEof }).run(
    frame,
    dispatch,
    signal,
  );
}

/** Materialize one synchronized mount in a private, empty directory owned by the caller. */
export async function stageFiles(
  root: string,
  files: BackendFileTree,
  limits: ResourceLimits = {},
): Promise<void> {
  if (!files || typeof files !== "object" || Array.isArray(files))
    throw TypeError("Expected a synchronized file tree");
  const { stage } = await import("./execution.mjs");
  await stage(root, files, resourceLimits(limits), undefined, true);
}

/** Read a complete synchronized mount after all writers have stopped. */
export async function collectFiles(
  root: string,
  limits: ResourceLimits = {},
): Promise<BackendFileTree> {
  const { collect } = await import("./execution.mjs");
  return collect(root, {}, resourceLimits(limits));
}

export type LocalBackendOptions = {
  volumeMode?: "sync" | "fuse" | "webdav";
  python?: string;
  runtimePaths?: readonly string[];
};
function localPipe(cfg: BackendFrame) {
  const bind = Object.values(cfg.mounts).some((m) => m.mode === "bind");
  return new ExecutionPipe([...worker, ...(bind ? ["--local-bind"] : [])]);
}

/** A stateless backend that shares the default session lifecycle. */
export abstract class LocalBackend extends SandboxBackend {
  readonly platform?: NodeJS.Platform;

  async open(
    scope: SessionScope,
    signal: AbortSignal,
  ): Promise<BackendExecution> {
    signal.throwIfAborted();
    if (this.platform !== undefined && this.platform !== process.platform)
      throw Error("Wrong host platform");
    return BackendExecution.create({
      instanceId: scope.sandboxId,
      run: (frame, dispatch, signal) =>
        this.run(scope, frame, dispatch, signal),
    });
  }

  /** Execute a single call without storing session state on the backend. */
  abstract run(
    scope: SessionScope,
    frame: BackendFrame,
    dispatch: BackendDispatch,
    signal: AbortSignal,
  ): Promise<BackendReply>;
}
/** Use Seatbelt with read-only WebDAV service mounts by default and staged writes. */
export class MacOSSandboxBackend extends LocalBackend {
  readonly name: string = "macos";
  override readonly platform = "darwin";
  override readonly volumeMode: "webdav" | "fuse" | "sync";
  override readonly readOnlyFuse = true;
  readonly python: string;
  readonly runtimePaths: readonly string[];
  constructor(opts: LocalBackendOptions = {}) {
    checkOptions(opts, ["volumeMode", "python", "runtimePaths"]);
    super();
    this.volumeMode = opts.volumeMode ?? "webdav";
    if (!["sync", "fuse", "webdav"].includes(this.volumeMode))
      throw Error("Invalid volume mode");
    this.python = opts.python ?? "python3";
    const paths = opts.runtimePaths ?? [];
    if (
      !Array.isArray(paths) ||
      paths.length > 32 ||
      paths.some(
        (p) => typeof p !== "string" || !p.startsWith("/") || p === "/",
      )
    )
      throw Error("Expected absolute macOS runtime paths");
    this.runtimePaths = Object.freeze([...paths]);
  }
  async run(
    scope: SessionScope,
    frame: BackendFrame,
    dispatch: BackendDispatch,
    signal: AbortSignal,
  ) {
    return localPipe(frame).run(
      {
        ...frame,
        backend: "macos",
        python: this.python,
        runtimePaths: this.runtimePaths,
      },
      dispatch,
      signal,
    );
  }
}
/** Run through Bubblewrap. Service mounts default to FUSE, while the workspace stays staged. */
export class LinuxSandboxBackend extends LocalBackend {
  readonly name: string = "linux";
  override readonly platform = "linux";
  override readonly volumeMode: "sync" | "fuse";
  constructor(opts: { volumeMode?: "sync" | "fuse" } = {}) {
    checkOptions(opts, ["volumeMode"]);
    super();
    this.volumeMode = opts.volumeMode ?? "fuse";
    if (!["sync", "fuse"].includes(this.volumeMode))
      throw Error("Invalid volume mode");
  }
  async run(
    scope: SessionScope,
    frame: BackendFrame,
    dispatch: BackendDispatch,
    signal: AbortSignal,
  ) {
    return localPipe(frame).run(
      { ...frame, backend: "linux" },
      dispatch,
      signal,
    );
  }
}
/** Run the SDK execution module inside WSL2 via wsl.exe and wslpath. */
export class WSLBackend extends SandboxBackend {
  readonly name: string = "wsl";
  override readonly volumeMode: "sync" | "fuse";
  readonly distribution?: string;
  constructor(
    opts: { distribution?: string; volumeMode?: "sync" | "fuse" } = {},
  ) {
    super();
    checkOptions(opts, ["volumeMode", "distribution"]);
    const { distribution, volumeMode = "fuse" } = opts;
    if (
      distribution !== undefined &&
      (typeof distribution !== "string" ||
        !/^[A-Za-z0-9][A-Za-z0-9_. -]{0,127}$/.test(distribution) ||
        distribution.endsWith(" "))
    )
      throw Error("Invalid WSL distribution");
    if (!["sync", "fuse"].includes(volumeMode))
      throw Error("Invalid volume mode");
    this.volumeMode = volumeMode;
    this.distribution = distribution;
  }
  async open(scope: SessionScope): Promise<BackendExecution> {
    if (process.platform !== "win32" || !process.env.SystemRoot)
      throw Error("WSLBackend requires a Windows host");
    const argv = [join(process.env.SystemRoot, "System32", "wsl.exe")];
    if (this.distribution) argv.push("--distribution", this.distribution);
    argv.push(
      "--cd",
      "/",
      "--exec",
      "/bin/sh",
      "-c",
      'grep -qi microsoft-standard /proc/sys/kernel/osrelease || exit 1; exec node "$(wslpath -u "$1")"',
      "sdk",
      worker[1],
    );
    return BackendExecution.create({
      instanceId: scope.sandboxId,
      run: (cfg, dispatch, signal) =>
        executeProcess(argv, { ...cfg, backend: "linux" }, dispatch, signal, {
          stopOnEof: true,
        }),
    });
  }
}

function windowsOptions(mode: string, live: string, python?: string) {
  if (mode !== live && mode !== "sync") throw Error("Invalid volume mode");
  if (
    python !== undefined &&
    (typeof python !== "string" || !python || python.includes("\0"))
  )
    throw Error("Invalid Python executable");
}

function windowsExecution(
  backend: ProjFSBackend | WinFspBackend,
  scope: SessionScope,
  driver: "projfs" | "winfsp",
): BackendExecution {
  if (process.platform !== "win32")
    throw Error(backend.constructor.name + " requires a Windows host");
  return BackendExecution.create({
    instanceId: scope.sandboxId,
    run: (cfg, dispatch, signal) =>
      executeProcess(
        worker,
        { ...cfg, backend: driver, python: backend.python },
        dispatch,
        signal,
        { stopOnEof: true },
      ),
  });
}

/** Run in Windows AppContainer with read-only ProjFS service volumes and staged writes. */
export class ProjFSBackend extends SandboxBackend {
  readonly name: string = "projfs";
  override readonly supportsCommands = false;
  override readonly volumeMode: "sync" | "projfs";
  readonly python?: string;
  constructor(opts: { volumeMode?: "sync" | "projfs"; python?: string } = {}) {
    super();
    checkOptions(opts, ["volumeMode", "python"]);
    const { volumeMode = "projfs", python } = opts;
    windowsOptions(volumeMode, "projfs", python);
    this.volumeMode = volumeMode;
    this.python = python;
  }
  async open(scope: SessionScope): Promise<BackendExecution> {
    return windowsExecution(this, scope, "projfs");
  }
}

/** Run native Windows programs in AppContainer with WinFsp service mounts. */
export class WinFspBackend extends SandboxBackend {
  readonly name: string = "winfsp";
  override readonly supportsCommands = false;
  override readonly volumeMode: "sync" | "fuse";
  readonly python?: string;
  constructor(opts: { volumeMode?: "sync" | "fuse"; python?: string } = {}) {
    super();
    checkOptions(opts, ["volumeMode", "python"]);
    const { volumeMode = "fuse", python } = opts;
    windowsOptions(volumeMode, "fuse", python);
    this.volumeMode = volumeMode;
    this.python = python;
  }
  async open(scope: SessionScope): Promise<BackendExecution> {
    return windowsExecution(this, scope, "winfsp");
  }
}

/** Use a preloaded local container image with no network or host command callbacks. */
export class DockerSandboxBackend extends SandboxBackend {
  readonly name: string = "docker";
  override readonly volumeMode = "sync";
  override readonly supportsCommands = false;
  readonly lifecycle: "execution" | "session";
  constructor(
    readonly image: string,
    options: { lifecycle?: "execution" | "session" } = {},
  ) {
    super();
    checkOptions(options, ["lifecycle"]);
    this.lifecycle =
      options.lifecycle === undefined ? "execution" : options.lifecycle;
    if (!["execution", "session"].includes(this.lifecycle))
      throw Error("Invalid Docker lifecycle");
    if (
      typeof image !== "string" ||
      !/^[a-zA-Z0-9][a-zA-Z0-9./_:@-]+$/.test(image)
    )
      throw Error("Invalid image");
  }
  async open(scope: SessionScope): Promise<BackendExecution> {
    const session =
      this.lifecycle === "session"
        ? new ExecutionPipe([...worker, "--docker-session"], {
            persistent: true,
          })
        : undefined;
    return BackendExecution.create({
      instanceId: scope.sandboxId,
      run: (cfg, dispatch, signal) =>
        (session ?? localPipe(cfg)).run(
          { ...cfg, backend: "docker", image: this.image },
          dispatch,
          signal,
        ),
      async close() {
        await session?.close();
      },
    });
  }
}
/** Select Seatbelt on macOS, Bubblewrap on Linux or WSL2 on Windows. */
export function localBackend(
  options: LocalBackendOptions & { distribution?: string } = {},
): SandboxBackend {
  const platform = localPlatform();
  if (platform === "macos") return new MacOSSandboxBackend(options);
  const { volumeMode } = options;
  if (volumeMode === "webdav") throw Error("WebDAV requires macOS");
  return platform === "linux"
    ? new LinuxSandboxBackend({ ...options, volumeMode })
    : new WSLBackend({ ...options, volumeMode });
}
/** Connect to an already provisioned Linux guest over SSH. The caller owns the VM lifecycle. */
export class MicroVMBackend extends SandboxBackend {
  readonly name: string = "microvm";
  override readonly volumeMode: "sync" | "fuse";
  private argv: string[];
  constructor(
    host: string,
    opts: {
      identityFile?: string;
      port?: number;
      ssh?: string;
      volumeMode?: "sync" | "fuse";
    } = {},
  ) {
    super();
    checkOptions(opts, ["identityFile", "port", "ssh", "volumeMode"]);
    const { port, ssh = "ssh", identityFile } = opts;
    if (
      typeof host !== "string" ||
      !/^[a-zA-Z0-9][a-zA-Z0-9._@:-]*$/.test(host) ||
      (port !== undefined &&
        (!Number.isInteger(port) || port < 1 || port > 65535))
    )
      throw Error("Invalid SSH destination");
    this.volumeMode = opts.volumeMode ?? "sync";
    if (!["sync", "fuse"].includes(this.volumeMode))
      throw Error("Invalid volume mode");
    this.argv = [
      ssh,
      "-T",
      "-o",
      "BatchMode=yes",
      "-o",
      "StrictHostKeyChecking=yes",
      "-o",
      "ForwardAgent=no",
      ...(port !== undefined ? ["-p", String(port)] : []),
      ...(identityFile ? ["-i", identityFile] : []),
      host,
    ];
  }
  async open(
    scope: SessionScope,
    signal: AbortSignal,
  ): Promise<BackendExecution> {
    const program = await prepareGuest(async (command, payload, deadline) => {
      const pending = exec(this.argv[0], [...this.argv.slice(1), command], {
        encoding: "utf8",
        maxBuffer: 8192,
        signal: deadline,
        timeout: 120000,
      });
      pending.child.stdin?.on("error", () => {});
      pending.child.stdin?.end(payload);
      try {
        return (await pending).stdout;
      } catch {
        deadline.throwIfAborted();
        throw Error("SSH guest module preparation failed");
      }
    }, signal);
    return BackendExecution.create({
      instanceId: scope.sandboxId,
      run: (cfg, dispatch, signal) =>
        executeProcess(
          [...this.argv, program],
          { ...cfg, backend: "linux" },
          dispatch,
          signal,
        ),
    });
  }
}
const exec = promisify(execFile);
/** Provision a temporary environment with the AgentENV CLI. Only staged volumes are supported. */
export class AgentEnvBackend extends SandboxBackend {
  readonly name: string = "agentenv";
  override readonly supportsIncremental = false;
  override readonly supportsCommands = false;
  constructor(
    private template: string,
    private cli = "aenv",
  ) {
    super();
    if (
      typeof template !== "string" ||
      !/^[a-zA-Z0-9][a-zA-Z0-9_./:@-]*$/.test(template)
    )
      throw Error("Invalid template");
  }
  private async cmd(args: string[], signal?: AbortSignal) {
    const { stdout } = await exec(this.cli, args, {
      maxBuffer: 67108864,
      encoding: "utf8",
      timeout: 120000,
      signal,
    });
    return stdout.trim();
  }
  async open(
    scope: SessionScope,
    signal: AbortSignal,
  ): Promise<BackendExecution> {
    signal.throwIfAborted();
    // Finish allocation even on cancellation so we retain the ID for deletion.
    const vm = await this.cmd(["start", this.template, "--detach"]);
    if (!/^[a-zA-Z0-9][a-zA-Z0-9_-]*$/.test(vm))
      throw Error("Missing sandbox ID");
    // Detached starts may race envd. Never retry uploads or user commands.
    let program: string, temp: string;
    const ready = AbortSignal.any([signal, AbortSignal.timeout(30000)]);
    try {
      for (;;) {
        ready.throwIfAborted();
        try {
          temp = await this.cmd(
            [
              "exec",
              vm,
              "--",
              "/bin/sh",
              "-c",
              "printf '%s' \"${TMPDIR:-/tmp}\"",
            ],
            ready,
          );
          break;
        } catch {
          ready.throwIfAborted();
          await delay(250, undefined, { signal: ready });
        }
      }
      ready.throwIfAborted();
      // Remote transport paths are interpolated into a shell trap outside the sandbox.
      temp = temp.replace(/\/+$/, "");
      if (
        !/^(\/[\w.-]+)+$/.test(temp) ||
        temp.split("/").some((x) => x === "." || x === "..")
      )
        throw Error("Invalid AgentENV temporary directory");
      program = await prepareGuest(async (command, payload, deadline) => {
        const args = ["exec", vm, "--", "/bin/sh", "-c"];
        if (!payload) return await this.cmd([...args, command], deadline);
        const dest = temp + "/best-" + createSandboxId();
        const dir = await fs.mkdtemp(join(tmpdir(), "best-"));
        try {
          const source = join(dir, "worker");
          await fs.writeFile(source, payload, { mode: 0o600 });
          await this.cmd(["upload", vm, source, dest], deadline);
          return await this.cmd(
            [...args, `trap 'rm -f ${dest}' EXIT; ${command} < ${dest}`],
            deadline,
          );
        } finally {
          await fs.rm(dir, { recursive: true, force: true });
        }
      }, signal);
    } catch (error) {
      await this.cmd(["delete", vm]);
      throw error;
    }
    return BackendExecution.create({
      instanceId: vm,
      run: async (cfg, _, signal) => {
        const dest = temp + "/best-" + createSandboxId(),
          dir = await fs.mkdtemp(join(tmpdir(), "best-"));
        try {
          await fs.writeFile(
            join(dir, "input"),
            wire({ ...cfg, backend: "linux" }),
            { mode: 0o600 },
          );
          await this.cmd(["upload", vm, join(dir, "input"), dest], signal);
          const result = await this.cmd(
            [
              "exec",
              vm,
              "--",
              "/bin/sh",
              "-c",
              'trap "rm -f ' + dest + '" EXIT; ' + program + " < " + dest,
            ],
            signal,
          );
          return JSON.parse(result).result;
        } finally {
          await fs.rm(dir, { recursive: true, force: true });
        }
      },
      close: async () => {
        await this.cmd(["delete", vm]);
      },
    });
  }
}

export type CloudVM = {
  sandboxId: string;
  setTimeout(ms: number): Promise<unknown>;
  kill(): Promise<unknown>;
  commands: {
    run: (
      cmd: string,
      opts: {
        background: true;
        stdin: true;
        retainOutput: false;
        user: string;
        timeoutMs: number;
        onStdout: (s: string) => Promise<void>;
      },
    ) => Promise<{
      sendStdin(data: string): Promise<void>;
      wait(): Promise<unknown>;
      kill(): Promise<boolean>;
    }>;
  };
};
export type CloudBackendOptions = {
  template: string;
  apiKey: string;
  volumeMode?: "sync" | "fuse";
  idleSeconds?: number;
  maxInstances?: number;
  provider?: (opts: Record<string, unknown>) => Promise<CloudVM>;
};
type CubeBackendOptions = CloudBackendOptions & {
  endpoint: string;
  sandboxUrl: string;
};

// Cube authenticates guest RPC separately. Keep the extra header off the API transport.
async function cubeGuest(target: string) {
  const url = new URL(target);
  if (!["https:", "http:"].includes(url.protocol))
    throw Error("Invalid guest endpoint");
  const prefix = "/" + createSandboxId();
  let token = "";
  let health = 0;
  const server = createServer((req, res) => {
    if (!token || !req.url?.startsWith(prefix + "/")) {
      res.writeHead(403).end();
      return;
    }
    const send = url.protocol === "https:" ? httpsRequest : httpRequest;
    const proxy = send(
      {
        hostname: url.hostname,
        port: url.port || undefined,
        path: url.pathname.replace(/\/$/, "") + req.url.slice(prefix.length),
        method: req.method,
        headers: {
          ...req.headers,
          host: url.host,
          "e2b-traffic-access-token": token,
        },
      },
      (r) => {
        if (req.url === prefix + "/health") health = r.statusCode ?? 502;
        res.writeHead(r.statusCode ?? 502, r.headers);
        r.pipe(res);
      },
    );
    proxy.on("error", () => res.destroy());
    req.pipe(proxy);
  });
  server.listen(0, "127.0.0.1");
  await once(server, "listening");
  const address = server.address();
  if (!address || typeof address === "string")
    throw Error("Guest relay unavailable");
  server.unref();
  return {
    url: "http://127.0.0.1:" + address.port + prefix,
    async ready(vm: import("e2b").Sandbox, signal: AbortSignal) {
      token = vm.trafficAccessToken!;
      const limit = AbortSignal.any([signal, AbortSignal.timeout(10000)]);
      while (!limit.aborted) {
        health = 0;
        try {
          if (await vm.isRunning({ requestTimeoutMs: 2000, signal: limit }))
            return;
        } catch {
          if (health && ![502, 503, 504].includes(health))
            throw Error("Cube guest health check rejected");
        }
        await delay(250, undefined, { signal: limit }).catch(() => {});
      }
      signal.throwIfAborted();
      throw Error("Cube guest readiness timed out");
    },
    close() {
      server.closeAllConnections();
      server.close();
    },
  };
}
/** Lease one cloud VM per session. Idle reuse is opt-in and keyed by the identity namespace. */
export class E2BSandboxBackend extends SandboxBackend {
  readonly name: string = "e2b";
  override readonly volumeMode: "sync" | "fuse";
  private idle = new Map<string, { vm: CloudVM; timer: NodeJS.Timeout }>();
  private leased = 0;
  private max: number;
  private ttl: number;
  readonly #options: CloudBackendOptions;
  constructor(options: CloudBackendOptions) {
    super();
    this.#options = { ...options };
    this.max = options.maxInstances ?? 4;
    this.ttl = options.idleSeconds ?? 0;
    this.volumeMode = options.volumeMode ?? "sync";
    if (
      !options.apiKey ||
      !options.template ||
      !Number.isInteger(this.ttl) ||
      this.ttl < 0 ||
      this.ttl > 600 ||
      !Number.isInteger(this.max) ||
      this.max < 1 ||
      this.max > 128 ||
      !["fuse", "sync"].includes(this.volumeMode)
    )
      throw Error("Invalid cloud configuration");
  }
  private async allocate(signal: AbortSignal) {
    const { apiKey, template, provider } = this.#options;
    const cube =
      this instanceof CubeSandboxBackend
        ? (this.#options as CubeBackendOptions)
        : null;
    const opts = {
      apiKey,
      secure: true,
      allowInternetAccess: false,
      timeoutMs: 300000,
      // Cube issues a traffic token only for private guest ingress.
      ...(cube
        ? {
            apiUrl: cube.endpoint,
            sandboxUrl: cube.sandboxUrl,
            network: { allowPublicTraffic: false },
          }
        : {}),
    };
    if (provider) return provider({ ...opts, template });
    const { Sandbox } = await import("e2b");
    const relay = cube ? await cubeGuest(cube.sandboxUrl) : null;
    try {
      const vm = await Sandbox.create(template, {
        ...opts,
        ...(relay
          ? { sandboxUrl: relay.url, httpVersion: "1.1" as const }
          : {}),
      });
      if (relay) {
        if (!vm.trafficAccessToken) {
          await vm.kill();
          throw Error("Cube traffic authentication required");
        }
        try {
          await relay.ready(vm, signal);
          signal.throwIfAborted();
        } catch (error) {
          await vm.kill();
          throw error;
        }
      }
      return {
        sandboxId: vm.sandboxId,
        commands: vm.commands,
        setTimeout: (ms: number) => vm.setTimeout(ms),
        kill: async () => {
          try {
            await vm.kill();
          } finally {
            relay?.close();
          }
        },
      } satisfies CloudVM;
    } catch (e) {
      relay?.close();
      throw e;
    }
  }
  async open(
    scope: SessionScope,
    signal: AbortSignal,
  ): Promise<BackendExecution> {
    // Compare the values across Sandbox objects without delimiter collisions.
    const key = JSON.stringify([scope.identity.key, scope.identity.version]),
      found = this.idle.get(key);
    let vm: CloudVM;
    if (found) {
      this.idle.delete(key);
      clearTimeout(found.timer);
      vm = found.vm;
    } else {
      if (this.leased >= this.max && this.idle.size)
        await this.discard(this.idle.keys().next().value!);
      if (this.leased >= this.max) throw Error("Instance capacity exhausted");
      this.leased++;
      try {
        vm = await this.allocate(signal);
      } catch (e) {
        this.leased--;
        throw e;
      }
    }
    let program: string;
    try {
      // Allow for setup even when the idle lease was very short.
      if (found) await vm.setTimeout(180000);
      program = await prepareCloud(vm, signal);
    } catch (error) {
      try {
        await vm.kill();
      } finally {
        this.leased--;
      }
      throw error;
    }
    let usable = !signal.aborted;
    return BackendExecution.create({
      instanceId: vm.sandboxId,
      run: async (cfg, dispatch, signal) => {
        if (!usable) {
          if (cfg.purgeCache) return { exitCode: 0, stdout: "", stderr: "" };
          throw Error("Instance retired");
        }
        let buf = "",
          result: BackendReply | undefined;
        try {
          const budget =
            cfg.timeout +
            2 * (cfg.limits?.transferSeconds ?? limitDefaults.transferSeconds) +
            10;
          await vm.setTimeout((budget + 60) * 1000);
          const command = await vm.commands.run(program, {
            background: true,
            stdin: true,
            user: "root",
            retainOutput: false,
            timeoutMs: budget * 1000,
            onStdout: async (chunk: string) => {
              buf += chunk;
              if (buf.length > 67108864) throw Error("Response exceeds limit");
              while (buf.includes("\n")) {
                const i = buf.indexOf("\n"),
                  frame = JSON.parse(buf.slice(0, i));
                buf = buf.slice(i + 1);
                if (frame.result) result = frame.result;
                else await command.sendStdin(await reply(dispatch, frame));
              }
            },
          });
          let stopping: Promise<unknown> | undefined;
          const abort = () => {
            stopping ??= command.kill().catch(() => {});
          };
          signal.addEventListener("abort", abort, { once: true });
          try {
            signal.throwIfAborted();
            await command.sendStdin(wire({ ...cfg, backend: "linux" }));
            await command.wait();
            signal.throwIfAborted();
            if (!result) throw Error("Missing runtime result");
            return result;
          } catch (error) {
            abort();
            throw error;
          } finally {
            signal.removeEventListener("abort", abort);
          }
        } catch (e) {
          usable = false;
          throw e;
        }
      },
      close: async () => {
        if (this.ttl && usable && !this.idle.has(key)) {
          try {
            await vm.setTimeout(this.ttl * 1000);
            // Another session can fill this identity's slot during renewal.
            if (!this.idle.has(key)) {
              const timer = setTimeout(() => {
                void this.discard(key).catch(() => {});
              }, this.ttl * 1000).unref();
              this.idle.set(key, { vm, timer });
              return;
            }
          } catch {
            // Failed renewals follow the same disposal path as surplus VMs.
          }
        }
        try {
          await vm.kill();
        } finally {
          this.leased--;
        }
      },
    });
  }
  private async discard(key: string) {
    const entry = this.idle.get(key);
    if (!entry) return;
    this.idle.delete(key);
    clearTimeout(entry.timer);
    try {
      await entry.vm.kill();
    } finally {
      this.leased--;
    }
  }
  override async close() {
    await Promise.all([...this.idle.keys()].map((k) => this.discard(k)));
  }
}
/** Use an E2B-compatible control plane and a separately authenticated guest endpoint. */
export class CubeSandboxBackend extends E2BSandboxBackend {
  override readonly name: string = "cube";
  constructor(options: CubeBackendOptions) {
    for (const url of [options.endpoint, options.sandboxUrl]) {
      const value = new URL(url);
      if (
        !["https:", "http:"].includes(value.protocol) ||
        value.username ||
        value.password ||
        value.search ||
        value.hash
      )
        throw Error("Invalid Cube endpoint");
    }
    super({
      ...options,
      volumeMode: options.volumeMode ?? "fuse",
    } as CubeBackendOptions);
  }
}
