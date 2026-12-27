import {
  createContext,
  useContext,
  type ComponentType,
  type ComponentProps,
  type ButtonHTMLAttributes,
  useState,
  useEffect,
  useRef,
} from "react";
import {
  initial,
  defaultDshCwd,
  resolveScope,
  editScope,
  dshDraft,
  serialize,
  decode,
  issues,
  fields,
  backendFields,
  connectionFields,
  maxSize,
  type Config,
  type ConsoleHost,
  type Snapshot,
  type CubeTemplate,
  type Request,
  type ProcessUsage,
  type Instance,
  type GrantDetail,
  type MountGrant,
  type VolumeSource,
  directorySource,
  sourceTitle,
  volumeTypes,
  volumeNameIssue,
} from "./model.js";
import { styles } from "./generated.js";
export type { ConsoleHost, Snapshot, Request } from "./model.js";
const titles: Record<string, string> = {
  local: "自动选择",
  macos: "macOS · Seatbelt",
  linux: "Linux · Bubblewrap",
  wsl: "Windows · WSL2",
  winfsp: "Windows · WinFsp",
  projfs: "Windows · ProjFS",
  docker: "Docker",
  e2b: "E2B",
  cube: "Cube",
  agentenv: "AgentENV",
  microvm: "MicroVM · SSH",
  volume_mode: "服务卷模式",
  runtime_paths: "只读依赖路径（每行一条）",
  python: "Python 解释器",
  distribution: "发行版",
  image: "镜像",
  lifecycle: "容器生命周期",
  template: "模板",
  api_key_file: "密钥文件路径",
  endpoint: "控制面地址",
  sandbox_url: "来宾地址",
  identity_file: "SSH 密钥路径",
  ssh: "SSH 客户端",
  host: "SSH 主机或配置别名",
  port: "端口",
  cli: "命令行程序",
  failure_retention_seconds: "失败保留（秒）",
  idle_seconds: "空闲保留（秒）",
  max_instances: "最大实例数",
  session_idle_seconds: "空闲回收（秒）",
  session_max_seconds: "最长寿命（秒）",
  cleanup_interval_seconds: "扫描间隔（秒）",
  cpu_seconds: "CPU（秒）",
  memory_bytes: "内存",
  processes: "进程数",
  file_bytes: "单个文件",
  scratch_bytes: "临时盘",
  sync_input_bytes: "同步输入",
  workspace_bytes: "工作区",
  files: "工作区条目数",
  timeout: "执行超时（秒）",
  output_bytes: "输出上限",
  stderr_bytes: "标准错误",
  transfer_seconds: "传输时限（秒）",
  process_cache_bytes: "进程缓存",
  execution_cache_bytes: "执行缓存",
  mount_cache_bytes: "挂载缓存",
  cache_ttl_ms: "缓存有效期（毫秒）",
  io_concurrency: "I/O 并发数",
  io_inflight_bytes: "在途数据",
  io_chunk_bytes: "分块大小",
  volume_fallback_bytes: "整文件回退",
  directory_prefetch_entries: "目录预取条目上限",
  directory_page_entries: "每页目录项",
  volume_operations: "卷操作数",
  volume_entries: "遍历条目数",
};
const connectionHelp: Record<string, string> = {
  docker:
    "使用宿主已有的镜像。DSH 原生模式需要 Bash 和 Node，文件搜索还需 ripgrep。",
  cube: "填写 Cube 控制面和来宾入口的 HTTPS 地址。远端模板需要 Node、Bash 和 Bubblewrap，首次使用建议选择同步副本。",
  e2b: "填写 E2B 模板名称或 ID。模板需要 Node、Bash 和 Bubblewrap。启动实例可能产生费用。",
  microvm:
    "连接已有 Linux 主机。填写 user@host 或 SSH 别名，密钥使用宿主 SSH 配置。请预先登记主机密钥，端口留空时沿用 SSH 配置。",
  agentenv: "使用已登录的宿主 aenv 命令，仅支持 Provider 和同步文件传输。",
};
const hints: Record<string, string> = {
  sync: "同步副本",
  incremental: "增量传输",
  manual: "手动提交",
  success: "成功后提交",
  completed: "完成后提交",
  execution: "每次执行",
  session: "复用至会话结束",
  webdav: "WebDAV · 只读按需",
  fuse: "FUSE · 实时访问",
  projfs: "ProjFS · 只读按需",
  bind: "Bind · 直接挂载",
};
export type Controls = {
  checkbox: ComponentType<{
    label: string;
    checked: boolean;
    disabled?: boolean;
    onChange: (next: boolean) => void;
  }>;
  input: ComponentType<React.InputHTMLAttributes<HTMLInputElement>>;
  confirm: ComponentType<{
    message: string;
    close: () => void;
    run: () => void;
  }>;
  action: ComponentType<
    ButtonHTMLAttributes<HTMLButtonElement> & { "data-action"?: string }
  >;
  choice: ComponentType<{
    label: string;
    value: string;
    choices: string[];
    names: Record<string, string>;
    change: (value: string) => void;
    searchPlaceholder?: string;
  }>;
  tabs: ComponentType<{
    pages: string[];
    current: number;
    change: (n: number) => void;
    disabled: boolean;
  }>;
};
const Skin = createContext<Controls | undefined>(undefined);
function Check(props: ComponentProps<Controls["checkbox"]>) {
  const Native = useContext(Skin)?.checkbox;
  if (Native) return <Native {...props} />;
  return (
    <label>
      <input
        type="checkbox"
        checked={props.checked}
        disabled={props.disabled}
        onChange={(e) => props.onChange(e.target.checked)}
      />
      {props.label}
    </label>
  );
}
function Field(props: React.InputHTMLAttributes<HTMLInputElement>) {
  const Control = useContext(Skin)?.input ?? "input";
  return <Control {...props} />;
}
function Action(props: ButtonHTMLAttributes<HTMLButtonElement>) {
  const Control = useContext(Skin)?.action ?? "button";
  return <Control {...props} />;
}
function Choice({
  label,
  value,
  choices,
  change,
  names,
  searchPlaceholder,
}: ComponentProps<Controls["choice"]>) {
  const Control = useContext(Skin)?.choice;
  const [query, setQuery] = useState("");
  if (Control) {
    return (
      <Control
        {...{ label, value, choices, change, names, searchPlaceholder }}
      />
    );
  }
  const tokens = searchPlaceholder
    ? query.trim().toLowerCase().split(/\s+/).filter(Boolean)
    : [];
  const filtered = tokens.length
    ? choices.filter((v) => {
        const text = (
          (Object.hasOwn(names, v) ? names[v] : v) +
          " " +
          v
        ).toLowerCase();
        return v === value || tokens.every((t) => text.includes(t));
      })
    : choices;
  return (
    <label>
      {label}
      {searchPlaceholder && (
        <input
          type="search"
          aria-label={searchPlaceholder}
          placeholder={searchPlaceholder}
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
      )}
      <select value={value} onChange={(e) => change(e.target.value)}>
        {filtered.map((v) => (
          <option key={v} value={v}>
            {Object.hasOwn(names, v) ? names[v] : v}
          </option>
        ))}
      </select>
    </label>
  );
}
function select(
  label: string,
  value: string,
  choices: string[],
  change: (v: string) => void,
  names = hints,
  searchPlaceholder?: string,
) {
  return (
    <Choice {...{ label, value, choices, change, names, searchPlaceholder }} />
  );
}
type DirectoryPicker = (props: {
  open: boolean;
  busy: boolean;
  onPicked: (path: string) => void;
  onCancel: () => void;
  onError: (message: string) => void;
}) => React.ReactNode;

type DraftGrant = MountGrant & { options?: Config };
type PendingGrant = {
  source: VolumeSource;
  name?: string;
  path?: string;
  editing?: GrantDetail;
};
type GrantProps = PendingGrant & {
  grants: MountGrant[];
  bindAvailable: boolean;
  picker?: DirectoryPicker;
  cancel: () => void;
  submit: (grant: DraftGrant, attach: boolean) => void;
};
const sources: VolumeSource[] = [
  "folder",
  "volume",
  ...(Object.keys(volumeTypes) as (keyof typeof volumeTypes)[]).filter(
    (k) => k !== "session",
  ),
];
const sourceTitles = Object.fromEntries(
  sources.map((k) => [k, sourceTitle(k)]),
);
function GrantForm(props: GrantProps) {
  const [kind, setKind] = useState(props.source);
  return (
    <div className="bs-mount bs-new-volume">
      {props.editing ? (
        <>
          <strong>
            {props.editing.admin
              ? "编辑管理员目录 · /" + props.editing.name
              : "编辑数据卷 · /" + props.editing.name + " · " + sourceTitle(kind)}
          </strong>
          {!props.editing.admin &&
            select(
              "数据卷类型",
              kind,
              sources,
              (v) => setKind(v as VolumeSource),
              sourceTitles,
            )}
        </>
      ) : props.name ? (
        <strong>
          补充授权 · /{props.name} · {sourceTitle(kind)}
        </strong>
      ) : (
        select(
          "数据卷类型",
          kind,
          sources,
          (v) => setKind(v as VolumeSource),
          sourceTitles,
        )
      )}
      <GrantFields key={kind} {...props} source={kind} />
    </div>
  );
}

function singleHttpsOrigin(urls: string[]) {
  const origins = new Set<string>();
  for (const raw of urls) {
    try {
      const u = new URL(raw);
      if (u.protocol !== "https:") return "";
      origins.add(u.origin);
    } catch {
      return "";
    }
  }
  return origins.size === 1 ? [...origins][0] : "";
}

function GrantFields({
  name: requestedName,
  path: requestedPath,
  source,
  editing,
  grants,
  bindAvailable,
  picker,
  cancel,
  submit,
}: GrantProps) {
  const sameSource = editing?.source === source;
  const initialOpts = sameSource ? (editing.options ?? {}) : {};
  const [name, setName] = useState(editing?.name ?? requestedName ?? "");
  const [path, setPath] = useState(
    sameSource ? editing.path || (initialOpts.path ?? "") : (requestedPath ?? ""),
  );
  const [writable, setWritable] = useState(editing ? editing.writable : false);
  const [bind, setBind] = useState(
    editing && directorySource(source) ? editing.bind : false,
  );
  const [picking, setPicking] = useState(false);
  const [error, setError] = useState("");
  const choices = grants
    .filter((g) => g.source && g.name !== editing?.name)
    .map((g) => g.name);
  const [values, setValues] = useState<Record<string, string>>(() => {
    if (!sameSource) return {};
    const init: Record<string, string> = {};
    for (const k of [
      "commit",
      "endpoint",
      "user",
      "region",
      "bucket",
      "prefix",
      "parent",
    ]) {
      if (typeof initialOpts[k] === "string") init[k] = initialOpts[k];
    }
    return init;
  });
  const [keepToken, setKeepToken] = useState(
    sameSource && Boolean(editing?.hasToken),
  );
  const [keepSecret] = useState(sameSource && Boolean(editing?.hasSecret));
  const blank = { path: "", value: "", parent: choices[0] ?? "" };
  const [rows, setRows] = useState(() => {
    if (!sameSource || !Array.isArray(initialOpts.files)) return [blank];
    if (!initialOpts.files.length) return [blank];
    return initialOpts.files.map((item: Config) => ({
      path: typeof item.path === "string" ? item.path : "",
      value:
        source === "composite"
          ? ""
          : source === "manifest"
            ? typeof item.value?.key === "string"
              ? item.value.key
              : ""
            : typeof item.value === "string"
              ? item.value
              : "",
      parent:
        source === "composite"
          ? typeof item.value === "string"
            ? item.value
            : (choices[0] ?? "")
          : source === "manifest"
            ? typeof item.value?.parent === "string"
              ? item.value.parent
              : (choices[0] ?? "")
            : (choices[0] ?? ""),
    }));
  });
  const folder = source === "folder";
  const dir = directorySource(source);
  const pick = folder || source === "git";
  const isFile = source === "file" || source === "archive";
  const remote = source === "s3" || source === "webdav";
  const view = ["sub", "overlay", "composite", "manifest"].includes(source);
  const parent = values.parent ?? choices[0] ?? "";
  const pairs = [
    "http",
    "generated",
    "memory",
    "composite",
    "manifest",
  ].includes(source);
  const text = source === "memory" || source === "generated";
  const emptyMemory =
    source === "memory" && rows.length === 1 && !rows[0].path && !rows[0].value;
  const fields =
    source === "folder" || source === "volume"
      ? undefined
      : volumeTypes[source];
  const oldHttpOrigin =
    sameSource && source === "http" && editing?.hasToken
      ? singleHttpsOrigin(
          ((initialOpts.files ?? []) as Config[]).map((f) =>
            typeof f.value === "string" ? f.value : "",
          ),
        )
      : "";
  const curHttpOrigin =
    source === "http" ? singleHttpsOrigin(rows.map((r) => r.value)) : "";
  const httpCanKeepToken =
    sameSource &&
    source === "http" &&
    Boolean(editing?.hasToken) &&
    Boolean(oldHttpOrigin) &&
    oldHttpOrigin === curHttpOrigin;
  const httpKeepSavedToken = httpCanKeepToken && keepToken && !values.token;
  const remoteHasSavedSecret =
    remote &&
    keepSecret &&
    sameSource &&
    Boolean(editing?.hasSecret) &&
    Boolean(values.user) &&
    (values.endpoint ?? "") === (initialOpts.endpoint ?? "") &&
    (values.user ?? "") === (initialOpts.user ?? "");
  const effectiveSecret = Boolean(values.secret) || remoteHasSavedSecret;
  const writeAllowed =
    (!fields || fields[2]) && (!remote || !!(values.user && effectiveSecret));
  const problem = volumeNameIssue(name);
  const nameLocked =
    (!!requestedName && !editing) ||
    (!!editing && (editing.source === "database" || source === "database"));
  const valid =
    !problem &&
    (!(pick || isFile) || !!path.trim()) &&
    (!view || !!parent) &&
    (source !== "sub" || !!values.prefix) &&
    (source !== "git" ||
      /^[a-f0-9]{40}(?:[a-f0-9]{24})?$/.test(values.commit ?? "")) &&
    (source !== "webdav" || !!values.endpoint) &&
    (source !== "s3" || !!(values.bucket && values.region)) &&
    (!remote || !!values.user === effectiveSecret) &&
    (!pairs ||
      emptyMemory ||
      rows.every((r) => r.path && (text || source === "composite" || r.value)));
  function grant(attach: boolean) {
    const options: Config = {};
    if (isFile || pick) options.path = path;
    if (source === "git") options.commit = values.commit;
    if (source === "http") {
      options.token = values.token ?? "";
      if (editing && httpKeepSavedToken) options.keepToken = true;
    }
    if (remote) {
      for (const key of [
        "endpoint",
        "user",
        "secret",
        ...(source === "s3" ? ["region", "bucket", "prefix"] : []),
      ])
        options[key] = values[key] ?? "";
      if (editing && remoteHasSavedSecret && !values.secret)
        options.keepSecret = true;
    }
    if (source === "sub" || source === "overlay") options.parent = parent;
    if (source === "sub") options.prefix = values.prefix;
    if (pairs)
      options.files = emptyMemory
        ? []
        : rows.map((r) => ({
            path: r.path,
            value:
              source === "composite"
                ? r.parent
                : source === "manifest"
                  ? { parent: r.parent, key: r.value }
                  : r.value,
          }));
    submit(
      {
        name,
        source,
        path,
        options,
        writable: writeAllowed && writable,
        bind: dir && bind && bindAvailable,
      },
      attach,
    );
  }
  function picked(value: string) {
    setPicking(false);
    setPath(value);
    if (!name) {
      const leaf = value.split(/[\\/]/).at(-1)?.toLowerCase();
      if (leaf && !volumeNameIssue(leaf)) setName(leaf);
    }
  }
  function field(key: string, label: string, placeholder = "", secret = false) {
    return (
      <label>
        {label}
        <Field
          value={values[key] ?? ""}
          type={secret ? "password" : "text"}
          autoComplete={secret ? "new-password" : "off"}
          disabled={secret && !globalThis.isSecureContext}
          placeholder={placeholder}
          onChange={(e) => setValues({ ...values, [key]: e.target.value })}
        />
      </label>
    );
  }
  const parents = Object.fromEntries(choices.map((n) => [n, "/" + n]));
  return (
    <>
      <p>
        {fields?.[1] ??
          (folder
            ? "仅选择任务需要的子目录，隐藏文件也可能被读取。"
            : "由宿主管理存储。挂载同名卷的会话共享文件，释放实例后仍保留。重新授权同名卷会继续使用原有数据。")}
      </p>
      {view && !choices.length && (
        <small role="alert">请先授权一个来源卷，可选择「仅授权」。</small>
      )}
      {pick && (
        <>
          <div className="bs-folder-path">
            <label>
              {folder ? "文件夹路径" : "本地仓库路径"}
              <Field
                value={path}
                placeholder="宿主上的绝对路径"
                onChange={(e) => setPath(e.target.value)}
              />
            </label>
            {picker && (
              <Action
                onClick={() => {
                  setError("");
                  setPicking(true);
                }}
              >
                选择文件夹
              </Action>
            )}
          </div>
          {picking &&
            picker?.({
              open: true,
              busy: false,
              onPicked: picked,
              onCancel: () => setPicking(false),
              onError: (msg) => {
                setPicking(false);
                setError(msg);
              },
            })}
          {error && (
            <small role="alert" className="bs-bad">
              {error}，也可以手动输入路径。
            </small>
          )}
        </>
      )}
      {isFile && (
        <label>
          {source === "file" ? "本地文件路径" : "ZIP 文件路径"}
          <Field
            value={path}
            placeholder="DSH 宿主上的文件绝对路径"
            onChange={(e) => setPath(e.target.value)}
          />
        </label>
      )}
      {source === "git" &&
        field("commit", "提交 ID", "完整的 40 或 64 位小写哈希")}
      {source === "generated" && (
        <small>
          {
            "占位符 {{name}} 为卷名，{{path}} 为相对路径，{{now}} 为首次读取的 UTC 时间。"
          }
        </small>
      )}
      {(source === "sub" || source === "overlay") &&
        !!choices.length &&
        select(
          "来源卷",
          parent,
          choices,
          (v) => setValues({ ...values, parent: v }),
          parents,
        )}
      {source === "sub" && field("prefix", "子目录路径", "例如 docs/api")}
      {pairs && (!view || !!choices.length) && (
        <>
          {rows.map((r, i) => {
            const update = (patch: Partial<typeof r>) =>
              setRows(
                rows.map((old, j) => (i === j ? { ...old, ...patch } : old)),
              );
            return (
              <div key={i} className="bs-source-entry">
                {view &&
                  select(
                    "来源卷",
                    r.parent,
                    choices,
                    (v) => update({ parent: v }),
                    parents,
                  )}
                {source === "manifest" && (
                  <label>
                    源文件相对路径
                    <Field
                      value={r.value}
                      onChange={(e) => update({ value: e.target.value })}
                    />
                  </label>
                )}
                <label>
                  {source === "composite" ? "一级目录名" : "卷内文件路径"}
                  <Field
                    value={r.path}
                    placeholder={
                      source === "composite"
                        ? "例如 docs"
                        : source === "memory"
                          ? "留空可创建空卷"
                          : "例如 docs/readme.txt"
                    }
                    onChange={(e) => update({ path: e.target.value })}
                  />
                </label>
                {text && (
                  <label>
                    {source === "memory" ? "初始文本" : "文本模板"}
                    <textarea
                      rows={3}
                      value={r.value}
                      onChange={(e) => update({ value: e.target.value })}
                    />
                  </label>
                )}
                {source === "http" && (
                  <label>
                    文件 URL
                    <Field
                      value={r.value}
                      autoComplete="off"
                      placeholder="https://example.org/readme.txt"
                      onChange={(e) => update({ value: e.target.value })}
                    />
                  </label>
                )}
                {rows.length > 1 && (
                  <Action
                    onClick={() => setRows(rows.filter((_, j) => j !== i))}
                  >
                    移除此项
                  </Action>
                )}
              </div>
            );
          })}
          <Action
            disabled={rows.length >= 128}
            onClick={() => setRows([...rows, blank])}
          >
            {source === "composite" ? "添加子目录" : "添加文件"}
          </Action>
        </>
      )}
      {source === "http" && (
        <>
          {field(
            "token",
            "Bearer 令牌（可选）",
            httpKeepSavedToken
              ? "已保存令牌，留空保留原值"
              : sameSource && editing?.hasToken && !httpCanKeepToken
                ? "站点地址已变化，如需令牌请重新填写"
                : "仅同一 HTTPS 站点",
            true,
          )}
          {sameSource &&
            editing?.hasToken &&
            !values.token &&
            (httpCanKeepToken ? (
              <Check
                label="保留已保存的 Bearer 令牌（取消勾选则清空）"
                checked={keepToken}
                onChange={setKeepToken}
              />
            ) : (
              <small>
                站点地址已变化，原 Bearer 令牌不会自动沿用；留空将以匿名方式访问。
              </small>
            ))}
        </>
      )}
      {source === "s3" && (
        <>
          {field("bucket", "存储桶")}
          {field("region", "区域", "例如 us-east-1")}
          {field("prefix", "前缀（可选）", "例如 data/reports")}
        </>
      )}
      {remote && (
        <>
          {field(
            "endpoint",
            source === "s3" ? "服务地址（可选）" : "WebDAV 服务地址",
            "https://…",
          )}
          {field("user", source === "s3" ? "Access Key ID" : "用户名")}
          {field(
            "secret",
            source === "s3" ? "Secret Access Key" : "密码",
            remoteHasSavedSecret
              ? "已保存密钥，留空保留原值"
              : sameSource && editing?.hasSecret && values.user
                ? "地址或账号已变化，请重新填写密钥"
                : "",
            true,
          )}
          {remoteHasSavedSecret && !values.secret && (
            <small>
              已保留原密钥；修改服务地址、账号或清空账号时需重新填写。
            </small>
          )}
          <small>
            匿名访问仅支持读取。开启写入需支持条件写，不支持删除或改名。
          </small>
        </>
      )}
      {(remote || source === "http") && (
        <small>
          {globalThis.isSecureContext
            ? "仅使用可信地址。凭据保存在宿主私有文件中，授权后不再显示。"
            : "使用 HTTPS 或本机回环地址打开 DSH 后可填写凭据。"}
        </small>
      )}
      <label>
        沙盒挂载目录名
        <Field
          readOnly={nameLocked}
          placeholder={
            folder
              ? "例如 repo（挂载到 /repo）"
              : "例如 reports（挂载到 /reports）"
          }
          value={name}
          onChange={(e) => setName(e.target.value.replace(/^\//, ""))}
        />
      </label>
      <small className={name && problem ? "bs-bad" : undefined}>
        {problem ??
          (name
            ? "沙盒内挂载路径：/" +
              name +
              " · 在其他目录运行 Bash 时使用 ../" +
              name
            : "将挂载到沙盒根目录下的 /<目录名>（单层顶级目录）")}
      </small>
      <div className="bs-checks">
        {writeAllowed ? (
          <Check
            label="允许申请写入"
            checked={writable}
            onChange={setWritable}
          />
        ) : (
          <span>只读</span>
        )}
        {dir && bindAvailable && (
          <Check label="允许整卷直挂" checked={bind} onChange={setBind} />
        )}
      </div>
      {writeAllowed && (
        <small>
          授权设定访问上限。加入草稿后默认只读，需在挂载项中另行开启写入。
        </small>
      )}
      <div className="bs-actions">
        <Action
          className="bs-primary"
          disabled={!valid}
          onClick={() => grant(true)}
        >
          {editing ? "保存修改" : "授权并加入草稿"}
        </Action>
        {!editing && !requestedName && (
          <Action disabled={!valid} onClick={() => grant(false)}>
            仅授权
          </Action>
        )}
        <Action onClick={cancel}>取消</Action>
      </div>
    </>
  );
}

function templateLabel(t: CubeTemplate) {
  return [
    t.names[0] ? t.names[0] + " (" + t.id + ")" : t.id,
    t.cpuCount && t.cpuCount + " vCPU",
    t.memoryMB && t.memoryMB + " MiB 内存",
    t.diskSizeMB && t.diskSizeMB + " MiB 磁盘",
  ]
    .filter(Boolean)
    .join(" · ");
}

function CubePicker({
  host,
  endpoint,
  apiKey,
  revision,
  saved,
  selected,
  choose,
}: {
  host: ConsoleHost;
  endpoint?: string;
  apiKey?: string;
  revision: string;
  saved: boolean;
  selected?: string;
  choose: (id: string) => void;
}) {
  const [list, setList] = useState<Snapshot["templates"]>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const sequence = useRef(0);
  useEffect(() => {
    sequence.current++;
    setList(undefined);
    setBusy(false);
    setError("");
  }, [endpoint, apiKey, revision, saved]);
  async function query() {
    const current = ++sequence.current;
    setBusy(true);
    setError("");
    setList(undefined);
    try {
      const { templates } = await host({
        op: "templates",
        scope: "global",
        revision,
        ...(apiKey ? { text: JSON.stringify({ endpoint, apiKey }) } : {}),
      });
      if (current === sequence.current) setList(templates);
    } catch {
      if (current === sequence.current)
        setError("无法读取模板，请检查控制面地址和 API Key，或手动填写模板。");
    } finally {
      if (current === sequence.current) setBusy(false);
    }
  }
  const ready = list?.items.filter((t) => t.status === "READY") ?? [];
  const match =
    list?.items.find((t) => t.id === selected) ??
    list?.items.find((t) => selected && t.names.includes(selected));
  return (
    <>
      <div className="bs-actions">
        <Action
          disabled={busy || !endpoint || (!apiKey && !saved)}
          onClick={() => void query()}
        >
          {busy ? "查询中…" : "查询可用模板"}
        </Action>
        <small>只查询控制面，不创建实例。请确认地址可信。</small>
      </div>
      {error && <small role="status">{error}</small>}
      {list && (
        <>
          {ready.length > 0 &&
            select(
              "就绪模板",
              match?.status === "READY" ? match.id : "",
              ["", ...ready.map((t) => t.id)],
              (id) => {
                if (id) choose(id);
              },
              Object.fromEntries([
                ["", "选择模板"],
                ...ready.map((t) => [t.id, templateLabel(t)]),
              ]),
            )}
          <small role="status">
            {ready.length} / {list.items.length} 个模板就绪
            {list.more ? "（列表已截断）" : ""}。
            {selected
              ? "当前模板" +
                (match
                  ? " · " + (match.status ?? "未报告状态")
                  : "未在列表中找到") +
                "。"
              : ""}
            选择后会填入模板 ID，保存连接后生效。未报告状态时可手动填写。
          </small>
        </>
      )}
    </>
  );
}

function put(obj: Config, key: string, value: unknown) {
  if (value === "" || value === undefined) delete obj[key];
  else obj[key] = value;
}
const list = (value: string) => value.split("\n").filter(Boolean);
function Lines({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string[];
  onChange: (v: string[]) => void;
}) {
  return (
    <label>
      {label}
      <textarea
        rows={3}
        value={value.join("\n")}
        onChange={(e) => onChange(e.target.value.split("\n"))}
      />
    </label>
  );
}
function TableFields({
  spec,
  values,
  set,
  defaults = {},
  hint,
}: {
  spec: Config;
  values: Config;
  set: (k: string, v: unknown) => void;
  defaults?: Config;
  hint?: (key: string) => React.ReactNode;
}) {
  return (
    <div className="bs-grid">
      {Object.keys(spec).map((k) => {
        const rule = spec[k],
          v = values[k],
          fallback = defaults[k] ?? rule.default,
          label = titles[k] ?? k;
        return (
          <div key={k} title={rule.description ?? k}>
            {rule.enum ? (
              select(label, v ?? fallback, rule.enum, (x) => set(k, x))
            ) : rule.type === "array" ? (
              <Lines
                label={label}
                value={v ?? []}
                onChange={(x) => set(k, x)}
              />
            ) : (
              <label>
                {label}
                {k.endsWith("_bytes") ? "（字节）" : ""}
                <Field
                  type={rule.type === "integer" ? "number" : "text"}
                  min={rule.minimum}
                  max={rule.maximum}
                  placeholder={String(fallback ?? k)}
                  value={v ?? ""}
                  onChange={(e) =>
                    set(
                      k,
                      e.target.value === ""
                        ? undefined
                        : rule.type === "integer"
                          ? Number(e.target.value)
                          : e.target.value,
                    )
                  }
                />
              </label>
            )}
            {hint?.(k)}
            {rule.description && <small>{rule.description}</small>}
          </div>
        );
      })}
    </div>
  );
}
function bytes(n: number) {
  const i = n >= 1048576 ? 2 : n >= 1024 ? 1 : 0;
  return (
    (n / 1024 ** i).toLocaleString("zh-CN", { maximumFractionDigits: 2 }) +
    " " +
    ["B", "KiB", "MiB"][i]
  );
}
function Usage({ value }: { value?: ProcessUsage }) {
  if (value?.cpuPercent === undefined && value?.rssBytes === undefined)
    return <small>后端未提供实例 CPU 和内存采样</small>;
  return (
    <small>
      CPU {value.cpuPercent === undefined ? "待采样" : value.cpuPercent + "%"}
      　常驻内存{" "}
      {value.rssBytes === undefined ? "无数据" : bytes(value.rssBytes)}
    </small>
  );
}
function Volumes({ row }: { row: Instance }) {
  return (
    <div className="bs-volumes">
      {row.volumes.map((v) => (
        <div key={v.path}>
          <strong>{v.path}</strong>
          <span>{v.type}</span>
          <span>{v.access}</span>
          <span>{hints[v.mode] ?? v.mode}</span>
        </div>
      ))}
    </div>
  );
}
function Effective({ text }: { text: string }) {
  return (
    <div className="bs-effective">
      <pre>{text}</pre>
      <Action onClick={() => saveFile(text, "sandbox.effective.toml")}>
        下载生效 TOML
      </Action>
      <small>保留凭据引用。宿主私有连接参数与动态卷由部署方另行提供。</small>
    </div>
  );
}
function saveFile(text: string, name = "sandbox.toml") {
  const url = URL.createObjectURL(
      new Blob([text], { type: "application/toml" }),
    ),
    a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
const pages = [
  "基础配置",
  "文件挂载",
  "权限策略",
  "资源限制",
  "TOML",
  "运行实例",
];
export function SandboxConfigurator({
  host,
  controls,
  directoryPicker,
  sessionTitles,
}: {
  host?: ConsoleHost;
  directoryPicker?: DirectoryPicker;
  controls?: Controls;
  sessionTitles?: Record<string, string>;
}) {
  const [connection, setConnection] = useState<{
    kind: string;
    settings: Config;
    apiKey?: string;
    revision: string;
  }>();
  const [adding, setAdding] = useState<PendingGrant>();
  const [addingSession, setAddingSession] = useState<string>();
  const [editingSession, setEditingSession] = useState<{
    from: string;
    name: string;
    writable: boolean;
  }>();
  const [filter, setFilter] = useState("");
  const [status, setStatus] = useState("all");
  const [confirm, setConfirm] = useState<{
    message: string;
    run: () => void;
  }>();
  function ask(message: string, run: () => void) {
    if (controls) setConfirm({ message, run });
    else if (window.confirm(message)) run();
  }
  const Tabs = controls?.tabs;
  const [page, setPage] = useState(0),
    [text, setText] = useState(serialize(initial)),
    [message, setMessage] = useState(""),
    [pending, setPending] = useState(false);
  const [snap, setSnap] = useState<Snapshot>(),
    file = useRef<HTMLInputElement>(null);
  const [platform, setPlatform] = useState("macos");
  const [preview, setPreview] = useState<{
    id?: string;
    text: string;
    draft: string;
    scope: string;
  }>();
  const admin = snap?.management;
  const connections = admin?.connections;
  const globalControls = snap?.scope === "global" ? admin : undefined;
  const filename = globalControls ? "global.toml" : "sandbox.toml";
  const choices = [
    ...new Set([
      ...(admin?.backends ?? []),
      ...Object.keys(connections?.entries ?? {}),
    ]),
  ];
  let data: Config = initial,
    errors: string[] = [],
    invalid = false;
  try {
    data = decode(text);
  } catch (error) {
    errors = [
      error instanceof Error && error.name === "Error"
        ? error.message
        : "配置解析失败，请检查 TOML 格式与保留名称。",
    ];
    invalid = true;
  }
  let exported = text;
  const { manager, routing, ...local } = data;
  const parent = snap?.parent;
  let sandbox = local;
  if (!invalid) {
    try {
      sandbox = parent ? resolveScope(parent, local) : local;
      errors = issues(sandbox, choices, !!admin, !!admin);
      exported = dshDraft(text, globalControls, data).text;
    } catch (err) {
      invalid = true;
      errors.push(err instanceof Error ? err.message : "宿主设置无效");
    }
  }
  const cfg: Config = parent ? sandbox : data,
    kind = cfg.backend?.type ?? "local",
    active = kind === "local" ? platform : kind;
  const managedConnection =
    !!connections && Object.hasOwn(connections.entries, kind);
  const fixedConnection =
    !!admin && Object.hasOwn(connectionFields, kind) && !managedConnection;
  const savedConnection = managedConnection
    ? connections.entries[kind]
    : undefined;
  const editing = connection?.kind === kind ? connection : undefined;
  const connectionValues =
    editing?.settings ??
    savedConnection ??
    (kind === "cube" ? { volume_mode: "sync" } : {});
  const keyRequired =
    !savedConnection ||
    (kind === "cube" &&
      (savedConnection.endpoint !== connectionValues.endpoint ||
        savedConnection.sandbox_url !== connectionValues.sandbox_url));
  const missing = (
    managedConnection ? (fields.backend.properties[kind]?.required ?? []) : []
  )
    .filter((k: string) =>
      k === "api_key_file"
        ? keyRequired && !editing?.apiKey?.trim()
        : !connectionValues[k]?.trim(),
    )
    .map((k: string) => (k === "api_key_file" ? "API Key" : titles[k]));
  const cloud = kind === "cube" || kind === "e2b";
  const profile = cfg.default_permissions ?? "default";
  function stageConnection(settings: Config, apiKey?: string) {
    if (!connections) return;
    setConnection({
      kind,
      settings,
      apiKey,
      revision: editing?.revision ?? connections.revision,
    });
    setMessage("");
  }
  function chooseBackend(v: string) {
    const choose = () => {
      setConnection(undefined);
      edit((c) => {
        c.backend = { type: v };
      });
    };
    if (connection && v !== kind)
      ask("切换后端会丢弃未保存的连接更改，继续吗？", choose);
    else if (v !== kind) choose();
  }
  function preset(backend: string) {
    const apply = () => {
      setConnection(undefined);
      edit((c) => {
        c.backend =
          backend === "local"
            ? structuredClone(initial.backend)
            : { type: backend };
        if (globalControls?.routing)
          (c.routing ??= {}).default_host = "sandbox";
      });
      setMessage(
        connections?.entries[backend] === null
          ? "已加入草稿。请在下方填写并保存连接，再保存配置。"
          : "预设已加入草稿。切换后端类型会清空挂载，请检查数据卷和权限。",
      );
    };
    if (connection) ask("使用预设会丢弃未保存的连接更改，继续吗？", apply);
    else apply();
  }
  const affected = (snap?.instances ?? []).filter((i) => i.backend === kind);
  const changed = text !== snap?.scopeText;
  function edit(fn: (next: Config) => void) {
    const next = structuredClone(cfg);
    fn(next);
    const switchTarget =
      (cfg.backend?.type ?? "local") !== (next.backend?.type ?? "local") &&
      Object.values(cfg.mounts ?? {}).some(
        (m) => (m as Config)?.type !== "session",
      );
    if (switchTarget) {
      const kept = Object.fromEntries(
        Object.entries(cfg.mounts ?? {}).filter(
          ([, m]) => (m as Config)?.type === "session",
        ),
      );
      if (!parent) {
        if (Object.keys(kept).length) next.mounts = kept;
        else delete next.mounts;
      }
      if (admin && cfg.cwd && cfg.cwd !== "/" && !kept[cfg.cwd.slice(1)])
        next.cwd = "/";
    }
    setText(serialize(parent ? editScope(local, cfg, next) : next));
    setMessage(
      switchTarget
        ? "后端已更换，草稿中的挂载已清空。请重新确认需要传给该后端的数据卷。"
        : "",
    );
  }
  function confirmation(op: Request["op"]) {
    switch (op) {
      case "save-backend":
        return (
          "保存 " +
          titles[kind] +
          " 连接？各配置范围共用此连接。" +
          (affected.length
            ? "将保存并释放 " +
              affected.length +
              " 个空闲实例。工作区会在下一次调用时恢复，临时文件和 PTC 变量将清除。"
            : "") +
          "仅使用可信的镜像、模板和服务地址。远程工作区可能包含敏感文件。"
        );
      case "remove-backend":
        return (
          "删除 " +
          titles[kind] +
          " 连接和对应的本机凭据？引用此连接的配置需要重新选择后端。"
        );
      case "test-backend":
        return (
          "在 " +
          titles[kind] +
          " 上启动临时执行环境并运行固定检查命令？不会发送已挂载的目录，远程服务可能收费。"
        );
      case "save":
        if (["cube", "e2b", "microvm", "agentenv"].includes(kind))
          return (
            "将当前配置范围切换到 " +
            titles[kind] +
            "？使用此配置的沙盒将在远程执行，工作区和授权挂载的可见内容会传到远端。"
          );
        break;
      case "load":
        if (snap && (changed || connection)) return "丢弃尚未保存的更改？";
        break;
      case "release":
        return "保存工作区并释放这个实例？";
      case "reset":
        return "删除当前配置并恢复继承？";
      case "release-idle":
        return "保存并释放列表中所有空闲实例？正在使用的实例将跳过。";
      case "probe":
      case "tools":
        return "这会使用草稿中的挂载创建临时沙盒并执行固定检查命令，文件可能传到远端，远程后端可能产生费用。继续吗？";
    }
  }
  function request(
    op: Request["op"],
    scope = snap?.scope ?? "global",
    id?: string,
    confirmed = false,
  ) {
    if (!host) return;
    const warning = confirmation(op);
    if (!confirmed && warning)
      return ask(warning, () => request(op, scope, id, true));
    setPending(true);
    setMessage("");
    setPreview(undefined);
    host({
      op,
      scope,
      id,
      ...(!id && ["save", "probe", "check", "tools", "preview"].includes(op)
        ? { text }
        : {}),
      ...(op === "release-idle"
        ? { text: JSON.stringify(idle.map((r) => r.id)) }
        : {}),
      ...(op === "save-backend" && editing
        ? {
            text: JSON.stringify({
              settings: editing.settings,
              apiKey: editing.apiKey?.trim() || undefined,
              ...(affected.length
                ? { release: affected.map((w) => w.id) }
                : {}),
            }),
          }
        : {}),
      revision:
        op === "save-backend"
          ? editing?.revision
          : op === "remove-backend"
            ? connections?.revision
            : snap?.revision,
    })
      .then((s) => {
        if (["save-backend", "remove-backend", "load", "reset"].includes(op))
          setConnection(undefined);
        if (["save", "load", "reset"].includes(op)) {
          setAdding(undefined);
          setAddingSession(undefined);
          setEditingSession(undefined);
          setText(s.scopeText);
          setPreview(undefined);
          setSnap(s);
          if (!snap && s.management) setPlatform(s.management.platform);
          if (!controls) setPage(0);
        } else
          setSnap((prev) =>
            prev
              ? {
                  ...prev,
                  management: s.management,
                  templates: op.endsWith("-backend")
                    ? undefined
                    : (s.templates ?? prev.templates),
                  reconciliation: op.endsWith("-backend")
                    ? undefined
                    : (s.reconciliation ?? prev.reconciliation),
                  instances: s.instances,
                  hostUsage: s.hostUsage,
                  scopes: s.scopes,
                }
              : prev,
          );
        if (op === "preview" && s.effectiveText)
          setPreview({ id, text: s.effectiveText, draft: text, scope });
        setMessage(s.notice ?? "");
      })
      .catch((e) => setMessage(e instanceof Error ? e.message : "操作失败"))
      .finally(() => setPending(false));
  }
  useEffect(() => {
    if (host) request("load");
  }, [host]);
  useEffect(() => {
    if ((page !== 5 && page !== 6) || !host || !snap) return;
    let live = true;
    let fetching = false;
    const refresh = () => {
      if (pending || fetching) return;
      fetching = true;
      host({ op: "load", scope: snap.scope })
        .then((s) => {
          if (live)
            setSnap((prev) =>
              prev
                ? {
                    ...prev,
                    management: s.management,
                    restrictions: s.restrictions,
                    instances: s.instances,
                    hostUsage: s.hostUsage,
                    scopes: s.scopes,
                  }
                : prev,
            );
        })
        .catch(() => {
          if (live) setMessage("刷新失败，请检查宿主连接");
        })
        .finally(() => {
          fetching = false;
        });
    };
    refresh();
    const timer = setInterval(refresh, 5000);
    return () => {
      live = false;
      clearInterval(timer);
    };
  }, [page, host, pending, snap?.scope]);
  const tab = (n: number) => {
    if (n < 4 && (invalid || !validateShape(sandbox)))
      return setMessage("请先在 TOML 中修正字段类型。");
    setAdding(undefined);
    setAddingSession(undefined);
    setEditingSession(undefined);
    setPage(n);
    setMessage("");
  };
  if (admin && !invalid) {
    if (editing || (managedConnection && !savedConnection))
      errors.push("请先保存 " + titles[kind] + " 连接");
    else if (!admin.backends.includes(kind))
      errors.push("后端未授权或不支持当前 DSH 模式");
  }
  const direct = ["docker", "linux", "macos"].includes(active);
  let savedMounts: Config = {};
  if (admin && snap) {
    try {
      savedMounts = decode(snap.text).mounts ?? {};
    } catch {
      /* An invalid file can still be replaced in the TOML editor. */
    }
    if (!errors.length) {
      for (const [name, item] of Object.entries(cfg.mounts ?? {}) as [
        string,
        Config,
      ][]) {
        if (item.type === "session") continue;
        const grant = admin.mounts.find((g) => g.name === name);
        if (!grant)
          errors.push(
            "/" +
              name +
              (admin.volumeRevision
                ? " 未授权，请在文件挂载中补充授权"
                : " 未授权，请联系管理员"),
          );
        else if (
          directorySource(grant.source)
            ? item.type !== "directory" || grant.path !== item.path
            : item.type !== grant.source
        )
          errors.push("/" + name + " 与已授权的来源不一致，请移除后重新加入");
        else if (item.writable && !grant.writable)
          errors.push("/" + name + " 未授权写入");
        else if (item.mode === "bind" && (!direct || !grant.bind))
          errors.push("/" + name + " 不支持直挂，请改用同步副本");
      }
    }
  }
  const valid = !errors.length;
  const scopeName = (key?: string) =>
    key === "global"
      ? "全局默认"
      : key?.startsWith("workspace:")
        ? "工作区"
        : key?.startsWith("session:")
          ? "当前会话"
          : "SDK 默认";
  function fieldSource(key: string, field?: string) {
    if (!snap) return null;
    const path = field ? key + "." + field : key;
    const own = field
      ? Object.hasOwn(local[key] ?? {}, field)
      : Object.hasOwn(local, key);
    const from = own ? snap.scope : snap.origins[path];
    const label = scopeName(from);
    const ceiling =
      key === "limits" && field ? snap.ceilings?.[field] : undefined;
    if (!parent && ceiling === undefined) return null;
    const reset = () => {
      const draft = structuredClone(data);
      if (field) {
        delete draft[key][field];
        if (!Object.keys(draft[key]).length) delete draft[key];
      } else {
        delete draft[key];
        if (key === "permissions") delete draft.default_permissions;
        if (key === "backend" || key === "mounts") {
          delete draft.backend;
          delete draft.mounts;
          delete draft.cwd;
        }
      }
      setText(serialize(draft));
      setMessage("");
    };
    return (
      <div className="bs-actions bs-origin">
        <small>
          {label}
          {ceiling !== undefined && " · 管理员上限 " + ceiling}
        </small>
        {parent && own && (
          <Action aria-label={"恢复继承 " + path} onClick={reset}>
            {key === "backend" || key === "mounts"
              ? "恢复后端与挂载"
              : "恢复继承"}
          </Action>
        )}
      </div>
    );
  }
  const table = (k: string) => (
    <TableFields
      spec={fields[k].properties}
      values={local[k] ?? {}}
      defaults={parent?.[k]}
      hint={(field) => fieldSource(k, field)}
      set={(key, v) => {
        const draft = structuredClone(data);
        put((draft[k] ??= {}), key, v);
        if (!Object.keys(draft[k]).length) delete draft[k];
        setText(serialize(draft));
        setMessage("");
      }}
    />
  );
  const importFile = async (f: File) => {
    if (f.size > maxSize) return setMessage("配置超过 128 KiB");
    try {
      const raw = await f.text();
      const { text: draft } = dshDraft(raw, globalControls);
      setAdding(undefined);
      setEditingSession(undefined);
      setConnection(undefined);
      setText(draft);
      setPage(4);
      setMessage("已载入草稿，切换到表单后修改会重新排版并移除注释。");
    } catch (error) {
      setMessage(
        "导入失败，原有草稿已保留。" +
          (error instanceof Error && error.name === "Error"
            ? error.message
            : "请检查文件格式。"),
      );
    }
  };

  function detach(name: string) {
    edit((c) => {
      delete c.mounts[name];
      if (c.cwd === "/" + name) c.cwd = "/";
      if (!Object.keys(c.mounts).length) delete c.mounts;
    });
  }
  function attach(grant: MountGrant, current?: Config, replaceName?: string) {
    edit((c) => {
      const prev =
        current ??
        (replaceName ? c.mounts?.[replaceName] : c.mounts?.[grant.name]);
      const keepWritable = Boolean(prev?.writable && grant.writable);
      const nextSpec = !directorySource(grant.source)
        ? { type: grant.source, writable: keepWritable }
        : {
            type: "directory",
            path: grant.path,
            writable: keepWritable,
            mode:
              prev?.mode === "bind" && grant.bind && direct ? "bind" : "sync",
          };
      if (replaceName && replaceName !== grant.name && c.mounts) {
        c.mounts = Object.fromEntries(
          Object.entries(c.mounts).map(([k, v]) =>
            k === replaceName ? [grant.name, nextSpec] : [k, v],
          ),
        );
        if (c.cwd === "/" + replaceName) c.cwd = "/" + grant.name;
      } else {
        (c.mounts ??= {})[grant.name] = nextSpec;
      }
    });
  }
  function editGrant(grant: MountGrant) {
    const canEdit = Boolean(
      (grant.source && admin?.volumeRevision) || grant.editable,
    );
    if (!host || !snap || !canEdit) return;
    setPending(true);
    setMessage("");
    setEditingSession(undefined);
    setAddingSession(undefined);
    host({
      op: "inspect-grant",
      scope: snap.scope,
      id: grant.name,
    })
      .then((s) => {
        if (s.grantDetail) {
          setAdding({
            source: s.grantDetail.source,
            name: s.grantDetail.name,
            path: s.grantDetail.path,
            editing: s.grantDetail,
          });
        }
        setSnap((prev) =>
          prev
            ? {
                ...prev,
                management: s.management,
                restrictions: s.restrictions,
                instances: s.instances,
              }
            : prev,
        );
      })
      .catch((e) =>
        setMessage(e instanceof Error ? e.message : "读取数据卷配置失败"),
      )
      .finally(() => setPending(false));
  }
  function changeGrant(
    op: "grant" | "update-grant" | "revoke",
    grant: DraftGrant,
    add = false,
  ) {
    const revision =
      op === "update-grant" && adding?.editing?.revision
        ? adding.editing.revision
        : admin?.volumeRevision;
    if (!host || !snap || !revision) return;
    const { name, source, path, writable, bind } = grant;
    const origName =
      op === "update-grant" && adding?.editing ? adding.editing.name : name;
    const renamed = op === "update-grant" && name !== origName;
    if (
      (op === "grant" || renamed) &&
      ((admin?.mounts.some((m) => m.name === name) ?? false) ||
        (Object.hasOwn(cfg.mounts ?? {}, name) && name !== adding?.name))
    )
      return setMessage("卷名已占用，请选择其他名称");
    const target =
      (path ? path + " → " : sourceTitle(source) + " ") +
      (renamed ? "/" + origName + " → /" + name : "/" + name);
    ask(
      op === "revoke"
        ? "撤销 " +
            target +
            " 的授权？卷定义中的初始文本、模板和凭据会删除，源文件和持久数据保留。其他范围也需移除此挂载。"
        : op === "update-grant"
          ? "更新 " +
              target +
              " 的配置与授权上限为" +
              (writable ? "读写" : "只读") +
              (bind ? "，支持直接挂载" : "") +
              "？已运行的实例需释放后生效。"
          : "允许此宿主的沙盒配置使用 " +
              target +
              "？授权上限为" +
              (writable ? "读写" : "只读") +
              (bind ? "，支持直接挂载" : "") +
              "。" +
              (add ? "将以只读方式加入当前草稿，保存后生效。" : "不会自动挂载。"),
      () => {
        setPending(true);
        setMessage("");
        setPreview(undefined);
        host({
          op,
          scope: snap.scope,
          id: origName,
          revision,
          ...(op === "grant" || op === "update-grant"
            ? {
                text: JSON.stringify({
                  source,
                  ...grant.options,
                  ...(renamed ? { nextName: name } : {}),
                  writable,
                  bind,
                }),
              }
            : {}),
        })
          .then((s) => {
            setSnap((prev) =>
              prev
                ? {
                    ...prev,
                    management: s.management,
                    restrictions: s.restrictions,
                    instances: s.instances,
                  }
                : prev,
            );
            const updated = s.management?.mounts.find((g) => g.name === name);
            const wasMounted = cfg.mounts?.[origName];
            if (op === "grant" && add && updated) attach(updated);
            else if (op === "update-grant" && wasMounted && updated)
              attach(updated, wasMounted, origName);
            setAdding(undefined);
            setMessage(
              (s.notice ?? "") +
                (op === "grant" && add
                  ? " · 已加入草稿，请保存配置"
                  : op === "update-grant" && wasMounted
                    ? " · 已同步到草稿，请保存配置"
                    : ""),
            );
          })
          .catch((e) => setMessage(e instanceof Error ? e.message : "操作失败"))
          .finally(() => setPending(false));
      },
    );
  }

  const formatScope = (key: string) => {
    if (key === "global") return "全局默认";
    const id = key.slice(key.indexOf(":") + 1);
    if (key.startsWith("workspace:"))
      return (
        "工作区 · " + (id.replaceAll(String.fromCharCode(92), "/").split("/").at(-1) || id) + "  " + id
      );
    const title = sessionTitles?.[id]?.trim();
    return title && title !== id
      ? "会话 · " + title + " · " + id
      : "会话 · " + id;
  };
  const instances = (snap?.instances ?? []).filter(
    (r) =>
      [
        r.scope,
        r.scope.startsWith("session:")
          ? sessionTitles?.[r.scope.slice(8)]
          : undefined,
        r.backend,
        r.preset,
        r.instanceId,
        r.id,
      ]
        .join(" ")
        .toLowerCase()
        .includes(filter.toLowerCase()) &&
      (status === "all" || (status === "busy") === !!r.busy),
  );
  const idle = instances.filter((r) => !r.busy);
  const ready = !host || !!snap;
  return (
    <Skin.Provider value={controls}>
      <div className={controls ? "bs-native" : "bs-console"}>
        {!controls && <style>{styles}</style>}
        {confirm && controls && (
          <controls.confirm
            message={confirm.message}
            close={() => setConfirm(undefined)}
            run={() => {
              setConfirm(undefined);
              confirm.run();
            }}
          />
        )}
        <header>
          <div>
            {!controls && (
              <span className="bs-overline">
                BESTSANDBOX　/　{host ? "HOST" : "CONFIGURATOR"}
              </span>
            )}
            <h1>沙盒配置</h1>
            <p>
              {host
                ? "宿主设置保存后生效。后端、挂载和权限用于新实例。"
                : "本地编辑，生成 Python 和 TypeScript 通用的 sandbox.toml。文件不会上传。"}
            </p>
          </div>
          <div className="bs-actions">
            <input
              hidden
              style={{ display: "none" }}
              type="file"
              accept=".toml"
              ref={file}
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) void importFile(f);
                e.target.value = "";
              }}
            />
            <Action disabled={pending} onClick={() => file.current?.click()}>
              导入
            </Action>
            <Action
              data-action="download"
              className={host ? "" : "bs-primary"}
              disabled={!valid}
              onClick={() => saveFile(exported, filename)}
            >
              下载 TOML
            </Action>
            {host && (
              <Action
                className="bs-primary"
                disabled={!valid || !snap || pending || !changed}
                onClick={() => request("save")}
              >
                保存配置
              </Action>
            )}
          </div>
        </header>
        {message && (
          <div role="status" className="bs-notice">
            {message}
          </div>
        )}
        {!ready ? (
          <Action
            data-action="reload"
            onClick={() => request("load")}
            disabled={pending}
          >
            {pending ? "正在连接宿主…" : "重新连接"}
          </Action>
        ) : (
          <>
            {host && snap && (
              <div className="bs-scope">
                {select(
                  "配置范围",
                  snap.scope,
                  snap.scopes,
                  (v) => request("load", v),
                  Object.fromEntries(
                    snap.scopes.map((key) => [key, formatScope(key)]),
                  ),
                  "搜索会话标题、ID 或工作区",
                )}
                <small>
                  {parent ? "未设置的字段继承上级" : "全局默认"}
                  {changed ? " · 未保存" : ""}
                </small>
                <Action disabled={pending} onClick={() => request("load")}>
                  重新加载
                </Action>
                {snap.scope !== "global" && (
                  <Action disabled={pending} onClick={() => request("reset")}>
                    恢复继承
                  </Action>
                )}
              </div>
            )}
            {Tabs ? (
              <Tabs
                pages={[...pages, "宿主管理"]}
                current={page}
                change={tab}
                disabled={pending}
              />
            ) : (
              <nav aria-label="配置部分">
                {pages.slice(0, host ? 6 : 5).map((name, i) => (
                  <Action
                    key={name}
                    aria-pressed={page === i}
                    disabled={pending}
                    onClick={() => tab(i)}
                  >
                    {name}
                  </Action>
                ))}
              </nav>
            )}
            <div
              className="bs-columns"
              data-page={page}
              {...(controls
                ? {
                    role: "tabpanel",
                    id: "sandbox-page-" + page + "-panel",
                    "aria-labelledby": "sandbox-page-" + page,
                  }
                : {})}
            >
              <fieldset disabled={pending}>
                {page === 0 && (
                  <>
                    {admin && (
                      <section>
                        <h2>快速配置</h2>
                        <div className="bs-actions">
                          {Object.entries({
                            local: "本地开发",
                            docker: "Docker 开发",
                            cube: "远程 Cube",
                            e2b: "远程 E2B",
                            microvm: "SSH 开发",
                          }).map(
                            ([id, label]) =>
                              choices.includes(id) && (
                                <Action key={id} onClick={() => preset(id)}>
                                  {label}
                                </Action>
                              ),
                          )}
                        </div>
                        <small>
                          {globalControls?.routing
                            ? "预设将默认执行环境设为沙盒，"
                            : "预设只更换沙盒后端，"}
                          更换后端类型会清空草稿挂载。保存前请重新选择数据卷。
                        </small>
                      </section>
                    )}
                    {globalControls?.routing && (
                      <section>
                        <h2>会话执行环境</h2>
                        <div className="bs-grid">
                          {select(
                            "默认执行环境",
                            routing?.default_host ??
                              globalControls.routing.defaultHost,
                            globalControls.localHost
                              ? ["local", "sandbox"]
                              : ["sandbox"],
                            (value) =>
                              edit((c) => {
                                (c.routing ??= {}).default_host = value;
                              }),
                            { local: "DSH 本机", sandbox: "默认沙盒" },
                          )}
                          <Check
                            label="显示执行环境切换按钮"
                            checked={
                              routing?.show_switcher ??
                              globalControls.routing.showSwitcher
                            }
                            disabled={pending}
                            onChange={(value) =>
                              edit((c) => {
                                (c.routing ??= {}).show_switcher = value;
                              })
                            }
                          />
                        </div>
                        <small>
                          保存后，新建或尚未使用的独立会话跟随默认值。切换按钮显示在输入框旁。
                        </small>
                        {globalControls.localHost && (
                          <p>
                            DSH 本机直接使用项目目录和 DSH
                            审批。沙盒使用独立工作区和下方配置的后端。
                          </p>
                        )}
                      </section>
                    )}
                    {globalControls && (
                      <section>
                        <h2>实例管理</h2>
                        <div className="bs-grid">
                          {(["max_instances", "idle_seconds"] as const).map(
                            (k) => {
                              const cap = globalControls.managerLimits[k];
                              return (
                                <label key={k}>
                                  {k === "max_instances"
                                    ? "实例总上限"
                                    : "空闲回收时间（秒）"}
                                  <Field
                                    type="number"
                                    min={1}
                                    max={cap}
                                    value={manager?.[k] ?? ""}
                                    placeholder={String(
                                      k === "max_instances"
                                        ? globalControls.capacity
                                        : globalControls.idleSeconds,
                                    )}
                                    onChange={(e) =>
                                      edit((c) =>
                                        put(
                                          (c.manager ??= {}),
                                          k,
                                          e.target.value === ""
                                            ? undefined
                                            : Number(e.target.value),
                                        ),
                                      )
                                    }
                                  />
                                  {cap !== undefined && (
                                    <small>管理员上限 {cap}</small>
                                  )}
                                </label>
                              );
                            },
                          )}
                        </div>
                        <small>
                          所有后端共享名额。满额时优先保存并释放最久未用的空闲实例，使用中的实例会保留。
                        </small>
                      </section>
                    )}
                    <section>
                      <h2>执行后端</h2>
                      {fieldSource("backend")}
                      {admin && (
                        <p>
                          {kind === "local"
                            ? "当前平台为 " + titles[admin.platform] + "。"
                            : ""}
                          以下配置仅在使用沙盒时生效。
                          {!admin.localHost && "当前宿主未允许 DSH 本机执行。"}
                        </p>
                      )}
                      <div className="bs-grid">
                        {select(
                          "运行环境",
                          kind,
                          admin ? choices : fields.backend.properties.type.enum,
                          chooseBackend,
                          titles,
                        )}
                        {kind === "local" &&
                          !admin &&
                          select(
                            "编辑平台默认值",
                            platform,
                            ["macos", "linux", "wsl"],
                            setPlatform,
                            titles,
                          )}
                      </div>
                      {kind === "local" && !admin && (
                        <p>实际平台由宿主决定。Windows 默认通过 WSL2 执行。</p>
                      )}
                      {managedConnection ? (
                        <>
                          <div className="bs-connection-head">
                            <strong>{titles[kind]} 连接</strong>
                            <span>
                              {editing
                                ? "有未保存的更改"
                                : savedConnection
                                  ? "已配置"
                                  : "待配置"}
                            </span>
                          </div>
                          <small>{connectionHelp[kind]}</small>
                          <TableFields
                            key={kind}
                            spec={Object.fromEntries(
                              connectionFields[kind].map((k) => [
                                k,
                                backendFields(kind)[k],
                              ]),
                            )}
                            values={connectionValues}
                            defaults={{
                              volume_mode: kind === "cube" ? "fuse" : "sync",
                              lifecycle: "execution",
                              max_instances: 4,
                              failure_retention_seconds: 0,
                            }}
                            set={(k, v) => {
                              const settings = { ...connectionValues };
                              put(settings, k, v);
                              stageConnection(settings, editing?.apiKey);
                            }}
                          />
                          {cloud && (
                            <>
                              <label>
                                API Key
                                <Field
                                  type="password"
                                  disabled={!globalThis.isSecureContext}
                                  autoComplete="new-password"
                                  spellCheck={false}
                                  value={editing?.apiKey ?? ""}
                                  placeholder={
                                    !keyRequired
                                      ? "已保存，留空沿用原密钥"
                                      : "输入服务商 API Key"
                                  }
                                  onChange={(e) =>
                                    stageConnection(
                                      connectionValues,
                                      e.target.value,
                                    )
                                  }
                                />
                              </label>
                              <small>
                                密钥保存在宿主私有目录，页面不回显，导出不包含密钥。
                                {kind === "cube"
                                  ? "更换任一地址后需重新输入密钥。"
                                  : ""}
                              </small>
                            </>
                          )}
                          {kind === "cube" && host && connections && (
                            <>
                              <CubePicker
                                host={host}
                                endpoint={connectionValues.endpoint}
                                apiKey={editing?.apiKey?.trim()}
                                revision={
                                  editing?.revision ?? connections.revision
                                }
                                saved={
                                  !!savedConnection &&
                                  savedConnection.endpoint ===
                                    connectionValues.endpoint
                                }
                                selected={connectionValues.template}
                                choose={(template) =>
                                  stageConnection(
                                    { ...connectionValues, template },
                                    editing?.apiKey,
                                  )
                                }
                              />
                              <small>
                                网络隔离 ·
                                私有来宾入口，脚本禁止直接联网。需要外部数据时请挂载已授权的数据卷。
                              </small>
                            </>
                          )}
                          {editing && affected.length > 0 && (
                            <small>
                              当前有 {affected.length}{" "}
                              个实例使用此连接。保存前请结束任务、共享会话和终端。确认后将保存工作区并释放这些实例。
                            </small>
                          )}
                          <div className="bs-actions">
                            {cloud && !globalThis.isSecureContext && (
                              <small>
                                请通过 HTTPS 或本机回环地址打开 DSH
                                后再输入密钥。
                              </small>
                            )}
                            {editing && missing.length > 0 && (
                              <small>请填写{missing.join("、")}</small>
                            )}
                            <Action
                              className="bs-primary"
                              disabled={!editing || !!missing.length}
                              onClick={() =>
                                request("save-backend", snap?.scope, kind)
                              }
                            >
                              保存连接
                            </Action>
                            {editing && (
                              <Action
                                onClick={() => {
                                  setConnection(undefined);
                                  setMessage("");
                                }}
                              >
                                放弃更改
                              </Action>
                            )}
                            {!editing && savedConnection && (
                              <>
                                <Action
                                  onClick={() =>
                                    request("test-backend", snap?.scope, kind)
                                  }
                                >
                                  测试连接
                                </Action>
                                <Action
                                  onClick={() =>
                                    request("remove-backend", snap?.scope, kind)
                                  }
                                >
                                  删除连接
                                </Action>
                              </>
                            )}
                          </div>
                          <small>
                            连接由当前所有者的各配置范围共用。保存连接后，在顶部「保存配置」应用到所选范围。
                          </small>
                        </>
                      ) : fixedConnection ? (
                        <>
                          <p>
                            连接由管理员配置。直接保存配置即可选用，无需重复填写连接参数。
                          </p>
                          <div className="bs-actions">
                            <Action
                              onClick={() =>
                                request("test-backend", snap?.scope, kind)
                              }
                            >
                              测试连接
                            </Action>
                          </div>
                        </>
                      ) : (
                        <>
                          <TableFields
                            key={active}
                            spec={
                              admin
                                ? Object.fromEntries(
                                    Object.entries(
                                      backendFields(active),
                                    ).filter(([k]) =>
                                      ["volume_mode", "lifecycle"].includes(k),
                                    ),
                                  )
                                : backendFields(active)
                            }
                            values={cfg.backend?.[active] ?? {}}
                            defaults={{
                              volume_mode:
                                (
                                  {
                                    macos: "webdav",
                                    projfs: "projfs",
                                    e2b: "sync",
                                    microvm: "sync",
                                  } as Record<string, string>
                                )[active] ?? "fuse",
                              lifecycle: "execution",
                              failure_retention_seconds: 0,
                              idle_seconds: 0,
                              max_instances: 4,
                            }}
                            set={(k, v) =>
                              edit((c) =>
                                put(((c.backend ??= {})[active] ??= {}), k, v),
                              )
                            }
                          />
                          <small>
                            {(
                              {
                                macos:
                                  "WebDAV 按需读取只读卷，可写卷同步回写，本地目录可显式直挂。macFUSE 不接受可写实时卷。",
                                linux:
                                  "实时挂载需要 /dev/fuse、libfuse 2 或 libfuse 3 和卸载工具。",
                                winfsp:
                                  "实时挂载每卷需要一个盘符和目录符号链接权限。",
                                projfs:
                                  "投影只读卷需要 Client-ProjFS 和 NTFS。",
                                wsl: "发行版内需要 Bubblewrap 和对应 SDK 的解释器。",
                                docker:
                                  "请使用已有镜像。服务卷同步回写，本地目录可显式直挂。",
                                agentenv: "仅支持同步文件传输。",
                              } as Config
                            )[active] ??
                              "只填凭据文件路径。远端需要对应 SDK 解释器和隔离工具。"}
                          </small>
                        </>
                      )}
                    </section>
                    <section>
                      <h2>运行时</h2>
                      {fieldSource("runtimes")}
                      <div className="bs-checks">
                        {["bash", "python", "js", "ts"].map((v, i) => (
                          <Check
                            key={v}
                            label={
                              ["Bash", "Python", "JavaScript", "TypeScript"][i]
                            }
                            checked={(cfg.runtimes ?? ["bash", "ts"]).includes(
                              v,
                            )}
                            disabled={!!host && v === "bash"}
                            onChange={(enabled) =>
                              edit((c) => {
                                const set = new Set(
                                  c.runtimes ?? ["bash", "ts"],
                                );
                                if (enabled) set.add(v);
                                else set.delete(v);
                                c.runtimes = [...set];
                              })
                            }
                          />
                        ))}
                      </div>
                      <small>
                        {admin
                          ? "原生执行需要 Bash。勾选运行时不会安装对应解释器。"
                          : "Python 默认启用 Bash 和 Python，Node 默认启用 Bash 和 TypeScript。"}
                      </small>
                      {!parent &&
                        (cfg.runtimes ? (
                          <Action
                            onClick={() =>
                              edit((c) => {
                                delete c.runtimes;
                              })
                            }
                          >
                            跟随 SDK 默认值
                          </Action>
                        ) : (
                          <small>当前跟随 SDK 默认值。</small>
                        ))}
                    </section>
                    <section>
                      <h2>工作区</h2>
                      <div className="bs-grid">
                        {select(
                          "传输策略",
                          cfg.workspace_mode ?? "sync",
                          fields.workspace_mode.enum,
                          (v) =>
                            edit((c) => {
                              c.workspace_mode = v;
                            }),
                        )}
                        {select(
                          "提交策略",
                          cfg.workspace_commit ?? "success",
                          host
                            ? ["success", "completed"]
                            : fields.workspace_commit.enum,
                          (v) =>
                            edit((c) => {
                              c.workspace_commit = v;
                            }),
                        )}
                      </div>
                      {parent && (
                        <div className="bs-grid">
                          {fieldSource("workspace_mode")}
                          {fieldSource("workspace_commit")}
                        </div>
                      )}
                      <p>实时卷和直挂目录上的写入可能在脚本失败后保留。</p>
                      {table("lifecycle")}
                    </section>
                  </>
                )}
                {page === 1 && (
                  <section>
                    <h2>文件挂载</h2>
                    {fieldSource("mounts")}
                    {admin && (
                      <>
                        <p>
                          {admin.volumeRevision &&
                            "在「新建数据卷」中选择本地文件、内存卷、HTTP 等类型。"}
                          将已授权的数据卷加入草稿并保存，新实例即可访问。
                        </p>
                        {fieldSource("cwd")}
                        {select(
                          "默认工作目录",
                          parent && local.cwd === undefined
                            ? "inherit"
                            : (cfg.cwd ?? defaultDshCwd),
                          [
                            ...new Set([
                              ...(parent ? ["inherit"] : []),
                              "/",
                              ...Object.keys(cfg.mounts ?? {}).map(
                                (name) => "/" + name,
                              ),
                              ...(cfg.cwd ? [cfg.cwd] : []),
                            ]),
                          ],
                          (value) =>
                            edit((c) => {
                              if (value === "inherit") delete c.cwd;
                              else c.cwd = value;
                            }),
                          {
                            ...(parent
                              ? {
                                  inherit:
                                    "继承 · " + (parent.cwd ?? defaultDshCwd),
                                }
                              : {}),
                            "/": "/ · 沙盒根目录",
                          },
                        )}
                        <p>
                          工作目录决定相对路径和「工作区内修改」的范围，仍受卷权限限制。
                        </p>
                        {(() => {
                          const sessionMounts = Object.entries(
                            cfg.mounts ?? {},
                          ).filter(
                            ([, item]) => (item as Config)?.type === "session",
                          ) as [string, Config][];
                          const hasSession = sessionMounts.length > 0;
                          const sessionName = (addingSession ?? "").trim();
                          const sessionIssue =
                            addingSession === undefined
                              ? undefined
                              : volumeNameIssue(sessionName) ||
                                (Object.hasOwn(cfg.mounts ?? {}, sessionName) ||
                                admin.mounts.some((m) => m.name === sessionName)
                                  ? "卷名已占用，请选择其他名称"
                                  : undefined);
                          return (
                            <>
                              {!adding && addingSession === undefined && (
                                <div className="bs-actions">
                                  {admin.volumeRevision && (
                                    <>
                                      <Action
                                        className="bs-primary"
                                        onClick={() =>
                                          setAdding({ source: "folder" })
                                        }
                                      >
                                        添加文件夹
                                      </Action>
                                      <Action
                                        onClick={() =>
                                          setAdding({ source: "folder" })
                                        }
                                      >
                                        新建数据卷
                                      </Action>
                                    </>
                                  )}
                                  {!hasSession && (
                                    <Action
                                      onClick={() =>
                                        setAddingSession("workspace")
                                      }
                                    >
                                      添加会话私有卷
                                    </Action>
                                  )}
                                </div>
                              )}
                              {!admin.volumeRevision && (
                                <small>
                                  外部目录仅可选择管理员已授权的条目。
                                </small>
                              )}
                              {adding &&
                                !adding.editing &&
                                admin.volumeRevision && (
                                <GrantForm
                                  key={adding.name ?? adding.source}
                                  {...adding}
                                  grants={admin.mounts}
                                  picker={directoryPicker}
                                  bindAvailable={admin.backends.some((k) =>
                                    ["docker", "linux", "macos"].includes(k),
                                  )}
                                  cancel={() => setAdding(undefined)}
                                  submit={(g, add) =>
                                    changeGrant("grant", g, add)
                                  }
                                />
                              )}
                              {addingSession !== undefined && (
                                <div className="bs-mount bs-new-volume">
                                  <strong>添加会话私有卷</strong>
                                  <small>{volumeTypes.session[1]}</small>
                                  <label>
                                    沙盒挂载目录名
                                    <Field
                                      value={addingSession}
                                      placeholder="例如 workspace（挂载到 /workspace）"
                                      onChange={(e) =>
                                        setAddingSession(e.target.value)
                                      }
                                    />
                                  </label>
                                  {!sessionIssue && sessionName && (
                                    <small>
                                      沙盒内挂载路径：/{sessionName}
                                    </small>
                                  )}
                                  {sessionIssue && (
                                    <small className="bs-bad">
                                      {sessionIssue}
                                    </small>
                                  )}
                                  <div className="bs-actions">
                                    <Action
                                      className="bs-primary"
                                      disabled={!!sessionIssue}
                                      onClick={() => {
                                        edit((c) => {
                                          (c.mounts ??= {})[sessionName] = {
                                            type: "session",
                                            writable: true,
                                          };
                                        });
                                        setAddingSession(undefined);
                                      }}
                                    >
                                      加入草稿
                                    </Action>
                                    <Action
                                      onClick={() =>
                                        setAddingSession(undefined)
                                      }
                                    >
                                      取消
                                    </Action>
                                  </div>
                                </div>
                              )}
                              {admin.mounts.length === 0 &&
                                !hasSession &&
                                !adding &&
                                addingSession === undefined && (
                                  <div className="bs-mount">
                                    <strong>暂无可用数据卷</strong>
                                    <small>
                                      {admin.volumeRevision
                                        ? "可添加文件夹、新建数据卷，或添加会话私有卷。"
                                        : "可添加会话私有卷，或联系管理员配置 [mounts] 目录授权。"}
                                    </small>
                                  </div>
                                )}
                              {sessionMounts.map(([name, mounted]) => {
                                const isEditing = editingSession?.from === name;
                                const nextName = (
                                  editingSession?.name ?? ""
                                ).trim();
                                const renameIssue = !isEditing
                                  ? undefined
                                  : volumeNameIssue(nextName) ||
                                    (nextName !== name &&
                                    (Object.hasOwn(
                                      cfg.mounts ?? {},
                                      nextName,
                                    ) ||
                                      admin.mounts.some(
                                        (m) => m.name === nextName,
                                      ))
                                      ? "卷名已占用，请选择其他名称"
                                      : undefined);
                                return (
                                <div
                                  className="bs-mount bs-volume"
                                  key={"session:" + name}
                                >
                                  <div className="bs-volume-head">
                                    <strong>
                                      /{name} · {sourceTitle("session")}
                                    </strong>
                                    <div className="bs-actions">
                                      {!isEditing && (
                                        <Action
                                          onClick={() => {
                                            setAdding(undefined);
                                            setAddingSession(undefined);
                                            setEditingSession({
                                              from: name,
                                              name,
                                              writable:
                                                mounted.writable !== false,
                                            });
                                          }}
                                        >
                                          编辑配置
                                        </Action>
                                      )}
                                      <Action onClick={() => detach(name)}>
                                        移除挂载
                                      </Action>
                                    </div>
                                  </div>
                                  <small>{volumeTypes.session[1]}</small>
                                  {isEditing && editingSession ? (
                                    <div className="bs-new-volume">
                                      <label>
                                        沙盒挂载目录名
                                        <Field
                                          value={editingSession.name}
                                          onChange={(e) =>
                                            setEditingSession({
                                              ...editingSession,
                                              name: e.target.value.replace(
                                                /^[/]/,
                                                "",
                                              ),
                                            })
                                          }
                                        />
                                      </label>
                                      {renameIssue ? (
                                        <small className="bs-bad">
                                          {renameIssue}
                                        </small>
                                      ) : (
                                        <small>
                                          沙盒内挂载路径：/{nextName}
                                        </small>
                                      )}
                                      <div className="bs-checks">
                                        <Check
                                          label={
                                            "允许写入 /" + (nextName || name)
                                          }
                                          checked={editingSession.writable}
                                          onChange={(v) =>
                                            setEditingSession({
                                              ...editingSession,
                                              writable: v,
                                            })
                                          }
                                        />
                                      </div>
                                      <div className="bs-actions">
                                        <Action
                                          className="bs-primary"
                                          disabled={!!renameIssue}
                                          onClick={() => {
                                            edit((c) => {
                                              const entries = Object.entries(
                                                c.mounts ?? {},
                                              ).map(([k, v]) =>
                                                k === name
                                                  ? [
                                                      nextName,
                                                      {
                                                        type: "session",
                                                        writable:
                                                          editingSession.writable,
                                                      },
                                                    ]
                                                  : [k, v],
                                              );
                                              c.mounts =
                                                Object.fromEntries(entries);
                                              if (c.cwd === "/" + name)
                                                c.cwd = "/" + nextName;
                                            });
                                            setEditingSession(undefined);
                                          }}
                                        >
                                          应用到草稿
                                        </Action>
                                        <Action
                                          onClick={() =>
                                            setEditingSession(undefined)
                                          }
                                        >
                                          取消
                                        </Action>
                                      </div>
                                    </div>
                                  ) : (
                                    <div className="bs-checks">
                                      <span>会话隔离 · 自动检查点</span>
                                      <Check
                                        label={"允许写入 /" + name}
                                        checked={mounted.writable !== false}
                                        onChange={(v) =>
                                          edit((c) => {
                                            c.mounts[name].writable = v;
                                          })
                                        }
                                      />
                                      <span>
                                        {cfg.cwd === "/" + name
                                          ? "当前工作目录"
                                          : (cfg.cwd ?? defaultDshCwd) === "/"
                                            ? "Bash 使用 ./" + name
                                            : "Bash 使用 ../" + name}
                                      </span>
                                    </div>
                                  )}
                                </div>
                                );
                              })}
                            </>
                          );
                        })()}
                        {admin.mounts.map((grant) => {
                          const { name, path, writable, source } = grant;
                          const mounted = cfg.mounts?.[name];
                          const inUse = snap.instances.some((row) =>
                            row.mounts.includes("/" + name),
                          );
                          const saved = Object.hasOwn(savedMounts, name);
                          const dependent = admin.mounts.find((g) =>
                            g.dependsOn?.includes(name),
                          );
                          const modeLabel = directorySource(source)
                            ? "同步副本"
                            : "由后端选择访问方式";
                          return (
                            <div className="bs-mount bs-volume" key={name}>
                              <div className="bs-volume-head">
                                <strong>
                                  /{name} · {sourceTitle(source)}
                                </strong>
                                <div className="bs-actions">
                                  {((source && admin.volumeRevision) ||
                                    grant.editable) && (
                                    <Action
                                      disabled={
                                        pending ||
                                        adding?.editing?.name === name
                                      }
                                      onClick={() => editGrant(grant)}
                                    >
                                      编辑配置
                                    </Action>
                                  )}
                                  {mounted ? (
                                    <Action onClick={() => detach(name)}>
                                      移除挂载
                                    </Action>
                                  ) : (
                                    <>
                                      <Action onClick={() => attach(grant)}>
                                        加入草稿
                                      </Action>
                                      {source && (
                                        <Action
                                          disabled={
                                            saved || inUse || !!dependent
                                          }
                                          onClick={() =>
                                            changeGrant("revoke", grant)
                                          }
                                        >
                                          撤销授权
                                        </Action>
                                      )}
                                    </>
                                  )}
                                </div>
                              </div>
                              {path && <small>{path}</small>}
                              {!!grant.dependsOn?.length && (
                                <small>
                                  来源卷 ·{" "}
                                  {grant.dependsOn
                                    .map((n) => "/" + n)
                                    .join("、")}
                                </small>
                              )}
                              {dependent && (
                                <small>
                                  由 /{dependent.name} 引用，撤销前先移除引用。
                                </small>
                              )}
                              {mounted ? (
                                <>
                                  <div className="bs-checks">
                                    {(grant.bind && direct) ||
                                    mounted.mode === "bind" ? (
                                      select(
                                        "访问方式",
                                        mounted.mode ?? "sync",
                                        grant.bind && direct
                                          ? ["sync", "bind"]
                                          : ["sync"],
                                        (v) =>
                                          edit((c) => {
                                            c.mounts[name].mode = v;
                                          }),
                                      )
                                    ) : (
                                      <span>{modeLabel}</span>
                                    )}
                                    {writable || mounted.writable ? (
                                      <Check
                                        label={"允许写入 /" + name}
                                        checked={!!mounted.writable}
                                        onChange={(v) =>
                                          edit((c) => {
                                            c.mounts[name].writable = v;
                                          })
                                        }
                                      />
                                    ) : (
                                      <span>只读</span>
                                    )}
                                    <span>
                                      {cfg.cwd === "/" + name
                                        ? "当前工作目录"
                                        : (cfg.cwd ?? defaultDshCwd) === "/"
                                          ? "Bash 使用 ./" + name
                                          : "Bash 使用 ../" + name}
                                    </span>
                                  </div>
                                  {mounted.mode === "bind" && (
                                    <small>
                                      整卷直挂不能过滤路径，可写时修改会立即影响源目录。
                                    </small>
                                  )}
                                </>
                              ) : (
                                <small>
                                  {writable ? "可申请写入" : "只读"} ·{" "}
                                  {grant.bind ? "支持直挂" : modeLabel}
                                  {source &&
                                    (inUse
                                      ? " · 释放使用此卷的实例后可撤销"
                                      : saved
                                        ? " · 保存移除操作后可撤销"
                                        : "")}
                                </small>
                              )}
                              {!source && !grant.editable && (
                                <small>
                                  管理员在授权文件中预配置的目录，可在授权文件中调整来源路径或权限上限。
                                </small>
                              )}
                              {adding?.editing?.name === name &&
                                ((source && admin.volumeRevision) ||
                                  grant.editable) && (
                                  <GrantForm
                                    key={
                                      "edit:" +
                                      adding.editing.name +
                                      ":" +
                                      adding.editing.revision
                                    }
                                    {...adding}
                                    grants={admin.mounts}
                                    picker={directoryPicker}
                                    bindAvailable={admin.backends.some((k) =>
                                      ["docker", "linux", "macos"].includes(k),
                                    )}
                                    cancel={() => setAdding(undefined)}
                                    submit={(g, add) =>
                                      changeGrant("update-grant", g, add)
                                    }
                                  />
                                )}
                            </div>
                          );
                        })}
                        {!!admin.mounts.length && (
                          <div className="bs-mount">
                            <strong>
                              当前挂载 · {Object.keys(cfg.mounts ?? {}).length}
                            </strong>
                            <small>
                              同步目录占用传输预算，建议只挂载必要子目录。外部卷写入还需
                              DSH 完全权限，受管理员和路径策略限制。
                            </small>
                          </div>
                        )}
                      </>
                    )}
                    {!admin && (
                      <p>
                        SDK 不会自动挂载工作区。TOML 只声明宿主目录，HTTP、S3
                        等卷由宿主通过 SDK 授权。
                      </p>
                    )}
                    {snap?.instances
                      .filter((row) => row.scope === snap.scope)
                      .map((row) => (
                        <details key={row.id} open>
                          <summary>当前实例的文件视图</summary>
                          <Volumes row={row} />
                        </details>
                      ))}
                    {Object.entries(cfg.mounts ?? {}).map(([name, item], i) => {
                      if (admin) {
                        if (
                          (item as Config)?.type === "session" ||
                          admin.mounts.some((m) => m.name === name)
                        )
                          return null;
                        const { type, path } = item as Config;
                        const source = type === "directory" ? "folder" : type;
                        return (
                          <div className="bs-mount" key={name}>
                            <strong>/{name} · 未授权</strong>
                            <small>{path || sourceTitle(source)}</small>
                            <div className="bs-actions">
                              {admin.volumeRevision &&
                                !adding &&
                                !volumeNameIssue(name) && (
                                  <Action
                                    onClick={() =>
                                      setAdding({ name, source, path })
                                    }
                                  >
                                    补充授权
                                  </Action>
                                )}
                              <Action
                                disabled={adding?.name === name}
                                onClick={() => detach(name)}
                              >
                                移除挂载
                              </Action>
                            </div>
                          </div>
                        );
                      }
                      const m = item as Config;
                      return (
                        <div className="bs-mount" key={i}>
                          <div className="bs-grid">
                            <label>
                              挂载名称
                              <Field
                                value={name}
                                onChange={(e) => {
                                  const to = e.target.value.replace(/^\//, "");
                                  if (
                                    Object.hasOwn(cfg.mounts, to) ||
                                    [
                                      "__proto__",
                                      "constructor",
                                      "prototype",
                                    ].includes(to)
                                  )
                                    return setMessage("挂载名称重复或已保留");
                                  edit((c) => {
                                    c.mounts = Object.fromEntries(
                                      Object.entries(c.mounts).map(([k, v]) => [
                                        k === name ? to : k,
                                        v,
                                      ]),
                                    );
                                  });
                                }}
                              />
                            </label>
                            {select(
                              "访问方式",
                              m.mode ?? "sync",
                              ["sync", "bind"],
                              (v) =>
                                edit((c) => {
                                  c.mounts[name].mode = v;
                                }),
                            )}
                          </div>
                          <label>
                            宿主目录
                            <Field
                              placeholder="/home/me/project"
                              value={m.path ?? ""}
                              onChange={(e) =>
                                edit((c) => {
                                  c.mounts[name].path = e.target.value;
                                })
                              }
                            />
                          </label>
                          <div className="bs-actions">
                            <Check
                              label={"允许写入 /" + name}
                              checked={!!m.writable}
                              onChange={(enabled) =>
                                edit((c) => {
                                  c.mounts[name].writable = enabled;
                                })
                              }
                            />
                            <Action onClick={() => detach(name)}>移除</Action>
                          </div>
                          {m.mode === "bind" && (
                            <small>
                              仅支持本地 Linux 或
                              Docker。整个目录将直接暴露给脚本。
                            </small>
                          )}
                        </div>
                      );
                    })}
                    {!admin && (
                      <Action
                        onClick={() =>
                          edit((c) => {
                            let n = 1;
                            c.mounts ??= {};
                            while (Object.hasOwn(c.mounts, "data" + n)) n++;
                            c.mounts["data" + n] = {
                              type: "directory",
                              path: "",
                              writable: false,
                            };
                          })
                        }
                      >
                        ＋ 添加目录
                      </Action>
                    )}
                  </section>
                )}
                {page === 2 && (
                  <section>
                    <h2>权限策略</h2>
                    {fieldSource("permissions")}
                    <p>
                      内置后端禁止脚本联网。拒绝读取同时禁止写入，管理员规则始终生效。
                    </p>
                    {select(
                      "默认权限模板",
                      cfg.default_permissions ?? "",
                      [
                        "",
                        ...Object.keys(cfg.permissions ?? {}).filter(Boolean),
                      ],
                      (v) => edit((c) => put(c, "default_permissions", v)),
                      { "": "使用基础权限" },
                    )}
                    {fieldSource("default_permissions")}
                    <p>
                      编辑 {profile} 模板。每行一个逻辑路径，例如
                      /workspace/private。修改后将使用此模板。
                    </p>
                    {["deny_read", "deny_write"].map((k, i) => (
                      <label key={k}>
                        {i ? "禁止写入" : "禁止读取"}
                        <textarea
                          rows={4}
                          key={profile + snap?.scope + snap?.revision}
                          defaultValue={(
                            cfg.permissions?.[profile]?.filesystem?.[k] ?? []
                          ).join("\n")}
                          onChange={(e) =>
                            edit((c) => {
                              c.default_permissions = profile;
                              const p = ((c.permissions ??= {})[profile] ??=
                                {});
                              (p.filesystem ??= {})[k] = list(e.target.value);
                            })
                          }
                        />
                      </label>
                    ))}
                    {snap?.restrictions
                      ?.filter((v) => !v.startsWith("宿主资源"))
                      .map((v) => (
                        <p key={v}>{v}</p>
                      ))}
                  </section>
                )}
                {page === 3 && (
                  <section>
                    <h2>资源限制</h2>
                    <p>
                      {parent
                        ? "留空继承上级，输入框中的灰字显示继承值或默认值。"
                        : "留空沿用默认值。"}
                      字节字段按原始字节填写，1 MiB = 1,048,576 字节。
                    </p>
                    {snap?.restrictions
                      ?.filter((v) => v.startsWith("宿主资源"))
                      .map((v) => (
                        <p key={v}>{v}</p>
                      ))}
                    {table("limits")}
                  </section>
                )}
                {page === 4 && (
                  <section>
                    <h2>编辑 TOML</h2>
                    <p>
                      沙盒参数写在 <code>[sandbox]</code> 或它的子表中。
                      {globalControls &&
                        "全局的实例管理与执行环境分别写在 [host.manager] 和 [host.routing]。"}
                    </p>
                    {parent && (
                      <p>
                        此处仅编辑和下载当前范围。删除字段恢复继承，预览和下载生效
                        TOML 可查看合并后的结果。
                      </p>
                    )}
                    {snap && (
                      <>
                        <Action
                          disabled={!valid || pending}
                          onClick={() => request("preview")}
                        >
                          预览生效配置
                        </Action>
                        <small>
                          合并本次草稿与管理员限制。会话权限和动态挂载请在「运行实例」核对。
                        </small>
                        {preview &&
                          !preview.id &&
                          preview.scope === snap.scope &&
                          preview.draft === text && (
                            <Effective text={preview.text} />
                          )}
                      </>
                    )}
                    <p>请勿填写明文密钥。表单编辑会重新排版并移除注释。</p>
                    <textarea
                      className="bs-editor"
                      aria-label="编辑 TOML"
                      value={text}
                      spellCheck={false}
                      onChange={(e) => {
                        setText(e.target.value);
                        setMessage("");
                      }}
                    />
                  </section>
                )}
                {page === 5 && snap && (
                  <section>
                    <h2>
                      运行实例 · {snap.instances.length} /{" "}
                      {admin?.capacity ?? "—"}
                    </h2>
                    <div className="bs-actions">
                      <Field
                        aria-label="筛选实例"
                        placeholder="搜索会话、后端、实例 ID"
                        value={filter}
                        onChange={(e) => setFilter(e.target.value)}
                      />
                      {select(
                        "状态",
                        status,
                        ["all", "busy", "idle"],
                        setStatus,
                        { all: "全部", busy: "使用中", idle: "空闲" },
                      )}
                      <Action
                        disabled={!idle.length}
                        onClick={() => request("release-idle")}
                      >
                        释放空闲实例（{idle.length}）
                      </Action>
                    </div>
                    {!!snap.instances.length && !instances.length && (
                      <p>没有符合条件的实例。</p>
                    )}
                    <p>每 5 秒刷新。每个实例保留最近 20 次执行记录。</p>
                    {snap.hostUsage && (
                      <div className="bs-host">
                        <strong>DSH 宿主进程</strong>
                        <Usage value={snap.hostUsage} />
                        <small>宿主整体占用，单个 CPU 核心满载为 100%。</small>
                      </div>
                    )}
                    {!snap.instances.length && (
                      <p>尚无实例。首次使用已接入的工具时会创建会话。</p>
                    )}
                    {instances.map((row) => (
                      <div className="bs-mount" key={row.id}>
                        <strong>
                          {row.backend} ·{" "}
                          {row.scope.startsWith("session:") &&
                          sessionTitles?.[row.scope.slice(8)]
                            ? sessionTitles[row.scope.slice(8)] +
                              " · " +
                              row.scope
                            : row.scope}
                        </strong>
                        <small>
                          {row.instanceId ?? "按需分配"} · {row.age} 秒 ·{" "}
                          {row.running} 项执行中
                        </small>
                        <small>
                          {row.preset ?? "默认环境"} · {row.permission} ·{" "}
                          {row.busy ? "使用中" : "空闲 " + row.idle + " 秒"} ·
                          写回 {row.sync ?? "暂无记录"}
                        </small>
                        <Usage value={row.usage} />
                        <div className="bs-metrics">
                          <div>
                            {row.privateVolume
                              ? "已提交工作区"
                              : "默认工作目录"}
                            {row.privateVolume ? (
                              <strong>
                                {bytes(row.workspaceBytes)}
                                {row.workspaceLimit !== undefined
                                  ? " / " + bytes(row.workspaceLimit)
                                  : ""}{" "}
                                · {row.workspaceFiles} 个文件
                              </strong>
                            ) : (
                              <strong>{row.cwd ?? "/"}</strong>
                            )}
                          </div>
                          <div>
                            累计执行
                            <strong>
                              {row.executions} 次 · {row.elapsedMs} ms
                            </strong>
                          </div>
                          <div>
                            返回输出 / 错误
                            <strong>
                              {bytes(row.stdoutBytes)} /{" "}
                              {bytes(row.stderrBytes)}
                            </strong>
                          </div>
                          <div>
                            增量传输
                            <strong>
                              ↑ {bytes(row.sent)}　↓ {bytes(row.received)}
                            </strong>
                          </div>
                        </div>
                        {row.runningSince !== undefined && (
                          <p>
                            正在执行，开始于{" "}
                            {new Date(row.runningSince).toLocaleTimeString()}
                          </p>
                        )}
                        <Volumes row={row} />
                        {row.history.map((h, i) => (
                          <small key={i}>
                            {new Date(h.endedAt).toLocaleTimeString()} ·{" "}
                            {h.kind} · {h.status} · {h.elapsedMs} ms
                          </small>
                        ))}
                        <div className="bs-actions">
                          <Action
                            onClick={() =>
                              request("preview", snap.scope, row.id)
                            }
                          >
                            查看实例配置
                          </Action>
                          <Action
                            disabled={row.busy}
                            onClick={() =>
                              request("release", snap.scope, row.id)
                            }
                          >
                            释放实例
                          </Action>
                        </div>
                        {preview?.id === row.id && (
                          <Effective text={preview.text} />
                        )}
                      </div>
                    ))}
                  </section>
                )}
                {page === 6 && admin && snap && (
                  <>
                    <section>
                      <h2>主机与执行策略</h2>
                      <div className="bs-metrics">
                        <div>
                          实例使用量
                          <strong>
                            {snap.instances.length} / {admin.capacity}
                          </strong>
                        </div>
                        <div>
                          空闲回收<strong>{admin.idleSeconds} 秒</strong>
                        </div>
                        <div>
                          DSH 本机
                          <strong>
                            {admin.localHost ? "已授权" : "未授权"}
                          </strong>
                        </div>
                      </div>
                      <p>
                        沙盒后端 ·{" "}
                        {admin.backends.map((k) => titles[k] ?? k).join("、")}
                      </p>
                      <p>
                        环境预设 · {admin.presets.join("、") || "仅默认环境"}
                      </p>
                      <p>
                        DSH 本机沿用原生审批和目录。沙盒内的 Bash
                        不继承宿主插件或全局工具，脚本网络受限。
                      </p>
                      {snap.restrictions?.map((r) => (
                        <small key={r}>{r}</small>
                      ))}
                    </section>
                    <section>
                      <h2>环境诊断</h2>
                      <p>
                        使用当前草稿。检测环境只检查宿主依赖。工具检测会在来宾
                        Bash 内查找 node、pnpm、uv、dsh 等命令，不安装软件。
                      </p>
                      <div className="bs-actions">
                        {(
                          [
                            ["check", "检测环境"],
                            ["tools", "检测工具"],
                            ["probe", "测试挂载"],
                          ] as const
                        ).map(([op, title]) => (
                          <Action
                            key={op}
                            disabled={!valid}
                            onClick={() => request(op)}
                          >
                            {title}
                          </Action>
                        ))}
                      </div>
                    </section>
                    <section>
                      <h2>Cube 控制面</h2>
                      {admin.cube ? (
                        <>
                          <p>
                            使用已保存的 Cube
                            连接。发现模板不会自动使用模板，对账不会销毁远程实例。
                          </p>
                          <div className="bs-actions">
                            <Action onClick={() => request("templates")}>
                              查询模板
                            </Action>
                            <Action onClick={() => request("reconcile")}>
                              只读对账
                            </Action>
                          </div>
                          {snap.templates && (
                            <>
                              <p>
                                {snap.templates.items.length} 个模板
                                {snap.templates.more ? " · 已截断" : ""}
                              </p>
                              {snap.templates.items.map((t) => (
                                <div className="bs-grant" key={t.id}>
                                  <span>{templateLabel(t)}</span>
                                  <code>{t.status ?? "未报告状态"}</code>
                                </div>
                              ))}
                            </>
                          )}
                          {snap.reconciliation && (
                            <>
                              <p>
                                待确认 ·{" "}
                                {snap.reconciliation.pending.join("、") || "无"}
                              </p>
                              <p>
                                需复核 ·{" "}
                                {snap.reconciliation.unknown.join("、") || "无"}
                              </p>
                            </>
                          )}
                        </>
                      ) : (
                        <p>
                          {connections?.entries.cube === null
                            ? "在「基础配置 → 运行环境」选择 Cube 并保存连接后，可查询模板与核对实例。"
                            : "尚未配置 Cube。请由管理员在授权文件中设置连接。"}
                        </p>
                      )}
                    </section>
                  </>
                )}
              </fieldset>
              {(!controls || page < 5) && (
                <aside>
                  <div className="bs-summary">
                    <div className="bs-actions">
                      <strong>{filename}</strong>
                      <span className={valid ? "bs-ok" : "bs-bad"}>
                        {valid ? "校验通过" : "需要调整"}
                      </span>
                    </div>
                    {errors.map((e, i) => (
                      <p className="bs-bad" key={i}>
                        {e}
                      </p>
                    ))}
                    <pre>{exported}</pre>
                    <div className="bs-actions">
                      <Action
                        onClick={() =>
                          navigator.clipboard
                            ? navigator.clipboard.writeText(exported).then(
                                () => setMessage("已复制 TOML"),
                                () => setMessage("剪贴板不可用，请下载文件"),
                              )
                            : setMessage("剪贴板不可用，请下载文件")
                        }
                      >
                        复制
                      </Action>
                      <Action
                        onClick={() => {
                          ask("用初始配置替换草稿？", () => {
                            setConnection(undefined);
                            setText(
                              parent
                                ? serialize({})
                                : globalControls
                                  ? dshDraft(serialize(initial), globalControls)
                                      .text
                                  : serialize(initial),
                            );
                            setPage(0);
                            setMessage("");
                          });
                        }}
                      >
                        还原草稿
                      </Action>
                    </div>
                    {host ? (
                      <>
                        <div className="bs-actions">
                          <Action
                            disabled={pending || !valid}
                            onClick={() => request("check")}
                          >
                            检测环境
                          </Action>
                          <Action
                            disabled={pending || !valid}
                            onClick={() => {
                              request("probe");
                            }}
                          >
                            测试挂载
                          </Action>
                        </div>
                        <small>
                          检测环境只检查依赖。测试挂载会创建临时会话并执行
                          Bash。
                        </small>
                      </>
                    ) : (
                      <small>
                        仅检查配置结构与常见冲突。实际路径、驱动和权限请在宿主验证。
                      </small>
                    )}
                  </div>
                </aside>
              )}
            </div>
          </>
        )}
      </div>
    </Skin.Provider>
  );
}
import validateShape from "../dist/validate.cjs";
export default SandboxConfigurator;
