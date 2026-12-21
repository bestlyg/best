import { importPeer } from "./optional.mjs";
import { limitDefaults } from "./limits.mjs";
import { prepareCloud } from "./guest.mjs";
import { setTimeout as delay } from "node:timers/promises";
import { createServer, request as httpRequest } from "node:http";
import { request as httpsRequest } from "node:https";
import { once } from "node:events";
import {
  createSandboxId,
  SandboxBackend,
  type SessionScope,
  type BackendReply,
  BackendExecution,
} from "./contracts.mjs";
import { wire, reply } from "./transport.mjs";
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
async function destroy(vm: Pick<CloudVM, "kill">) {
  for (let attempt = 0; ; attempt++) {
    try {
      await vm.kill();
      return;
    } catch (error) {
      const e = error as {
        status?: number;
        statusCode?: number;
        response?: { status?: number };
        name?: string;
        code?: string;
        cause?: { code?: string };
      };
      const status = e?.status ?? e?.statusCode ?? e?.response?.status;
      if (
        status === 404 ||
        e?.name === "NotFoundError" ||
        e?.name === "SandboxNotFoundError"
      )
        return;
      const transient = status
        ? [502, 503, 504].includes(status)
        : e?.name === "TimeoutError" ||
          [
            "ECONNRESET",
            "ETIMEDOUT",
            "ECONNREFUSED",
            "EPIPE",
            "UND_ERR_CONNECT_TIMEOUT",
          ].includes(e?.code ?? e?.cause?.code ?? "");
      if (!transient || attempt === 2) throw error;
      await delay(100 * 2 ** attempt);
    }
  }
}
export type CloudBackendOptions = {
  template: string;
  apiKey: string;
  volumeMode?: "sync" | "fuse";
  idleSeconds?: number;
  failureRetentionSeconds?: number;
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
  override readonly supportsProcess = true;
  override readonly supportsCommands = true;
  override readonly supportsIncremental = true;
  override readonly volumeMode: "sync" | "fuse";
  private idle = new Map<string, { vm: CloudVM; timer: NodeJS.Timeout }>();
  private leased = 0;
  private max: number;
  private ttl: number;
  private retention: number;
  private failedDeletes = new Map<
    string,
    Pick<CloudVM, "sandboxId" | "kill">
  >();
  private async remove(vm: Pick<CloudVM, "sandboxId" | "kill">) {
    try {
      await destroy(vm);
      this.failedDeletes.delete(vm.sandboxId);
    } catch (error) {
      this.failedDeletes.set(vm.sandboxId, vm);
      throw error;
    }
  }
  /** @internal */
  get usesDefaultProvider() {
    return !this.#options.provider;
  }
  readonly #options: CloudBackendOptions;
  constructor(options: CloudBackendOptions) {
    super();
    this.#options = { ...options };
    this.retention = options.failureRetentionSeconds ?? 0;
    this.max = options.maxInstances ?? 4;
    this.ttl = options.idleSeconds ?? 0;
    this.volumeMode = options.volumeMode ?? "sync";
    if (
      !Number.isInteger(this.retention) ||
      this.retention < 0 ||
      this.retention > 600 ||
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
    const { Sandbox } = await importPeer("e2b@2.67.1", () => import("e2b"));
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
          await this.remove(vm);
          throw Error("Cube traffic authentication required");
        }
        try {
          await relay.ready(vm, signal);
          signal.throwIfAborted();
        } catch (error) {
          await this.remove(vm);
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
  /** Claim only an idle lease of this exact identity and ID. Never allocate. */
  async openExisting(
    scope: SessionScope,
    instanceId: string,
    signal: AbortSignal = new AbortController().signal,
  ) {
    signal.throwIfAborted();
    const key = JSON.stringify([scope.identity.key, scope.identity.version]);
    if (!instanceId || this.idle.get(key)?.vm.sandboxId !== instanceId)
      throw Error("Instance unavailable");
    return this.open(scope, signal);
  }
  override async open(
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
      if (this.failedDeletes.size)
        throw Error(
          "Cloud cleanup pending. Close the backend before allocating more instances",
        );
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
        await this.remove(vm);
      } finally {
        this.leased--;
      }
      throw error;
    }
    let usable = !signal.aborted,
      failed = false;
    const handle = BackendExecution.create({
      instanceId: vm.sandboxId,
      run: async (cfg, dispatch, signal) => {
        if (!usable) {
          if (cfg.purgeCache) return { exitCode: 0, stdout: "", stderr: "" };
          throw Error("Instance retired");
        }
        const parts: string[] = [];
        let size = 0,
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
              let start = 0;
              while (start < chunk.length) {
                if (result !== undefined)
                  throw Error("Unexpected data after cloud result");
                const end = chunk.indexOf("\n", start);
                const part = chunk.slice(start, end < 0 ? undefined : end);
                size += Buffer.byteLength(part);
                if (size > 64 * 1024 * 1024)
                  throw Error("Response exceeds limit");
                parts.push(part);
                if (end < 0) return;
                let frame;
                try {
                  frame = JSON.parse(parts.join(""));
                } catch {
                  throw Error("Invalid cloud frame");
                }
                parts.length = 0;
                size = 0;
                start = end + 1;
                if (!frame || typeof frame !== "object" || Array.isArray(frame))
                  throw Error("Invalid cloud frame");
                if (Object.hasOwn(frame, "result")) {
                  if (
                    Object.keys(frame).length !== 1 ||
                    !frame.result ||
                    typeof frame.result !== "object" ||
                    Array.isArray(frame.result)
                  )
                    throw Error("Invalid cloud result");
                  result = frame.result;
                } else if (typeof frame.op === "string") {
                  await command.sendStdin(await reply(dispatch, frame));
                } else throw Error("Invalid cloud callback");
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
            if (!cfg.purgeCache) failed = !!result.exitCode;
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
        const debug = failed && this.retention;
        const slot = debug ? "debug:" + createSandboxId() : key;
        const seconds = debug || this.ttl;
        if (seconds && usable && !this.idle.has(slot)) {
          try {
            await vm.setTimeout(seconds * 1000);
            // Another session can fill this identity's slot during renewal.
            if (usable && !this.idle.has(slot)) {
              const timer = setTimeout(() => {
                void this.discard(slot).catch(() => {});
              }, seconds * 1000).unref();
              this.idle.set(slot, { vm, timer });
              return;
            }
          } catch {
            // Failed renewals follow the same disposal path as surplus VMs.
          }
        }
        try {
          await this.remove(vm);
        } finally {
          this.leased--;
        }
      },
    });
    handle.retire = () => {
      usable = false;
    };
    return handle;
  }
  private async discard(key: string) {
    const entry = this.idle.get(key);
    if (!entry) return;
    this.idle.delete(key);
    clearTimeout(entry.timer);
    try {
      await this.remove(entry.vm);
    } finally {
      this.leased--;
    }
  }
  override async close() {
    const results = await Promise.allSettled([
      ...Array.from(this.failedDeletes.values(), (vm) => this.remove(vm)),
      ...Array.from(this.idle.keys(), (k) => this.discard(k)),
    ]);
    for (const result of results)
      if (result.status === "rejected") throw result.reason;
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
