import type { LayerDefinition } from "./layers.mjs";
import { DatabaseSync } from "node:sqlite";
import { createHash, randomUUID } from "node:crypto";
import {
  type Ref,
  type SpaceRef,
  type MemoryRecord,
  type MemoryRef,
  type SourceRef,
  type Source,
  type SourcePositionRange,
  type ChangeEvent,
  type ClaimQuery,
  type CommitReceipt,
  type Json,
  type ReadScope,
  objectKey,
  refKey,
  spaceKey,
  isSource,
  nonempty,
  VersionConflict,
  OperationProgress,
} from "./models.mjs";
import { terms } from "./text.mjs";

export interface PreparedWrite {
  row: Source | MemoryRecord;
  operationId: string;
  expected?: number | string | null;
  indexText?: string;
}
export interface Offset {
  space: SpaceRef;
  consumer: string;
  expected: number;
  next: number;
}
export interface VectorChunk {
  ref: Ref;
  text: string;
  vector: readonly number[];
  startChar: number;
  endChar: number;
}
export type DeliveryMode =
  | "always_on"
  | "index_only"
  | "per_turn"
  | "pull_only"
  | "hidden";
export type DeliveryAuthority = "manual" | "auto";
export type DeliveryLifetime = "persistent" | "session" | "request";
export interface DeliveryStateRecord {
  space: SpaceRef;
  targetKind: "memory" | "source";
  targetId: string;
  lifetime: DeliveryLifetime;
  owner: string;
  authority: DeliveryAuthority;
  mode: DeliveryMode;
  priority: number;
  summary?: string;
  reason?: string;
  updatedAt: string;
}
export interface DeliveryStateInput {
  space: SpaceRef;
  targetKind: "memory" | "source";
  targetId: string;
  mode: DeliveryMode;
  authority?: DeliveryAuthority;
  lifetime?: DeliveryLifetime;
  owner?: string;
  priority?: number;
  summary?: string;
  reason?: string;
}
const VALID_DELIVERY_MODES = new Set<DeliveryMode>([
  "always_on",
  "index_only",
  "per_turn",
  "pull_only",
  "hidden",
]);
const VALID_DELIVERY_AUTHORITIES = new Set<DeliveryAuthority>([
  "manual",
  "auto",
]);
const VALID_DELIVERY_LIFETIMES = new Set<DeliveryLifetime>([
  "persistent",
  "session",
  "request",
]);
function fingerprint({ row, expected }: PreparedWrite) {
  const { recordedAt, ...body } = row;
  const data = JSON.stringify(
    isSource(row.ref) ? body : { body, expected },
    (_, v) =>
      v && typeof v === "object" && !Array.isArray(v)
        ? Object.fromEntries(
            Object.entries(v).sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0)),
          )
        : v,
  );
  return createHash("sha256").update(data).digest("hex");
}
const parse = <T,>(row?: { [key: string]: unknown }): T | undefined =>
  row ? JSON.parse(String(row.data)) : undefined;

/** Identifiers and JSON selectors are interpolated only after validating the entire grammar. */
function layerIndex(definition: LayerDefinition, field: string) {
  const fields = definition.indexes ?? {};
  const selector = Object.hasOwn(fields, field) ? fields[field] : undefined;
  if (!/^[a-z][a-z0-9_-]*$/.test(definition.id) ||
      typeof selector !== "string" || !/^(?:subject|speaker|title|(?:data|claims)(?:\.[A-Za-z_]\w*|\[\d+\])+)$/.test(selector))
    throw Error("Invalid or unknown layer index: " + field);
  const digest = createHash("sha256").update(JSON.stringify([definition.id, field, selector])).digest("hex");
  return { name: "layer_" + digest, path: "$." + selector };
}

// No await is allowed between a head check, a version insert and a consumer checkpoint.
export class SQLiteSemanticStore {
  readonly identity: string;
  readonly #db: DatabaseSync;
  constructor(path = ":memory:") {
    this.#db = new DatabaseSync(path);
    this.#db.exec(`
   PRAGMA busy_timeout=5000;
   CREATE TABLE IF NOT EXISTS semantic_identity(id INTEGER PRIMARY KEY CHECK(id=1), key TEXT NOT NULL);
   CREATE TABLE IF NOT EXISTS versions(
     space TEXT NOT NULL, object TEXT NOT NULL, id TEXT NOT NULL PRIMARY KEY,
     seq INTEGER NOT NULL, data TEXT NOT NULL, withdrawn INTEGER NOT NULL, indexed INTEGER NOT NULL,
     UNIQUE(space,seq)
   );
   CREATE INDEX IF NOT EXISTS head_order ON versions(space,object,seq DESC);
   CREATE INDEX IF NOT EXISTS restrictions_order ON versions(space,object)
     WHERE withdrawn=0 AND json_type(data,'$.useRestrictions') IS NOT NULL;
   CREATE TABLE IF NOT EXISTS operations(space TEXT NOT NULL,op TEXT NOT NULL,seq INTEGER NOT NULL,
      fingerprint TEXT NOT NULL,data TEXT NOT NULL,PRIMARY KEY(space,op),UNIQUE(space,seq));
   CREATE TABLE IF NOT EXISTS offsets(space TEXT NOT NULL,consumer TEXT NOT NULL,seq INTEGER NOT NULL,PRIMARY KEY(space,consumer));
   CREATE VIRTUAL TABLE IF NOT EXISTS lexical USING fts5(space UNINDEXED,id UNINDEXED,body);
   CREATE TABLE IF NOT EXISTS delivery_states(
     space TEXT NOT NULL,
     target_kind TEXT NOT NULL,
     target_id TEXT NOT NULL,
     lifetime TEXT NOT NULL,
     owner TEXT NOT NULL,
     authority TEXT NOT NULL,
     mode TEXT NOT NULL,
     priority INTEGER NOT NULL DEFAULT 0,
     summary TEXT,
     reason TEXT,
     updated_at TEXT NOT NULL,
     PRIMARY KEY(space, target_kind, target_id, lifetime, owner, authority)
   );
   CREATE INDEX IF NOT EXISTS delivery_space_idx ON delivery_states(space, target_kind, target_id);
  `);
    this.#db.prepare("INSERT OR IGNORE INTO semantic_identity VALUES(1,?)").run(randomUUID());
    this.identity = String(this.#db.prepare("SELECT key FROM semantic_identity WHERE id=1").get()!.key);
  }
  close() {
    this.#db.close();
  }
  /** Invalidate metadata snapshots after local or other-connection writes. */
  metadataRevision() {
    const { data_version } = this.#db.prepare("PRAGMA data_version").get()!;
    const { changes } = this.#db.prepare("SELECT total_changes() AS changes").get()!;
    return data_version + ":" + changes;
  }
  current(ref: Ref) {
    return parse<Source | MemoryRecord>(
      this.#db
        .prepare(
          "SELECT data FROM versions WHERE space=? AND object=? ORDER BY seq DESC LIMIT 1",
        )
        .get(spaceKey(ref.space), objectKey(ref)),
    );
  }
  get(ref: Ref) {
    return parse<Source | MemoryRecord>(
      this.#db.prepare("SELECT data FROM versions WHERE id=?").get(refKey(ref)),
    );
  }
  active(ref: Ref, historical = false) {
    const q = historical ? "n.withdrawn=1" : "1";
    return !!this.#db
      .prepare(
        `SELECT 1 FROM versions v WHERE v.id=? AND v.withdrawn=0 AND NOT EXISTS
   (SELECT 1 FROM versions n WHERE n.space=v.space AND n.object=v.object AND n.seq>v.seq AND ${q})`,
      )
      .get(refKey(ref));
  }
  receipt(space: SpaceRef, op: string): CommitReceipt | undefined {
    const e = parse<ChangeEvent>(
      this.#db
        .prepare("SELECT data FROM operations WHERE space=? AND op=?")
        .get(spaceKey(space), op),
    );
    return e && { operationId: op, seq: e.seq, ref: e.ref };
  }
  status(space: SpaceRef, op: string) {
    const receipt = this.receipt(space, op);
    if (!receipt) return;
    return new OperationProgress(
      receipt,
      Object.fromEntries(
        this.#db
          .prepare("SELECT consumer,seq FROM offsets WHERE space=?")
          .all(spaceKey(space))
          .map((r) => [String(r.consumer), Number(r.seq)]),
      ),
    );
  }
  offset(space: SpaceRef, consumer: string) {
    return Number(
      this.#db
        .prepare("SELECT seq FROM offsets WHERE space=? AND consumer=?")
        .get(spaceKey(space), consumer)?.seq ?? 0,
    );
  }
  seq(space: SpaceRef) {
    return Number(
      this.#db
        .prepare("SELECT max(seq) seq FROM operations WHERE space=?")
        .get(spaceKey(space))?.seq ?? 0,
    );
  }
  changes(space: SpaceRef, after: number, through: number, limit = 128) {
    return this.#db
      .prepare(
        "SELECT data FROM operations WHERE space=? AND seq>? AND seq<=? ORDER BY seq LIMIT ?",
      )
      .all(spaceKey(space), after, through, limit)
      .map((r) => parse<ChangeEvent>(r)!);
  }
  #checkParents(record: MemoryRecord) {
    const seen = new Set<string>();
    const pending: Ref[] = [
      ...(record.sources ?? []),
      ...(record.parents ?? []),
    ];
    while (pending.length) {
      const dep = pending.pop()!;
      if (seen.has(refKey(dep))) continue;
      seen.add(refKey(dep));
      if (objectKey(dep) === objectKey(record.ref) || !this.active(dep))
        throw new VersionConflict("Dependency changed or circular dependency");
      if (!isSource(dep)) {
        const parent = this.get(dep) as MemoryRecord;
        pending.push(...(parent.parents ?? []), ...(parent.sources ?? []));
      }
    }
  }
  #insert(write: PreparedWrite, offset?: Offset): CommitReceipt {
    const { row, expected, operationId: op, indexText } = write;
    const ref = row.ref,
      space = spaceKey(ref.space),
      key = refKey(ref),
      hash = fingerprint(write);
    nonempty(op);
    const prior = this.#db
      .prepare("SELECT fingerprint,data FROM operations WHERE space=? AND op=?")
      .get(space, op);
    if (prior) {
      if (prior.fingerprint !== hash)
        throw new VersionConflict(
          "Operation ID already used for different input",
        );
      return this.receipt(ref.space, op)!;
    }
    const head = this.current(ref);
    let eventType: string;
    if (isSource(ref)) {
      const version =
        head && isSource(head.ref) ? head.ref.sourceVersion : null;
      if (
        (expected !== undefined && expected !== version) ||
        (expected === undefined && head?.withdrawn && !row.withdrawn) ||
        this.get(ref)
      )
        throw new VersionConflict("Source version conflict");
      eventType = row.withdrawn
        ? "source.withdrawn"
        : head
          ? "source.revised"
          : "source.observed";
    } else {
      const version = head && !isSource(head.ref) ? head.ref.version : 0;
      if (expected !== version || ref.version !== version + 1)
        throw new VersionConflict("Memory version conflict");
      this.#checkParents(row as MemoryRecord);
      eventType = row.withdrawn
        ? "memory.withdrawn"
        : head
          ? "memory.revised"
          : "memory.published";
    }
    const seq = this.seq(ref.space) + 1;
    const event: ChangeEvent = {
      operationId: op,
      ref,
      seq,
      eventType,
      previousRef: head?.ref,
      occurredAt: new Date().toISOString(),
      causationId: offset ? String(offset.next) : undefined,
    };
    this.#db
      .prepare("INSERT INTO versions VALUES(?,?,?,?,?,?,?)")
      .run(
        space,
        objectKey(ref),
        key,
        seq,
        JSON.stringify(row),
        Number(!!row.withdrawn),
        Number(indexText !== undefined),
      );
    this.#db
      .prepare("INSERT INTO operations VALUES(?,?,?,?,?)")
      .run(space, op, seq, hash, JSON.stringify(event));
    if (indexText)
      this.#db
        .prepare("INSERT INTO lexical VALUES(?,?,?)")
        .run(space, key, terms(indexText).join(" "));
    return { operationId: op, seq, ref };
  }
  commit(writes: PreparedWrite[], offset?: Offset) {
    this.#db.exec("BEGIN IMMEDIATE");
    try {
      if (offset) {
        const { space, consumer, expected, next } = offset;
        if (
          this.offset(space, consumer) !== expected ||
          next <= expected ||
          next > this.seq(space) ||
          writes.some((w) => spaceKey(w.row.ref.space) !== spaceKey(space))
        )
          throw new VersionConflict("Consumer offset conflict");
        this.#db
          .prepare("INSERT OR REPLACE INTO offsets VALUES(?,?,?)")
          .run(spaceKey(space), consumer, next);
      }
      const receipts = writes.map((w) => this.#insert(w, offset));
      this.#db.exec("COMMIT");
      return receipts;
    } catch (e) {
      this.#db.exec("ROLLBACK");
      throw e;
    }
  }
  *records(scope: ReadScope, layer?: string): Generator<MemoryRecord> {
    const stmt = this.#db
      .prepare(`SELECT v.data FROM versions v WHERE v.space=? AND v.withdrawn=0 AND NOT EXISTS
   (SELECT 1 FROM versions n WHERE n.space=v.space AND n.object=v.object AND n.seq>v.seq) ORDER BY v.object`);
    for (const space of scope.readSpaces)
      for (const r of stmt.iterate(spaceKey(space))) {
        const row = parse<MemoryRecord>(r)!;
        if (!isSource(row.ref) && (!layer || layer === row.layer)) yield row;
      }
  }
  /** SQLite maintains each expression index in the version-write transaction, including on reopen. */
  installLayerIndexes(definitions: Iterable<LayerDefinition>) {
    const statements: string[] = [];
    for (const definition of definitions) {
      for (const field of Object.keys(definition.indexes ?? {})) {
        const index = layerIndex(definition, field);
        statements.push(`CREATE INDEX IF NOT EXISTS ${index.name} ON versions(
          space, json_extract(data,'${index.path}'), object
        ) WHERE withdrawn=0 AND indexed=1 AND json_extract(data,'$.layer')='${definition.id}'`);
      }
    }
    if (!statements.length) return;
    this.#db.exec("BEGIN IMMEDIATE");
    try {
      for (const statement of statements) this.#db.exec(statement);
      this.#db.exec("COMMIT");
    } catch (error) {
      this.#db.exec("ROLLBACK");
      throw error;
    }
  }

  /** @internal Candidate metadata. Public consumers must re-read authorized evidence. */
  *layerRecords(
    scope: ReadScope,
    definition: LayerDefinition,
    filter?: { field: string; values: ReadonlySet<string> },
  ): Generator<MemoryRecord> {
    const index = filter && layerIndex(definition, filter.field);
    if (filter?.values.size === 0) return;
    const where = index
      ? `v.indexed=1 AND json_extract(v.data,'$.layer')='${definition.id}' AND
        json_extract(v.data,'${index.path}') IN (SELECT value FROM json_each(?))`
      : "json_extract(v.data,'$.layer')=?";
    const argument = filter ? JSON.stringify([...filter.values]) : definition.id;
    const statement = this.#db.prepare(`
      SELECT v.data FROM versions v ${index ? "INDEXED BY " + index.name : ""}
      WHERE v.space=? AND v.withdrawn=0 AND ${where}
        AND NOT EXISTS (
          SELECT 1 FROM versions n WHERE n.space=v.space AND n.object=v.object AND n.seq>v.seq
        )
      ORDER BY v.object
    `);
    for (const space of scope.readSpaces) {
      for (const record of statement.iterate(spaceKey(space), argument)) {
        const row = parse<MemoryRecord>(record)!;
        if (!isSource(row.ref)) yield row;
      }
    }
  }
  candidates(scope: ReadScope, allowedRefs?: readonly Ref[]): Ref[] {
    const allowed = allowedRefs ? new Set(allowedRefs.map(refKey)) : undefined;
    const stmt = this.#db.prepare(
      `SELECT v.id, v.data FROM versions v WHERE v.space=? AND v.withdrawn=0 AND NOT EXISTS
      (SELECT 1 FROM versions n WHERE n.space=v.space AND n.object=v.object AND n.seq>v.seq) ORDER BY v.seq`,
    );
    const out: Ref[] = [];
    for (const space of scope.readSpaces) {
      for (const r of stmt.iterate(spaceKey(space))) {
        if (allowed && !allowed.has(String(r.id))) continue;
        const row = parse<Source | MemoryRecord>(r)!;
        out.push(row.ref);
      }
    }
    return out;
  }
  sourceLocators(
    scope: ReadScope,
    refs: readonly SourceRef[],
    currentOnly = false,
  ): Map<string, Record<string, Json>> {
    const out = new Map<string, Record<string, Json>>();
    for (const ref of refs) {
      if (!scope.canRead(ref.space)) continue;
      if (currentOnly && !this.active(ref, false)) continue;
      const row = this.get(ref);
      if (!row || !isSource(row.ref) || row.withdrawn) continue;
      out.set(refKey(ref), (row as Source).locator ?? {});
    }
    return out;
  }
  sourcesAtPositions(
    scope: ReadScope,
    ranges: readonly SourcePositionRange[],
  ): Map<string, { ref: SourceRef; locator: Record<string, Json> }> {
    const bounds = new Map<string, [number, number][]>();
    const allowedSpaces = new Set<string>();
    for (const r of ranges) {
      if (!scope.canRead(r.space)) continue;
      const k = JSON.stringify([spaceKey(r.space), r.connectionId, r.session]);
      const list = bounds.get(k) ?? [];
      list.push([r.start, r.stop]);
      bounds.set(k, list);
      allowedSpaces.add(spaceKey(r.space));
    }
    const out = new Map<
      string,
      { ref: SourceRef; locator: Record<string, Json> }
    >();
    if (!bounds.size) return out;
    const narrowed = scope.narrow(
      scope.readSpaces.filter((s) => allowedSpaces.has(spaceKey(s))),
    );
    const sourceRefs = this.candidates(narrowed).filter(isSource);
    const locators = this.sourceLocators(narrowed, sourceRefs, true);
    for (const ref of sourceRefs) {
      const key = refKey(ref);
      const locator = locators.get(key);
      if (!locator) continue;
      const session = locator.session;
      const ordinal = locator.ordinal;
      if (
        (typeof session === "string" || typeof session === "number") &&
        typeof ordinal === "number" &&
        Number.isSafeInteger(ordinal)
      ) {
        const k = JSON.stringify([
          spaceKey(ref.space),
          ref.connectionId,
          session,
        ]);
        const intervals = bounds.get(k);
        if (
          intervals?.some(([start, stop]) => start <= ordinal && ordinal < stop)
        ) {
          out.set(key, { ref, locator });
        }
      }
    }
    return out;
  }
  indexedSourceTerms(
    scope: ReadScope,
    refs: readonly SourceRef[],
  ): Map<string, string> {
    return this.indexedTerms(scope, refs);
  }
  /** @internal Read indexed terms for exact references. Callers select current candidates first. */
  indexedTerms(
    scope: ReadScope,
    refs: readonly Ref[],
  ): Map<string, string> {
    const out = new Map<string, string>();
    const stmt = this.#db.prepare(
      "SELECT body FROM lexical WHERE space=? AND id=?",
    );
    for (const ref of refs) {
      if (!scope.canRead(ref.space)) continue;
      const row = stmt.get(spaceKey(ref.space), refKey(ref));
      if (row && typeof row.body === "string") {
        out.set(refKey(ref), row.body);
      }
    }
    return out;
  }
  changesBefore(space: SpaceRef, before: number, limit = 128): ChangeEvent[] {
    return this.#db
      .prepare(
        "SELECT data FROM operations WHERE space=? AND seq<? ORDER BY seq DESC LIMIT ?",
      )
      .all(spaceKey(space), before, limit)
      .map((r) => parse<ChangeEvent>(r)!);
  }
  searchClaims(scope: ReadScope, query: ClaimQuery, limit = 40): MemoryRef[] {
    const out: MemoryRef[] = [];
    for (const row of this.records(scope)) {
      if (query.subject && row.subject !== query.subject) continue;
      const matched = (row.claims ?? []).some((claim) => {
        if (claim.predicate !== query.predicate) return false;
        if (
          query.textValue !== undefined &&
          (typeof claim.value !== "string" || claim.value !== query.textValue)
        )
          return false;
        if (query.qualifiers) {
          const q = claim.qualifiers ?? {};
          for (const [k, v] of Object.entries(query.qualifiers)) {
            if (JSON.stringify(q[k]) !== JSON.stringify(v)) return false;
          }
        }
        return true;
      });
      if (matched) {
        out.push(row.ref);
        if (out.length >= limit) break;
      }
    }
    return out;
  }
  factsFromSource(
    scope: ReadScope,
    source: SourceRef,
    limit = 40,
    allowedRefs?: readonly Ref[],
  ): MemoryRef[] {
    const targetKey = refKey(source);
    const allowed = allowedRefs ? new Set(allowedRefs.map(refKey)) : undefined;
    const out: MemoryRef[] = [];
    for (const row of this.records(scope)) {
      if (allowed && !allowed.has(refKey(row.ref))) continue;
      if ((row.claims?.length ?? 0) !== 1) continue;
      if ((row.sources ?? []).some((s) => refKey(s) === targetKey)) {
        out.push(row.ref);
        if (out.length >= limit) break;
      }
    }
    return out;
  }
  memoryHeaders(
    scope: ReadScope,
    layer?: string,
    allowedRefs?: readonly Ref[],
  ): [MemoryRef, string, string][] {
    const allowed = allowedRefs ? new Set(allowedRefs.map(refKey)) : undefined;
    const out: [MemoryRef, string, string][] = [];
    for (const row of this.records(scope, layer || undefined)) {
      if (allowed && !allowed.has(refKey(row.ref))) continue;
      out.push([row.ref, row.layer, row.title]);
    }
    return out;
  }
  /** @internal Read active restriction records in the same order as other current records. */
  *restrictionRecords(scope: ReadScope): Generator<MemoryRecord> {
    const statement = this.#db.prepare(`
      SELECT v.data FROM versions v INDEXED BY restrictions_order
      WHERE v.space=? AND v.withdrawn=0 AND json_type(v.data,'$.useRestrictions') IS NOT NULL
        AND NOT EXISTS (
          SELECT 1 FROM versions n WHERE n.space=v.space AND n.object=v.object AND n.seq>v.seq
        )
      ORDER BY v.object
    `);
    for (const space of scope.readSpaces) {
      for (const record of statement.iterate(spaceKey(space))) {
        const row = parse<MemoryRecord>(record)!;
        if (!isSource(row.ref) && row.useRestrictions?.length) yield row;
      }
    }
  }
  restrictionRefs(scope: ReadScope): MemoryRef[] {
    return Array.from(this.restrictionRecords(scope), (row) => row.ref);
  }
  resolveActive(
    scope: ReadScope,
    refs: readonly Ref[],
    historical = false,
    unregistered?: ReadonlySet<string>,
  ): Ref[] {
    return refs.filter((ref) => {
      if (!scope.canRead(ref.space)) return false;
      const key = refKey(ref);
      if (unregistered?.has(key)) return !this.current(ref);
      return this.active(ref, historical);
    });
  }
  search(scope: ReadScope, query: string, limit: number, historical = false) {
    const tokens = [...new Set(terms(query))].slice(0, 128);
    if (!tokens.length) return [];
    const matches: { ref: Ref; score: number }[] = [];
    const statement = this.#db
      .prepare(`SELECT v.data,lexical.rank score FROM lexical JOIN versions v ON lexical.id=v.id
      WHERE lexical MATCH ? AND lexical.space=? AND v.withdrawn=0 AND NOT EXISTS
      (SELECT 1 FROM versions n WHERE n.space=v.space AND n.object=v.object AND n.seq>v.seq AND ${historical ? "n.withdrawn=1" : "1"})
      ORDER BY lexical.rank LIMIT ?`);
    for (const s of scope.readSpaces)
      for (const row of statement.all(
        tokens.map((t) => '"' + t + '"').join(" OR "),
        spaceKey(s),
        limit,
      ))
        matches.push({
          ref: parse<Source | MemoryRecord>(row)!.ref,
          score: Number(row.score),
        });
    return matches
      .sort((a, b) => a.score - b.score)
      .slice(0, limit)
      .map((r) => ({ ref: r.ref, score: -r.score, channel: "lexical" }));
  }
  setDeliveryState(input: DeliveryStateInput): DeliveryStateRecord {
    nonempty(input.targetId);
    const lifetime: DeliveryLifetime = input.lifetime ?? "persistent";
    const authority: DeliveryAuthority = input.authority ?? "manual";
    const owner = lifetime === "persistent" ? "" : (input.owner ?? "");
    if (!VALID_DELIVERY_MODES.has(input.mode))
      throw Error("Invalid delivery mode: " + input.mode);
    if (!VALID_DELIVERY_AUTHORITIES.has(authority))
      throw Error("Invalid delivery authority: " + authority);
    if (!VALID_DELIVERY_LIFETIMES.has(lifetime))
      throw Error("Invalid delivery lifetime: " + lifetime);
    if (lifetime !== "persistent" && !owner)
      throw Error("Session or request delivery state requires an owner");
    const priority = Number.isFinite(input.priority)
      ? Math.trunc(input.priority!)
      : 0;
    const updatedAt = new Date().toISOString();
    this.#db
      .prepare(
        `INSERT OR REPLACE INTO delivery_states
        (space, target_kind, target_id, lifetime, owner, authority, mode, priority, summary, reason, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
      )
      .run(
        spaceKey(input.space),
        input.targetKind,
        input.targetId,
        lifetime,
        owner,
        authority,
        input.mode,
        priority,
        input.summary ?? null,
        input.reason ?? null,
        updatedAt,
      );
    return {
      space: input.space,
      targetKind: input.targetKind,
      targetId: input.targetId,
      lifetime,
      owner,
      authority,
      mode: input.mode,
      priority,
      ...(input.summary ? { summary: input.summary } : {}),
      ...(input.reason ? { reason: input.reason } : {}),
      updatedAt,
    };
  }
  clearDeliveryState(filter: {
    space: SpaceRef;
    targetKind: "memory" | "source";
    targetId: string;
    authority?: DeliveryAuthority;
    lifetime?: DeliveryLifetime;
    owner?: string;
  }): number {
    nonempty(filter.targetId);
    const clauses = ["space=?", "target_kind=?", "target_id=?"];
    const params: (string | number)[] = [
      spaceKey(filter.space),
      filter.targetKind,
      filter.targetId,
    ];
    if (filter.authority) {
      clauses.push("authority=?");
      params.push(filter.authority);
    }
    if (filter.lifetime) {
      clauses.push("lifetime=?");
      params.push(filter.lifetime);
    }
    if (filter.owner !== undefined) {
      clauses.push("owner=?");
      params.push(filter.owner);
    }
    const res = this.#db
      .prepare(`DELETE FROM delivery_states WHERE ${clauses.join(" AND ")}`)
      .run(...params);
    return Number(res.changes ?? 0);
  }
  listDeliveryStates(
    scope: ReadScope,
    filter: {
      targetKind?: "memory" | "source";
      targetId?: string;
      authority?: DeliveryAuthority;
    } = {},
  ): DeliveryStateRecord[] {
    const out: DeliveryStateRecord[] = [];
    const clauses = ["space=?"];
    if (filter.targetKind) clauses.push("target_kind=?");
    if (filter.targetId) clauses.push("target_id=?");
    if (filter.authority) clauses.push("authority=?");
    const stmt = this.#db.prepare(
      `SELECT space, target_kind, target_id, lifetime, owner, authority, mode, priority, summary, reason, updated_at
       FROM delivery_states WHERE ${clauses.join(" AND ")}`,
    );
    for (const s of scope.readSpaces) {
      const params: string[] = [spaceKey(s)];
      if (filter.targetKind) params.push(filter.targetKind);
      if (filter.targetId) params.push(filter.targetId);
      if (filter.authority) params.push(filter.authority);
      for (const r of stmt.all(...params)) {
        out.push({
          space: s,
          targetKind: String(r.target_kind) as "memory" | "source",
          targetId: String(r.target_id),
          lifetime: String(r.lifetime) as DeliveryLifetime,
          owner: String(r.owner),
          authority: String(r.authority) as DeliveryAuthority,
          mode: String(r.mode) as DeliveryMode,
          priority: Number(r.priority ?? 0),
          ...(r.summary != null ? { summary: String(r.summary) } : {}),
          ...(r.reason != null ? { reason: String(r.reason) } : {}),
          updatedAt: String(r.updated_at),
        });
      }
    }
    return out;
  }
}
