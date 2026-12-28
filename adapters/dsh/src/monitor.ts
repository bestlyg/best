import { DirectoryVolume, type SandboxSession, type Sandbox } from "best-sandbox";
import { MemoryVolume, VolumeCapabilities, type VolumeMounts, type VolumeCommitOptions } from "best-vfs";
import {
  fields,
  sourceTitle,
  serialize,
  type Config,
  type Instance,
  type ProcessUsage,
} from "@best-sandbox/ui/model";

// No directory walks on refresh, including for remote or user-provided volumes.
export class PrivateMemoryVolume extends MemoryVolume {
  private sizes = new Map<string, number>();
  constructor(private stats: Instance) {
    super({}, { capabilities: VolumeCapabilities.readWrite() });
  }
  override async commit(
    path: string,
    data: Uint8Array,
    options: VolumeCommitOptions,
  ) {
    const next =
      this.stats.workspaceBytes + data.byteLength - (this.sizes.get(path) ?? 0);
    if (next > (this.stats.workspaceLimit ?? 32 << 20))
      throw Error("超过工作区上限");
    const version = await super.commit(path, data, options);
    this.stats.workspaceBytes += data.byteLength - (this.sizes.get(path) ?? 0);
    this.sizes.set(path, data.byteLength);
    this.stats.workspaceFiles = this.sizes.size;
    return version;
  }
  override async unlink(path: string) {
    await super.unlink(path);
    this.stats.workspaceBytes -= this.sizes.get(path) ?? 0;
    this.sizes.delete(path);
    this.stats.workspaceFiles = this.sizes.size;
  }
  override async rename(from: string, to: string) {
    await super.rename(from, to);
    if (from === to) return;
    this.stats.workspaceBytes -= this.sizes.get(to) ?? 0;
    this.sizes.set(to, this.sizes.get(from)!);
    this.sizes.delete(from);
    this.stats.workspaceFiles = this.sizes.size;
  }
}

export class HostMeter {
  private last = process.cpuUsage();
  private start = performance.now();
  private percent?: number;
  sample(): ProcessUsage {
    const now = performance.now(),
      ms = now - this.start;
    if (ms >= 500) {
      const cpu = process.cpuUsage();
      this.percent =
        Math.round(
          (cpu.user - this.last.user + cpu.system - this.last.system) / ms,
        ) / 10;
      this.start = now;
      this.last = cpu;
    }
    return { rssBytes: process.memoryUsage.rss(), cpuPercent: this.percent };
  }
}

export function instanceUsage(
  read?: () => ProcessUsage | undefined,
): ProcessUsage | undefined {
  try {
    const u = read?.();
    if (!u) return;
    const { cpuPercent, rssBytes } = u;
    return {
      cpuPercent:
        typeof cpuPercent === "number" &&
        Number.isFinite(cpuPercent) &&
        cpuPercent >= 0
          ? cpuPercent
          : undefined,
      rssBytes:
        typeof rssBytes === "number" &&
        Number.isSafeInteger(rssBytes) &&
        rssBytes >= 0
          ? rssBytes
          : undefined,
    };
  } catch {
    return;
  }
}

export function volumeInfo(
  session: SandboxSession,
  box: Sandbox,
  raw: Config,
  bindings: VolumeMounts,
  persistent = new Set<string>(),
) {
  const permissions = session.scope.permissions;
  return session.inspect().mounts.map((path) => {
    const source = bindings[path as `/${string}`];
    const spec = raw.mounts?.[path.slice(1)];
    const writable =
      (source?.capabilities.writable ?? spec?.writable ?? false) &&
      !permissions.denies(path, true);
    const denied = permissions.denies(path);
    const partial = [...permissions.denyRead, ...permissions.denyWrite].some(
      (p) => p.startsWith(path + "/"),
    );
    const access = denied
      ? "禁止访问"
      : (writable ? "可写" : "只读") + (partial ? " · 子路径受限" : "");
    let mode = "sync";
    if (spec?.type === "directory") mode = spec.mode ?? "sync";
    else if (source instanceof DirectoryVolume) mode = source.mode;
    else if (source && !denied && !source.syncOnly) {
      const live = box.backend.volumeMode;
      if (
        live === "fuse" ||
        (!writable && source.capabilities.read && source.capabilities.listDir)
      )
        mode = live;
    }
    return {
      path,
      access,
      mode: denied
        ? "—"
        : mode === "sync"
          ? (raw.workspace_mode ?? "sync")
          : mode,
      type:
        source instanceof PrivateMemoryVolume
          ? sourceTitle("session")
          : spec && spec.type !== "directory"
            ? sourceTitle(spec.type)
            : spec
              ? persistent.has(path)
                ? "持久数据卷"
                : "Directory"
              : source?.constructor.name.replace(/Volume$/, "") || "Volume",
    };
  });
}

function defaults(section: string) {
  return Object.fromEntries(
    Object.entries(fields[section].properties as Record<string, Config>)
      .filter(([, v]) => v.default !== undefined)
      .map(([k, v]) => [k, v.default]),
  );
}

// Never serialize the grants document, secrets, session env or volume instances.
export function effectiveToml(
  raw: Config,
  key: string,
  limits: Config,
  box: Sandbox,
  session: SandboxSession,
  external: VolumeMounts = {},
) {
  const policy = session.scope.permissions;
  const active = { ...raw.backend?.[key] };
  if (
    fields.backend.properties[key]?.properties?.volume_mode ||
    key === "winfsp"
  )
    active.volume_mode = box.backend.volumeMode;
  if (key === "docker")
    active.lifecycle =
      (box.backend as { lifecycle?: string }).lifecycle ?? "execution";
  // A type-only DSH reference is valid in the same profile. A partial table
  // with only volume_mode/lifecycle would require credentials on reimport.
  const supplied = fields.backend.properties[key]?.required?.some(
    (field: string) => !Object.hasOwn(active, field),
  );
  const connectionNote = supplied
    ? "# 后端连接由 DSH 宿主提供 " +
      key +
      " · " +
      (active.volume_mode ?? active.lifecycle ?? "sync") +
      "\n"
    : "";
  const externalPaths = Object.keys(external).filter(
    (p) => !Object.hasOwn(raw.mounts ?? {}, p.slice(1)),
  );
  const note = externalPaths.length
    ? "# 宿主动态卷需在代码中另行提供 " + externalPaths.join(" ") + "\n"
    : "";
  return (
    note +
    connectionNote +
    serialize({
      ...(raw.cwd !== undefined && { cwd: raw.cwd }),
      runtimes: [...session.runtimes],
      workspace_mode: raw.workspace_mode ?? "sync",
      workspace_commit: raw.workspace_commit ?? "success",
      backend: supplied ? { type: key } : { type: key, [key]: active },
      ...(raw.mounts ? { mounts: raw.mounts } : {}),
      lifecycle: { ...defaults("lifecycle"), ...raw.lifecycle },
      limits: { ...defaults("limits"), ...limits },
      default_permissions: "effective",
      permissions: {
        effective: {
          filesystem: {
            deny_read: [...policy.denyRead],
            deny_write: [...policy.denyWrite],
          },
          network: { mode: policy.network },
        },
      },
    })
  );
}
