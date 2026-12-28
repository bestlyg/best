import { LayerRegistry, type LayerDefinition } from "./layers.mjs";
import { builtinLayers } from "./plugins/layers.mjs";
import { mergeDeliveryPolicy, type DeliveryPolicy, type DeliveryOverrides } from "./delivery-policy.mjs";
import { createHash } from "node:crypto";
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
  OperationProgress,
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
import { InMemoryVectorIndex } from "./vectors.mjs";
import { chunks, cosine } from "./text.mjs";
import { recall } from "./retrieval.mjs";
export interface EngineConfig {
  layers?: readonly LayerDefinition[];
  deliveryPolicy?: DeliveryOverrides;
  files?: MemoryFileStore;
  store?: SQLiteSemanticStore;
  path?: string;
  connections?: SourceConnection[];
  providers?: SourceProvider[];
  processors?: Record<string, SpaceProcessor>;
  eagerProcessors?: string[];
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
  vectorRevision?: string;
  dependencyPolicy?: DependencyPolicy;
  recallPipeline?: RecallPipeline;
  excerpt?: boolean;
  onEvent?: (event: Notification) => void;
  onObserverError?: (error: unknown) => void;
}
export class MemoryEngine {
  readonly layers: LayerRegistry;
  readonly deliveryPolicy: DeliveryPolicy;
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
  readonly #vectorConsumer?: string;
  readonly #indexOffsets = new Map<string, number>();
  readonly #indexJobs = new Map<string, Promise<void>>();
  get state() {
    return this.#state;
  }
  constructor(options: EngineConfig = {}) {
    this.layers = new LayerRegistry([...builtinLayers, ...(options.layers ?? [])]);
    this.deliveryPolicy = mergeDeliveryPolicy(options.deliveryPolicy);
    for (const proc of Object.values(options.processors ?? {})) {
      for (const id of proc.consumesLayers ?? []) {
        if (id !== "source") this.layers.require(id);
      }
      for (const id of proc.producesLayers ?? []) this.layers.require(id);
    }
    this.config = {
      ...options,
      vectors:
        options.vectors ??
        (options.embedding ? new InMemoryVectorIndex() : undefined),
    };
    if (options.store && options.path)
      throw Error("Choose a single semantic store");
    for (const name of options.eagerProcessors ?? []) this.#processor(name);
    this.sources = new Sources(options.connections, options.providers);
    chunks("", options.chunkSize, options.overlap);
    this.store = options.store ?? new SQLiteSemanticStore(options.path);
    try {
      this.store.installLayerIndexes(this.layers.definitions());
    } catch (error) {
      if (!options.store) this.store.close();
      throw error;
    }
    this.reader = new EvidenceReader(this.store, this.sources, options.files, this.layers);
    if (options.vectorRevision && options.vectors?.resumeKey && options.vectors.indexOffset && options.vectors.advanceIndex) {
      const metadata = JSON.stringify([
        options.vectors.resumeKey,
        this.store.identity,
        options.vectorRevision,
        options.chunkSize,
        options.overlap,
      ]);
      this.#vectorConsumer =
        "vector:" + createHash("sha256").update(metadata).digest("hex");
    }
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
    this.#emit({ name: "engine.ready" });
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
  #emit(event: Notification) {
    try {
      this.config.onEvent?.(event);
    } catch (error) {
      try {
        this.config.onObserverError?.(error);
      } catch {
        /* diagnostics are best effort */
      }
    }
  }
  #notify(receipt: CommitReceipt) {
    const [event] = this.store.changes(
      receipt.ref.space,
      receipt.seq - 1,
      receipt.seq,
    );
    this.#emit({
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
    producesLayers?: readonly string[],
  ): Promise<PreparedWrite> {
    const { record, expectedVersion, operationId } = structuredClone(input);
    access.requireWrite(record.ref.space);
    validateRecord(record);
    if (!record.withdrawn) {
      if (producesLayers?.length && !producesLayers.includes(record.layer))
        throw Error("Undeclared processor output layer: " + record.layer);
      const definition = this.layers.get(record.layer);
      if (!definition || (definition.accepts && !definition.accepts(record))) {
        // A retry of a pre-contract operation still goes through the store's exact fingerprint check.
        if (!this.store.receipt(record.ref.space, operationId)) {
          if (!definition) throw Error("Unknown memory layer: " + record.layer);
          throw Error("Record violates layer contract: " + record.layer);
        }
      }
    }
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
  /** Exact indexed lookup followed by the normal authorization and lineage checks. */
  async readLayer(
    scope: ReadScope, layer: string, filter?: { field: string; values: ReadonlySet<string> },
    options: ReadOptions = {},
  ): Promise<Evidence[]> {
    return this.request(async () => {
      const definition = this.layers.require(layer);
      const rows = [...this.store.layerRecords(scope, definition, filter)];
      const evidence = await this.readEvidenceBatch(scope, rows.map(row => row.ref), options);
      return evidence.filter(ev => !ev.layerStatus);
    });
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
      const status = this.store.status(space, op);
      if (!status) return;
      const offsets = Object.fromEntries(
        Object.entries(status.consumerOffsets).filter(
          ([key]) => key !== "vector" && !key.startsWith("vector:"),
        ),
      );
      if (this.config.embedding) offsets.vector = this.#indexOffset(space);
      return new OperationProgress(status.receipt, offsets);
    });
  }
  async #consume(
    access: AccessContext,
    space: SpaceRef,
    consumer: string,
    fn: (event: ChangeEvent) => Promise<{ writes: PreparedWrite[] }>,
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
    fn: (event: ChangeEvent) => Promise<{ writes: PreparedWrite[] }>,
  ) {
    let through = this.store.seq(space);
    const results: CommitReceipt[] = [];
    let cursor = this.store.offset(space, consumer);
    while (cursor < through) {
      const events = this.store.changes(space, cursor, through);
      if (!events.length) throw Error("Missing change event");
      for (const event of events) {
        const batch = await fn(event);
        const receipts = this.store.commit(batch.writes, {
          space,
          consumer,
          expected: cursor,
          next: event.seq,
        });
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
          throw new PermissionDenied(
            "Processor requires readable source scope",
          );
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
            writes.push(await this.#prepare(access, revision, processor.producesLayers));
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
    const processor = consumer.startsWith("processor:")
      ? this.config.processors?.[consumer.slice("processor:".length)] : undefined;
    const writes: PreparedWrite[] = [];
    for (const revision of revisions) {
      if (spaceKey(revision.record.ref.space) !== spaceKey(space))
        throw new PermissionDenied("Processor expanded scope");
      writes.push(await this.#prepare(access, revision, processor?.producesLayers));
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
  #indexOffset(space: SpaceRef) {
    return this.#vectorConsumer
      ? (this.config.vectors!.indexOffset!(space, this.#vectorConsumer))
      : (this.#indexOffsets.get(spaceKey(space)) ?? 0);
  }
  #advanceIndex(space: SpaceRef, seq: number) {
    if (this.#vectorConsumer)
      this.config.vectors!.advanceIndex!(space, this.#vectorConsumer, seq);
    else this.#indexOffsets.set(spaceKey(space), seq);
  }
  async #indexWork(
    access: AccessContext,
    space: SpaceRef,
    run: () => Promise<void>,
  ) {
    return this.request(async () => {
      access.requireWrite(space);
      if (!access.canRead(space))
        throw new PermissionDenied("Read grant required for indexing");
      const key = spaceKey(space);
      const previous = this.#indexJobs.get(key);
      const next = (async () => {
        if (previous) await previous.catch(() => {});
        await run();
      })();
      this.#indexJobs.set(key, next);
      try {
        await next;
      } finally {
        if (this.#indexJobs.get(key) === next) this.#indexJobs.delete(key);
      }
    });
  }
  async #embedRef(
    access: AccessContext,
    ref: Ref,
  ): Promise<VectorChunk[] | undefined> {
    const { embedding, chunkSize, overlap, chunker } = this.config;
    if (!embedding) return;
    const [item] = await this.reader.read(
      access,
      [ref],
      { historical: true },
      true,
    );
    if (!item || !this.sources.allowsModel(item.evidence.sources)) return;
    const pieces =
      chunker?.chunks(structuredClone(item.evidence)) ??
      chunks(item.evidence.text, chunkSize, overlap);
    const embeddings = await embedding.embed(pieces.map(embeddingText));
    if (embeddings.length !== pieces.length)
      throw Error("Embedding count mismatch");
    const vectors = pieces.map((part, i) => {
      cosine(embeddings[i], embeddings[0]);
      return { ...part, ref, vector: [...embeddings[i]] };
    });
    if (!this.reader.valid(item, true)) {
      if (!this.store.active(ref, true)) return;
      throw new VersionConflict("Evidence changed during indexing");
    }
    return vectors;
  }
  async syncIndex(access: AccessContext, space: SpaceRef) {
    return this.#indexWork(access, space, async () => {
      const { embedding, vectors } = this.config;
      if (!embedding || !vectors) return;
      const through = this.store.seq(space);
      let cursor = this.#indexOffset(space);
      while (cursor < through) {
        const events = this.store.changes(space, cursor, through);
        if (!events.length) throw Error("Missing change event");
        for (const { ref, seq } of events) {
          const parts = await this.#embedRef(access, ref);
          if (parts) await vectors.upsert(ref, parts);
          cursor = seq;
          this.#advanceIndex(space, seq);
        }
      }
    });
  }
  supportsIndexRebuild() {
    return Boolean(this.config.embedding && this.config.vectors?.replaceSpace);
  }
  /** Prepare a replacement while the previous index remains queryable. */
  async rebuildIndex(access: AccessContext, space: SpaceRef) {
    return this.#indexWork(access, space, async () => {
      const { embedding, vectors } = this.config;
      if (!embedding || !vectors?.replaceSpace)
        throw Error("This vector index cannot be rebuilt in place");
      const groups: (readonly [Ref, VectorChunk[]])[] = [];
      let cursor = 0;
      while (cursor < this.store.seq(space)) {
        const events = this.store.changes(space, cursor, this.store.seq(space));
        if (!events.length) throw Error("Missing change event");
        for (const { ref, seq } of events) {
          const parts = await this.#embedRef(access, ref);
          if (parts) groups.push([ref, parts]);
          cursor = seq;
        }
      }
      await vectors.replaceSpace(
        space,
        groups.filter(([ref]) => this.store.active(ref, true)),
      );
      if (cursor) this.#advanceIndex(space, cursor);
    });
  }
}
