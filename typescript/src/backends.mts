import { prepareGuest } from "./guest.mjs";
import { checkOptions, localPlatform } from "./options.mjs";
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import { setTimeout as delay } from "node:timers/promises";
import { promises as fs } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import {
  createSandboxId,
  SandboxBackend,
  type SessionScope,
  type BackendFrame,
  type BackendDispatch,
  BackendExecution,
} from "./contracts.mjs";
import { ExecutionPipe, executeProcess, wire } from "./transport.mjs";
export {
  ExecutionPipe,
  executeProcess,
  stageFiles,
  collectFiles,
} from "./transport.mjs";
export {
  type CloudVM,
  type CloudBackendOptions,
  E2BSandboxBackend,
  CubeSandboxBackend,
} from "./cloud.mjs";
const worker = [
  process.execPath,
  fileURLToPath(new URL("./execution.mjs", import.meta.url)),
];
export type LocalBackendOptions = {
  volumeMode?: "sync" | "fuse" | "webdav";
  python?: string;
  runtimePaths?: readonly string[];
};
function localPipe(cfg: BackendFrame) {
  const bind = Object.values(cfg.mounts).some((m) => m.mode === "bind");
  return new ExecutionPipe([...worker, ...(bind ? ["--local-bind"] : [])]);
}

/** Use Seatbelt with read-only WebDAV service mounts by default and staged writes. */
export class MacOSSandboxBackend extends SandboxBackend {
  readonly name: string = "macos";
  override readonly supportsProcess = true;
  override readonly supportsCommands = true;
  override readonly supportsIncremental = true;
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
  override async run(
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
export class LinuxSandboxBackend extends SandboxBackend {
  readonly name: string = "linux";
  override readonly supportsProcess = true;
  override readonly supportsCommands = true;
  override readonly supportsIncremental = true;
  override readonly platform = "linux";
  override readonly volumeMode: "sync" | "fuse";
  constructor(opts: { volumeMode?: "sync" | "fuse" } = {}) {
    checkOptions(opts, ["volumeMode"]);
    super();
    this.volumeMode = opts.volumeMode ?? "fuse";
    if (!["sync", "fuse"].includes(this.volumeMode))
      throw Error("Invalid volume mode");
  }
  override async run(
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
  override readonly supportsProcess = true;
  override readonly supportsCommands = true;
  override readonly supportsIncremental = true;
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
  override async open(scope: SessionScope): Promise<BackendExecution> {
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
  override readonly supportsIncremental = true;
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
  override async open(scope: SessionScope): Promise<BackendExecution> {
    return windowsExecution(this, scope, "projfs");
  }
}

/** Run native Windows programs in AppContainer with WinFsp service mounts. */
export class WinFspBackend extends SandboxBackend {
  readonly name: string = "winfsp";
  override readonly supportsIncremental = true;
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
  override async open(scope: SessionScope): Promise<BackendExecution> {
    return windowsExecution(this, scope, "winfsp");
  }
}

/** Use a preloaded local container image with no network or host command callbacks. */
export class DockerSandboxBackend extends SandboxBackend {
  readonly name: string = "docker";
  override readonly supportsProcess = true;
  override readonly supportsIncremental = true;
  override readonly volumeMode = "sync";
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
  override async open(scope: SessionScope): Promise<BackendExecution> {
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
  override readonly supportsProcess = true;
  override readonly supportsCommands = true;
  override readonly supportsIncremental = true;
  override readonly volumeMode: "sync" | "fuse";
  /** @internal */
  get sshCommand() {
    return this.argv[0];
  }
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
  override async open(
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
  /** @internal */
  get agentCommand() {
    return this.cli;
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
  override async open(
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
