import { useState, useEffect, useRef } from "react";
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
function select(
  label: string,
  value: string,
  choices: string[],
  change: (v: string) => void,
  names = hints,
) {
  return (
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
                <input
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
      <button onClick={() => saveFile(text, "sandbox.effective.toml")}>
        下载生效 TOML
      </button>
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
export function SandboxConfigurator({ host }: { host?: ConsoleHost }) {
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
  ) {
    if (!host) return;
    if (
      op === "load" &&
      snap &&
      changed &&
      !window.confirm("丢弃尚未保存的更改？")
    )
      return;
    if (
      op === "release" &&
      !window.confirm("释放前将保存工作区检查点并关闭进程，继续吗？")
    )
      return;
    if (op === "reset" && !window.confirm("删除当前配置并恢复继承，继续吗？"))
      return;
    setPending(true);
    setMessage("");
    setPreview(undefined);
    host({
      op,
      scope,
      id,
      ...(!id && ["save", "probe", "check", "preview"].includes(op)
        ? { text }
        : {}),
      revision: snap?.revision,
    })
      .then((s) => {
        if (["save", "load", "reset"].includes(op)) {
          setText(s.text);
          setSnap(s);
          setPage(0);
        } else
          setSnap((prev) =>
            prev
              ? {
                  ...prev,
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
    if (page !== 5 || !host || !snap) return;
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
    if (n !== 4 && n !== 5 && (invalid || !validateShape(data)))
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
  const ready = !host || !!snap;
  return (
    <div className="bs-console">
      <style>{styles}</style>
      <header>
        <div>
          <span className="bs-overline">
            BESTSANDBOX　/　{host ? "HOST" : "CONFIGURATOR"}
          </span>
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
          <button disabled={pending} onClick={() => file.current?.click()}>
            导入
          </button>
          <button
            className={host ? "" : "bs-primary"}
            disabled={!valid}
            onClick={() => saveFile(text)}
          >
            下载 TOML
          </button>
          {host && (
            <button
              className="bs-primary"
              disabled={!valid || !snap || pending || !changed}
              onClick={() => request("save")}
            >
              保存配置
            </button>
          )}
        </div>
      </header>
      {message && (
        <div role="status" className="bs-notice">
          {message}
        </div>
      )}
      {!ready ? (
        <button onClick={() => request("load")} disabled={pending}>
          {pending ? "正在连接宿主…" : "重新连接"}
        </button>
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
              <button disabled={pending} onClick={() => request("load")}>
                重新加载
              </button>
              {snap.scope !== "global" && (
                <button disabled={pending} onClick={() => request("reset")}>
                  恢复继承
                </button>
              )}
            </div>
          )}
          <nav aria-label="配置部分">
            {pages.slice(0, host ? 6 : 5).map((name, i) => (
              <button
                key={name}
                aria-pressed={page === i}
                disabled={pending}
                onClick={() => tab(i)}
              >
                {name}
              </button>
            ))}
          </nav>
          <div className="bs-columns">
            <fieldset disabled={pending}>
              {page === 0 && (
                <>
                  <section>
                    <h2>执行后端</h2>
                    <div className="bs-grid">
                      {select(
                        "运行环境",
                        kind,
                        fields.backend.properties.type.enum,
                        (v) =>
                          edit((c) => {
                            (c.backend ??= {}).type = v;
                          }),
                        titles,
                      )}
                      {kind === "local" &&
                        select(
                          "编辑平台默认值",
                          platform,
                          ["macos", "linux", "wsl"],
                          setPlatform,
                          titles,
                        )}
                    </div>
                    {kind === "local" && (
                      <p>实际平台由宿主决定。Windows 默认通过 WSL2 执行。</p>
                    )}
                    <TableFields
                      key={active}
                      spec={backendFields(active)}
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
                        <label key={v}>
                          <input
                            type="checkbox"
                            checked={(cfg.runtimes ?? []).includes(v)}
                            onChange={(e) =>
                              edit((c) => {
                                const s = new Set(c.runtimes ?? []);
                                if (e.target.checked) s.add(v);
                                else s.delete(v);
                                c.runtimes = [...s];
                              })
                            }
                          />
                          {["Bash", "Python", "JavaScript", "TypeScript"][i]}
                        </label>
                      ))}
                    </div>
                    <small>
                      Python 默认启用 Bash 和 Python，Node 默认启用 Bash 和
                      TypeScript。
                    </small>
                    {cfg.runtimes ? (
                      <button
                        onClick={() =>
                          edit((c) => {
                            delete c.runtimes;
                          })
                        }
                      >
                        跟随 SDK 默认值
                      </button>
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
                        fields.workspace_commit.enum,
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
                            <input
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
                          <input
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
                          <label>
                            <input
                              type="checkbox"
                              checked={!!m.writable}
                              onChange={(e) =>
                                edit((c) => {
                                  c.mounts[name].writable = e.target.checked;
                                })
                              }
                            />
                            允许写入 /{name}
                          </label>
                          <button
                            onClick={() =>
                              edit((c) => {
                                delete c.mounts[name];
                              })
                            }
                          >
                            移除
                          </button>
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
                  <button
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
                  </button>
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
                    ["", ...Object.keys(cfg.permissions ?? {}).filter(Boolean)],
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
                            const p = ((c.permissions ??= {})[profile] ??= {});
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
                      <button
                        disabled={!valid || pending}
                        onClick={() => request("preview")}
                      >
                        预览生效配置
                      </button>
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
                  <h2>运行实例 · {snap.instances.length}</h2>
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
                  {snap.instances.map((row) => (
                    <div className="bs-mount" key={row.id}>
                      <strong>
                        {row.backend} · {row.scope}
                      </strong>
                      <small>
                        {row.instanceId ?? "按需分配"} · {row.age} 秒 ·{" "}
                        {row.running} 项执行中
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
                            {bytes(row.stdoutBytes)} / {bytes(row.stderrBytes)}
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
                          {new Date(h.endedAt).toLocaleTimeString()} · {h.kind}{" "}
                          · {h.status} · {h.elapsedMs} ms
                        </small>
                      ))}
                      <div className="bs-actions">
                        <button
                          onClick={() => request("preview", snap.scope, row.id)}
                        >
                          查看实例配置
                        </button>
                        <button
                          onClick={() => request("release", snap.scope, row.id)}
                        >
                          释放实例
                        </button>
                      </div>
                      {preview?.id === row.id && (
                        <Effective text={preview.text} />
                      )}
                    </div>
                  ))}
                </section>
              )}
            </fieldset>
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
                  <button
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
                  </button>
                  <button
                    onClick={() => {
                      if (window.confirm("用初始配置替换草稿？")) {
                        setText(serialize(initial));
                        setPage(0);
                        setMessage("");
                      }
                    }}
                  >
                    还原草稿
                  </button>
                </div>
                {host ? (
                  <>
                    <div className="bs-actions">
                      <button
                        disabled={pending || !valid}
                        onClick={() => request("check")}
                      >
                        检测环境
                      </button>
                      <button
                        disabled={pending || !valid}
                        onClick={() => {
                          if (
                            window.confirm(
                              "将启动一次实际执行并列出挂载，远程后端可能产生费用。继续吗？",
                            )
                          )
                            request("probe");
                        }}
                      >
                        测试挂载
                      </button>
                    </div>
                    <small>
                      检测环境只检查依赖。测试挂载会创建临时会话并执行 Bash。
                    </small>
                  </>
                ) : (
                  <small>
                    仅检查配置结构与常见冲突。实际路径、驱动和权限请在宿主验证。
                  </small>
                )}
              </div>
            </aside>
          </div>
        </>
      )}
    </div>
  );
}
import validateShape from "../dist/validate.cjs";
export default SandboxConfigurator;
