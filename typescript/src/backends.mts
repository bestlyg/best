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
  id,
  type SandboxBackend,
  type SessionScope,
  type Frame,
  type Reply,
  type Dispatch,
  type Execution,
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
async function reply(dispatch: Dispatch, msg: Record<string, unknown>) {
  try {
    const data = wire({ value: (await dispatch(msg)) ?? null });
    if (Buffer.byteLength(data) < 4194304) return data;
  } catch {}
  return '{"error":true}\n';
}
async function invoke(
  argv: string[],
  config: Frame & {
    backend: string;
    image?: string;
    python?: string;
    webdav?: boolean;
  },
  dispatch: Dispatch,
  signal: AbortSignal,
  stopOnEof = false,
) {
  signal.throwIfAborted();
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
  const abort = () => {
    if (stopOnEof) child.stdin.end();
    else child.kill("SIGTERM");
    setTimeout(() => child.kill("SIGKILL"), 4000).unref();
  };
  signal.addEventListener("abort", abort, { once: true });
  try {
    child.stdin.write(wire(config));
    let result: Reply | undefined;
    for await (const line of lines) {
      if (line.length > 67108864) throw Error("Response limit");
      const msg = JSON.parse(line);
      if (msg.result) {
        result = msg.result;
        break;
      }
      child.stdin.write(await reply(dispatch, msg));
    }
    const code = await closed;
    signal.throwIfAborted();
    if (code || !result) throw Error("Runtime failed: " + error.slice(0, 300));
    return result;
  } finally {
    signal.removeEventListener("abort", abort);
    if (child.exitCode === null && !child.signalCode) child.kill();
    await closed.catch(() => {});
  }
}
export type LocalOptions = {
  volumeMode?: "sync" | "fuse" | "webdav";
  python?: string;
};
abstract class Local implements SandboxBackend {
  abstract readonly name: string;
  readonly volumeMode: "sync" | "fuse" | "webdav";
  readonly python: string;
  readonly image?: string;
  constructor(opts: LocalOptions = {}) {
    this.volumeMode = opts.volumeMode ?? "sync";
    this.python =
      opts.python ?? (process.platform === "win32" ? "python" : "python3");
    if (
      !["sync", "fuse"].includes(this.volumeMode) &&
      !(this.volumeMode === "webdav" && this instanceof MacOSSandboxBackend)
    )
      throw Error("Invalid volume mode");
  }
  async open(scope: SessionScope): Promise<Execution> {
    if (
      this.name !== "docker" &&
      this.name !== (process.platform === "darwin" ? "macos" : process.platform)
    )
      throw Error("Wrong host platform");
    return {
      instanceId: scope.sandboxId,
      run: (cfg, dispatch, signal) =>
        invoke(
          [runner()],
          {
            ...cfg,
            backend: this.name,
            ...(this.volumeMode === "webdav" && cfg.live.length
              ? { webdav: true }
              : {}),
            image: this.image,
            python: this.python,
          },
          dispatch,
          signal,
        ),
      async close() {},
    };
  }
}
/** Use Seatbelt with read-only WebDAV service mounts by default and staged writes. */
export class MacOSSandboxBackend extends Local {
  readonly name = "macos";
  constructor(opts: LocalOptions = {}) {
    super({ ...opts, volumeMode: opts.volumeMode ?? "webdav" });
  }
}
/** Run through Bubblewrap. Service mounts default to FUSE, while the workspace stays staged. */
export class LinuxSandboxBackend extends Local {
  readonly name = "linux";
  declare readonly volumeMode: "sync" | "fuse";
  constructor(opts: { volumeMode?: "sync" | "fuse"; python?: string } = {}) {
    super({ ...opts, volumeMode: opts.volumeMode ?? "fuse" });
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
  async open(scope: SessionScope): Promise<Execution> {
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
): Execution {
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
    const { volumeMode = "projfs", python } = opts;
    windowsOptions(volumeMode, "projfs", python);
    this.volumeMode = volumeMode;
    this.python = python;
  }
  async open(scope: SessionScope): Promise<Execution> {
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
    const { volumeMode = "fuse", python } = opts;
    windowsOptions(volumeMode, "fuse", python);
    this.volumeMode = volumeMode;
    this.python = python;
  }
  async open(scope: SessionScope): Promise<Execution> {
    return windowsExecution(this, scope);
  }
}

/** Use a preloaded local container image with no network or host command callbacks. */
export class DockerSandboxBackend extends Local {
  readonly name = "docker";
  declare readonly volumeMode: "sync";
  readonly supportsCommands = false;
  constructor(
    override readonly image: string,
    opts: Pick<LocalOptions, "python"> = {},
  ) {
    super(opts);
    if (
      typeof image !== "string" ||
      !/^[a-zA-Z0-9][a-zA-Z0-9./_:@-]+$/.test(image)
    )
      throw Error("Invalid image");
  }
}
/** Select the platform backend. Windows uses WSL2 unless a Docker image is specified. */
export function localBackend(
  options: LocalOptions & { image?: string; distribution?: string } = {},
): SandboxBackend {
  if (process.platform === "darwin") return new MacOSSandboxBackend(options);
  const { volumeMode } = options;
  if (volumeMode === "webdav") throw Error("WebDAV requires macOS");
  if (process.platform === "linux")
    return new LinuxSandboxBackend({ ...options, volumeMode });
  if (process.platform === "win32") {
    if (options.image !== undefined) {
      if (
        options.distribution !== undefined ||
        options.volumeMode !== undefined
      )
        throw Error("Docker does not accept WSL options");
      return new DockerSandboxBackend(options.image, options);
    }
    if (options.python !== undefined)
      throw Error("WSL uses the guest interpreter");
    return new WSLBackend({ ...options, volumeMode });
  }
  throw Error("Unsupported host platform");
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
  async open(scope: SessionScope): Promise<Execution> {
    return {
      instanceId: scope.sandboxId,
      run: (cfg, dispatch, signal) =>
        invoke(
          [...this.argv, guest],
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
  async open(scope: SessionScope, signal: AbortSignal): Promise<Execution> {
    signal.throwIfAborted();
    // Finish allocation even on cancellation so we retain the ID for deletion.
    const vm = await this.cmd(["start", this.template, "--detach"]);
    if (!/^[a-zA-Z0-9][a-zA-Z0-9_-]*$/.test(vm))
      throw Error("Missing sandbox ID");
    // Detached starts may race envd. Never retry uploads or user commands.
    const ready = AbortSignal.any([signal, AbortSignal.timeout(30000)]);
    try {
      for (;;) {
        ready.throwIfAborted();
        try {
          await this.cmd(["exec", vm, "--", "/bin/true"], ready);
          break;
        } catch {
          ready.throwIfAborted();
          await delay(250, undefined, { signal: ready });
        }
      }
      ready.throwIfAborted();
    } catch (error) {
      await this.cmd(["delete", vm]);
      throw error;
    }
    return {
      instanceId: vm,
      run: async (cfg, _, signal) => {
        const dest = "/tmp/best-" + id(),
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
              'trap "rm -f ' + dest + '" EXIT; ' + guest + " < " + dest,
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
export type CloudOptions = {
  template: string;
  apiKey: string;
  volumeMode?: "sync" | "fuse";
  idleSeconds?: number;
  maxInstances?: number;
  provider?: (opts: Record<string, unknown>) => Promise<CloudVM>;
};
type CubeOptions = CloudOptions & { endpoint: string; sandboxUrl: string };

// Cube authenticates guest RPC separately. Keep the extra header off the API transport.
async function cubeGuest(target: string) {
  const url = new URL(target);
  if (!["https:", "http:"].includes(url.protocol))
    throw Error("Invalid guest endpoint");
  const prefix = "/" + id();
  let token = "";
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
    setToken(t: string) {
      token = t;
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
  readonly #options: CloudOptions;
  constructor(options: CloudOptions) {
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
  private async allocate() {
    const { apiKey, template, provider } = this.#options;
    const cube = this.name === "cube" ? (this.#options as CubeOptions) : null;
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
        relay.setToken(vm.trafficAccessToken);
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
  async open(scope: SessionScope, signal: AbortSignal): Promise<Execution> {
    const key = scope.storage.root,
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
        vm = await this.allocate();
      } catch (e) {
        this.leased--;
        throw e;
      }
    }
    let usable = !signal.aborted;
    return {
      instanceId: vm.sandboxId,
      run: async (cfg, dispatch, signal) => {
        if (!usable) throw Error("Instance retired");
        let buf = "",
          result: Reply | undefined;
        try {
          await vm.setTimeout((cfg.timeout + 60) * 1000);
          const command = await vm.commands.run(guest, {
            background: true,
            stdin: true,
            user: "root",
            retainOutput: false,
            timeoutMs: (cfg.timeout + 10) * 1000,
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
          const abort = () => {
            void command.kill().catch(() => {});
          };
          signal.addEventListener("abort", abort, { once: true });
          try {
            signal.throwIfAborted();
            await command.sendStdin(wire({ ...cfg, backend: "linux" }));
            await command.wait();
            if (!result) throw Error("Missing runtime result");
            return result;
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
  constructor(options: CubeOptions) {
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
    } as CubeOptions);
  }
}
