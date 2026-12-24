import { useState } from "react";
import { withBase } from "@rspress/core/runtime";
import catalog from "./memory-catalog.json";
import "./memory-preset.css";

const modules = [
  ["请求与召回", "recall routing"],
  ["形成与整理", "processor reviewer curator"],
  ["事实与行动", "facts resolver action_recorder feedback"],
  ["检索与交付", "retriever chunker fusion composer ranker excerpt overflow"],
  ["存储与来源", "source storage vectors"],
  ["宿主注入", "host"],
];

interface ArchStage {
  id: string;
  title: string;
  subtitle: string;
  column: "write" | "read" | "store" | "host";
  bindings: string[];
}

const STAGES: ArchStage[] = [
  {
    id: "ingest",
    title: "1. 来源校验与登记",
    subtitle: "接收带版本 Source，按连接策略校验留存",
    column: "write",
    bindings: ["source"],
  },
  {
    id: "form",
    title: "2. 记忆形成处理器",
    subtitle: "消费变更生成经历、画像、演化与经验",
    column: "write",
    bindings: [
      "profile",
      "statements",
      "episodes",
      "episode",
      "evolution",
      "changes",
      "skills",
      "outcomes",
      "lessons",
      "lesson",
    ],
  },
  {
    id: "facts-act",
    title: "3. 事实冲突与执行轨迹",
    subtitle: "事实消解、行动轨迹与执行反馈记录",
    column: "write",
    bindings: ["resolver", "facts", "actions", "feedback"],
  },
  {
    id: "route-retrieve",
    title: "1. 路由与多通道检索",
    subtitle: "词法检索 + 向量检索，按查询自适应路由",
    column: "read",
    bindings: ["recall", "routing", "search", "vector"],
  },
  {
    id: "fuse-rank",
    title: "2. 融合、截窗与重排",
    subtitle: "RRF 合并名次，按需截取原文窗并重排",
    column: "read",
    bindings: ["fusion", "ranker", "query_window", "long_source"],
  },
  {
    id: "compose",
    title: "3. 预算组装与交付",
    subtitle: "核算字符/条数预算并复核最新有效证据",
    column: "read",
    bindings: ["composer"],
  },
  {
    id: "storage",
    title: "语义库与全文索引",
    subtitle: "维护版本关系、变更日志、消费偏移与 FTS",
    column: "store",
    bindings: ["store"],
  },
  {
    id: "vector-store",
    title: "滑窗分块与向量索引",
    subtitle: "切分长文本并维护分块向量检索",
    column: "store",
    bindings: ["chunker", "vectors"],
  },
  {
    id: "host",
    title: "宿主注入模型",
    subtitle: "由应用提供生成、嵌入与重排服务实现",
    column: "host",
    bindings: ["model", "embedding", "ranker"],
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

function FlowArrow({ label }: { label?: string }) {
  return (
    <div className="mp-arrow" aria-hidden="true">
      <svg viewBox="0 0 24 24" width="18" height="18" fill="none">
        <path
          d="M12 3v16m0 0-5-5m5 5 5-5"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
      {label && <span>{label}</span>}
    </div>
  );
}

export function PresetArchitecture({ slug }: { slug: string }) {
  const { bindings, version, processors, eager } = profile(slug);
  const byName = new Map(bindings.map((b) => [b.name, b]));
  const hostBindings = bindings.filter((b) => b.plugin_id.startsWith("host."));
  const unique = new Set(
    bindings.filter((b) => plugins.has(b.plugin_id)).map((b) => b.plugin_id),
  );

  const resolveStage = (stage: ArchStage) =>
    stage.bindings
      .map((name) => byName.get(name))
      .filter((b): b is Binding => {
        if (!b) return false;
        if (stage.id === "host") return b.plugin_id.startsWith("host.");
        return true;
      });

  const [selectedStage, setSelectedStage] = useState<string>("route-retrieve");
  const activeStage = STAGES.find((s) => s.id === selectedStage) ?? STAGES[0];
  const activeBindings = resolveStage(activeStage);

  const writeStages = STAGES.filter((s) => s.column === "write");
  const readStages = STAGES.filter((s) => s.column === "read");
  const storeStages = STAGES.filter((s) => s.column === "store");
  const hostStage = STAGES.find((s) => s.id === "host")!;

  const renderCard = (stage: ArchStage) => {
    const items = resolveStage(stage);
    const enabled = items.length > 0;
    const hasEager = items.some((b) => eager.includes(b.name));
    return (
      <button
        type="button"
        key={stage.id}
        className="mp-stage-card"
        data-stage={stage.id}
        data-enabled={enabled}
        data-selected={activeStage.id === stage.id}
        aria-pressed={activeStage.id === stage.id}
        onClick={() => setSelectedStage(stage.id)}
      >
        <div className="mp-stage-head">
          <strong>{stage.title}</strong>
          <span className="mp-pill">
            {enabled
              ? hasEager
                ? `${items.length} 绑定 · 含即时`
                : `${items.length} 绑定`
              : "未启用"}
          </span>
        </div>
        <small>{stage.subtitle}</small>
        {enabled && (
          <div className="mp-chips">
            {items.slice(0, 6).map((b) => (
              <code
                key={b.name}
                className={eager.includes(b.name) ? "is-eager" : undefined}
              >
                {b.name}
                {eager.includes(b.name) ? "★" : ""}
              </code>
            ))}
            {items.length > 6 && <code>+{items.length - 6}</code>}
          </div>
        )}
      </button>
    );
  };

  return (
    <figure className="mp-diagram" data-profile={slug}>
      <figcaption>
        <span>架构流向图</span>
        <b>
          v{version} · {bindings.length} 个绑定 · {unique.size} 种内置插件 ·{" "}
          {hostBindings.length} 个宿主依赖
        </b>
      </figcaption>
      <div className="mp-canvas">
        <div className="mp-top-box">
          <strong>MemoryEngine（核心守门层）</strong>
          <small>
            统一校验 ReadScope / AccessContext 权限、来源版本条件与证据链有效性
          </small>
        </div>

        <div className="mp-split-arrows" aria-hidden="true">
          <div className="mp-branch-label">
            <span>observe 写入与形成 ↓</span>
          </div>
          <div className="mp-branch-label">
            <span>recall 召回与交付 ↓</span>
          </div>
        </div>

        <div className="mp-lanes">
          <div className="mp-lane mp-lane-write">
            <div className="mp-lane-title">
              写入路径（Write &amp; Formation）
            </div>
            {writeStages.map((stage, i) => (
              <div key={stage.id}>
                {i > 0 && <FlowArrow />}
                {renderCard(stage)}
              </div>
            ))}
          </div>
          <div className="mp-lane mp-lane-read">
            <div className="mp-lane-title">
              召回路径（Recall &amp; Delivery）
            </div>
            {readStages.map((stage, i) => (
              <div key={stage.id}>
                {i > 0 && <FlowArrow />}
                {renderCard(stage)}
              </div>
            ))}
          </div>
        </div>

        <FlowArrow label="落盘版本与偏移 / 读取检索索引" />

        <div className="mp-store-band">
          <div className="mp-lane-title">存储与索引层</div>
          <div className="mp-two-col">{storeStages.map(renderCard)}</div>
        </div>

        <div className="mp-host-band">
          <div className="mp-lane-title">
            外部模型注入（虚线边界，由宿主提供）
          </div>
          {renderCard(hostStage)}
        </div>
      </div>

      <div className="mp-inspector" aria-live="polite">
        <div className="mp-inspector-head">
          <strong>阶段详情：{activeStage.title}</strong>
          <small>{activeStage.subtitle}</small>
        </div>
        {activeBindings.length === 0 ? (
          <p className="mp-empty">
            当前预设未启用这一阶段。需要该能力时可切换到更完整的预设或自行绑定插件。
          </p>
        ) : (
          <div className="mp-inspector-list">
            {activeBindings.map((b) => {
              const p = plugins.get(b.plugin_id);
              const deps = dependencies(b);
              const opts = Object.entries(b.options);
              return (
                <div key={b.name} className="mp-inspector-item">
                  <div className="mp-inspector-row">
                    <b>
                      <a href={"#binding-" + b.name}>{b.name}</a>
                    </b>
                    <span>→</span>
                    <Implementation binding={b} />
                    {processors.includes(b.name) && (
                      <span className="mp-tag">
                        {eager.includes(b.name) ? "写入即时执行" : "按需运行"}
                      </span>
                    )}
                  </div>
                  <div className="mp-inspector-desc">
                    {p?.description ??
                      "宿主提供的外部服务实现；预设只声明接口位，不包含地址或凭据。"}
                  </div>
                  {deps.length > 0 && (
                    <small>直接依赖：{deps.join("、")}</small>
                  )}
                  {opts.length > 0 && (
                    <div className="mp-inspector-opts">
                      {opts.map(([k, v]) => (
                        <code key={k}>
                          {k}={JSON.stringify(v)}
                        </code>
                      ))}
                    </div>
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
        if (mode === "宿主依赖" && p) return false;
        if (mode === "即时处理" && !eager.includes(b.name)) return false;
        if (mode === "预设指定参数" && !Object.keys(b.options).length)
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
        查找插件或参数
        <input
          type="search"
          placeholder="例如：画像、vector.search、overlap"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
      </label>
      <div role="group" aria-label="绑定筛选">
        {["全部", "预设指定参数", "即时处理", "宿主依赖"].map((m) => (
          <button key={m} aria-pressed={mode === m} onClick={() => setMode(m)}>
            {m}
          </button>
        ))}
      </div>
      <p role="status">
        {selected.length} 个绑定 ·{" "}
        {new Set(builtin.map((b) => b.plugin_id)).size} 种内置插件 ·{" "}
        {selected.length - builtin.length} 个宿主依赖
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
                  <Implementation binding={b} /> <strong>{b.name}</strong>
                </div>
                <small>
                  {p?.name ?? "宿主提供"}
                  {processors.includes(b.name) &&
                    (eager.includes(b.name) ? " · 即时处理" : " · 按需运行")}
                </small>
                <div>
                  {p?.description ??
                    (
                      {
                        model: "生成模型，用于画像、演化与经验整理。",
                        ranker: "宿主重排器；不注入时改用 budget.rank。",
                        embedding: "嵌入模型，用于向量索引和查询编码。",
                      } as Record<string, string>
                    )[b.name]}
                </div>
                {deps.length > 0 && (
                  <div className="mp-deps">
                    依赖：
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
