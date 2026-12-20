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
  serialize,
  decode,
  issues,
  fields,
  backendFields,
  maxSize,
  type Config,
  type ConsoleHost,
  type Snapshot,
  type Request,
  type ProcessUsage,
  type Instance,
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
  host: "主机名",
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
}: ComponentProps<Controls["choice"]>) {
  const Control = useContext(Skin)?.choice;
  return Control ? (
    <Control {...{ label, value, choices, change, names }} />
  ) : (
    <label>
      {label}
      <select value={value} onChange={(e) => change(e.target.value)}>
        {choices.map((v) => (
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
) {
  return <Choice {...{ label, value, choices, change, names }} />;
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
}: {
  spec: Config;
  values: Config;
  set: (k: string, v: unknown) => void;
  defaults?: Config;
}) {
  return (
    <div className="bs-grid">
      {Object.keys(spec).map((k) => {
        const rule = spec[k],
          v = values[k],
          fallback = rule.default ?? defaults[k],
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
}: {
  host?: ConsoleHost;
  controls?: Controls;
}) {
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
  let data: Config = initial,
    errors: string[] = [],
    invalid = false;
  try {
    data = decode(text);
    errors = issues(data);
  } catch {
    errors = ["配置解析失败，请检查 TOML 格式与保留名称。"];
    invalid = true;
  }
  const cfg = data,
    kind = cfg.backend?.type ?? "local",
    active = kind === "local" ? platform : kind;
  const profile = cfg.default_permissions ?? "default";
  const changed = text !== snap?.text;
  function edit(fn: (next: Config) => void) {
    const next = structuredClone(cfg);
    fn(next);
    setText(serialize(next));
    setMessage("");
  }
  function request(
    op: Request["op"],
    scope = snap?.scope ?? "global",
    id?: string,
    confirmed = false,
  ) {
    if (!host) return;
    const warning =
      op === "load" && snap && changed
        ? "丢弃尚未保存的更改？"
        : op === "release"
          ? "保存工作区并释放这个实例？"
          : op === "reset"
            ? "删除当前配置并恢复继承？"
            : op === "release-idle"
              ? "保存并释放列表中所有空闲实例？正在使用的实例将跳过。"
              : op === "probe" || op === "tools"
                ? "这会创建临时沙盒并执行固定检查命令，远程后端可能产生费用。继续吗？"
                : "";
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
      revision: snap?.revision,
    })
      .then((s) => {
        if (["save", "load", "reset"].includes(op)) {
          setText(s.text);
          setSnap(s);
          if (!snap && s.management) setPlatform(s.management.platform);
          if (!controls) setPage(0);
        } else
          setSnap((prev) =>
            prev
              ? {
                  ...prev,
                  management: s.management,
                  templates: s.templates ?? prev.templates,
                  reconciliation: s.reconciliation ?? prev.reconciliation,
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
    if (n < 4 && (invalid || !validateShape(data)))
      return setMessage("请先在 TOML 中修正字段类型。");
    setPage(n);
    setMessage("");
  };
  const valid = !errors.length;
  const table = (k: string) => (
    <TableFields
      spec={fields[k].properties}
      values={cfg[k] ?? {}}
      set={(key, v) => edit((c) => put((c[k] ??= {}), key, v))}
    />
  );
  const importFile = async (f: File) => {
    if (f.size > maxSize) return setMessage("配置超过 128 KiB");
    try {
      const raw = await f.text();
      decode(raw);
      setText(raw);
      setPage(4);
      setMessage("已载入草稿，切换到表单后修改会重新排版并移除注释。");
    } catch {
      setMessage("导入失败，请检查文件格式。原有草稿已保留。");
    }
  };
  const admin = snap?.management;
  const instances = (snap?.instances ?? []).filter(
    (r) =>
      [r.scope, r.backend, r.preset, r.instanceId, r.id]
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
                ? "配置在下次创建实例时生效。运行中的实例保留原配置。"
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
              onClick={() => saveFile(text)}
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
                  { global: "全局默认" },
                )}
                <small>
                  来源 · {snap.source === "global" ? "全局默认" : snap.source}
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
                    <section>
                      <h2>执行后端</h2>
                      {admin && (
                        <p>
                          本机沙盒仍受隔离限制。
                          {admin.localHost
                            ? "管理插件或访问本机项目时，可在会话中选择「DSH 本机」。"
                            : "当前宿主未允许切换到 DSH 本机。"}
                        </p>
                      )}
                      <div className="bs-grid">
                        {select(
                          "运行环境",
                          kind,
                          admin?.backends ??
                            fields.backend.properties.type.enum,
                          (v) =>
                            edit((c) => {
                              (c.backend ??= {}).type = v;
                            }),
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
                      <TableFields
                        key={active}
                        spec={
                          admin
                            ? Object.fromEntries(
                                Object.entries(backendFields(active)).filter(
                                  ([k]) =>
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
                              "WebDAV 按需读取只读卷，可写卷同步回写。macFUSE 不接受可写实时卷。",
                            linux:
                              "实时挂载需要 /dev/fuse、libfuse 2 或 libfuse 3 和卸载工具。",
                            winfsp:
                              "实时挂载每卷需要一个盘符和目录符号链接权限。",
                            projfs: "投影只读卷需要 Client-ProjFS 和 NTFS。",
                            wsl: "发行版内需要 Bubblewrap 和对应 SDK 的解释器。",
                            docker:
                              "请使用已有镜像。服务卷同步回写，本地目录可显式直挂。",
                            agentenv: "仅支持同步文件传输。",
                          } as Config
                        )[active] ??
                          "只填凭据文件路径。远端需要对应 SDK 解释器和隔离工具。"}
                      </small>
                    </section>
                    <section>
                      <h2>运行时</h2>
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
                      {cfg.runtimes ? (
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
                      )}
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
                      <p>实时卷和直挂目录上的写入可能在脚本失败后保留。</p>
                      {table("lifecycle")}
                    </section>
                  </>
                )}
                {page === 1 && (
                  <section>
                    <h2>文件挂载</h2>
                    {admin && (
                      <>
                        <p>
                          选择宿主授权的目录加入草稿，保存后从新实例访问。默认只读，原生工具使用来宾路径，Bash
                          在工作区内使用相对路径。
                        </p>
                        {admin.mounts.length === 0 && (
                          <p>
                            暂无授权目录。请在宿主 base 文件的 [mounts.repo]
                            中指定 type 和 path，项目不会自动挂载。
                          </p>
                        )}
                        {admin.mounts.map((m) => (
                          <div className="bs-grant" key={m.name}>
                            <div>
                              <strong>/{m.name}</strong>
                              <small>
                                {m.path} · {m.writable ? "可申请写入" : "只读"}{" "}
                                · {m.bind ? "支持直挂" : "同步"} · Bash 使用 ../
                                {m.name}
                              </small>
                            </div>
                            <Action
                              disabled={!!cfg.mounts?.[m.name]}
                              onClick={() =>
                                edit((c) => {
                                  (c.mounts ??= {})[m.name] = {
                                    type: "directory",
                                    path: m.path,
                                    writable: false,
                                    mode:
                                      m.bind &&
                                      ["docker", "linux"].includes(active)
                                        ? "bind"
                                        : "sync",
                                  };
                                })
                              }
                            >
                              {cfg.mounts?.[m.name] ? "已加入" : "加入草稿"}
                            </Action>
                          </div>
                        ))}
                        <small>
                          大型仓库请授权所需子目录，或在 Linux / Docker
                          上使用获批的整卷直挂。增量工作区不会跳过外部卷中的
                          node_modules。
                        </small>
                      </>
                    )}
                    <p>
                      内置 /workspace 为会话私有工作区。TOML
                      只声明宿主目录，HTTP、S3 等卷由宿主通过 SDK 授权。
                    </p>
                    {snap?.instances
                      .filter((row) => row.scope === snap.scope)
                      .map((row) => (
                        <details key={row.id} open>
                          <summary>当前实例的文件视图</summary>
                          <Volumes row={row} />
                        </details>
                      ))}
                    {Object.entries(cfg.mounts ?? {}).map(([name, item], i) => {
                      const m = item as Config;
                      return (
                        <div className="bs-mount" key={i}>
                          <div className="bs-grid">
                            <label>
                              挂载名称
                              <Field
                                readOnly={!!admin}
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
                              !admin ||
                                (["docker", "linux"].includes(active) &&
                                  admin.mounts.some(
                                    (m) => m.name === name && m.bind,
                                  ))
                                ? ["sync", "bind"]
                                : ["sync"],
                              (v) =>
                                edit((c) => {
                                  c.mounts[name].mode = v;
                                }),
                            )}
                          </div>
                          <label>
                            宿主目录
                            <Field
                              readOnly={!!admin}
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
                              disabled={
                                !!admin &&
                                !admin.mounts.some(
                                  (m) => m.name === name && m.writable,
                                )
                              }
                              onChange={(enabled) =>
                                edit((c) => {
                                  c.mounts[name].writable = enabled;
                                })
                              }
                            />
                            <Action
                              onClick={() =>
                                edit((c) => {
                                  delete c.mounts[name];
                                })
                              }
                            >
                              移除
                            </Action>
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
                    <p>
                      编辑 {profile} 模板。每行一个逻辑路径，例如
                      /workspace/private。修改后将使用此模板。
                    </p>
                    {["deny_read", "deny_write"].map((k, i) => (
                      <label key={k}>
                        {i ? "禁止写入" : "禁止读取"}
                        <textarea
                          rows={4}
                          key={profile}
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
                      留空沿用默认值。字节字段按原始字节填写，1 MiB = 1,048,576
                      字节。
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
                          {row.backend} · {row.scope}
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
                            已提交工作区
                            <strong>
                              {bytes(row.workspaceBytes)}
                              {row.workspaceLimit !== undefined
                                ? " / " + bytes(row.workspaceLimit)
                                : ""}{" "}
                              · {row.workspaceFiles} 个文件
                            </strong>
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
                            {admin.localHost ? "所有者可选" : "未授权"}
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
                            使用宿主授权连接。发现模板不会授予使用权限。对账不会销毁远程实例。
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
                                  <span>{t.names?.join("、") || "未命名"}</span>
                                  <code>{t.id}</code>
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
                          尚未配置
                          Cube。请由管理员在授权文件中设置控制面、来宾入口、模板与密钥文件。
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
                      <strong>sandbox.toml</strong>
                      <span className={valid ? "bs-ok" : "bs-bad"}>
                        {valid ? "校验通过" : "需要调整"}
                      </span>
                    </div>
                    {errors.map((e, i) => (
                      <p className="bs-bad" key={i}>
                        {e}
                      </p>
                    ))}
                    <pre>{text}</pre>
                    <div className="bs-actions">
                      <Action
                        onClick={() =>
                          navigator.clipboard
                            ? navigator.clipboard.writeText(text).then(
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
                            setText(serialize(initial));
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
