import type { Context } from "@deepseek-ai/cordis";
import { Remote, TypertRemoteService } from "@deepseek-ai/dsh-typert-protocol";
import type { ScopeSummary } from "@best-memory/ui/model";
import {
  MemoryHost,
  type MemoryHostOptions,
  type MemorySandboxMountHandle,
  type MemorySandboxMountProvider,
} from "./host.js";
import { registerMemoryTools } from "./tools.js";
import { parsePayload, remote } from "./wire.js";

export {
  MemoryHost,
  type MemoryHostOptions,
  type MemorySandboxMountHandle,
  type MemorySandboxMountProvider,
};
export const inject = ["typert"];

class BestMemoryConsoleService extends TypertRemoteService {
  constructor(
    ctx: Context,
    readonly host: MemoryHost,
  ) {
    super(ctx, "bestMemory");
  }

  @Remote
  async control(body: string) {
    if (this.ctx.invocation?.peer.principal.kind !== "owner") {
      throw Error("仅宿主所有者可管理记忆配置");
    }
    try {
      const request = parsePayload(body);
      const value = await this.host.request(request);
      return JSON.stringify({ value });
    } catch (e) {
      return JSON.stringify({
        error: e instanceof Error ? e.message : "记忆操作失败",
      });
    }
  }
}

function extractText(content: unknown): string {
  if (typeof content === "string") return content.trim();
  if (!Array.isArray(content)) return "";
  return content
    .map((block: any) => (block?.type === "text" && typeof block.text === "string" ? block.text : ""))
    .filter(Boolean)
    .join(String.fromCharCode(10))
    .trim();
}

export function apply(ctx: Context, options: MemoryHostOptions = {}) {
  const listExtraScopes = (): ScopeSummary[] => {
    const out: ScopeSummary[] = [];
    const wsReg = (ctx as any).get?.("workspaceRegistry");
    if (wsReg?.list) {
      for (const ws of wsReg.list()) {
        if (ws?.path) {
          out.push({
            id: `workspace:${ws.path}`,
            label: `工作区 · ${ws.title || ws.path}`,
            kind: "workspace",
          });
        }
      }
    }
    const agents = (ctx as any).get?.("agents");
    if (agents?.list) {
      for (const agent of agents.list()) {
        const sid = agent?.session?.id ?? agent?.id;
        if (sid) {
          out.push({
            id: `session:${sid}`,
            label: `会话 · ${sid}`,
            kind: "session",
          });
        }
      }
    }
    return out;
  };

  const resolveSessionWorkspace = (sid: string): string | undefined => {
    try {
      const sessions = (ctx as any).get?.("sessions");
      const session = sessions?.get?.(sid);
      const cwdFromSession = session?.header?.cwd as string | undefined;
      if (cwdFromSession) return cwdFromSession;
      if (session) {
        const wd = (ctx as any).get?.("workingDirectory");
        const dir = wd?.get?.(session) as string | undefined;
        if (dir) return dir;
      }
    } catch {
      // ignore
    }
    try {
      const agents = (ctx as any).get?.("agents");
      const agent = agents?.get?.(sid);
      const cwdFromAgent = agent?.session?.header?.cwd as string | undefined;
      if (cwdFromAgent) return cwdFromAgent;
    } catch {
      // ignore
    }
    try {
      const wsReg = (ctx as any).get?.("workspaceRegistry");
      if (wsReg?.list) {
        for (const ws of wsReg.list()) {
          const list = ws?.sessions ?? ws?.sessionIds;
          if (Array.isArray(list) && list.includes(sid) && ws?.path) {
            return String(ws.path);
          }
        }
      }
    } catch {
      // ignore
    }
    return undefined;
  };

  const isSessionSandboxed = async (sid: string): Promise<boolean> => {
    try {
      const route = (ctx as any).get?.("bestSandboxSessionRoute") as
        | { isSandboxed?: (id: string) => Promise<boolean> | boolean }
        | undefined;
      if (route && typeof route.isSandboxed === "function") {
        return Boolean(await route.isSandboxed(sid));
      }
    } catch {
      // ignore
    }
    return false;
  };

  const host = new MemoryHost(
    options,
    listExtraScopes,
    resolveSessionWorkspace,
    isSessionSandboxed,
  );
  const disposers: (() => void)[] = [];

  // 1. Register Typert remote descriptor & owner-only control service
  const typert = (ctx as any).typert;
  if (typert?.register) {
    const disposeReg = typert.register({
      package: remote.package,
      face: "host",
      schemas: [],
      model: { services: [], events: [], objects: [] },
      invocations: remote.descriptors,
    });
    if (typeof disposeReg === "function") disposers.push(disposeReg);
  }
  new BestMemoryConsoleService(ctx, host);

  // 1b. Expose read-only MemoryView mount bridge for @best-sandbox/dsh (/memory)
  const sandboxMountProvider: MemorySandboxMountProvider = {
    mountPath: "/memory",
    openMount: ({ session, workspace }) =>
      host.openSandboxMount({ sessionId: session, workspacePath: workspace }),
  };
  if (typeof (ctx as any).provide === "function") {
    (ctx as any).provide("bestMemorySandboxMount", sandboxMountProvider);
  }

  // 2. Register Agent memory tools when ctx.tools is available
  ctx.inject(["tools"] as never, (scope: Context) => {
    const eff = host.effectiveConfig("global");
    if (!eff.host.memory.allow_agent_tools) return;
    const disposeTools = registerMemoryTools(scope, host);
    scope.effect(() => disposeTools);
  });

  // 3. Inject systemPrompt guidance & cached auto-recall context
  ctx.inject(["systemPrompt"] as never, (scope: Context) => {
    const sp = (scope as any).systemPrompt;
    if (!sp?.context) return;
    const CONTEXT_NAME = "best-memory:context";
    const disposeCtx = sp.context({
      name: CONTEXT_NAME,
      order: 65,
      interpolate: false,
      text: (assembleCtx: {
        session?: { id?: string; header?: { cwd?: string } };
        agent?: { session?: { id?: string; header?: { cwd?: string } } };
      }) => {
        const sess = assembleCtx?.session ?? assembleCtx?.agent?.session;
        const sid = sess?.id;
        const cwd = sess?.header?.cwd;
        host.registerSessionWorkspace(sid, cwd);
        return host.formatSystemContext(
          sid ? `session:${sid}` : "global",
          cwd ? `workspace:${cwd}` : undefined,
        );
      },
    });
    scope.effect(() => disposeCtx);

    // Async waterfall: resolve verified facts + SDK InjectionRules + await bounded in-flight recall
    const onScope = (scope as any).on;
    if (typeof onScope === "function") {
      const offAssemble = onScope.call(
        scope,
        "system-prompt/assemble",
        async (
          _assembly: unknown,
          assembleCtx: {
            session?: { id?: string; header?: { cwd?: string } };
            agent?: { session?: { id?: string; header?: { cwd?: string } } };
            signal?: AbortSignal;
          },
          next: () => Promise<{
            sections: unknown[];
            contexts: { name: string; text: string; interpolate?: boolean }[];
            variables: Record<string, string | undefined>;
          }>,
        ) => {
          const sess = assembleCtx?.session ?? assembleCtx?.agent?.session;
          const sid = sess?.id;
          const cwd = sess?.header?.cwd;
          host.registerSessionWorkspace(sid, cwd);
          const text = await host.resolveSystemContext({
            scope: sid ? `session:${sid}` : "global",
            workspaceScope: cwd ? `workspace:${cwd}` : undefined,
            sessionId: sid,
            workspacePath: cwd,
            signal: assembleCtx?.signal,
          });
          const assembly = await next();
          const idx = assembly.contexts.findIndex(
            (entry) => entry.name === CONTEXT_NAME,
          );
          if (!text) {
            if (idx >= 0) assembly.contexts.splice(idx, 1);
          } else if (idx >= 0) {
            assembly.contexts[idx] = {
              name: CONTEXT_NAME,
              text,
              interpolate: false,
            };
          } else {
            assembly.contexts.push({
              name: CONTEXT_NAME,
              text,
              interpolate: false,
            });
          }
          return assembly;
        },
      );
      if (typeof offAssemble === "function") scope.effect(() => offAssemble);
    }
  });

  // 4. Listen to session/event for auto-observe & turn-triggered auto-recall
  const ordinals = new Map<string, number>();
  const onAny = (ctx as any).on;
  if (typeof onAny === "function") {
    const offSession = onAny.call(
      ctx,
      "session/event",
      (session: any, event: any) => {
        if (!session?.id || !event?.type) return;
        const sid = String(session.id);
        const cwd = session.header?.cwd as string | undefined;
        const scope = `session:${sid}`;
        const workspaceScope = cwd ? `workspace:${cwd}` : undefined;
        host.registerScope({ id: scope, label: `会话 · ${sid}`, kind: "session" });
        if (cwd) {
          host.registerSessionWorkspace(sid, cwd);
          host.registerScope({
            id: `workspace:${cwd}`,
            label: `工作区 · ${cwd}`,
            kind: "workspace",
          });
        }
        const eff = host.effectiveConfig(scope, workspaceScope);
        if (!eff.host.memory.enabled) return;

        if (event.type === "user/message") {
          const sourceKind = event.data?.source?.kind;
          if (sourceKind && sourceKind !== "user") return;
          const text = extractText(event.data?.content);
          if (!text || text.startsWith("<system-reminder>")) return;
          if (eff.host.memory.auto_recall) {
            void host.refreshAutoRecall(sid, cwd, text);
          }
          if (eff.host.memory.auto_observe) {
            const ord = ordinals.get(sid) ?? 0;
            ordinals.set(sid, ord + 1);
            void host
              .observeMessage({
                scope,
                workspacePath: cwd,
                sessionId: sid,
                sourceId: `dsh:${sid}:seq:${event.seq ?? ord}`,
                speaker: "user",
                text,
                ordinal: ord,
              })
              .catch((e) =>
                host.recordDiagnostic(`observe user failed: ${String(e)}`),
              );
          }
        } else if (event.type === "assistant/message" && eff.host.memory.auto_observe) {
          const text = extractText(event.data?.message?.content);
          if (!text) return;
          const ord = ordinals.get(sid) ?? 0;
          ordinals.set(sid, ord + 1);
          void host
            .observeMessage({
              scope,
              workspacePath: cwd,
              sessionId: sid,
              sourceId: `dsh:${sid}:seq:${event.seq ?? ord}`,
              speaker: "assistant",
              text,
              ordinal: ord,
            })
            .catch((e) =>
              host.recordDiagnostic(`observe assistant failed: ${String(e)}`),
            );
        }
      },
      { global: true },
    );
    if (typeof offSession === "function") disposers.push(offSession);
  }

  ctx.effect(() => () => {
    for (const d of disposers) {
      try {
        d();
      } catch {
        // ignore
      }
    }
    void host.close();
  });
}
