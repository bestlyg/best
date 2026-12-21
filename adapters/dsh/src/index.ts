import { registerManager } from "./sandbox-manager.js";
import type { Context } from "@deepseek-ai/cordis";
import type { SandboxExecutionPolicy } from "@deepseek-ai/dsh-sandbox";
import { TypertRemoteService, Remote } from "@deepseek-ai/dsh-typert-protocol";
import { SandboxHost, type HostOptions } from "./host.js";
import { SandboxFiles, SandboxShell } from "./providers.js";
import {
  NativeHosts,
  inherited,
  saveTurn,
  type Session,
  type Agent,
  type NativeServices,
} from "./exec-host.js";
import { workspaceAction } from "./artifacts.js";
import { terminalBackend } from "./terminal.js";
import type { TerminalSessionService } from "@deepseek-ai/dsh-terminal";
import { search } from "./search.js";
import { remote, payload } from "./wire.js";
export { CubeAdmin } from "./cube.js";
export { SandboxHost, SandboxFiles, SandboxShell, type HostOptions };
export const inject = ["typert", "sandboxPolicy"];

class ConsoleService extends TypertRemoteService {
  constructor(
    ctx: Context,
    readonly host: SandboxHost,
  ) {
    super(ctx, "bestSandbox");
  }
  @Remote
  async control(body: string) {
    if (this.ctx.invocation?.peer.principal.kind !== "owner")
      throw Error("仅宿主所有者可管理沙盒");
    try {
      const request = payload(body);
      return JSON.stringify({
        value: request.op.startsWith("workspace/")
          ? await workspaceAction(this.host, request)
          : await this.host.request(request),
      });
    } catch (e) {
      return JSON.stringify({
        error: e instanceof Error ? e.message : "沙盒操作失败",
      });
    }
  }
}

type AgentEvents = {
  on(
    name: "agent/created" | "agent/turn-stopping",
    fn: (input: { agent: Agent; signal?: AbortSignal }) => Promise<void>,
    opts: { global: true },
  ): void;
  on(
    name: "agent/pre-step",
    fn: (
      input: { agent: Agent; signal?: AbortSignal },
      next: () => Promise<unknown>,
    ) => Promise<unknown>,
    opts: { global: true },
  ): void;
};
type Events = {
  on(
    name: "tools/execute",
    fn: (
      exec: {
        agent?: { session: Session };
        host?: { id: string };
        definition?: { host?: string };
        name?: string;
        arguments?: unknown;
        signal?: AbortSignal;
      },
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
  if (options.mode === "native" && !ctx.get("execHostPolicy" as never)) {
    ctx.inject(["execHosts", "toolExecHosts"] as never, (scope: Context) =>
      install(scope, options),
    );
    return;
  }
  install(ctx, options);
}
function install(ctx: Context, options: HostOptions) {
  const hooks = ctx as Context & Events;
  const native = options.mode === "native";
  if (!native && (ctx.get("shell") || ctx.get("fs")))
    throw Error("请先从 DSH 组合中移除原 shell 和 fs 提供方");
  const service = (name: string) => ctx.get(name as never);
  const services = {
    get execHosts() {
      return service("execHosts");
    },
    get execHostPolicy() {
      return service("execHostPolicy");
    },
    get toolExecHosts() {
      return service("toolExecHosts");
    },
    get jobs() {
      return service("jobs");
    },
    sandboxPolicy: hooks.sandboxPolicy,
  } as unknown as NativeServices;
  const host = new SandboxHost(
    options,
    (id) =>
      services.jobs
        ?.list(id)
        .some((job) => job.status === "running" || job.status === "stopping") ??
      false,
  );
  if (native) {
    ctx.inject(["systemPrompt"] as never, (scope: Context) => {
      const prompts = scope.get("systemPrompt" as never) as unknown as {
        section(input: {
          name: string;
          order: number;
          text(input: { session?: Session }): string;
        }): void;
      };
      prompts.section({
        name: "best-sandbox:execution",
        order: 130,
        text: ({ session }) => {
          if (!session) return "";
          if (host.local(session.id))
            return "The owner selected the local DSH host. Use DSH's current working directory and approval rules. Files from the isolated workspace are not automatically available.";
          return [
            "DSH tools target a BestSandbox guest. Use the current guest working directory and relative paths. Host project files and installed CLIs are not automatically available.",
            "plugin_manager requires the local DSH host. The owner can manage plugins from the Plugins page." +
              (host.localAllowed()
                ? " To use that tool the owner must explicitly select DSH 本机 in the environment menu."
                : ""),
            "If the guest reports that no sandbox runner is available, explain why the command was refused. Do not rerun it on the host or change the session permission mode. For a trusted command use DSH's per-command approval only with the user's agreement.",
          ].join(" ");
        },
      });
    });
  }
  if (options.allowAgentManagement !== false)
    ctx.inject(["tools"], (scope: Context) => registerManager(scope, host));
  const routing = native ? new NativeHosts(services, host) : undefined;
  ctx.effect(
    () => async () => {
      try {
        await host.close();
      } finally {
        routing?.close();
      }
    },
    "best-sandbox: close",
  );
  if (options.terminal)
    ctx.inject(["terminals"] as never, (sub: Context) => {
      const registry = sub.get(
        "terminals" as never,
      ) as unknown as TerminalSessionService;
      sub.effect(() => registry.registerBackend(terminalBackend(host)));
    });
  if (!native) {
    new SandboxShell(ctx, host, hooks.sandboxPolicy.defaultMode);
    new SandboxFiles(ctx, host, hooks.sandboxPolicy.defaultMode);
  }
  const events = ctx as unknown as AgentEvents;
  events.on(
    "agent/created",
    async ({ agent }) => {
      const { session } = agent,
        record = await inherited(session);
      const parent = session.header?.parentSession;
      const share = !!parent && session.header?.origin === "subagent";
      const source = share
        ? parent
        : session.header?.isSeeded
          ? record?.id
          : undefined;
      host.attach(
        hooks.sandboxPolicy.resolve({ session }),
        source,
        share,
        record?.version,
      );
      if (!share && record?.preset && !host.selected(session.id))
        host.select(session.id, record.preset);
    },
    { global: true },
  );
  const pending = new Map<string, Session>();
  async function finish(session: Session) {
    const id = session.id;
    if (host.root(id) !== "session:" + id) return;
    if (host.occupied(id)) {
      pending.set(id, session);
      return;
    }
    pending.delete(id);
    await saveTurn(host, session, services);
    const world = await host.live(id);
    if (world?.refreshLimits && !host.occupied(id))
      await host.release(world.scope, world.stats.id, true);
  }
  ctx.effect(() => {
    const timer = setInterval(() => {
      for (const session of pending.values())
        void finish(session).catch(() =>
          console.warn("Failed to save DSH checkpoint"),
        );
    }, 1000).unref();
    return () => clearInterval(timer);
  });
  events.on(
    "agent/pre-step",
    async ({ agent, signal }, next) => {
      const p = hooks.sandboxPolicy.resolve({ session: agent.session });
      host.attach(p);
      const live = await host.live(agent.session.id);
      if (live && live.policy.mode !== p.mode) {
        await host.invalidate(agent.session.id, "permission_revoked");
        throw Error("权限发生变化，原实例已停用，请按新权限重新打开会话");
      }
      host.beginTurn(agent.session.id);
      pending.delete(agent.session.id);
      await routing?.place(agent, signal);
      return next();
    },
    { global: true },
  );
  events.on(
    "agent/turn-stopping",
    async ({ agent }) => {
      host.endTurn(agent.session.id);
      await finish(agent.session);
    },
    { global: true },
  );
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
      if (
        exec.agent &&
        (exec.name === "run_code" || exec.name === "workflow") &&
        !host.local(exec.agent.session.id)
      ) {
        const runtime = service("ptcRuntime") as
          { bestSandboxPtc?: boolean } | undefined;
        if (!runtime?.bestSandboxPtc)
          throw Error("沙盒会话需要启用 @best-sandbox/dsh/ptc");
      }
      if (routing && exec.agent) {
        if (
          exec.definition?.host === "bound" ||
          exec.host ||
          [
            "run_code",
            "bash",
            "read",
            "write",
            "edit",
            "apply_patch",
            "glob",
            "grep",
            "read_image",
          ].includes(exec.name ?? "")
        )
          routing.check(exec.agent.session.id, exec.host?.id);
        return next();
      }
      if (!exec.agent || exec.host !== undefined)
        return host.withoutPolicy(next);
      return host.run(
        hooks.sandboxPolicy.resolve({ session: exec.agent.session }),
        exec.name === "grep" || exec.name === "glob"
          ? async () => ({
              isError: false,
              value: await search(
                await host.world(),
                exec.name!,
                exec.arguments,
                exec.signal,
              ),
            })
          : next,
      );
    },
    { global: true },
  );
  hooks.on(
    "agent/disposed",
    ({ agent }) => {
      pending.delete(agent.session.id);
      routing?.detach(agent.session.id);
      void host
        .disposeSession(agent.session.id)
        .catch(() => console.warn("BestSandbox session cleanup failed"));
    },
    { global: true },
  );
}
