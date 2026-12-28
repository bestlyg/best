import { activeLimits, sessionManager } from "./sandbox-manager.js";
import { openGuest, type Guest } from "./guest-channel.js";
import { Connections } from "./connections.js";
import { VolumeGrants } from "./volume-grants.js";
import { Journal } from "./workspace.js";
import { CubeAdmin } from "./cube.js";
import { resolveRgPath } from "@deepseek-ai/dsh-util-ripgrep";
import { Pool } from "./pool.js";
import { setTimeout as delay } from "node:timers/promises";
import { AsyncLocalStorage } from "node:async_hooks";
import { createHash, randomUUID } from "node:crypto";
import { existsSync, readFileSync } from "node:fs";
import {
  access as fsAccess,
  constants,
  lstat,
  mkdir,
  readFile,
  realpath,
  rename,
  rm,
  writeFile,
} from "node:fs/promises";
import { homedir } from "node:os";
import {
  dirname,
  join,
  resolve,
  relative,
  isAbsolute,
  sep,
  posix,
} from "node:path";
import { SandboxConfig, type Sandbox, type SandboxPlugin, type SessionInvalidatedEvent, type SandboxSession } from "best-sandbox";
import { MemoryVolume, VolumeCapabilities, type VolumeMounts, type Volume } from "best-vfs";
import { diagnoseBackend } from "best-sandbox/backend";
import {
  checked,
  defaultDshCwd,
  dshInitial,
  dshDraft,
  type DshControls,
  connectionFields,
  fields,
  volumeTypes,
  volumeNameIssue,
  decode,
  parseTable,
  hostToml,
  resolveScope,
  fieldPaths,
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
  PrivateMemoryVolume,
  HostMeter,
  instanceUsage,
} from "./monitor.js";
const hash = (input: string) =>
  createHash("sha256").update(input).digest("hex");
type Target = { session: string; workspace: string };
type Settings = NonNullable<ReturnType<typeof dshDraft>["settings"]>;
const access = ["read-only", "workspace-write", "danger-full-access"];
type HostSession = {
  followsDefault?: boolean;
  started?: boolean;
  transitionError?: Error;
  workspace: string;
  policy: SandboxExecutionPolicy;
  adjustment?: { parent: string; limits: Record<string, number> };
};
export type HostOptions = {
  directory?: string;
  mode?: "provider" | "native";
  presets?: Record<string, string>;
  /** Approved alternatives for the endpoint and credentials pinned in base. */
  templates?: Partial<Record<"cube" | "e2b", readonly string[]>>;
  forkPolicy?: "copy" | "share";
  prepare?: (
    target: Target,
    ...args: Parameters<NonNullable<SandboxPlugin["onBeforeExecute"]>>
  ) => ReturnType<NonNullable<SandboxPlugin["onBeforeExecute"]>>;
  onInvalidated?: (target: Target, event: SessionInvalidatedEvent) => void;
  /** Explicit deployment limits also cap the owner-editable manager settings. */
  maxInstances?: number;
  idleSeconds?: number;
  ripgrep?: string;
  node?: string;
  terminal?: boolean;
  /** Include the Node PTC runtime in a manual Provider deployment. */
  ptc?: boolean;
  /** Allow the owner to use DSH's original host for private native sessions. */
  allowLocalHost?: boolean;
  /** Disable the session-scoped sandbox_manager tool when set to false. */
  allowAgentManagement?: boolean;
  /** Separate private state for each trusted owner. */
  ownerKey?: string;

  /** Private deployment TOML. UI grants cannot override fixed directories or connection parameters. */
  base?: string;
  /** Allow owner-managed data sources alongside fixed grants. Default on for unmanaged native profiles only. */
  allowVolumeManagement?: boolean;
  /** Allow the owner to edit fixed directory grants declared in base directly from the UI. Defaults to true when volume management is enabled. */
  allowAdminMountEdit?: boolean;
  /** Allow the owner to manage Docker and remote connections outside the fixed operator list. */
  allowBackendManagement?: boolean;
  requirements?: string;
  mounts?: (target: Target) => VolumeMounts | Promise<VolumeMounts>;
  /** Optional read-only mounts provided by sibling DSH plugins (e.g. @best-memory/dsh -> /memory). */
  pluginMounts?: (
    target: Target,
    taken: ReadonlySet<string>,
  ) => VolumeMounts | Promise<VolumeMounts>;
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
  cwd: `/${string}`;
  writeMount?: `/${string}`;
  privateMount?: `/${string}`;
  capabilities: VolumeCapabilities;
  journal?: Journal;
  untrack: () => void;
  touched: number;
  busy: number;
  bound?: number;
  stop?: () => Promise<void>;
  guest?: Guest;
  opening?: Promise<Guest>;
  refreshLimits?: boolean;
  terminal?: boolean;
  failed?: boolean;
};
export function logical(w: World, path: string, cwd?: string) {
  if (!path || path.includes("\0")) throw Error("无效文件路径");
  const root = w.policy.workspaceRoot;
  const input = path.replaceAll("\\", "/");
  const virtual = (s: string) =>
    s.startsWith("/") && w.stats.mounts.includes("/" + s.split("/")[1]);
  if (w.cwd === "/" && input === "/") return "/";
  if (
    virtual(input) ||
    (cwd &&
      (virtual(cwd) || (w.cwd === "/" && cwd === "/")) &&
      !isAbsolute(path))
  ) {
    const dest = posix.resolve("/", cwd ?? ".", input);
    if (!virtual(dest) && !(dest === "/" && w.cwd === "/"))
      throw Error("路径超出已挂载目录");
    return dest;
  }
  const dest = resolve(root, cwd ?? ".", path);
  const rel = relative(root, dest);
  if (rel === ".." || rel.startsWith(".." + sep) || isAbsolute(rel))
    throw Error("路径超出沙盒工作区");
  const pathInView = posix.join(w.cwd, rel.split(sep).join("/"));
  if (w.cwd === "/" && pathInView !== "/" && !virtual(pathInView))
    throw Error("路径超出已挂载目录");
  return pathInView;
}
export function serial<T>(w: World, fn: () => Promise<T>) {
  w.busy++;
  const result = w.queue.then(fn).finally(() => {
    w.touched = Date.now();
    w.busy--;
  });
  w.queue = result.then(
    () => {},
    () => {},
  );
  return result;
}
export class SandboxHost {
  private pool = new Pool();
  private switching = new Map<string, AbortController>();
  private draining = new Map<string, Promise<void>>();
  private reservations = Promise.resolve();
  private timer?: NodeJS.Timeout;
  private sessions = new Map<string, HostSession>();
  private retired = new Set<string>();
  private aliases = new Map<string, string>();
  private forks = new Map<string, { source: string; version?: string }>();
  private reasons = new Map<string, SessionInvalidatedEvent["reason"]>();
  private controls: DshControls;
  private localSessions = new Set<string>();
  private turns = new Set<string>();
  private selections = new Map<string, string>();
  private active = new Map<string, Promise<World>>();
  private ephemeral = new Map<string, string>();
  private knownCwds = new Map<string, string>();
  private defaultCwd: string = dshInitial.cwd;
  private context = new AsyncLocalStorage<{
    policy: SandboxExecutionPolicy;
    bound?: World;
  }>();
  private changes = Promise.resolve();
  private closed = false;
  private meter = new HostMeter();
  private directory: string;
  private volumes?: VolumeGrants;
  private connections?: Connections;
  constructor(
    private opts: HostOptions = {},
    private readonly hasJob: (
      id: string,
      shellOnly?: boolean,
    ) => boolean = () => false,
    private readonly onRoute?: (id: string) => void,
  ) {
    this.directory = opts.directory ?? join(homedir(), ".best-sandbox", "dsh");
    if (
      opts.allowAgentManagement !== undefined &&
      typeof opts.allowAgentManagement !== "boolean"
    )
      throw Error("allowAgentManagement 必须是布尔值");
    if (
      opts.mode !== undefined &&
      opts.mode !== "provider" &&
      opts.mode !== "native"
    )
      throw Error("未知接入模式");
    if (
      opts.forkPolicy !== undefined &&
      !["copy", "share"].includes(opts.forkPolicy)
    )
      throw Error("未知分支策略");
    for (const values of Object.values(opts.templates ?? {}))
      if (
        !Array.isArray(values) ||
        values.some((v) => typeof v !== "string" || !v.trim())
      )
        throw Error("模板名单无效");
    const stateRoot = this.directory;
    if (opts.ownerKey)
      this.directory = join(this.directory, hash(opts.ownerKey));
    if (
      opts.allowLocalHost !== undefined &&
      typeof opts.allowLocalHost !== "boolean"
    )
      throw Error("allowLocalHost 必须是布尔值");
    const capacity = opts.maxInstances ?? 16,
      idleSeconds = opts.idleSeconds ?? 300;
    for (const n of [capacity, idleSeconds])
      if (!Number.isSafeInteger(n) || n < 1) throw Error("实例限制无效");
    this.controls = {
      capacity,
      idleSeconds,
      managerLimits: {
        max_instances: opts.maxInstances,
        idle_seconds: opts.idleSeconds,
      },
      localHost: this.localAllowed(),
      routing: this.canConfigureRouting()
        ? {
            defaultHost: this.localAllowed() ? "local" : "sandbox",
            showSwitcher: false,
          }
        : undefined,
    };
    const personal = opts.mode === "native" && !opts.base && !opts.requirements;
    if (
      opts.allowBackendManagement === true ||
      (personal && opts.allowBackendManagement === undefined)
    )
      this.connections = new Connections(this.directory, this.needsNode);
    if (
      opts.allowVolumeManagement === true ||
      (personal && opts.allowVolumeManagement === undefined)
    )
      this.volumes = new VolumeGrants(
        this.directory,
        stateRoot,
        [opts.base, opts.requirements].filter((s): s is string => !!s),
      );
    // A profile with an earlier explicit routing choice must never silently
    // fall back to local execution. Only global.toml supplies settings.
    if (
      this.controls.routing &&
      existsSync(join(this.directory, "routing.json"))
    )
      this.controls.routing.defaultHost = "sandbox";
    try {
      const text = readFileSync(this.file("global"), "utf8");
      const parsed = dshDraft(text, this.controls);
      this.defaultCwd = parsed.sandbox.cwd ?? defaultDshCwd;
      this.applySettings(parsed.settings!);
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code !== "ENOENT") {
        if (this.controls.routing)
          this.controls.routing.defaultHost = "sandbox";
        console.warn("无法读取 DSH 全局设置，已使用沙盒和宿主实例限制");
      }
      this.defaultCwd = dshInitial.cwd;
      this.applySettings(dshDraft(serialize({}), this.controls).settings!);
    }
  }
  private applySettings({ manager, routing }: Settings) {
    this.controls.capacity = manager.max_instances;
    if (routing) {
      this.controls.routing = {
        defaultHost: routing.default_host,
        showSwitcher: routing.show_switcher,
      };
      // New-session can reuse an empty composer. Never move a used session.
      for (const [key, member] of this.sessions) {
        if (!member.followsDefault) continue;
        const id = key.slice(8);
        const local = routing.default_host === "local";
        if (this.local(id) === local || this.routeInfo(id).locked) continue;
        if (local) this.localSessions.add(key);
        else this.localSessions.delete(key);
        this.onRoute?.(id);
      }
    }
    if (
      this.closed ||
      (this.timer && this.controls.idleSeconds === manager.idle_seconds)
    )
      return;
    this.controls.idleSeconds = manager.idle_seconds;
    clearInterval(this.timer);
    this.timer = setInterval(
      () => {
        void this.reap().catch(() =>
          console.warn("BestSandbox idle cleanup failed"),
        );
      },
      Math.min(15000, this.controls.idleSeconds * 1000),
    ).unref();
  }
  private async reap() {
    for (const pending of this.active.values()) {
      const w = await pending.catch(() => undefined);
      if (
        w &&
        this.canRelease(w) &&
        Date.now() - w.touched >= this.controls.idleSeconds * 1000
      )
        await this.release(w.scope, w.stats.id, true);
    }
  }
  attach(
    p: SandboxExecutionPolicy,
    parent?: string,
    share = false,
    version?: string,
    resumeSandbox = false,
    followsDefault = true,
  ) {
    const fresh = !this.sessions.has("session:" + p.sessionId);
    const child = this.target(p);
    const source =
      parent && parent !== p.sessionId
        ? (this.aliases.get("session:" + parent) ?? "session:" + parent)
        : undefined;
    const localParent = !!source && this.localSessions.has(source);
    if (
      fresh &&
      (!source || localParent) &&
      !version &&
      !resumeSandbox &&
      this.localAllowed()
    ) {
      if (!source && followsDefault)
        this.sessions.get(child.session)!.followsDefault = true;
      if (this.controls.routing?.defaultHost === "local")
        this.localSessions.add(child.session);
    }
    this.setMode(p.sessionId!, p.mode);
    this.retired.delete(child.session);
    if (source) {
      const parentSession = this.sessions.get(source);
      if (parentSession && parentSession.workspace !== child.workspace)
        throw Error("不能跨工作区继承");
      share = share || this.opts.forkPolicy === "share";
      if (share && !localParent) {
        const original = parentSession?.policy;
        if (!original || original.mode !== p.mode)
          throw Error("父会话不存在或权限不同");
        this.aliases.set(child.session, source);
      } else if (!localParent || version)
        this.forks.set(child.session, { source, version });
      const preset = this.selections.get(source);
      if (preset && !share && !this.local(p.sessionId!))
        this.select(p.sessionId!, preset);
    }
  }
  beginTurn(id: string) {
    const member = this.sessions.get("session:" + id);
    if (member) {
      delete member.followsDefault;
      member.started = true;
    }
    this.turns.add(id);
  }
  markStarted(id: string) {
    const member = this.sessions.get("session:" + id);
    if (member) member.started = true;
  }
  endTurn(id: string) {
    this.turns.delete(id);
  }
  localAllowed() {
    return this.opts.mode === "native" && this.opts.allowLocalHost === true;
  }
  local(id: string) {
    return this.localSessions.has("session:" + id);
  }
  registered(id: string) {
    return this.sessions.has("session:" + id);
  }
  occupied(id: string) {
    return this.members(id).some(
      (member) => this.turns.has(member) || this.hasJob(member),
    );
  }
  private canRelease(w: World) {
    return (
      !w.busy &&
      !w.bound &&
      !w.terminal &&
      !w.guest?.terminals.size &&
      ((!w.stop && !w.stats.running) || !!w.guest) &&
      !this.occupied(w.scope.slice(8)) &&
      !this.draining.has(w.scope)
    );
  }
  private canConfigureRouting() {
    return this.localAllowed() || this.presets().length > 0;
  }
  showSwitcher() {
    return this.controls.routing?.showSwitcher ?? false;
  }
  routeInfo(id: string, live?: World) {
    const scope = "session:" + id;
    return {
      local: this.local(id),
      localAllowed: this.localAllowed(),
      showSwitcher: this.showSwitcher(),
      started: !!this.sessions.get(scope)?.started,
      instanceId: live?.stats.id,
      registered: this.sessions.has(scope),
      locked:
        (this.active.has(scope) &&
          (!live || live.failed || !this.canRelease(live))) ||
        this.draining.has(scope) ||
        this.occupied(id) ||
        this.aliases.has(scope) ||
        this.members(id).length > 1,
    };
  }
  async switchEnvironment(
    id: string,
    local: boolean,
    preset?: string,
    instance?: string,
  ) {
    if (local && !this.localAllowed()) throw Error("宿主未允许本机执行");
    if (!this.showSwitcher()) throw Error("请先在沙盒配置中开启执行环境切换");
    if (preset && (local || !Object.hasOwn(this.opts.presets ?? {}, preset)))
      throw Error("未知环境");
    const w = await this.live(id);
    const state = this.routeInfo(id, w);
    if (!state.registered) throw Error("请等待 DSH 注册会话");
    if (state.locked)
      throw Error("请先结束当前任务或关闭终端。共享会话不能切换主机");
    if (w?.stats.id !== instance) throw Error("实例已变化，请刷新后切换");
    if (
      local === state.local &&
      (local || this.selected(id) === (preset || undefined))
    ) {
      delete this.sessions.get("session:" + id)?.followsDefault;
      return;
    }
    if (w) await this.release(w.scope, w.stats.id, true);
    if (!this.showSwitcher()) throw Error("执行环境切换已关闭");
    this.route(id, local);
    if (!local) this.select(id, preset ?? "");
  }
  route(id: string, local: boolean) {
    const state = this.routeInfo(id);
    if (!state.registered) throw Error("请等待 DSH 注册会话");
    if (state.locked)
      throw Error("请先结束当前任务并释放实例。共享会话不能切换主机");
    if (local && !state.localAllowed) throw Error("宿主未允许本机执行");
    const key = "session:" + id;
    delete this.sessions.get(key)?.adjustment;
    delete this.sessions.get(key)?.followsDefault;
    if (local) this.localSessions.add(key);
    else this.localSessions.delete(key);
    this.onRoute?.(id);
  }
  lastReason(id: string) {
    return this.reasons.get(this.root(id));
  }
  // Only authoritative DSH events and step snapshots may update a binding.
  // A late tool invocation must never restore its old mode.
  setMode(id: string, mode: SandboxExecutionPolicy["mode"]) {
    const key = "session:" + id,
      member = this.sessions.get(key);
    if (!member || member.policy.mode === mode) return;
    if (!access.includes(mode)) throw Error("未知 DSH 权限模式");
    const downgrade = access.indexOf(mode) < access.indexOf(member.policy.mode);
    member.policy = { ...member.policy, mode };
    const scope = this.root(id);
    // A child cannot upgrade the parent. Revoke outstanding calls on the
    // shared transport if a child loses access.
    if (scope !== key && !downgrade) return;
    const pending = this.switching.get(scope);
    if (pending) {
      if (downgrade) pending.abort();
      return;
    }
    const current = this.active.get(scope);
    if (!current || this.local(id) || this.draining.has(scope)) return;
    const owner = this.sessions.get(scope)!;
    const control = new AbortController();
    if (downgrade) control.abort();
    const task = current
      .then(async (w) => {
        if (this.active.get(scope) !== current) return;
        try {
          await this.retireForMode(w, control.signal);
        } finally {
          w.untrack();
        }
      })
      .catch((cause) => {
        owner.transitionError = new Error(
          "沙盒权限切换失败，请检查工作区检查点和执行环境",
          { cause },
        );
      })
      .finally(() => {
        if (this.active.get(scope) === current) this.active.delete(scope);
        this.switching.delete(scope);
        this.draining.delete(scope);
      });
    this.switching.set(scope, control);
    this.draining.set(scope, task);
  }
  private async retireForMode(w: World, revoke: AbortSignal) {
    const busy = () =>
      w.busy ||
      w.bound ||
      (!w.guest && !w.terminal && w.stats.running) ||
      this.members(w.scope.slice(8)).some((id) => this.hasJob(id, true));
    // Never wait for the Agent turn. A revocation interrupts an upgrade
    // waiting for an existing tool or background shell.
    while (!revoke.aborted && busy())
      await delay(50, undefined, { signal: revoke }).catch(() => {});
    if (
      w.terminal ||
      w.failed ||
      busy() ||
      (revoke.aborted && w.guest?.terminals.size)
    ) {
      // An aborted guest's launch snapshot can predate a retained PTC
      // checkpoint. Never save that stale copy on top of the checkpoint.
      const staged = !!w.guest || w.terminal || w.failed;
      await w.session.invalidate("permission_revoked");
      if (!staged) await w.journal?.backupWorkspace();
      return;
    }
    try {
      await w.stop?.();
      await w.journal?.save(w.session);
    } finally {
      if (revoke.aborted) await w.session.invalidate("permission_revoked");
      else await w.session.close();
    }
  }
  async ready(id: string) {
    const scope = this.root(id);
    while (this.draining.has(scope)) await this.draining.get(scope);
    const owner = this.sessions.get(scope);
    if (owner?.transitionError) throw owner.transitionError;
    if (
      !owner ||
      owner.policy.mode !== this.sessions.get("session:" + id)?.policy.mode
    )
      throw Error("共享会话权限与父会话不一致");
    return owner.policy;
  }
  async bound<T>(id: string, nested: boolean, call: (w: World) => Promise<T>) {
    // Only a call already pinned to the old, less privileged world can
    // re-enter during an upgrade. Waiting here would block its own parent.
    const context = this.context.getStore();
    if (
      nested &&
      this.switching.has(this.root(id)) &&
      (!context?.bound || context.policy.sessionId !== id)
    )
      throw Error("权限切换中，不能从旧进程调用工具");
    return this.withSession(id, async (w) => {
      w.bound = (w.bound ?? 0) + 1;
      try {
        return await this.context.run({ policy: this.policy(), bound: w }, () =>
          call(w),
        );
      } finally {
        w.bound--;
      }
    });
  }
  async invalidate(id: string, reason: SessionInvalidatedEvent["reason"]) {
    const world = await this.live(id);
    if (!world) return;
    await world.session.invalidate(reason);
    await this.draining.get(world.scope);
    world.untrack();
  }
  select(id: string, name: string) {
    const key = "session:" + id;
    if (!this.sessions.has(key)) throw Error("会话尚未注册");
    if (this.routeInfo(id).locked || this.local(id))
      throw Error("当前环境已锁定");
    if (name && !Object.hasOwn(this.opts.presets ?? {}, name))
      throw Error("未知环境");
    delete this.sessions.get(key)?.adjustment;
    delete this.sessions.get(key)?.followsDefault;
    if (!name) {
      if (this.selections.delete(key)) this.ephemeral.delete(key);
      return;
    }
    this.ephemeral.set(key, this.opts.presets![name]);
    this.selections.set(key, name);
  }
  private get needsNode() {
    return this.opts.mode === "native" || this.opts.ptc === true;
  }
  guest(w: World) {
    if (!this.needsNode) throw Error("Provider 模式需要显式启用 ptc");
    return openGuest(w, this.opts);
  }
  async checkpoint(id: string, turn?: string) {
    await this.ready(id);
    const w = await this.active.get(this.root(id));
    if (!w) return;
    const journal = w.journal;
    if (w.terminal) throw Error("请先关闭终端");
    if (w.guest?.workers.size || w.guest?.terminals.size) {
      const volume = w.guest.view.privateVolume;
      if (!journal || !volume || !w.privateMount) return;
      if (
        w.session.scope.permissions.denyRead.some(
          (p) => p === w.privateMount || p.startsWith(w.privateMount + "/"),
        )
      )
        return;
      return serial(w, () =>
        journal.backup(volume, turn, w.session.scope.limits),
      );
    }
    await w.stop?.();
    if (journal) return serial(w, () => journal.save(w.session, turn));
  }
  async checkpointIdleTerminal(id: string) {
    const w = await this.live(id);
    if (
      !w ||
      !w.guest ||
      w.guest.terminals.size ||
      w.guest.workers.size ||
      w.busy ||
      w.bound ||
      w.failed ||
      w.terminal ||
      this.occupied(id) ||
      this.draining.has(w.scope)
    )
      return;
    await this.checkpoint(id);
  }
  members(id: string) {
    const root = this.root(id);
    return [
      root.slice(8),
      ...[...this.aliases]
        .filter(([, v]) => v === root)
        .map(([key]) => key.slice(8)),
    ];
  }
  root(id: string) {
    return this.aliases.get("session:" + id) ?? "session:" + id;
  }
  async withSession<T>(
    id: string,
    fn: (w: World) => Promise<T>,
    instanceId?: string,
  ) {
    const p = this.sessions.get("session:" + id)?.policy;
    if (!p) throw Error("会话尚未注册");
    // PTC and the ExecHost transport can re-enter from a running tool. Pin
    // them to that world rather than waiting for their own upgrade to finish.
    const context = this.context.getStore();
    const bound = context?.bound;
    if (
      bound &&
      (context.policy.sessionId === id || bound.scope === "session:" + id)
    ) {
      if (
        this.switching.get(bound.scope)?.signal.aborted ||
        (await this.live(id)) !== bound
      )
        throw Error("原执行环境已失效");
      if (instanceId && bound.stats.id !== instanceId)
        throw Error("实例已变化，请刷新");
      return fn(bound);
    }
    return this.run(p, async () => fn(await this.world(instanceId)));
  }
  selected(id: string) {
    return this.selections.get(this.root(id));
  }
  presets() {
    return Object.keys(this.opts.presets ?? {});
  }
  async live(id: string) {
    return this.active.get(this.root(id));
  }
  knownCwd(id: string): string {
    return this.knownCwds.get(this.root(id)) ?? this.defaultCwd;
  }
  async configuredCwd(id: string): Promise<string> {
    const live = await this.live(id);
    if (live) return live.cwd;
    const scope = this.root(id);
    const cwd =
      decode((await this.effective(scope)).text).cwd ?? defaultDshCwd;
    this.knownCwds.set(scope, cwd);
    return cwd;
  }
  private target(p: SandboxExecutionPolicy) {
    if (!access.includes(p.mode)) throw Error("未知 DSH 权限模式");
    if (!p.sessionId || !isAbsolute(p.workspaceRoot))
      throw Error("缺少 DSH 会话或工作区");
    const workspace = "workspace:" + resolve(p.workspaceRoot);
    const session = "session:" + p.sessionId;
    const registered = this.sessions.get(session);
    if (registered && registered.workspace !== workspace)
      throw Error("工作区已切换，请重新打开会话");
    if (!registered) this.sessions.set(session, { workspace, policy: p });
    return { session, workspace };
  }
  run<T>(policy: SandboxExecutionPolicy, next: () => Promise<T>) {
    const { session } = this.target(policy);
    if (this.sessions.get(session)?.policy.mode !== policy.mode)
      return Promise.reject(new Error("DSH 权限已变化"));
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
  private async inherited(scope: string, editable = false) {
    const workspace = this.sessions.get(scope)?.workspace;
    const chain = [
      ...new Set(["global", ...(workspace ? [workspace] : []), scope]),
    ];
    const revisions: (string | undefined)[] = [];
    const origins: Record<string, string> = {};
    let parent: Config = {};
    let source = "global";
    for (const key of chain) {
      const saved = await this.read(key);
      revisions.push(key, saved);
      const global = key === "global";
      const current = key === scope;
      const local = saved ?? serialize(global ? dshInitial : {});
      if (saved !== undefined) source = key;
      const revision = hash(JSON.stringify(revisions));
      try {
        const draft = dshDraft(local, global ? this.controls : undefined);
        const merged = global
          ? draft.sandbox
          : resolveScope(parent, draft.sandbox);
        if (current) {
          const text = global ? draft.text : serialize(merged);
          // The editor gets the local delta and read-only context separately.
          // Only sandbox values may cross the boundary into a child scope.
          return {
            text,
            scopeText: draft.text,
            parent: global ? undefined : parent,
            origins,
            revision,
            source,
          };
        }
        for (const path of fieldPaths(draft.sandbox)) origins[path] = key;
        if (draft.sandbox.permissions && !draft.sandbox.default_permissions)
          delete origins.default_permissions;
        parent = merged;
      } catch (err) {
        // A broken local layer can be repaired or reset, never executed.
        if (!current || !editable) throw err;
        return {
          text: local,
          scopeText: local,
          parent: global ? undefined : parent,
          origins,
          revision,
          source,
        };
      }
    }
    throw Error("配置范围不存在");
  }
  private async effective(scope: string, editable = false) {
    const session = this.sessions.get(scope);
    if (!session?.adjustment) return this.inherited(scope, editable);
    const { layer, overrides } = await this.agentLayer(scope, session);
    if (!overrides) return layer;
    const adjust = (text: string) => {
      const raw = decode(text);
      return serialize({ ...raw, limits: { ...raw.limits, ...overrides } });
    };
    const text = adjust(layer.text);
    return {
      ...layer,
      text,
      scopeText: adjust(layer.scopeText),
      source: scope,
      revision: hash(layer.revision + "\0" + text),
    };
  }

  private async agentLayer(scope: string, session: HostSession) {
    const saved = session.adjustment;
    const layer = await this.inherited(scope);
    const admin = this.opts.base
      ? (checked(await readFile(this.opts.base, "utf8")).limits ?? {})
      : {};
    if (session !== this.sessions.get(scope) || saved !== session.adjustment)
      throw Error("沙盒配置已变化，请重新加载");
    // Saving only manager or routing changes the global file revision, but
    // leaves the sandbox and its approved session overrides unchanged.
    const parent = hash(JSON.stringify([layer.source, layer.text, admin]));
    if (saved && saved.parent !== parent) delete session.adjustment;
    return {
      layer,
      parent,
      admin,
      overrides: saved?.parent === parent ? saved.limits : undefined,
    };
  }
  // Derive identity from DSH, never accept an agent-supplied target. Recheck
  // both configuration and identity after approval, outside the approval wait.
  private async agentState(id: string) {
    const scope = "session:" + id;
    const session = this.sessions.get(scope);
    if (
      this.closed ||
      this.opts.allowAgentManagement === false ||
      !session ||
      this.local(id) ||
      this.retired.has(scope)
    )
      throw Error("当前会话没有可管理的沙盒");
    const { layer, admin, parent, overrides } = await this.agentLayer(
      scope,
      session,
    );
    const pending = this.active.get(scope);
    const world = await pending;
    if (this.root(id) !== scope || this.members(id).length !== 1)
      throw Error("共享工作区不允许 Agent 调节参数");
    if (
      this.closed ||
      session !== this.sessions.get(scope) ||
      this.retired.has(scope) ||
      this.local(id) ||
      pending !== this.active.get(scope) ||
      world?.terminal ||
      world?.failed ||
      session.transitionError ||
      this.draining.has(scope)
    )
      throw Error("沙盒当前不可调整");
    const raw = decode(layer.text);
    const manager = sessionManager(raw.limits ?? {}, admin, overrides ?? {});
    const { policy } = session;
    return {
      session,
      manager,
      // Expose only logical names and requested access. No deployment catalog,
      // local paths, credentials, session IDs or connection options.
      configured: {
        scope: layer.source.split(":")[0],
        backend: fields.backend.properties.type.enum.includes(raw.backend?.type)
          ? raw.backend.type
          : "local",
        mounts: Object.entries(raw.mounts ?? {})
          .filter(
            ([name, spec]) =>
              !volumeNameIssue(name) &&
              ((spec as Config)?.type === "directory" ||
                Object.hasOwn(volumeTypes, (spec as Config)?.type)) &&
              world?.stats.mounts.includes("/" + name) &&
              !world.session.scope.permissions.denies("/" + name),
          )
          .map(([name, spec]) => ({
            path: "/" + name,
            type: (spec as Config).type,
            write_requested: (spec as Config).writable === true,
          })),
      },
      mode: policy.mode,
      world,
      parent,
      revision: hash(
        JSON.stringify([parent, overrides, policy.mode, policy.workspaceRoot]),
      ),
    };
  }
  async manage(
    id: string,
    request: unknown,
    approve: (
      diff: Record<string, number[]>,
      mode: SandboxExecutionPolicy["mode"],
    ) => Promise<void>,
    signal: AbortSignal,
  ) {
    const state = () =>
      this.agentState(id).catch(() => {
        throw Error("仅可管理当前独立沙盒会话，请检查执行环境和宿主配置");
      });
    signal.throwIfAborted();
    const before = await state();
    const current = before.manager.handle({ action: "inspect" }).limits;
    const previewOnly =
      !!request &&
      typeof request === "object" &&
      Object.keys(request).length === 1 &&
      Object.hasOwn(request, "action") &&
      (request as Config).action === "preview";
    const result = before.manager.handle(
      previewOnly ? { action: "preview", limits: current } : request,
    );
    const { action, limits, defaults, changed } = result;
    const active = before.world
      ? activeLimits(before.world.session.scope.limits)
      : undefined;
    const different =
      active && Object.keys(limits).some((k) => limits[k] !== active[k]);
    const commit = changed && (action === "update" || action === "reset");
    signal.throwIfAborted();
    if (commit) {
      const diff = Object.fromEntries(
        Object.keys(limits)
          .filter((k) => limits[k] !== current[k])
          .map((k) => [k, [current[k], limits[k]]]),
      );
      await approve(diff, before.mode);
      signal.throwIfAborted();
      await this.change(async () => {
        const next = await state();
        signal.throwIfAborted();
        if (
          next.session !== before.session ||
          next.revision !== before.revision ||
          next.world !== before.world
        )
          throw Error("沙盒配置已变化，请重新 inspect");
        const patch = Object.fromEntries(
          Object.entries(limits).filter(([k, v]) => v !== defaults[k]),
        );
        if (Object.keys(patch).length)
          next.session.adjustment = {
            parent: next.parent,
            limits: patch,
          };
        else delete next.session.adjustment;
        if (next.world) next.world.refreshLimits = different;
      });
    }
    const world = before.world;
    const pending = world?.refreshLimits;
    return {
      ...result,
      application:
        action === "preview"
          ? "preview"
          : pending
            ? "after_turn"
            : before.world && !different
              ? "current"
              : "next_instance",
      active_limits: active,
      permission: before.mode,
      backend: before.world?.stats.backend,
      ...(action === "inspect" || action === "preview"
        ? {
            configuration: {
              saved: before.configured,
              active: world
                ? {
                    backend: world.stats.backend,
                    cwd: world.session.scope.permissions.denies(world.cwd)
                      ? undefined
                      : world.cwd,
                    private_volume: !!world.journal,
                    network: world.session.scope.permissions.network,
                    mounts: world.stats.volumes
                      .filter(
                        (v) =>
                          v.path !== "/dsh-runtime" &&
                          !world.session.scope.permissions.denies(v.path),
                      )
                      .map(({ path, type, mode, access }) => ({
                        path,
                        type,
                        mode,
                        access,
                      })),
                  }
                : null,
              execution_host: "BestSandbox",
              owner_can_select_local:
                this.localAllowed() && this.showSwitcher(),
              owner_can_add_sources: !!this.volumes,
              owner_can_add_connections: !!this.connections,
              local_only_tools:
                this.opts.mode === "native"
                  ? ["plugin_manager", "validate_dsh_ui"]
                  : [],
              owner_controls: {
                execution: this.canConfigureRouting()
                  ? "沙盒配置 → 全局默认 → 基础配置 → 会话执行环境"
                  : undefined,
                backend: "沙盒配置 → 基础配置 → 运行环境",
                mounts: this.volumes
                  ? "沙盒配置 → 文件挂载 → 新建数据卷 → 数据卷类型"
                  : "沙盒配置 → 文件挂载 → 选择管理员授权的数据卷",
                cwd: "沙盒配置 → 文件挂载 → 默认工作目录",
                policy: "沙盒配置 → 权限策略",
                limits: "沙盒配置 → 资源限制",
                diagnostics: "宿主管理 → 检测工具、文件挂载 → 测试挂载",
                apply:
                  "先选配置范围并保存。已有实例保留原配置，空闲时保存并释放后重建。",
              },
              agent_can_change: ["limits"],
            },
          }
        : {}),
      ...(pending
        ? {
            next_step:
              "Finish this turn. Changes apply after background jobs stop and the next instance starts. PTC variables are not preserved.",
          }
        : {}),
    };
  }

  private sessionMounts(raw: Config, provided: VolumeMounts, stats?: Instance) {
    const cwd: `/${string}` = raw.cwd ?? defaultDshCwd;
    const sessionEntry = Object.entries(raw.mounts ?? {}).find(
      ([, spec]) => (spec as Config)?.type === "session",
    ) as [string, Config] | undefined;
    const sessionPath = sessionEntry
      ? (`/${sessionEntry[0]}` as `/${string}`)
      : undefined;
    const privateMount =
      sessionPath && !Object.hasOwn(provided, sessionPath)
        ? sessionPath
        : undefined;
    const supplied =
      Object.hasOwn(provided, cwd) ||
      Object.hasOwn(raw.mounts ?? {}, cwd.slice(1));
    if (cwd !== "/" && !supplied && (stats || !this.opts.mounts))
      throw Error("工作目录未挂载 · " + cwd);
    const memory = privateMount
      ? stats
        ? new PrivateMemoryVolume(stats)
        : new MemoryVolume(
            {},
            { capabilities: VolumeCapabilities.readWrite() },
          )
      : undefined;
    const bindings: VolumeMounts =
      privateMount && memory
        ? { ...provided, [privateMount]: memory }
        : provided;
    return { cwd, privateMount, memory, bindings };
  }
  private async configuration(text: string) {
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
    const connections = await this.connections?.read(base.backend);
    const approved = { ...connections?.approved, ...base.backend };
    const raw = checked(text, Object.keys(approved), !!this.volumes, true);
    const cap = this.opts.requirements
      ? parseTable(await readFile(this.opts.requirements, "utf8"))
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
    if (this.needsNode && kind === "agentenv")
      throw Error(
        "AgentENV 不支持 DSH 交互进程，请使用未启用 PTC 的 Provider 模式",
      );
    if (
      ![
        "local",
        local,
        ...(local === "wsl" ? ["projfs", "winfsp"] : []),
      ].includes(kind) &&
      !Object.hasOwn(approved, kind)
    )
      throw Error("请先由部署方授权该后端");
    // Check every table before any SDK constructor can open a path or credential.
    for (const [k, v] of Object.entries(raw.backend ?? {})) {
      if (k === "type") continue;
      for (const [field, value] of Object.entries(v as Config)) {
        if (
          field === "template" &&
          (k === "cube" || k === "e2b") &&
          base.backend?.[k] &&
          this.opts.templates?.[k]?.includes(value as string)
        )
          continue;
        if (field === "volume_mode" || field === "lifecycle") continue;
        if (
          JSON.stringify(base.backend?.[k]?.[field]) !== JSON.stringify(value)
        )
          throw Error("连接参数需要宿主预先批准 · " + k + "." + field);
      }
    }
    const owner = raw.mounts && (await this.volumes?.read());
    const authorize =
      owner && this.volumes?.resolver(owner.records, base, raw.mounts);
    const attached: Record<`/${string}`, Volume> = {};
    const directories: Config = {};
    const persistent = new Set<string>();
    for (const [k, spec] of Object.entries(raw.mounts ?? {}) as [
      string,
      Config,
    ][]) {
      if (k === "dsh-runtime") throw Error("内部挂载名称不能使用");
      if (spec.type === "session") continue;
      if (
        spec.mode === "bind" &&
        !["linux", "macos", "docker"].includes(kind === "local" ? local : kind)
      )
        throw Error("目录直挂仅支持本机 Linux、macOS 和 Docker");
      const grant = Object.hasOwn(base.mounts ?? {}, k)
        ? base.mounts[k]
        : undefined;
      if (spec.type === "directory") directories[k] = spec;
      if (!grant && authorize) {
        const { source, volume } = await authorize(k, spec);
        if (source === "volume") persistent.add("/" + k);
        if (volume) attached[`/${k}`] = volume;
        continue;
      }
      if (
        !grant ||
        spec.type !== "directory" ||
        grant.type !== "directory" ||
        spec.path !== grant.path ||
        (spec.writable && !grant.writable) ||
        (spec.mode === "bind" && grant.mode !== "bind")
      )
        throw Error("目录或访问方式未授权 · /" + k);
    }
    // Private connection details cannot be supplied through a scope draft.
    const backend: Config = { type: kind };
    const key = kind === "local" ? local : kind;
    backend[key] = { ...approved[key], ...raw.backend?.[key] };
    if (key === "macos" && this.needsNode) {
      const paths = new Set<string>(backend[key].runtime_paths ?? []);
      if (!this.opts.node) paths.add(process.execPath);
      if (!this.opts.ripgrep) paths.add(await resolveRgPath());
      backend[key].runtime_paths = [...paths];
    }
    const limits = { ...raw.limits };
    for (const [k, n] of Object.entries(base.limits ?? {}) as [
      string,
      number,
    ][])
      limits[k] = Math.min(n, limits[k] ?? n);
    // The adapter's pool serves distinct private workspaces. Never transfer
    // an idle guest with residual state between two session identities.
    if (["cube", "e2b"].includes(key)) backend[key].idle_seconds = 0;
    const { cwd: _cwd, ...sdk } = raw;
    const settings = { ...sdk, mounts: directories, backend, limits };
    const config = new SandboxConfig(settings, cap);
    const credential = backend[key]?.api_key_file;
    const digest = credential ? hash(await readFile(credential, "utf8")) : "";
    return {
      config,
      attached,
      persistent,
      raw,
      key,
      limits,
      endpoint: key === "cube" ? (backend[key].endpoint as string) : undefined,
      cubeFile: base.backend?.cube ? this.opts.base : this.connections?.file,
      poolKey: hash(JSON.stringify([settings, cap, digest])),
    };
  }
  async world(instanceId?: string) {
    const requested = this.policy();
    if (this.local(requested.sessionId!)) throw Error("当前会话使用 DSH 本机");
    const scope = this.root(requested.sessionId!);
    const policy = this.sessions.get(scope)?.policy ?? requested;
    if (
      policy.mode !== requested.mode ||
      policy.workspaceRoot !== requested.workspaceRoot
    )
      throw Error("DSH 权限或工作区已变化");
    const target = this.target(policy);
    delete this.sessions.get(scope)?.followsDefault;
    if (this.closed) throw Error("沙盒管理器已关闭");
    const check = () => {
      if (
        this.sessions.get(scope)?.policy !== policy ||
        this.root(requested.sessionId!) !== scope ||
        this.draining.has(scope)
      )
        throw Error("DSH 权限已变化");
    };
    await this.ready(requested.sessionId!);
    check();
    let live = this.active.get(scope);
    // A docked tab may outlive a lease. Never provision a replacement on
    // a stale refresh, download, or destructive workspace request.
    if (instanceId && (!live || (await live).stats.id !== instanceId))
      throw Error("实例已变化，请刷新");
    if (!live) {
      const reservation = this.reservations.then(async () => {
        if (this.closed) throw Error("沙盒管理器已关闭");
        await this.ready(requested.sessionId!);
        check();
        if (this.local(requested.sessionId!)) throw Error("执行位置已改变");
        if (this.active.has(scope)) return;
        while (this.active.size >= this.controls.capacity) {
          const candidates = (await Promise.allSettled(this.active.values()))
            .flatMap((r) => (r.status === "fulfilled" ? [r.value] : []))
            .filter((w) => this.canRelease(w))
            .sort((a, b) => a.touched - b.touched);
          // A reduced limit never interrupts work. Reclaim only when a
          // new reservation can actually fit.
          const needed = this.active.size - this.controls.capacity + 1;
          if (needed <= 0) break;
          if (candidates.length < needed) throw Error("实例容量已满");
          for (const w of candidates.slice(0, needed)) {
            if (this.active.size < this.controls.capacity) break;
            await this.release(w.scope, w.stats.id, true);
          }
        }
        // Capacity eviction above may await I/O while the owner switches hosts.
        if (this.local(requested.sessionId!)) throw Error("执行位置已改变");
        check();
        const pending = this.open(target, policy);
        this.active.set(scope, pending);
        pending.catch(() => {
          if (this.active.get(scope) === pending) this.active.delete(scope);
        });
      });
      this.reservations = reservation.catch(() => {});
      await reservation;
      live = this.active.get(scope);
    }
    if (!live) throw Error("实例已释放");
    const w = await live;
    if (this.draining.has(scope) || this.active.get(scope) !== live)
      throw Error("实例正在释放");
    if (w.terminal) throw Error("请先关闭独占终端");
    check();
    if (w.policy.mode !== policy.mode) throw Error("DSH 权限已变化");
    return w;
  }
  private async open(target: Target, policy: SandboxExecutionPolicy) {
    const {
      config,
      raw,
      key,
      limits,
      poolKey,
      endpoint,
      cubeFile,
      attached,
      persistent,
    } = await this.configuration((await this.effective(target.session)).text);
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
    let untrack: (() => void) | undefined;
    const watch = (id?: string) => {
      if (id && endpoint && cubeFile && !untrack) {
        try {
          untrack = new CubeAdmin(this.directory, cubeFile).track(endpoint, id);
        } catch {
          console.warn("Cube lease was not recorded");
        }
      }
    };
    const plugin: SandboxPlugin = {
      onBeforeExecute: (scope, signal) =>
        this.opts.prepare?.(target, scope, signal) ?? {},
      onSessionInvalidated: (event) => {
        this.reasons.set(target.session, event.reason);
        this.opts.onInvalidated?.(target, event);
      },
      onInstanceOpen: (e) => watch(e.instanceId),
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
        void this.pool
          .release(poolKey)
          .catch(() => console.warn("Sandbox pool cleanup failed"));
        const current = this.active.get(target.session);
        void current
          ?.then(
            (w) => {
              if (
                w.stats === stats &&
                this.active.get(target.session) === current
              ) {
                this.active.delete(target.session);
                if (journal && memory && !this.draining.has(target.session)) {
                  const backup = journal
                    .backup(memory)
                    .then(() => {})
                    .finally(() => this.draining.delete(target.session));
                  this.draining.set(target.session, backup);
                  void backup.catch(() =>
                    console.warn("Session expired before checkpoint"),
                  );
                }
                return;
              }
            },
            () => {},
          )
          .catch(() => {});
      },
    };
    const injected = await this.opts.mounts?.(target);
    for (const path of Object.keys(injected ?? {}))
      if (
        path === "/dsh-runtime" ||
        (Object.hasOwn(raw.mounts ?? {}, path.slice(1)) &&
          raw.mounts?.[path.slice(1)]?.type !== "session")
      )
        throw Error("数据卷与宿主动态挂载重名 · " + path);
    const taken = new Set<string>([
      "/dsh-runtime",
      ...Object.keys(raw.mounts ?? {}).map((n) => "/" + n),
      ...Object.keys(injected ?? {}),
      ...Object.keys(attached),
    ]);
    const pluginAdded: Record<`/${string}`, Volume> = {};
    if (this.opts.pluginMounts) {
      const extra = await this.opts.pluginMounts(target, taken);
      for (const [path, volume] of Object.entries(extra ?? {}) as [
        `/${string}`,
        Volume,
      ][]) {
        if (
          !path.startsWith("/") ||
          path.slice(1).includes("/") ||
          taken.has(path) ||
          volume.capabilities.writable
        )
          continue;
        pluginAdded[path] = volume;
        taken.add(path);
      }
    }
    const mounts: VolumeMounts = {
      ...injected,
      ...pluginAdded,
      ...attached,
      ...(this.needsNode
        ? {
            "/dsh-runtime": new MemoryVolume({
              "guest.mjs": await readFile(
                new URL("./guest.mjs", import.meta.url),
              ),
              "ptc.mjs": await readFile(
                new URL(
                  import.meta
                    .resolve("@deepseek-ai/dsh-ptc-runtime-node/process"),
                ),
              ),
              "daemon.mjs": await readFile(
                new URL(
                  import.meta.resolve("@deepseek-ai/dsh-exec-host/daemon.js"),
                ),
              ),
            }),
          }
        : {}),
    };
    const { cwd, privateMount, memory, bindings } = this.sessionMounts(
      raw,
      mounts,
      stats,
    );
    stats.cwd = cwd;
    this.knownCwds.set(target.session, cwd);
    stats.privateVolume = !!memory;
    const journal =
      memory && privateMount
        ? await Journal.open(
            this.directory,
            target.workspace,
            target.session,
            privateMount,
            memory,
          )
        : undefined;
    if (journal && memory && privateMount) {
      const fork = this.forks.get(target.session);
      if (fork && !(await journal.list()).length) {
        const source = await Journal.open(
          this.directory,
          target.workspace,
          fork.source,
          privateMount,
        );
        await source.seed(memory, fork.version);
      } else await journal.seed(memory);
    }
    const box = await this.pool.acquire(poolKey, config);
    let opened: SandboxSession | undefined;
    try {
      const roots = [
        ...Object.keys(bindings),
        ...Object.keys(raw.mounts ?? {})
          .filter((n) => raw.mounts[n].type === "directory")
          .map((n) => "/" + n),
      ];
      const writeMount = cwd !== "/" ? cwd : privateMount;
      const denyWrite = [
        ...new Set([
          ...(policy.mode === "read-only"
            ? roots
            : policy.mode === "workspace-write"
              ? roots.filter((path) => path !== writeMount)
              : []),
          ...(privateMount &&
          raw.mounts?.[privateMount.slice(1)]?.writable === false
            ? [privateMount]
            : []),
          ...Object.entries(bindings)
            .filter(([, volume]) => !volume.capabilities.writable)
            .map(([path]) => path),
        ]),
      ];
      const session = await box.spawn({
        permissions: { denyWrite },
        mounts: bindings,
      });
      opened = session;
      this.reasons.delete(target.session);
      this.pool.observe(session.sandboxId, plugin);
      watch(session.instanceId);
      stats.mounts = session.inspect().mounts;
      stats.volumes = volumeInfo(session, box, raw, bindings, persistent);
      const permissions = session.scope.permissions;
      const capabilities =
        !writeMount ||
        permissions.denies(writeMount) ||
        permissions.denies(writeMount, true)
          ? VolumeCapabilities.readOnly()
          : (bindings[writeMount]?.capabilities ??
            (raw.mounts?.[writeMount.slice(1)]?.writable
              ? VolumeCapabilities.readWrite()
              : VolumeCapabilities.readOnly()));
      stats.backend = box.backend.name;
      this.forks.delete(target.session);
      return {
        session,
        box,
        stats,
        cwd,
        writeMount,
        privateMount,
        capabilities,
        effectiveText: effectiveToml(raw, key, limits, box, session, mounts),
        policy,
        scope: target.session,
        workspace: target.workspace,
        untrack: () => {
          try {
            untrack?.();
          } catch {
            console.warn("Failed to remove Cube lease");
          }
        },
        queue: Promise.resolve(),
        journal,
        touched: Date.now(),
        busy: 0,
      };
    } catch (e) {
      if (opened) await opened.close();
      else await this.pool.release(poolKey);
      throw e;
    }
  }
  async release(scope: string, id?: string, idleOnly = false) {
    const current = this.active.get(scope);
    if (!current) return;
    const w = await current;
    if (id && id !== w.stats.id) throw Error("实例已变化，请刷新");
    if (idleOnly && !this.canRelease(w))
      throw Error("实例正在使用中，请等待任务结束或关闭终端");
    if (this.draining.has(scope)) return this.draining.get(scope);
    const task = (async () => {
      await w.stop?.();
      const journal = w.journal;
      if (journal) await serial(w, () => journal.save(w.session));
      await w.session.close();
      w.untrack();
      if (this.active.get(scope) === current) this.active.delete(scope);
    })();
    this.draining.set(scope, task);
    try {
      await task;
    } finally {
      this.draining.delete(scope);
    }
  }
  async disposeSession(id: string) {
    const key = "session:" + id,
      root = this.root(id);
    this.endTurn(id);
    if (this.switching.has(root)) {
      if (this.members(id).length === 1) this.switching.get(root)?.abort();
      await this.draining.get(root);
    }
    this.localSessions.delete(key);
    this.aliases.delete(key);
    if (key === root) this.retired.add(root);
    const last =
      this.retired.has(root) && ![...this.aliases.values()].includes(root);
    try {
      if (last) await this.release(root);
    } finally {
      for (const scope of new Set([
        ...(key !== root ? [key] : []),
        ...(last ? [root] : []),
      ])) {
        this.retired.delete(scope);
        this.sessions.delete(scope);
        this.reasons.delete(scope);
        this.selections.delete(scope);
        this.forks.delete(scope);
        this.ephemeral.delete(scope);
        this.knownCwds.delete(scope);
      }
    }
  }
  async close() {
    this.closed = true;
    for (const control of this.switching.values()) control.abort();
    clearInterval(this.timer);
    await this.reservations;
    await Promise.allSettled(this.draining.values());
    try {
      await Promise.all([...this.active.keys()].map((s) => this.release(s)));
    } finally {
      await this.pool.close();
    }
  }
  request(req: Request): Promise<Snapshot> {
    return this.change(() => this.dispatch(req));
  }
  private change<T>(fn: () => Promise<T>) {
    const result = this.changes.then(fn);
    this.changes = result.then(
      () => {},
      () => {},
    );
    return result;
  }
  private get canEditAdminMounts() {
    if (!this.opts.base) return false;
    if (this.opts.allowAdminMountEdit !== undefined)
      return this.opts.allowAdminMountEdit;
    return Boolean(this.volumes);
  }
  private async inspectAdminMount(name: string) {
    if (!this.opts.base || !this.canEditAdminMounts) return undefined;
    const rawText = await readFile(this.opts.base, "utf8");
    const base = checked(rawText);
    const grant = Object.hasOwn(base.mounts ?? {}, name)
      ? (base.mounts[name] as Config)
      : undefined;
    if (!grant || grant.type !== "directory") return undefined;
    return {
      name,
      source: "folder" as const,
      admin: true,
      editable: true,
      path: grant.path,
      writable: grant.writable === true,
      bind: grant.mode === "bind",
      options: { path: grant.path },
      revision: hash(rawText),
    };
  }
  private async updateAdminMount(req: Request) {
    if (!this.opts.base || !this.canEditAdminMounts)
      throw Error("不能修改管理员授权的目录");
    const name = req.id;
    if (!name) throw Error("请填写卷名");
    const issue = volumeNameIssue(name);
    if (issue) throw Error(issue);
    const rawText = await readFile(this.opts.base, "utf8");
    if (req.revision !== hash(rawText))
      throw Error("管理员授权文件已变化，请重新加载");
    const base = checked(rawText);
    if (!Object.hasOwn(base.mounts ?? {}, name))
      throw Error("未找到管理员目录授权");
    if (Buffer.byteLength(req.text ?? "") > 128 * 1024)
      throw Error("单卷配置不能超过 128 KiB");
    const parsed = JSON.parse(req.text ?? "{}");
    const { source, path: rawPath, writable, bind, nextName } = parsed;
    const targetName =
      typeof nextName === "string" && nextName.length ? nextName : name;
    const targetIssue = volumeNameIssue(targetName);
    if (targetIssue) throw Error(targetIssue);
    if (targetName !== name) {
      if (Object.hasOwn(base.mounts ?? {}, targetName))
        throw Error("卷名已被使用");
      if (this.volumes) {
        const { records } = await this.volumes.read();
        if (records.some((r) => r.name === targetName))
          throw Error("卷名已被使用");
      }
    }
    if (
      source !== "folder" ||
      typeof rawPath !== "string" ||
      !isAbsolute(rawPath) ||
      rawPath.length > 4096 ||
      /[\x00-\x1f]/.test(rawPath) ||
      typeof writable !== "boolean" ||
      typeof bind !== "boolean"
    )
      throw Error("管理员目录仅支持编辑宿主绝对目录、写入权限和直挂方式");
    const candidate = resolve(rawPath);
    const info = await lstat(candidate).catch(() => {
      throw Error("找不到指定路径或无法访问，请检查宿主路径和权限");
    });
    if (!info.isDirectory() || dirname(candidate) === candidate)
      throw Error("请选择有效的非根宿主目录，不支持链接");
    await fsAccess(
      candidate,
      constants.R_OK | constants.X_OK | (writable ? constants.W_OK : 0),
    ).catch(() => {
      throw Error("宿主目录缺少读写或访问权限");
    });
    const canonical = await realpath(candidate);
    const nextMounts = Object.fromEntries(
      Object.entries(base.mounts ?? {}).map(([k, v]) =>
        k === name
          ? [
              targetName,
              {
                type: "directory",
                path: canonical,
                mode: bind ? "bind" : "sync",
                writable,
              },
            ]
          : [k, v],
      ),
    );
    const next: Config = {
      ...base,
      mounts: nextMounts,
    };
    const out = serialize(next);
    checked(out);
    const tmp = this.opts.base + "." + randomUUID();
    try {
      await writeFile(tmp, out, { flag: "wx", mode: 0o600 });
      await rename(tmp, this.opts.base);
    } finally {
      await rm(tmp, { force: true });
    }
    return targetName;
  }
  private async testConnection(id?: string) {
    if (!id || !Object.hasOwn(connectionFields, id)) throw Error("请选择后端");
    const { config } = await this.configuration(
      serialize({ backend: { type: id } }),
    );
    const box = await config.create();
    try {
      const d = diagnoseBackend(box.backend);
      if (d.missing.length) throw Error("宿主缺少 " + d.missing.join("、"));
      // No scope mounts, dynamic volumes, history or user scripts in this probe.
      const s = await box.spawn().catch(() => {
        throw Error("无法初始化临时沙盒，请检查后端配置");
      });
      const opts = { timeout: 15, maxOutputBytes: 512 };
      if (this.needsNode) {
        const proc = s.startProcess(
          [
            this.opts.node ?? (id === "docker" ? "node" : "/run/best/node"),
            "--version",
          ],
          opts,
        );
        proc.stdin.end();
        const r = await proc.result.catch(() => {
          throw Error(
            "无法连接后端，请检查服务地址、认证、镜像或模板和来宾依赖",
          );
        });
        if (r.exitCode !== 0 || r.timedOut || r.outputLimited)
          throw Error("未能运行来宾 Node，请检查镜像或模板");
      } else {
        const r = await s.bash("true", opts);
        if (r.exitCode !== 0 || r.timedOut) throw Error("来宾 Bash 测试失败");
      }
      return (
        "连接测试通过 · " +
        box.backend.name +
        (this.needsNode ? " · Node 交互进程" : " · Bash")
      );
    } finally {
      await box.close();
    }
  }
  private async dispatch(req: Request) {
    const { scope, op } = req;
    if (this.closed) throw Error("管理器已关闭");
    const scopes = [
      ...new Set([
        "global",
        ...Array.from(this.sessions.values(), (s) => s.workspace),
        ...this.sessions.keys(),
      ]),
    ];
    if (!scopes.includes(scope)) throw Error("配置范围不存在");
    let notice = "";
    let effectiveText: string | undefined;
    let templates: Snapshot["templates"],
      reconciliation: Snapshot["reconciliation"],
      grantDetail: Snapshot["grantDetail"];
    const currentScope = async () => {
      const current = await this.effective(scope, true);
      if (
        (op === "save" || op === "reset" || req.revision !== undefined) &&
        current.revision !== req.revision
      )
        throw Error("配置已由其他窗口更改，请重新加载");
      return current;
    };
    const draft = (parent?: Config) => {
      if (typeof req.text !== "string") throw Error("缺少配置");
      const { text, sandbox, settings } = dshDraft(
        req.text,
        scope === "global" ? this.controls : undefined,
      );
      return {
        settings,
        sdk: serialize(parent ? resolveScope(parent, sandbox) : sandbox),
        text: parent && !Object.keys(sandbox).length ? undefined : text,
      };
    };
    if (op === "save-backend" || op === "remove-backend") {
      const connections = this.connections;
      if (!connections) throw Error("宿主仅允许使用管理员预先批准的后端");
      const change = this.reservations.then(async () => {
        const base = this.opts.base
          ? checked(await readFile(this.opts.base, "utf8"))
          : {};
        // Only a validated replacement can detach instances, and only the
        // exact idle set the owner saw. Reservations block new allocations.
        await connections.change(req, base.backend, async (release) => {
          const active: World[] = [];
          for (const pending of this.active.values()) {
            const w = await pending.catch(() => undefined);
            if (w && w.stats.backend === req.id) active.push(w);
          }
          if (release === undefined && !active.length) return;
          if (release === undefined) throw Error("请先释放使用该后端的实例");
          if (
            !Array.isArray(release) ||
            release.length !== active.length ||
            !active.every((w) => release.includes(w.stats.id))
          )
            throw Error("使用此连接的实例已变化，请重新加载");
          if (
            active.some(
              (w) =>
                !this.canRelease(w) ||
                w.failed ||
                this.members(w.scope.slice(8)).length !== 1,
            )
          )
            throw Error("请先结束后台任务、共享会话或终端，再切换连接");
          for (const w of active) await this.release(w.scope, w.stats.id, true);
        });
      });
      this.reservations = change.catch(() => {});
      await change;
      notice =
        op === "save-backend"
          ? "连接已保存，尚未测试。请保存配置以应用到当前范围。"
          : "已删除连接，请为引用它的配置选择其他后端";
    } else if (op === "test-backend") {
      notice = await this.testConnection(req.id);
    } else if (op === "inspect-grant") {
      const adminDetail = await this.inspectAdminMount(req.id ?? "");
      if (adminDetail) {
        grantDetail = adminDetail;
      } else {
        const volumes = this.volumes;
        if (!volumes) throw Error("宿主仅允许管理员预先授权的目录");
        const base = this.opts.base
          ? checked(await readFile(this.opts.base, "utf8"))
          : {};
        grantDetail = await volumes.inspect(req.id ?? "", base);
      }
    } else if (op === "grant" || op === "update-grant" || op === "revoke") {
      // Serialize with creation so an instance cannot slip between the
      // in-use check and removal of its grant.
      const change = this.reservations.then(async () => {
        const base = this.opts.base
          ? checked(await readFile(this.opts.base, "utf8"))
          : {};
        let updatedName = req.id;
        if (
          op === "update-grant" &&
          req.id &&
          Object.hasOwn(base.mounts ?? {}, req.id) &&
          this.canEditAdminMounts
        ) {
          updatedName = await this.updateAdminMount(req);
          return updatedName;
        }
        const volumes = this.volumes;
        if (!volumes) throw Error("宿主仅允许管理员预先授权的目录");
        if (op === "revoke") {
          for (const pending of this.active.values()) {
            const world = await pending.catch(() => undefined);
            if (world?.stats.mounts.includes("/" + req.id))
              throw Error("请先在运行实例中释放使用该卷的会话");
          }
        }
        return (await volumes.change(req, base)) ?? updatedName;
      });
      this.reservations = change.then(
        () => {},
        () => {},
      );
      const finalName = (await change) ?? req.id;
      notice =
        op === "grant"
          ? "已授权 · /" + finalName
          : op === "update-grant"
            ? "已更新数据卷配置 · /" + finalName
            : "已撤销授权，保留源文件和持久数据";
    } else if (op === "release-idle") {
      const ids: unknown = JSON.parse(req.text ?? "[]");
      if (
        !Array.isArray(ids) ||
        ids.length > 1000 ||
        !ids.every((i) => typeof i === "string")
      )
        throw Error("无效实例列表");
      const selected = new Set(ids);
      let count = 0;
      for (const pending of [...this.active.values()]) {
        const w = await pending.catch(() => undefined);
        if (
          !w ||
          !selected.has(w.stats.id) ||
          !this.canRelease(w) ||
          this.active.get(w.scope) !== pending
        )
          continue;
        await this.release(w.scope, w.stats.id, true);
        count++;
      }
      notice =
        "已保存并释放 " +
        count +
        " 个空闲实例，跳过 " +
        (selected.size - count) +
        " 个";
    } else if (op === "templates" || op === "reconcile") {
      const fixed =
        this.opts.base &&
        checked(await readFile(this.opts.base, "utf8")).backend?.cube;
      const file = fixed ? this.opts.base : this.connections?.file;
      if (!file) throw Error("请先配置 Cube 连接");
      try {
        if (op === "templates" && req.text !== undefined) {
          if (fixed || !this.connections) throw Error("管理员配置不可覆盖");
          templates = await this.connections.discover(req);
        } else {
          const admin = new CubeAdmin(this.directory, file);
          if (op === "templates") templates = await admin.templates();
          else reconciliation = await admin.reconcile();
        }
      } catch {
        throw Error("无法查询 Cube，请核对控制面地址、网络和 API Key 权限");
      }
    } else if (op === "release" || (op === "preview" && req.id)) {
      if (!req.id) throw Error("缺少实例标识");
      const w = (await Promise.all(this.active.values())).find(
        (w) => w.stats.id === req.id,
      );
      if (!w) throw Error("实例已释放");
      if (op === "preview") effectiveText = w.effectiveText;
      else {
        await this.release(w.scope, req.id, true);
        notice = "已释放，下一次调用将创建新实例";
      }
    } else if (op === "reset" || op === "save") {
      const current = await currentScope();
      if (scope === "global" && op === "reset")
        throw Error("全局默认不能恢复继承");
      const next = op === "save" ? draft(current.parent) : undefined;
      const text = next?.text;
      let savedCwd: string | undefined;
      if (next) {
        const { config, attached, raw } = await this.configuration(next.sdk);
        savedCwd = raw.cwd ?? defaultDshCwd;
        const box = await config.create();
        try {
          const s = await box.spawn({
            mounts: this.sessionMounts(raw, attached).bindings,
          });
          await s.close();
        } finally {
          await box.close();
        }
      }
      if (scope.startsWith("session:")) {
        this.selections.delete(scope);
        delete this.sessions.get(scope)?.adjustment;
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
      // The rename above commits sandbox and host settings together.
      if (next?.settings) {
        if (savedCwd !== undefined) this.defaultCwd = savedCwd;
        this.applySettings(next.settings);
      }
      notice = next?.settings
        ? "已保存全局配置。实例管理立即生效，执行环境用于新会话，沙盒配置用于新实例。"
        : op === "save"
          ? "已保存，下次创建实例时生效"
          : "已恢复继承";
    } else if (
      op === "check" ||
      op === "tools" ||
      op === "probe" ||
      op === "preview"
    ) {
      const { sdk, settings } = draft((await currentScope()).parent);
      const { config, raw, key, limits, attached } =
        await this.configuration(sdk);
      const box = await config.create();
      try {
        if (op === "preview") {
          const session = await box.spawn({
            mounts: this.sessionMounts(raw, attached).bindings,
          });
          effectiveText = effectiveToml(raw, key, limits, box, session);
          if (settings) effectiveText += "\n" + hostToml(settings);
        } else if (op === "tools") {
          const s = await box.spawn({
            mounts: this.sessionMounts(raw, attached).bindings,
          });
          const tools = ["bash", "node", "python3", "pnpm", "uv", "rg", "dsh"];
          const result = await s.bash(
            'for tool in "$@"; do if command -v "$tool" >/dev/null 2>&1; then echo "$tool"; fi; done',
            { argv: tools, timeout: 10, maxOutputBytes: 512 },
          );
          if (result.exitCode || result.timedOut)
            throw Error("工具探针执行失败");
          const found = result.stdout.trim().split(/\s+/);
          notice =
            "沙盒 Bash 可找到 " +
            (tools.filter((n) => found.includes(n)).join("、") || "无") +
            " · 未找到 " +
            (tools.filter((n) => !found.includes(n)).join("、") || "无");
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
          const s = await box.spawn({
            mounts: this.sessionMounts(raw, attached).bindings,
          });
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
            idle: Math.floor((Date.now() - r.value.touched) / 1000),
            busy: !this.canRelease(r.value),
            permission: r.value.policy.mode,
            sync: session.lastSync?.status,
            preset: this.selected(r.value.scope.slice(8)),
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
      "DSH 只允许已授权的连接与数据卷。workspace-write 仅允许写入已授权的默认工作目录卷。",
    ];
    const platform =
      process.platform === "darwin"
        ? "macos"
        : process.platform === "win32"
          ? "wsl"
          : "linux";
    const management: NonNullable<Snapshot["management"]> = {
      ...structuredClone(this.controls),
      platform,
      backends: [
        "local",
        platform,
        ...(platform === "wsl" ? ["projfs", "winfsp"] : []),
      ],
      presets: this.presets(),
      mounts: [],
      cube: false,
    };
    let fixed: Config = {};
    let ceilings: Snapshot["ceilings"];
    if (this.opts.base) {
      const { limits, mounts, backend } = checked(
        await readFile(this.opts.base, "utf8"),
      );
      fixed = backend ?? {};
      ceilings = limits;
      management.backends = [
        ...new Set([
          ...management.backends,
          ...Object.keys(backend ?? {}).filter((k) => k !== "type"),
        ]),
      ];
      management.cube = !!backend?.cube;
      management.mounts = Object.entries(mounts ?? {}).flatMap(
        ([name, value]) => {
          const grant = value as Config;
          return grant.type === "directory"
            ? [
                {
                  name,
                  path: grant.path,
                  writable: grant.writable === true,
                  bind: grant.mode === "bind",
                  ...(this.canEditAdminMounts ? { editable: true } : {}),
                },
              ]
            : [];
        },
      );
      if (limits)
        restrictions.push(
          "宿主资源上限 · " +
            Object.entries(limits)
              .map(([k, v]) => k + " = " + v)
              .join("，"),
        );
    }
    if (this.connections) {
      const { view, approved } = await this.connections.read(fixed);
      management.connections = view;
      management.backends.push(...Object.keys(approved));
      management.cube ||= !!approved.cube;
    }
    if (this.needsNode)
      management.backends = management.backends.filter((k) => k !== "agentenv");
    if (this.volumes) {
      const { grants, revision } = await this.volumes.read();
      const fixed = new Set(management.mounts.map((g) => g.name));
      management.mounts.push(...grants.filter((g) => !fixed.has(g.name)));
      management.volumeRevision = revision;
    }
    if (management.mounts.length)
      restrictions.push(
        "可选数据卷 · " + management.mounts.map((g) => "/" + g.name).join("、"),
      );
    if (this.opts.requirements) {
      const { filesystem } = parseTable(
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
      ...(await this.effective(scope, true)),
      ceilings,
      scope,
      scopes,
      instances,
      notice,
      restrictions,
      management,
      templates,
      reconciliation,
      hostUsage: this.meter.sample(),
      effectiveText,
      ...(grantDetail ? { grantDetail } : {}),
    };
  }
}
