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
            return (
              <article key={b.name} data-binding={b.name}>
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
                <a
                  href={withBase(
                    "/memory/presets/" + slug + "#binding-" + b.name,
                  )}
                >
                  查看绑定依赖 →
                </a>
              </article>
            );
          })}
        </section>
      ))}
    </section>
  );
}

export function PresetArchitecture({ slug }: { slug: string }) {
  const { bindings, version, processors, eager } = profile(slug);
  const [focus, setFocus] = useState("recall");
  const current = bindings.find((b) => b.name === focus) ?? bindings[0];
  const inputs = dependencies(current);
  const consumers = bindings
    .filter((b) => dependencies(b).includes(current.name))
    .map((b) => b.name);
  const host = bindings.filter((b) => b.plugin_id.startsWith("host.")).length;
  const unique = new Set(
    bindings.filter((b) => plugins.has(b.plugin_id)).map((b) => b.plugin_id),
  );
  const buckets = groupBindings(bindings);
  if (buckets.flatMap((b) => b.items).length !== bindings.length)
    throw Error("Update preset module map: " + slug);
  function node(name: string) {
    return (
      <button
        type="button"
        key={name}
        onClick={() => setFocus(name)}
        aria-pressed={current.name === name}
        data-related={inputs.includes(name) || consumers.includes(name)}
      >
        {name}
        {eager.includes(name) ? " · 即时" : ""}
      </button>
    );
  }
  return (
    <figure className="mp-map" data-profile={slug}>
      <figcaption>
        v{version} · {bindings.length} 个绑定 · {unique.size} 种内置插件 ·{" "}
        {host} 个宿主依赖
      </figcaption>
      <div className="mp-engine">
        BestMemory → MemoryEngine <small>请求授权 · 版本与依赖校验</small>
      </div>
      {buckets
        .filter((b) => b.items.length)
        .map(({ label, items }) => (
          <div key={label} className="mp-band">
            <strong>{label}</strong>
            <div>{items.map((b) => node(b.name))}</div>
          </div>
        ))}
      <div className="mp-focus" aria-live="polite">
        <b>{current.name}</b> → <Implementation binding={current} />
        <div>
          {plugins.get(current.plugin_id)?.description ??
            "由应用提供实现，预设不包含服务地址或凭据。"}
        </div>
        {processors.includes(current.name) && (
          <div>
            {eager.includes(current.name)
              ? "默认等待发布时即时处理。"
              : "已登记；默认写入不会即时调用。"}
          </div>
        )}
        <div>直接依赖：{inputs.join("、") || "无具名依赖"}</div>
        <div>引用它的绑定：{consumers.join("、") || "无其他绑定直接引用"}</div>
      </div>
    </figure>
  );
}

export function PresetBindings({ slug }: { slug: string }) {
  const { bindings, eager, processors } = profile(slug);
  return (
    <div className="mp-bindings">
      {bindings.map((b) => (
        <div key={b.name} className="mp-row" id={"binding-" + b.name}>
          <div>
            <strong>{b.name}</strong> <Implementation binding={b} />
          </div>
          {processors.includes(b.name) && (
            <b>{eager.includes(b.name) ? "即时处理" : "按需运行"}</b>
          )}
          {Object.entries(b.dependencies).map(([role, dep]) => (
            <div key={role}>
              {role} →{" "}
              {(Array.isArray(dep) ? dep : [dep]).map((name) => (
                <a key={name} href={"#binding-" + name}>
                  {name}{" "}
                </a>
              ))}
            </div>
          ))}
          {Object.entries(b.options).map(([k, v]) => (
            <div key={k}>
              {k} = <code>{JSON.stringify(v)}</code>
            </div>
          ))}
        </div>
      ))}
    </div>
  );
}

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
