import { createHash, randomUUID } from "node:crypto";
import { DatabaseSync } from "node:sqlite";
import type { Candidate } from "./fusion.mjs";
import {
  MemoryRef,
  type ReadScope,
  type Ref,
  SourceRef,
  SpaceRef,
  isSource,
  positive,
  refKey,
  spaceKey,
} from "./models.mjs";
import type { VectorIndex } from "./ports.mjs";
import type { VectorChunk } from "./storage.mjs";
import { cosine } from "./text.mjs";

function reviveRef(raw: unknown): Ref | undefined {
  if (!raw || typeof raw !== "object") return undefined;
  const obj = raw as Record<string, unknown>;
  const sp = obj.space as Record<string, unknown> | undefined;
  if (!sp || typeof sp.tenantId !== "string" || typeof sp.spaceId !== "string") {
    return undefined;
  }
  const space = new SpaceRef(sp.tenantId, sp.spaceId);
  if (
    typeof obj.sourceId === "string" &&
    typeof obj.connectionId === "string" &&
    typeof obj.sourceVersion === "string"
  ) {
    return new SourceRef(space, obj.connectionId, obj.sourceId, obj.sourceVersion);
  }
  if (typeof obj.memoryId === "string" && typeof obj.version === "number") {
    return new MemoryRef(space, obj.memoryId, obj.version);
  }
  return undefined;
}

function serializeRef(ref: Ref): Record<string, unknown> {
  const space = {
    tenantId: ref.space.tenantId,
    spaceId: ref.space.spaceId,
  };
  if (isSource(ref)) {
    return {
      space,
      connectionId: ref.connectionId,
      sourceId: ref.sourceId,
      sourceVersion: ref.sourceVersion,
    };
  }
  return {
    space,
    memoryId: ref.memoryId,
    version: ref.version,
  };
}

function deterministicUuid(input: string): string {
  const hex = createHash("sha256").update(input).digest("hex").slice(0, 32);
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-5${hex.slice(13, 16)}-a${hex.slice(17, 20)}-${hex.slice(20, 32)}`;
}

function escapeMilvusString(value: string): string {
  const bs = String.fromCharCode(92);
  return value.replaceAll(bs, bs + bs).replaceAll('"', bs + '"');
}

async function fetchJson<T>(
  fetcher: typeof fetch,
  url: string,
  init: RequestInit,
  timeoutMs: number,
  label: string,
): Promise<{ status: number; data: T }> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  timer.unref?.();
  try {
    const res = await fetcher(url, { ...init, signal: controller.signal });
    const text = await res.text();
    let parsed: unknown = {};
    if (text.trim()) {
      try {
        parsed = JSON.parse(text);
      } catch {
        parsed = { raw: text };
      }
    }
    if (!res.ok) {
      const detail =
        typeof (parsed as { status?: { error?: string } })?.status?.error ===
        "string"
          ? (parsed as { status: { error: string } }).status.error
          : typeof (parsed as { message?: string })?.message === "string"
            ? (parsed as { message: string }).message
            : text.slice(0, 200);
      const err = new Error(
        `${label} HTTP ${res.status}${detail ? `: ${detail}` : ""}`,
      ) as Error & { status?: number };
      err.status = res.status;
      throw err;
    }
    return { status: res.status, data: parsed as T };
  } finally {
    clearTimeout(timer);
  }
}

export class InMemoryVectorIndex implements VectorIndex {
  readonly #entries = new Map<
    string,
    { space: string; chunks: VectorChunk[] }
  >();

  constructor(readonly maxChunksPerRef = 64) {
    positive(maxChunksPerRef);
  }

  count(): number {
    return this.#entries.size;
  }

  upsert(ref: Ref, chunks: readonly VectorChunk[]) {
    if (chunks.length > this.maxChunksPerRef) {
      throw Error("Vector chunk count exceeds maxChunksPerRef");
    }
    this.#entries.set(refKey(ref), {
      space: spaceKey(ref.space),
      chunks: chunks.map((c) => ({ ...c, vector: [...c.vector] })),
    });
  }

  replaceSpace(space: SpaceRef, groups: readonly (readonly [Ref, readonly VectorChunk[]])[]) {
    const key = spaceKey(space);
    const next = new InMemoryVectorIndex(this.maxChunksPerRef);
    for (const [ref, chunks] of groups) {
      if (spaceKey(ref.space) !== key) throw Error("Vector space mismatch");
      next.upsert(ref, chunks);
    }
    for (const [id, entry] of this.#entries) if (entry.space === key) this.#entries.delete(id);
    for (const [id, entry] of next.#entries) this.#entries.set(id, entry);
  }

  remove(ref: Ref) {
    this.#entries.delete(refKey(ref));
  }

  hasChunks(scope: ReadScope): boolean {
    const spaces = new Set(scope.readSpaces.map(spaceKey));
    for (const entry of this.#entries.values()) {
      if (entry.chunks.length && spaces.has(entry.space)) return true;
    }
    return false;
  }

  search(
    scope: ReadScope,
    queryVector: readonly number[],
    limit: number,
    allowedRefs?: readonly Ref[],
  ): Candidate[] {
    positive(limit);
    const spaces = new Set(scope.readSpaces.map(spaceKey));
    const allowed = allowedRefs ? new Set(allowedRefs.map(refKey)) : undefined;
    const best = new Map<
      string,
      {
        ref: Ref;
        score: number;
        spans: { startChar: number; endChar: number }[];
      }
    >();
    for (const [key, entry] of this.#entries) {
      if (!spaces.has(entry.space)) continue;
      if (allowed && !allowed.has(key)) continue;
      for (const chunk of entry.chunks) {
        const score = cosine(chunk.vector, queryVector);
        const existing = best.get(key);
        if (score > 0 && (!existing || score > existing.score)) {
          best.set(key, {
            ref: chunk.ref,
            score,
            spans: [{ startChar: chunk.startChar, endChar: chunk.endChar }],
          });
        }
      }
    }
    return [...best.values()]
      .sort((a, b) => b.score - a.score)
      .slice(0, limit)
      .map((item) => ({
        ref: item.ref,
        score: item.score,
        channel: "vector",
        spans: item.spans,
      }));
  }

  close() {
    this.#entries.clear();
  }
}

interface CachedVectorEntry {
  readonly id: string;
  readonly chunks: readonly {
    readonly ref: Ref;
    readonly startChar: number;
    readonly endChar: number;
    readonly vector: Float32Array;
    readonly norm: number;
  }[];
}

export class SQLiteVectorIndex implements VectorIndex {
  readonly #db: DatabaseSync;
  readonly maxChunksPerRef: number;
  readonly resumeKey?: string;
  readonly #cache = new Map<string, Map<string, CachedVectorEntry>>();
  #dataVersion?: unknown;

  #toCached(id: string, parts: readonly VectorChunk[]): CachedVectorEntry {
    return {
      id,
      chunks: parts.map((chunk) => {
        const vector = Float32Array.from(chunk.vector);
        let sum = 0;
        for (let i = 0; i < vector.length; i++) sum += vector[i] * vector[i];
        return {
          ref: chunk.ref,
          startChar: chunk.startChar,
          endChar: chunk.endChar,
          vector,
          norm: Math.sqrt(sum),
        };
      }),
    };
  }

  #loadSpace(spaceId: string): Map<string, CachedVectorEntry> {
    const { data_version } = this.#db.prepare("PRAGMA data_version").get()!;
    if (data_version !== this.#dataVersion) {
      this.#dataVersion = data_version;
      this.#cache.clear();
    }
    let entries = this.#cache.get(spaceId);
    if (entries) return entries;
    entries = new Map();
    const stmt = this.#db.prepare(
      "SELECT id, data FROM vector_chunks WHERE space=?",
    );
    for (const row of stmt.iterate(spaceId)) {
      const id = String(row.id);
      const parts = JSON.parse(String(row.data)) as VectorChunk[];
      entries.set(id, this.#toCached(id, parts));
    }
    this.#cache.set(spaceId, entries);
    return entries;
  }

  constructor(path = ":memory:", maxChunksPerRef = 64, private readonly namespace = "") {
    positive(maxChunksPerRef);
    this.maxChunksPerRef = maxChunksPerRef;
    this.#db = new DatabaseSync(path);
    this.#db.exec(`
      PRAGMA busy_timeout=5000;
      CREATE TABLE IF NOT EXISTS vector_identity (id INTEGER PRIMARY KEY CHECK (id=1), key TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS vector_progress (
        space TEXT NOT NULL,
        generation TEXT NOT NULL,
        seq INTEGER NOT NULL,
        PRIMARY KEY (space, generation)
      );
      CREATE TABLE IF NOT EXISTS vector_chunks (
        space TEXT NOT NULL,
        id TEXT NOT NULL,
        data TEXT NOT NULL,
        PRIMARY KEY (space, id)
      );
    `);
    if (path !== ":memory:") {
      this.#db.prepare("INSERT OR IGNORE INTO vector_identity VALUES(1, ?)").run(randomUUID());
      const { key } = this.#db.prepare("SELECT key FROM vector_identity WHERE id=1").get()!;
      this.resumeKey = JSON.stringify([key, namespace]);
    }
  }

  #space(space: SpaceRef) {
    return this.namespace ? JSON.stringify([this.namespace, spaceKey(space)]) : spaceKey(space);
  }

  indexOffset(space: SpaceRef, generation: string) {
    const row = this.#db.prepare("SELECT seq FROM vector_progress WHERE space=? AND generation=?")
      .get(this.#space(space), generation);
    return Number(row?.seq ?? 0);
  }

  advanceIndex(space: SpaceRef, generation: string, seq: number) {
    this.#db.prepare("INSERT INTO vector_progress VALUES(?,?,?) ON CONFLICT(space,generation) DO UPDATE SET seq=max(seq,excluded.seq)")
      .run(this.#space(space), generation, seq);
  }

  replaceSpace(space: SpaceRef, groups: readonly (readonly [Ref, readonly VectorChunk[]])[]) {
    const key = this.#space(space);
    this.#db.exec("BEGIN IMMEDIATE");
    try {
      this.#db.prepare("DELETE FROM vector_chunks WHERE space=?").run(key);
      const insert = this.#db.prepare("INSERT INTO vector_chunks VALUES(?,?,?)");
      for (const [ref, parts] of groups) {
        if (this.#space(ref.space) !== key) throw Error("Vector space mismatch");
        if (parts.length > this.maxChunksPerRef) throw Error("Vector chunk count exceeds maxChunksPerRef");
        insert.run(key, refKey(ref), JSON.stringify(parts));
      }
      this.#db.exec("COMMIT");
      this.#cache.delete(key);
    } catch (error) {
      this.#db.exec("ROLLBACK");
      throw error;
    }
  }

  count(space?: SpaceRef): number {
    if (space) {
      const row = this.#db
        .prepare("SELECT count(*) AS c FROM vector_chunks WHERE space=?")
        .get(this.#space(space)) as { c: number };
      return Number(row?.c ?? 0);
    }
    if (this.namespace) {
      const row = this.#db
        .prepare("SELECT count(*) AS c FROM vector_chunks WHERE json_extract(space,'$[0]')=?")
        .get(this.namespace);
      return Number(row?.c ?? 0);
    }
    const row = this.#db
      .prepare("SELECT count(*) AS c FROM vector_chunks")
      .get() as { c: number };
    return Number(row?.c ?? 0);
  }

  upsert(ref: Ref, chunks: readonly VectorChunk[]) {
    if (chunks.length > this.maxChunksPerRef) {
      throw Error("Vector chunk count exceeds maxChunksPerRef");
    }
    const sk = this.#space(ref.space);
    const id = refKey(ref);
    this.#db
      .prepare("INSERT OR REPLACE INTO vector_chunks VALUES(?,?,?)")
      .run(sk, id, JSON.stringify(chunks));
    const cached = this.#cache.get(sk);
    if (cached) cached.set(id, this.#toCached(id, chunks));
  }

  remove(ref: Ref) {
    const sk = this.#space(ref.space);
    const id = refKey(ref);
    this.#db
      .prepare("DELETE FROM vector_chunks WHERE space=? AND id=?")
      .run(sk, id);
    this.#cache.get(sk)?.delete(id);
  }

  hasChunks(scope: ReadScope): boolean {
    const probe = this.#db.prepare(
      "SELECT 1 FROM vector_chunks WHERE space=? AND json_array_length(data)>0 LIMIT 1",
    );
    return scope.readSpaces.some((space) => probe.get(this.#space(space)) !== undefined);
  }

  search(
    scope: ReadScope,
    queryVector: readonly number[],
    limit: number,
    allowedRefs?: readonly Ref[],
  ): Candidate[] {
    positive(limit);
    const qVec = Float32Array.from(queryVector);
    let qSum = 0;
    for (let i = 0; i < qVec.length; i++) qSum += qVec[i] * qVec[i];
    const qNorm = Math.sqrt(qSum);
    if (qNorm === 0) return [];
    const allowed = allowedRefs ? new Set(allowedRefs.map(refKey)) : undefined;
    const best = new Map<
      string,
      {
        ref: Ref;
        score: number;
        spans: { startChar: number; endChar: number }[];
      }
    >();
    for (const space of scope.readSpaces) {
      const entries = this.#loadSpace(this.#space(space));
      for (const [key, entry] of entries) {
        if (allowed && !allowed.has(key)) continue;
        for (const chunk of entry.chunks) {
          if (chunk.norm === 0 || chunk.vector.length !== qVec.length) continue;
          let dot = 0;
          const vec = chunk.vector;
          for (let i = 0; i < vec.length; i++) dot += vec[i] * qVec[i];
          const score = dot / (chunk.norm * qNorm);
          const existing = best.get(key);
          if (score > 0 && (!existing || score > existing.score)) {
            best.set(key, {
              ref: chunk.ref,
              score,
              spans: [{ startChar: chunk.startChar, endChar: chunk.endChar }],
            });
          }
        }
      }
    }
    return [...best.values()]
      .sort((a, b) => b.score - a.score)
      .slice(0, limit)
      .map((item) => ({
        ref: item.ref,
        score: item.score,
        channel: "vector",
        spans: item.spans,
      }));
  }

  close() {
    this.#cache.clear();
    this.#db.close();
  }
}

export interface VectorHealthResult {
  ok: boolean;
  detail: string;
  count?: number;
}

export interface QdrantVectorIndexOptions {
  baseUrl: string;
  collection: string;
  apiKey?: string;
  dimension?: number;
  maxChunksPerRef?: number;
  timeoutMs?: number;
  fetchImpl?: typeof fetch;
}

/** Qdrant REST API VectorIndex adapter with strict tenant/space authorization filtering. */
export class QdrantVectorIndex implements VectorIndex {
  readonly #base: string;
  readonly #collection: string;
  readonly #headers: Record<string, string>;
  readonly #fetcher: typeof fetch;
  readonly #timeoutMs: number;
  readonly maxChunksPerRef: number;
  #ensuredDim?: number;

  constructor(readonly options: QdrantVectorIndexOptions) {
    this.#base = options.baseUrl.replace(/[/]+$/, "");
    this.#collection = encodeURIComponent(options.collection.trim());
    if (!this.#base || !this.#collection) {
      throw Error("QdrantVectorIndex requires baseUrl and collection");
    }
    this.maxChunksPerRef = options.maxChunksPerRef ?? 64;
    positive(this.maxChunksPerRef);
    this.#timeoutMs = options.timeoutMs ?? 15000;
    this.#fetcher = options.fetchImpl ?? globalThis.fetch;
    this.#headers = {
      "content-type": "application/json",
      ...(options.apiKey ? { "api-key": options.apiKey } : {}),
    };
  }

  async ensureCollection(dimension: number): Promise<void> {
    if (this.#ensuredDim === dimension) return;
    try {
      await fetchJson(
        this.#fetcher,
        `${this.#base}/collections/${this.#collection}`,
        { method: "GET", headers: this.#headers },
        this.#timeoutMs,
        "Qdrant",
      );
      this.#ensuredDim = dimension;
      return;
    } catch (err) {
      if ((err as { status?: number })?.status !== 404) throw err;
    }
    await fetchJson(
      this.#fetcher,
      `${this.#base}/collections/${this.#collection}`,
      {
        method: "PUT",
        headers: this.#headers,
        body: JSON.stringify({
          vectors: { size: dimension, distance: "Cosine" },
        }),
      },
      this.#timeoutMs,
      "Qdrant",
    );
    this.#ensuredDim = dimension;
  }

  async healthCheck(): Promise<VectorHealthResult> {
    try {
      const { data } = await fetchJson<{
        result?: { points_count?: number; status?: string };
      }>(
        this.#fetcher,
        `${this.#base}/collections/${this.#collection}`,
        { method: "GET", headers: this.#headers },
        this.#timeoutMs,
        "Qdrant",
      );
      const pts = data.result?.points_count;
      return {
        ok: true,
        detail: `集合 ${this.options.collection} 已就绪（状态 ${data.result?.status ?? "ok"}${typeof pts === "number" ? `，${pts} 个向量点` : ""}）`,
        count: typeof pts === "number" ? pts : undefined,
      };
    } catch (err) {
      if ((err as { status?: number })?.status === 404) {
        await fetchJson(
          this.#fetcher,
          `${this.#base}/collections`,
          { method: "GET", headers: this.#headers },
          this.#timeoutMs,
          "Qdrant",
        );
        return {
          ok: true,
          detail: `Qdrant 服务可达，集合 ${this.options.collection} 将在首次写入向量时自动创建`,
          count: 0,
        };
      }
      throw err;
    }
  }

  async upsert(ref: Ref, chunks: readonly VectorChunk[]): Promise<void> {
    if (chunks.length > this.maxChunksPerRef) {
      throw Error("Vector chunk count exceeds maxChunksPerRef");
    }
    const dim = chunks[0]?.vector.length ?? this.options.dimension;
    if (!dim) return;
    await this.ensureCollection(dim);
    await this.remove(ref);
    if (!chunks.length) return;
    const spKey = spaceKey(ref.space);
    const rKey = refKey(ref);
    const refPayload = serializeRef(ref);
    const points = chunks.map((chunk, idx) => ({
      id: deterministicUuid(`${spKey}:${rKey}:${idx}`),
      vector: [...chunk.vector],
      payload: {
        space: spKey,
        ref_key: rKey,
        ref: refPayload,
        start_char: chunk.startChar,
        end_char: chunk.endChar,
      },
    }));
    await fetchJson(
      this.#fetcher,
      `${this.#base}/collections/${this.#collection}/points?wait=true`,
      {
        method: "PUT",
        headers: this.#headers,
        body: JSON.stringify({ points }),
      },
      this.#timeoutMs,
      "Qdrant",
    );
  }

  async remove(ref: Ref): Promise<void> {
    try {
      await fetchJson(
        this.#fetcher,
        `${this.#base}/collections/${this.#collection}/points/delete?wait=true`,
        {
          method: "POST",
          headers: this.#headers,
          body: JSON.stringify({
            filter: {
              must: [
                { key: "space", match: { value: spaceKey(ref.space) } },
                { key: "ref_key", match: { value: refKey(ref) } },
              ],
            },
          }),
        },
        this.#timeoutMs,
        "Qdrant",
      );
    } catch (err) {
      if ((err as { status?: number })?.status === 404) return;
      throw err;
    }
  }

  async search(
    scope: ReadScope,
    queryVector: readonly number[],
    limit: number,
    allowedRefs?: readonly Ref[],
  ): Promise<Candidate[]> {
    positive(limit);
    const readSpaces = scope.readSpaces.map(spaceKey);
    if (!readSpaces.length) return [];
    if (allowedRefs && !allowedRefs.length) return [];

    const must: Record<string, unknown>[] = [
      readSpaces.length === 1
        ? { key: "space", match: { value: readSpaces[0] } }
        : { key: "space", match: { any: readSpaces } },
    ];
    if (allowedRefs) {
      must.push({
        key: "ref_key",
        match: { any: allowedRefs.map(refKey) },
      });
    }

    let rows: { score?: number; payload?: Record<string, unknown> }[] = [];
    try {
      const { data } = await fetchJson<{
        result?: { score?: number; payload?: Record<string, unknown> }[];
      }>(
        this.#fetcher,
        `${this.#base}/collections/${this.#collection}/points/search`,
        {
          method: "POST",
          headers: this.#headers,
          body: JSON.stringify({
            vector: [...queryVector],
            limit: Math.min(Math.max(limit * 4, 20), 256),
            with_payload: true,
            filter: { must },
          }),
        },
        this.#timeoutMs,
        "Qdrant",
      );
      rows = data.result ?? [];
    } catch (err) {
      if ((err as { status?: number })?.status === 404) return [];
      throw err;
    }

    const best = new Map<
      string,
      { ref: Ref; score: number; spans: { startChar: number; endChar: number }[] }
    >();
    for (const row of rows) {
      const score = Number(row.score ?? 0);
      if (!(score > 0) || !row.payload) continue;
      const ref = reviveRef(row.payload.ref);
      if (!ref || !scope.permits(ref, allowedRefs)) continue;
      const key = refKey(ref);
      const startChar = Number(row.payload.start_char ?? 0);
      const endChar = Number(row.payload.end_char ?? 0);
      const existing = best.get(key);
      if (!existing || score > existing.score) {
        best.set(key, {
          ref,
          score,
          spans: [{ startChar, endChar }],
        });
      }
    }
    return [...best.values()]
      .sort((a, b) => b.score - a.score)
      .slice(0, limit)
      .map((item) => ({
        ref: item.ref,
        score: item.score,
        channel: "vector",
        spans: item.spans,
      }));
  }
}

export interface MilvusVectorIndexOptions {
  baseUrl: string;
  collection: string;
  dbName?: string;
  token?: string;
  dimension?: number;
  maxChunksPerRef?: number;
  timeoutMs?: number;
  fetchImpl?: typeof fetch;
}

/** Milvus v2 RESTful API VectorIndex adapter with strict tenant/space authorization filtering. */
export class MilvusVectorIndex implements VectorIndex {
  readonly #base: string;
  readonly #collection: string;
  readonly #dbName?: string;
  readonly #headers: Record<string, string>;
  readonly #fetcher: typeof fetch;
  readonly #timeoutMs: number;
  readonly maxChunksPerRef: number;
  #ensuredDim?: number;

  constructor(readonly options: MilvusVectorIndexOptions) {
    this.#base = options.baseUrl.replace(/[/]+$/, "");
    this.#collection = options.collection.trim();
    this.#dbName = options.dbName?.trim() || undefined;
    if (!this.#base || !this.#collection) {
      throw Error("MilvusVectorIndex requires baseUrl and collection");
    }
    this.maxChunksPerRef = options.maxChunksPerRef ?? 64;
    positive(this.maxChunksPerRef);
    this.#timeoutMs = options.timeoutMs ?? 15000;
    this.#fetcher = options.fetchImpl ?? globalThis.fetch;
    this.#headers = {
      "content-type": "application/json",
      ...(options.token ? { authorization: `Bearer ${options.token}` } : {}),
    };
  }

  async #rpc<T = Record<string, unknown>>(
    path: string,
    payload: Record<string, unknown>,
  ): Promise<{ code: number; data?: T; message?: string }> {
    const body = this.#dbName ? { dbName: this.#dbName, ...payload } : payload;
    const { data } = await fetchJson<{
      code?: number;
      data?: T;
      message?: string;
    }>(
      this.#fetcher,
      `${this.#base}${path}`,
      {
        method: "POST",
        headers: this.#headers,
        body: JSON.stringify(body),
      },
      this.#timeoutMs,
      "Milvus",
    );
    return {
      code: typeof data.code === "number" ? data.code : 0,
      data: data.data,
      message: data.message,
    };
  }

  async ensureCollection(dimension: number): Promise<void> {
    if (this.#ensuredDim === dimension) return;
    const desc = await this.#rpc("/v2/vectordb/collections/describe", {
      collectionName: this.#collection,
    });
    if (desc.code === 0 && desc.data) {
      this.#ensuredDim = dimension;
      return;
    }
    const created = await this.#rpc("/v2/vectordb/collections/create", {
      collectionName: this.#collection,
      dimension,
      metricType: "COSINE",
      idType: "VarChar",
      autoID: false,
      primaryFieldName: "id",
      vectorFieldName: "vector",
      params: { max_length: "128" },
    });
    if (created.code !== 0) {
      throw Error(
        `Milvus create collection failed (${created.code}): ${created.message ?? ""}`,
      );
    }
    this.#ensuredDim = dimension;
  }

  async healthCheck(): Promise<VectorHealthResult> {
    const res = await this.#rpc<string[]>("/v2/vectordb/collections/list", {});
    if (res.code !== 0) {
      throw Error(`Milvus health check failed (${res.code}): ${res.message ?? ""}`);
    }
    const collections = Array.isArray(res.data) ? res.data : [];
    const exists = collections.includes(this.#collection);
    if (!exists) {
      return {
        ok: true,
        detail: `Milvus 服务可达（${collections.length} 个集合），集合 ${this.#collection} 将在首次写入向量时自动创建`,
        count: 0,
      };
    }
    const stats = await this.#rpc<{ rowCount?: number }>(
      "/v2/vectordb/collections/get_stats",
      { collectionName: this.#collection },
    );
    const count =
      typeof stats.data?.rowCount === "number" ? stats.data.rowCount : undefined;
    return {
      ok: true,
      detail: `Milvus 集合 ${this.#collection} 已就绪${typeof count === "number" ? `（${count} 条向量）` : ""}`,
      count,
    };
  }

  async upsert(ref: Ref, chunks: readonly VectorChunk[]): Promise<void> {
    if (chunks.length > this.maxChunksPerRef) {
      throw Error("Vector chunk count exceeds maxChunksPerRef");
    }
    const dim = chunks[0]?.vector.length ?? this.options.dimension;
    if (!dim) return;
    await this.ensureCollection(dim);
    await this.remove(ref);
    if (!chunks.length) return;
    const spKey = spaceKey(ref.space);
    const rKey = refKey(ref);
    const refJson = JSON.stringify(serializeRef(ref));
    const data = chunks.map((chunk, idx) => ({
      id: createHash("sha256")
        .update(`${spKey}:${rKey}:${idx}`)
        .digest("hex")
        .slice(0, 48),
      vector: [...chunk.vector],
      space: spKey,
      ref_key: rKey,
      ref_json: refJson,
      start_char: chunk.startChar,
      end_char: chunk.endChar,
    }));
    const res = await this.#rpc("/v2/vectordb/entities/upsert", {
      collectionName: this.#collection,
      data,
    });
    if (res.code !== 0) {
      throw Error(`Milvus upsert failed (${res.code}): ${res.message ?? ""}`);
    }
  }

  async remove(ref: Ref): Promise<void> {
    const filter = `space == "${escapeMilvusString(spaceKey(ref.space))}" && ref_key == "${escapeMilvusString(refKey(ref))}"`;
    const res = await this.#rpc("/v2/vectordb/entities/delete", {
      collectionName: this.#collection,
      filter,
    });
    if (res.code !== 0 && !/not found|not exist/i.test(res.message ?? "")) {
      throw Error(`Milvus delete failed (${res.code}): ${res.message ?? ""}`);
    }
  }

  async search(
    scope: ReadScope,
    queryVector: readonly number[],
    limit: number,
    allowedRefs?: readonly Ref[],
  ): Promise<Candidate[]> {
    positive(limit);
    const readSpaces = scope.readSpaces.map(spaceKey);
    if (!readSpaces.length) return [];
    if (allowedRefs && !allowedRefs.length) return [];

    const spaceFilter =
      readSpaces.length === 1
        ? `space == "${escapeMilvusString(readSpaces[0])}"`
        : `space in [${readSpaces.map((s) => `"${escapeMilvusString(s)}"`).join(",")}]`;
    const refFilter = allowedRefs
      ? ` && ref_key in [${allowedRefs.map((r) => `"${escapeMilvusString(refKey(r))}"`).join(",")}]`
      : "";
    const res = await this.#rpc<
      {
        distance?: number;
        score?: number;
        ref_json?: string;
        start_char?: number;
        end_char?: number;
      }[]
    >("/v2/vectordb/entities/search", {
      collectionName: this.#collection,
      data: [[...queryVector]],
      limit: Math.min(Math.max(limit * 4, 20), 256),
      filter: `${spaceFilter}${refFilter}`,
      outputFields: ["space", "ref_key", "ref_json", "start_char", "end_char"],
    });
    if (res.code !== 0) {
      if (/not found|not exist/i.test(res.message ?? "")) return [];
      throw Error(`Milvus search failed (${res.code}): ${res.message ?? ""}`);
    }
    const rows = Array.isArray(res.data) ? res.data : [];
    const best = new Map<
      string,
      { ref: Ref; score: number; spans: { startChar: number; endChar: number }[] }
    >();
    for (const row of rows) {
      const score = Number(row.distance ?? row.score ?? 0);
      if (!(score > 0) || typeof row.ref_json !== "string") continue;
      let parsed: unknown;
      try {
        parsed = JSON.parse(row.ref_json);
      } catch {
        continue;
      }
      const ref = reviveRef(parsed);
      if (!ref || !scope.permits(ref, allowedRefs)) continue;
      const key = refKey(ref);
      const startChar = Number(row.start_char ?? 0);
      const endChar = Number(row.end_char ?? 0);
      const existing = best.get(key);
      if (!existing || score > existing.score) {
        best.set(key, {
          ref,
          score,
          spans: [{ startChar, endChar }],
        });
      }
    }
    return [...best.values()]
      .sort((a, b) => b.score - a.score)
      .slice(0, limit)
      .map((item) => ({
        ref: item.ref,
        score: item.score,
        channel: "vector",
        spans: item.spans,
      }));
  }
}

export interface HttpVectorIndexOptions {
  baseUrl: string;
  collection?: string;
  apiKey?: string;
  maxChunksPerRef?: number;
  timeoutMs?: number;
  fetchImpl?: typeof fetch;
}

/** Generic HTTP JSON VectorIndex adapter for custom pgvector / internal vector services. */
export class HttpVectorIndex implements VectorIndex {
  readonly #base: string;
  readonly #collection: string;
  readonly #headers: Record<string, string>;
  readonly #fetcher: typeof fetch;
  readonly #timeoutMs: number;
  readonly maxChunksPerRef: number;

  constructor(readonly options: HttpVectorIndexOptions) {
    this.#base = options.baseUrl.replace(/[/]+$/, "");
    this.#collection = options.collection?.trim() || "best_memory";
    if (!this.#base) {
      throw Error("HttpVectorIndex requires baseUrl");
    }
    this.maxChunksPerRef = options.maxChunksPerRef ?? 64;
    positive(this.maxChunksPerRef);
    this.#timeoutMs = options.timeoutMs ?? 15000;
    this.#fetcher = options.fetchImpl ?? globalThis.fetch;
    this.#headers = {
      "content-type": "application/json",
      ...(options.apiKey ? { authorization: `Bearer ${options.apiKey}` } : {}),
    };
  }

  async healthCheck(): Promise<VectorHealthResult> {
    const { data } = await fetchJson<{
      ok?: boolean;
      status?: string;
      count?: number;
      detail?: string;
    }>(
      this.#fetcher,
      `${this.#base}/health?collection=${encodeURIComponent(this.#collection)}`,
      { method: "GET", headers: this.#headers },
      this.#timeoutMs,
      "HTTP Vector",
    );
    return {
      ok: data.ok ?? true,
      detail:
        data.detail ??
        `HTTP 向量服务正常（集合 ${this.#collection}${typeof data.count === "number" ? `，${data.count} 条` : ""}）`,
      count: typeof data.count === "number" ? data.count : undefined,
    };
  }

  async upsert(ref: Ref, chunks: readonly VectorChunk[]): Promise<void> {
    if (chunks.length > this.maxChunksPerRef) {
      throw Error("Vector chunk count exceeds maxChunksPerRef");
    }
    await fetchJson(
      this.#fetcher,
      `${this.#base}/upsert`,
      {
        method: "POST",
        headers: this.#headers,
        body: JSON.stringify({
          collection: this.#collection,
          space: spaceKey(ref.space),
          refKey: refKey(ref),
          ref: serializeRef(ref),
          chunks: chunks.map((c) => ({
            startChar: c.startChar,
            endChar: c.endChar,
            vector: [...c.vector],
          })),
        }),
      },
      this.#timeoutMs,
      "HTTP Vector",
    );
  }

  async remove(ref: Ref): Promise<void> {
    await fetchJson(
      this.#fetcher,
      `${this.#base}/remove`,
      {
        method: "POST",
        headers: this.#headers,
        body: JSON.stringify({
          collection: this.#collection,
          space: spaceKey(ref.space),
          refKey: refKey(ref),
        }),
      },
      this.#timeoutMs,
      "HTTP Vector",
    );
  }

  async search(
    scope: ReadScope,
    queryVector: readonly number[],
    limit: number,
    allowedRefs?: readonly Ref[],
  ): Promise<Candidate[]> {
    positive(limit);
    const readSpaces = scope.readSpaces.map(spaceKey);
    if (!readSpaces.length) return [];
    if (allowedRefs && !allowedRefs.length) return [];
    const { data } = await fetchJson<{
      results?: {
        ref?: unknown;
        score?: number;
        spans?: { startChar: number; endChar: number }[];
      }[];
    }>(
      this.#fetcher,
      `${this.#base}/search`,
      {
        method: "POST",
        headers: this.#headers,
        body: JSON.stringify({
          collection: this.#collection,
          spaces: readSpaces,
          vector: [...queryVector],
          limit,
          allowedRefs: allowedRefs?.map(refKey),
        }),
      },
      this.#timeoutMs,
      "HTTP Vector",
    );
    const out: Candidate[] = [];
    for (const item of data.results ?? []) {
      const score = Number(item.score ?? 0);
      if (!(score > 0)) continue;
      const ref = reviveRef(item.ref);
      if (!ref || !scope.permits(ref, allowedRefs)) continue;
      out.push({
        ref,
        score,
        channel: "vector",
        spans: item.spans?.length ? item.spans : undefined,
      });
    }
    return out.sort((a, b) => b.score - a.score).slice(0, limit);
  }
}
