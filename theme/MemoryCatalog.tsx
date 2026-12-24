import { useState } from "react";
import { withBase } from "@rspress/core/runtime";
import data from "./memory-catalog.json";
import "./memory-catalog.css";

const { rows, groups, profiles } = data;
const ports = [...new Set(rows.map((p) => p.port))].sort();
const byId = new Map(rows.map((p) => [p.id, p]));
const portName = (port: string) => rows.find((p) => p.port === port)?.name;
type Profile = (typeof profiles)[number];
type Binding = Profile["bindings"][number];

const HOST_TITLES: Record<string, string> = {
  "host.model": "宿主生成模型",
  "host.embedding": "宿主嵌入模型",
  "host.ranker": "宿主重排模型",
};

function PluginLink({ id, showKey = true }: { id: string; showKey?: boolean }) {
  const p = byId.get(id);
  if (p) {
    return (
      <span className="mc-plugin-ref">
        <a
          href={withBase("/memory/plugins/" + p.slug)}
          data-plugin-key={p.id}
          title={`插件 Key：${p.id}`}
        >
          {p.title}
        </a>
        {showKey && <code className="mc-key">{p.id}</code>}
      </span>
    );
  }
  const hostTitle = HOST_TITLES[id];
  return (
    <span className="mc-plugin-ref">
      {hostTitle && <strong>{hostTitle}</strong>}
      <code className="mc-key">{id}</code>
    </span>
  );
}

function GroupPicker({
  group,
  choose,
}: {
  group: string;
  choose: (value: string) => void;
}) {
  return (
    <div className="mc-groups" role="group" aria-label="插件模块">
      {groups.map((g) => (
        <button key={g} aria-pressed={g === group} onClick={() => choose(g)}>
          {g} <b>{rows.filter((p) => p.group === g).length}</b>
        </button>
      ))}
    </div>
  );
}

export function PluginOverview() {
  const [group, choose] = useState("召回与索引");
  const selected = rows.filter((p) => p.group === group);
  return (
    <section className="mc-box mc-overview">
      <strong>
        Python · {rows.length} 个内置插件 / {ports.length} 个端口
      </strong>
      <GroupPicker group={group} choose={choose} />
      {[...new Set(selected.map((p) => p.port))].map((port) => (
        <div key={port} className="mc-strip">
          <b>
            {portName(port)}
            <small>{port}</small>
          </b>
          <div>
            {selected
              .filter((p) => p.port === port)
              .map((p) => (
                <PluginLink key={p.id} id={p.id} showKey={false} />
              ))}
          </div>
        </div>
      ))}
      <a href={withBase("/memory/plugins")}>搜索所有插件、参数与预设 →</a>
    </section>
  );
}

function ProfileMenu({
  label,
  value,
  change,
  all,
}: {
  label: string;
  value: string;
  change: (v: string) => void;
  all?: boolean;
}) {
  return (
    <label>
      {label}
      <select value={value} onChange={(e) => change(e.target.value)}>
        {all && <option value="">全部预设与选配</option>}
        {profiles.map((p) => (
          <option key={p.title}>{p.title}</option>
        ))}
      </select>
    </label>
  );
}

export function PluginCatalog() {
  const [group, setGroup] = useState("");
  const [port, setPort] = useState("");
  const [preset, setPreset] = useState("");
  const [query, setQuery] = useState("");
  const profile = profiles.find((p) => p.title === preset);
  const needle = query.trim().toLowerCase();
  const visible = rows.filter(
    (p) =>
      (!group || group === p.group) &&
      (!port || p.port === port) &&
      (!profile || profile.bindings.some((b) => b.plugin_id === p.id)) &&
      [
        p.id,
        p.title,
        p.group,
        p.name,
        p.port,
        p.description,
        p.implementation,
        p.ts,
        p.tier,
        p.trigger,
        ...p.subscribes,
        ...p.emits,
        ...p.contracts.map((c) => c.name),
        ...p.fields,
        ...p.requires,
        ...p.optional,
      ]
        .join(" ")
        .toLowerCase()
        .includes(needle),
  );
  const sections = groups
    .map((title) => ({
      title,
      items: visible.filter((p) => p.group === title),
    }))
    .filter((section) => section.items.length);
  function choose(value: string) {
    setGroup(value);
    setPort("");
  }
  return (
    <section className="mc-box mc-catalog">
      <label>
        搜索插件名、Key、事件、实现类或参数
        <input
          type="search"
          value={query}
          placeholder="例如：向量检索、source.observed、vector.search、max_chars"
          onChange={(e) => setQuery(e.target.value)}
        />
      </label>
      <GroupPicker group={group} choose={(g) => choose(group === g ? "" : g)} />
      <div className="mc-controls">
        <label>
          扩展端口
          <select value={port} onChange={(e) => setPort(e.target.value)}>
            <option value="">全部端口</option>
            {ports
              .filter(
                (k) =>
                  !group || rows.some((p) => p.group === group && p.port === k),
              )
              .map((k) => (
                <option key={k} value={k}>
                  {portName(k)} · {k}
                </option>
              ))}
          </select>
        </label>
        <ProfileMenu label="已绑定到" value={preset} change={setPreset} all />
      </div>
      <div className="mc-count">
        <span role="status">
          显示 {visible.length} / {rows.length} 个插件 ·{" "}
          {new Set(visible.map((p) => p.port)).size} 个端口
        </span>
        <button
          onClick={() => {
            choose("");
            setPreset("");
            setQuery("");
          }}
        >
          清除筛选
        </button>
      </div>
      {!visible.length && <p>没有匹配项。试试清除预设或搜索插件 ID。</p>}
      <div className="mc-list" key={[group, port, preset, needle].join(":")}>
        {sections.map(({ title, items }) => (
          <details
            key={title}
            open={Boolean(group || port || preset || needle)}
          >
            <summary>
              {title} <small>{items.length} 个插件</small>
            </summary>
            {items.map((p) => {
              const bound = profiles.filter((v) =>
                v.bindings.some((b) => b.plugin_id === p.id),
              );
              return (
                <div className="mc-entry" key={p.id}>
                  <div className="mc-entry-head">
                    <PluginLink id={p.id} />
                    <small>
                      {p.tier} · {p.name} · {p.fields.length} 个参数
                    </small>
                  </div>
                  <div>{p.description}</div>
                  <small className="mc-hook">触发时机：{p.trigger}</small>
                  {(p.subscribes.length > 0 || p.emits.length > 0) && (
                    <div className="mc-events">
                      {p.subscribes.length > 0 && (
                        <span>
                          订阅：
                          {p.subscribes.map((e) => (
                            <code key={e}>{e}</code>
                          ))}
                        </span>
                      )}
                      {p.emits.length > 0 && (
                        <span>
                          发出：
                          {p.emits.map((e) => (
                            <code key={e}>{e}</code>
                          ))}
                        </span>
                      )}
                    </div>
                  )}
                  <small>
                    {p.contracts.map((c) => c.name).join(" / ") || p.port} →{" "}
                    {p.implementation}
                  </small>
                  <small>
                    {profile
                      ? profile.bindings
                          .filter((b) => b.plugin_id === p.id)
                          .map(
                            (b) =>
                              b.name +
                              (profile.eager.includes(b.name)
                                ? "（即时）"
                                : ""),
                          )
                          .join("、")
                      : bound.map((v) => v.title).join(" · ") || "选配"}
                  </small>
                </div>
              );
            })}
          </details>
        ))}
      </div>
    </section>
  );
}

export function PortMap() {
  const [group, choose] = useState("目录与视图");
  return (
    <section className="mc-box mc-ports">
      <strong>按职责选择模块，查看真实接口与实现</strong>
      <GroupPicker group={group} choose={choose} />
      {ports.map((port) => {
        const list = rows.filter((p) => p.group === group && p.port === port);
        if (!list.length) return null;
        const contracts = new Map(
          list.flatMap((p) => p.contracts.map((c) => [c.name, c] as const)),
        );
        return (
          <div className="mc-entry" key={port}>
            <div>
              <strong>
                {list[0].name} · {port}
              </strong>
              <small>{list.length} 个实现</small>
            </div>
            <div>{list[0].io}</div>
            {contracts.size ? (
              [...contracts.values()].map((c) => (
                <small key={c.name}>
                  <a href={c.url}>{c.name}</a> · {c.methods.join("、")}
                </small>
              ))
            ) : (
              <small>直接使用具体类，无抽象基类</small>
            )}
            {list.map((p) => (
              <div key={p.id}>
                <PluginLink id={p.id} /> → {p.implementation}
              </div>
            ))}
          </div>
        );
      })}
    </section>
  );
}

function BindingCell({
  binding,
  profile,
}: {
  binding?: Binding;
  profile: Profile;
}) {
  if (!binding) return <span>—</span>;
  const { dependencies, options, name, plugin_id } = binding;
  return (
    <div>
      <PluginLink id={plugin_id} />
      {profile.eager.includes(name) && <b> · 即时</b>}
      {(Object.keys(dependencies).length > 0 ||
        Object.keys(options).length > 0) && (
        <details>
          <summary>依赖与选项</summary>
          {Object.entries({ 依赖: dependencies, 选项: options }).map(
            ([label, values]) =>
              Object.keys(values).length > 0 && (
                <div key={label}>
                  <b>{label}</b>
                  {Object.entries(values).map(([k, v]) => (
                    <div key={k}>
                      {k}: {JSON.stringify(v)}
                    </div>
                  ))}
                </div>
              ),
          )}
        </details>
      )}
    </div>
  );
}

export function PresetCompare() {
  const [left, setLeft] = useState("default");
  const [right, setRight] = useState("qwen38-27b");
  const [onlyDiff, setOnlyDiff] = useState(true);
  const sides = [left, right].map((name) =>
    profiles.find((p) => p.title === name)!,
  );
  const names = [
    ...new Set(sides.flatMap((p) => p.bindings.map((b) => b.name))),
  ];
  const changes = names
    .map((name) => {
      const [a, b] = sides.map((p) =>
        p.bindings.find((binding) => binding.name === name),
      );
      const status = !a
        ? "新增"
        : !b
          ? "移除"
          : a.plugin_id !== b.plugin_id
            ? "替换"
            : JSON.stringify(a) !== JSON.stringify(b) ||
                sides[0].eager.includes(name) !== sides[1].eager.includes(name)
              ? "配置不同"
              : "相同";
      return { name, a, b, status };
    })
    .filter((row) => !onlyDiff || row.status !== "相同");
  return (
    <section className="mc-box mc-presets">
      <div className="mc-controls">
        <ProfileMenu label="基准预设" value={left} change={setLeft} />
        <ProfileMenu label="对比预设" value={right} change={setRight} />
        {sides.map((p, i) => (
          <div key={i}>
            <a href={withBase("/memory/presets/" + p.slug)}>架构图</a> · v
            {p.version} · {p.bindings.length} 个绑定
            <br />
            即时处理：{p.eager.join("、") || "无"}
          </div>
        ))}
      </div>
      <label>
        <input
          type="checkbox"
          checked={onlyDiff}
          onChange={(e) => setOnlyDiff(e.target.checked)}
        />{" "}
        只看变化
      </label>
      {!changes.length && <p>两侧的绑定、选项与即时处理列表相同。</p>}
      {changes.map(({ name, a, b, status }) => (
        <div key={name} className="mc-binding">
          <strong>
            {name} · {status}
          </strong>
          <BindingCell binding={a} profile={sides[0]} />
          <BindingCell binding={b} profile={sides[1]} />
        </div>
      ))}
    </section>
  );
}
