import type {
  ExecHostRegistry,
  ExecHostTransport,
} from "@deepseek-ai/dsh-exec-host";
import type { SandboxExecutionPolicy } from "@deepseek-ai/dsh-sandbox";
import {
  appendPluginRecord,
  pluginRecordOf,
} from "@deepseek-ai/dsh-session-store";
import { createHash } from "node:crypto";
import type { SandboxHost } from "./host.js";

export type Session = {
  id: string;
  header?: { parentSession?: string; isSeeded?: boolean; origin?: string };
  seq?: number;
  readEvents?: (from: number, to: number) => Promise<readonly unknown[]>;
};
export type Agent = { session: Session };
type Selection = { kind: "exec-host"; id: string; cwd: string };
export type NativeServices = {
  execHosts: ExecHostRegistry;
  execHostPolicy?: {
    setAllowedHosts(session: Session, hosts: Selection[]): void;
    setCurrentHost(
      agent: Agent,
      target: Selection,
      signal?: AbortSignal,
    ): Promise<void>;
  };
  toolExecHosts?: {
    allowHostSwitch: boolean;
    selectionOf(session: Session): { host: string; cwd: string } | undefined;
    set(
      session: Session,
      target: { host: string; cwd: string } | undefined,
    ): Promise<unknown>;
  };
  jobs?: { list(id: string): { status: string; kind?: string }[] };
  sandboxPolicy: {
    resolve(args: { session: Session }): SandboxExecutionPolicy;
  };
};
const marker = "plugin:best-sandbox/checkpoint";
export async function inherited(session: Session) {
  if (!session.readEvents) return;
  let sawHost: boolean | undefined;
  for (let end = session.seq ?? 0; end > 0; end -= 128) {
    const events = await session.readEvents(Math.max(end - 128, 0), end);
    for (let i = events.length - 1; i >= 0; i--) {
      const event = events[i] as { type?: string; data?: { host?: unknown } };
      if (event?.type === "workspace-root/change") {
        if (sawHost === undefined) sawHost = event.data?.host !== undefined;
        if (!sawHost) return;
      }
      const r = pluginRecordOf(events[i] as never) as unknown as
        | {
            type: string;
            data: { id: string; version: string; preset?: string };
          }
        | undefined;
      if (
        r?.type === marker &&
        typeof r.data?.id === "string" &&
        /^[a-f0-9]{64}$/.test(r.data.version)
      )
        return r.data;
    }
  }
}
export async function hasTurns(session: Session) {
  if (session.header?.isSeeded) return true;
  if (!session.readEvents) return false;
  for (let end = session.seq ?? 0; end > 0; end -= 128) {
    const events = await session.readEvents(Math.max(end - 128, 0), end);
    for (let i = events.length - 1; i >= 0; i--) {
      const type = (events[i] as { type?: string } | undefined)?.type;
      if (type === "turn/start" || type === "user/message") return true;
    }
  }
  return false;
}
export async function saveTurn(
  host: SandboxHost,
  session: Session,
  services: NativeServices,
) {
  if (host.root(session.id) !== "session:" + session.id) return;
  if (
    host
      .members(session.id)
      .some((id) =>
        services.jobs
          ?.list(id)
          .some((j) => j.status === "running" || j.status === "stopping"),
      )
  )
    return;
  if ((await host.live(session.id))?.terminal) return;
  const version = await host.checkpoint(session.id, String(session.seq ?? 0));
  if (version && session.readEvents) {
    const preset = host.selected(session.id);
    appendPluginRecord(
      session as never,
      marker as never,
      { id: session.id, version, ...(preset ? { preset } : {}) } as never,
    );
  }
}

export function transport(host: SandboxHost, id: string): ExecHostTransport {
  return {
    async open({ signal }) {
      return host.withSession(id, async (w) => {
        signal.throwIfAborted();
        const guest = await host.guest(w);
        await guest.ready;
        signal.throwIfAborted();
        const stream = guest.daemon();
        const ended = new Promise<Error>((resolve) =>
          stream.on("close", () => resolve(new Error("DSH daemon 已退出"))),
        );
        const close = () => {
          if (!stream.destroyed) stream.end();
        };
        return {
          input: stream,
          output: stream,
          security: { kind: "authenticated-transport" as const },
          close,
          ended,
        };
      });
    },
  };
}

export class NativeHosts {
  private registrations = new Map<
    string,
    { handle: string; off: () => void; members: Set<string> }
  >();
  constructor(
    private services: NativeServices,
    private host: SandboxHost,
  ) {
    if (
      !services.execHosts ||
      (!services.execHostPolicy && !services.toolExecHosts)
    )
      throw Error("需要 DSH ExecHost 和主机选择服务");
    if (
      host.localAllowed() &&
      (services.execHostPolicy || !services.toolExecHosts)
    )
      throw Error("本机切换需要 DSH 的 tool-exec-host 选择服务");
    if (services.toolExecHosts?.allowHostSwitch)
      throw Error("请关闭 allowHostSwitch，避免模型绕过会话环境");
  }
  async place(agent: Agent, signal?: AbortSignal) {
    const { session } = agent,
      id = session.id;
    if (this.host.local(id)) {
      const svc = this.services.toolExecHosts;
      if (!svc || this.services.execHostPolicy || !this.host.localAllowed())
        throw Error("不能切换该执行主机");
      if (svc.selectionOf(session)) await svc.set(session, undefined);
      if (svc.selectionOf(session)) throw Error("DSH 未能切回本机");
      this.detach(id);
      return;
    }
    const key = this.host.root(id);
    let item = this.registrations.get(key);
    if (!item) {
      const registry = this.services.execHosts;
      const handle = registry.handle(
        "best-" + createHash("sha256").update(key).digest("hex").slice(0, 24),
      );
      const off = registry.register(
        { handle, displayName: "BestSandbox " + handle.slice(5, 13) },
        transport(this.host, key.slice(8)),
      );
      item = { handle, off, members: new Set() };
      this.registrations.set(key, item);
    }
    item.members.add(id);
    const target: Selection = {
      kind: "exec-host",
      id: item.handle,
      cwd: await this.host.configuredCwd(id),
    };
    if (this.services.execHostPolicy) {
      this.services.execHostPolicy.setAllowedHosts(session, [target]);
      await this.services.execHostPolicy.setCurrentHost(agent, target, signal);
    } else {
      const cap = await this.services.execHosts.capabilities(
        this.services.execHosts.handle(item.handle),
        { signal: signal ?? new AbortController().signal },
      );
      // Re-announcing an unchanged selection resets DSH's retained PTC state.
      const current = this.services.toolExecHosts!.selectionOf(session);
      if (current?.host === item.handle && current.cwd === cap.cwd) return;
      await this.services.toolExecHosts!.set(session, {
        host: item.handle,
        cwd: cap.cwd,
      });
    }
  }
  check(id: string, target?: string) {
    if (this.host.local(id)) {
      if (target !== undefined || !this.host.localAllowed())
        throw Error("本机会话拒绝执行主机重定向");
      return;
    }
    const entry = this.registrations.get(this.host.root(id));
    if (!entry?.members.has(id) || target !== entry.handle)
      throw Error("工具没有绑定到该会话的沙盒");
  }
  detach(id: string) {
    const key = this.host.root(id),
      item = this.registrations.get(key);
    if (item && item.members.delete(id) && !item.members.size) {
      item.off();
      this.registrations.delete(key);
    }
  }
  close() {
    for (const r of this.registrations.values()) r.off();
    this.registrations.clear();
  }
}
