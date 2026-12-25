import { useState } from "react";
import { withBase } from "@rspress/core/runtime";
import catalog from "./memory-catalog.json";
import "./memory-preset.css";

interface FeatureBlock {
  id: string;
  title: string;
  desc: string;
  /** Which profile binding names power this capability */
  bindings?: string[];
  /** Static capability note when it is an engine/ecosystem capability */
  builtinNote?: string;
  /** Optional adapter examples shown as sub-tags */
  adapters?: string[];
  /** Corresponding semantic card id in PresetInventory */
  cardId?: string;
  /** Core Python/TS abstract interfaces for contracts mode & overview */
  contracts?: string[];
  /** Registry ports related to this capability (used to count built-in plugins in overview mode) */
  ports?: string[];
  /** Deep-dive doc link for overview & contracts modes */
  docHref?: string;
  docLabel?: string;
}

interface ArchTier {
  id: string;
  tag: string;
  title: string;
  subtitle: string;
  tone: "app" | "plugin" | "engine" | "infra";
  groups?: {
    label: string;
    tone?: "source" | "storage" | "model";
    blocks: FeatureBlock[];
  }[];
  columns?: boolean;
  blocks?: FeatureBlock[];
}

interface SemanticCardDef {
  id: string;
  section:
    "数据源与存储" | "记忆形成与知识管理" | "召回、排序与交付" | "外部模型服务";
  title: string;
  summary: string;
  bindings: string[];
  hostOnly?: boolean;
  builtinOnly?: boolean;
}

const PARAM_LABELS: Record<string, string> = {
  project_matches: "仅交付命中片段（关闭则返回整源）",
  query_timeout_seconds: "向量查询超时（秒）",
  max_chars: "单块最大字符数",
  overlap: "相邻分块重叠字符数",
  coverage: "均衡来源覆盖",
  coverage_exempt_layers: "免计覆盖的记忆层",
  connection_id: "生效来源连接",
  speaker: "提取目标说话人",
  predicates: "提取的画像谓词",
  transitions: "来源层 → 目标层映射",
  outcome_claim: "执行结果判定谓词",
  failure_layer: "失败经验归类层",
};

const SEMANTIC_CARDS: SemanticCardDef[] = [
  {
    id: "source",
    section: "数据源与存储",
    title: "内联消息源",
    summary: "直接接入对话消息与业务事件，在授权空间内按版本回读原文。",
    bindings: ["source"],
  },
  {
    id: "store",
    section: "数据源与存储",
    title: "语义库与全文索引",
    summary: "管理来源版本、派生记忆依赖、消费游标及 SQLite FTS5 全文检索。",
    bindings: ["store"],
  },
  {
    id: "vector-store",
    section: "数据源与存储",
    title: "滑窗分块与向量索引",
    summary: "将长正文按固定窗口与重叠切块，构建并查询余弦向量索引。",
    bindings: ["chunker", "vectors"],
  },
  {
    id: "profile",
    section: "记忆形成与知识管理",
    title: "用户画像提取",
    summary: "从用户自述中提取带原文依据的偏好、状态、关系和目标陈述。",
    bindings: ["statements", "profile"],
  },
  {
    id: "episodes",
    section: "记忆形成与知识管理",
    title: "对话经历提取",
    summary: "将原始观察整理为带版本和说话人的可独立召回经历记录。",
    bindings: ["episode", "episodes"],
  },
  {
    id: "evolution",
    section: "记忆形成与知识管理",
    title: "用户偏好演化",
    summary: "关联前后两条自述的变化关系，保留原话而不覆盖旧事实。",
    bindings: ["changes", "evolution"],
  },
  {
    id: "facts",
    section: "记忆形成与知识管理",
    title: "事实冲突消解与读取",
    summary: "依据显式更正边与业务有效期还原当前可信事实。",
    bindings: ["resolver", "facts"],
  },
  {
    id: "actions-feedback",
    section: "记忆形成与知识管理",
    title: "行动轨迹与反馈记录",
    summary: "记录已完成工具交互与执行反馈，为经验提炼提供可追溯依据。",
    bindings: ["actions", "feedback"],
  },
  {
    id: "skills",
    section: "记忆形成与知识管理",
    title: "反馈提炼技能与警示",
    summary:
      "从执行反馈和轨迹提炼可复用技能（skill），失败案例归入警示（caution）。",
    bindings: ["outcomes", "skills"],
  },
  {
    id: "lessons",
    section: "记忆形成与知识管理",
    title: "执行轨迹经验总结",
    summary: "每次执行最多提炼一条独立假设，严格区分成功做法与失败教训。",
    bindings: ["lesson", "lessons"],
  },
  {
    id: "recall-routing",
    section: "召回、排序与交付",
    title: "召回总编排与自适应路由",
    summary: "协调多通道检索与重排；引号精确查找命中时可跳过向量检索节省延迟。",
    bindings: ["recall", "routing"],
  },
  {
    id: "lexical",
    section: "召回、排序与交付",
    title: "词法检索",
    summary: "基于 BM25 或 SQLite FTS5 按关键词快速匹配候选记忆与原话。",
    bindings: ["search"],
  },
  {
    id: "vector",
    section: "召回、排序与交付",
    title: "向量语义检索",
    summary: "用分块向量检索授权空间，补足同义改写与跨表达召回。",
    bindings: ["vector"],
  },
  {
    id: "fusion",
    section: "召回、排序与交付",
    title: "多路排名融合（RRF）",
    summary: "按各通道首次名次计算倒数排名分数并累加，合并词法与向量候选。",
    bindings: ["fusion"],
  },
  {
    id: "ranker-builtin",
    section: "召回、排序与交付",
    title: "内置预算排序",
    summary: "按融合得分与字符预算筛选去重后的候选证据，无需外部重排模型。",
    bindings: ["ranker"],
    builtinOnly: true,
  },
  {
    id: "excerpt",
    section: "召回、排序与交付",
    title: "超长原文智能截窗",
    summary: "当单条原文超出交付预算时，自动定位覆盖低频查询词的精确窗口。",
    bindings: ["long_source", "query_window"],
  },
  {
    id: "composer",
    section: "召回、排序与交付",
    title: "预算与覆盖组装",
    summary: "在字符和条数上限内平衡来源覆盖与格式开销，生成最终交付上下文。",
    bindings: ["composer"],
  },
  {
    id: "host-model",
    section: "外部模型服务",
    title: "生成模型（LLM）",
    summary: "由应用宿主注入，负责画像提取、偏好演化与执行经验总结。",
    bindings: ["model"],
    hostOnly: true,
  },
  {
    id: "host-embedding",
    section: "外部模型服务",
    title: "向量嵌入模型（Embedding）",
    summary: "由应用宿主注入，负责长文本分块编码与在线查询向量化。",
    bindings: ["embedding"],
    hostOnly: true,
  },
  {
    id: "host-ranker",
    section: "外部模型服务",
    title: "外部重排模型（Reranker）",
    summary: "由应用宿主按需注入；未提供时自动回退为内置预算排序 budget.rank。",
    bindings: ["ranker"],
    hostOnly: true,
  },
];

const SECTION_ORDER: SemanticCardDef["section"][] = [
  "记忆形成与知识管理",
  "召回、排序与交付",
  "数据源与存储",
  "外部模型服务",
];

const ARCHITECTURE_TIERS: ArchTier[] = [
  {
    id: "app",
    tag: "应用与视图",
    title: "应用消费层",
    subtitle: "应用通过 SDK / HTTP 读写记忆，或以只读目录交付给 Agent 与沙箱",
    tone: "app",
    blocks: [
      {
        id: "app-sdk",
        title: "SDK 与 HTTP 服务",
        desc: "observe 写入来源、recall 召回证据、read_evidence 精确回读",
        builtinNote:
          "Python 与 TypeScript 原生独立运行，可选挂载 ASGI / Node HTTP 服务；服务端逐请求解析 Bearer 凭据并计算权限。",
        adapters: ["Python SDK", "TypeScript SDK", "HTTP API"],
        contracts: ["BestMemory", "AccessResolver"],
        docHref: "/memory/api",
        docLabel: "查看双语言 API 与 HTTP 接入",
      },
      {
        id: "app-views",
        title: "视图层与沙箱交付",
        desc: "按身份投影只读目录树，无缝挂载进 BestVFS 与 BestSandbox",
        builtinNote:
          "宿主通过 ViewStrategy 生成 ViewPlan，按请求打开 MemoryView；支持合并多空间目录、渲染动态 index.md 与规则上下文注入。",
        adapters: ["MemoryView", "BestVFS", "BestSandbox"],
        contracts: ["ViewStrategy", "DirectoryProvider", "IndexRenderer"],
        ports: ["view", "directory", "merge", "conflicts", "renderer"],
        docHref: "/memory/views",
        docLabel: "查看视图层与权限演示",
      },
    ],
  },
  {
    id: "plugins",
    tag: "插件策略",
    title: "开放插件策略层",
    subtitle: "按职责分层组合多种插件：记忆形成、混合检索、重排与按预算交付",
    tone: "plugin",
    groups: [
      {
        label: "记忆形成与演化",
        blocks: [
          {
            id: "cap-episode",
            title: "经历与场景提取",
            desc: "将原始消息整理为可独立召回的 episode 与语义场景",
            bindings: ["episodes", "episode"],
            cardId: "episodes",
            contracts: ["SpaceProcessor", "Reviewer"],
            ports: ["processor", "reviewer"],
            docHref: "/memory/layers",
            docLabel: "查看记忆分层与证据链",
          },
          {
            id: "cap-profile",
            title: "用户画像提取",
            desc: "从合格自述中提取偏好、状态、关系与目标事实",
            bindings: ["profile", "statements"],
            cardId: "profile",
            contracts: ["BatchReviewer", "FactSubjectResolver"],
            ports: ["reviewer", "fact_subject"],
            docHref: "/memory/retrieval#formation",
            docLabel: "查看形成与事实更新",
          },
          {
            id: "cap-facts",
            title: "事实演化与消解",
            desc: "关联新旧自述变化、维护演化边并消解事实冲突",
            bindings: ["evolution", "changes", "resolver", "facts"],
            cardId: "evolution",
            contracts: ["Curator", "ConflictResolver"],
            ports: ["curator", "resolver", "facts", "fact_question"],
            docHref: "/memory/layers#branches",
            docLabel: "查看事实与画像分支",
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
            cardId: "skills",
            contracts: ["FeedbackRecorder", "ExecutionMemory", "Curator"],
            ports: ["action_recorder", "feedback", "execution_memory"],
            docHref: "/memory/layers#core",
            docLabel: "查看技能、轨迹与反馈",
          },
        ],
      },
      {
        label: "检索与融合",
        blocks: [
          {
            id: "cap-lexical",
            title: "词法检索",
            desc: "基于 FTS5 或 BM25 快速定位字面与术语命中",
            bindings: ["search"],
            cardId: "lexical",
            contracts: ["Retriever", "LexicalLocator"],
            ports: ["retriever", "locator"],
            docHref: "/memory/retrieval#ranking",
            docLabel: "查看多通道检索与融合",
          },
          {
            id: "cap-vector",
            title: "向量语义检索",
            desc: "按语义相似度检索分块向量，补足同义改写",
            bindings: ["vector"],
            cardId: "vector",
            contracts: ["Retriever", "VectorIndex"],
            ports: ["retriever", "vectors"],
            docHref: "/memory/retrieval#indexing",
            docLabel: "查看全文与向量索引",
          },
          {
            id: "cap-route-fuse",
            title: "路由、扩展与融合",
            desc: "编排召回管道、自适应跳过冗余通道并多路 RRF 融合",
            bindings: ["recall", "routing", "fusion"],
            cardId: "recall-routing",
            contracts: [
              "RecallStrategy",
              "RoutingPolicy",
              "CandidateFusion",
              "EvidenceExpander",
            ],
            ports: ["recall", "routing", "fusion", "expander", "planner"],
            docHref: "/memory/plugins",
            docLabel: "浏览检索与融合插件",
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
            cardId: "host-ranker",
            contracts: ["Ranker", "PairScorer"],
            ports: ["ranker", "scorer"],
            docHref: "/memory/extensions",
            docLabel: "自定义重排插件教程",
          },
          {
            id: "cap-excerpt",
            title: "片段筛选与截窗",
            desc: "过滤长文本冗余片段，超预算时定位精确命中窗口",
            bindings: ["query_window", "long_source"],
            cardId: "excerpt",
            contracts: ["PassageFilter", "SpanSelector", "ExcerptPolicy"],
            ports: ["passage_filter", "span_selector", "excerpt", "overflow"],
            docHref: "/memory/retrieval#ranking",
            docLabel: "查看选片与预算机制",
          },
          {
            id: "cap-compose",
            title: "预算组装与压缩",
            desc: "兼顾来源覆盖、条数、字符预算与树形摘要交付上下文",
            bindings: ["composer"],
            cardId: "composer",
            contracts: [
              "EvidenceComposer",
              "CompositionPolicy",
              "Consolidator",
            ],
            ports: ["composer", "composition_policy", "consolidator"],
            docHref: "/memory/plugins",
            docLabel: "查看全部组装器插件",
          },
        ],
      },
    ],
  },
  {
    id: "engine",
    tag: "核心守门",
    title: "核心引擎层（MemoryEngine）",
    subtitle:
      "位于上层策略与底层基础设施之间的权限、版本、依赖与生命周期守门层",
    tone: "engine",
    blocks: [
      {
        id: "engine-guard",
        title: "权限边界、版本控制与证据链复核",
        desc: "统一校验 ReadScope / AccessContext、乐观版本条件、撤回失效与消费游标",
        builtinNote:
          "任何检索、重排或组装插件都不能放大权限；RecallSession 在交付前统一复核当前版本、有效期、使用限制与父子证据链。",
        adapters: ["空间隔离", "版本校验", "撤回失效", "证据复核", "后台调度"],
        contracts: [
          "MemoryEngine",
          "RecallSession",
          "DependencyPolicy",
          "EligibilityPolicy",
          "SchedulerFactory",
        ],
        ports: ["dependency_policy", "eligibility", "scheduler"],
        docHref: "/memory/code",
        docLabel: "查看引擎源码与调用链",
      },
    ],
  },
  {
    id: "infra",
    tag: "底层三底座 · 平级并列",
    title: "数据源 · 存储索引 · 外部模型",
    subtitle: "三块底层基础设施互不上下依赖，由核心引擎与上层插件并行协调",
    tone: "infra",
    columns: true,
    groups: [
      {
        label: "数据源适配器（Source）",
        tone: "source",
        blocks: [
          {
            id: "src-inline",
            title: "内联消息源",
            desc: "直接写入对话消息与业务事件，按连接策略控制留存",
            bindings: ["source"],
            cardId: "source",
            contracts: ["SourceProvider"],
            ports: ["source"],
            docHref: "/memory/configuration",
            docLabel: "查看来源连接与留存策略",
          },
          {
            id: "src-external",
            title: "外部数据源适配器",
            desc: "通过 SourceProvider 对接飞书、数据库与实时 API",
            builtinNote:
              "支持自定义 SourceProvider / QueryableSourceProvider，可按请求回读精确版本或限制仅本次请求使用（request_only）。",
            adapters: ["飞书 / 对话流", "业务数据库", "文档库 / API"],
            contracts: ["SourceProvider", "QueryableSourceProvider"],
            docHref: "/memory/concepts#source",
            docLabel: "查看来源与提供方设计",
          },
        ],
      },
      {
        label: "存储与索引（Storage & Index）",
        tone: "storage",
        blocks: [
          {
            id: "store-semantic",
            title: "语义库与全文索引",
            desc: "维护版本、依赖边、消费偏移与 FTS5",
            bindings: ["store"],
            cardId: "store",
            contracts: ["SemanticStore"],
            ports: ["storage"],
            docHref: "/memory/code#storage",
            docLabel: "查看 SQLite 表结构",
          },
          {
            id: "store-vector",
            title: "分块与向量索引",
            desc: "切分长正文并维护增量分块向量",
            bindings: ["chunker", "vectors"],
            cardId: "vector-store",
            contracts: ["Chunker", "VectorIndex"],
            ports: ["chunker", "vectors"],
            docHref: "/memory/retrieval#indexing",
            docLabel: "查看分块与向量增量更新",
          },
          {
            id: "store-vfs",
            title: "不可变正文卷（BestVFS）",
            desc: "按 SHA-256 摘要存放派生正文",
            builtinNote:
              "指定 storage_root 时自动使用本地目录卷 bodies/；也可注入任意 BestVFS Volume（内存、目录或对象存储）。",
            adapters: ["MemoryVolume", "DirectoryVolume", "SHA-256 校验"],
            contracts: ["MemoryFileStore"],
            ports: ["files"],
            docHref: "/memory/vfs",
            docLabel: "查看 BestVFS 正文卷",
          },
        ],
      },
      {
        label: "外部模型服务（Host Models）",
        tone: "model",
        blocks: [
          {
            id: "src-models",
            title: "生成 / 嵌入 / 重排模型",
            desc: "由宿主按需注入算力服务，预设不含地址或凭据",
            bindings: ["model", "embedding", "ranker"],
            cardId: "host-model",
            contracts: ["Model", "EmbeddingModel", "Ranker"],
            ports: ["embedding"],
            docHref: "/memory/presets",
            docLabel: "查看模型依赖与选型",
          },
        ],
      },
    ],
  },
];

const SWITCH_OPTIONS: { id: string; label: string }[] = [
  { id: "overview", label: "全能力全景" },
  { id: "default", label: "default" },
  { id: "recommended", label: "recommended" },
  { id: "advanced-offline", label: "advanced 离线" },
  { id: "qwen38-27b", label: "qwen38-27b" },
];

const plugins = new Map(catalog.rows.map((row) => [row.id, row]));
const allPortsCount = new Set(catalog.rows.map((row) => row.port)).size;
const HOST_TITLES: Record<string, string> = {
  "host.model": "宿主生成模型",
  "host.embedding": "宿主嵌入模型",
  "host.ranker": "宿主重排模型",
};

function pluginDisplayName(id: string): string {
  return plugins.get(id)?.title ?? HOST_TITLES[id] ?? id;
}

function profile(slug: string) {
  const p = catalog.profiles.find((item) => item.slug === slug);
  if (!p) throw Error("Missing preset " + slug);
  return p;
}

type Binding = ReturnType<typeof profile>["bindings"][number];

function Implementation({ binding }: { binding: Binding }) {
  const plugin = plugins.get(binding.plugin_id);
  if (plugin) {
    return (
      <span className="mp-impl-ref">
        <a
          href={withBase("/memory/plugins/" + plugin.slug)}
          data-plugin-key={plugin.id}
          title={`插件 Key：${plugin.id}`}
        >
          {plugin.title}
        </a>
        <code className="mp-impl-key">{plugin.id}</code>
      </span>
    );
  }
  const hostTitle = HOST_TITLES[binding.plugin_id];
  return (
    <span className="mp-impl-ref">
      {hostTitle && <strong>{hostTitle}</strong>}
      <code className="mp-impl-key">{binding.plugin_id}</code>
    </span>
  );
}

function TierConnector({ label }: { label: string }) {
  return (
    <div className="mp-tier-connector" aria-hidden="true">
      <svg viewBox="0 0 24 22" width="16" height="16" fill="none">
        <path
          d="M12 2v18m0-18-4 4m4-4 4 4M12 20l-4-4m4 4 4-4"
          stroke="currentColor"
          strokeWidth="1.6"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
      <span>{label}</span>
    </div>
  );
}

export function MemoryArchitecture({
  slug,
  mode = "preset",
  switchable = false,
  defaultView,
}: {
  slug?: string;
  mode?: "preset" | "overview" | "contracts";
  switchable?: boolean;
  defaultView?: string;
}) {
  const initialView =
    defaultView ??
    (slug ? slug : mode === "contracts" ? "contracts" : "overview");
  const [view, setView] = useState<string>(initialView);

  const isContracts = mode === "contracts" && !switchable;
  const isOverview = view === "overview" || isContracts;
  const activeProfile = !isOverview ? profile(view) : null;

  const byName = new Map(
    (activeProfile?.bindings ?? []).map((b) => [b.name, b]),
  );
  const eager = activeProfile?.eager ?? [];
  const processors = activeProfile?.processors ?? [];
  const hostBindings = (activeProfile?.bindings ?? []).filter((b) =>
    b.plugin_id.startsWith("host."),
  );
  const uniquePlugins = new Set(
    (activeProfile?.bindings ?? [])
      .filter((b) => plugins.has(b.plugin_id))
      .map((b) => b.plugin_id),
  );

  const resolveBlockBindings = (block: FeatureBlock): Binding[] => {
    if (!activeProfile || !block.bindings) return [];
    return block.bindings
      .map((name) => byName.get(name))
      .filter((b): b is Binding => {
        if (!b) return false;
        if (block.id === "src-models") return b.plugin_id.startsWith("host.");
        return true;
      });
  };

  const resolvePortPlugins = (block: FeatureBlock) => {
    if (!block.ports?.length) return [];
    const set = new Set(block.ports);
    return catalog.rows.filter((r) => set.has(r.port));
  };

  const allBlocks = ARCHITECTURE_TIERS.flatMap((t) =>
    t.groups ? t.groups.flatMap((g) => g.blocks) : (t.blocks ?? []),
  );
  const defaultFocus = isContracts
    ? "cap-route-fuse"
    : (allBlocks.find(
        (b) => b.id === "cap-profile" && resolveBlockBindings(b).length > 0,
      )?.id ??
      allBlocks.find((b) => b.id === "cap-lexical")?.id ??
      allBlocks[0].id);

  const [selectedId, setSelectedId] = useState<string>(defaultFocus);
  const activeBlock =
    allBlocks.find((b) => b.id === selectedId) ?? allBlocks[0];
  const activeItems = resolveBlockBindings(activeBlock);
  const activePortPlugins = resolvePortPlugins(activeBlock);

  const renderBlock = (block: FeatureBlock) => {
    const items = resolveBlockBindings(block);
    const portPlugins = resolvePortPlugins(block);
    const isStatic = Boolean(block.builtinNote && !block.bindings);
    const enabled = isOverview || isStatic || items.length > 0;
    const isEager = !isOverview && items.some((b) => eager.includes(b.name));
    const selected = activeBlock.id === block.id;

    let chips: { text: string; isCode?: boolean }[] = [];
    if (isContracts) {
      chips = (block.contracts ?? block.adapters ?? [])
        .slice(0, 3)
        .map((text) => ({ text, isCode: Boolean(block.contracts) }));
    } else if (isOverview) {
      if (block.adapters) {
        chips = block.adapters.map((text) => ({ text }));
      } else if (portPlugins.length > 0) {
        chips = [
          ...portPlugins.slice(0, 2).map((p) => ({ text: p.title })),
          ...(portPlugins.length > 2
            ? [{ text: `共 ${portPlugins.length} 个插件` }]
            : []),
        ];
      }
    } else {
      const coreIds = [
        ...new Set(
          items
            .filter(
              (b) =>
                b.plugin_id !== "review.processor" &&
                b.plugin_id !== "curate.processor",
            )
            .map((b) => b.plugin_id),
        ),
      ];
      const displayIds =
        coreIds.length > 0
          ? coreIds
          : [...new Set(items.map((b) => b.plugin_id))];
      chips = block.adapters
        ? block.adapters.map((text) => ({ text }))
        : [
            ...displayIds
              .slice(0, 3)
              .map((id) => ({ text: pluginDisplayName(id) })),
            ...(displayIds.length > 3
              ? [{ text: `+${displayIds.length - 3}` }]
              : []),
          ];
    }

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
          {isContracts && portPlugins.length > 0 ? (
            <span className="mp-status is-count">
              {portPlugins.length} 实现
            </span>
          ) : isEager ? (
            <span className="mp-status is-auto">写入自动运行</span>
          ) : !enabled ? (
            <span className="mp-status is-off">未启用</span>
          ) : null}
        </div>
        <small>{block.desc}</small>
        {chips.length > 0 && (
          <div className="mp-chips">
            {chips.map((c) =>
              c.isCode ? (
                <code key={c.text}>{c.text}</code>
              ) : (
                <span key={c.text}>{c.text}</span>
              ),
            )}
          </div>
        )}
      </button>
    );
  };

  const connectors = [
    "按请求授权调用与只读目录投影",
    "校验权限、版本与证据链有效性",
    "并行协调三块平级底座：回读来源 · 读写存储索引 · 调用外部模型",
  ];

  const inspectorItems = activeItems.filter((b) => {
    if (
      b.plugin_id !== "review.processor" &&
      b.plugin_id !== "curate.processor"
    )
      return true;
    return activeItems.length === 1;
  });

  const captionBadge = isContracts
    ? "抽象接口分层图"
    : isOverview
      ? "BestMemory 四层全景架构（底层三底座平级）"
      : `${activeProfile!.title} · 分层架构图`;

  const captionMeta = isOverview
    ? `${catalog.rows.length} 个内置插件 · ${allPortsCount} 个扩展端口 · 5 套预设`
    : `v${activeProfile!.version} · ${uniquePlugins.size} 种内置插件 · ${hostBindings.length} 类外部模型`;

  return (
    <figure
      className="mp-diagram"
      data-profile={activeProfile ? activeProfile.slug : "all"}
      data-mode={isContracts ? "contracts" : isOverview ? "overview" : "preset"}
    >
      <figcaption className="mp-fig-header">
        <div className="mp-fig-title">
          <span className="mp-fig-eyebrow">{captionBadge}</span>
          <b>{captionMeta}</b>
        </div>
        {switchable && (
          <div
            className="mp-view-switch"
            role="group"
            aria-label="切换架构视图"
          >
            {SWITCH_OPTIONS.map((opt) => (
              <button
                key={opt.id}
                type="button"
                aria-pressed={view === opt.id}
                onClick={() => setView(opt.id)}
              >
                {opt.label}
              </button>
            ))}
          </div>
        )}
      </figcaption>

      <div className="mp-canvas">
        {ARCHITECTURE_TIERS.map((tier, idx) => (
          <div key={tier.id} className="mp-tier-wrap">
            {idx > 0 && <TierConnector label={connectors[idx - 1]} />}
            <section className="mp-tier" data-tone={tier.tone}>
              <header className="mp-tier-head">
                <a
                  className="mp-tier-badge"
                  href={withBase("/memory/architecture#tier-" + tier.id)}
                  title={`查看 ${tier.title} 职责与 API 说明`}
                >
                  {tier.tag}
                </a>
                <strong>{tier.title}</strong>
                <small>{tier.subtitle}</small>
                <a
                  className="mp-tier-api"
                  href={withBase("/memory/architecture#tier-" + tier.id)}
                >
                  本层 API ↗
                </a>
              </header>
              {tier.groups ? (
                <div
                  className={
                    tier.columns
                      ? "mp-subgroups mp-infra-columns"
                      : "mp-subgroups"
                  }
                >
                  {tier.groups.map((g) => (
                    <div
                      key={g.label}
                      className="mp-subgroup"
                      data-col-tone={g.tone}
                    >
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
          {isOverview && activeBlock.docHref && (
            <a className="mp-jump" href={withBase(activeBlock.docHref)}>
              {activeBlock.docLabel ?? "阅读专题文档"} →
            </a>
          )}
          {!isOverview &&
            activeProfile &&
            !switchable &&
            activeBlock.cardId &&
            activeItems.length > 0 && (
              <a className="mp-jump" href={"#cap-" + activeBlock.cardId}>
                查看参数详情 ↓
              </a>
            )}
          {!isOverview && activeProfile && switchable && (
            <a
              className="mp-jump"
              href={withBase("/memory/presets/" + activeProfile.slug)}
            >
              打开 {activeProfile.title} 完整详解 →
            </a>
          )}
        </div>

        {isOverview ? (
          <div className="mp-inspector-overview">
            {activeBlock.contracts && activeBlock.contracts.length > 0 && (
              <div className="mp-contract-bar">
                <span>核心接口：</span>
                {activeBlock.contracts.map((c) => (
                  <code key={c}>{c}</code>
                ))}
              </div>
            )}
            {activeBlock.builtinNote && (
              <p className="mp-empty">{activeBlock.builtinNote}</p>
            )}
            {activePortPlugins.length > 0 && (
              <div className="mp-overview-plugins">
                <small>
                  内置实现（共 {activePortPlugins.length}{" "}
                  个，点击查参数与源码）：
                </small>
                <div className="mp-overview-pills">
                  {activePortPlugins.slice(0, 10).map((p) => (
                    <a
                      key={p.id}
                      href={withBase("/memory/plugins/" + p.slug)}
                      className="mp-plugin-pill"
                      title={`插件 Key：${p.id}`}
                    >
                      <span>{p.title}</span>
                      <code className="mp-impl-key">{p.id}</code>
                    </a>
                  ))}
                  {activePortPlugins.length > 10 && (
                    <a
                      href={withBase("/memory/plugins")}
                      className="mp-plugin-pill is-more"
                    >
                      查看全部 {activePortPlugins.length} 个 →
                    </a>
                  )}
                </div>
              </div>
            )}
          </div>
        ) : activeBlock.builtinNote && activeItems.length === 0 ? (
          <p className="mp-empty">{activeBlock.builtinNote}</p>
        ) : activeItems.length === 0 ? (
          <p className="mp-empty">
            该功能在 {activeProfile!.title} 中未启用。可切换到更完整的预设（如{" "}
            <a href={withBase("/memory/presets/qwen38-27b")}>qwen38-27b</a>
            ）或在配置中显式加入对应插件。
          </p>
        ) : (
          <div className="mp-inspector-list">
            {inspectorItems.map((b) => {
              const p = plugins.get(b.plugin_id);
              const opts = Object.entries(b.options);
              const autoRun = activeItems.some((item) =>
                eager.includes(item.name),
              );
              const hasProc = activeItems.some((item) =>
                processors.includes(item.name),
              );
              return (
                <div key={b.name} className="mp-inspector-item">
                  <div className="mp-inspector-row">
                    <Implementation binding={b} />
                    <span className="mp-role-pill">
                      {p?.name ?? "外部模型接口"}
                    </span>
                    {hasProc && (
                      <span className="mp-tag">
                        {autoRun ? "写入自动运行" : "按需触发"}
                      </span>
                    )}
                  </div>
                  <div className="mp-inspector-desc">
                    {p?.description ??
                      "由宿主应用注入的外部模型实现，预设仅声明能力接口，不包含服务地址或凭据。"}
                  </div>
                  {opts.length > 0 && (
                    <div className="mp-inspector-opts">
                      {opts.map(([k, v]) => (
                        <code key={k}>
                          {PARAM_LABELS[k] ? `${PARAM_LABELS[k]} · ` : ""}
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

export function PresetArchitecture({ slug }: { slug: string }) {
  return <MemoryArchitecture slug={slug} mode="preset" />;
}

interface ResolvedCard {
  id: string;
  section: SemanticCardDef["section"];
  title: string;
  summary: string;
  items: Binding[];
  isHost: boolean;
  isEager: boolean;
  isProcessor: boolean;
  params: {
    pluginId: string;
    name: string;
    value: unknown;
    origin: string;
  }[];
}

function buildSemanticCards(
  bindings: Binding[],
  processors: string[],
  eager: string[],
): ResolvedCard[] {
  const byName = new Map(bindings.map((b) => [b.name, b]));
  const used = new Set<string>();
  const cards: ResolvedCard[] = [];

  for (const def of SEMANTIC_CARDS) {
    const matched = def.bindings
      .map((name) => byName.get(name))
      .filter((b): b is Binding => {
        if (!b) return false;
        const isHost = b.plugin_id.startsWith("host.");
        if (def.hostOnly && !isHost) return false;
        if (def.builtinOnly && isHost) return false;
        return true;
      });
    if (!matched.length) continue;
    for (const b of matched) used.add(b.name);
    const params = matched.flatMap((b) =>
      ("parameters" in b ? b.parameters : []).map((f) => ({
        pluginId: b.plugin_id,
        name: f.name,
        value: f.value,
        origin: f.origin,
      })),
    );
    cards.push({
      id: def.id,
      section: def.section,
      title: def.title,
      summary: def.summary,
      items: matched,
      isHost: matched.every((b) => b.plugin_id.startsWith("host.")),
      isEager: matched.some((b) => eager.includes(b.name)),
      isProcessor: matched.some((b) => processors.includes(b.name)),
      params,
    });
  }

  for (const b of bindings) {
    if (used.has(b.name)) continue;
    const p = plugins.get(b.plugin_id);
    const params = ("parameters" in b ? b.parameters : []).map((f) => ({
      pluginId: b.plugin_id,
      name: f.name,
      value: f.value,
      origin: f.origin,
    }));
    cards.push({
      id: b.name,
      section: b.plugin_id.startsWith("host.")
        ? "外部模型服务"
        : "召回、排序与交付",
      title: p?.name ?? b.name,
      summary: p?.description ?? "预设扩展组件。",
      items: [b],
      isHost: b.plugin_id.startsWith("host."),
      isEager: eager.includes(b.name),
      isProcessor: processors.includes(b.name),
      params,
    });
  }

  return cards;
}

export function PresetInventory({ slug }: { slug: string }) {
  const { bindings, processors, eager } = profile(slug);
  const [query, setQuery] = useState("");
  const [mode, setMode] = useState("全部");
  const needle = query.trim().toLowerCase();

  const allCards = buildSemanticCards(bindings, processors, eager);
  const filtered = allCards.filter((card) => {
    if (mode === "外部模型" && !card.isHost) return false;
    if (mode === "写入自动运行" && !card.isEager) return false;
    if (
      mode === "已调整参数" &&
      !card.params.some((f) => f.origin === "预设指定")
    )
      return false;
    if (!needle) return true;
    const haystack = [
      card.section,
      card.title,
      card.summary,
      ...card.items.flatMap((b) => [
        b.name,
        b.plugin_id,
        pluginDisplayName(b.plugin_id),
        plugins.get(b.plugin_id)?.name ?? "",
        plugins.get(b.plugin_id)?.description ?? "",
        plugins.get(b.plugin_id)?.trigger ?? "",
        ...(plugins.get(b.plugin_id)?.subscribes ?? []),
        ...(plugins.get(b.plugin_id)?.emits ?? []),
      ]),
      ...card.params.flatMap((f) => [f.name, PARAM_LABELS[f.name] ?? ""]),
    ]
      .join(" ")
      .toLowerCase();
    return haystack.includes(needle);
  });

  const sections = SECTION_ORDER.map((title) => ({
    title,
    cards: filtered.filter((c) => c.section === title),
  })).filter((s) => s.cards.length > 0);

  const uniquePlugins = new Set(
    filtered
      .flatMap((c) => c.items)
      .filter((b) => plugins.has(b.plugin_id))
      .map((b) => b.plugin_id),
  );
  const hostCount = filtered.filter((c) => c.isHost).length;

  return (
    <section className="mp-inventory">
      <div className="mp-toolbar">
        <label className="mp-search">
          <span>搜索功能、插件 ID 或参数名</span>
          <input
            type="search"
            placeholder="例如：画像、vector.search、overlap、query_timeout_seconds"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </label>
        <div role="group" aria-label="能力筛选" className="mp-filters">
          {["全部", "已调整参数", "写入自动运行", "外部模型"].map((m) => (
            <button
              key={m}
              aria-pressed={mode === m}
              onClick={() => setMode(m)}
            >
              {m}
            </button>
          ))}
        </div>
      </div>

      <p role="status" className="mp-summary-bar">
        显示 {filtered.length} 项能力（{uniquePlugins.size} 种内置插件
        {hostCount > 0 ? ` · ${hostCount} 类外部模型` : ""}）
      </p>

      {!filtered.length && (
        <button
          type="button"
          className="mp-reset-btn"
          onClick={() => {
            setQuery("");
            setMode("全部");
          }}
        >
          没有匹配项，清除筛选
        </button>
      )}

      {sections.map(({ title, cards }) => (
        <div key={title} className="mp-sec">
          <h3>
            {title} <span>{cards.length}</span>
          </h3>
          <div className="mp-cards">
            {cards.map((card) => {
              const changed = card.params.filter(
                (f) => f.origin === "预设指定",
              );
              const coreItems = card.items.filter(
                (b) =>
                  b.plugin_id !== "review.processor" &&
                  b.plugin_id !== "curate.processor",
              );
              const wrappers = card.items.filter(
                (b) =>
                  b.plugin_id === "review.processor" ||
                  b.plugin_id === "curate.processor",
              );
              const displayItems =
                coreItems.length > 0 ? coreItems : card.items;
              const cardSubscribes = [
                ...new Set(
                  card.items.flatMap(
                    (b) => plugins.get(b.plugin_id)?.subscribes ?? [],
                  ),
                ),
              ];
              const cardEmits = [
                ...new Set(
                  card.items.flatMap(
                    (b) => plugins.get(b.plugin_id)?.emits ?? [],
                  ),
                ),
              ];
              const primaryTrigger =
                plugins.get(displayItems[0]?.plugin_id)?.trigger ??
                (card.isHost
                  ? "由上层形成、检索或重排插件在需要模型推理时调用"
                  : "");
              const matchParam = Boolean(
                needle &&
                card.params.some((f) => f.name.toLowerCase().includes(needle)),
              );
              return (
                <article
                  key={card.id}
                  id={"cap-" + card.id}
                  data-card={card.id}
                  data-bindings={card.items.map((b) => b.name).join(",")}
                  className="mp-cap-card"
                >
                  <div className="mp-cap-head">
                    <strong>{card.title}</strong>
                    <div className="mp-cap-badges">
                      {card.isEager && (
                        <span className="mp-badge is-auto">写入自动运行</span>
                      )}
                      {!card.isEager && card.isProcessor && (
                        <span className="mp-badge">按需触发</span>
                      )}
                      {card.isHost && (
                        <span className="mp-badge is-host">宿主注入</span>
                      )}
                      {changed.length > 0 && (
                        <span className="mp-badge is-tuned">已调参数</span>
                      )}
                    </div>
                  </div>

                  <p className="mp-cap-desc">{card.summary}</p>

                  {(primaryTrigger ||
                    cardSubscribes.length > 0 ||
                    cardEmits.length > 0) && (
                    <div className="mp-cap-events">
                      {primaryTrigger && (
                        <div className="mp-cap-trigger">
                          <span>触发时机</span>
                          {primaryTrigger}
                        </div>
                      )}
                      {cardSubscribes.length > 0 && (
                        <div className="mp-cap-ev-row">
                          <span>订阅事件</span>
                          {cardSubscribes.map((e) => (
                            <code key={e}>{e}</code>
                          ))}
                        </div>
                      )}
                      {cardEmits.length > 0 && (
                        <div className="mp-cap-ev-row">
                          <span>发出通知</span>
                          {cardEmits.map((e) => (
                            <code key={e}>{e}</code>
                          ))}
                        </div>
                      )}
                    </div>
                  )}

                  <div className="mp-cap-plugins">
                    {displayItems.map((b) => (
                      <span key={b.name} className="mp-plugin-pill">
                        <Implementation binding={b} />
                      </span>
                    ))}
                    {wrappers.map((w) => (
                      <span
                        key={w.name}
                        className="mp-plugin-pill is-wrapper"
                        title="由该处理器驱动消费偏移与提交"
                      >
                        执行器：
                        <Implementation binding={w} />
                      </span>
                    ))}
                  </div>

                  {changed.length > 0 && (
                    <div className="mp-param-highlights">
                      {changed.map((f) => (
                        <div key={f.pluginId + f.name} className="mp-param-kv">
                          <span>{PARAM_LABELS[f.name] ?? f.name}</span>
                          <code>
                            {f.name} = {JSON.stringify(f.value)}
                          </code>
                        </div>
                      ))}
                    </div>
                  )}

                  {card.params.length > 0 && (
                    <details className="mp-param-details" open={matchParam}>
                      <summary>展开全部参数（{card.params.length}）</summary>
                      <table className="mp-param-table">
                        <thead>
                          <tr>
                            <th>参数</th>
                            <th>当前值</th>
                            <th>来源</th>
                          </tr>
                        </thead>
                        <tbody>
                          {card.params.map((f) => (
                            <tr
                              key={f.pluginId + "." + f.name}
                              data-origin={f.origin}
                            >
                              <td>
                                <code>{f.name}</code>
                              </td>
                              <td>
                                <code>{JSON.stringify(f.value)}</code>
                              </td>
                              <td>{f.origin}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </details>
                  )}
                </article>
              );
            })}
          </div>
        </div>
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
