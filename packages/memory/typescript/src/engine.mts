import type { CandidateFusion } from "./fusion.mjs";
import { type Chunker, embeddingText } from "./chunking.mjs";
import { eligible } from "./eligibility.mjs";
import { AsyncLocalStorage } from "node:async_hooks";
import {
  type CommitReceipt,
  type ChangeEvent,
  type Evidence,
  type MemoryRecord,
  type ObserveOptions,
  type ReadOptions,
  type RecallOptions,
  type Ref,
  type Revision,
  type RuntimeState,
  type Source,
  type SourceConnection,
  type SourceQuery,
  type SpaceRef,
  AccessContext,
  ReadScope,
  PermissionDenied,
  identity,
  nonempty,
  refKey,
  isSource,
  spaceKey,
  time,
  validateRecord,
  MemoryRef,
  VersionConflict,
} from "./models.mjs";
import type {
  DependencyPolicy,
  EmbeddingModel,
  EvidenceComposer,
  MemoryFileStore,
  Model,
  Notification,
  Ranker,
  Retriever,
  SourceProvider,
  SpaceProcessor,
  VectorIndex,
} from "./ports.mjs";
import type { RecallPipeline } from "./plugins/composers.mjs";
import { Sources } from "./sources.mjs";
import { EvidenceReader } from "./evidence.mjs";
import {
  SQLiteSemanticStore,
  type PreparedWrite,
  type VectorChunk,
} from "./storage.mjs";
import { chunks, cosine } from "./text.mjs";
import { recall } from "./retrieval.mjs";
export interface EngineConfig {
  files?: MemoryFileStore;
  store?: SQLiteSemanticStore;
  path?: string;
  connections?: SourceConnection[];
  providers?: SourceProvider[];
  processors?: Record<string, SpaceProcessor>;
  eagerProcessors?: string[];
  dependencies?: Record<string, string[]>;
  embedding?: EmbeddingModel;
  model?: Model;
  chunker?: Chunker;
  fusion?: CandidateFusion;
  chunkSize?: number;
  overlap?: number;
  reranker?: Ranker;
  retrievers?: Retriever[];
  composer?: EvidenceComposer;
  vectors?: VectorIndex;
  dependencyPolicy?: DependencyPolicy;
  recallPipeline?: RecallPipeline;
  excerpt?: boolean;
  onEvent?: (event: Notification) => void;
}
export class MemoryEngine {
  readonly store: SQLiteSemanticStore;
  readonly reader: EvidenceReader;
  readonly config: EngineConfig;
  readonly sources: Sources;
  readonly #context = new AsyncLocalStorage<{ active: boolean }>();
  #state: RuntimeState = "new";
  #active = 0;
  readonly #consumers = new Map<string, Promise<void>>();
  #drained?: () => void;
  #closing?: Promise<void>;
  get state() {
    return this.#state;
  }
  constructor(options: EngineConfig = {}) {
    this.config = { ...options };
    if (options.store && options.path)
      throw Error("Choose a single semantic store");
    for (const name of options.eagerProcessors ?? []) this.#processor(name);
    this.sources = new Sources(options.connections, options.providers);
    chunks("", options.chunkSize, options.overlap);
    this.store = options.store ?? new SQLiteSemanticStore(options.path);
    this.reader = new EvidenceReader(this.store, this.sources, options.files);
  }
  #processor(name: string) {
    const p = this.config.processors;
    if (!p || !Object.hasOwn(p, name))
      throw Error("Unknown processor: " + name);
    return p[name];
  }
  async start() {
    if (this.#state !== "new") throw Error("Engine already started or closed");
    this.#state = "starting";
    this.#state = "ready";
    this.config.onEvent?.({ name: "engine.ready" });
    return this;
  }
  async request<T>(op: () => Promise<T>): Promise<T> {
    if (this.#context.getStore()?.active) return op();
    if (this.#state !== "ready") throw Error("Engine is not ready");
    this.#active++;
    const lease = { active: true };
    try {
      return await this.#context.run(lease, op);
    } finally {
      lease.active = false;
      if (--this.#active === 0) this.#drained?.();
    }
  }
  async close() {
    if (this.#context.getStore()?.active)
      throw Error("Cannot close within a request");
    if (!this.#closing) this.#closing = this.#shutdown();
    return this.#closing;
  }
  async #shutdown() {
    this.#state = "draining";
    if (this.#active)
      await new Promise<void>((resolve) => {
        this.#drained = resolve;
      });
    if (!this.config.store) this.store.close();
    this.#state = "closed";
  }
  async [Symbol.asyncDispose]() {
    await this.close();
  }
  #notify(receipt: CommitReceipt) {
    const [event] = this.store.changes(
      receipt.ref.space,
      receipt.seq - 1,
      receipt.seq,
    );
    this.config.onEvent?.({
      name: event.eventType,
      space: event.ref.space,
      refs: [event.ref],
      seq: event.seq,
    });
  }
  async observe(
    access: AccessContext,
    space: SpaceRef,
    events: readonly Source[],
    options: ObserveOptions = {},
  ) {
    return this.request(async () => {
      access.requireWrite(space);
      const rows = structuredClone(events);
      const wait = options.waitFor ?? "published";
      if (!["accepted", "published", "indexed"].includes(wait))
        throw Error("Invalid wait stage");
      const names =
        wait === "accepted"
          ? []
          : (options.processors ?? this.config.eagerProcessors ?? []);
      for (const name of names) this.#processor(name);
      if ((names.length || wait === "indexed") && !access.canRead(space))
        throw new PermissionDenied("Read scope required");
      const expected = new Map<string, string | null>();
      for (const [r, v] of options.expectedPreviousVersions ?? []) {
        if (
          !rows.some((e) => refKey(e.ref) === refKey(r)) ||
          expected.has(refKey(r))
        )
          throw Error("Unmatched source condition");
        if (v !== null) nonempty(v);
        expected.set(refKey(r), v);
      }
      const results: CommitReceipt[] = [];
      for (const event of rows) {
        const ref = event.ref;
        if (!isSource(ref) || spaceKey(ref.space) !== spaceKey(space))
          throw new PermissionDenied("Wrong target space");
        const { provider, policy } = this.sources.get(ref.connectionId);
        const locator = event.locator ?? {};
        provider.validateLocator?.(locator);
        if (!policy.persistReference)
          throw new PermissionDenied("Durable observation forbidden");
        if (event.occurredAt != null) time(event.occurredAt);
        if (event.recordedAt != null) time(event.recordedAt);
        const text =
          policy.persistContent && !event.withdrawn
            ? (event.text ?? null)
            : null;
        if (
          typeof event.speaker !== "string" ||
          (text !== null && typeof text !== "string")
        )
          throw Error("Invalid source");
        const row: Source = {
          ref,
          locator,
          speaker: event.speaker,
          occurredAt: event.occurredAt ?? null,
          text,
          withdrawn: event.withdrawn ?? false,
          recordedAt: event.recordedAt ?? new Date().toISOString(),
        };
        const operationId = identity(
          "source",
          ref.connectionId,
          ref.sourceId,
          ref.sourceVersion,
        );
        const prior = this.store.receipt(space, operationId);
        const [receipt] = this.store.commit([
          {
            row,
            operationId,
            expected: expected.get(refKey(ref)),
            indexText: policy.indexContent && text ? text : undefined,
          },
        ]);
        results.push(receipt);
        if (!prior) this.#notify(receipt);
      }
      for (const name of names)
        results.push(...(await this.runProcessor(access, space, name)));
      if (wait === "indexed") await this.syncIndex(access, space);
      return results;
    });
  }
  async #prepare(
    access: AccessContext,
    input: Revision,
  ): Promise<PreparedWrite> {
    const { record, expectedVersion, operationId } = structuredClone(input);
    access.requireWrite(record.ref.space);
    validateRecord(record);
    for (const rule of record.useRestrictions ?? []) {
      if (typeof rule === "string") {
        nonempty(rule);
        continue;
      }
      this.sources.get(rule.connectionId);
      const from = rule.start === undefined ? -Infinity : time(rule.start);
      const until = rule.stop === undefined ? Infinity : time(rule.stop);
      if (from >= until || (!rule.start && !rule.stop))
        throw Error("Invalid source time window");
    }
    nonempty(operationId);
    if (!Number.isSafeInteger(expectedVersion) || expectedVersion < 0)
      throw Error("Invalid expected version");
    const row = {
      ...record,
      recordedAt: record.recordedAt ?? new Date().toISOString(),
    };
    let indexText;
    if (!row.withdrawn) {
      const indexable = await this.reader.forDerivation(access, row);
      if (this.config.dependencies) {
        const layers = this.config.dependencies[row.layer];
        if (
          !Array.isArray(layers) ||
          row.parents?.some(
            (p) => !layers.includes((this.store.get(p) as MemoryRecord).layer),
          )
        )
          throw Error("Forbidden dependency");
      }
      if (this.config.dependencyPolicy) {
        const parentRows = (row.parents ?? []).map(
          (p) => this.store.get(p) as MemoryRecord,
        );
        this.config.dependencyPolicy.validate(row, parentRows);
      }
      if (indexable)
        indexText = [row.title, row.subject, row.content].join(" ");
      if (this.config.files) {
        [row.fileKey, row.contentHash] = await this.config.files.putImmutable(
          row.content!,
        );
        row.content = null;
      }
    }
    return { row, operationId, expected: expectedVersion, indexText };
  }
  async publish(access: AccessContext, revision: Revision) {
    return this.request(async () => {
      const write = await this.#prepare(access, revision);
      const prior = this.store.receipt(write.row.ref.space, write.operationId);
      const [receipt] = this.store.commit([write]);
      if (!prior) this.#notify(receipt);
      return receipt;
    });
  }
  async readEvidenceBatch(
    scope: ReadScope,
    refs: readonly Ref[],
    options: ReadOptions = {},
  ) {
    return this.request(async () => {
      const items = await this.reader.read(
        scope,
        structuredClone(refs),
        structuredClone(options),
      );
      const permitted = new Set(
        await eligible(
          this,
          scope,
          options.query ?? "",
          items.map((r) => r.evidence),
        ),
      );
      return items
        .filter(
          (r) =>
            permitted.has(r.evidence) &&
            this.reader.valid(r, options.historical),
        )
        .map((r) => r.evidence);
    });
  }
  async readEvidence(
    scope: ReadScope,
    ref: Ref,
    options: ReadOptions = {},
  ): Promise<Evidence | undefined> {
    return (await this.readEvidenceBatch(scope, [ref], options))[0];
  }
  async visibleRefs(
    scope: ReadScope,
    refs: readonly Ref[],
    options: ReadOptions = {},
  ) {
    return (await this.readEvidenceBatch(scope, refs, options)).map(
      (e) => e.ref,
    );
  }
  async querySource(scope: ReadScope, query: SourceQuery) {
    return this.request(async () => this.sources.query(scope, query));
  }
  async recall(
    scope: ReadScope,
    query: string,
    budget: number,
    options: RecallOptions = {},
  ) {
    return this.request(() =>
      recall(this, scope.narrow(scope.readSpaces), query, budget, {
        ...options,
        allowedRefs: structuredClone(options.allowedRefs),
      }),
    );
  }
  async status(access: ReadScope, space: SpaceRef, op: string) {
    return this.request(async () => {
      if (!access.canRead(space))
        throw new PermissionDenied("Missing read scope");
      return this.store.status(space, op);
    });
  }
  async #consume(
    access: AccessContext,
    space: SpaceRef,
    consumer: string,
    fn: (
      event: ChangeEvent,
    ) => Promise<{ writes: PreparedWrite[]; vectors?: VectorChunk[] }>,
  ) {
    access.requireWrite(space);
    if (!access.canRead(space))
      throw new PermissionDenied("Read grant required for processing");
    // Serialize consumers per (space, name). Different processors can run independently.
    const key = JSON.stringify([spaceKey(space), consumer]);
    const previous = this.#consumers.get(key);
    let release!: () => void;
    const pending = new Promise<void>((resolve) => {
      release = resolve;
    });
    this.#consumers.set(key, pending);
    try {
      if (previous) await previous;
      return await this.#processChanges(space, consumer, fn);
    } finally {
      if (this.#consumers.get(key) === pending) this.#consumers.delete(key);
      release();
    }
  }
  async #processChanges(
    space: SpaceRef,
    consumer: string,
    fn: (
      event: ChangeEvent,
    ) => Promise<{ writes: PreparedWrite[]; vectors?: VectorChunk[] }>,
  ) {
    let through = this.store.seq(space);
    const results: CommitReceipt[] = [];
    let cursor = this.store.offset(space, consumer);
    while (cursor < through) {
      const events = this.store.changes(space, cursor, through);
      if (!events.length) throw Error("Missing change event");
      for (const event of events) {
        const batch = await fn(event);
        const receipts = this.store.commit(
          batch.writes,
          { space, consumer, expected: cursor, next: event.seq },
          batch.vectors,
        );
        results.push(...receipts);
        cursor = event.seq;
        for (const receipt of receipts) {
          // Include the processor's own outputs in its cursor, as the Python consumer does.
          if (
            consumer.startsWith("processor:") &&
            this.#processor(consumer.slice(10)).sourceOnly
          )
            through = Math.max(through, receipt.seq);
          this.#notify(receipt);
        }
      }
    }
    return results;
  }
  async runProcessor(access: AccessContext, space: SpaceRef, name: string) {
    return this.request(async () => {
      const processor = this.#processor(name);
      if (typeof processor.run === "function") {
        access.requireWrite(space);
        if (!access.canRead(space))
          throw new PermissionDenied("Processor requires readable source scope");
        const consumer = "processor:" + name;
        const key = JSON.stringify([spaceKey(space), consumer]);
        const previous = this.#consumers.get(key);
        let release!: () => void;
        const pending = new Promise<void>((resolve) => {
          release = resolve;
        });
        this.#consumers.set(key, pending);
        try {
          if (previous) await previous;
          return await processor.run(this, access, space, name);
        } finally {
          if (this.#consumers.get(key) === pending) this.#consumers.delete(key);
          release();
        }
      }
      return this.#consume(
        access,
        space,
        "processor:" + name,
        async (event) => {
          if (processor.sourceOnly && !isSource(event.ref))
            return { writes: [] };
          const row = this.store.current(event.ref);
          if (!row || refKey(row.ref) !== refKey(event.ref))
            return { writes: [] };
          const item = (
            await this.reader.read(access, [event.ref], {}, true)
          )[0];
          if (
            !row.withdrawn &&
            (!item || !this.sources.allowsModel(item.evidence.sources))
          )
            return { writes: [] };
          const revisions = await processor.process({
            event: structuredClone(event),
            evidence: item?.evidence,
            current: (id) =>
              this.store.current(new MemoryRef(space, id, 1)) as
                MemoryRecord | undefined,
          });
          const writes: PreparedWrite[] = [];
          for (const revision of revisions) {
            if (spaceKey(revision.record.ref.space) !== spaceKey(space))
              throw new PermissionDenied("Processor expanded scope");
            writes.push(await this.#prepare(access, revision));
          }
          return { writes };
        },
      );
    });
  }
  async commitProcessorBatch(
    access: AccessContext,
    space: SpaceRef,
    consumer: string,
    expected: number,
    next: number,
    revisions: readonly Revision[],
  ): Promise<CommitReceipt[]> {
    const writes: PreparedWrite[] = [];
    for (const revision of revisions) {
      if (spaceKey(revision.record.ref.space) !== spaceKey(space))
        throw new PermissionDenied("Processor expanded scope");
      writes.push(await this.#prepare(access, revision));
    }
    const receipts = this.store.commit(writes, {
      space,
      consumer,
      expected,
      next,
    });
    for (const receipt of receipts) this.#notify(receipt);
    return receipts;
  }
  async syncIndex(access: AccessContext, space: SpaceRef) {
    return this.request(async () => {
      const { embedding, chunkSize, overlap } = this.config;
      if (!embedding) {
        access.requireWrite(space);
        return;
      }
      await this.#consume(access, space, "vector", async (event) => {
        const { ref } = event;
        const chain = this.reader.lineage(access, ref, Date.now());
        if (!chain || !this.sources.allowsModel(chain.sources))
          return { writes: [] };
        const [item] = await this.reader.read(access, [ref], {}, true);
        if (!item) return { writes: [] };
        const limit = this.config.vectors?.maxChunksPerRef;
        const chunksForRef =
          this.config.chunker?.chunks(structuredClone(item.evidence), limit) ??
          chunks(item.evidence.text, chunkSize, overlap, limit);
        const pieces = limit === undefined || chunksForRef.length <= limit
          ? chunksForRef
          : Array.from({ length: limit }, (_, i) =>
              chunksForRef[limit === 1 ? 0 : Math.floor(i * (chunksForRef.length - 1) / (limit - 1))]);
        const embeddings = await embedding.embed(pieces.map(embeddingText));
        if (embeddings.length !== pieces.length)
          throw Error("Embedding count mismatch");
        const vectors = pieces.map((part, i) => {
          cosine(embeddings[i], embeddings[0]);
          return { ...part, ref, vector: [...embeddings[i]] };
        });
        if (!this.reader.valid(item))
          throw new VersionConflict("Evidence changed during indexing");
        if (this.config.vectors) {
          await this.config.vectors.upsert(ref, vectors);
        }
        return { writes: [], vectors };
      });
    });
  }
}
