import { realpathSync, existsSync } from "node:fs";
import { isAbsolute, dirname, join, basename } from "node:path";
import { randomUUID } from "node:crypto";
import type { DatabaseSync } from "node:sqlite";
import { StreamVolume } from "./views.mjs";
import { checkOptions } from "./options.mjs";
import {
  VolumeFileNotFoundError,
  VolumeCapabilities,
  validateVolumePath,
  VOLUME_MAX_BYTES,
  type VolumeCapability,
  type VolumeOptions,
  type VolumeEntry,
  type VolumeFileStat,
  type VolumeReadOptions,
  type VolumeCommitOptions,
} from "./volumes.mjs";

const schema = [
  "CREATE TABLE IF NOT EXISTS sandbox_files (namespace TEXT NOT NULL,path TEXT NOT NULL,parent TEXT NOT NULL,name TEXT NOT NULL,version TEXT NOT NULL,content BLOB,PRIMARY KEY(namespace,path))",
  "CREATE INDEX IF NOT EXISTS sandbox_children ON sandbox_files(namespace,parent,name)",
  "CREATE TABLE IF NOT EXISTS sandbox_revisions(namespace TEXT PRIMARY KEY,revision TEXT NOT NULL)",
].join(";");
function split(path: string) {
  const i = validateVolumePath(path).lastIndexOf("/");
  return [i < 0 ? "" : path.slice(0, i), path.slice(i + 1)];
}
/** Store files as SQLite blobs in a dedicated database and namespace. */
export class DatabaseVolume extends StreamVolume {
  private ready = false;
  private database: string;
  private ns: string;
  constructor(
    database: string,
    namespace: string,
    options: VolumeOptions = {},
  ) {
    super();
    checkOptions(options, ["capabilities"]);
    if (
      !isAbsolute(database) ||
      typeof namespace !== "string" ||
      !namespace ||
      namespace.includes("\0")
    )
      throw Error("Expected absolute SQLite path and nonempty namespace");
    this.database = existsSync(database)
      ? realpathSync(database)
      : join(realpathSync(dirname(database)), basename(database));
    this.storagePaths = [this.database];
    this.ns = namespace;
    this.capabilities = options.capabilities ?? new VolumeCapabilities();
  }
  private async run<T>(
    operation: (db: DatabaseSync) => T,
    permission?: VolumeCapability,
  ) {
    if (permission && !this.capabilities[permission])
      throw Error("Operation denied");
    const { DatabaseSync } = await import("node:sqlite");
    const db = new DatabaseSync(this.database, {
      readOnly: !this.capabilities.writable,
    });
    try {
      db.exec("PRAGMA busy_timeout=5000");
      if (!this.ready && this.capabilities.writable) {
        db.exec(schema);
        this.ready = true;
      }
      db.exec(permission ? "BEGIN IMMEDIATE" : "BEGIN");
      const result = operation(db);
      if (permission) {
        db.prepare("INSERT OR REPLACE INTO sandbox_revisions VALUES(?,?)").run(
          this.ns,
          randomUUID(),
        );
        db.exec("COMMIT");
      }
      return result;
    } finally {
      db.close();
    }
  }
  private info(db: DatabaseSync, path: string): VolumeFileStat {
    const row = db
      .prepare(
        "SELECT length(content) AS size,version FROM sandbox_files WHERE namespace=? AND path=?",
      )
      .get(this.ns, validateVolumePath(path));
    if (!row) throw new VolumeFileNotFoundError(path);
    return {
      isDir: row.size === null,
      size: row.size === null ? undefined : Number(row.size),
      version: String(row.version),
    };
  }
  private directory(db: DatabaseSync, path: string) {
    if (path && !this.info(db, path).isDir) throw Error("Not a directory");
  }
  override async *iterDir(path: string): AsyncIterable<VolumeEntry> {
    if (!this.capabilities.listDir) throw Error("Listing denied");
    let after = "",
      revision: string | undefined;
    for (;;) {
      const rows = await this.run((db) => {
        this.directory(db, path);
        const current = db
          .prepare("SELECT revision FROM sandbox_revisions WHERE namespace=?")
          .get(this.ns)?.revision as string | undefined;
        if (after && current !== revision)
          throw Error("Directory changed during pagination");
        revision = current;
        return db
          .prepare(
            "SELECT name,length(content) AS size,version FROM sandbox_files WHERE namespace=? AND parent=? AND name>? ORDER BY name LIMIT 128",
          )
          .all(this.ns, path, after);
      });
      for (const row of rows) {
        after = String(row.name);
        yield {
          name: after,
          type: row.size === null ? "directory" : "file",
          size: row.size === null ? undefined : Number(row.size),
          version: String(row.version),
        };
      }
      if (rows.length < 128) break;
    }
  }
  override async stat(path: string) {
    return this.run((db) => this.info(db, path));
  }
  private async fetch(
    path: string,
    offset: number,
    length: number,
    whole: boolean,
  ) {
    if (!this.capabilities.read) throw Error("Read denied");
    if (
      !Number.isSafeInteger(offset) ||
      !Number.isSafeInteger(length) ||
      offset < 0 ||
      length < 0
    )
      throw Error("Invalid range");
    return this.run((db) => {
      const info = this.info(db, path);
      if (info.isDir) throw Error("Expected a file");
      if (whole && info.size! > length) throw Error("File exceeds limit");
      const row = db
        .prepare(
          "SELECT substr(content,?,?) AS data FROM sandbox_files WHERE namespace=? AND path=?",
        )
        .get(offset + 1, Math.min(length, VOLUME_MAX_BYTES), this.ns, path)!;
      return row.data === null
        ? new Uint8Array()
        : (row.data as Uint8Array<ArrayBuffer>);
    });
  }
  async read(
    path: string,
    { maxBytes }: VolumeReadOptions = { maxBytes: VOLUME_MAX_BYTES },
  ) {
    return this.fetch(path, 0, Math.min(maxBytes, VOLUME_MAX_BYTES), true);
  }
  override async readRange(path: string, offset: number, length: number) {
    return this.fetch(path, offset, length, false);
  }
  private save(
    path: string,
    data: Uint8Array | null,
    version: string | null,
    permission: VolumeCapability,
  ) {
    const [parent, name] = split(path);
    const token = randomUUID();
    return this.run((db) => {
      if (version === null) {
        this.directory(db, parent);
        db.prepare("INSERT INTO sandbox_files VALUES(?,?,?,?,?,?)").run(
          this.ns,
          path,
          parent,
          name,
          token,
          data,
        );
      } else if (
        !db
          .prepare(
            "UPDATE sandbox_files SET content=?,version=? WHERE namespace=? AND path=? AND content IS NOT NULL AND version=?",
          )
          .run(data, token, this.ns, path, version).changes
      )
        throw Error("Version conflict");
      return token;
    }, permission);
  }
  override async commit(
    path: string,
    content: Uint8Array,
    opts: VolumeCommitOptions,
  ) {
    if (!(content instanceof Uint8Array) || content.length > VOLUME_MAX_BYTES)
      throw Error("Invalid file or size");
    const { version } = opts;
    return this.save(
      path,
      content,
      version,
      version === null ? "create" : "write",
    );
  }
  override async mkdir(path: string) {
    await this.save(path, null, null, "mkdir");
  }
  private async remove(path: string, directory: boolean) {
    await this.run(
      (db) => {
        if (this.info(db, path).isDir !== directory)
          throw Error("Wrong entry type");
        if (
          directory &&
          db
            .prepare(
              "SELECT 1 FROM sandbox_files WHERE namespace=? AND parent=? LIMIT 1",
            )
            .get(this.ns, path)
        )
          throw Error("Directory not empty");
        db.prepare(
          "DELETE FROM sandbox_files WHERE namespace=? AND path=?",
        ).run(this.ns, path);
      },
      directory ? "rmdir" : "delete",
    );
  }
  override async unlink(path: string) {
    await this.remove(path, false);
  }
  override async rmdir(path: string) {
    await this.remove(path, true);
  }
  override async rename(source: string, target: string) {
    const [parent, name] = split(target);
    await this.run((db) => {
      this.directory(db, parent);
      if (this.info(db, source).isDir) throw Error("Expected a file");
      db.prepare(
        "UPDATE sandbox_files SET path=?,parent=?,name=?,version=? WHERE namespace=? AND path=?",
      ).run(target, parent, name, randomUUID(), this.ns, source);
    }, "rename");
  }
}
