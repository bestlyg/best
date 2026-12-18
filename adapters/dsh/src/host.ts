import { AsyncLocalStorage } from "node:async_hooks";
import { createHash, randomUUID } from "node:crypto";
import { mkdir, readFile, rename, rm, writeFile } from "node:fs/promises";
import { homedir } from "node:os";
import { join, resolve, relative, isAbsolute, sep, posix } from "node:path";
import {
  SandboxConfig,
  type Sandbox,
  type SandboxPlugin,
  type SandboxSession,
  type VolumeMounts,
} from "best-sandbox";
import { diagnoseBackend } from "best-sandbox/backend";
import {
  checked,
  decode,
  initial,
  serialize,
  type Config,
  type Request,
  type Snapshot,
  type Instance,
  type ProcessUsage,
} from "@best-sandbox/ui/model";
import type { SandboxExecutionPolicy } from "@deepseek-ai/dsh-sandbox";

import {
  effectiveToml,
  volumeInfo,
  Workspace,
  HostMeter,
  instanceUsage,
} from "./monitor.js";
const hash = (input: string) =>
  createHash("sha256").update(input).digest("hex");
type Target = { session: string; workspace: string };
export type HostOptions = {
  directory?: string;
  /** Private deployment TOML. Its connection parameters and directory grants cannot be expanded by the UI. */
  base?: string;
  requirements?: string;
  mounts?: (target: Target) => VolumeMounts;
  /** Read a cached provider sample without polling a remote host on every UI refresh. */
  usage?: (
    target: Target & { instanceId?: string },
  ) => ProcessUsage | undefined;
};
export type World = {
  session: SandboxSession;
  policy: SandboxExecutionPolicy;
  scope: string;
  workspace: string;
  box: Sandbox;
  stats: Instance;
  effectiveText: string;
  queue: Promise<void>;
};
export function logical(w: World, path: string, cwd?: string) {
  if (!path || path.includes("\0")) throw Error("无效文件路径");
  const root = w.policy.workspaceRoot;
  const input = path.replaceAll("\\", "/");
  const virtual = (s: string) =>
    s.startsWith("/") && w.stats.mounts.includes("/" + s.split("/")[1]);
  if (virtual(input) || (cwd && virtual(cwd) && !isAbsolute(path))) {
    const dest = posix.resolve("/", cwd ?? ".", input);
    if (!virtual(dest)) throw Error("路径超出已挂载目录");
    return dest;
  }
  const dest = resolve(root, cwd ?? ".", path);
  const rel = relative(root, dest);
  if (rel === ".." || rel.startsWith(".." + sep) || isAbsolute(rel))
    throw Error("路径超出沙盒工作区");
  return posix.join("/workspace", rel.split(sep).join("/"));
}
export function serial<T>(w: World, fn: () => Promise<T>) {
  const result = w.queue.then(fn);
  w.queue = result.then(
    () => {},
    () => {},
  );
  return result;
}
export class SandboxHost {
  private active = new Map<string, Promise<World>>();
  private scopes = new Map<string, string>();
  private ephemeral = new Map<string, string>();
  private context = new AsyncLocalStorage<{ policy: SandboxExecutionPolicy }>();
  private changes = Promise.resolve();
  private closed = false;
  private meter = new HostMeter();
  private directory: string;
  constructor(private opts: HostOptions = {}) {
    this.directory = opts.directory ?? join(homedir(), ".best-sandbox", "dsh");
  }
  private target(p: SandboxExecutionPolicy) {
    if (
      !["read-only", "workspace-write", "danger-full-access"].includes(p.mode)
    )
      throw Error("未知 DSH 权限模式");
    if (!p.sessionId || !isAbsolute(p.workspaceRoot))
      throw Error("缺少 DSH 会话或工作区");
    const workspace = "workspace:" + resolve(p.workspaceRoot);
    const session = "session:" + p.sessionId;
    if (this.scopes.has(session) && this.scopes.get(session) !== workspace)
      throw Error("工作区已切换，请重新打开会话");
    this.scopes.set(session, workspace);
    return { session, workspace };
  }
  run<T>(policy: SandboxExecutionPolicy, next: () => Promise<T>) {
    this.target(policy);
    return this.context.run({ policy }, next);
  }
  withoutPolicy<T>(next: () => Promise<T>) {
    return this.context.exit(next);
  }
  policy() {
    const p = this.context.getStore()?.policy;
    if (!p) throw Error("缺少 DSH 工具上下文，已拒绝访问");
    return p;
  }
  private file(scope: string) {
    return join(
      this.directory,
      scope === "global" ? "global.toml" : hash(scope) + ".toml",
    );
  }
  private async read(scope: string) {
    if (scope.startsWith("session:")) return this.ephemeral.get(scope);
    try {
      return await readFile(this.file(scope), "utf8");
    } catch (e) {
      if ((e as NodeJS.ErrnoException).code !== "ENOENT") throw e;
    }
  }
  private async effective(scope: string) {
    const chain = [...new Set([scope, this.scopes.get(scope), "global"])];
    for (const source of chain)
      if (source) {
        const text = await this.read(source);
        if (text !== undefined)
          return { text, source, revision: hash(source + "\0" + text) };
      }
    const text = serialize(initial);
    return { text, source: "global", revision: hash("default" + text) };
  }
  private async configuration(text: string) {
    const raw = checked(text);
    const base: Config = this.opts.base
      ? checked(await readFile(this.opts.base, "utf8"))
      : {};
    if (
      Object.keys(base).some(
        (k) => !["backend", "mounts", "limits"].includes(k),
      )
    )
      throw Error(
        "授权文件只接受 backend、mounts 和 limits，权限上限请使用 requirements",
      );
    const cap = this.opts.requirements
      ? decode(await readFile(this.opts.requirements, "utf8"))
      : undefined;
    if (raw.env || raw.workspace_commit === "manual")
      throw Error("DSH 不接受脚本环境变量或手动提交");
    if (raw.runtimes && !raw.runtimes.includes("bash"))
      throw Error("DSH 执行器需要 Bash");
    const kind = raw.backend?.type ?? "local";
    const local =
      process.platform === "darwin"
        ? "macos"
        : process.platform === "win32"
          ? "wsl"
          : "linux";
    if (
      ![
        "local",
        local,
        ...(local === "wsl" ? ["projfs", "winfsp"] : []),
      ].includes(kind) &&
      !Object.hasOwn(base.backend ?? {}, kind)
    )
      throw Error("请先由部署方授权该后端");
    // Check every table before any SDK constructor can open a path or credential.
    for (const [k, v] of Object.entries(raw.backend ?? {})) {
      if (k === "type") continue;
      for (const [field, value] of Object.entries(v as Config)) {
        if (field === "volume_mode" || field === "lifecycle") continue;
        if (
          JSON.stringify(base.backend?.[k]?.[field]) !== JSON.stringify(value)
        )
          throw Error("连接参数需要宿主预先批准 · " + k + "." + field);
      }
    }
    for (const [k, spec] of Object.entries(raw.mounts ?? {}) as [
      string,
      Config,
    ][]) {
      const grant = base.mounts?.[k];
      if (
        !grant ||
        grant.type !== "directory" ||
        spec.path !== grant.path ||
        (spec.writable && !grant.writable) ||
        (spec.mode === "bind" && grant.mode !== "bind")
      )
        throw Error("目录或访问方式未授权 · /" + k);
    }
    // Connection settings are fixed by the operator, including omitted executable paths.
    const backend: Config = { type: kind };
    const key = kind === "local" ? local : kind;
    backend[key] = { ...base.backend?.[key], ...raw.backend?.[key] };
    const limits = { ...raw.limits };
    for (const [k, n] of Object.entries(base.limits ?? {}) as [
      string,
      number,
    ][])
      limits[k] = Math.min(n, limits[k] ?? n);
    const config = new SandboxConfig({ ...raw, backend, limits }, cap);
    return { config, raw, key, limits };
  }
  async world() {
    const policy = this.policy();
    const target = this.target(policy);
    if (this.closed) throw Error("沙盒管理器已关闭");
    let live = this.active.get(target.session);
    if (!live) {
      live = this.open(target, policy);
      this.active.set(target.session, live);
      live.catch(() => {
        if (this.active.get(target.session) === live)
          this.active.delete(target.session);
      });
    }
    const w = await live;
    if (w.policy.mode !== policy.mode)
      throw Error("DSH 权限已变化，请先释放原沙盒实例");
    return w;
  }
  private async open(target: Target, policy: SandboxExecutionPolicy) {
    const { config, raw, key, limits } = await this.configuration(
      (await this.effective(target.session)).text,
    );
    const stats: Instance = {
      id: randomUUID(),
      scope: target.session,
      backend: "",
      mounts: [],
      volumes: [],
      workspaceBytes: 0,
      workspaceFiles: 0,
      workspaceLimit: limits.workspace_bytes,
      stdoutBytes: 0,
      stderrBytes: 0,
      elapsedMs: 0,
      executions: 0,
      running: 0,
      age: Date.now(),
      sent: 0,
      received: 0,
      history: [],
    };
    const kinds = new Map<string, string>();
    const plugin: SandboxPlugin = {
      onExecutionStart: (e) => {
        kinds.set(e.callId, e.kind);
        stats.running++;
        if (stats.running === 1) stats.runningSince = Date.now();
      },
      onExecutionEnd: (e) => {
        stats.running--;
        if (stats.running === 0) delete stats.runningSince;
        stats.executions++;
        stats.elapsedMs += Math.round(e.elapsedMs);
        stats.history.unshift({
          endedAt: Date.now(),
          kind: kinds.get(e.callId) ?? "bash",
          status: e.status,
          elapsedMs: Math.round(e.elapsedMs),
        });
        stats.history.length = Math.min(stats.history.length, 20);
        kinds.delete(e.callId);
      },
      onWorkspaceTransfer: (e) => {
        stats.sent += e.sentBytes;
        stats.received += e.receivedBytes;
      },
      onSessionClose: () => {
        const current = this.active.get(target.session);
        void current
          ?.then(
            (w) => {
              if (
                w.stats === stats &&
                this.active.get(target.session) === current
              ) {
                this.active.delete(target.session);
                return w.box.close();
              }
            },
            () => {},
          )
          .catch(() => {});
      },
    };
    const mounts = this.opts.mounts?.(target);
    const box = await config.create({ plugins: [plugin], mounts });
    try {
      const roots = [
        ...Object.keys(mounts ?? {}),
        ...Object.keys(raw.mounts ?? {}).map((n) => "/" + n),
      ];
      const denyWrite =
        policy.mode === "read-only"
          ? ["/workspace", ...roots]
          : policy.mode === "workspace-write"
            ? roots
            : [];
      const session = await box.spawn({
        permissions: { denyWrite },
        mounts: { "/workspace": new Workspace(stats) },
      });
      stats.mounts = session.inspect().mounts;
      stats.volumes = volumeInfo(session, box, raw, mounts);
      stats.backend = box.backend.name;
      return {
        session,
        box,
        stats,
        effectiveText: effectiveToml(raw, key, limits, box, session, mounts),
        policy,
        scope: target.session,
        workspace: target.workspace,
        queue: Promise.resolve(),
      };
    } catch (e) {
      await box.close();
      throw e;
    }
  }
  async release(scope: string, id?: string) {
    const current = this.active.get(scope);
    if (!current) return;
    const w = await current;
    if (id && id !== w.stats.id) throw Error("实例已变化，请刷新");
    await w.box.close();
    if (this.active.get(scope) === current) this.active.delete(scope);
  }
  async disposeSession(id: string) {
    const key = "session:" + id;
    try {
      await this.release(key);
    } finally {
      this.scopes.delete(key);
      this.ephemeral.delete(key);
    }
  }
  async close() {
    this.closed = true;
    await Promise.all([...this.active.keys()].map((s) => this.release(s)));
  }
  request(req: Request): Promise<Snapshot> {
    const result = this.changes.then(() => this.dispatch(req));
    this.changes = result.then(
      () => {},
      () => {},
    );
    return result;
  }
  private async dispatch(req: Request) {
    const { scope, op } = req;
    if (this.closed) throw Error("管理器已关闭");
    const scopes = [
      ...new Set(["global", ...this.scopes.values(), ...this.scopes.keys()]),
    ];
    if (!scopes.includes(scope)) throw Error("配置范围不存在");
    let notice = "";
    let effectiveText: string | undefined;
    if (op === "release" || (op === "preview" && req.id)) {
      if (!req.id) throw Error("缺少实例标识");
      const w = (await Promise.all(this.active.values())).find(
        (w) => w.stats.id === req.id,
      );
      if (!w) throw Error("实例已释放");
      if (op === "preview") effectiveText = w.effectiveText;
      else {
        await this.release(w.scope, req.id);
        notice = "已释放，下一次调用将创建新实例";
      }
    } else if (op === "reset" || op === "save") {
      if ((await this.effective(scope)).revision !== req.revision)
        throw Error("配置已由其他窗口更改，请重新加载");
      const text = op === "reset" ? undefined : req.text;
      if (op === "save") {
        if (typeof text !== "string") throw Error("配置为空");
        const { config } = await this.configuration(text);
        const box = await config.create();
        try {
          const s = await box.spawn();
          await s.close();
        } finally {
          await box.close();
        }
      }
      if (scope.startsWith("session:")) {
        if (text === undefined) this.ephemeral.delete(scope);
        else this.ephemeral.set(scope, text);
      } else {
        await mkdir(this.directory, { recursive: true, mode: 0o700 });
        const path = this.file(scope);
        if (text === undefined) await rm(path, { force: true });
        else {
          const tmp = path + "." + randomUUID();
          try {
            await writeFile(tmp, text, { flag: "wx", mode: 0o600 });
            await rename(tmp, path);
          } finally {
            await rm(tmp, { force: true });
          }
        }
      }
      notice = op === "save" ? "已保存，下次创建实例时生效" : "已恢复继承";
    } else if (op === "check" || op === "probe" || op === "preview") {
      if (typeof req.text !== "string") throw Error("缺少配置");
      const { config, raw, key, limits } = await this.configuration(req.text);
      const box = await config.create();
      try {
        if (op === "preview") {
          const session = await box.spawn();
          effectiveText = effectiveToml(raw, key, limits, box, session);
        } else if (op === "check") {
          const d = diagnoseBackend(box.backend);
          notice = [
            d.missing.length
              ? "缺少 " + d.missing.join("、")
              : "本机依赖检测通过",
            d.manual.length ? "需另行确认 " + d.manual.join("、") : "",
          ]
            .filter(Boolean)
            .join(" · ");
        } else {
          const s = await box.spawn();
          const dirs = (await s.vfs.listDir("/")).map((d) => d.name);
          const r = await s.bash(
            'for d in "$@"; do test -d "$d" && ls -A "$d" >/dev/null || exit 1; done',
            { argv: dirs, timeout: 10, maxOutputBytes: 1024 },
          );
          if (r.exitCode || r.timedOut)
            throw Error("挂载探针失败，请核对驱动与执行权限");
          notice =
            "已在 " + box.backend.name + " 检查目录 · " + dirs.join("、");
        }
      } finally {
        await box.close();
      }
    } else if (op !== "load") throw Error("未知操作");
    const instances = (await Promise.allSettled(this.active.values())).flatMap(
      (r) => {
        if (r.status === "rejected") return [];
        const { stats, session } = r.value;
        return [
          {
            ...stats,
            usage: instanceUsage(() =>
              this.opts.usage?.({
                session: r.value.scope,
                workspace: r.value.workspace,
                instanceId: session.instanceId,
              }),
            ),
            history: [...stats.history],
            age: Math.floor((Date.now() - stats.age) / 1000),
            ...(session.instanceId ? { instanceId: session.instanceId } : {}),
          },
        ];
      },
    );
    const restrictions = [
      "DSH 只允许已授权的连接与目录。workspace-write 仅允许写入 /workspace。",
    ];
    if (this.opts.base) {
      const { limits, mounts } = decode(await readFile(this.opts.base, "utf8"));
      if (limits)
        restrictions.push(
          "宿主资源上限 · " +
            Object.entries(limits)
              .map(([k, v]) => k + " = " + v)
              .join("，"),
        );
      if (mounts)
        restrictions.push(
          "可选目录 · " +
            Object.keys(mounts)
              .map((n) => "/" + n)
              .join("、"),
        );
    }
    if (this.opts.requirements) {
      const { filesystem } = decode(
        await readFile(this.opts.requirements, "utf8"),
      );
      restrictions.push(
        "宿主权限上限 · 禁止读取 " +
          (filesystem?.deny_read?.join("、") || "无额外路径") +
          " · 禁止写入 " +
          (filesystem?.deny_write?.join("、") || "无额外路径"),
      );
    }
    return {
      ...(await this.effective(scope)),
      scope,
      scopes,
      instances,
      notice,
      restrictions,
      hostUsage: this.meter.sample(),
      effectiveText,
    };
  }
}
