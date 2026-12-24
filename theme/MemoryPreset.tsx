import { useState } from "react";
import { withBase } from "@rspress/core/runtime";
import catalog from "./memory-catalog.json";
import "./memory-preset.css";

const modules = [
  ["召回与路由", "recall routing"],
  ["形成与演化", "processor reviewer curator"],
  ["事实与执行", "facts resolver action_recorder feedback"],
  ["检索与交付", "retriever chunker fusion composer ranker excerpt overflow"],
  ["存储与数据源", "source storage vectors"],
  ["外部模型", "host"],
];

interface FeatureBlock {
  id: string;
  title: string;
  desc: string;
  /** Which profile binding names power this capability */
  bindings?: string[];
  /** Static capability note when it is an engine/ecosystem capability rather than a binding */
  builtinNote?: string;
  /** Optional adapter examples shown as sub-tags */
  adapters?: string[];
}

interface ArchTier {
  level: string;
  title: string;
  subtitle: string;
  tone: "app" | "plugin" | "engine" | "storage" | "source";
  groups?: { label: string; blocks: FeatureBlock[] }[];
  blocks?: FeatureBlock[];
}

const ARCHITECTURE_TIERS: ArchTier[] = [
  {
    level: "L5",
    title: "应用消费层",
    subtitle: "应用按需调用 SDK / HTTP，或以只读目录交付给 Agent 与沙箱",
    tone: "app",
    blocks: [
      {
        id: "app-sdk",
        title: "SDK / HTTP 接口",
        desc: "observe 写入来源、recall 召回证据、read_evidence 精确回读",
        builtinNote:
          "Python / TypeScript 原生 SDK 及可选 HTTP 服务，按请求传入认证后的权限上下文。",
        adapters: ["Python SDK", "TypeScript SDK", "HTTP API"],
      },
      {
        id: "app-views",
        title: "视图与沙箱交付",
        desc: "按身份投影只读目录树，可挂载进 BestVFS 与 BestSandbox",
        builtinNote:
          "宿主配置 ViewPlan 后按请求打开 MemoryView，只暴露当前主体可读的目录和动态 index.md。",
        adapters: ["MemoryView", "BestVFS", "BestSandbox"],
      },
    ],
  },
  {
    level: "L4",
    title: "插件能力层",
    subtitle: "按职责分层组合多种插件：形成记忆、混合检索、重排与按预算交付",
    tone: "plugin",
    groups: [
      {
        label: "记忆形成与演化",
        blocks: [
          {
            id: "cap-episode",
            title: "经历提取",
            desc: "将原始消息整理为可独立召回的 episode 记录",
            bindings: ["episodes", "episode"],
          },
          {
            id: "cap-profile",
            title: "用户画像",
            desc: "从合格自述中提取偏好、状态、关系与目标事实",
            bindings: ["profile", "statements"],
          },
          {
            id: "cap-facts",
            title: "事实演化与消解",
            desc: "关联新旧自述变化并消解事实冲突",
            bindings: ["evolution", "changes", "resolver", "facts"],
          },
          {
            id: "cap-experience",
            title: "行动轨迹与经验",
            desc: "基于真实执行反馈提炼可复用技能或失败警示",
            bindings: [
              "actions",
              "feedback",
              "skills",
              "outcomes",
              "lessons",
              "lesson",
            ],
          },
        ],
      },
      {
        label: "检索与融合",
        blocks: [
          {
            id: "cap-lexical",
            title: "词法检索",
            desc: "基于 FTS5 或 BM25 快速定位字面命中",
            bindings: ["search"],
          },
          {
            id: "cap-vector",
            title: "向量语义检索",
            desc: "按语义相似度检索分块向量，补足同义改写",
            bindings: ["vector"],
          },
          {
            id: "cap-route-fuse",
            title: "路由与排名融合",
            desc: "统一编排通道，自适应跳过冗余检索并 RRF 融合",
            bindings: ["recall", "routing", "fusion"],
          },
        ],
      },
      {
        label: "排序与证据交付",
        blocks: [
          {
            id: "cap-rank",
            title: "候选重排",
            desc: "按相关性对通过合规检查的候选重新排序",
            bindings: ["ranker"],
          },
          {
            id: "cap-excerpt",
            title: "超长原文截窗",
            desc: "单条原文超出预算时定位含命中词的精确窗口",
            bindings: ["query_window", "long_source"],
          },
          {
            id: "cap-compose",
            title: "预算组装",
            desc: "兼顾来源覆盖、条数和字符上限生成最终上下文",
            bindings: ["composer"],
          },
        ],
      },
    ],
  },
  {
    level: "L3",
    title: "核心引擎层（MemoryEngine）",
    subtitle: "所有插件之上与之下统一的权限、版本与证据链守门层",
    tone: "engine",
    blocks: [
      {
        id: "engine-guard",
        title: "权限边界与版本控制",
        desc: "强制检查 ReadScope / AccessContext、乐观版本条件与撤回传递",
        builtinNote:
          "任何检索、重排或组装插件都不能放大权限；交付前由引擎统一复核当前版本与父子证据链。",
        adapters: ["空间隔离", "版本校验", "撤回失效", "证据复核"],
      },
    ],
  },
  {
    level: "L2",
    title: "存储与索引层",
    subtitle: "保存版本化语义记录、不可变正文与多路检索索引",
    tone: "storage",
    blocks: [
      {
        id: "store-semantic",
        title: "语义库与全文索引",
        desc: "维护来源/记忆版本、父子依赖、消费偏移与 FTS5",
        bindings: ["store"],
      },
      {
        id: "store-vector",
        title: "分块与向量索引",
        desc: "按滑窗切分长正文并维护增量分块向量",
        bindings: ["chunker", "vectors"],
      },
      {
        id: "store-vfs",
        title: "不可变正文卷（BestVFS）",
        desc: "按内容摘要存放派生正文，与语义库分离备份",
        builtinNote:
          "指定 storage_root 时自动使用本地目录卷 bodies/；也可注入任意 BestVFS Volume。",
        adapters: ["MemoryVolume", "DirectoryVolume", "SHA-256 校验"],
      },
    ],
  },
  {
    level: "L1",
    title: "底层数据源与外部模型（Source & Adapters）",
    subtitle: "接入多种数据源适配器获取原始输入，并由宿主按需注入模型能力",
    tone: "source",
    blocks: [
      {
        id: "src-inline",
        title: "内联消息源",
        desc: "直接写入对话消息与业务事件，按连接策略控制留存",
        bindings: ["source"],
      },
      {
        id: "src-external",
        title: "外部数据源适配器",
        desc: "通过 SourceProvider 接口对接外部文档、数据库与实时 API",
        builtinNote:
          "支持自定义 SourceProvider / QueryableSourceProvider，可按请求回读精确版本或限制仅本次请求使用（request_only）。",
        adapters: ["对话流", "业务数据库", "文档库 / API"],
      },
      {
        id: "src-models",
        title: "外部模型适配器",
        desc: "由宿主注入生成、嵌入与重排服务，预设不含地址或凭据",
        bindings: ["model", "embedding", "ranker"],
      },
    ],
  },
];

const plugins = new Map(catalog.rows.map((row) => [row.id, row]));

function profile(slug: string) {
  const p = catalog.profiles.find((item) => item.slug === slug);
  if (!p) throw Error("Missing preset " + slug);
  return p;
}

type Binding = ReturnType<typeof profile>["bindings"][number];

function dependencies(binding: Binding): string[] {
  return Object.values(binding.dependencies).flatMap(
    (v: string | string[]) => v,
  );
}

function Implementation({ binding }: { binding: Binding }) {
  const plugin = plugins.get(binding.plugin_id);
  return plugin ? (
    <a href={withBase("/memory/plugins/" + plugin.slug)}>{plugin.id}</a>
  ) : (
    <code>{binding.plugin_id}</code>
  );
}

function groupBindings(bindings: Binding[]) {
  return modules.map(([label, ports]) => ({
    label,
    items: bindings.filter((b) =>
      ports.split(" ").includes(plugins.get(b.plugin_id)?.port ?? "host"),
    ),
  }));
}

function TierArrow({ label }: { label: string }) {
  return (
    <div className="mp-tier-arrow" aria-hidden="true">
      <span>↑↓ {label}</span>
    </div>
  );
}

export function PresetArchitecture({ slug }: { slug: string }) {
  const { bindings, version, processors, eager } = profile(slug);
  const byName = new Map(bindings.map((b) => [b.name, b]));
  const hostBindings = bindings.filter((b) => b.plugin_id.startsWith("host."));
  const uniquePlugins = new Set(
    bindings.filter((b) => plugins.has(b.plugin_id)).map((b) => b.plugin_id),
  );

  const resolveBlock = (block: FeatureBlock) => {
    if (!block.bindings) return [];
    return block.bindings
      .map((name) => byName.get(name))
      .filter((b): b is Binding => {
        if (!b) return false;
        if (block.id === "src-models") return b.plugin_id.startsWith("host.");
        return true;
      });
  };

  const allBlocks = ARCHITECTURE_TIERS.flatMap((t) =>
    t.groups ? t.groups.flatMap((g) => g.blocks) : (t.blocks ?? []),
  );
  const defaultFocus =
    allBlocks.find((b) => b.id === "cap-profile" && resolveBlock(b).length > 0)
      ?.id ??
    allBlocks.find((b) => b.id === "cap-lexical")?.id ??
    allBlocks[0].id;

  const [selectedId, setSelectedId] = useState<string>(defaultFocus);
  const activeBlock =
    allBlocks.find((b) => b.id === selectedId) ?? allBlocks[0];
  const activeItems = resolveBlock(activeBlock);

  const renderBlock = (block: FeatureBlock) => {
    const items = resolveBlock(block);
    const isStatic = Boolean(block.builtinNote && !block.bindings);
    const enabled = isStatic || items.length > 0;
    const isEager = items.some((b) => eager.includes(b.name));
    const pluginIds = [...new Set(items.map((b) => b.plugin_id))];
    const selected = activeBlock.id === block.id;

    return (
      <button
        type="button"
        key={block.id}
        className="mp-feature-card"
        data-block={block.id}
        data-enabled={enabled}
        data-selected={selected}
        aria-pressed={selected}
        onClick={() => setSelectedId(block.id)}
      >
        <div className="mp-feature-head">
          <strong>{block.title}</strong>
          {isEager ? (
            <span className="mp-status is-auto">写入自动运行</span>
          ) : !enabled ? (
            <span className="mp-status is-off">未启用</span>
          ) : null}
        </div>
        <small>{block.desc}</small>
        <div className="mp-chips">
          {block.adapters
            ? block.adapters.map((tag) => <span key={tag}>{tag}</span>)
            : pluginIds.slice(0, 3).map((pid) => <code key={pid}>{pid}</code>)}
          {pluginIds.length > 3 && <code>+{pluginIds.length - 3}</code>}
        </div>
      </button>
    );
  };

  const connectors = [
    "按请求授权调用与只读目录投影",
    "校验权限、版本与证据链有效性",
    "读写语义版本、正文卷与检索索引",
    "接入原始数据源与外部模型能力",
  ];

  return (
    <figure className="mp-diagram" data-profile={slug}>
      <figcaption>
        <span>分层架构图</span>
        <b>
          v{version} · {uniquePlugins.size} 种内置插件 · {hostBindings.length}{" "}
          类外部模型
        </b>
      </figcaption>

      <div className="mp-canvas">
        {ARCHITECTURE_TIERS.map((tier, idx) => (
          <div key={tier.level} className="mp-tier-wrap">
            {idx > 0 && <TierArrow label={connectors[idx - 1]} />}
            <section className="mp-tier" data-tone={tier.tone}>
              <header className="mp-tier-head">
                <span className="mp-tier-badge">{tier.level}</span>
                <strong>{tier.title}</strong>
                <small>{tier.subtitle}</small>
              </header>
              {tier.groups ? (
                <div className="mp-subgroups">
                  {tier.groups.map((g) => (
                    <div key={g.label} className="mp-subgroup">
                      <div className="mp-subgroup-title">{g.label}</div>
                      <div className="mp-card-grid">
                        {g.blocks.map(renderBlock)}
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="mp-card-grid">
                  {(tier.blocks ?? []).map(renderBlock)}
                </div>
              )}
            </section>
          </div>
        ))}
      </div>

      <div className="mp-inspector" aria-live="polite">
        <div className="mp-inspector-head">
          <strong>当前选中：{activeBlock.title}</strong>
          <small>{activeBlock.desc}</small>
        </div>
        {activeBlock.builtinNote && activeItems.length === 0 ? (
          <p className="mp-empty">{activeBlock.builtinNote}</p>
        ) : activeItems.length === 0 ? (
          <p className="mp-empty">
            该功能在当前预设中未启用。如需此能力，可切换到更完整的预设或在配置中显式加入对应插件。
          </p>
        ) : (
          <div className="mp-inspector-list">
            {activeItems.map((b) => {
              const p = plugins.get(b.plugin_id);
              const deps = dependencies(b);
              const opts = Object.entries(b.options);
              return (
                <div key={b.name} className="mp-inspector-item">
                  <div className="mp-inspector-row">
                    <Implementation binding={b} />
                    <span className="mp-role-pill">
                      {p?.name ?? "外部模型接口"}
                    </span>
                    {processors.includes(b.name) && (
                      <span className="mp-tag">
                        {eager.includes(b.name) ? "写入自动运行" : "按需触发"}
                      </span>
                    )}
                    <a className="mp-jump" href={"#binding-" + b.name}>
                      查看完整参数 ↓
                    </a>
                  </div>
                  <div className="mp-inspector-desc">
                    {p?.description ??
                      "由宿主应用注入的外部模型实现，预设仅声明能力接口，不包含服务地址或凭据。"}
                  </div>
                  {opts.length > 0 && (
                    <div className="mp-inspector-opts">
                      {opts.map(([k, v]) => (
                        <code key={k}>
                          {k}={JSON.stringify(v)}
                        </code>
                      ))}
                    </div>
                  )}
                  {deps.length > 0 && (
                    <small>协作组件：{deps.join("、")}</small>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </figure>
  );
}

export function PresetInventory({ slug }: { slug: string }) {
  const { bindings, processors, eager } = profile(slug);
  const [query, setQuery] = useState("");
  const [mode, setMode] = useState("全部");
  const needle = query.trim().toLowerCase();
  const rows = groupBindings(bindings)
    .map(({ label, items }) => ({
      label,
      items: items.filter((b) => {
        const p = plugins.get(b.plugin_id);
        const fields = "parameters" in b ? b.parameters : [];
        if (mode === "外部模型" && p) return false;
        if (mode === "写入自动运行" && !eager.includes(b.name)) return false;
        if (mode === "已调整参数" && !Object.keys(b.options).length)
          return false;
        return [
          label,
          b.name,
          b.plugin_id,
          p?.name,
          p?.description,
          ...fields.map((f) => f.name),
        ]
          .join(" ")
          .toLowerCase()
          .includes(needle);
      }),
    }))
    .filter((x) => x.items.length);
  const selected = rows.flatMap((x) => x.items);
  const builtin = selected.filter((b) => plugins.has(b.plugin_id));
  return (
    <section className="mp-inventory">
      <label>
        搜索插件或参数名
        <input
          type="search"
          placeholder="例如：画像、vector.search、overlap、query_timeout_seconds"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
      </label>
      <div role="group" aria-label="插件筛选">
        {["全部", "已调整参数", "写入自动运行", "外部模型"].map((m) => (
          <button key={m} aria-pressed={mode === m} onClick={() => setMode(m)}>
            {m}
          </button>
        ))}
      </div>
      <p role="status">
        共 {selected.length} 项配置（
        {new Set(builtin.map((b) => b.plugin_id)).size} 种内置插件 ·{" "}
        {selected.length - builtin.length} 类外部模型）
      </p>
      {!selected.length && (
        <button
          onClick={() => {
            setQuery("");
            setMode("全部");
          }}
        >
          没有匹配项，清除筛选
        </button>
      )}
      {rows.map(({ label, items }) => (
        <section key={label}>
          <h3>
            {label} · {items.length}
          </h3>
          {items.map((b) => {
            const p = plugins.get(b.plugin_id);
            const fields = "parameters" in b ? b.parameters : [];
            const changed = fields.filter((f) => f.origin === "预设指定");
            const deps = Object.entries(b.dependencies);
            return (
              <article
                key={b.name}
                id={"binding-" + b.name}
                data-binding={b.name}
                className="mp-row"
              >
                <div>
                  <Implementation binding={b} />{" "}
                  <strong title="配置实例名">{b.name}</strong>
                </div>
                <small>
                  {p?.name ?? "宿主外部模型"}
                  {processors.includes(b.name) &&
                    (eager.includes(b.name)
                      ? " · 写入自动运行"
                      : " · 按需触发")}
                </small>
                <div>
                  {p?.description ??
                    (
                      {
                        model: "生成模型，用于画像、演化与经验整理。",
                        ranker: "外部重排器；未注入时自动回退至 budget.rank。",
                        embedding: "嵌入模型，用于向量索引和查询编码。",
                      } as Record<string, string>
                    )[b.name]}
                </div>
                {deps.length > 0 && (
                  <div className="mp-deps">
                    协作组件：
                    {deps.map(([role, dep]) => (
                      <span key={role}>
                        {role} →{" "}
                        {(Array.isArray(dep) ? dep : [dep]).map((name) => (
                          <a key={name} href={"#binding-" + name}>
                            {name}
                          </a>
                        ))}
                      </span>
                    ))}
                  </div>
                )}
                {changed.map((f) => (
                  <div key={f.name}>
                    <code>
                      {f.name} = {JSON.stringify(f.value)}
                    </code>
                  </div>
                ))}
                {fields.length > 0 && (
                  <details
                    open={Boolean(
                      needle && fields.some((f) => f.name.includes(needle)),
                    )}
                  >
                    <summary>全部参数（{fields.length}）</summary>
                    {fields.map((f) => (
                      <div key={f.name}>
                        <small>{f.origin}</small>{" "}
                        <code>
                          {f.name} = {JSON.stringify(f.value)}
                        </code>
                      </div>
                    ))}
                  </details>
                )}
              </article>
            );
          })}
        </section>
      ))}
    </section>
  );
}

export const PresetBindings = PresetInventory;

export function LayerPaths({ paths }: { paths: string[][] }) {
  return (
    <figure className="mp-map mp-paths">
      <figcaption>记忆分层 · 从左到右读依据和产物</figcaption>
      {paths.map(([label, ...steps]) => (
        <div className="mp-band" key={label}>
          <strong>{label}</strong>
          <div>
            {steps.map((step, i) => (
              <span key={step}>
                {i > 0 && <i aria-hidden="true">→</i>}
                {step}
              </span>
            ))}
          </div>
        </div>
      ))}
    </figure>
  );
}

export function PresetFlow({ steps }: { steps: [string, string][] }) {
  return (
    <ol className="mp-flow">
      {steps.map(([name, text]) => (
        <li key={name}>
          <strong>{name}</strong>
          <div>{text}</div>
        </li>
      ))}
    </ol>
  );
}
