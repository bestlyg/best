import { createHash, randomBytes } from "node:crypto";
import {
  existsSync,
  mkdirSync,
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
  builtinRegistry,
  createOpenAIClient,
  defaultConfig,
  isSource,
  qwen38Config,
  readFacts,
  recommendedConfig,
  type EmbeddingModel,
  type Evidence,
  type EvidenceComposer,
  type EvidenceExpander,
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
  type StorageMode,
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
  readonly #sessionTurnCache = new Map<string, { query: string; text: string; updatedAt: number }>();
  readonly #diagnostics: string[] = [];

  constructor(
    readonly options: MemoryHostOptions = {},
    readonly listExtraScopes?: () => ScopeSummary[],
    readonly resolveSessionWorkspace?: (sessionId: string) => string | undefined,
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
    kind: "source" | "memory";
    id: string;
    version: string | number;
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
    if (params.kind === "source") {
      const nextVersion = `${params.version}-withdrawn-${Date.now()}`;
      return runtime.app.engine.observe(access, space, [
        {
          ref: new SourceRef(space, "inline", params.id, nextVersion),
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
        layer: "episode",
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
        return;
      }
      const lines = hits.map(
        (h, i) =>
          `${i + 1}. [${h.layer ?? "source"}] (${h.speaker}${h.occurredAt ? " · " + h.occurredAt : ""}) ${h.text}`,
      );
      this.#sessionTurnCache.set(sessionId, {
        query,
        text: lines.join(String.fromCharCode(10)),
        updatedAt: Date.now(),
      });
    } catch (err) {
      this.recordDiagnostic(
        `auto-recall error: ${err instanceof Error ? err.message : String(err)}`,
      );
    }
  }

  getCachedAutoRecall(sessionId: string): string | undefined {
    return this.#sessionTurnCache.get(sessionId)?.text;
  }

  formatSystemContext(
    scope: string,
    workspaceScope?: string,
    recalledOverride?: { text: string; count: number } | null,
  ): string {
    const eff = this.effectiveConfig(scope, workspaceScope);
    if (!eff.host.memory.enabled) return "";
    const sid = scope.startsWith("session:") ? scope.slice(8) : undefined;
    const recalledText =
      recalledOverride !== undefined
        ? recalledOverride?.text
        : sid
          ? this.getCachedAutoRecall(sid)
          : undefined;
    const header =
      "BestMemory is active for this session (preset: " +
      eff.memory.preset +
      "). Use memory_recall / memory_observe / memory_facts / memory_withdraw for verifiable long-term memory, and direct users to DSH 左侧栏 → 记忆配置 for memory settings.";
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

    if (req.op === "snapshot" || req.op === "session/info") {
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
      const items: RecallEvidenceItem[] = [];
      for (const ref of refs) {
        const row = runtime.app.engine.store.get(ref);
        if (!row || row.withdrawn) continue;
        if (isSource(ref)) {
          const src = row as Source;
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
          });
        } else {
          const rec = row as MemoryRecord;
          const ev = await runtime.app.engine.readEvidence(access, ref);
          items.push({
            id: ref.memoryId,
            kind: "memory",
            layer: rec.layer,
            title: rec.title,
            speaker: rec.speaker,
            subject: rec.subject,
            score: 1,
            text: ev?.text ?? rec.content ?? "",
            occurredAt: rec.occurredAt,
            version: ref.version,
          });
        }
      }
      return { items };
    }

    if (req.op === "withdraw_memory") {
      const { kind, id, version } = JSON.parse(req.payload ?? "{}") as {
        kind: "source" | "memory";
        id: string;
        version: string | number;
      };
      await this.withdrawFor({ scope, kind, id, version });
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
      let recalledOverride: { text: string; count: number } | null | undefined =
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
        if (hits.length) {
          const text = hits
            .map(
              (h, i) =>
                `${i + 1}. [${h.layer ?? "source"}] (${h.speaker}${h.occurredAt ? " · " + h.occurredAt : ""}) ${h.text}`,
            )
            .join(String.fromCharCode(10));
          recalledOverride = { text, count: hits.length };
        } else {
          recalledOverride = null;
        }
      } else if (scope.startsWith("session:")) {
        const cached = this.#sessionTurnCache.get(scope.slice(8));
        if (cached) {
          queryUsed = cached.query;
          recalledCount = cached.text.split(String.fromCharCode(10)).filter((l) => /^\d+\.\s\[/.test(l)).length;
        }
      }
      const systemPromptText = this.formatSystemContext(
        scope,
        undefined,
        recalledOverride,
      );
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
