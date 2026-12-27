import type { Context } from "@deepseek-ai/cordis";
import type { SandboxExecutionPolicy } from "@deepseek-ai/dsh-sandbox";
import {
  SubprocessExecutableNotFoundError,
  type SubprocessSpawnSpec,
  type SubprocessTerminalSpawnSpec,
} from "@deepseek-ai/dsh-subprocess";
import type { Session } from "./exec-host.js";
import type { SandboxHost } from "./host.js";

const kOriginal = Symbol.for("cordis.original");
const kWrapped = Symbol("best-sandbox.terminal-agent");

type TerminalShell = {
  readonly path: string;
  readonly args: readonly string[];
  readonly name: string;
};

type TerminalAgent = {
  id: string;
  session: Session;
  ctx: Context;
  [kWrapped]?: true;
};

type TerminalControllerTarget = Record<
  "environment" | "shells" | "create" | "openForAgent",
  (agent: TerminalAgent, ...rest: unknown[]) => unknown
>;

const sandboxConfine = {
  // The SDK has already applied the session policy around the guest.
  async confine(argv: readonly string[]) {
    return {
      argv: [...argv],
      enforcement: "partial" as const,
      denialSignatures: ["EACCES", "EPERM", "EROFS"],
      runnerFailureRules: [],
    };
  },
};

function createSandboxAgent(
  agent: TerminalAgent,
  host: SandboxHost,
): TerminalAgent {
  const id = agent.id;
  const onClose = () => {
    queueMicrotask(() => {
      void host.checkpointIdleTerminal(id).catch(() => {});
    });
  };
  const subprocess = {
    terminalEnvironment(signal?: AbortSignal) {
      signal?.throwIfAborted();
      return host.withSession(id, async (w) => {
        signal?.throwIfAborted();
        const guest = await host.guest(w);
        await guest.ready;
        return guest.terminalEnvironment(signal);
      });
    },
    resolveExecutable(
      command: string,
      env?: Readonly<Record<string, string>>,
      signal?: AbortSignal,
    ) {
      signal?.throwIfAborted();
      if (!command)
        return Promise.reject(
          new Error("best-sandbox: executable must be non-empty"),
        );
      return host.withSession(id, async (w) => {
        signal?.throwIfAborted();
        const guest = await host.guest(w);
        await guest.ready;
        return guest.which(command, env, signal);
      });
    },
    spawn(spec: SubprocessSpawnSpec) {
      spec.signal?.throwIfAborted();
      const pending = host.withSession(id, async (w) => {
        const guest = await host.guest(w);
        await guest.ready;
        return guest.exec(spec);
      });
      const done = pending.then(
        (h) => h.done,
        () => ({ exitCode: null, signal: "SIGKILL" as const }),
      );
      void done.catch(() => {});
      return {
        stdin: undefined,
        stdout: undefined,
        stderr: undefined,
        control: undefined,
        collected: {},
        done,
        terminate() {
          void pending.then(
            (h) => h.terminate(),
            () => {},
          );
        },
        async waitForExit(signal?: AbortSignal) {
          if (signal?.aborted) return false;
          let cancel: () => void;
          const abort = new Promise<boolean>((resolve) => {
            cancel = () => resolve(false);
            signal?.addEventListener("abort", cancel, { once: true });
          });
          try {
            return await Promise.race([done.then(() => true), abort]);
          } finally {
            signal?.removeEventListener("abort", cancel!);
          }
        },
      };
    },
    spawnTerminal(spec: SubprocessTerminalSpawnSpec) {
      spec.signal?.throwIfAborted();
      return host.withSession(id, async (w) => {
        spec.signal?.throwIfAborted();
        const guest = await host.guest(w);
        await guest.ready;
        return guest.terminal(spec, onClose);
      });
    },
  };
  const workingDirectory = {
    get(session: Session) {
      return host.knownCwd(session.id);
    },
    ensure(_agent: TerminalAgent, signal?: AbortSignal) {
      signal?.throwIfAborted();
      return host.withSession(id, async (w) => {
        signal?.throwIfAborted();
        const guest = await host.guest(w);
        await guest.ready;
        return w.cwd;
      });
    },
  };
  const ctxProxy = new Proxy(agent.ctx, {
    get(target, prop, receiver) {
      if (prop === "get") {
        return (name: string, ...rest: unknown[]) => {
          if (name === "subprocess") return subprocess;
          if (name === "workingDirectory") return workingDirectory;
          if (name === "sandbox") return sandboxConfine;
          return (target.get as (...args: unknown[]) => unknown).call(
            target,
            name,
            ...rest,
          );
        };
      }
      const value = Reflect.get(target, prop, receiver);
      return typeof value === "function" ? value.bind(target) : value;
    },
  });
  return new Proxy(agent, {
    get(target, prop, receiver) {
      if (prop === kWrapped) return true;
      if (prop === "ctx") return ctxProxy;
      const value = Reflect.get(target, prop, receiver);
      return typeof value === "function" ? value.bind(target) : value;
    },
  });
}

async function sandboxShells(
  host: SandboxHost,
  id: string,
  signal?: AbortSignal,
): Promise<TerminalShell[]> {
  signal?.throwIfAborted();
  return host.withSession(id, async (w) => {
    signal?.throwIfAborted();
    const guest = await host.guest(w);
    await guest.ready;
    const env = await guest.terminalEnvironment(signal);
    const candidates = [
      env.defaultShell ?? "/bin/bash",
      "/bin/bash",
      "bash",
      "/bin/sh",
    ];
    const found = new Map<string, TerminalShell>();
    for (const candidate of candidates) {
      try {
        const resolved = await guest.which(candidate, undefined, signal);
        const name = resolved.slice(resolved.lastIndexOf("/") + 1);
        const key = name.toLowerCase();
        if (!found.has(key)) {
          found.set(key, { path: resolved, name, args: ["-i"] });
        }
      } catch (err) {
        if (!(err instanceof SubprocessExecutableNotFoundError)) throw err;
      }
    }
    if (!found.size)
      throw new SubprocessExecutableNotFoundError(
        "best-sandbox: no POSIX shell found in sandbox",
      );
    return [...found.values()];
  });
}

export function attachSidebarTerminals(
  ctx: Context,
  host: SandboxHost,
  resolvePolicy: (session: Session) => SandboxExecutionPolicy,
) {
  ctx.inject(["terminalController"] as never, (sub: Context) => {
    const raw = sub.get("terminalController" as never) as
      | (TerminalControllerTarget & Record<symbol, unknown>)
      | undefined;
    if (!raw) return;
    const target = (raw[kOriginal] ?? raw) as TerminalControllerTarget;
    const methods = [
      "environment",
      "shells",
      "create",
      "openForAgent",
    ] as const;
    const originals = new Map<
      (typeof methods)[number],
      PropertyDescriptor | undefined
    >();
    const wrappedFor = (agent: TerminalAgent) => {
      if (!agent || agent[kWrapped]) return agent;
      if (!host.registered(agent.id)) {
        host.attach(resolvePolicy(agent.session));
      }
      return host.local(agent.id) ? agent : createSandboxAgent(agent, host);
    };
    sub.effect(() => {
      for (const name of methods) {
        const fn = target[name];
        if (typeof fn !== "function") continue;
        originals.set(name, Object.getOwnPropertyDescriptor(target, name));
        Object.defineProperty(target, name, {
          configurable: true,
          writable: true,
          value(this: unknown, agent: TerminalAgent, ...rest: unknown[]) {
            const bound = wrappedFor(agent);
            if (!bound?.[kWrapped]) return fn.call(this, bound, ...rest);
            // Sandbox mode must ignore host shell overrides (such as dsh-remote's
            // config.shell launcher) and connect directly to the guest POSIX shell.
            if (name === "shells") {
              return sandboxShells(host, bound.id, rest[0] as AbortSignal);
            }
            if (name === "create") {
              const req = (rest[0] ?? {}) as {
                shellPath?: string;
                id: string;
                cols: number;
                rows: number;
              };
              const signal = rest[1] as AbortSignal | undefined;
              return sandboxShells(host, bound.id, signal).then((shells) => {
                const picked =
                  (req.shellPath &&
                    shells.find((s) => s.path === req.shellPath)?.path) ||
                  shells[0]?.path;
                return fn.call(
                  this,
                  bound,
                  { ...req, ...(picked ? { shellPath: picked } : {}) },
                  ...rest.slice(1),
                );
              });
            }
            if (name === "openForAgent") {
              const req = (rest[0] ?? {}) as {
                preferredShells?: readonly string[];
              };
              return fn.call(
                this,
                bound,
                {
                  ...req,
                  preferredShells: [
                    ...(req.preferredShells ?? []),
                    "bash",
                    "sh",
                  ],
                },
                ...rest.slice(1),
              );
            }
            return fn.call(this, bound, ...rest);
          },
        });
      }
      return () => {
        for (const [name, desc] of originals) {
          if (desc) Object.defineProperty(target, name, desc);
          else delete (target as Record<string, unknown>)[name];
        }
        originals.clear();
      };
    }, "best-sandbox: sidebar terminals");
  });
}
