import { createHash, randomBytes } from "node:crypto";
import {
  existsSync,
  mkdirSync,
  readdirSync,
  readFileSync,
  statSync,
  unlinkSync,
  writeFileSync,
} from "node:fs";
import { homedir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { DatabaseSync } from "node:sqlite";
import {
  AccessContext,
  ActionExampleComposer,
  AdjacentSourceExpander,
  BestMemory,
  BudgetComposer,
  CrossEncoderPassageFilter,
  CrossEncoderRanker,
  FactCorrectionExpander,
  HttpPairScorer,
  HttpVectorIndex,
  InMemoryVectorIndex,
  LexicalRetriever,
  LinkedPassageFilter,
  LongSourcePassageFilter,
  MemoryRef,
  MemoryView,
  MemoryViewVolume,
  MilvusVectorIndex,
  ModelReviewer,
  OpenAIEmbeddingModel,
  OpenAIModel,
  ProfileReviewer,
  ProfileUpdateExpander,
  QdrantVectorIndex,
  QueryOverlapComposer,
  RecallPipeline,
  RecencyOrderComposer,
  RetainedNeighborComposer,
  ReviewProcessor,
  SessionCohesionComposer,
  SessionComposer,
  SourceLineageExpander,
  SourceProjectionComposer,
  SourceProjectionRanker,
  SourceRef,
  SpaceRef,
  VectorRetriever,
  VerbatimCoverageComposer,
  advancedConfig,
  assembleContext,
  builtinRegistry,
  clearDeliveryMode,
  createOpenAIClient,
  defaultConfig,
  DEFAULT_DELIVERY_POLICY,
  isSource,
  mergeDeliveryPolicy,
  qwen38Config,
  readFacts,
  recommendedConfig,
  resolveEffectiveDelivery,
  runDreamingConsolidation,
  setDeliveryMode,
  spaceKey,
  type DeliveryMode,
  type EmbeddingModel,
  type Evidence,
  type EvidenceComposer,
  type EvidenceExpander,
  type InjectionRule,
  type MemoryRecord,
  type Model,
  type PairScorer,
  type PassageFilter,
  type Retriever,
  type Source,
  type SpaceProcessor,
  type VectorIndex,
  SQLiteVectorIndex,
} from "best-memory";
import {
  decodeToml,
  mergeConfigs,
  serializeToml,
  validateConfig,
  type ConnectionDraft,
  type ConnectionRole,
  type ConnectionSummary,
  type DbConnectionDraft,
  type DbConnectionRole,
  type DbConnectionSummary,
  type DbRuntimeStatus,
  type ExternalVectorProvider,
  type MemoryConfig,
  type MemoryRequest,
  type MemorySnapshot,
  type PluginInventoryItem,
  type RecallEvidenceItem,
  type ScopeSummary,
  type StorageEntry,
  type StorageLinkedRef,
  type StorageListResult,
  type StorageMode,
  type StorageReadResult,
  type StorageRecordDetail,
  type StorageRecordStatus,
  type StorageSourceSelectorDetail,
  type VectorBackend,
  type ViewFileEntry,
  type ViewListResult,
  type ViewReadResult,
  type AiContextPreview,
} from "@best-memory/ui/model";
import { PLUGIN_GROUPS, PLUGIN_META } from "./plugin-meta.js";

export interface MemoryHostOptions {
  directory?: string;
  ownerKey?: string;
  allowConnectionManagement?: boolean;
  /** Optional deterministic SDK InjectionRules evaluated via MemoryView.resolveContext(). */
  injectionRules?: readonly InjectionRule[];
  /** Max ms to wait for an in-flight per-turn auto-recall during system-prompt/assemble (default 1500). */
  autoRecallAwaitMs?: number;
}

export interface MemorySandboxMountHandle {
  listDir(path: string): Promise<{ name: string; type: "directory" | "file" }[]>;
  read(path: string, maxBytes: number): Promise<Uint8Array>;
}

export interface MemorySandboxMountProvider {
  readonly mountPath: `/${string}`;
  openMount(target: {
    session: string;
    workspace?: string;
  }): Promise<MemorySandboxMountHandle | null>;
}

function notFoundError(message: string): Error & { code: string } {
  const err = new Error(message) as Error & { code: string };
  err.name = "VolumeFileNotFoundError";
  err.code = "ENOENT";
  return err;
}

function safeSourceFileName(sourceId: string, used: Set<string>): string {
  const raw = Array.from(sourceId, (ch) =>
    ch === "/" || ch.charCodeAt(0) === 92 || ch.charCodeAt(0) < 32 ? "_" : ch,
  ).join("").replace(/^[.]+/, "");
  const base = !raw || raw === "index" ? "src-" + (raw || "item") : raw;
  const trimmed = base.length > 96 ? base.slice(0, 87) + "-" + createHash("sha256").update(sourceId).digest("hex").slice(0, 8) : base;
  let candidate = `${trimmed}.md`;
  if (used.has(candidate) || candidate === "index.md") {
    const tag = createHash("sha256").update(sourceId).digest("hex").slice(0, 8);
    candidate = `${trimmed.slice(0, 87)}-${tag}.md`;
  }
  let n = 1;
  while (used.has(candidate) || candidate === "index.md") {
    candidate = `${trimmed.slice(0, 82)}-${n++}.md`;
  }
  used.add(candidate);
  return candidate;
}

interface StoredConnection {
  role: ConnectionRole;
  base_url: string;
  model: string;
  path?: string;
  dimension?: number;
  max_tokens?: number;
  secret_file?: string;
}

interface StoredDbConnection {
  role: DbConnectionRole;
  provider?: ExternalVectorProvider | "best_memory_http";
  base_url: string;
  collection?: string;
  db_name?: string;
  dimension?: number;
  tenant_id?: string;
  secret_file?: string;
}

interface StoredConnectionsFile {
  model?: StoredConnection;
  embedding?: StoredConnection;
  reranker?: StoredConnection;
  db_connections?: {
    vector_db?: StoredDbConnection;
    remote_http?: StoredDbConnection;
  };
}

interface RuntimeEntry {
  key: string;
  fingerprint: string;
  app: BestMemory;
  vectorIndex?: VectorIndex;
  preset: MemorySnapshot["effective"]["memory"]["preset"];
  storageRoot: string;
  storageMode: StorageMode;
  sqlitePath: string;
  vectorBackend: VectorBackend;
  vectorTarget: string;
  vectorActive: boolean;
  maxChunksPerRef: number;
  asyncProcessors: string[];
}

function expandHome(p: string): string {
  if (p === "~") return homedir();
  if (p.startsWith("~/")) return join(homedir(), p.slice(2));
  return resolve(p);
}

function hashId(value: string): string {
  return createHash("sha256").update(value).digest("hex").slice(0, 16);
}

function sha256(text: string): string {
  return createHash("sha256").update(text).digest("hex");
}

function ensurePrivateDir(dir: string) {
  mkdirSync(dir, { recursive: true, mode: 0o700 });
}

function defaultModelExtraBody(modelName: string): Record<string, unknown> | undefined {
  if (/qwen/i.test(modelName)) {
    return { chat_template_kwargs: { enable_thinking: false } };
  }
  return undefined;
}

export class MemoryHost {
  readonly baseDir: string;
  readonly secretsDir: string;
  readonly connectionsFile: string;
  readonly allowConnectionManagement: boolean;
  readonly #runtimes = new Map<string, RuntimeEntry>();
  readonly #knownScopes = new Map<string, ScopeSummary>();
  readonly #sessionWorkspaces = new Map<string, string>();
  readonly #sessionTurnCache = new Map<
    string,
    { query: string; hits: Evidence[]; text: string; updatedAt: number }
  >();
  readonly #inFlightRecall = new Map<string, Promise<void>>();
  readonly #assembledContextCache = new Map<string, string>();
  readonly #diagnostics: string[] = [];

  constructor(
    readonly options: MemoryHostOptions = {},
    readonly listExtraScopes?: () => ScopeSummary[],
    readonly resolveSessionWorkspace?: (sessionId: string) => string | undefined,
    readonly isSessionSandboxed?: (sessionId: string) => Promise<boolean>,
  ) {
    const owner = options.ownerKey
      ? hashId(options.ownerKey)
      : "default";
    this.baseDir = options.directory
      ? expandHome(options.directory)
      : join(homedir(), ".best-memory", "dsh", owner === "default" ? "" : owner);
    this.secretsDir = join(this.baseDir, "secrets");
    this.connectionsFile = join(this.baseDir, "connections.json");
    this.allowConnectionManagement = options.allowConnectionManagement ?? true;
    ensurePrivateDir(this.baseDir);
    ensurePrivateDir(this.secretsDir);
  }

  recordDiagnostic(line: string) {
    this.#diagnostics.unshift(`${new Date().toISOString()} ${line}`);
    if (this.#diagnostics.length > 40) this.#diagnostics.length = 40;
  }

  registerScope(scope: ScopeSummary) {
    this.#knownScopes.set(scope.id, scope);
  }

  registerSessionWorkspace(
    sessionId: string | undefined,
    workspacePath: string | undefined,
  ) {
    if (sessionId && workspacePath) {
      this.#sessionWorkspaces.set(sessionId, workspacePath);
    }
  }

  workspaceForSession(sessionId: string): string | undefined {
    const cached = this.#sessionWorkspaces.get(sessionId);
    if (cached) return cached;
    const resolved = this.resolveSessionWorkspace?.(sessionId);
    if (resolved) {
      this.#sessionWorkspaces.set(sessionId, resolved);
    }
    return resolved;
  }

  #scopeFile(scope: string): string {
    if (scope === "global") return join(this.baseDir, "global.toml");
    if (scope.startsWith("workspace:")) {
      const dir = join(this.baseDir, "workspaces");
      ensurePrivateDir(dir);
      return join(dir, hashId(scope) + ".toml");
    }
    if (scope.startsWith("session:")) {
      const dir = join(this.baseDir, "sessions");
      ensurePrivateDir(dir);
      return join(dir, hashId(scope) + ".toml");
    }
    throw Error("不支持的配置范围: " + scope);
  }

  #readRawToml(scope: string): string {
    const file = this.#scopeFile(scope);
    return existsSync(file) ? readFileSync(file, "utf8") : "";
  }

  #readConfig(scope: string): MemoryConfig {
    const raw = this.#readRawToml(scope);
    if (!raw.trim()) return {};
    return decodeToml(raw);
  }

  effectiveConfig(
    scope = "global",
    workspaceScope?: string,
  ): MemorySnapshot["effective"] {
    const layers: MemoryConfig[] = [this.#readConfig("global")];
    if (scope.startsWith("workspace:")) {
      layers.push(this.#readConfig(scope));
    } else if (scope.startsWith("session:")) {
      if (workspaceScope && workspaceScope.startsWith("workspace:")) {
        layers.push(this.#readConfig(workspaceScope));
      }
      layers.push(this.#readConfig(scope));
    }
    return mergeConfigs(...layers);
  }

  #readConnections(): StoredConnectionsFile {
    if (!existsSync(this.connectionsFile)) return {};
    try {
      return JSON.parse(readFileSync(this.connectionsFile, "utf8")) as StoredConnectionsFile;
    } catch {
      return {};
    }
  }

  #writeConnections(data: StoredConnectionsFile) {
    ensurePrivateDir(this.baseDir);
    writeFileSync(this.connectionsFile, JSON.stringify(data, null, 2), {
      mode: 0o600,
    });
  }

  #readSecret(secretFile?: string): string | undefined {
    if (!secretFile) return undefined;
    const full = join(this.secretsDir, secretFile);
    if (!existsSync(full)) return undefined;
    return readFileSync(full, "utf8").trim() || undefined;
  }

  #summaries(): Record<ConnectionRole, ConnectionSummary | null> {
    const data = this.#readConnections();
    const out: Record<ConnectionRole, ConnectionSummary | null> = {
      model: null,
      embedding: null,
      reranker: null,
    };
    for (const role of ["model", "embedding", "reranker"] as ConnectionRole[]) {
      const c = data[role];
      if (!c) continue;
      out[role] = {
        role,
        base_url: c.base_url,
        model: c.model,
        path: c.path,
        dimension: c.dimension,
        max_tokens: c.max_tokens,
        has_api_key: Boolean(c.secret_file && existsSync(join(this.secretsDir, c.secret_file))),
      };
    }
    return out;
  }

  #dbSummaries(): Record<DbConnectionRole, DbConnectionSummary | null> {
    const data = this.#readConnections().db_connections ?? {};
    const out: Record<DbConnectionRole, DbConnectionSummary | null> = {
      vector_db: null,
      remote_http: null,
    };
    for (const role of ["vector_db", "remote_http"] as DbConnectionRole[]) {
      const c = data[role];
      if (!c) continue;
      out[role] = {
        role,
        provider: c.provider,
        base_url: c.base_url,
        collection: c.collection,
        db_name: c.db_name,
        dimension: c.dimension,
        tenant_id: c.tenant_id,
        has_api_key: Boolean(c.secret_file && existsSync(join(this.secretsDir, c.secret_file))),
      };
    }
    return out;
  }

  #buildVectorIndex(params: {
    backend: VectorBackend;
    storageRoot: string;
    vectorSqlitePath: string;
    maxChunksPerRef: number;
    embeddingDimension?: number;
  }): { index: VectorIndex; target: string; effectiveBackend: VectorBackend } {
    const { backend, storageRoot, vectorSqlitePath, maxChunksPerRef, embeddingDimension } = params;
    const stored = this.#readConnections().db_connections?.vector_db;
    const token = this.#readSecret(stored?.secret_file);

    if (backend === "memory") {
      return {
        index: new InMemoryVectorIndex(maxChunksPerRef),
        target: ":memory:",
        effectiveBackend: "memory",
      };
    }
    if (backend === "qdrant" || backend === "milvus" || backend === "http") {
      if (stored?.base_url) {
        const collection = stored.collection?.trim() || "best_memory";
        const dim = stored.dimension ?? embeddingDimension;
        const cleanHost = stored.base_url.replace("https://", "").replace("http://", "").replace(/[/]+$/, "");
        if (backend === "qdrant") {
          return {
            index: new QdrantVectorIndex({
              baseUrl: stored.base_url,
              collection,
              apiKey: token,
              dimension: dim,
              maxChunksPerRef,
            }),
            target: `qdrant://${cleanHost}/${collection}`,
            effectiveBackend: "qdrant",
          };
        }
        if (backend === "milvus") {
          return {
            index: new MilvusVectorIndex({
              baseUrl: stored.base_url,
              collection,
              dbName: stored.db_name,
              token,
              dimension: dim,
              maxChunksPerRef,
            }),
            target: `milvus://${cleanHost}/${stored.db_name ? `${stored.db_name}/` : ""}${collection}`,
            effectiveBackend: "milvus",
          };
        }
        return {
          index: new HttpVectorIndex({
            baseUrl: stored.base_url,
            collection,
            apiKey: token,
            maxChunksPerRef,
          }),
          target: `http://${cleanHost}/${collection}`,
          effectiveBackend: "http",
        };
      }
      this.recordDiagnostic(
        `vector_backend=${backend} 尚未配置外部向量库连接，暂回退至本地 SQLite 向量库`,
      );
    }
    const targetPath = vectorSqlitePath.trim()
      ? expandHome(vectorSqlitePath.trim())
      : join(storageRoot, "vectors.node.sqlite3");
    ensurePrivateDir(dirname(targetPath));
    return {
      index: new SQLiteVectorIndex(targetPath, maxChunksPerRef),
      target: targetPath,
      effectiveBackend: "sqlite",
    };
  }

  #collectDbStatus(
    runtime: RuntimeEntry,
    embeddingConfigured: boolean,
  ): DbRuntimeStatus {
    let sqliteBytes = 0;
    let versionRows = 0;
    let lexicalRows = 0;
    if (
      runtime.storageMode === "sqlite" &&
      runtime.sqlitePath !== ":memory:" &&
      existsSync(runtime.sqlitePath)
    ) {
      try {
        sqliteBytes = statSync(runtime.sqlitePath).size;
      } catch {
        // ignore
      }
      let db: DatabaseSync | undefined;
      try {
        db = new DatabaseSync(runtime.sqlitePath, { readOnly: true });
        const vRow = db.prepare("SELECT count(*) AS c FROM versions").get() as { c?: number };
        const lRow = db.prepare("SELECT count(*) AS c FROM lexical").get() as { c?: number };
        versionRows = Number(vRow?.c ?? 0);
        lexicalRows = Number(lRow?.c ?? 0);
      } catch {
        // ignore
      } finally {
        db?.close();
      }
    }

    let vectorBytes = 0;
    let vectorChunks = 0;
    if (
      runtime.vectorBackend === "sqlite" &&
      runtime.vectorTarget !== ":memory:" &&
      existsSync(runtime.vectorTarget)
    ) {
      try {
        vectorBytes = statSync(runtime.vectorTarget).size;
      } catch {
        // ignore
      }
    }
    if (runtime.vectorIndex instanceof SQLiteVectorIndex) {
      try {
        vectorChunks = runtime.vectorIndex.count();
      } catch {
        // ignore
      }
    } else if (runtime.vectorIndex instanceof InMemoryVectorIndex) {
      vectorChunks = runtime.vectorIndex.count();
    }

    return {
      storageMode: runtime.storageMode,
      sqlitePath: runtime.sqlitePath,
      sqliteBytes,
      versionRows,
      lexicalRows,
      vectorBackend: runtime.vectorBackend,
      vectorActive: runtime.vectorActive,
      vectorTarget: runtime.vectorTarget,
      vectorBytes,
      vectorChunks,
      embeddingConfigured,
      maxChunksPerRef: runtime.maxChunksPerRef,
    };
  }

  #listAllSpaces(runtime: RuntimeEntry, fallbackScope: string): SpaceRef[] {
    const out: SpaceRef[] = [];
    if (
      runtime.storageMode === "sqlite" &&
      runtime.sqlitePath !== ":memory:" &&
      existsSync(runtime.sqlitePath)
    ) {
      let db: DatabaseSync | undefined;
      try {
        db = new DatabaseSync(runtime.sqlitePath, { readOnly: true });
        const rows = db.prepare("SELECT DISTINCT space FROM versions").all() as {
          space?: string;
        }[];
        for (const r of rows) {
          if (!r.space) continue;
          const [tenantId, spaceId] = JSON.parse(String(r.space)) as [string, string];
          if (tenantId && spaceId) out.push(new SpaceRef(tenantId, spaceId));
        }
      } catch {
        // ignore
      } finally {
        db?.close();
      }
    }
    if (!out.length) {
      out.push(this.spaceFor(fallbackScope));
    }
    return out;
  }

  #queryVersionRows(
    runtime: RuntimeEntry,
    targetSpace: SpaceRef | null,
  ): {
    space: string;
    object: string;
    id: string;
    seq: number;
    data: Source | MemoryRecord;
    withdrawn: boolean;
    indexed: boolean;
    status: StorageRecordStatus;
  }[] {
    if (
      runtime.storageMode === "sqlite" &&
      runtime.sqlitePath !== ":memory:" &&
      existsSync(runtime.sqlitePath)
    ) {
      let db: DatabaseSync | undefined;
      try {
        db = new DatabaseSync(runtime.sqlitePath, { readOnly: true });
        const rawRows = (
          targetSpace
            ? db
                .prepare(
                  "SELECT space, object, id, seq, data, withdrawn, indexed FROM versions WHERE space=? ORDER BY seq DESC",
                )
                .all(spaceKey(targetSpace))
            : db
                .prepare(
                  "SELECT space, object, id, seq, data, withdrawn, indexed FROM versions ORDER BY seq DESC",
                )
                .all()
        ) as {
          space: string;
          object: string;
          id: string;
          seq: number;
          data: string;
          withdrawn: number;
          indexed: number;
        }[];
        const latestByObject = new Map<string, number>();
        for (const r of rawRows) {
          const k = `${r.space}\0${r.object}`;
          const cur = latestByObject.get(k);
          if (cur === undefined || r.seq > cur) {
            latestByObject.set(k, r.seq);
          }
        }
        return rawRows.map((r) => {
          const data = JSON.parse(String(r.data)) as Source | MemoryRecord;
          const withdrawn = Boolean(r.withdrawn) || Boolean(data.withdrawn);
          const isLatest = latestByObject.get(`${r.space}\0${r.object}`) === r.seq;
          const status: StorageRecordStatus = withdrawn
            ? "withdrawn"
            : isLatest
              ? "active"
              : "superseded";
          return {
            space: String(r.space),
            object: String(r.object),
            id: String(r.id),
            seq: Number(r.seq),
            data,
            withdrawn,
            indexed: Boolean(r.indexed),
            status,
          };
        });
      } catch {
        // fall through to in-memory store
      } finally {
        db?.close();
      }
    }
    // In-memory fallback: only active candidates are exposed by store API
    const space = targetSpace ?? this.spaceFor("global");
    const access = this.accessFor(space);
    const refs = runtime.app.engine.store.candidates(access);
    const out: {
      space: string;
      object: string;
      id: string;
      seq: number;
      data: Source | MemoryRecord;
      withdrawn: boolean;
      indexed: boolean;
      status: StorageRecordStatus;
    }[] = [];
    let idx = refs.length;
    for (const ref of [...refs].reverse()) {
      const row = runtime.app.engine.store.get(ref);
      if (!row) continue;
      const withdrawn = Boolean(row.withdrawn);
      out.push({
        space: spaceKey(ref.space),
        object: isSource(ref)
          ? JSON.stringify(["source", ref.connectionId, ref.sourceId])
          : JSON.stringify(["memory", ref.memoryId]),
        id: isSource(ref)
          ? `${ref.connectionId}:${ref.sourceId}@${ref.sourceVersion}`
          : `${ref.memoryId}@${ref.version}`,
        seq: idx--,
        data: row,
        withdrawn,
        indexed: true,
        status: withdrawn ? "withdrawn" : "active",
      });
    }
    return out;
  }

  #storageRecordPath(row: {
    seq: number;
    data: Source | MemoryRecord;
  }): string {
    if (isSource(row.data.ref)) {
      const ref = row.data.ref;
      const safeId = encodeURIComponent(ref.sourceId);
      return `/records/sources/${row.seq}_${safeId}_v${encodeURIComponent(ref.sourceVersion)}.json`;
    }
    const rec = row.data as MemoryRecord;
    const safeId = encodeURIComponent(rec.ref.memoryId);
    return `/records/memories/${encodeURIComponent(rec.layer)}/${row.seq}_${safeId}_v${rec.ref.version}.json`;
  }

  #readBodyFile(runtime: RuntimeEntry, fileKey?: string): {
    diskPath?: string;
    text?: string;
  } {
    if (!fileKey) return {};
    const clean = fileKey.replace(/^[/]+/, "");
    if (
      !clean ||
      clean.includes("..") ||
      clean.includes("/") ||
      clean.includes(String.fromCharCode(92))
    ) {
      return {};
    }
    const bodiesDir = join(runtime.storageRoot, "bodies");
    const diskPath = join(bodiesDir, clean);
    if (!existsSync(diskPath)) return { diskPath };
    try {
      return { diskPath, text: readFileSync(diskPath, "utf8") };
    } catch {
      return { diskPath };
    }
  }

  async #listStorage(
    scope: string,
    rawPath: string | undefined,
    includeAllSpaces = false,
  ): Promise<StorageListResult> {
    const runtime = await this.ensureRuntime(scope);
    const targetSpace = includeAllSpaces ? null : this.spaceFor(scope);
    const targetPath =
      rawPath && rawPath.startsWith("/") ? rawPath.replace(/[/]+$/, "") || "/" : "/";
    const parent =
      targetPath === "/"
        ? null
        : targetPath.slice(0, targetPath.lastIndexOf("/")) || "/";
    const base = {
      path: targetPath,
      parent,
      storageRoot: runtime.storageRoot,
      sqlitePath: runtime.sqlitePath,
      includeAllSpaces,
    };

    if (targetPath === "/") {
      const rows = this.#queryVersionRows(runtime, targetSpace);
      const srcCount = rows.filter((r) => isSource(r.data.ref)).length;
      const memCount = rows.length - srcCount;
      const bodiesDir = join(runtime.storageRoot, "bodies");
      let bodiesCount = 0;
      if (existsSync(bodiesDir)) {
        try {
          bodiesCount = readdirSync(bodiesDir).length;
        } catch {
          bodiesCount = 0;
        }
      }
      const entries: StorageEntry[] = [
        {
          name: "records",
          path: "/records",
          type: "directory",
          category: "record",
          description: `数据库版本记录（来源 ${srcCount} · 记忆 ${memCount}，含已撤回与历史版本）`,
          count: rows.length,
        },
        {
          name: "files",
          path: "/files",
          type: "directory",
          category: "physical",
          description: `真实落盘存储（SQLite 与 bodies/ ${bodiesCount} 个正文文件）`,
          count: bodiesCount,
        },
      ];
      return { ...base, entries };
    }

    if (targetPath === "/records") {
      const rows = this.#queryVersionRows(runtime, targetSpace);
      const srcRows = rows.filter((r) => isSource(r.data.ref));
      const memRows = rows.filter((r) => !isSource(r.data.ref));
      const entries: StorageEntry[] = [
        {
          name: "sources",
          path: "/records/sources",
          type: "directory",
          category: "record",
          description: `原始来源版本表（${srcRows.length} 条）`,
          count: srcRows.length,
        },
        {
          name: "memories",
          path: "/records/memories",
          type: "directory",
          category: "record",
          description: `派生记忆版本表（${memRows.length} 条）`,
          count: memRows.length,
        },
      ];
      return { ...base, entries };
    }

    if (targetPath === "/records/sources") {
      const all = this.#queryVersionRows(runtime, targetSpace).filter((r) =>
        isSource(r.data.ref),
      );
      const limit = 200;
      const slice = all.slice(0, limit);
      const entries: StorageEntry[] = slice.map((row) => {
        const src = row.data as Source;
        const ref = src.ref;
        const snippet = (src.text ?? "").replace(/\s+/g, " ").slice(0, 48);
        return {
          name: `${ref.sourceId} (v${ref.sourceVersion})`,
          path: this.#storageRecordPath(row),
          type: "file",
          category: "record",
          status: row.status,
          spaceId: ref.space.spaceId,
          modifiedAt: src.occurredAt ?? src.recordedAt ?? undefined,
          description: `${src.speaker} · #${row.seq}${snippet ? " · " + snippet : ""}`,
        };
      });
      return {
        ...base,
        entries,
        truncated: all.length > limit,
        totalCount: all.length,
      };
    }

    if (targetPath === "/records/memories") {
      const memRows = this.#queryVersionRows(runtime, targetSpace).filter(
        (r) => !isSource(r.data.ref),
      );
      const counts = new Map<string, { total: number; active: number; withdrawn: number }>();
      for (const r of memRows) {
        const layer = (r.data as MemoryRecord).layer || "unknown";
        const bucket = counts.get(layer) ?? { total: 0, active: 0, withdrawn: 0 };
        bucket.total += 1;
        if (r.status === "active") bucket.active += 1;
        if (r.status === "withdrawn") bucket.withdrawn += 1;
        counts.set(layer, bucket);
      }
      const entries: StorageEntry[] = [...counts.entries()]
        .sort(([a], [b]) => a.localeCompare(b))
        .map(([layer, stat]) => ({
          name: layer,
          path: `/records/memories/${encodeURIComponent(layer)}`,
          type: "directory",
          category: "record",
          count: stat.total,
          description: `有效 ${stat.active} · 已撤回 ${stat.withdrawn} · 共 ${stat.total}`,
        }));
      return { ...base, entries };
    }

    if (targetPath.startsWith("/records/memories/")) {
      const layerName = decodeURIComponent(
        targetPath.slice("/records/memories/".length),
      );
      const all = this.#queryVersionRows(runtime, targetSpace).filter(
        (r) => !isSource(r.data.ref) && (r.data as MemoryRecord).layer === layerName,
      );
      const limit = 200;
      const slice = all.slice(0, limit);
      const entries: StorageEntry[] = slice.map((row) => {
        const rec = row.data as MemoryRecord;
        const shortId = rec.ref.memoryId.slice(0, 12);
        const label = rec.title
          ? `${rec.title.slice(0, 44)} (v${rec.ref.version})`
          : `${shortId} (v${rec.ref.version})`;
        return {
          name: label,
          path: this.#storageRecordPath(row),
          type: "file",
          category: "record",
          status: row.status,
          spaceId: rec.ref.space.spaceId,
          modifiedAt: rec.occurredAt ?? rec.recordedAt ?? undefined,
          description: `${shortId} · #${row.seq} · ${rec.subject || rec.speaker}`,
        };
      });
      return {
        ...base,
        entries,
        truncated: all.length > limit,
        totalCount: all.length,
      };
    }

    if (targetPath === "/files") {
      const entries: StorageEntry[] = [];
      if (
        runtime.storageMode === "sqlite" &&
        runtime.sqlitePath !== ":memory:" &&
        existsSync(runtime.sqlitePath)
      ) {
        const st = statSync(runtime.sqlitePath);
        entries.push({
          name: "memory.node.sqlite3",
          path: "/files/memory.node.sqlite3",
          type: "file",
          category: "physical",
          bytes: st.size,
          modifiedAt: st.mtime.toISOString(),
          description: "主语义库（versions / operations / offsets / lexical FTS5）",
        });
      }
      if (
        runtime.vectorBackend === "sqlite" &&
        runtime.vectorTarget !== ":memory:" &&
        existsSync(runtime.vectorTarget)
      ) {
        const st = statSync(runtime.vectorTarget);
        entries.push({
          name: "vectors.node.sqlite3",
          path: "/files/vectors.node.sqlite3",
          type: "file",
          category: "physical",
          bytes: st.size,
          modifiedAt: st.mtime.toISOString(),
          description: "本地向量索引库（vector_chunks）",
        });
      }
      const bodiesDir = join(runtime.storageRoot, "bodies");
      let bodiesCount = 0;
      if (existsSync(bodiesDir)) {
        try {
          bodiesCount = readdirSync(bodiesDir).length;
        } catch {
          bodiesCount = 0;
        }
      }
      entries.push({
        name: "bodies",
        path: "/files/bodies",
        type: "directory",
        category: "physical",
        count: bodiesCount,
        description: `不可变正文文件卷（${bodiesCount} 个 .md 文件）`,
      });
      const tomlPath = join(this.baseDir, "global.toml");
      if (existsSync(tomlPath)) {
        const st = statSync(tomlPath);
        entries.push({
          name: "global.toml",
          path: "/files/global.toml",
          type: "file",
          category: "physical",
          bytes: st.size,
          modifiedAt: st.mtime.toISOString(),
          description: "全局记忆引擎配置文件（只读预览）",
        });
      }
      return { ...base, entries };
    }

    if (targetPath === "/files/bodies") {
      const bodiesDir = join(runtime.storageRoot, "bodies");
      if (!existsSync(bodiesDir)) {
        return { ...base, entries: [], totalCount: 0 };
      }
      const names = readdirSync(bodiesDir).filter((n) => !n.startsWith("."));
      const stats = names
        .map((name) => {
          try {
            const st = statSync(join(bodiesDir, name));
            if (!st.isFile()) return null;
            return { name, size: st.size, mtimeMs: st.mtimeMs, mtime: st.mtime.toISOString() };
          } catch {
            return null;
          }
        })
        .filter((x): x is NonNullable<typeof x> => Boolean(x))
        .sort((a, b) => b.mtimeMs - a.mtimeMs);
      const limit = 200;
      const entries: StorageEntry[] = stats.slice(0, limit).map((f) => ({
        name: f.name,
        path: `/files/bodies/${encodeURIComponent(f.name)}`,
        type: "file",
        category: "physical",
        bytes: f.size,
        modifiedAt: f.mtime,
        description: `${f.size} B · ${f.mtime.slice(0, 19).replace("T", " ")}`,
      }));
      return {
        ...base,
        entries,
        truncated: stats.length > limit,
        totalCount: stats.length,
      };
    }

    throw Error("未知存储路径: " + targetPath);
  }

  async #readStorage(
    scope: string,
    rawPath: string,
    includeAllSpaces = false,
  ): Promise<StorageReadResult> {
    if (!rawPath || !rawPath.startsWith("/")) {
      throw Error("需要绝对存储路径");
    }
    const runtime = await this.ensureRuntime(scope);
    const targetSpace = includeAllSpaces ? null : this.spaceFor(scope);

    if (rawPath === "/files/memory.node.sqlite3") {
      const dbStatus = this.#collectDbStatus(runtime, true);
      const rows = this.#queryVersionRows(runtime, null);
      const byLayer = new Map<string, number>();
      let withdrawnCount = 0;
      let sourceCount = 0;
      const spaces = new Set<string>();
      for (const r of rows) {
        spaces.add(r.space);
        if (r.withdrawn) withdrawnCount += 1;
        if (isSource(r.data.ref)) {
          sourceCount += 1;
        } else {
          const layer = (r.data as MemoryRecord).layer || "unknown";
          byLayer.set(layer, (byLayer.get(layer) ?? 0) + 1);
        }
      }
      const summary = {
        diskPath: runtime.sqlitePath,
        storageMode: runtime.storageMode,
        bytes: dbStatus.sqliteBytes,
        spaces: spaces.size,
        versionRows: dbStatus.versionRows,
        sourceVersions: sourceCount,
        memoryVersionsByLayer: Object.fromEntries(byLayer),
        withdrawnRows: withdrawnCount,
        lexicalRows: dbStatus.lexicalRows,
      };
      const content = [
        "# 主语义数据库摘要（memory.node.sqlite3）",
        "",
        `- 磁盘路径: ${runtime.sqlitePath}`,
        `- 文件大小: ${dbStatus.sqliteBytes} B`,
        `- 空间数: ${spaces.size}`,
        `- versions 总行数: ${dbStatus.versionRows}（其中已撤回 ${withdrawnCount}）`,
        `- 来源版本数: ${sourceCount}`,
        `- 词法 FTS5 索引行: ${dbStatus.lexicalRows}`,
        ...(byLayer.size
          ? [
              "",
              "## 派生记忆按层分布（versions 表）",
              ...[...byLayer.entries()].map(([k, v]) => `- ${k}: ${v}`),
            ]
          : []),
      ].join(String.fromCharCode(10));
      const st = existsSync(runtime.sqlitePath) ? statSync(runtime.sqlitePath) : null;
      return {
        path: rawPath,
        kind: "database",
        diskPath: runtime.sqlitePath,
        bytes: dbStatus.sqliteBytes,
        modifiedAt: st?.mtime.toISOString(),
        content,
        rawJson: JSON.stringify(summary, null, 2),
      };
    }

    if (rawPath === "/files/vectors.node.sqlite3") {
      const dbStatus = this.#collectDbStatus(runtime, true);
      const summary = {
        diskPath: runtime.vectorTarget,
        vectorBackend: runtime.vectorBackend,
        vectorActive: runtime.vectorActive,
        bytes: dbStatus.vectorBytes,
        vectorChunks: dbStatus.vectorChunks,
        maxChunksPerRef: dbStatus.maxChunksPerRef,
      };
      const content = [
        "# 向量索引数据库摘要（vectors.node.sqlite3）",
        "",
        `- 磁盘路径: ${runtime.vectorTarget}`,
        `- 向量后端: ${runtime.vectorBackend}（${runtime.vectorActive ? "已启用" : "未启用"}）`,
        `- 文件大小: ${dbStatus.vectorBytes} B`,
        `- 已索引向量块: ${dbStatus.vectorChunks}`,
        `- 单条最大分块: ${dbStatus.maxChunksPerRef}`,
      ].join(String.fromCharCode(10));
      const st = existsSync(runtime.vectorTarget) ? statSync(runtime.vectorTarget) : null;
      return {
        path: rawPath,
        kind: "database",
        diskPath: runtime.vectorTarget,
        bytes: dbStatus.vectorBytes,
        modifiedAt: st?.mtime.toISOString(),
        content,
        rawJson: JSON.stringify(summary, null, 2),
      };
    }

    if (rawPath === "/files/global.toml") {
      const tomlPath = join(this.baseDir, "global.toml");
      if (!existsSync(tomlPath)) throw Error("尚未保存 global.toml");
      const st = statSync(tomlPath);
      const content = readFileSync(tomlPath, "utf8");
      return {
        path: rawPath,
        kind: "physical",
        diskPath: tomlPath,
        bytes: st.size,
        modifiedAt: st.mtime.toISOString(),
        content,
      };
    }

    if (rawPath.startsWith("/files/bodies/")) {
      const fileName = decodeURIComponent(rawPath.slice("/files/bodies/".length));
      if (
        !fileName ||
        fileName.includes("/") ||
        fileName.includes(String.fromCharCode(92)) ||
        fileName.includes("..")
      ) {
        throw Error("非法正文文件名");
      }
      const bodiesDir = resolve(runtime.storageRoot, "bodies");
      const diskPath = resolve(bodiesDir, fileName);
      if (!diskPath.startsWith(bodiesDir + "/") && diskPath !== bodiesDir) {
        throw Error("路径越界");
      }
      if (!existsSync(diskPath)) {
        throw Error("未找到物理正文文件");
      }
      const st = statSync(diskPath);
      const rawBuf = readFileSync(diskPath);
      const maxBytes = 256 * 1024;
      const content =
        rawBuf.length > maxBytes
          ? rawBuf.subarray(0, maxBytes).toString("utf8") +
            `${String.fromCharCode(10)}...（文件超过 256 KiB，已截断显示）`
          : rawBuf.toString("utf8");
      // Find records referencing this fileKey
      const allRows = this.#queryVersionRows(runtime, null);
      const referencedBy: StorageLinkedRef[] = [];
      for (const r of allRows) {
        if (isSource(r.data.ref)) continue;
        const rec = r.data as MemoryRecord;
        if (rec.fileKey === fileName) {
          referencedBy.push({
            kind: "memory",
            id: rec.ref.memoryId,
            version: rec.ref.version,
            layer: rec.layer,
            status: r.status,
            storagePath: this.#storageRecordPath(r),
            snippet: rec.title,
          });
        }
      }
      return {
        path: rawPath,
        kind: "physical",
        diskPath,
        bytes: st.size,
        modifiedAt: st.mtime.toISOString(),
        content,
        referencedBy,
      };
    }

    if (rawPath.startsWith("/records/")) {
      const allRows = this.#queryVersionRows(runtime, targetSpace);
      let matched = allRows.find((r) => this.#storageRecordPath(r) === rawPath);
      if (!matched && targetSpace) {
        const globalRows = this.#queryVersionRows(runtime, null);
        matched = globalRows.find((r) => this.#storageRecordPath(r) === rawPath);
      }
      if (!matched) {
        throw Error("未找到对应存储记录");
      }
      const allInSpace = this.#queryVersionRows(
        runtime,
        new SpaceRef(matched.data.ref.space.tenantId, matched.data.ref.space.spaceId),
      );
      const findSourceRow = (s: SourceRef) =>
        allInSpace.find(
          (r) =>
            isSource(r.data.ref) &&
            r.data.ref.connectionId === s.connectionId &&
            r.data.ref.sourceId === s.sourceId &&
            r.data.ref.sourceVersion === s.sourceVersion,
        );
      const findMemoryRow = (m: MemoryRef) =>
        allInSpace.find(
          (r) =>
            !isSource(r.data.ref) &&
            r.data.ref.memoryId === m.memoryId &&
            r.data.ref.version === m.version,
        );

      if (isSource(matched.data.ref)) {
        const src = matched.data as Source;
        const text = src.text ?? "";
        const detail: StorageRecordDetail = {
          recordKind: "source",
          status: matched.status,
          tenantId: src.ref.space.tenantId,
          spaceId: src.ref.space.spaceId,
          id: src.ref.sourceId,
          version: src.ref.sourceVersion,
          seq: matched.seq,
          layer: "source",
          title: `Source: ${src.ref.sourceId}`,
          speaker: src.speaker,
          subject: src.speaker,
          connectionId: src.ref.connectionId,
          occurredAt: src.occurredAt ?? null,
          recordedAt: src.recordedAt ?? null,
          withdrawn: matched.withdrawn,
          indexed: matched.indexed,
          claims: [],
          sources: [],
          parents: [],
          sourceSelectors: [],
          locator: src.locator as Record<string, unknown> | undefined,
          canWithdraw: matched.status === "active",
        };
        // Downstream derived memories referencing this source
        const referencedBy: StorageLinkedRef[] = [];
        for (const r of allInSpace) {
          if (isSource(r.data.ref)) continue;
          const rec = r.data as MemoryRecord;
          if (
            rec.sources?.some(
              (s) =>
                s.connectionId === src.ref.connectionId &&
                s.sourceId === src.ref.sourceId &&
                s.sourceVersion === src.ref.sourceVersion,
            )
          ) {
            referencedBy.push({
              kind: "memory",
              id: rec.ref.memoryId,
              version: rec.ref.version,
              layer: rec.layer,
              status: r.status,
              storagePath: this.#storageRecordPath(r),
              snippet: rec.title,
            });
          }
        }
        return {
          path: rawPath,
          kind: "record",
          diskPath: runtime.sqlitePath,
          bytes: Buffer.byteLength(text, "utf8"),
          modifiedAt: src.recordedAt ?? src.occurredAt ?? undefined,
          content: text,
          rawJson: JSON.stringify(src, null, 2),
          record: detail,
          referencedBy,
        };
      }

      const rec = matched.data as MemoryRecord;
      const bodyInfo = this.#readBodyFile(runtime, rec.fileKey);
      const content = rec.content ?? bodyInfo.text ?? "";
      const linkedSources: StorageLinkedRef[] = (rec.sources ?? []).map((s) => {
        const found = findSourceRow(s);
        const foundSrc = found?.data as Source | undefined;
        return {
          kind: "source",
          id: s.sourceId,
          version: s.sourceVersion,
          connectionId: s.connectionId,
          layer: "source",
          status: found?.status,
          storagePath: found ? this.#storageRecordPath(found) : undefined,
          snippet: foundSrc?.text?.slice(0, 80),
        };
      });
      const linkedParents: StorageLinkedRef[] = (rec.parents ?? []).map((p) => {
        const found = findMemoryRow(p);
        const foundRec = found?.data as MemoryRecord | undefined;
        return {
          kind: "memory",
          id: p.memoryId,
          version: p.version,
          layer: foundRec?.layer,
          status: found?.status,
          storagePath: found ? this.#storageRecordPath(found) : undefined,
          snippet: foundRec?.title,
        };
      });
      const selectors: StorageSourceSelectorDetail[] = (
        rec.sourceSelectors ?? []
      ).map((sel) => {
        const found = findSourceRow(sel.source);
        const srcText = (found?.data as Source | undefined)?.text ?? "";
        const chars = Array.from(srcText);
        const excerpt =
          chars.length > 0
            ? chars.slice(sel.locator.startChar, sel.locator.endChar).join("")
            : undefined;
        return {
          sourceId: sel.source.sourceId,
          version: sel.source.sourceVersion,
          startChar: sel.locator.startChar,
          endChar: sel.locator.endChar,
          excerpt,
        };
      });
      const detail: StorageRecordDetail = {
        recordKind: "memory",
        status: matched.status,
        tenantId: rec.ref.space.tenantId,
        spaceId: rec.ref.space.spaceId,
        id: rec.ref.memoryId,
        version: rec.ref.version,
        seq: matched.seq,
        layer: rec.layer,
        title: rec.title,
        speaker: rec.speaker,
        subject: rec.subject,
        occurredAt: rec.occurredAt ?? null,
        recordedAt: rec.recordedAt ?? null,
        effectiveFrom: rec.effectiveFrom ?? null,
        effectiveUntil: rec.effectiveUntil ?? null,
        withdrawn: matched.withdrawn,
        indexed: matched.indexed,
        fileKey: rec.fileKey,
        contentHash: rec.contentHash,
        bodyFilePath: rec.fileKey
          ? `/files/bodies/${encodeURIComponent(rec.fileKey)}`
          : undefined,
        claims: (rec.claims ?? []).map((c) => ({
          predicate: c.predicate,
          value: c.value,
          qualifiers: c.qualifiers as Record<string, unknown> | undefined,
        })),
        sources: linkedSources,
        parents: linkedParents,
        sourceSelectors: selectors,
        useRestrictions: rec.useRestrictions,
        canWithdraw: matched.status === "active",
      };
      return {
        path: rawPath,
        kind: "record",
        diskPath: bodyInfo.diskPath ?? runtime.sqlitePath,
        bytes: Buffer.byteLength(content, "utf8"),
        modifiedAt: rec.recordedAt ?? rec.occurredAt ?? undefined,
        content,
        rawJson: JSON.stringify(rec, null, 2),
        record: detail,
      };
    }

    throw Error("不支持的存储读取路径: " + rawPath);
  }

  #buildExternalClients() {
    const conns = this.#readConnections();
    let model: Model | undefined;
    let embedding: EmbeddingModel | undefined;
    let scorer: PairScorer | undefined;

    if (conns.model?.base_url && conns.model.model) {
      const apiKey = this.#readSecret(conns.model.secret_file);
      const client = createOpenAIClient({
        baseUrl: conns.model.base_url,
        apiKey,
      });
      const maxTokens = conns.model.max_tokens ?? 1024;
      model = new OpenAIModel(client, conns.model.model, {
        maxTokens,
        jsonRetryMaxTokens: Math.max(maxTokens * 2, 2048),
        textRetryMaxTokens: Math.max(maxTokens * 2, 2048),
        extraBody: defaultModelExtraBody(conns.model.model),
        allowModelAlias: true,
      });
    }
    if (conns.embedding?.base_url && conns.embedding.model) {
      const apiKey = this.#readSecret(conns.embedding.secret_file);
      const client = createOpenAIClient({
        baseUrl: conns.embedding.base_url,
        apiKey,
      });
      embedding = new OpenAIEmbeddingModel(
        client,
        conns.embedding.model,
        conns.embedding.dimension,
      );
    }
    if (conns.reranker?.base_url && conns.reranker.model) {
      const apiKey = this.#readSecret(conns.reranker.secret_file);
      scorer = new HttpPairScorer({
        baseUrl: conns.reranker.base_url,
        model: conns.reranker.model,
        path: conns.reranker.path ?? "/rerank",
        apiKey,
      });
    }
    return { model, embedding, scorer };
  }

  spaceFor(
    scope: string,
    opts: { workspacePath?: string; sessionId?: string } = {},
  ): SpaceRef {
    const eff = this.effectiveConfig(scope);
    const mode = eff.host.memory.default_space_mode;
    const tenant = "dsh-owner";
    if (scope.startsWith("session:")) {
      const sid = scope.slice("session:".length);
      if (opts.workspacePath) {
        this.registerSessionWorkspace(sid, opts.workspacePath);
      }
      const wsPath = opts.workspacePath ?? this.workspaceForSession(sid);
      if (mode === "session") return new SpaceRef(tenant, scope);
      if (mode === "workspace" && wsPath) {
        return new SpaceRef(tenant, "ws:" + hashId(wsPath));
      }
      return new SpaceRef(tenant, mode === "shared" ? "shared" : scope);
    }
    if (scope.startsWith("workspace:")) {
      return new SpaceRef(tenant, "ws:" + hashId(scope.slice("workspace:".length)));
    }
    const wsPath =
      opts.workspacePath ??
      (opts.sessionId ? this.workspaceForSession(opts.sessionId) : undefined);
    if (mode === "workspace" && wsPath) {
      return new SpaceRef(tenant, "ws:" + hashId(wsPath));
    }
    if (mode === "session" && opts.sessionId) {
      return new SpaceRef(tenant, "session:" + opts.sessionId);
    }
    return new SpaceRef(tenant, "shared");
  }

  accessFor(space: SpaceRef): AccessContext {
    return new AccessContext(space.tenantId, "dsh-agent", [space], [space]);
  }

  async ensureRuntime(
    scope = "global",
    workspaceScope?: string,
  ): Promise<RuntimeEntry> {
    const eff = this.effectiveConfig(scope, workspaceScope);
    const storageRoot = expandHome(eff.host.memory.storage_root);
    const storageMode: StorageMode = eff.host.memory.storage_mode ?? "sqlite";
    const sqlitePath =
      storageMode === "memory"
        ? ":memory:"
        : eff.host.memory.sqlite_path?.trim()
          ? expandHome(eff.host.memory.sqlite_path.trim())
          : join(storageRoot, "memory.node.sqlite3");
    const vectorBackend: VectorBackend = eff.host.memory.vector_backend ?? "sqlite";
    const maxChunksPerRef = eff.host.memory.max_chunks_per_ref ?? 64;
    const conns = this.#summaries();
    const dbConns = this.#dbSummaries();
    const runtimeKey = `${storageMode}:${sqlitePath}`;
    const fingerprint = sha256(
      JSON.stringify({
        eff,
        conns,
        dbConns,
        storageRoot,
        storageMode,
        sqlitePath,
        vectorBackend,
        maxChunksPerRef,
      }),
    );
    const existing = this.#runtimes.get(runtimeKey);
    if (existing && existing.fingerprint === fingerprint) {
      return existing;
    }
    if (existing) {
      await existing.app.close();
      await existing.vectorIndex?.close?.();
      this.#runtimes.delete(runtimeKey);
    }

    if (storageMode === "sqlite") {
      ensurePrivateDir(storageRoot);
      ensurePrivateDir(dirname(sqlitePath));
    }
    const { model, embedding, scorer } = this.#buildExternalClients();
    const preset = eff.memory.preset;
    const useEmbedding =
      embedding &&
      (preset === "recommended" ||
        preset === "advanced" ||
        preset === "qwen38-27b" ||
        preset === "unified_v2");
    const useModel =
      model &&
      (preset === "advanced" ||
        preset === "qwen38-27b" ||
        preset === "unified_v2");

    const basePreset: "default" | "recommended" | "advanced" | "qwen38-27b" =
      preset === "unified_v2"
        ? "advanced"
        : preset === "qwen38-27b"
          ? "qwen38-27b"
        : preset === "recommended" && !useEmbedding
          ? "default"
          : preset === "advanced" && !useEmbedding
            ? "default"
            : preset;

    const vectorSetup = useEmbedding
      ? this.#buildVectorIndex({
          backend: vectorBackend,
          storageRoot,
          vectorSqlitePath: eff.host.memory.vector_sqlite_path ?? "",
          maxChunksPerRef,
          embeddingDimension: conns.embedding?.dimension,
        })
      : undefined;
    const vectorIndex = vectorSetup?.index;

    const app = new BestMemory({
      preset: basePreset,
      ...(storageMode === "sqlite"
        ? {
            storageRoot,
            sqlitePath: eff.host.memory.sqlite_path?.trim()
              ? sqlitePath
              : undefined,
          }
        : {}),
      embedding: useEmbedding ? embedding : undefined,
      model: useModel ? model : undefined,
      reranker: scorer ? new CrossEncoderRanker(scorer) : undefined,
      vectors: vectorIndex,
      chunkSize: eff.memory.chunk_size,
      overlap: eff.memory.chunk_overlap,
      excerpt: eff.memory.excerpt,
      formation: eff.memory.formation_enabled,
      eagerProcessors:
        eff.memory.formation_enabled && !useModel
          ? eff.memory.eager_processors.filter((p) => p === "episodes")
          : [],
    });

    const asyncProcessors: string[] = [];
    if (eff.memory.formation_enabled && useModel && model) {
      const store = app.engine.store;
      const procs: Record<string, SpaceProcessor> = {
        ...(app.engine.config.processors ?? {}),
        profile: new ReviewProcessor(
          new ProfileReviewer(model, {
            connectionId: "inline",
            speaker: "user",
          }),
        ),
        episodes: new ReviewProcessor(new ModelReviewer(store, model)),
      };
      app.engine.config.processors = procs;
      const requested = eff.memory.eager_processors?.length
        ? eff.memory.eager_processors
        : ["profile", "episodes"];
      for (const name of requested) {
        if (name in procs && !asyncProcessors.includes(name)) {
          asyncProcessors.push(name);
        }
      }
      if (!asyncProcessors.includes("profile")) {
        asyncProcessors.unshift("profile");
      }
    }

    const enabledExtras = new Set(eff.memory.enabled_plugins ?? []);
    const disabledPlugins = new Set(eff.memory.disabled_plugins ?? []);
    const isPluginOn = (id: string, defaultOn: boolean) =>
      disabledPlugins.has(id) ? false : defaultOn || enabledExtras.has(id);

    // Wire qwen38-27b@2.0.1 / Unified v2 or custom plugin toggles into RecallPipeline
    const isV2 = preset === "unified_v2" || preset === "qwen38-27b";
    if (isV2 || enabledExtras.size > 0 || disabledPlugins.size > 0) {
      const store = app.engine.store;
      const retrievers: Retriever[] = [];
      if (isPluginOn("lexical.bm25", true)) {
        retrievers.push(new LexicalRetriever(store));
      }
      if (vectorIndex && useEmbedding && isPluginOn("vector.search", true)) {
        retrievers.push(
          new VectorRetriever(vectorIndex, embedding, {
            projectMatches: false,
            queryTimeoutSeconds: 4.0,
          }),
        );
      }
      if (!retrievers.length) retrievers.push(new LexicalRetriever(store));

      const expanders: EvidenceExpander[] = [];
      if (isPluginOn("source.lineage", false)) {
        expanders.push(new SourceLineageExpander());
      }
      if (isPluginOn("source.adjacent", false)) {
        expanders.push(new AdjacentSourceExpander(store));
      }
      if (isPluginOn("profile.updates.expand", false)) {
        expanders.push(new ProfileUpdateExpander(store));
      }
      if (isPluginOn("fact.corrections.expand", false)) {
        expanders.push(new FactCorrectionExpander(store));
      }

      const baseComposer = new BudgetComposer({
        coverage: true,
        coverageExemptLayers: ["fact"],
        ...(isV2 ? { layerLimits: { example: 0, action_trace: 0 } } : {}),
      });
      let composer: EvidenceComposer = baseComposer;
      if (isPluginOn("source_projection.compose", isV2)) {
        composer = new SourceProjectionComposer(
          new SourceProjectionRanker(60),
          composer,
          { retainDerived: true, restoreSourceRank: true },
        );
      }
      if (isPluginOn("retained_neighbor.compose", isV2)) {
        composer = new RetainedNeighborComposer(
          store,
          { retainPercent: eff.memory.unified_v2_retained_neighbor_percent },
          composer,
        );
      }
      if (isPluginOn("session.compose", isV2)) {
        const adjacent = new SessionComposer(store, composer, {
          groupAdjacent: true,
        });
        composer = new SessionComposer(store, adjacent, {
          projectedSourcesOnly: true,
        });
      }
      if (
        isPluginOn(
          "session_cohesion.compose",
          isV2 && eff.memory.unified_v2_session_cohesion,
        )
      ) {
        composer = new SessionCohesionComposer(
          store,
          baseComposer,
          {
            maxSessions: 8,
            maxFollowups: 6,
            maxSessionChars: 4096,
            minOpeningRatio: 0.4,
          },
          composer,
        );
      }
      if (isPluginOn("action.example.replace_sources", isV2)) {
        composer = new ActionExampleComposer(composer, {
          replaceSources: true,
          maxExamples: 2,
        });
      }
      if (isPluginOn("verbatim_coverage.compose", false)) {
        composer = new VerbatimCoverageComposer(composer);
      }
      if (isPluginOn("query_overlap.compose", false)) {
        composer = new QueryOverlapComposer(composer);
      }
      if (isPluginOn("recency_order.compose", false)) {
        composer = new RecencyOrderComposer(composer);
      }

      const compFilters: PassageFilter[] = [];
      if (
        scorer &&
        isPluginOn(
          "cross_encoder.passages",
          isV2 && eff.memory.unified_v2_passage_filter,
        ) &&
        isPluginOn(
          "long_source.passages",
          isV2 && eff.memory.unified_v2_passage_filter,
        )
      ) {
        const linked = isPluginOn("linked.passages", true)
          ? new LinkedPassageFilter({
              anchors: 12,
              links: 52,
              hops: 2,
              diversifyAnchors: true,
              diversifyLinkOrigins: true,
            })
          : undefined;
        const ce = new CrossEncoderPassageFilter(
          {
            maxPairs: 64,
            maxPassages: 12,
            minScoreMargin: 0.12,
            expandBeforeChars: 300,
            expandAfterChars: 600,
            expandMinUnitChars: 140,
          },
          scorer,
          linked,
        );
        compFilters.push(
          new LongSourcePassageFilter({ minChars: 4096, minSources: 4 }, ce),
        );
      }

      app.engine.config.recallPipeline = new RecallPipeline({
        retrievers,
        expanders,
        ranker:
          scorer && isPluginOn("cross_encoder.rank", true)
            ? new CrossEncoderRanker(scorer)
            : undefined,
        composer,
        compositionFilters: compFilters,
        vectors: vectorIndex,
        embedding: useEmbedding ? embedding : undefined,
      });
    }

    await app.start();
    const defaultVectorTarget =
      vectorBackend === "sqlite"
        ? eff.host.memory.vector_sqlite_path?.trim()
          ? expandHome(eff.host.memory.vector_sqlite_path.trim())
          : join(storageRoot, "vectors.node.sqlite3")
        : vectorBackend === "memory"
          ? ":memory:"
          : dbConns.vector_db?.base_url || "(未配置连接)";
    const entry: RuntimeEntry = {
      key: runtimeKey,
      fingerprint,
      app,
      vectorIndex,
      preset,
      storageRoot,
      storageMode,
      sqlitePath,
      vectorBackend: vectorSetup?.effectiveBackend ?? vectorBackend,
      vectorTarget: vectorSetup?.target ?? defaultVectorTarget,
      vectorActive: Boolean(vectorIndex && useEmbedding),
      maxChunksPerRef,
      asyncProcessors,
    };
    this.#runtimes.set(runtimeKey, entry);
    return entry;
  }

  async observeMessage(params: {
    scope: string;
    workspacePath?: string;
    sessionId?: string;
    sourceId: string;
    speaker: string;
    text: string;
    ordinal?: number;
  }) {
    const eff = this.effectiveConfig(
      params.scope,
      params.workspacePath ? `workspace:${params.workspacePath}` : undefined,
    );
    if (!eff.host.memory.enabled) return [];
    const runtime = await this.ensureRuntime(
      params.scope,
      params.workspacePath ? `workspace:${params.workspacePath}` : undefined,
    );
    const space = this.spaceFor(params.scope, {
      workspacePath: params.workspacePath,
      sessionId: params.sessionId,
    });
    const access = this.accessFor(space);
    const ref = new SourceRef(space, "inline", params.sourceId, "1");
    const receipts = await runtime.app.engine.observe(access, space, [
      {
        ref,
        speaker: params.speaker,
        text: params.text,
        occurredAt: new Date().toISOString(),
        locator: {
          ...(params.sessionId ? { session: params.sessionId } : {}),
          ...(params.ordinal !== undefined ? { ordinal: params.ordinal } : {}),
        },
      },
    ]);
    if (runtime.asyncProcessors.length) {
      void (async () => {
        for (const proc of runtime.asyncProcessors) {
          try {
            await runtime.app.engine.runProcessor(access, space, proc);
          } catch (e) {
            this.recordDiagnostic(
              `LLM formation (${proc}) failed: ${e instanceof Error ? e.message : String(e)}`,
            );
          }
        }
        if (runtime.vectorIndex) {
          try {
            await runtime.app.engine.syncIndex(access, space);
          } catch (e) {
            this.recordDiagnostic(
              `vector syncIndex (post-formation) failed: ${e instanceof Error ? e.message : String(e)}`,
            );
          }
        }
      })();
    } else if (runtime.vectorIndex) {
      try {
        await runtime.app.engine.syncIndex(access, space);
      } catch (e) {
        this.recordDiagnostic(
          `vector syncIndex failed: ${e instanceof Error ? e.message : String(e)}`,
        );
      }
    }
    return receipts;
  }

  async recallFor(params: {
    scope: string;
    workspacePath?: string;
    sessionId?: string;
    query: string;
    budget?: number;
    limit?: number;
  }): Promise<Evidence[]> {
    const workspaceScope = params.workspacePath
      ? `workspace:${params.workspacePath}`
      : undefined;
    const eff = this.effectiveConfig(params.scope, workspaceScope);
    if (!eff.host.memory.enabled) return [];
    const runtime = await this.ensureRuntime(params.scope, workspaceScope);
    const space = this.spaceFor(params.scope, {
      workspacePath: params.workspacePath,
      sessionId: params.sessionId,
    });
    const access = this.accessFor(space);
    return runtime.app.engine.recall(
      access,
      params.query,
      params.budget ?? eff.memory.budget_chars,
      { limit: params.limit ?? eff.memory.limit },
    );
  }

  async readFactsFor(params: {
    scope: string;
    workspacePath?: string;
    sessionId?: string;
    subject?: string;
    predicate?: string;
  }) {
    const workspaceScope = params.workspacePath
      ? `workspace:${params.workspacePath}`
      : undefined;
    const runtime = await this.ensureRuntime(params.scope, workspaceScope);
    const space = this.spaceFor(params.scope, {
      workspacePath: params.workspacePath,
      sessionId: params.sessionId,
    });
    const access = this.accessFor(space);
    return readFacts(runtime.app.engine, access, {
      subject: params.subject,
      predicate: params.predicate,
    });
  }

  async withdrawFor(params: {
    scope: string;
    workspacePath?: string;
    sessionId?: string;
    tenantId?: string;
    spaceId?: string;
    layer?: string;
    connectionId?: string;
    kind: "source" | "memory";
    id: string;
    version: string | number;
  }) {
    const workspaceScope = params.workspacePath
      ? `workspace:${params.workspacePath}`
      : undefined;
    const runtime = await this.ensureRuntime(params.scope, workspaceScope);
    const space = params.spaceId
      ? new SpaceRef(params.tenantId || "dsh-owner", params.spaceId)
      : this.spaceFor(params.scope, {
          workspacePath: params.workspacePath,
          sessionId: params.sessionId,
        });
    const access = this.accessFor(space);
    if (params.kind === "source") {
      const nextVersion = `${params.version}-withdrawn-${Date.now()}`;
      return runtime.app.engine.observe(access, space, [
        {
          ref: new SourceRef(
            space,
            params.connectionId || "inline",
            params.id,
            nextVersion,
          ),
          speaker: "owner",
          withdrawn: true,
          text: null,
        },
      ]);
    }
    const ver = Number(params.version);
    const ref = new MemoryRef(space, params.id, ver + 1);
    return runtime.app.engine.publish(access, {
      expectedVersion: ver,
      operationId: `withdraw-${params.id}-${ver + 1}-${Date.now()}`,
      record: {
        ref,
        layer: params.layer || "episode",
        title: "",
        subject: "",
        speaker: "owner",
        withdrawn: true,
      },
    });
  }

  async refreshAutoRecall(
    sessionId: string,
    workspacePath: string | undefined,
    query: string,
  ) {
    const scope = `session:${sessionId}`;
    const workspaceScope = workspacePath ? `workspace:${workspacePath}` : undefined;
    const eff = this.effectiveConfig(scope, workspaceScope);
    if (!eff.host.memory.enabled || !eff.host.memory.auto_recall || !query.trim()) {
      return;
    }
    const run = (async () => {
      try {
        const hits = await this.recallFor({
          scope,
          workspacePath,
          sessionId,
          query,
          budget: Math.min(eff.memory.budget_chars, 6000),
          limit: Math.min(eff.memory.limit, 8),
        });
        if (!hits.length) {
          this.#sessionTurnCache.delete(sessionId);
          this.#assembledContextCache.delete(sessionId);
          return;
        }
        const text = this.#formatRecalledHits(hits);
        this.#sessionTurnCache.set(sessionId, {
          query,
          hits,
          text,
          updatedAt: Date.now(),
        });
        this.#assembledContextCache.delete(sessionId);
      } catch (err) {
        this.recordDiagnostic(
          `auto-recall error: ${err instanceof Error ? err.message : String(err)}`,
        );
      }
    })();
    this.#inFlightRecall.set(sessionId, run);
    void run.finally(() => {
      if (this.#inFlightRecall.get(sessionId) === run) {
        this.#inFlightRecall.delete(sessionId);
      }
    });
    return run;
  }

  #formatRecalledHits(
    hits: readonly Evidence[],
    skipMemoryIds?: ReadonlySet<string>,
  ): string {
    const maxItemChars = 900;
    const filtered = skipMemoryIds?.size
      ? hits.filter((h) => isSource(h.ref) || !skipMemoryIds.has(h.ref.memoryId))
      : [...hits];
    if (!filtered.length) return "";
    return filtered
      .map((h, i) => {
        const raw = h.text ?? "";
        const clipped =
          raw.length > maxItemChars
            ? raw.slice(0, maxItemChars).trimEnd() +
              "… [truncated; use memory_recall or /memory for full text]"
            : raw;
        return `${i + 1}. [${h.layer ?? "source"}] (${h.speaker}${h.occurredAt ? " · " + h.occurredAt : ""}) ${clipped}`;
      })
      .join(String.fromCharCode(10));
  }

  async #awaitInFlightRecall(
    sessionId: string,
    signal?: AbortSignal,
  ): Promise<void> {
    const pending = this.#inFlightRecall.get(sessionId);
    if (!pending) return;
    const timeoutMs = this.options.autoRecallAwaitMs ?? 1500;
    if (timeoutMs <= 0 || signal?.aborted) return;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const waiters: Promise<void>[] = [
      pending.catch(() => undefined),
      new Promise<void>((resolve) => {
        timer = setTimeout(resolve, timeoutMs);
        timer.unref?.();
      }),
    ];
    if (signal) {
      waiters.push(
        new Promise<void>((resolve) => {
          signal.addEventListener("abort", () => resolve(), { once: true });
        }),
      );
    }
    try {
      await Promise.race(waiters);
    } finally {
      if (timer) clearTimeout(timer);
    }
  }

  getCachedAutoRecall(sessionId: string): string | undefined {
    return this.#sessionTurnCache.get(sessionId)?.text;
  }

  async resolveSystemContext(params: {
    scope: string;
    workspaceScope?: string;
    sessionId?: string;
    workspacePath?: string;
    query?: string;
    recalledHitsOverride?: Evidence[] | null;
    signal?: AbortSignal;
  }): Promise<string> {
    const { scope, workspaceScope } = params;
    const eff = this.effectiveConfig(scope, workspaceScope);
    if (!eff.host.memory.enabled) return "";
    const sid =
      params.sessionId ??
      (scope.startsWith("session:") ? scope.slice(8) : undefined);
    if (sid && params.workspacePath) {
      this.registerSessionWorkspace(sid, params.workspacePath);
    }

    // Wait (bounded) for any in-flight per-turn auto-recall so Step 1 gets fresh evidence
    if (
      sid &&
      eff.host.memory.auto_recall &&
      params.recalledHitsOverride === undefined
    ) {
      await this.#awaitInFlightRecall(sid, params.signal);
    }

    const header =
      "BestMemory is active for this session (preset: " +
      eff.memory.preset +
      "). Use memory_recall / memory_observe / memory_facts / memory_withdraw for verifiable long-term memory" +
      (eff.host.memory.mount_in_sandbox
        ? ", or read the authorized read-only view mounted at /memory in sandboxed sessions"
        : "") +
      ", and direct users to DSH 左侧栏 → 记忆配置 for memory settings.";

    const sections: string[] = [header];
    const injectedFactIds = new Set<string>();

    try {
      const runtime = await this.ensureRuntime(scope, workspaceScope);
      const space = this.spaceFor(scope, {
        workspacePath: params.workspacePath,
        sessionId: sid,
      });
      const access = this.accessFor(space);
      const cachedTurn = sid ? this.#sessionTurnCache.get(sid) : undefined;
      const activeQuery = params.query ?? cachedTurn?.query ?? "";
      const rawHits =
        params.recalledHitsOverride !== undefined
          ? params.recalledHitsOverride ?? []
          : sid && eff.host.memory.auto_recall
            ? this.#sessionTurnCache.get(sid)?.hits ?? []
            : [];
      const policy = mergeDeliveryPolicy({
        budgets: {
          alwaysOnMaxChars: Math.max(
            512,
            Math.min(2400, Math.floor(eff.memory.budget_chars * 0.35)),
          ),
          perTurnMaxChars: Math.min(eff.memory.budget_chars, 6000),
          perTurnMaxItems: Math.min(eff.memory.limit, 8),
        },
      });
      const assembled = await assembleContext({
        engine: runtime.app.engine,
        scope: access,
        request: {
          requestId: `dsh-ctx-${Date.now()}-${randomBytes(3).toString("hex")}`,
          query: activeQuery,
          sessionId: sid,
        },
        policy,
        hostRules: this.options.injectionRules ?? [],
        precomputedRecall: eff.host.memory.auto_recall ? rawHits : [],
        mountPrefix: "/memory",
        readableFileNames: true,
      });
      const nl = String.fromCharCode(10);
      const factLines = assembled.alwaysOn
        .filter((i) => i.source !== "host_rule")
        .map((i) => `- ${i.text}`);
      const ruleLines = assembled.alwaysOn
        .filter((i) => i.source === "host_rule")
        .map((i) => `- [${i.key}] ${i.text}`);
      if (factLines.length) {
        sections.push(
          `Active verified facts & preferences (${factLines.length}):${nl}` +
            factLines.join(nl),
        );
      }
      if (ruleLines.length) {
        sections.push(
          `Injected memory rules (${ruleLines.length}):${nl}` +
            ruleLines.join(nl),
        );
      }
      if (assembled.indexEntries.length) {
        sections.push(
          `Knowledge index (pull full page via /memory):${nl}` +
            assembled.indexEntries
              .map((e) => `- [${e.title}](${e.viewPath}) — ${e.summary}`)
              .join(nl),
        );
      }
      const invParts = Object.entries(assembled.inventory)
        .filter(([, n]) => n > 0)
        .sort(([a], [b]) => a.localeCompare(b))
        .map(([k, n]) => `${k}: ${n}`);
      if (assembled.sourceCount > 0) {
        invParts.push(`sources: ${assembled.sourceCount}`);
      }
      if (invParts.length) {
        sections.push(
          `Authorized memory inventory (pull on demand via ${
            eff.host.memory.mount_in_sandbox ? "/memory or " : ""
          }memory_recall): ${invParts.join(", ")}.`,
        );
      }
      if (assembled.perTurn.length) {
        const lines = assembled.perTurn.map((h, i) => {
          const suffix = h.truncated
            ? "… [truncated; use memory_recall or /memory for full text]"
            : "";
          return `${i + 1}. [${h.layer}] (${h.speaker}${h.occurredAt ? " · " + h.occurredAt : ""}) ${h.text}${suffix}`;
        });
        sections.push(
          `Recalled BestMemory evidence for the latest turn:${nl}${lines.join(nl)}`,
        );
      }
    } catch (err) {
      this.recordDiagnostic(
        `resolveSystemContext error: ${err instanceof Error ? err.message : String(err)}`,
      );
    }

    const full = sections.join(
      String.fromCharCode(10) + String.fromCharCode(10),
    );
    if (sid) {
      this.#assembledContextCache.set(sid, full);
    }
    return full;
  }

  formatSystemContext(
    scope: string,
    workspaceScope?: string,
    recalledOverride?: { text: string; count: number } | null,
  ): string {
    const eff = this.effectiveConfig(scope, workspaceScope);
    if (!eff.host.memory.enabled) return "";
    const sid = scope.startsWith("session:") ? scope.slice(8) : undefined;
    if (recalledOverride === undefined && sid) {
      const assembled = this.#assembledContextCache.get(sid);
      if (assembled) return assembled;
    }
    const recalledText =
      recalledOverride !== undefined
        ? recalledOverride?.text
        : sid
          ? this.getCachedAutoRecall(sid)
          : undefined;
    const header =
      "BestMemory is active for this session (preset: " +
      eff.memory.preset +
      "). Use memory_recall / memory_observe / memory_facts / memory_withdraw for verifiable long-term memory" +
      (eff.host.memory.mount_in_sandbox
        ? ", or read the authorized read-only view mounted at /memory in sandboxed sessions"
        : "") +
      ", and direct users to DSH 左侧栏 → 记忆配置 for memory settings.";
    if (!recalledText) return header;
    return (
      header +
      String.fromCharCode(10) +
      String.fromCharCode(10) +
      "Recalled BestMemory evidence for the latest turn:" +
      String.fromCharCode(10) +
      recalledText
    );
  }

  #activeViewPlugins(effective: MemorySnapshot["effective"]): string[] {
    const defaults = [
      "sql.directory",
      "recursive.union",
      "source.qualified",
      "markdown.index",
      "view.service",
    ];
    const disabled = new Set(effective.memory.disabled_plugins ?? []);
    const enabled = new Set(effective.memory.enabled_plugins ?? []);
    const result = defaults.filter((id) => !disabled.has(id));
    for (const extra of ["local.directory", "summary.index"]) {
      if (enabled.has(extra) && !disabled.has(extra)) result.push(extra);
    }
    return result;
  }

  async #openView(scope: string) {
    const runtime = await this.ensureRuntime(scope);
    const space = this.spaceFor(scope);
    const access = this.accessFor(space);
    const view = new MemoryView(runtime.app.engine, access, {
      mounts: [
        {
          path: "/memory",
          sources: [{ space, providerId: "sql-memory" }],
        },
      ],
    });
    const volume = new MemoryViewVolume(view);
    return { runtime, space, access, view, volume };
  }

  #sandboxSources(
    runtime: RuntimeEntry,
    access: AccessContext,
  ): { name: string; ref: SourceRef; row?: Source }[] {
    const refs = runtime.app.engine.store
      .candidates(access)
      .filter(isSource)
      .slice(-200)
      .reverse();
    const used = new Set<string>();
    return refs.map((ref) => ({
      name: safeSourceFileName(ref.sourceId, used),
      ref,
      row: runtime.app.engine.store.get(ref) as Source | undefined,
    }));
  }

  async openSandboxMount(params: {
    sessionId?: string;
    workspacePath?: string;
  }): Promise<MemorySandboxMountHandle | null> {
    const sessionId = params.sessionId?.startsWith("session:")
      ? params.sessionId.slice(8)
      : params.sessionId;
    const workspacePath = params.workspacePath?.startsWith("workspace:")
      ? params.workspacePath.slice(10)
      : params.workspacePath;
    const scope = sessionId ? `session:${sessionId}` : "global";
    const workspaceScope = workspacePath
      ? `workspace:${workspacePath}`
      : undefined;
    if (sessionId && workspacePath) {
      this.registerSessionWorkspace(sessionId, workspacePath);
    }
    const initialEff = this.effectiveConfig(scope, workspaceScope);
    if (!initialEff.host.memory.enabled || !initialEff.host.memory.mount_in_sandbox) {
      return null;
    }

    const resolveLive = async () => {
      const eff = this.effectiveConfig(scope, workspaceScope);
      if (!eff.host.memory.enabled || !eff.host.memory.mount_in_sandbox) {
        return null;
      }
      const runtime = await this.ensureRuntime(scope, workspaceScope);
      const space = this.spaceFor(scope, {
        workspacePath,
        sessionId,
      });
      const access = this.accessFor(space);
      const view = new MemoryView(runtime.app.engine, access, {
        mounts: [
          {
            path: "/",
            sources: [{ space, providerId: "sql-memory" }],
          },
        ],
      });
      return { runtime, access, view };
    };

    const normalizeRel = (raw: string): string => {
      let start = 0;
      let end = raw.length;
      while (start < end && raw[start] === "/") start++;
      while (end > start && raw[end - 1] === "/") end--;
      const trimmed = raw.slice(start, end);
      if (!trimmed) return "";
      const bad = Array.from(trimmed).some(
        (ch) => ch.charCodeAt(0) === 92 || ch.charCodeAt(0) < 32,
      );
      if (bad || trimmed.split("/").some((s) => !s || s === "." || s === "..")) {
        throw notFoundError("Invalid memory view path");
      }
      return trimmed;
    };

    return {
      listDir: async (rawPath: string) => {
        const rel = normalizeRel(rawPath);
        const live = await resolveLive();
        if (!live) {
          if (!rel) return [];
          throw notFoundError("Memory mount disabled");
        }
        if (rel === "sources") {
          const items = this.#sandboxSources(live.runtime, live.access);
          return [
            ...items.map((item) => ({ name: item.name, type: "file" as const })),
            { name: "index.md", type: "file" as const },
          ];
        }
        try {
          const entries = (await live.view.list(rel ? "/" + rel : "/")).map(
            ({ name, type }) => ({ name, type }),
          );
          if (!rel && !entries.some((e) => e.name === "sources")) {
            entries.push({ name: "sources", type: "directory" });
          }
          return entries;
        } catch (err) {
          if (
            err instanceof Error &&
            (err.name === "VolumeFileNotFoundError" ||
              /not found/i.test(err.message))
          ) {
            throw notFoundError(err.message);
          }
          throw err;
        }
      },
      read: async (rawPath: string, maxBytes: number) => {
        const rel = normalizeRel(rawPath);
        if (!rel) throw notFoundError("Cannot read directory");
        const live = await resolveLive();
        if (!live) throw notFoundError("Memory mount disabled");

        let text: string;
        if (rel === "index.md") {
          text = await live.view.read("/index.md");
          if (!text.includes("./sources")) {
            text =
              text.trimEnd() +
              String.fromCharCode(10) +
              "- [sources](./sources) — 原始观察消息（L0 Sources）" +
              String.fromCharCode(10);
          }
        } else if (rel === "sources/index.md") {
          const items = this.#sandboxSources(live.runtime, live.access);
          const lines = ["# sources", ""];
          for (const item of items) {
            lines.push(
              `- [${item.name}](./${encodeURIComponent(item.name)}) — ${item.row?.speaker ?? "source"} (${(item.row?.text ?? "").slice(0, 60)})`,
            );
          }
          text = lines.join(String.fromCharCode(10)) + String.fromCharCode(10);
        } else if (rel.startsWith("sources/")) {
          const fileName = rel.slice("sources/".length);
          if (fileName.includes("/")) throw notFoundError("Source file not found");
          const items = this.#sandboxSources(live.runtime, live.access);
          const matched = items.find((item) => item.name === fileName);
          if (!matched) throw notFoundError("Source file not found");
          const ev = await live.runtime.app.engine.readEvidence(
            live.access,
            matched.ref,
          );
          if (!ev) throw notFoundError("Source withdrawn or unavailable");
          text = [
            `# Source: ${matched.ref.sourceId}`,
            "",
            `- speaker: ${ev.speaker}`,
            `- version: ${matched.ref.sourceVersion}`,
            ...(ev.occurredAt ? [`- occurred_at: ${ev.occurredAt}`] : []),
            "",
            ev.text,
            "",
          ].join(String.fromCharCode(10));
        } else {
          try {
            text = await live.view.read("/" + rel);
          } catch (err) {
            if (
              err instanceof Error &&
              (err.name === "VolumeFileNotFoundError" ||
                /not found|no longer available/i.test(err.message))
            ) {
              throw notFoundError(err.message);
            }
            throw err;
          }
        }
        const bytes = Buffer.from(text, "utf8");
        if (bytes.length > maxBytes) throw Error("File exceeds limit");
        return bytes;
      },
    };
  }

  #buildPluginInventory(
    effective: MemorySnapshot["effective"],
    conns: Record<ConnectionRole, ConnectionSummary | null>,
  ): PluginInventoryItem[] {
    const preset = effective.memory.preset;
    const storageRoot = expandHome(effective.host.memory.storage_root);
    const hasModel = Boolean(conns.model?.base_url && conns.model.model);
    const hasEmbedding = Boolean(
      conns.embedding?.base_url && conns.embedding.model,
    );
    const hasReranker = Boolean(
      conns.reranker?.base_url && conns.reranker.model,
    );
    const presetPlan =
      preset === "default"
        ? defaultConfig({ storageRoot })
        : preset === "recommended"
          ? recommendedConfig({ storageRoot })
          : preset === "qwen38-27b"
            ? qwen38Config({
                offline: !hasModel && !hasEmbedding,
                hostRanker: hasReranker,
                hostScorer: hasReranker,
                storageRoot,
              })
            : advancedConfig({
                offline: !hasModel && !hasEmbedding && preset === "advanced",
                hostRanker: hasReranker,
                executionExamples: preset === "unified_v2" ? 2 : 0,
                storageRoot,
              });

    const presetBindings = new Map<string, string[]>();
    const addBinding = (pluginId: string, name: string) => {
      const list = presetBindings.get(pluginId) ?? [];
      if (!list.includes(name)) list.push(name);
      presetBindings.set(pluginId, list);
    };
    for (const b of presetPlan.bindings) {
      addBinding(b.pluginId, b.name);
    }
    // Built-in authorized read-only MemoryView stack enabled by default in DSH
    addBinding("sql.directory", "view_directory");
    addBinding("recursive.union", "view_merge");
    addBinding("source.qualified", "view_conflicts");
    addBinding("markdown.index", "view_renderer");
    addBinding("view.service", "view");
    if (hasReranker) {
      addBinding("cross_encoder.rank", "ranker");
    }
    if (preset === "unified_v2") {
      addBinding("action.example.replace_sources", "example_delivery");
      if (effective.memory.unified_v2_session_cohesion) {
        addBinding("session_cohesion.compose", "session_cohesion");
      }
      addBinding("session.compose", "ordered_excerpts");
      addBinding("session.compose", "adjacent_messages");
      addBinding("retained_neighbor.compose", "retained_neighbors");
      addBinding("source_projection.compose", "projected_sources");
      if (effective.memory.unified_v2_passage_filter) {
        addBinding("long_source.passages", "long_focused_shortlist");
        addBinding("cross_encoder.passages", "focused_passage_shortlist");
        addBinding("linked.passages", "ranked_passage_links");
      }
    }

    const enabledSet = new Set(effective.memory.enabled_plugins ?? []);
    const disabledSet = new Set(effective.memory.disabled_plugins ?? []);
    const coreLocked = new Set([
      "memory.store",
      "sqlite.store",
      "memory.files",
      "local.files",
      "inline.source",
      "recall.pipeline",
    ]);

    const registry = builtinRegistry();
    const items: PluginInventoryItem[] = [];
    for (const [pluginId, spec] of registry.plugins.entries()) {
      if (pluginId === "episode.processor" || pluginId === "fact.processor") {
        continue;
      }
      const meta = PLUGIN_META[pluginId];
      const bindings = presetBindings.get(pluginId) ?? [];
      const inPreset = bindings.length > 0;
      const isDisabled = disabledSet.has(pluginId);
      const isUserEnabled = enabledSet.has(pluginId);
      const enabled = isDisabled ? false : inPreset || isUserEnabled;
      const source: PluginInventoryItem["source"] = isDisabled
        ? "disabled"
        : inPreset
          ? "preset"
          : isUserEnabled
            ? "user"
            : "inactive";
      items.push({
        pluginId,
        port: spec.port,
        portName: meta?.portName ?? spec.port,
        group: meta?.group ?? "其他",
        title: meta?.title ?? pluginId,
        description: meta?.description ?? "",
        tier: meta?.tier ?? "插件策略层",
        requires: [...(spec.requires ?? [])],
        optional: [...(spec.optional ?? [])],
        enabled,
        source,
        bindings,
        toggleable: !coreLocked.has(pluginId),
      });
    }
    items.sort(
      (a, b) =>
        Number(b.enabled) - Number(a.enabled) ||
        a.group.localeCompare(b.group) ||
        a.pluginId.localeCompare(b.pluginId),
    );
    return items;
  }

  async request(req: MemoryRequest): Promise<unknown> {
    const scope = req.scope || "global";
    const file = this.#scopeFile(scope);

    if (req.op === "session/info") {
      const effective = this.effectiveConfig(scope);
      const sid = scope.startsWith("session:") ? scope.slice(8) : undefined;
      const sandboxed =
        sid && this.isSessionSandboxed
          ? await this.isSessionSandboxed(sid).catch(() => false)
          : false;
      return {
        enabled: effective.host.memory.enabled,
        sandboxed,
        mountedInSandbox: Boolean(
          effective.host.memory.enabled &&
            effective.host.memory.mount_in_sandbox &&
            sandboxed,
        ),
      };
    }

    if (req.op === "snapshot") {
      const raw = this.#readRawToml(scope);
      const draft = raw.trim() ? decodeToml(raw) : {};
      const effective = this.effectiveConfig(scope);
      const runtime = await this.ensureRuntime(scope);
      const space = this.spaceFor(scope);
      const access = this.accessFor(space);
      const allRefs = runtime.app.engine.store.candidates(access);
      const sources = allRefs.filter(isSource).length;
      const memRecords = [...runtime.app.engine.store.records(access)];
      const facts = memRecords.filter((r) => r.layer === "fact").length;
      const episodes = memRecords.filter((r) => r.layer === "episode").length;
      const contracts = runtime.app.layerContracts();

      const scopesMap = new Map<string, ScopeSummary>();
      scopesMap.set("global", { id: "global", label: "全局默认", kind: "global" });
      for (const s of this.listExtraScopes?.() ?? []) scopesMap.set(s.id, s);
      for (const s of this.#knownScopes.values()) scopesMap.set(s.id, s);
      if (!scopesMap.has(scope)) {
        scopesMap.set(scope, {
          id: scope,
          label: scope,
          kind: scope.startsWith("workspace:") ? "workspace" : "session",
        });
      }

      const conns = this.#summaries();
      const snapshot: MemorySnapshot = {
        scope,
        revision: sha256(raw),
        scopes: [...scopesMap.values()],
        draft,
        effective,
        toml: raw || serializeToml(draft, scope === "global"),
        connections: conns,
        dbConnections: this.#dbSummaries(),
        stats: {
          spaceId: space.spaceId,
          tenantId: space.tenantId,
          sources,
          memories: memRecords.length,
          facts,
          episodes,
          pluginCount: builtinRegistry().plugins.size,
          activePreset: effective.memory.preset,
          storageRoot: runtime.storageRoot,
          layerContractsOk: contracts.ok,
          layerContractsSummary: contracts.summary(),
          db: this.#collectDbStatus(runtime, Boolean(conns.embedding?.base_url && conns.embedding?.model)),
        },
        plugins: this.#buildPluginInventory(effective, conns),
        pluginGroups: [...PLUGIN_GROUPS],
        configPath: file,
        ownerCanManageConnections: this.allowConnectionManagement,
        recentDiagnostics: [...this.#diagnostics],
      };
      return snapshot;
    }

    if (req.op === "preview") {
      const text = req.text ?? "";
      const parsed = decodeToml(text);
      const errs = validateConfig(parsed, scope);
      if (errs.length) throw Error(errs.join("；"));
      const merged =
        scope === "global"
          ? mergeConfigs(parsed)
          : mergeConfigs(this.#readConfig("global"), parsed);
      return serializeToml(merged, true);
    }

    if (req.op === "save") {
      const currentRaw = this.#readRawToml(scope);
      if (req.revision && req.revision !== sha256(currentRaw)) {
        throw Error("配置已被其他窗口修改，请刷新后重试");
      }
      const text = req.text ?? "";
      const parsed = decodeToml(text);
      const errs = validateConfig(parsed, scope);
      if (errs.length) throw Error(errs.join("；"));
      writeFileSync(file, serializeToml(parsed, scope === "global"), {
        mode: 0o600,
      });
      await this.releaseAll();
      return { ok: true };
    }

    if (req.op === "reset") {
      if (existsSync(file)) unlinkSync(file);
      await this.releaseAll();
      return { ok: true };
    }

    if (req.op === "save_connection") {
      if (!this.allowConnectionManagement) {
        throw Error("当前宿主禁用了页面连接管理");
      }
      const draft = JSON.parse(req.payload ?? "{}") as ConnectionDraft;
      if (
        !["model", "embedding", "reranker"].includes(draft.role) ||
        !draft.base_url?.trim() ||
        !draft.model?.trim()
      ) {
        throw Error("连接必须包含合法的角色、Base URL 和模型名称");
      }
      const conns = this.#readConnections();
      const prev = conns[draft.role];
      let secretFile = prev?.secret_file;
      if (draft.api_key && draft.api_key.trim()) {
        if (secretFile && existsSync(join(this.secretsDir, secretFile))) {
          unlinkSync(join(this.secretsDir, secretFile));
        }
        secretFile = `${draft.role}-${randomBytes(12).toString("hex")}.key`;
        writeFileSync(join(this.secretsDir, secretFile), draft.api_key.trim(), {
          mode: 0o600,
        });
      }
      conns[draft.role] = {
        role: draft.role,
        base_url: draft.base_url.trim(),
        model: draft.model.trim(),
        path: draft.path?.trim() || undefined,
        dimension: draft.dimension,
        max_tokens: draft.max_tokens,
        secret_file: secretFile,
      };
      this.#writeConnections(conns);
      await this.releaseAll();
      return { ok: true };
    }

    if (req.op === "delete_connection") {
      if (!this.allowConnectionManagement) {
        throw Error("当前宿主禁用了页面连接管理");
      }
      const { role } = JSON.parse(req.payload ?? "{}") as { role: ConnectionRole };
      const conns = this.#readConnections();
      const prev = conns[role];
      if (prev?.secret_file && existsSync(join(this.secretsDir, prev.secret_file))) {
        unlinkSync(join(this.secretsDir, prev.secret_file));
      }
      delete conns[role];
      this.#writeConnections(conns);
      await this.releaseAll();
      return { ok: true };
    }

    if (req.op === "test_connection") {
      const draft = JSON.parse(req.payload ?? "{}") as ConnectionDraft;
      const saved = this.#readConnections()[draft.role];
      const baseUrl = draft.base_url?.trim() || saved?.base_url;
      const modelName = draft.model?.trim() || saved?.model;
      const apiKey =
        draft.api_key?.trim() || this.#readSecret(saved?.secret_file);
      if (!baseUrl || !modelName) throw Error("请先填写 Base URL 和模型名称");
      if (draft.role === "model") {
        const client = createOpenAIClient({ baseUrl, apiKey, timeoutMs: 15000 });
        const m = new OpenAIModel(client, modelName, {
          maxTokens: 256,
          extraBody: defaultModelExtraBody(modelName),
          allowModelAlias: true,
        });
        const reply = await m.complete("Reply with OK.", "ping");
        return { ok: true, detail: `响应正常 (${reply.slice(0, 40)})` };
      }
      if (draft.role === "embedding") {
        const client = createOpenAIClient({ baseUrl, apiKey, timeoutMs: 15000 });
        const emb = new OpenAIEmbeddingModel(client, modelName);
        const vecs = await emb.embed(["best-memory-health-check"]);
        return { ok: true, detail: `维度 ${vecs[0]?.length ?? 0}` };
      }
      const scorer = new HttpPairScorer({
        baseUrl,
        model: modelName,
        path: draft.path?.trim() || saved?.path || "/rerank",
        apiKey,
        timeoutMs: 15000,
      });
      const scores = await scorer.score("ping", ["pong"]);
      return { ok: true, detail: `重排分数 ${scores[0]?.toFixed(4) ?? "—"}` };
    }

    if (req.op === "save_db_connection") {
      if (!this.allowConnectionManagement) {
        throw Error("当前宿主禁用了页面连接管理");
      }
      const draft = JSON.parse(req.payload ?? "{}") as DbConnectionDraft;
      if (
        !["vector_db", "remote_http"].includes(draft.role) ||
        !draft.base_url?.trim()
      ) {
        throw Error("数据库连接必须包含合法角色与服务地址（Base URL）");
      }
      if (
        draft.role === "vector_db" &&
        draft.provider &&
        !["qdrant", "milvus", "http"].includes(draft.provider)
      ) {
        throw Error("外部向量库类型必须为 qdrant / milvus / http");
      }
      const conns = this.#readConnections();
      conns.db_connections ??= {};
      const prev = conns.db_connections[draft.role];
      let secretFile = prev?.secret_file;
      if (draft.api_key && draft.api_key.trim()) {
        if (secretFile && existsSync(join(this.secretsDir, secretFile))) {
          unlinkSync(join(this.secretsDir, secretFile));
        }
        secretFile = `db-${draft.role}-${randomBytes(12).toString("hex")}.key`;
        writeFileSync(join(this.secretsDir, secretFile), draft.api_key.trim(), {
          mode: 0o600,
        });
      }
      conns.db_connections[draft.role] = {
        role: draft.role,
        provider:
          draft.role === "remote_http"
            ? "best_memory_http"
            : draft.provider ?? prev?.provider ?? "qdrant",
        base_url: draft.base_url.trim(),
        collection: draft.collection?.trim() || undefined,
        db_name: draft.db_name?.trim() || undefined,
        dimension:
          typeof draft.dimension === "number" && draft.dimension > 0
            ? Math.trunc(draft.dimension)
            : undefined,
        tenant_id: draft.tenant_id?.trim() || undefined,
        secret_file: secretFile,
      };
      this.#writeConnections(conns);
      await this.releaseAll();
      return { ok: true };
    }

    if (req.op === "delete_db_connection") {
      if (!this.allowConnectionManagement) {
        throw Error("当前宿主禁用了页面连接管理");
      }
      const { role } = JSON.parse(req.payload ?? "{}") as { role: DbConnectionRole };
      const conns = this.#readConnections();
      const prev = conns.db_connections?.[role];
      if (prev?.secret_file && existsSync(join(this.secretsDir, prev.secret_file))) {
        unlinkSync(join(this.secretsDir, prev.secret_file));
      }
      if (conns.db_connections) {
        delete conns.db_connections[role];
      }
      this.#writeConnections(conns);
      await this.releaseAll();
      return { ok: true };
    }

    if (req.op === "test_db_connection") {
      const draft = JSON.parse(req.payload ?? "{}") as DbConnectionDraft;
      const saved = this.#readConnections().db_connections?.[draft.role];
      const baseUrl = draft.base_url?.trim() || saved?.base_url;
      const apiKey = draft.api_key?.trim() || this.#readSecret(saved?.secret_file);
      if (!baseUrl) throw Error("请先填写数据库服务地址（Base URL）");

      if (draft.role === "remote_http") {
        const clean = baseUrl.replace(/[/]+$/, "");
        const headers: Record<string, string> = apiKey
          ? { authorization: `Bearer ${apiKey}` }
          : {};
        const res = await fetch(`${clean}/health`, {
          method: "GET",
          headers,
          signal: AbortSignal.timeout(12000),
        });
        if (!res.ok) throw Error(`远端记忆服务 HTTP ${res.status}`);
        const text = await res.text();
        return { ok: true, detail: `服务可达 (${text.slice(0, 80) || "OK"})` };
      }

      const provider = (draft.provider ?? saved?.provider ?? "qdrant") as ExternalVectorProvider;
      const collection = draft.collection?.trim() || saved?.collection || "best_memory";
      if (provider === "qdrant") {
        const idx = new QdrantVectorIndex({
          baseUrl,
          collection,
          apiKey,
          dimension: draft.dimension ?? saved?.dimension,
          timeoutMs: 12000,
        });
        return idx.healthCheck();
      }
      if (provider === "milvus") {
        const idx = new MilvusVectorIndex({
          baseUrl,
          collection,
          dbName: draft.db_name?.trim() || saved?.db_name,
          token: apiKey,
          dimension: draft.dimension ?? saved?.dimension,
          timeoutMs: 12000,
        });
        return idx.healthCheck();
      }
      const idx = new HttpVectorIndex({
        baseUrl,
        collection,
        apiKey,
        timeoutMs: 12000,
      });
      return idx.healthCheck();
    }

    if (req.op === "sync_vectors" || req.op === "rebuild_vectors") {
      const runtime = await this.ensureRuntime(scope);
      if (!runtime.vectorActive || !runtime.vectorIndex) {
        throw Error("当前未启用向量索引（请先配置 Embedding 连接并选用支持向量的预设）");
      }
      const started = performance.now();
      const spaces = this.#listAllSpaces(runtime, scope);
      if (req.op === "rebuild_vectors") {
        // Reset vector consumer offsets so every existing source/memory is re-embedded
        if (
          runtime.storageMode === "sqlite" &&
          runtime.sqlitePath !== ":memory:" &&
          existsSync(runtime.sqlitePath)
        ) {
          const db = new DatabaseSync(runtime.sqlitePath);
          try {
            db.exec("DELETE FROM offsets WHERE consumer='vector'; DELETE FROM vectors;");
          } finally {
            db.close();
          }
        }
        if (
          runtime.vectorBackend === "sqlite" &&
          runtime.vectorTarget !== ":memory:" &&
          existsSync(runtime.vectorTarget)
        ) {
          const vdb = new DatabaseSync(runtime.vectorTarget);
          try {
            vdb.exec("DELETE FROM vector_chunks;");
          } finally {
            vdb.close();
          }
        }
      }
      for (const sp of spaces) {
        const access = this.accessFor(sp);
        await runtime.app.engine.syncIndex(access, sp);
      }
      const dbStatus = this.#collectDbStatus(runtime, true);
      return {
        ok: true,
        spaces: spaces.length,
        vectorChunks: dbStatus.vectorChunks,
        elapsedMs: Math.round(performance.now() - started),
      };
    }

    if (req.op === "test_recall") {
      const { query, budget, limit } = JSON.parse(req.payload ?? "{}") as {
        query: string;
        budget?: number;
        limit?: number;
      };
      const started = performance.now();
      const hits = await this.recallFor({ scope, query, budget, limit });
      const items: RecallEvidenceItem[] = hits.map((h) => ({
        id: isSource(h.ref) ? h.ref.sourceId : h.ref.memoryId,
        kind: isSource(h.ref) ? "source" : "memory",
        layer: h.layer ?? "source",
        title: h.title,
        speaker: h.speaker,
        subject: h.subject,
        score: h.score,
        text: h.text,
        occurredAt: h.occurredAt,
        version: isSource(h.ref) ? h.ref.sourceVersion : h.ref.version,
      }));
      return { items, elapsedMs: Math.round(performance.now() - started) };
    }

    if (req.op === "observe_manual") {
      const { speaker, text } = JSON.parse(req.payload ?? "{}") as {
        speaker: string;
        text: string;
      };
      if (!text?.trim()) throw Error("记忆正文不能为空");
      const id = `manual-${Date.now()}-${randomBytes(4).toString("hex")}`;
      const receipts = await this.observeMessage({
        scope,
        sourceId: id,
        speaker: speaker || "user",
        text: text.trim(),
      });
      return { ok: true, count: receipts.length };
    }

    if (req.op === "list_memories") {
      const runtime = await this.ensureRuntime(scope);
      const space = this.spaceFor(scope);
      const access = this.accessFor(space);
      const refs = runtime.app.engine.store.candidates(access).slice(-50).reverse();
      const statesByTarget = new Map<
        string,
        ReturnType<typeof runtime.app.engine.store.listDeliveryStates>
      >();
      for (const st of runtime.app.engine.store.listDeliveryStates(access)) {
        const k = `${st.targetKind}|${st.targetId}`;
        const list = statesByTarget.get(k) ?? [];
        list.push(st);
        statesByTarget.set(k, list);
      }
      const sid = scope.startsWith("session:") ? scope.slice(8) : undefined;
      const items: RecallEvidenceItem[] = [];
      for (const ref of refs) {
        const row = runtime.app.engine.store.get(ref);
        if (!row || row.withdrawn) continue;
        if (isSource(ref)) {
          const src = row as Source;
          const delivery = resolveEffectiveDelivery({
            targetKind: "source",
            textLength: (src.text ?? "").length,
            states: statesByTarget.get(`source|${ref.sourceId}`) ?? [],
            policy: DEFAULT_DELIVERY_POLICY,
            sessionId: sid,
          });
          items.push({
            id: ref.sourceId,
            kind: "source",
            layer: "source",
            title: src.speaker,
            speaker: src.speaker,
            subject: src.speaker,
            score: 1,
            text: src.text ?? "",
            occurredAt: src.occurredAt,
            version: ref.sourceVersion,
            deliveryMode: delivery.mode,
            deliverySource: delivery.source,
            deliveryReason: delivery.reason,
          });
        } else {
          const rec = row as MemoryRecord;
          const ev = await runtime.app.engine.readEvidence(access, ref);
          const bodyText = ev?.text ?? rec.content ?? "";
          const delivery = resolveEffectiveDelivery({
            targetKind: "memory",
            layer: rec.layer,
            textLength: bodyText.length,
            states: statesByTarget.get(`memory|${ref.memoryId}`) ?? [],
            policy: DEFAULT_DELIVERY_POLICY,
            sessionId: sid,
          });
          items.push({
            id: ref.memoryId,
            kind: "memory",
            layer: rec.layer,
            title: rec.title,
            speaker: rec.speaker,
            subject: rec.subject,
            score: 1,
            text: bodyText,
            occurredAt: rec.occurredAt,
            version: ref.version,
            deliveryMode: delivery.mode,
            deliverySource: delivery.source,
            deliveryReason: delivery.reason,
          });
        }
      }
      return { items };
    }

    if (req.op === "set_delivery_mode") {
      const { kind, id, mode, clearManual, reason } = JSON.parse(
        req.payload ?? "{}",
      ) as {
        kind: "memory" | "source";
        id: string;
        mode?: DeliveryMode;
        clearManual?: boolean;
        reason?: string;
      };
      if (!id || !["memory", "source"].includes(kind)) {
        throw Error("需要指定有效的记忆类型与 ID");
      }
      const runtime = await this.ensureRuntime(scope);
      const space = this.spaceFor(scope);
      const access = this.accessFor(space);
      if (clearManual) {
        clearDeliveryMode(runtime.app.engine, access, {
          space,
          targetKind: kind,
          targetId: id,
          authority: "manual",
        });
      } else {
        if (!mode) throw Error("缺少投递档位 mode");
        setDeliveryMode(runtime.app.engine, access, {
          space,
          targetKind: kind,
          targetId: id,
          mode,
          authority: "manual",
          lifetime: "persistent",
          reason: reason ?? "owner manual override via DSH UI",
        });
      }
      this.#assembledContextCache.clear();
      return { ok: true };
    }

    if (req.op === "run_dreaming") {
      const runtime = await this.ensureRuntime(scope);
      const space = this.spaceFor(scope);
      const access = this.accessFor(space);
      const report = await runDreamingConsolidation(
        runtime.app.engine,
        access,
        space,
        {
          model: runtime.app.engine.config.model,
          policy: DEFAULT_DELIVERY_POLICY,
        },
      );
      this.#assembledContextCache.clear();
      return report;
    }

    if (req.op === "withdraw_memory") {
      const { kind, id, version, tenantId, spaceId, layer, connectionId } =
        JSON.parse(req.payload ?? "{}") as {
          kind: "source" | "memory";
          id: string;
          version: string | number;
          tenantId?: string;
          spaceId?: string;
          layer?: string;
          connectionId?: string;
        };
      await this.withdrawFor({
        scope,
        kind,
        id,
        version,
        tenantId,
        spaceId,
        layer,
        connectionId,
      });
      return { ok: true };
    }

    if (req.op === "release") {
      await this.releaseAll();
      return { ok: true };
    }

    if (req.op === "view/list") {
      const { path: rawPath } = JSON.parse(req.payload ?? "{}") as {
        path?: string;
      };
      const targetPath =
        rawPath && rawPath.startsWith("/") ? rawPath.replace(/[/]+$/, "") || "/" : "/";
      const effective = this.effectiveConfig(scope);
      const activeViewPlugins = this.#activeViewPlugins(effective);
      const { runtime, access, view } = await this.#openView(scope);
      const joinPath = (dir: string, name: string) =>
        dir === "/" ? "/" + name : dir + "/" + name;
      const parent =
        targetPath === "/"
          ? null
          : targetPath.slice(0, targetPath.lastIndexOf("/")) || "/";

      if (targetPath === "/sources") {
        const refs = runtime.app.engine.store
          .candidates(access)
          .filter(isSource)
          .slice(-50)
          .reverse();
        const entries: ViewFileEntry[] = refs.map((ref) => {
          const row = runtime.app.engine.store.get(ref) as Source | undefined;
          return {
            name: `${ref.sourceId}.md`,
            path: `/sources/${ref.sourceId}.md`,
            type: "file",
            description: `${row?.speaker ?? "source"} · v${ref.sourceVersion}`,
          };
        });
        entries.push({
          name: "index.md",
          path: "/sources/index.md",
          type: "file",
          synthetic: true,
          description: "原始来源目录索引",
        });
        const res: ViewListResult = {
          path: targetPath,
          parent,
          entries,
          activeViewPlugins,
        };
        return res;
      }

      const rawEntries = await view.list(targetPath);
      const entries: ViewFileEntry[] = rawEntries.map((e) => ({
        name: e.name,
        path: joinPath(targetPath, e.name),
        type: e.type,
        description: e.description,
        synthetic: e.synthetic,
      }));
      if (targetPath === "/" && !entries.some((e) => e.name === "sources")) {
        entries.unshift({
          name: "sources",
          path: "/sources",
          type: "directory",
          description: "原始观察消息（L0 Sources）",
        });
      }
      const res: ViewListResult = {
        path: targetPath,
        parent,
        entries,
        activeViewPlugins,
      };
      return res;
    }

    if (req.op === "storage/list") {
      const { path: rawPath, allSpaces } = JSON.parse(req.payload ?? "{}") as {
        path?: string;
        allSpaces?: boolean;
      };
      return this.#listStorage(scope, rawPath, Boolean(allSpaces));
    }

    if (req.op === "storage/read") {
      const { path: rawPath, allSpaces } = JSON.parse(req.payload ?? "{}") as {
        path?: string;
        allSpaces?: boolean;
      };
      return this.#readStorage(scope, rawPath ?? "", Boolean(allSpaces));
    }

    if (req.op === "view/read") {
      const { path: rawPath } = JSON.parse(req.payload ?? "{}") as {
        path?: string;
      };
      if (!rawPath || !rawPath.startsWith("/")) {
        throw Error("需要绝对视图路径");
      }
      const { runtime, access, view } = await this.#openView(scope);
      let content = "";
      if (rawPath === "/sources/index.md") {
        const refs = runtime.app.engine.store
          .candidates(access)
          .filter(isSource)
          .slice(-50)
          .reverse();
        const lines = ["# sources", ""];
        for (const ref of refs) {
          const row = runtime.app.engine.store.get(ref) as Source | undefined;
          lines.push(
            `- [${ref.sourceId}.md](./${encodeURIComponent(ref.sourceId + ".md")}) — ${row?.speaker ?? "source"} (${(row?.text ?? "").slice(0, 60)})`,
          );
        }
        content = lines.join(String.fromCharCode(10)) + String.fromCharCode(10);
      } else if (rawPath.startsWith("/sources/") && rawPath.endsWith(".md")) {
        const id = rawPath.slice("/sources/".length, -3);
        const ref = runtime.app.engine.store
          .candidates(access)
          .filter(isSource)
          .find((r) => r.sourceId === id);
        if (!ref) throw Error("未找到对应来源文件");
        const ev = await runtime.app.engine.readEvidence(access, ref);
        if (!ev) throw Error("来源已撤回或不可读");
        content = [
          `# Source: ${ref.sourceId}`,
          "",
          `- speaker: ${ev.speaker}`,
          `- version: ${ref.sourceVersion}`,
          ...(ev.occurredAt ? [`- occurred_at: ${ev.occurredAt}`] : []),
          "",
          ev.text,
          "",
        ].join(String.fromCharCode(10));
      } else {
        content = await view.read(rawPath);
      }
      const res: ViewReadResult = {
        path: rawPath,
        content,
        bytes: Buffer.byteLength(content, "utf8"),
      };
      return res;
    }

    if (req.op === "ai/preview") {
      const { query } = JSON.parse(req.payload ?? "{}") as { query?: string };
      const effective = this.effectiveConfig(scope);
      const activeViewPlugins = this.#activeViewPlugins(effective);
      let recalledCount = 0;
      let recalledHitsOverride: Evidence[] | null | undefined =
        undefined;
      let queryUsed: string | null = null;
      if (query && query.trim()) {
        queryUsed = query.trim();
        const hits = await this.recallFor({
          scope,
          query: queryUsed,
          budget: Math.min(effective.memory.budget_chars, 6000),
          limit: Math.min(effective.memory.limit, 8),
        });
        recalledCount = hits.length;
        recalledHitsOverride = hits.length ? hits : null;
      } else if (scope.startsWith("session:")) {
        const cached = this.#sessionTurnCache.get(scope.slice(8));
        if (cached) {
          queryUsed = cached.query;
          recalledCount = cached.hits.length;
        }
      }
      const systemPromptText = await this.resolveSystemContext({
        scope,
        query: queryUsed ?? undefined,
        recalledHitsOverride,
      });
      const { view } = await this.#openView(scope);
      const rootIndexMarkdown = await view.read("/memory/index.md");
      const tools = effective.host.memory.allow_agent_tools
        ? [
            { name: "memory_recall", description: "按授权范围检索相关记忆与来源依据" },
            { name: "memory_observe", description: "显式记录一条可追溯观察" },
            { name: "memory_facts", description: "查询经过冲突消解的结构化事实" },
            { name: "memory_withdraw", description: "按版本撤回指定来源或派生记忆" },
            { name: "memory_status", description: "查看生效预设、空间和条目统计" },
          ]
        : [];
      const preview: AiContextPreview = {
        scope,
        preset: effective.memory.preset,
        enabled: effective.host.memory.enabled,
        autoRecall: effective.host.memory.auto_recall,
        autoObserve: effective.host.memory.auto_observe,
        queryUsed,
        systemPromptText,
        recalledCount,
        activeViewPlugins,
        tools,
        rootIndexMarkdown,
      };
      return preview;
    }

    throw Error("不支持的操作: " + req.op);
  }

  async releaseAll() {
    const entries = [...this.#runtimes.values()];
    this.#runtimes.clear();
    this.#assembledContextCache.clear();
    for (const entry of entries) {
      try {
        await entry.app.close();
      } catch {
        // ignore
      }
      try {
        await entry.vectorIndex?.close?.();
      } catch {
        // ignore
      }
    }
  }

  async close() {
    await this.releaseAll();
  }
}
