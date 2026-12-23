import { DatabaseSync } from "node:sqlite";
import { createHash } from "node:crypto";
import {
  type Ref,
  type SpaceRef,
  type MemoryRecord,
  type Source,
  type ChangeEvent,
  type CommitReceipt,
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

// No await is allowed between a head check, a version insert and a consumer checkpoint.
export class SQLiteSemanticStore {
  readonly #db: DatabaseSync;
  constructor(path = ":memory:") {
    this.#db = new DatabaseSync(path);
    this.#db.exec(`
   PRAGMA busy_timeout=5000;
   CREATE TABLE IF NOT EXISTS versions(
     space TEXT NOT NULL, object TEXT NOT NULL, id TEXT NOT NULL PRIMARY KEY,
     seq INTEGER NOT NULL, data TEXT NOT NULL, withdrawn INTEGER NOT NULL, indexed INTEGER NOT NULL,
     UNIQUE(space,seq)
   );
   CREATE INDEX IF NOT EXISTS head_order ON versions(space,object,seq DESC);
   CREATE TABLE IF NOT EXISTS operations(space TEXT NOT NULL,op TEXT NOT NULL,seq INTEGER NOT NULL,
      fingerprint TEXT NOT NULL,data TEXT NOT NULL,PRIMARY KEY(space,op),UNIQUE(space,seq));
   CREATE TABLE IF NOT EXISTS offsets(space TEXT NOT NULL,consumer TEXT NOT NULL,seq INTEGER NOT NULL,PRIMARY KEY(space,consumer));
   CREATE TABLE IF NOT EXISTS vectors(space TEXT NOT NULL,id TEXT NOT NULL,data TEXT NOT NULL,PRIMARY KEY(space,id));
   CREATE VIRTUAL TABLE IF NOT EXISTS lexical USING fts5(space UNINDEXED,id UNINDEXED,body);
  `);
  }
  close() {
    this.#db.close();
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
  commit(writes: PreparedWrite[], offset?: Offset, chunks?: VectorChunk[]) {
    this.#db.exec("BEGIN IMMEDIATE");
    try {
      if (offset) {
        const { space, consumer, expected, next } = offset;
        if (
          this.offset(space, consumer) !== expected ||
          next !== expected + 1 ||
          next > this.seq(space) ||
          writes.some((w) => spaceKey(w.row.ref.space) !== spaceKey(space))
        )
          throw new VersionConflict("Consumer offset conflict");
        this.#db
          .prepare("INSERT OR REPLACE INTO offsets VALUES(?,?,?)")
          .run(spaceKey(space), consumer, next);
      }
      const receipts = writes.map((w) => this.#insert(w, offset));
      if (chunks?.length) {
        const { ref } = chunks[0];
        this.#db
          .prepare("INSERT OR REPLACE INTO vectors VALUES(?,?,?)")
          .run(spaceKey(ref.space), refKey(ref), JSON.stringify(chunks));
      }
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
  *vectors(scope: ReadScope): Generator<VectorChunk> {
    const stmt = this.#db.prepare("SELECT data FROM vectors WHERE space=?");
    for (const space of scope.readSpaces)
      for (const r of stmt.iterate(spaceKey(space)))
        yield* parse<VectorChunk[]>(r)!;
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
}
export class InMemorySemanticStore extends SQLiteSemanticStore {
  constructor() {
    super();
  }
}
