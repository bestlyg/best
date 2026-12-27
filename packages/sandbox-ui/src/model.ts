import { parse, stringify } from "smol-toml";
import validateSettings from "../dist/settings.cjs";
import validate from "../dist/validate.cjs";
import {
  fields,
  nativeFields,
  volumeTypes,
  overlaySandbox,
  keyedTables,
} from "./generated.js";
export type Config = Record<string, any>;
export { fields, volumeTypes };
export type VolumeSource = "folder" | "volume" | keyof typeof volumeTypes;
export function directorySource(source?: VolumeSource) {
  return source === undefined || source === "folder" || source === "volume";
}
export function sourceTitle(source?: VolumeSource) {
  return !source
    ? "管理员目录"
    : source === "folder"
      ? "宿主文件夹"
      : source === "volume"
        ? "持久数据卷"
        : volumeTypes[source][0];
}
export const defaultDshCwd = "/";
export const initial: Config = {
  runtimes: ["bash", "ts"],
  workspace_mode: "sync",
  workspace_commit: "success",
  backend: {
    type: "local",
    macos: { volume_mode: "sync" },
    linux: { volume_mode: "sync" },
    wsl: { volume_mode: "sync" },
  },
};
export const dshInitial: Config = {
  ...initial,
  cwd: "/",
  mounts: {
    workspace: { type: "session", writable: true },
  },
};
export const backendFields = (kind: string): Config =>
  (kind === "winfsp" ? nativeFields : fields.backend.properties[kind])
    ?.properties ?? {};
// Host executables and credential paths may only come from deployment configuration.
export const connectionFields: Record<string, string[]> = {
  docker: ["image", "lifecycle"],
  cube: [
    "endpoint",
    "sandbox_url",
    "template",
    "volume_mode",
    "max_instances",
    "failure_retention_seconds",
  ],
  e2b: [
    "template",
    "volume_mode",
    "max_instances",
    "failure_retention_seconds",
  ],
  microvm: ["host", "port", "volume_mode"],
  agentenv: ["template"],
};
export type BackendConnections = {
  revision: string;
  // A null entry offers setup. Administrator-provided settings are never sent.
  entries: Record<string, Config | null>;
};
const mountNames = fields.mounts.propertyNames;
const volumeName = new RegExp(mountNames.pattern);
export function volumeNameIssue(name: string) {
  if (
    mountNames.not.enum.includes(name) ||
    ["dsh-runtime", "constructor", "prototype"].includes(name)
  )
    return "此名称由系统保留，请更换卷名。";
  if (name.length > 64 || !volumeName.test(name))
    return "以小写字母开头，可用小写字母、数字、连字符和下划线，最多 64 位。";
}
export type MountGrant = {
  name: string;
  path: string;
  writable: boolean;
  bind: boolean;
  /** Absent for a fixed deployment grant. */
  source?: VolumeSource;
  dependsOn?: string[];
  editable?: boolean;
};
export type GrantDetail = MountGrant & {
  source: VolumeSource;
  admin?: boolean;
  options?: Config;
  hasToken?: boolean;
  hasSecret?: boolean;
  revision: string;
};
export type MountInfo = {
  path: string;
  type: string;
  access: string;
  mode: string;
};
export type ProcessUsage = { cpuPercent?: number; rssBytes?: number };
export type Instance = {
  id: string;
  scope: string;
  backend: string;
  instanceId?: string;
  mounts: string[];
  volumes: MountInfo[];
  usage?: ProcessUsage;
  cwd?: string;
  privateVolume?: boolean;
  workspaceBytes: number;
  workspaceFiles: number;
  workspaceLimit?: number;
  stdoutBytes: number;
  stderrBytes: number;
  elapsedMs: number;
  executions: number;
  runningSince?: number;
  idle?: number;
  busy?: boolean;
  permission?: string;
  sync?: string;
  preset?: string;
  running: number;
  age: number;
  sent: number;
  received: number;
  history: {
    status: string;
    elapsedMs: number;
    kind: string;
    endedAt: number;
  }[];
};
export type CubeTemplate = {
  id: string;
  names: string[];
  status?: string;
  cpuCount?: number;
  memoryMB?: number;
  diskSizeMB?: number;
};
export type DshControls = {
  capacity: number;
  idleSeconds: number;
  managerLimits: { max_instances?: number; idle_seconds?: number };
  localHost: boolean;
  routing?: {
    defaultHost: "local" | "sandbox";
    showSwitcher: boolean;
  };
};

// Only the global DSH editor receives controls. Neither scoped drafts nor
// the standalone SDK configurator can write these tables.
export function dshDraft(
  text: string,
  controls?: DshControls,
  config = decode(text),
) {
  const { manager, routing, ...sandbox } = config;
  if (!controls) {
    if (manager !== undefined || routing !== undefined)
      throw Error("host.manager 和 host.routing 只能在 DSH 全局默认中设置");
    return { text, sandbox, settings: undefined };
  }
  if (!validateSettings({ manager, routing })) {
    const error = validateSettings.errors?.[0];
    throw Error(
      [
        "宿主设置无效",
        error?.instancePath,
        (error?.params as Config)?.additionalProperty,
        error?.message,
      ]
        .filter(Boolean)
        .join(" "),
    );
  }
  if (routing && !controls.routing) throw Error("宿主未允许配置执行环境");
  if (routing?.default_host === "local" && !controls.localHost)
    throw Error("宿主未允许本机执行");
  const limits = {
    max_instances: (manager?.max_instances ?? controls.capacity) as number,
    idle_seconds: (manager?.idle_seconds ?? controls.idleSeconds) as number,
  };
  for (const k of ["max_instances", "idle_seconds"] as const) {
    const cap = controls.managerLimits[k];
    if (cap !== undefined && limits[k] > cap)
      throw Error("host.manager." + k + " 超过管理员上限 " + cap);
  }
  const settings = {
    manager: limits,
    ...(controls.routing
      ? {
          routing: {
            default_host: (routing?.default_host ??
              controls.routing.defaultHost) as "local" | "sandbox",
            show_switcher: (routing?.show_switcher ??
              controls.routing.showSwitcher) as boolean,
          },
        }
      : {}),
  };
  // Preserve comments in complete documents. A sandbox-only import
  // inherits the current controls instead of routing sessions to local.
  if (
    manager?.max_instances === undefined ||
    manager?.idle_seconds === undefined ||
    (controls.routing &&
      (routing?.default_host === undefined ||
        routing?.show_switcher === undefined))
  ) {
    text =
      !manager && !routing
        ? text + "\n" + stringify({ host: settings })
        : serialize({ ...sandbox, ...settings });
    if (new TextEncoder().encode(text).length > maxSize)
      throw Error("全局配置超过 128 KiB");
  }
  return { text, sandbox, settings };
}

export type Snapshot = {
  /** Resolved sandbox before administrator caps. */
  text: string;
  /** Only the current scope is edited or written back. */
  scopeText: string;
  parent?: Config;
  origins: Record<string, string>;
  ceilings?: Record<string, number>;
  revision: string;
  scopes: string[];
  scope: string;
  source: string;
  instances: Instance[];
  notice?: string;
  restrictions?: string[];
  hostUsage?: ProcessUsage;
  effectiveText?: string;
  management?: DshControls & {
    platform: string;
    backends: string[];
    connections?: BackendConnections;
    presets: string[];
    mounts: MountGrant[];
    /** Separate from the scope revision. Only the owner can change grants. */
    volumeRevision?: string;
    cube: boolean;
  };
  templates?: { items: CubeTemplate[]; more: boolean };
  reconciliation?: { pending: string[]; unknown: string[] };
  grantDetail?: GrantDetail;
};
export type Request = {
  op:
    | "load"
    | "grant"
    | "update-grant"
    | "inspect-grant"
    | "revoke"
    | "save"
    | "save-backend"
    | "remove-backend"
    | "test-backend"
    | "check"
    | "probe"
    | "release"
    | "reset"
    | "preview"
    | "release-idle"
    | "templates"
    | "reconcile"
    | "tools";
  scope: string;
  revision?: string;
  text?: string;
  id?: string;
};
export type ConsoleHost = (request: Request) => Promise<Snapshot>;
// The form model keeps the two host sections separate from SDK fields.
// Only these boundary functions handle the on-disk namespaces.
export function serialize({ manager, routing, ...sandbox }: Config) {
  const host = {
    ...(manager !== undefined && { manager }),
    ...(routing !== undefined && { routing }),
  };
  return stringify({ ...(Object.keys(host).length ? { host } : {}), sandbox });
}
export function hostToml(host: Config) {
  return stringify({ host });
}
export function decode(source: string): Config {
  const doc = parseTable(source);
  const { sandbox, host } = doc;
  if (
    Object.keys(doc).some((k) => k !== "host" && k !== "sandbox") ||
    !sandbox ||
    typeof sandbox !== "object" ||
    Array.isArray(sandbox) ||
    sandbox instanceof Date
  )
    throw Error("请使用 [sandbox] 或 [sandbox.*]，宿主设置放在 [host.*]");
  if (Object.hasOwn(sandbox, "manager") || Object.hasOwn(sandbox, "routing"))
    throw Error("宿主设置仅允许使用 host.manager 和 host.routing");
  if (
    host !== undefined &&
    (!host ||
      typeof host !== "object" ||
      Array.isArray(host) ||
      !Object.keys(host).length ||
      Object.keys(host).some((k) => k !== "manager" && k !== "routing"))
  )
    throw Error("宿主设置无效，请检查 host.manager 和 host.routing");
  return { ...sandbox, ...host };
}

export function resolveScope(parent: Config, layer: Config) {
  const hasExternal = (mounts?: Config) =>
    Object.values(mounts ?? {}).some((m) => (m as Config)?.type !== "session");
  if (layer.backend === undefined && hasExternal(layer.mounts))
    throw Error("挂载目录时请同时声明 sandbox.backend，避免上级切换执行位置");
  if (
    layer.backend !== undefined &&
    hasExternal(parent.mounts) &&
    layer.mounts === undefined
  )
    throw Error(
      "指定后端时请重新声明挂载，或使用空的 [sandbox.mounts] 清空挂载",
    );
  const carrySession =
    layer.backend !== undefined &&
    !hasExternal(parent.mounts) &&
    layer.mounts === undefined &&
    !!parent.mounts;
  const merged = overlaySandbox(
    carrySession ? { ...parent, mounts: undefined } : parent,
    layer,
  );
  if (carrySession) merged.mounts = parent.mounts;
  return merged;
}

// The form displays inherited values. Persist only groups the owner edited,
// including explicit values that happen to equal their parent.
export function editScope(local: Config, before: Config, after: Config) {
  const out = structuredClone(local);
  const differs = (k: string) =>
    JSON.stringify(before[k]) !== JSON.stringify(after[k]);
  for (const k of new Set([...Object.keys(before), ...Object.keys(after)])) {
    if (!differs(k)) continue;
    if (after[k] === undefined) delete out[k];
    else out[k] = after[k];
  }
  if (
    differs("permissions") ||
    (differs("default_permissions") && !after.default_permissions)
  ) {
    out.permissions = after.permissions ?? {};
    if (after.default_permissions)
      out.default_permissions = after.default_permissions;
  }
  if (differs("backend") || differs("mounts")) {
    const changed =
      (before.backend?.type ?? "local") !== (after.backend?.type ?? "local");
    // A target switch requires a fresh, explicit mount selection.
    out.mounts = changed ? {} : (after.mounts ?? {});
    out.backend = after.backend ?? { type: "local" };
  }
  return out;
}
export function fieldPaths(data: Config) {
  return Object.keys(data).flatMap((k) =>
    keyedTables.some((name) => name === k)
      ? Object.keys(data[k] ?? {}).map((field) => k + "." + field)
      : [k],
  );
}

export const maxSize = 128 * 1024;
export function parseTable(source: string): Config {
  if (new TextEncoder().encode(source).length > maxSize)
    throw Error("配置超过 128 KiB");
  const data = parse(source, { maxDepth: 24 }) as Config;
  const checkKeys = (v: unknown) => {
    if (v && typeof v === "object")
      for (const [k, value] of Object.entries(v)) {
        if (["__proto__", "constructor", "prototype"].includes(k))
          throw Error("请更换保留名称 " + k);
        checkKeys(value);
      }
  };
  checkKeys(data);
  return data;
}
export function issues(
  c: Config,
  supplied: readonly string[] = [],
  allowReferences = false,
  dsh = false,
): string[] {
  if (c.cwd !== undefined && !dsh) return ["cwd 仅适用于 DSH 配置"];
  if (!validate(c))
    return (validate.errors ?? []).map((e) =>
      [
        e.instancePath,
        (e.params as Config).additionalProperty ??
          (e.params as Config).propertyName,
        e.message,
      ]
        .filter(Boolean)
        .join(" "),
    );
  const errors: string[] = [];
  if (c.cwd && c.cwd !== "/" && volumeNameIssue(c.cwd.slice(1)))
    errors.push("工作目录不能使用系统保留名称");
  const kind = c.backend?.type ?? "local",
    spec = c.backend?.[kind] ?? {};
  const need = supplied.includes(kind)
    ? []
    : (fields.backend.properties[kind]?.required ?? []);
  for (const k of need) if (!spec[k]) errors.push("请填写 " + kind + "." + k);
  if (spec.api_key_file && !absolute(spec.api_key_file))
    errors.push("密钥文件需要绝对路径");
  if (kind === "agentenv" && c.workspace_mode === "incremental")
    errors.push("AgentENV 只支持同步工作区");
  if (
    kind === "macos" &&
    (c.limits?.memory_bytes || c.limits?.processes || c.limits?.scratch_bytes)
  )
    errors.push("macOS 不支持进程数、内存或临时盘限制");
  if (
    ["projfs", "winfsp"].includes(kind) &&
    (c.limits?.file_bytes || c.limits?.scratch_bytes)
  )
    errors.push("原生 Windows 不支持 file_bytes 或 scratch_bytes");
  const mounts: Record<string, Config> = c.mounts ?? {};
  let sessionMounts = 0;
  for (const [name, m] of Object.entries(mounts)) {
    if (m.type === "session") {
      if (!dsh || volumeNameIssue(name))
        errors.push("/" + name + " 仅适用于 DSH 会话私有卷");
      if (++sessionMounts > 1)
        errors.push("每个配置最多挂载一个会话私有卷");
      continue;
    }
    if (m.type !== "directory") {
      if (!allowReferences || volumeNameIssue(name))
        errors.push("/" + name + " 需要宿主授权的数据卷");
      continue;
    }
    if (!absolute(m.path) || /^([A-Za-z]:)?[\\/]+$/.test(m.path))
      errors.push("/" + name + " 需指定宿主上的非根绝对目录");
    if (m.mode === "bind") {
      if (!["linux", "macos", "docker", "local"].includes(kind))
        errors.push("bind 只可用于本机 Linux、macOS 或 Docker");
      if (m.writable && c.workspace_commit === "manual")
        errors.push("可写 bind 无法手动提交");
    }
  }
  const profiles = c.permissions ?? {};
  if (
    c.default_permissions !== undefined &&
    !Object.hasOwn(profiles, c.default_permissions)
  )
    errors.push("未找到默认权限模板");
  for (const key of Object.keys(profiles)) {
    const seen = new Set<string>();
    let n: string | undefined = key;
    while (n !== undefined) {
      if (!Object.hasOwn(profiles, n) || seen.has(n)) {
        errors.push("权限模板不存在或循环继承 · " + n);
        break;
      }
      seen.add(n);
      const profile: Config = profiles[n];
      if (profile.network?.mode && profile.network.mode !== "deny")
        errors.push("内置后端只接受禁止联网策略");
      for (const paths of Object.values(profile.filesystem ?? {}) as string[][])
        for (const p of paths) {
          if (
            p.split("/").some((k) => k === ".." || k === ".") ||
            p.includes("\\")
          )
            errors.push("无效路径 " + p);
        }
      n = profile.extends;
    }
  }
  return [...new Set(errors)];
}
function absolute(path: string) {
  return /^(?:\/|[a-zA-Z]:[\\/])/.test(path);
}
export function checked(
  source: string,
  supplied?: readonly string[],
  allowReferences = false,
  dsh = false,
) {
  const c = decode(source),
    errors = issues(c, supplied, allowReferences, dsh);
  if (errors.length) throw Error(errors.join(" · "));
  return c;
}
