import { parse } from "smol-toml";

const NL = String.fromCharCode(10);

export type PresetId =
  | "default"
  | "recommended"
  | "advanced"
  | "qwen38-27b"
  | "unified_v2";
export type SpaceMode = "workspace" | "session" | "shared";
export type ConnectionRole = "model" | "embedding" | "reranker";
export type StorageMode = "sqlite" | "memory";
export type VectorBackend = "sqlite" | "memory" | "qdrant" | "milvus" | "http";
export type ExternalVectorProvider = "qdrant" | "milvus" | "http";
export type DbConnectionRole = "vector_db" | "remote_http";

export interface HostMemorySettings {
  enabled?: boolean;
  storage_root?: string;
  storage_mode?: StorageMode;
  sqlite_path?: string;
  vector_backend?: VectorBackend;
  vector_sqlite_path?: string;
  max_chunks_per_ref?: number;
  default_space_mode?: SpaceMode;
  auto_observe?: boolean;
  auto_recall?: boolean;
  allow_agent_tools?: boolean;
  mount_in_sandbox?: boolean;
}

export interface MemoryEngineSettings {
  preset?: PresetId;
  budget_chars?: number;
  limit?: number;
  excerpt?: boolean;
  chunk_size?: number;
  chunk_overlap?: number;
  formation_enabled?: boolean;
  eager_processors?: string[];
  unified_v2_passage_filter?: boolean;
  unified_v2_session_cohesion?: boolean;
  unified_v2_retained_neighbor_percent?: number;
  enabled_plugins?: string[];
  disabled_plugins?: string[];
}

export interface MemoryConfig {
  host?: {
    memory?: HostMemorySettings;
  };
  memory?: MemoryEngineSettings;
}

export interface ConnectionSummary {
  role: ConnectionRole;
  base_url: string;
  model: string;
  path?: string;
  dimension?: number;
  max_tokens?: number;
  has_api_key: boolean;
}

export interface ConnectionDraft {
  role: ConnectionRole;
  base_url: string;
  model: string;
  api_key?: string;
  path?: string;
  dimension?: number;
  max_tokens?: number;
}

export interface DbConnectionSummary {
  role: DbConnectionRole;
  provider?: ExternalVectorProvider | "best_memory_http";
  base_url: string;
  collection?: string;
  db_name?: string;
  dimension?: number;
  tenant_id?: string;
  has_api_key: boolean;
}

export interface DbConnectionDraft {
  role: DbConnectionRole;
  provider?: ExternalVectorProvider | "best_memory_http";
  base_url: string;
  collection?: string;
  db_name?: string;
  dimension?: number;
  tenant_id?: string;
  api_key?: string;
}

export interface DbRuntimeStatus {
  storageMode: StorageMode;
  sqlitePath: string;
  sqliteBytes: number;
  versionRows: number;
  lexicalRows: number;
  vectorBackend: VectorBackend;
  vectorActive: boolean;
  vectorTarget: string;
  vectorBytes: number;
  vectorChunks: number;
  embeddingConfigured: boolean;
  maxChunksPerRef: number;
}

export interface ScopeSummary {
  id: string;
  label: string;
  kind: "global" | "workspace" | "session";
}

export interface MemoryStats {
  spaceId: string;
  tenantId: string;
  sources: number;
  memories: number;
  facts: number;
  episodes: number;
  pluginCount: number;
  activePreset: PresetId;
  storageRoot: string;
  layerContractsOk: boolean;
  layerContractsSummary: string;
  db?: DbRuntimeStatus;
}

export interface RecallEvidenceItem {
  id: string;
  kind: "source" | "memory";
  layer: string;
  title: string;
  speaker: string;
  subject: string;
  score: number;
  text: string;
  occurredAt?: string | null;
  version: string | number;
  deliveryMode?: "always_on" | "index_only" | "per_turn" | "pull_only" | "hidden";
  deliverySource?: "manual" | "auto" | "layer_default";
  deliveryReason?: string;
}

export interface PluginInventoryItem {
  pluginId: string;
  port: string;
  portName: string;
  group: string;
  title: string;
  description: string;
  tier: string;
  requires: string[];
  optional: string[];
  enabled: boolean;
  source: "preset" | "user" | "disabled" | "inactive";
  bindings: string[];
  toggleable: boolean;
}

export interface MemorySnapshot {
  scope: string;
  revision: string;
  scopes: ScopeSummary[];
  draft: MemoryConfig;
  effective: Required<{
    host: { memory: Required<HostMemorySettings> };
    memory: Required<MemoryEngineSettings>;
  }>;
  toml: string;
  connections: Record<ConnectionRole, ConnectionSummary | null>;
  dbConnections?: Record<DbConnectionRole, DbConnectionSummary | null>;
  stats: MemoryStats;
  plugins: PluginInventoryItem[];
  pluginGroups: string[];
  configPath: string;
  ownerCanManageConnections: boolean;
  recentDiagnostics: string[];
}

export interface ViewFileEntry {
  name: string;
  path: string;
  type: "directory" | "file";
  description?: string;
  synthetic?: boolean;
}

export interface ViewListResult {
  path: string;
  parent: string | null;
  entries: ViewFileEntry[];
  activeViewPlugins: string[];
}

export interface ViewReadResult {
  path: string;
  content: string;
  bytes: number;
}

export type StorageRecordStatus = "active" | "superseded" | "withdrawn";

export interface StorageEntry {
  name: string;
  path: string;
  type: "directory" | "file";
  category: "root" | "record" | "physical";
  description?: string;
  status?: StorageRecordStatus;
  bytes?: number;
  modifiedAt?: string;
  count?: number;
  spaceId?: string;
}

export interface StorageListResult {
  path: string;
  parent: string | null;
  storageRoot: string;
  sqlitePath: string;
  includeAllSpaces: boolean;
  entries: StorageEntry[];
  truncated?: boolean;
  totalCount?: number;
}

export interface StorageLinkedRef {
  kind: "source" | "memory";
  id: string;
  version: string | number;
  connectionId?: string;
  layer?: string;
  status?: StorageRecordStatus;
  storagePath?: string;
  snippet?: string;
}

export interface StorageSourceSelectorDetail {
  sourceId: string;
  version: string;
  startChar: number;
  endChar: number;
  excerpt?: string;
}

export interface StorageRecordDetail {
  recordKind: "source" | "memory";
  status: StorageRecordStatus;
  tenantId: string;
  spaceId: string;
  id: string;
  version: string | number;
  seq: number;
  layer: string;
  title: string;
  speaker: string;
  subject: string;
  connectionId?: string;
  occurredAt?: string | null;
  recordedAt?: string | null;
  effectiveFrom?: string | null;
  effectiveUntil?: string | null;
  withdrawn: boolean;
  indexed: boolean;
  fileKey?: string;
  contentHash?: string;
  bodyFilePath?: string;
  claims: {
    predicate: string;
    value: unknown;
    qualifiers?: Record<string, unknown>;
  }[];
  sources: StorageLinkedRef[];
  parents: StorageLinkedRef[];
  sourceSelectors: StorageSourceSelectorDetail[];
  locator?: Record<string, unknown>;
  useRestrictions?: unknown[];
  canWithdraw: boolean;
}

export interface StorageReadResult {
  path: string;
  kind: "record" | "physical" | "database";
  diskPath?: string;
  bytes: number;
  modifiedAt?: string;
  content: string;
  rawJson?: string;
  record?: StorageRecordDetail;
  referencedBy?: StorageLinkedRef[];
}

export interface AiContextPreview {
  scope: string;
  preset: PresetId;
  enabled: boolean;
  autoRecall: boolean;
  autoObserve: boolean;
  queryUsed: string | null;
  systemPromptText: string;
  recalledCount: number;
  activeViewPlugins: string[];
  tools: { name: string; description: string }[];
  rootIndexMarkdown: string;
}

export interface MemoryRequest {
  op:
    | "snapshot"
    | "save"
    | "reset"
    | "preview"
    | "save_connection"
    | "delete_connection"
    | "test_connection"
    | "save_db_connection"
    | "delete_db_connection"
    | "test_db_connection"
    | "sync_vectors"
    | "rebuild_vectors"
    | "test_recall"
    | "observe_manual"
    | "run_processor"
    | "list_memories"
    | "withdraw_memory"
    | "set_delivery_mode"
    | "run_dreaming"
    | "release"
    | "view/list"
    | "view/read"
    | "storage/list"
    | "storage/read"
    | "ai/preview"
    | "session/info";
  scope: string;
  revision?: string;
  text?: string;
  payload?: string;
}

export type MemoryHostClient = (req: MemoryRequest) => Promise<any>;

export const DEFAULT_HOST_MEMORY: Required<HostMemorySettings> = {
  enabled: true,
  storage_root: "~/.best-memory/dsh/store",
  storage_mode: "sqlite",
  sqlite_path: "",
  vector_backend: "sqlite",
  vector_sqlite_path: "",
  max_chunks_per_ref: 64,
  default_space_mode: "workspace",
  auto_observe: true,
  auto_recall: true,
  allow_agent_tools: true,
  mount_in_sandbox: true,
};

export const DEFAULT_MEMORY_ENGINE: Required<MemoryEngineSettings> = {
  preset: "default",
  budget_chars: 8000,
  limit: 12,
  excerpt: true,
  chunk_size: 800,
  chunk_overlap: 160,
  formation_enabled: true,
  eager_processors: ["episodes"],
  unified_v2_passage_filter: true,
  unified_v2_session_cohesion: true,
  unified_v2_retained_neighbor_percent: 85,
  enabled_plugins: [],
  disabled_plugins: [],
};

export const PRESET_META: Record<
  PresetId,
  { title: string; summary: string; patch: Partial<MemoryEngineSettings> }
> = {
  default: {
    title: "离线全文 (Default)",
    summary: "零外部模型依赖，本地 SQLite FTS/BM25 词法召回与版本化证据链。",
    patch: {
      preset: "default",
      budget_chars: 8000,
      limit: 12,
      excerpt: true,
      formation_enabled: true,
      eager_processors: ["episodes"],
    },
  },
  recommended: {
    title: "混合检索 (Recommended)",
    summary: "BM25 + 向量通道 + RRF 融合，需要配置 Embedding 连接。",
    patch: {
      preset: "recommended",
      budget_chars: 12000,
      limit: 16,
      excerpt: true,
      chunk_size: 800,
      chunk_overlap: 160,
      formation_enabled: true,
      eager_processors: ["episodes"],
    },
  },
  advanced: {
    title: "高级演化 (Advanced)",
    summary: "启用 LLM 画像提取、事实演化、事件提炼与重排，需要模型连接。",
    patch: {
      preset: "advanced",
      budget_chars: 24000,
      limit: 24,
      excerpt: true,
      chunk_size: 800,
      chunk_overlap: 160,
      formation_enabled: true,
      eager_processors: ["profile", "episodes"],
    },
  },
  "qwen38-27b": {
    title: "Qwen38-27B 官方评估预设 (qwen38-27b@2.0.1)",
    summary:
      "对齐 Python 官方 qwen38-27b@2.0.1：LLM 画像与事件提炼 + 四层对话组装链 + 长文档 Cross-Encoder 精排（p75≥140）。",
    patch: {
      preset: "qwen38-27b",
      budget_chars: 48000,
      limit: 32,
      excerpt: true,
      chunk_size: 800,
      chunk_overlap: 160,
      formation_enabled: true,
      eager_processors: ["profile", "episodes"],
      unified_v2_passage_filter: true,
      unified_v2_session_cohesion: true,
      unified_v2_retained_neighbor_percent: 85,
    },
  },
  unified_v2: {
    title: "统一候选 v2 (Unified v2)",
    summary:
      "跨基准统一方案：长文档片段精排 + 来源投影 + 会话聚合 + 相邻轮次补全 + LLM 提炼。",
    patch: {
      preset: "unified_v2",
      budget_chars: 48000,
      limit: 32,
      excerpt: true,
      chunk_size: 800,
      chunk_overlap: 160,
      formation_enabled: true,
      eager_processors: ["profile", "episodes"],
      unified_v2_passage_filter: true,
      unified_v2_session_cohesion: true,
      unified_v2_retained_neighbor_percent: 85,
    },
  },
};

export function mergeConfigs(
  ...layers: readonly (MemoryConfig | undefined)[]
): MemorySnapshot["effective"] {
  const hostMem: Required<HostMemorySettings> = { ...DEFAULT_HOST_MEMORY };
  const mem: Required<MemoryEngineSettings> = {
    ...DEFAULT_MEMORY_ENGINE,
    eager_processors: [...DEFAULT_MEMORY_ENGINE.eager_processors],
    enabled_plugins: [...DEFAULT_MEMORY_ENGINE.enabled_plugins],
    disabled_plugins: [...DEFAULT_MEMORY_ENGINE.disabled_plugins],
  };
  for (const layer of layers) {
    if (!layer) continue;
    if (layer.host?.memory) {
      Object.assign(hostMem, cleanDefined(layer.host.memory));
    }
    if (layer.memory) {
      Object.assign(mem, cleanDefined(layer.memory));
      if (Array.isArray(layer.memory.eager_processors)) {
        mem.eager_processors = [...layer.memory.eager_processors];
      }
      if (Array.isArray(layer.memory.enabled_plugins)) {
        mem.enabled_plugins = [...layer.memory.enabled_plugins];
      }
      if (Array.isArray(layer.memory.disabled_plugins)) {
        mem.disabled_plugins = [...layer.memory.disabled_plugins];
      }
    }
  }
  return { host: { memory: hostMem }, memory: mem };
}

function cleanDefined<T extends object>(obj: T): Partial<T> {
  const out: Partial<T> = {};
  for (const [k, v] of Object.entries(obj)) {
    if (v !== undefined) (out as Record<string, unknown>)[k] = v;
  }
  return out;
}

export function validateConfig(cfg: MemoryConfig, scope: string): string[] {
  const errs: string[] = [];
  if (scope !== "global" && cfg.host?.memory) {
    const keys = Object.keys(cleanDefined(cfg.host.memory));
    if (keys.length) {
      errs.push("仅「全局默认」作用域可配置 [host.memory] 字段");
    }
  }
  const hm = cfg.host?.memory;
  if (hm) {
    if (
      hm.default_space_mode !== undefined &&
      !["workspace", "session", "shared"].includes(hm.default_space_mode)
    ) {
      errs.push("default_space_mode 必须为 workspace / session / shared");
    }
    if (
      hm.storage_mode !== undefined &&
      !["sqlite", "memory"].includes(hm.storage_mode)
    ) {
      errs.push("storage_mode 必须为 sqlite / memory");
    }
    if (
      hm.vector_backend !== undefined &&
      !["sqlite", "memory", "qdrant", "milvus", "http"].includes(
        hm.vector_backend,
      )
    ) {
      errs.push("vector_backend 必须为 sqlite / memory / qdrant / milvus / http");
    }
    if (
      hm.max_chunks_per_ref !== undefined &&
      (!Number.isSafeInteger(hm.max_chunks_per_ref) ||
        hm.max_chunks_per_ref < 1 ||
        hm.max_chunks_per_ref > 1024)
    ) {
      errs.push("max_chunks_per_ref 必须在 1 到 1024 之间");
    }
  }
  const m = cfg.memory;
  if (m) {
    if (
      m.preset !== undefined &&
      ![
        "default",
        "recommended",
        "advanced",
        "qwen38-27b",
        "unified_v2",
      ].includes(m.preset)
    ) {
      errs.push(
        "preset 必须为 default / recommended / advanced / qwen38-27b / unified_v2",
      );
    }
    if (
      m.budget_chars !== undefined &&
      (!Number.isSafeInteger(m.budget_chars) ||
        m.budget_chars < 512 ||
        m.budget_chars > 200000)
    ) {
      errs.push("budget_chars 必须在 512 到 200000 之间");
    }
    if (
      m.limit !== undefined &&
      (!Number.isSafeInteger(m.limit) || m.limit < 1 || m.limit > 100)
    ) {
      errs.push("limit 必须在 1 到 100 之间");
    }
    if (
      m.chunk_size !== undefined &&
      (!Number.isSafeInteger(m.chunk_size) ||
        m.chunk_size < 128 ||
        m.chunk_size > 16000)
    ) {
      errs.push("chunk_size 必须在 128 到 16000 之间");
    }
    if (
      m.chunk_overlap !== undefined &&
      (!Number.isSafeInteger(m.chunk_overlap) ||
        m.chunk_overlap < 0 ||
        m.chunk_overlap >= (m.chunk_size ?? DEFAULT_MEMORY_ENGINE.chunk_size))
    ) {
      errs.push("chunk_overlap 必须是非负整数且小于 chunk_size");
    }
    if (
      m.unified_v2_retained_neighbor_percent !== undefined &&
      (!Number.isSafeInteger(m.unified_v2_retained_neighbor_percent) ||
        m.unified_v2_retained_neighbor_percent < 0 ||
        m.unified_v2_retained_neighbor_percent > 100)
    ) {
      errs.push("unified_v2_retained_neighbor_percent 必须在 0 到 100 之间");
    }
    for (const key of ["enabled_plugins", "disabled_plugins"] as const) {
      const list = m[key];
      if (
        list !== undefined &&
        (!Array.isArray(list) ||
          list.some((x) => typeof x !== "string" || !x.trim()))
      ) {
        errs.push(`${key} 必须是非空字符串数组`);
      }
    }
  }
  return errs;
}

function tomlValue(v: unknown): string {
  if (typeof v === "string") return JSON.stringify(v);
  if (typeof v === "boolean" || typeof v === "number") return String(v);
  if (Array.isArray(v)) return "[" + v.map(tomlValue).join(", ") + "]";
  return JSON.stringify(v);
}

export function serializeToml(cfg: MemoryConfig, includeHost = true): string {
  const lines: string[] = [];
  if (includeHost && cfg.host?.memory) {
    const entries = Object.entries(cleanDefined(cfg.host.memory));
    if (entries.length) {
      lines.push("[host.memory]");
      for (const [k, v] of entries) lines.push(`${k} = ${tomlValue(v)}`);
      lines.push("");
    }
  }
  if (cfg.memory) {
    const entries = Object.entries(cleanDefined(cfg.memory));
    if (entries.length) {
      lines.push("[memory]");
      for (const [k, v] of entries) lines.push(`${k} = ${tomlValue(v)}`);
      lines.push("");
    }
  }
  return lines.join(NL).trim() + (lines.length ? NL : "");
}

export function decodeToml(text: string): MemoryConfig {
  if (!text.trim()) return {};
  const raw = parse(text) as Record<string, unknown>;
  const allowedTop = new Set(["host", "memory"]);
  for (const k of Object.keys(raw)) {
    if (!allowedTop.has(k)) throw Error(`未知顶级配置段: ${k}`);
  }
  const out: MemoryConfig = {};
  if (raw.host && typeof raw.host === "object" && !Array.isArray(raw.host)) {
    const h = raw.host as Record<string, unknown>;
    if (h.memory && typeof h.memory === "object" && !Array.isArray(h.memory)) {
      out.host = { memory: { ...(h.memory as HostMemorySettings) } };
    }
  }
  if (
    raw.memory &&
    typeof raw.memory === "object" &&
    !Array.isArray(raw.memory)
  ) {
    out.memory = { ...(raw.memory as MemoryEngineSettings) };
  }
  return out;
}
