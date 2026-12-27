import { GuestSpills } from "./spills.js";
import { nativeBash } from "./native-bash.js";
import { registerManager } from "./sandbox-manager.js";
import type { Context } from "@deepseek-ai/cordis";
import type { SandboxExecutionPolicy } from "@deepseek-ai/dsh-sandbox";
import { TypertRemoteService, Remote } from "@deepseek-ai/dsh-typert-protocol";
import { SandboxHost, type HostOptions } from "./host.js";
import { SandboxFiles, SandboxShell } from "./providers.js";
import {
  NativeHosts,
  hasTurns,
  inherited,
  saveTurn,
  type Session,
  type Agent,
  type NativeServices,
} from "./exec-host.js";
import { workspaceAction } from "./artifacts.js";
import { terminalBackend } from "./terminal.js";
import { attachSidebarTerminals } from "./sidebar-terminal.js";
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
    readonly ensureSession?: (id: string) => Promise<void>,
  ) {
    super(ctx, "bestSandbox");
  }
  @Remote
  async control(body: string) {
    if (this.ctx.invocation?.peer.principal.kind !== "owner")
      throw Error("仅宿主所有者可管理沙盒");
    try {
      const request = payload(body);
      if (
        request.op.startsWith("workspace/") &&
        request.scope.startsWith("session:") &&
        request.scope.length > 8
      )
        await this.ensureSession?.(request.scope.slice(8));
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
    name: "session/event",
    fn: (
      session: Session,
      event: { type: string; data: { mode: SandboxExecutionPolicy["mode"] } },
    ) => void,
    opts: { global: true },
  ): void;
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
type LiveAgent = Agent & { ctx?: Context };
type AgentsService = {
  list?: () => readonly LiveAgent[];
  get?: (id: string) => LiveAgent | undefined;
};
type Events = {
  on(
    name: "tools/execute",
    fn: (
      exec: {
        agent?: { session: Session };
        host?: { id: string; cwd?: string };
        parent?: unknown;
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
    {
      ...options,
      pluginMounts: async (target, taken) => {
        const combined: Record<`/${string}`, Volume> = {};
        if (options.pluginMounts) {
          Object.assign(combined, await options.pluginMounts(target, taken));
        }
        const provider = service("bestMemorySandboxMount") as
          | MemoryMountProvider
          | undefined;
        if (provider && typeof provider.openMount === "function") {
          const mountPath = (
            typeof provider.mountPath === "string" &&
            provider.mountPath.startsWith("/") &&
            !provider.mountPath.slice(1).includes("/")
              ? provider.mountPath
              : "/memory"
          ) as `/${string}`;
          if (!taken.has(mountPath) && !Object.hasOwn(combined, mountPath)) {
            try {
              const sessionId = target.session.startsWith("session:")
                ? target.session.slice(8)
                : target.session;
              const workspacePath = target.workspace.startsWith("workspace:")
                ? target.workspace.slice(10)
                : target.workspace;
              const handle = await provider.openMount({
                session: sessionId,
                workspace: workspacePath,
              });
              if (handle) combined[mountPath] = new BestMemoryVolume(handle);
            } catch (err) {
              console.warn(
                "Failed to attach BestMemory sandbox mount:",
                err instanceof Error ? err.message : String(err),
              );
            }
          }
        }
        return combined as VolumeMounts;
      },
    },
    (id, shellOnly) =>
      services.jobs
        ?.list(id)
        .some(
          (job) =>
            (!shellOnly || job.kind === "bash") &&
            (job.status === "running" || job.status === "stopping"),
        ) ?? false,
    (id) => {
      spills.clear(id);
      const agent = masks.get(id)?.agent;
      if (agent) refreshTools(agent);
    },
  );
  const spills = new GuestSpills();
  // DSH restrict() masks inherited definitions on one Agent only. Keep DSH's
  // execution-host checks as the authority even for stale or forged calls.
  const masks = new Map<
    string,
    { agent: Agent; local: boolean; dispose: () => void }
  >();
  let closed = false;
  const disposed = new WeakSet<object>();
  const attaching = new Map<string, Promise<void>>();
  function refreshTools(agent: Agent & { ctx?: Context }) {
    const tools = agent.ctx?.get("tools");
    if (!native || !tools?.restrict) return;
    const id = agent.session.id;
    const local = host.local(id);
    const previous = masks.get(id);
    if (previous?.agent === agent && previous.local === local) return;
    previous?.dispose();
    const deny = local
      ? options.allowAgentManagement === false
        ? []
        : ["sandbox_manager"]
      : ["plugin_manager", "validate_dsh_ui"];
    masks.set(id, {
      agent,
      local,
      dispose: deny.length ? tools.restrict({ deny }) : () => {},
    });
  }
  if (native) {
    ctx.on(
      "tools/post-execute",
      async (exec, result, next) => {
        const decision = await next();
        const owner = exec.agent?.session.id;
        if (
          !owner ||
          host.local(owner) ||
          exec.parent ||
          exec.name === "read" ||
          decision.kind !== "accept" ||
          Object.hasOwn(decision, "value") ||
          !decision.content ||
          decision.content === result.content
        )
          return decision;
        const last = decision.content.at(-1);
        if (
          last?.type !== "text" ||
          !last.text.includes(" Full formatted result stored at: ")
        )
          return decision;
        const store = service("spillStore") as { root?: string } | undefined;
        const w = await host.live(owner);
        if (!w || !store?.root || w.failed || host.local(owner))
          return decision;
        const text = spills.publish(
          owner,
          w,
          store.root,
          exec.name,
          result.content,
          last.text,
        );
        return {
          ...decision,
          content: [...decision.content.slice(0, -1), { ...last, text }],
        };
      },
      { global: true, prepend: true },
    );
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
            return "This session uses the local DSH host. Use DSH's current working directory and approval rules. Files from the isolated workspace are not automatically available.";
          return [
            "DSH tools target a BestSandbox guest. Use the current guest working directory and relative paths. Host project files and installed CLIs are not automatically available.",
            "For sandbox setup, first explain DSH 侧栏 → 沙盒配置. Choose 配置范围 (全局默认 / workspace / session) then 基础配置 → 运行环境, 文件挂载 → 新建数据卷 → 数据卷类型, 权限策略 or 资源限制. Use 宿主管理 for diagnostics and 运行实例 to save and release idle instances. Saved settings apply to new instances. New sources and connections require owner authorization and may be disabled by the operator. Check owner_can_add_sources and owner_can_add_connections before suggesting creation. The composer permission and execution host are separate controls. Never recommend blanket full access.",
            options.allowAgentManagement === false
              ? ""
              : "Use sandbox_manager inspect for effective backend, mounts, permission and limits. Only delegated limits can be updated. Do not probe the host with shell or plugin discovery to answer setup questions.",
            "For workspace-write use ordinary bash first. The adapter can run it in the current confined macOS or Docker guest when DSH has no nested runner. A missing nested runner does not imply missing outer confinement.",
            "validate_dsh_ui is local-only. Use plain Markdown here, without requesting genui or a host switch. Use only read and grep for /dsh-runtime/spill/ handles in the current guest.",
            "plugin_manager requires the local DSH host. The owner can manage plugins from the Plugins page." +
              (host.showSwitcher() && host.localAllowed()
                ? " To use that tool the owner can select DSH 本机 in the environment menu."
                : ""),
            "If the guest reports that no sandbox runner is available, explain why the command was refused. Do not rerun it on the host or change the session permission mode. For a trusted command use DSH's per-command approval only with the user's agreement.",
          ]
            .filter(Boolean)
            .join(" ");
        },
      });
    });
  }
  if (options.allowAgentManagement !== false)
    ctx.inject(["tools"], (scope: Context) => registerManager(scope, host));
  const routing = native ? new NativeHosts(services, host) : undefined;
  ctx.effect(
    () => async () => {
      closed = true;
      try {
        await host.close();
      } finally {
        for (const mask of masks.values()) mask.dispose();
        masks.clear();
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
  if (native || options.ptc === true)
    attachSidebarTerminals(ctx, host, (session) =>
      hooks.sandboxPolicy.resolve({ session }),
    );
  if (!native) {
    new SandboxShell(ctx, host, hooks.sandboxPolicy.defaultMode);
    new SandboxFiles(ctx, host, hooks.sandboxPolicy.defaultMode);
  }
  async function attachAgent(
    agent: LiveAgent,
    adopted = false,
  ): Promise<void> {
    const { session } = agent;
    const id = session?.id;
    if (!id || closed || disposed.has(agent)) return;
    if (host.registered(id)) {
      refreshTools(agent);
      return;
    }
    const inflight = attaching.get(id);
    if (inflight) return inflight;
    const task = (async () => {
      const agents = service("agents") as AgentsService | undefined;
      const parent = session.header?.parentSession;
      if (parent && parent !== id && !host.registered(parent)) {
        const parentAgent = agents?.get?.(parent);
        if (parentAgent && parentAgent !== agent)
          await attachAgent(parentAgent, true);
      }
      const [record, started] = await Promise.all([
        inherited(session),
        hasTurns(session),
      ]);
      if (closed || disposed.has(agent)) return;
      const liveAgents = service("agents") as AgentsService | undefined;
      const current = liveAgents?.get?.(id);
      if (adopted && liveAgents?.get && current !== agent) return;
      if (current && current !== agent) return;
      if (host.registered(id)) {
        refreshTools(agent);
        return;
      }
      const share = !!parent && session.header?.origin === "subagent";
      const source = share
        ? parent
        : session.header?.isSeeded
          ? record?.id
          : undefined;
      const hostSelection = services.toolExecHosts?.selectionOf(session);
      const parentSandbox =
        !!parent && !share && host.registered(parent) && !host.local(parent);
      host.attach(
        hooks.sandboxPolicy.resolve({ session }),
        source,
        share,
        record?.version,
        !!(record || hostSelection || parentSandbox),
        !session.header?.isSeeded && !parent,
      );
      if (started || record || hostSelection || parent)
        host.markStarted(session.id);
      if (
        !share &&
        record?.preset &&
        !host.local(session.id) &&
        !host.selected(session.id)
      )
        host.select(session.id, record.preset);
      refreshTools(agent);
    })().finally(() => {
      if (attaching.get(id) === task) attaching.delete(id);
    });
    attaching.set(id, task);
    return task;
  }
  async function ensureSession(id: string) {
    const inflight = attaching.get(id);
    if (inflight) {
      await inflight;
      return;
    }
    if (host.registered(id)) return;
    const live = (service("agents") as AgentsService | undefined)?.get?.(id);
    if (live) await attachAgent(live, true);
  }
  const events = ctx as unknown as AgentEvents;
  events.on(
    "session/event",
    (session, event) => {
      if (event.type === "sandbox/mode")
        host.setMode(session.id, event.data.mode);
    },
    { global: true },
  );
  events.on(
    "agent/created",
    async ({ agent }) => {
      await attachAgent(agent);
    },
    { global: true },
  );
  ctx.inject(["agents"] as never, (scope: Context) => {
    const agents = scope.get("agents" as never) as AgentsService | undefined;
    const list = agents?.list?.bind(agents);
    if (!list) return;
    void (async () => {
      for (const agent of list()) {
        if (closed) break;
        try {
          await attachAgent(agent, true);
        } catch (error) {
          console.warn("BestSandbox failed to adopt live agent", error);
        }
      }
    })();
  });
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
      const inflight = attaching.get(agent.session.id);
      if (inflight) await inflight;
      else if (!host.registered(agent.session.id))
        await attachAgent(agent, true);
      const p = hooks.sandboxPolicy.resolve({ session: agent.session });
      host.attach(
        p,
        undefined,
        false,
        undefined,
        !!services.toolExecHosts?.selectionOf(agent.session),
      );
      const id = agent.session.id;
      host.beginTurn(id);
      pending.delete(id);
      let policy = await host.ready(id);
      while (routing) {
        // A mode event can retire the daemon during its handshake. Repeat
        // only host selection, never the Agent step or an executed tool.
        try {
          await routing.place(agent, signal);
        } catch (error) {
          if (signal?.aborted || policy === (await host.ready(id))) throw error;
        }
        const current = await host.ready(id);
        if (policy === current) break;
        policy = current;
      }
      refreshTools(agent);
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
  new ConsoleService(ctx, host, ensureSession);
  if (typeof (ctx as any).provide === "function") {
    (ctx as any).provide("bestSandboxSessionRoute", {
      isSandboxed: async (id: string) => {
        await ensureSession(id);
        return host.registered(id) && !host.local(id);
      },
    });
  }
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
        const owner = exec.agent.session.id;
        if (host.local(owner) || !exec.host) return next();
        const { agent, host: target } = exec;
        return host.bound(owner, !!exec.parent, async (w) => {
          // The owner may switch modes while the model is generating this
          // call. Reconnect the same host before dispatching the tool once.
          if (
            !w.guest ||
            (target.cwd && target.cwd !== (await w.guest.ready))
          ) {
            await routing.place(agent, exec.signal);
            const selected = services.toolExecHosts?.selectionOf(agent.session);
            if (selected) {
              routing.check(owner, selected.host);
              exec.host = { ...target, cwd: selected.cwd };
            }
          }
          if (
            exec.definition?.host === "bound" &&
            (exec.name === "read" || exec.name === "grep")
          ) {
            const name = exec.name;
            const value = spills.handle(
              owner,
              w,
              name,
              exec.arguments,
              exec.signal,
            );
            return value ? { isError: false, value: await value } : next();
          }
          if (exec.name === "bash" && !options.prepare)
            return nativeBash(ctx, host, services, exec, next);
          return next();
        });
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
      disposed.add(agent);
      masks.get(agent.session.id)?.dispose();
      masks.delete(agent.session.id);
      spills.clear(agent.session.id);
      pending.delete(agent.session.id);
      routing?.detach(agent.session.id);
      void host
        .disposeSession(agent.session.id)
        .catch(() => console.warn("BestSandbox session cleanup failed"));
    },
    { global: true },
  );
}
import {
  Volume,
  VolumeCapabilities,
  VolumeFileNotFoundError,
  type VolumeEntry,
  type VolumeMounts,
  type VolumeReadOptions,
} from "best-sandbox";

type MemoryMountHandle = {
  listDir(path: string): Promise<{ name: string; type: "directory" | "file" }[]>;
  read(path: string, maxBytes: number): Promise<Uint8Array>;
};

type MemoryMountProvider = {
  mountPath?: string;
  openMount?: (target: {
    session: string;
    workspace?: string;
  }) => Promise<MemoryMountHandle | null> | MemoryMountHandle | null;
};

function isMissingMountError(err: unknown): boolean {
  if (!err || typeof err !== "object") return false;
  const e = err as { code?: unknown; name?: unknown };
  return e.code === "ENOENT" || e.name === "VolumeFileNotFoundError";
}

class BestMemoryVolume extends Volume {
  constructor(private readonly bridge: MemoryMountHandle) {
    super();
    this.capabilities = VolumeCapabilities.readOnly();
  }
  async listDir(path: string): Promise<VolumeEntry[]> {
    try {
      return await this.bridge.listDir(path);
    } catch (err) {
      if (isMissingMountError(err)) throw new VolumeFileNotFoundError("目录不存在");
      throw err;
    }
  }
  async read(path: string, { maxBytes }: VolumeReadOptions): Promise<Uint8Array> {
    try {
      const bytes = await this.bridge.read(path, maxBytes);
      return bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
    } catch (err) {
      if (isMissingMountError(err)) throw new VolumeFileNotFoundError("文件不存在");
      throw err;
    }
  }
}
