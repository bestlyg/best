import { realpathSync } from "node:fs";
import { DatabaseSync } from "node:sqlite";
import { randomUUID } from "node:crypto";
import { setTimeout as delay } from "node:timers/promises";
import {
  digest,
  encode,
  pack,
  unpack,
  validKey,
  links,
  DiskBlobs,
  type S3Blobs,
} from "./objects.mjs";

type Row = Record<string, any>;
type PgConnection = {
  query(text: string, values?: unknown[]): Promise<{ rows: Row[] }>;
};
export type StoreOptions = {
  path?: string;
  postgres?: PgConnection;
  blobs?: DiskBlobs | S3Blobs;
};
const schema = [
  "CREATE TABLE IF NOT EXISTS best_settings (name TEXT PRIMARY KEY, value TEXT NOT NULL)",
  "CREATE TABLE IF NOT EXISTS best_objects (id TEXT PRIMARY KEY, body BYTEA, locator TEXT, base TEXT)",
  "CREATE TABLE IF NOT EXISTS best_refs (name TEXT PRIMARY KEY, id TEXT NOT NULL)",
];
export class Catalog {
  readonly storagePaths: string[] = [];
  private sqlite?: DatabaseSync;
  private pg?: PgConnection;
  private blobs?: DiskBlobs | S3Blobs;
  private prefix = "";
  private closed = false;
  private tail = Promise.resolve();
  constructor({ path, postgres, blobs }: StoreOptions) {
    if (postgres && path !== undefined) throw Error("Choose a single catalog");
    if (!postgres) this.sqlite = new DatabaseSync(path ?? ":memory:");
    if (path && path !== ":memory:")
      this.storagePaths.push(realpathSync.native(path));
    if (blobs instanceof DiskBlobs) this.storagePaths.push(blobs.root);
    this.pg = postgres;
    this.blobs = blobs;
  }
  async sql(
    statement: string,
    ...args: (string | Buffer | null)[]
  ): Promise<Row[]> {
    if (this.sqlite) return this.sqlite.prepare(statement).all(...args);
    let i = 0;
    return (
      await this.pg!.query(
        statement.replace(/\?/g, () => "$" + ++i),
        args,
      )
    ).rows;
  }
  private enqueue<T>(fn: () => Promise<T>) {
    const job = this.tail.then(fn);
    this.tail = job.then(
      () => {},
      () => {},
    );
    return job;
  }
  transaction<T>(fn: () => Promise<T>) {
    return this.enqueue(async () => {
      if (this.closed) throw Error("Store closed");
      const deadline = Date.now() + 10000;
      for (;;) {
        try {
          await this.sql(this.sqlite ? "BEGIN IMMEDIATE" : "BEGIN");
          break;
        } catch (err) {
          if (
            !this.sqlite ||
            (err as { errcode?: number }).errcode !== 5 ||
            Date.now() >= deadline
          )
            throw err;
          await delay(10);
        }
      }
      try {
        if (this.pg)
          await this.sql(
            "SELECT pg_advisory_xact_lock(1146377043, hashtext(current_schema()))",
          );
        const result = await fn();
        await this.sql("COMMIT");
        return result;
      } catch (e) {
        await this.sql("ROLLBACK");
        throw e;
      }
    });
  }
  async init() {
    await this.transaction(async () => {
      for (const ddl of schema) await this.sql(ddl);
      const settings = new Map(
        (await this.sql("SELECT name,value FROM best_settings")).map((row) => [
          row.name,
          row.value,
        ]),
      );
      const mode = this.blobs ? "external" : "inline";
      if (!settings.size) {
        settings
          .set("format", "1")
          .set("mode", mode)
          .set("prefix", randomUUID().replaceAll("-", ""));
        for (const [name, value] of settings)
          await this.sql("INSERT INTO best_settings VALUES(?,?)", name, value);
        const tree = await this.put(Buffer.from("T[]"));
        const initial = await this.put(encode("C", [tree, [], ""]));
        await this.sql("INSERT INTO best_refs VALUES('b/main',?)", initial);
      }
      if (
        settings.get("format") !== "1" ||
        settings.get("mode") !== mode ||
        !/^[a-f0-9]{32}$/.test(settings.get("prefix"))
      )
        throw Error("Incompatible BestStore format or blob mode");
      this.prefix = settings.get("prefix") + "/";
    });
  }
  async row(key: string) {
    if (!validKey(key)) throw Error("Invalid object id");
    return (
      await this.sql(
        "SELECT body,locator,base FROM best_objects WHERE id=?",
        key,
      )
    )[0];
  }
  async get(key: string, independent = false): Promise<Buffer> {
    const row = await this.row(key);
    if (!row) throw Error("Unknown object " + key);
    const { locator, base } = row;
    if (independent && base !== null) throw Error("Nested delta");
    if (locator !== null && !validKey(locator)) throw Error("Invalid locator");
    const data =
      locator === null
        ? Buffer.from(row.body)
        : await this.blobs!.read(this.prefix + locator);
    const raw = unpack(
      data,
      base !== null ? await this.get(base, true) : undefined,
    );
    if (digest(raw) !== key) throw Error("Object digest mismatch");
    return raw;
  }
  async fields<T>(key: string, tag: string): Promise<T> {
    const raw = await this.get(key);
    if (raw[0] !== tag.charCodeAt(0)) throw Error("Unexpected object kind");
    return JSON.parse(raw.subarray(1).toString());
  }
  async put(raw: Buffer, previous?: string) {
    const key = digest(raw);
    if (await this.row(key)) return key;
    const prior =
      previous && (await this.row(previous))?.base === null
        ? { key: previous, old: await this.get(previous) }
        : undefined;
    const [data, base] = pack(raw, prior);
    let locator = null;
    if (this.blobs && raw[0] === 66) {
      locator = digest(data);
      await this.blobs.write(this.prefix + locator, data);
    }
    await this.sql(
      "INSERT INTO best_objects VALUES(?,?,?,?)",
      key,
      locator ? null : data,
      locator,
      base,
    );
    return key;
  }
  async collect() {
    const dead = await this.transaction(async () => {
      const todo = (await this.sql("SELECT id FROM best_refs")).map(
        (row) => row.id,
      );
      const live = new Set<string>();
      while (todo.length) {
        const key = todo.pop();
        if (live.has(key)) continue;
        live.add(key);
        const row = await this.row(key);
        if (!row) throw Error("Missing reachable object");
        if (row.base) todo.push(row.base);
        if (row.locator === null)
          for (const child of links(await this.get(key))) todo.push(child);
      }
      let count = 0;
      for (const { id } of await this.sql("SELECT id FROM best_objects")) {
        if (live.has(id)) continue;
        await this.sql("DELETE FROM best_objects WHERE id=?", id);
        count++;
      }
      return count;
    });
    // Sweep only after a durable metadata commit and a fresh inventory.
    const blobs = this.blobs;
    if (blobs)
      await this.transaction(async () => {
        const keep = new Set(
          (
            await this.sql(
              "SELECT locator FROM best_objects WHERE locator IS NOT NULL",
            )
          ).map((row) => this.prefix + row.locator),
        );
        for await (const key of blobs.keys(this.prefix))
          if (
            key.startsWith(this.prefix) &&
            validKey(key.slice(this.prefix.length)) &&
            !keep.has(key)
          )
            await blobs.delete(key);
      });
    return dead;
  }
  close() {
    return this.enqueue(async () => {
      if (!this.closed) this.sqlite?.close();
      this.closed = true;
    });
  }
}
