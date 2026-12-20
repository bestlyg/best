import type {
  ExecHostRegistry,
  ExecHostTransport,
} from "@deepseek-ai/dsh-exec-host";
import type { SandboxExecutionPolicy } from "@deepseek-ai/dsh-sandbox";
import {
  appendPluginRecord,
  pluginRecordOf,
} from "@deepseek-ai/dsh-session-store";
import { resolveRgPath } from "@deepseek-ai/dsh-util-ripgrep";
import { createHash } from "node:crypto";
import type { HostOptions, SandboxHost } from "./host.js";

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
  jobs?: { list(id: string): { status: string }[] };
  sandboxPolicy: {
    resolve(args: { session: Session }): SandboxExecutionPolicy;
  };
};
const marker = "plugin:best-sandbox/checkpoint";
export async function inherited(session: Session) {
  if (!session.readEvents) return;
  for (let end = session.seq ?? 0; end > 0; end -= 128) {
    const events = await session.readEvents(Math.max(end - 128, 0), end);
    for (let i = events.length - 1; i >= 0; i--) {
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

export function transport(
  host: SandboxHost,
  id: string,
  options: HostOptions,
): ExecHostTransport {
  return {
    async open({ signal }) {
      return host.withSession(id, async (w) => {
        signal.throwIfAborted();
        if (w.stop || w.busy) throw Error("执行环境已有连接，请等待原连接关闭");
        if (w.failed)
          throw Error("上次进程异常退出，请检查最后保存的版本并释放实例");
        const mac = w.box.backend.name === "macos";
        const node =
          options.node ??
          (mac
            ? process.execPath
            : w.box.backend.name === "docker"
              ? "node"
              : "/run/best/node");
        const rg =
          options.ripgrep ?? (mac ? await resolveRgPath() : "/usr/bin/rg");
        const argv = [
          node,
          "../dsh-runtime/daemon.mjs",
          "serve",
          "--stdio",
          "--ripgrep",
          rg,
        ];
        if (w.stop || w.busy || w.terminal) throw Error("执行环境已被占用");
        const p = w.session.startProcess(argv, {
          cwd: "/workspace",
          timeout: 3600,
          maxOutputBytes: 32 << 20,
        });
        const close = () => {
          if (!p.stdin.destroyed) p.stdin.end();
        };
        const finished = p.result
          .then((r) => {
            if (r.exitCode !== 0 || r.outputLimited || r.timedOut)
              throw Error("DSH daemon 未能正常退出，工作区可能未同步");
          })
          .catch((error) => {
            w.failed = true;
            throw error;
          })
          .finally(() => {
            if (w.stop === stop) delete w.stop;
          });
        const stop = async () => {
          close();
          const timer = setTimeout(p.kill, 8000);
          try {
            await finished;
          } finally {
            clearTimeout(timer);
          }
        };
        w.stop = stop;
        return {
          input: p.stdout,
          output: p.stdin,
          security: { kind: "authenticated-transport" as const },
          close,
          ended: finished.then(
            () => new Error("DSH daemon 已退出"),
            () =>
              new Error(
                "沙盒执行连接中断 · " +
                  (host.lastReason(id) ?? "connection_lost"),
              ),
          ),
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
    private options: HostOptions,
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
        transport(this.host, key.slice(8), this.options),
      );
      item = { handle, off, members: new Set() };
      this.registrations.set(key, item);
    }
    item.members.add(id);
    const target: Selection = {
      kind: "exec-host",
      id: item.handle,
      cwd: "/workspace",
    };
    if (this.services.execHostPolicy) {
      this.services.execHostPolicy.setAllowedHosts(session, [target]);
      await this.services.execHostPolicy.setCurrentHost(agent, target, signal);
    } else {
      const cap = await this.services.execHosts.capabilities(
        this.services.execHosts.handle(item.handle),
        { signal: signal ?? new AbortController().signal },
      );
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
