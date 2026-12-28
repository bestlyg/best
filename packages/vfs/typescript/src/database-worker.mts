import { parentPort } from "node:worker_threads";
import { DatabaseSync } from "node:sqlite";
import { randomUUID } from "node:crypto";
import {
  validateVolumePath,
  VolumeFileNotFoundError,
  type VolumeFileStat,
  type VolumeEntry,
} from "./volumes.mjs";

export type Operation =
  | { op: "tree"; path: string; limit: number; bytes: number }
  | { op: "stat"; path: string }
  | { op: "page"; path: string; after: string; revision?: string }
  | { op: "read"; path: string; offset: number; length: number; whole: boolean }
  | {
      op: "save";
      path: string;
      data: Uint8Array | null;
      version: string | null;
    }
  | { op: "remove"; path: string; directory: boolean; version?: string }
  | { op: "rename"; path: string; target: string };
export type Query = {
  file: string;
  ns: string;
  writable: boolean;
  operation: Operation;
};

const schema = [
  "CREATE TABLE IF NOT EXISTS vfs_files (namespace TEXT NOT NULL,path TEXT NOT NULL,parent TEXT NOT NULL,name TEXT NOT NULL,version TEXT NOT NULL,content BLOB,PRIMARY KEY(namespace,path))",
  "CREATE INDEX IF NOT EXISTS vfs_children ON vfs_files(namespace,parent,name)",
  "CREATE TABLE IF NOT EXISTS vfs_revisions(namespace TEXT PRIMARY KEY,revision TEXT NOT NULL)",
].join(";");
function split(path: string) {
  const i = validateVolumePath(path).lastIndexOf("/");
  return [i < 0 ? "" : path.slice(0, i), path.slice(i + 1)];
}

function transaction({ file, ns, writable, operation: q }: Query) {
  const db = new DatabaseSync(file, { readOnly: !writable });
  try {
    db.exec("PRAGMA busy_timeout=5000");
    if (writable) db.exec(schema);
    const write = q.op === "save" || q.op === "remove" || q.op === "rename";
    db.exec(write ? "BEGIN IMMEDIATE" : "BEGIN");
    const result = execute(db, ns, q);
    if (write) {
      db.prepare("INSERT OR REPLACE INTO vfs_revisions VALUES(?,?)").run(
        ns,
        randomUUID(),
      );
      db.exec("COMMIT");
    }
    return result;
  } finally {
    db.close();
  }
}

function execute(db: DatabaseSync, ns: string, q: Operation) {
  function info(path: string): VolumeFileStat {
    const row = db
      .prepare(
        "SELECT length(content) AS size,version FROM vfs_files WHERE namespace=? AND path=?",
      )
      .get(ns, validateVolumePath(path));
    if (!row) throw new VolumeFileNotFoundError(path);
    return {
      isDir: row.size === null,
      size: row.size === null ? undefined : Number(row.size),
      version: String(row.version),
    };
  }
  function directory(path: string) {
    if (path && !info(path).isDir) throw Error("Not a directory");
  }
  const { path } = q;
  switch (q.op) {
    case "stat":
      return info(path);
    case "tree": {
      directory(path);
      const output = new Map<string, VolumeEntry[]>([["", []]]);
      let cost = 512 + Buffer.byteLength(path),
        count = 0;
      const rows = db
        .prepare(
          "SELECT parent,name,length(content) AS size,version FROM vfs_files WHERE namespace=? AND parent IN (SELECT ? UNION ALL SELECT path FROM vfs_files WHERE namespace=? AND parent=? AND content IS NULL LIMIT ?) ORDER BY parent,name LIMIT ?",
        )
        .iterate(ns, path, ns, path, q.limit + 1, q.limit + 1);
      for (const row of rows) {
        const parent = String(row.parent),
          name = String(row.name),
          version = String(row.version);
        cost +=
          256 +
          (row.size === null ? 256 : 0) +
          Buffer.byteLength(parent) +
          2 * Buffer.byteLength(name) +
          Buffer.byteLength(version);
        if (++count > q.limit || cost > q.bytes) return undefined;
        const key =
          parent === path ? "" : parent.slice(parent.lastIndexOf("/") + 1);
        if (!output.has(key)) output.set(key, []);
        output.get(key)!.push({
          name,
          type: row.size === null ? "directory" : "file",
          size: row.size === null ? undefined : Number(row.size),
          version,
        });
        if (!key && row.size === null && !output.has(name))
          output.set(name, []);
      }
      return output;
    }
    case "page": {
      directory(path);
      const revision = db
        .prepare("SELECT revision FROM vfs_revisions WHERE namespace=?")
        .get(ns)?.revision;
      if (q.after && revision !== q.revision)
        throw Error("Directory changed during pagination");
      const rows = db
        .prepare(
          "SELECT name,length(content) AS size,version FROM vfs_files WHERE namespace=? AND parent=? AND name>? ORDER BY name LIMIT 128",
        )
        .all(ns, path, q.after);
      return { rows, revision };
    }
    case "read": {
      const entry = info(path);
      if (entry.isDir) throw Error("Expected a file");
      if (q.whole && entry.size! > q.length) throw Error("File exceeds limit");
      if (q.length === 0 || q.offset >= entry.size!) return new Uint8Array();
      return db
        .prepare(
          "SELECT substr(content,?,?) AS data FROM vfs_files WHERE namespace=? AND path=?",
        )
        .get(q.offset + 1, q.length, ns, path)!.data as Uint8Array;
    }
    case "save": {
      const [parent, name] = split(path),
        token = randomUUID();
      if (q.version === null) {
        directory(parent);
        // Node 22 can bind a cloned zero-length typed array as SQL NULL.
        // Only a directory may have NULL content, even after a worker transfer.
        db.prepare(
          "INSERT INTO vfs_files VALUES(?,?,?,?,?,CASE WHEN ? THEN NULL ELSE coalesce(?,zeroblob(0)) END)",
        ).run(ns, path, parent, name, token, Number(q.data === null), q.data);
      } else if (
        !db
          .prepare(
            "UPDATE vfs_files SET content=coalesce(?,zeroblob(0)),version=? WHERE namespace=? AND path=? AND content IS NOT NULL AND version=?",
          )
          .run(q.data, token, ns, path, q.version).changes
      )
        throw Error("Version conflict");
      return token;
    }
    case "remove": {
      const entry = info(path);
      if (entry.isDir !== q.directory) throw Error("Wrong entry type");
      if (q.version !== undefined && entry.version !== q.version)
        throw Error("Version conflict");
      if (
        q.directory &&
        db
          .prepare(
            "SELECT 1 FROM vfs_files WHERE namespace=? AND parent=? LIMIT 1",
          )
          .get(ns, path)
      )
        throw Error("Directory not empty");
      db.prepare("DELETE FROM vfs_files WHERE namespace=? AND path=?").run(
        ns,
        path,
      );
      return;
    }
    case "rename": {
      const [parent, name] = split(q.target);
      directory(parent);
      if (info(path).isDir) throw Error("Expected a file");
      db.prepare(
        "UPDATE vfs_files SET path=?,parent=?,name=?,version=? WHERE namespace=? AND path=?",
      ).run(q.target, parent, name, randomUUID(), ns, path);
      return;
    }
  }
}

parentPort!.on("message", (query: Query) => {
  try {
    const result = transaction(query);
    parentPort!.postMessage(
      { result },
      result instanceof Uint8Array && result.buffer instanceof ArrayBuffer
        ? [result.buffer]
        : [],
    );
  } catch (error) {
    parentPort!.postMessage({
      error: error instanceof Error ? error.message : "SQLite operation failed",
      missing: error instanceof VolumeFileNotFoundError,
    });
  }
});
