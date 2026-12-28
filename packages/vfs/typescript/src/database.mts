import { realpathSync, existsSync } from "node:fs";
import { isAbsolute, dirname, join, basename } from "node:path";
import { Worker } from "node:worker_threads";
import type { Operation, Query } from "./database-worker.mjs";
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

// Keep one transaction per file in flight. A locked file must not stall the
// event loop or occupy all workers. Busy workers keep the Node process alive.
type Job = {
  query: Query;
  size: number;
  timer: NodeJS.Timeout;
  resolve: (value: unknown) => void;
  reject: (error: unknown) => void;
};
const pending: Job[] = [],
  busy = new Set<string>(),
  idle = new Map<Worker, NodeJS.Timeout>();
let bytes = 0;
function schedule() {
  while (busy.size < 2) {
    const i = pending.findIndex((j) => !busy.has(j.query.file));
    if (i < 0) return;
    const [job] = pending.splice(i, 1);
    clearTimeout(job.timer);
    const { query } = job;
    busy.add(query.file);
    let worker: Worker | undefined = idle.keys().next().value;
    function finish() {
      busy.delete(query.file);
      bytes -= job.size;
    }
    function failed(error: unknown) {
      if (worker) {
        worker.removeAllListeners();
        void worker.terminate();
      }
      finish();
      job.reject(error);
      schedule();
    }
    try {
      if (worker) {
        clearTimeout(idle.get(worker));
        idle.delete(worker);
        worker.ref();
      } else
        worker = new Worker(new URL("./database-worker.mjs", import.meta.url), {
          execArgv: [],
        });
      const current = worker;
      const exited = () => failed(Error("Database worker stopped"));
      current.once("error", failed);
      current.once("exit", exited);
      current.once("message", ({ error, missing, result }) => {
        current.off("error", failed);
        current.off("exit", exited);
        finish();
        if (error !== undefined)
          job.reject(
            missing ? new VolumeFileNotFoundError(error) : Error(error),
          );
        else job.resolve(result);
        current.unref();
        idle.set(
          current,
          setTimeout(() => {
            idle.delete(current);
            void current.terminate();
          }, 10000).unref(),
        );
        schedule();
      });
      const data = query.operation.op === "save" && query.operation.data;
      current.postMessage(query, data ? [data.buffer as ArrayBuffer] : []);
    } catch (e) {
      failed(e);
    }
  }
}

/** Store files as SQLite blobs in a dedicated database and namespace. */
export class DatabaseVolume extends StreamVolume {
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
    operation: Operation,
    permission?: VolumeCapability,
  ): Promise<T> {
    if (permission && !this.capabilities[permission])
      throw Error("Operation denied");
    const size =
      operation.op === "save" ? (operation.data?.byteLength ?? 0) : 0;
    if (pending.length >= 256 || bytes + size > 128 << 20)
      throw Error("Database queue limit exceeded");
    if (operation.op === "save" && operation.data)
      operation.data = new Uint8Array(operation.data);
    bytes += size;
    return new Promise<T>((resolve, reject) => {
      const job: Job = {
        query: {
          file: this.database,
          ns: this.ns,
          writable: this.capabilities.writable,
          operation,
        },
        size,
        resolve: (value) => resolve(value as T),
        reject,
        // Only reject waiting jobs. A running transaction may have committed.
        timer: setTimeout(() => {
          const index = pending.indexOf(job);
          if (index < 0) return;
          pending.splice(index, 1);
          bytes -= size;
          reject(Error("Database queue timeout"));
        }, 5000),
      };
      pending.push(job);
      schedule();
    });
  }
  override async listTree(path: string, maxEntries: number, maxBytes: number) {
    if (!this.capabilities.listDir || !this.capabilities.read)
      throw Error("Listing denied");
    if (![maxEntries, maxBytes].every((n) => Number.isSafeInteger(n) && n > 0))
      throw Error("Invalid directory limits");
    return this.run<ReadonlyMap<string, readonly VolumeEntry[]> | undefined>({
      op: "tree",
      path,
      limit: Math.min(100000, maxEntries),
      bytes: maxBytes,
    });
  }
  override async *iterDir(path: string): AsyncIterable<VolumeEntry> {
    if (!this.capabilities.listDir) throw Error("Listing denied");
    let after = "",
      revision: string | undefined;
    for (;;) {
      const page = await this.run<{
        rows: { name: string; size: number | null; version: string }[];
        revision?: string;
      }>({ op: "page", path, after, revision });
      revision = page.revision;
      const rows = page.rows;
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
    return this.run<VolumeFileStat>({
      op: "stat",
      path: validateVolumePath(path),
    });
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
    return this.run<Uint8Array<ArrayBuffer>>({
      op: "read",
      path: validateVolumePath(path),
      offset,
      length: Math.min(length, VOLUME_MAX_BYTES),
      whole,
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
    return this.run<string>(
      { op: "save", path: validateVolumePath(path), data, version },
      permission,
    );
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
  private async remove(path: string, directory: boolean, version?: string) {
    await this.run(
      { op: "remove", path: validateVolumePath(path), directory, version },
      directory ? "rmdir" : "delete",
    );
  }
  override async unlink(path: string) {
    await this.remove(path, false);
  }
  override async unlinkIfVersion(path: string, version: string) {
    await this.remove(path, false, version);
  }
  override async rmdir(path: string) {
    await this.remove(path, true);
  }
  override async rename(source: string, target: string) {
    await this.run(
      {
        op: "rename",
        path: validateVolumePath(source),
        target: validateVolumePath(target),
      },
      "rename",
    );
  }
}
