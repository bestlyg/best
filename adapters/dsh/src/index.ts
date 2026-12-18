import type { Context } from "@deepseek-ai/cordis";
import type { SandboxExecutionPolicy } from "@deepseek-ai/dsh-sandbox";
import { TypertRemoteService, Remote } from "@deepseek-ai/dsh-typert-protocol";
import { SandboxHost, type HostOptions } from "./host.js";
import { SandboxFiles, SandboxShell } from "./providers.js";
import { remote, payload } from "./wire.js";
export { SandboxHost, SandboxFiles, SandboxShell, type HostOptions };
export const inject = ["typert", "sandboxPolicy"];

class ConsoleService extends TypertRemoteService {
  constructor(
    ctx: Context,
    private host: SandboxHost,
  ) {
    super(ctx, "bestSandbox");
  }
  @Remote
  async control(body: string) {
    if (this.ctx.invocation?.peer.principal.kind !== "owner")
      throw Error("仅宿主所有者可管理沙盒");
    try {
      return JSON.stringify({ value: await this.host.request(payload(body)) });
    } catch (e) {
      return JSON.stringify({
        error: e instanceof Error ? e.message : "沙盒操作失败",
      });
    }
  }
}

type Session = { id: string };
type Events = {
  on(
    name: "tools/execute",
    fn: (
      exec: { agent?: { session: Session }; host?: unknown },
      next: () => Promise<unknown>,
    ) => Promise<unknown>,
    opts: { global: true },
  ): unknown;
  on(
    name: "agent/disposed",
    fn: (e: { agent: { session: Session } }) => void,
    opts: { global: true },
  ): unknown;
  sandboxPolicy: {
    defaultMode: SandboxExecutionPolicy["mode"];
    resolve(input: { session: Session }): SandboxExecutionPolicy;
  };
};
export function apply(ctx: Context, options: HostOptions = {}) {
  const hooks = ctx as Context & Events;
  if (ctx.get("shell") || ctx.get("fs"))
    throw Error("请先从 DSH 组合中移除原 shell 和 fs 提供方");
  const host = new SandboxHost(options);
  ctx.effect(() => () => host.close(), "best-sandbox: close");
  new SandboxShell(ctx, host, hooks.sandboxPolicy.defaultMode);
  new SandboxFiles(ctx, host, hooks.sandboxPolicy.defaultMode);
  new ConsoleService(ctx, host);
  const registry = ctx.typert as typeof ctx.typert & {
    register(input: object): unknown;
  };
  registry.register({
    package: remote.package,
    face: "host",
    schemas: [],
    model: { services: [], events: [], objects: [] },
    invocations: remote.descriptors,
  });
  hooks.on(
    "tools/execute",
    (exec, next) => {
      if (!exec.agent || exec.host !== undefined)
        return host.withoutPolicy(next);
      return host.run(
        hooks.sandboxPolicy.resolve({ session: exec.agent.session }),
        next,
      );
    },
    { global: true },
  );
  hooks.on(
    "agent/disposed",
    ({ agent }) => {
      void host
        .disposeSession(agent.session.id)
        .catch(() => console.warn("BestSandbox session cleanup failed"));
    },
    { global: true },
  );
}
