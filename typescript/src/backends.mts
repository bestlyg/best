import { limitDefaults } from "./limits.mjs";
import { prepareCloud, prepareGuest } from "./guest.mjs";
import { checkOptions, localPlatform } from "./options.mjs";
import { spawn, execFile } from "node:child_process";
import { promisify } from "node:util";
import { setTimeout as delay } from "node:timers/promises";
import { existsSync, promises as fs } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { createServer, request as httpRequest } from "node:http";
import { request as httpsRequest } from "node:https";
import { once } from "node:events";
import { createInterface } from "node:readline";
import {
  createSandboxId,
  type SandboxBackend,
  type SessionScope,
  type RunnerFrame,
  type RunnerReply,
  type RunnerDispatch,
  type BackendExecution,
} from "./contracts.mjs";
const guest = "best-sandbox-runner";
function runner() {
  const exe = guest + (process.platform === "win32" ? ".exe" : "");
  const path = fileURLToPath(
    new URL(
      `../runtime/${process.platform}-${process.arch}/${exe}`,
      import.meta.url,
    ),
  );
  if (!existsSync(path))
    throw Error(
      `Missing native runner for ${process.platform}-${process.arch}. Install a package for this platform.`,
    );
  return path;
}
const wire = (v: unknown) => JSON.stringify(v) + "\n";
async function reply(dispatch: RunnerDispatch, msg: Record<string, unknown>) {
  try {
    const data = wire({ value: (await dispatch(msg)) ?? null });
    if (Buffer.byteLength(data) < 4194304) return data;
  } catch {}
  return '{"error":true}\n';
}
// A persistent pipe belongs to one serialized session. Never retry a command
// when the connection closes before its result arrives.
function runnerPipe(argv: string[], persistent = false, stopOnEof = false) {
  let pipe: ReturnType<typeof connect> | undefined;
  function connect() {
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
      if (!stopOnEof && !persistent) child.kill("SIGTERM");
      // A Runner blocked on a callback needs EOF to unwind and drop its view.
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
  async function close(check = true) {
    const active = pipe;
    pipe = undefined;
    if (active) {
      if (active.child.exitCode === null && !active.child.signalCode)
        active.stop();
      const status = await active.closed.catch(() => null);
      if (check && persistent && status !== 0)
        throw Error("Docker session cleanup could not be confirmed");
    }
  }
  async function run(
    config: RunnerFrame & {
      backend: string;
      image?: string;
      python?: string;
    },
    dispatch: RunnerDispatch,
    signal: AbortSignal,
  ): Promise<RunnerReply> {
    signal.throwIfAborted();
    const current = (pipe ??= connect());
    const { child, closed, iterator, stop } = current;
    signal.addEventListener("abort", stop, { once: true });
    let keep = false;
    try {
      child.stdin.write(wire(config));
      for (;;) {
        const { value: line, done } = await iterator.next();
        if (done) break;
        if (line.length > 67108864) throw Error("Response limit");
        const msg = JSON.parse(line);
        if (msg.result) {
          if (!persistent && (await closed)) break;
          signal.throwIfAborted();
          keep = persistent;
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
      if (!keep) await close(false);
    }
  }
  return { run, close };
}
async function invoke(
  argv: string[],
  config: RunnerFrame & {
    backend: string;
    image?: string;
    python?: string;
  },
  dispatch: RunnerDispatch,
  signal: AbortSignal,
  stopOnEof = false,
) {
  return runnerPipe(argv, false, stopOnEof).run(config, dispatch, signal);
}
export type LocalBackendOptions = {
  volumeMode?: "sync" | "fuse" | "webdav";
  python?: string;
  runtimePaths?: readonly string[];
};
function localPipe(cfg: RunnerFrame) {
  const bind = Object.values(cfg.mounts).some((m) => m.mode === "bind");
  return runnerPipe([runner(), ...(bind ? ["--local-bind"] : [])]);
}

abstract class BaseLocalBackend implements SandboxBackend {
  abstract readonly name: string;
  readonly volumeMode: "sync" | "fuse" | "webdav";
  constructor(volumeMode: "sync" | "fuse" | "webdav" = "sync") {
    this.volumeMode = volumeMode;
    if (
      !["sync", "fuse"].includes(this.volumeMode) &&
      !(this.volumeMode === "webdav" && this instanceof MacOSSandboxBackend)
    )
      throw Error("Invalid volume mode");
  }
  async open(scope: SessionScope): Promise<BackendExecution> {
    if (
      this.name !== (process.platform === "darwin" ? "macos" : process.platform)
    )
      throw Error("Wrong host platform");
    return {
      instanceId: scope.sandboxId,
      run: (cfg, dispatch, signal) =>
        localPipe(cfg).run(
          {
            ...cfg,
            backend: this.name,
            ...(this instanceof MacOSSandboxBackend
              ? { python: this.python, runtimePaths: this.runtimePaths }
              : {}),
          },
          dispatch,
          signal,
        ),
      async close() {},
    };
  }
}
/** Use Seatbelt with read-only WebDAV service mounts by default and staged writes. */
export class MacOSSandboxBackend extends BaseLocalBackend {
  readonly name = "macos";
  readonly readOnlyFuse = true;
  readonly python: string;
  readonly runtimePaths: readonly string[];
  constructor(opts: LocalBackendOptions = {}) {
    checkOptions(opts, ["volumeMode", "python", "runtimePaths"]);
    super(opts.volumeMode ?? "webdav");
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
}
/** Run through Bubblewrap. Service mounts default to FUSE, while the workspace stays staged. */
export class LinuxSandboxBackend extends BaseLocalBackend {
  readonly name = "linux";
  declare readonly volumeMode: "sync" | "fuse";
  constructor(opts: { volumeMode?: "sync" | "fuse" } = {}) {
    checkOptions(opts, ["volumeMode"]);
    super(opts.volumeMode ?? "fuse");
  }
}
/** Run the Linux worker in a WSL2 distribution via wsl.exe, without a shell. */
export class WSLBackend implements SandboxBackend {
  readonly name = "wsl";
  readonly volumeMode: "sync" | "fuse";
  readonly distribution?: string;
  constructor(
    opts: { distribution?: string; volumeMode?: "sync" | "fuse" } = {},
  ) {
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
      "/usr/local/bin/best-sandbox-runner",
      "--wsl2",
    );
    return {
      instanceId: scope.sandboxId,
      run: (cfg, dispatch, signal) =>
        invoke(argv, { ...cfg, backend: "linux" }, dispatch, signal, true),
      async close() {},
    };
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
): BackendExecution {
  if (process.platform !== "win32")
    throw Error(backend.constructor.name + " requires a Windows host");
  return {
    instanceId: scope.sandboxId,
    run: (cfg, dispatch, signal) =>
      invoke(
        [runner()],
        { ...cfg, backend: backend.name, python: backend.python },
        dispatch,
        signal,
        true,
      ),
    async close() {},
  };
}

/** Run in Windows AppContainer with read-only ProjFS service volumes and staged writes. */
export class ProjFSBackend implements SandboxBackend {
  readonly name = "projfs";
  readonly supportsCommands = false;
  readonly volumeMode: "sync" | "projfs";
  readonly python?: string;
  constructor(opts: { volumeMode?: "sync" | "projfs"; python?: string } = {}) {
    checkOptions(opts, ["volumeMode", "python"]);
    const { volumeMode = "projfs", python } = opts;
    windowsOptions(volumeMode, "projfs", python);
    this.volumeMode = volumeMode;
    this.python = python;
  }
  async open(scope: SessionScope): Promise<BackendExecution> {
    return windowsExecution(this, scope);
  }
}

/** Run native Windows programs in AppContainer with WinFsp service mounts. */
export class WinFspBackend implements SandboxBackend {
  readonly name = "winfsp";
  readonly supportsCommands = false;
  readonly volumeMode: "sync" | "fuse";
  readonly python?: string;
  constructor(opts: { volumeMode?: "sync" | "fuse"; python?: string } = {}) {
    checkOptions(opts, ["volumeMode", "python"]);
    const { volumeMode = "fuse", python } = opts;
    windowsOptions(volumeMode, "fuse", python);
    this.volumeMode = volumeMode;
    this.python = python;
  }
  async open(scope: SessionScope): Promise<BackendExecution> {
    return windowsExecution(this, scope);
  }
}

/** Use a preloaded local container image with no network or host command callbacks. */
export class DockerSandboxBackend implements SandboxBackend {
  readonly name = "docker";
  readonly volumeMode = "sync";
  readonly supportsCommands = false;
  readonly lifecycle: "execution" | "session";
  constructor(
    readonly image: string,
    options: { lifecycle?: "execution" | "session" } = {},
  ) {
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
        ? runnerPipe([runner(), "--docker-session"], true)
        : undefined;
    return {
      instanceId: scope.sandboxId,
      run: (cfg, dispatch, signal) =>
        (session ?? localPipe(cfg)).run(
          { ...cfg, backend: this.name, image: this.image },
          dispatch,
          signal,
        ),
      async close() {
        await session?.close();
      },
    };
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
export class MicroVMBackend implements SandboxBackend {
  readonly name = "microvm";
  readonly volumeMode: "sync" | "fuse";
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
        throw Error("SSH guest Runner preparation failed");
      }
    }, signal);
    return {
      instanceId: scope.sandboxId,
      run: (cfg, dispatch, signal) =>
        invoke(
          [...this.argv, program],
          { ...cfg, backend: "linux" },
          dispatch,
          signal,
        ),
      async close() {},
    };
  }
}
const exec = promisify(execFile);
/** Provision a temporary environment with the AgentENV CLI. Only staged volumes are supported. */
export class AgentEnvBackend implements SandboxBackend {
  readonly name = "agentenv";
  readonly supportsIncremental = false;
  readonly supportsCommands = false;
  constructor(
    private template: string,
    private cli = "aenv",
  ) {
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
          const source = join(dir, "runner");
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
    return {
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
    };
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
export class E2BSandboxBackend implements SandboxBackend {
  readonly name: string = "e2b";
  readonly volumeMode: "sync" | "fuse";
  private idle = new Map<string, { vm: CloudVM; timer: NodeJS.Timeout }>();
  private leased = 0;
  private max: number;
  private ttl: number;
  readonly #options: CloudBackendOptions;
  constructor(options: CloudBackendOptions) {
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
      this.name === "cube" ? (this.#options as CubeBackendOptions) : null;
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
    return {
      instanceId: vm.sandboxId,
      run: async (cfg, dispatch, signal) => {
        if (!usable) {
          if (cfg.purgeCache) return { exitCode: 0, stdout: "", stderr: "" };
          throw Error("Instance retired");
        }
        let buf = "",
          result: RunnerReply | undefined;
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
    };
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
  async close() {
    await Promise.all([...this.idle.keys()].map((k) => this.discard(k)));
  }
}
/** Use an E2B-compatible control plane and a separately authenticated guest endpoint. */
export class CubeSandboxBackend extends E2BSandboxBackend {
  override readonly name = "cube";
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
