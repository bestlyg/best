import { useState } from "react";
import { withBase } from "@rspress/core/runtime";
import catalog from "./memory-catalog.json";
import "./memory-philosophy.css";

const PLUGIN_COUNT = catalog.rows.length;
const PORT_COUNT = new Set(catalog.rows.map((r) => r.port)).size;
const PRESET_COUNT = catalog.profiles.length;

const SOURCE_ADAPTERS = [
  {
    id: "feishu",
    name: "飞书 / IM 消息流",
    tag: "实时对话源",
    detail:
      "通过自定义 SourceProvider 对接飞书群聊、私聊与评论；消息编辑提交新版本，撤回消息自动触发派生记忆失效。",
    policy: "按会话空间隔离 · 保留原文或按需回读",
  },
  {
    id: "database",
    name: "业务数据库 / 工单表",
    tag: "结构化数据源",
    detail:
      "把订单、客户档案或工单表映射为带版本号的 Source；只暴露授权租户行记录，不向模型泄露底层连接串。",
    policy: "支持 request_only（仅本次请求可用，不落库）",
  },
  {
    id: "docs",
    name: "知识库 / 外部 API",
    tag: "文档与实时查询源",
    detail:
      "通过 QueryableSourceProvider 在召回时实时检索外部文档库，按精确版本号回读并与本地记忆共同融合重排。",
    policy: "每次使用前重验权限 · 源站更新不污染旧引用",
  },
];

const VIEW_ADAPTERS = [
  {
    id: "vfs",
    name: "只读目录树（BestVFS）",
    tag: "Agent 文件浏览",
    detail:
      "按当前请求身份实时投影 /profile、/episodes、/skills 目录与动态 index.md，直接交给文件工具或 BestSandbox。",
  },
  {
    id: "context",
    name: "预算化上下文注入",
    tag: "Prompt 直出",
    detail:
      "按字符与条数预算组装带原文出处的 Evidence 列表，或按 PERSISTENT / SESSION / REQUEST 优先级注入工作规则。",
  },
  {
    id: "api",
    name: "结构化证据 API",
    tag: "业务系统消费",
    detail:
      "通过 Python / TS SDK 或 HTTP 返回带精确版本、起止坐标与来源引用的结构化 Evidence，供前端高亮溯源。",
  },
];

const MEMORY_STAGES = [
  {
    id: "source",
    level: "L0 · 原始底座",
    title: "来源层（Source）",
    summary:
      "一切记忆的事实起点。原始消息、数据库记录或外部文档都以带版本号的来源登记，可直接参与词法与向量召回。",
    plugins: [
      "inline.source",
      "自定义 SourceProvider",
      "QueryableSourceProvider",
    ],
    output: "SourceRef（不可伪造的原始版本引用）",
  },
  {
    id: "episode",
    level: "L1 · 一级沉淀",
    title: "经历层（Episode）",
    summary:
      "将零散消息、会话片段整理为带时间与说话人的独立经历或语义场景，保留完整上下文语境。",
    plugins: [
      "episode.review",
      "window.processor",
      "semantic.window.processor",
    ],
    output: "episode / semantic_scene（绑定来源版本）",
  },
  {
    id: "knowledge",
    level: "L2 · 多态提炼",
    title: "知识与画像层（Knowledge）",
    summary:
      "同一层不局限于一种形态：可通过不同插件并存用户偏好画像、演化关系链、结构化事实与树形摘要。",
    plugins: [
      "profile.review",
      "profile.evolution",
      "fact.reader",
      "tree.consolidate",
    ],
    output: "fact / profile_evolution / summary（可追溯依据）",
  },
  {
    id: "skill",
    level: "L3 · 行动复用",
    title: "技能与警示层（Skill / Caution）",
    summary:
      "从真实工具轨迹和执行反馈中提炼可复用的操作方法，把失败案例单独沉淀为警示，避免重复踩坑。",
    plugins: [
      "evidence.curate",
      "action.lesson",
      "action.trace",
      "evidence.feedback",
    ],
    output: "skill / caution（严格区分成败回执）",
  },
];

const ITERATION_STEPS = [
  {
    step: "01",
    title: "固定架构护栏",
    badge: "不可突破",
    tone: "guard",
    detail:
      "四层接口契约、空间权限隔离、乐观版本校验、撤回传递失效与证据链溯源由 MemoryEngine 强制守护，AI 迭代不能破坏正确性底线。",
  },
  {
    step: "02",
    title: "开放插件与参数空间",
    badge: "零设限",
    tone: "free",
    detail:
      "48 个端口与全部参数完全开放。AI 可自由新增插件、替换形成/检索/融合/重排/组装链路、自由组合参数，不预设单一标准答案。",
  },
  {
    step: "03",
    title: "基准实测与消融验证",
    badge: "数据裁决",
    tone: "eval",
    detail:
      "在 LongMemEval-S、LoCoMo、PersonaMem-v2、FactCon、EventQA、ALFWorld、DBBench 等多类基准做同环境消融；负收益方案立即回退，拒绝基准特判与提示词作弊。",
  },
  {
    step: "04",
    title: "冻结为可复现 Preset",
    badge: "SOTA 沉淀",
    tone: "preset",
    detail:
      "经跨任务验证与独立留出集复核后，把最优插件组合与参数固化为带版本号与配置摘要的预设（如 qwen38-27b），一键复现并作为下轮起点。",
  },
];

const AUDIT_METRICS = [
  {
    value: "0 次",
    label: "核心引擎与契约改动",
    note: "engine / ports / models / events / runtime / storage",
    tone: "guard",
  },
  {
    value: "0 处",
    label: "基准硬编码 / 提示词拟合",
    note: "源码不含任何数据集名分支，不魔改官方答题提示词",
    tone: "guard",
  },
  {
    value: `${PLUGIN_COUNT} 个`,
    label: "可插拔内置插件",
    note: `覆盖 ${PORT_COUNT} 个扩展端口，参数显式校验并全开放`,
    tone: "free",
  },
  {
    value: "7+ 项",
    label: "单套统一配方正向泛化",
    note: "FactCon 262K 19%→94% · ALFWorld 62.5%→79.2%",
    tone: "preset",
  },
];

export function PhilosophyAtlas() {
  const [tab, setTab] = useState<"arch" | "memory" | "sota">("arch");
  const [srcId, setSrcId] = useState(SOURCE_ADAPTERS[0].id);
  const [viewId, setViewId] = useState(VIEW_ADAPTERS[0].id);
  const [stageId, setStageId] = useState(MEMORY_STAGES[2].id);

  const activeSource =
    SOURCE_ADAPTERS.find((s) => s.id === srcId) ?? SOURCE_ADAPTERS[0];
  const activeView =
    VIEW_ADAPTERS.find((v) => v.id === viewId) ?? VIEW_ADAPTERS[0];
  const activeStage =
    MEMORY_STAGES.find((s) => s.id === stageId) ?? MEMORY_STAGES[0];

  return (
    <section className="ph-atlas" aria-label="BestMemory 核心设计哲学交互图">
      <header className="ph-atlas-head">
        <div className="ph-atlas-title">
          <span className="ph-eyebrow">DESIGN PHILOSOPHY · 三维解耦模型</span>
          <strong>架构有边界，策略无上限</strong>
        </div>
        <div className="ph-tabs" role="tablist" aria-label="切换理念维度">
          <button
            type="button"
            role="tab"
            aria-selected={tab === "arch"}
            onClick={() => setTab("arch")}
          >
            01 架构分层 × 插件适配
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={tab === "memory"}
            onClick={() => setTab("memory")}
          >
            02 记忆语义跃迁
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={tab === "sota"}
            onClick={() => setTab("sota")}
          >
            03 AI 迭代冲击 SOTA
          </button>
        </div>
      </header>

      <div className="ph-atlas-body">
        {tab === "arch" && (
          <div className="ph-pane ph-arch-pane">
            <p className="ph-lead">
              从底层数据源到顶层视图，每一层都是可替换的插件边界。试着切换下方的
              <strong>底层数据源</strong>与<strong>顶层视图形态</strong>
              ，核心引擎无需重写一行代码：
            </p>
            <div className="ph-pipeline">
              <div className="ph-col ph-col-source">
                <span className="ph-col-tag">
                  数据源适配器（Source · 多源接入）
                </span>
                <div className="ph-pill-list">
                  {SOURCE_ADAPTERS.map((s) => (
                    <button
                      type="button"
                      key={s.id}
                      className="ph-pick"
                      aria-pressed={srcId === s.id}
                      onClick={() => setSrcId(s.id)}
                    >
                      <strong>{s.name}</strong>
                      <small>{s.tag}</small>
                    </button>
                  ))}
                </div>
                <div className="ph-detail-box">
                  <p>{activeSource.detail}</p>
                  <span>{activeSource.policy}</span>
                </div>
              </div>

              <div className="ph-col ph-col-core">
                <span className="ph-col-tag">
                  插件策略 · 核心守门 · 并列存储底座
                </span>
                <div className="ph-core-stack">
                  <div className="ph-core-card is-plugin">
                    <strong>开放插件策略层</strong>
                    <small>
                      {PLUGIN_COUNT} 个内置插件 · {PORT_COUNT} 个扩展端口
                    </small>
                    <p>
                      形成、检索、融合、重排、截窗、组装全部可插拔，参数全开放。
                    </p>
                  </div>
                  <div className="ph-core-card is-engine">
                    <strong>核心引擎守门层（MemoryEngine）</strong>
                    <small>不可绕过的正确性底线</small>
                    <p>
                      统一执行空间鉴权、乐观版本校验、撤回传递与交付前证据复核。
                    </p>
                  </div>
                  <div className="ph-core-card is-storage">
                    <strong>存储索引 &amp; 外部模型（与 Source 平级）</strong>
                    <small>互不依赖，由引擎统一协调</small>
                    <p>
                      SQLite 语义库、BestVFS 不可变正文卷、向量索引库与宿主
                      LLM/Embedding 并列协作。
                    </p>
                  </div>
                </div>
              </div>

              <div className="ph-col ph-col-view">
                <span className="ph-col-tag">
                  应用与视图层（View · 自由呈现）
                </span>
                <div className="ph-pill-list">
                  {VIEW_ADAPTERS.map((v) => (
                    <button
                      type="button"
                      key={v.id}
                      className="ph-pick"
                      aria-pressed={viewId === v.id}
                      onClick={() => setViewId(v.id)}
                    >
                      <strong>{v.name}</strong>
                      <small>{v.tag}</small>
                    </button>
                  ))}
                </div>
                <div className="ph-detail-box">
                  <p>{activeView.detail}</p>
                  <span>同一份底层记忆，按场景自由投影</span>
                </div>
              </div>
            </div>
          </div>
        )}

        {tab === "memory" && (
          <div className="ph-pane ph-memory-pane">
            <p className="ph-lead">
              除了代码分层，记忆内容本身也存在认知跃迁——但
              <strong>不是死板的固定单通道</strong>
              。同一语义层允许挂载多种插件，且高层永远锚定低层证据链：
            </p>
            <div className="ph-ladder">
              {MEMORY_STAGES.map((stage, i) => (
                <button
                  type="button"
                  key={stage.id}
                  className="ph-stage"
                  aria-pressed={stageId === stage.id}
                  onClick={() => setStageId(stage.id)}
                >
                  <span className="ph-stage-idx">
                    {String(i + 1).padStart(2, "0")} · {stage.level}
                  </span>
                  <strong>{stage.title}</strong>
                  <div className="ph-stage-tags">
                    {stage.plugins.slice(0, 2).map((p) => (
                      <code key={p}>{p}</code>
                    ))}
                    {stage.plugins.length > 2 && (
                      <span>+{stage.plugins.length - 2}</span>
                    )}
                  </div>
                </button>
              ))}
            </div>
            <div className="ph-stage-panel">
              <div className="ph-stage-panel-head">
                <strong>{activeStage.title}</strong>
                <span>产物：{activeStage.output}</span>
              </div>
              <p>{activeStage.summary}</p>
              <div className="ph-stage-plugins">
                <small>代表插件与能力形态：</small>
                <div>
                  {activeStage.plugins.map((p) => (
                    <code key={p}>{p}</code>
                  ))}
                </div>
              </div>
            </div>
          </div>
        )}

        {tab === "sota" && (
          <div className="ph-pane ph-sota-pane">
            <p className="ph-lead">
              全层插件化的最终目的，是让{" "}
              <strong>AI（Coding Agent / 自动研发循环）</strong>{" "}
              能在安全架构内自由搜索策略与参数组合，持续向目标模型（如{" "}
              <code>qwen38-27b</code>）的 <strong>SOTA</strong> 演进：
            </p>
            <div className="ph-loop-grid">
              {ITERATION_STEPS.map((item) => (
                <article
                  key={item.step}
                  className="ph-loop-card"
                  data-tone={item.tone}
                >
                  <div className="ph-loop-top">
                    <span className="ph-loop-step">{item.step}</span>
                    <span className="ph-loop-badge">{item.badge}</span>
                  </div>
                  <strong>{item.title}</strong>
                  <p>{item.detail}</p>
                </article>
              ))}
            </div>
            <div
              className="ph-audit-strip"
              aria-label="200+ 次 SOTA 迭代架构稳定性实证"
            >
              {AUDIT_METRICS.map((m) => (
                <div key={m.label} className="ph-audit-item" data-tone={m.tone}>
                  <strong>{m.value}</strong>
                  <span>{m.label}</span>
                  <small>{m.note}</small>
                </div>
              ))}
            </div>
            <div className="ph-sota-foot">
              <div>
                <strong>当前主战场：qwen38-27b 预设</strong>
                <small>
                  在统一四层架构内自由组合 {PLUGIN_COUNT}{" "}
                  个内置插件与全开放参数，已冻结 {PRESET_COUNT} 套开箱即用预设
                </small>
              </div>
              <div className="ph-sota-links">
                <a href={withBase("/memory/presets/qwen38-27b")}>
                  查看 qwen38-27b 配方 →
                </a>
                <a href={withBase("/memory/benchmarks#scores")}>
                  查看基准成绩 →
                </a>
              </div>
            </div>
          </div>
        )}
      </div>
    </section>
  );
}

export function PhilosophyPillars() {
  return (
    <section className="ph-pillars" aria-label="BestMemory 品牌核心理念">
      <div className="ph-pillars-head">
        <div>
          <span className="ph-eyebrow">CORE PHILOSOPHY</span>
          <h2>架构有边界，策略无上限</h2>
        </div>
        <a className="ph-pillars-more" href={withBase("/memory/philosophy")}>
          阅读完整设计理念 →
        </a>
      </div>
      <div className="ph-pillars-grid">
        <a href={withBase("/memory/philosophy#architecture-layers")}>
          <span className="ph-p-num">01</span>
          <h3>全层插件化适配</h3>
          <p>
            底层 Source 可自由接入飞书、数据库或 API；顶层 View
            可自由组织对外展示目录与上下文形态。
          </p>
        </a>
        <a href={withBase("/memory/philosophy#memory-evolution")}>
          <span className="ph-p-num">02</span>
          <h3>多态记忆语义跃迁</h3>
          <p>
            从原始来源沉淀为经历、多种知识插件形态与技能警示，每层保留完整版本与证据链追溯。
          </p>
        </a>
        <a href={withBase("/memory/philosophy#ai-sota-loop")}>
          <span className="ph-p-num">03</span>
          <h3>面向 AI 迭代冲击 SOTA</h3>
          <p>
            在清晰架构护栏内对插件组合与参数零设限，让 AI 自由搜索并沉淀出如{" "}
            <code>qwen38-27b</code> 的最优预设。
          </p>
        </a>
      </div>
    </section>
  );
}
