import { createHash } from "node:crypto";
import type { SandboxSession } from "./core.mjs";
import type { RunnerFileTree } from "./contracts.mjs";
import { IndexedVolume } from "./archives.mjs";
import { FileIndex } from "./views.mjs";
import { Transfer } from "./workspace.mjs";
import {
  VOLUME_MAX_BYTES,
  Volume,
  VolumeFileNotFoundError,
  validateVolumePath,
} from "./volumes.mjs";

const BLOCK = 1 << 20,
  MANIFEST = 4 << 20;
const hash = (data: Uint8Array) =>
  createHash("sha256").update(data).digest("hex");
type Item = [string | null, string[]];
const order = (a: string, b: string) =>
  Buffer.compare(Buffer.from(a), Buffer.from(b));
function id(key: string) {
  if (typeof key !== "string" || !/^[a-f0-9]{64}$/.test(key))
    throw Error("Invalid history digest");
  return key;
}
/** Capture immutable versions in a dedicated host volume outside the guest view. */
export class WorkspaceHistory {
  constructor(private store: Volume) {
    if (!(store instanceof Volume) || !store.capabilities.read)
      throw Error("Expected readable history volume");
  }
  private async get(key: string, maxBytes: number) {
    const data = await this.store.read(id(key), { maxBytes });
    if (data.length > maxBytes || hash(data) !== key)
      throw Error("History digest mismatch");
    return data;
  }
  private async put(data: Uint8Array, limit: number) {
    if (data.length > limit) throw Error("History object too large");
    const key = hash(data);
    try {
      await this.get(key, limit);
    } catch (e) {
      if (!(e instanceof VolumeFileNotFoundError)) throw e;
      if (!this.store.capabilities.create) throw Error("Read-only history");
      try {
        await this.store.commit(key, data, { version: null });
      } catch (error) {
        try {
          await this.get(key, limit);
        } catch {
          throw error;
        }
      }
    }
    return key;
  }
  /** Queue a capture. Return the SHA-256 of the canonical UTF-8 manifest. */
  capture(session: SandboxSession): Promise<string> {
    return session.workspaceJob(async () => {
      const transfer = new Transfer(session.vfs),
        { tree } = await session.vfs.stage(session.vfs.workspacePath, transfer),
        rows = [];
      for (const path of Object.keys(tree).sort(order)) {
        const key = tree[path],
          parts: string[] = [];
        if (key) {
          const [v, p] = session.vfs.resolve(
              session.vfs.workspacePath + "/" + path,
              "read",
            ),
            n = Number(key.split("-")[0]);
          const whole =
            v.readRange === Volume.prototype.readRange
              ? await v.read(p, { maxBytes: n })
              : undefined;
          const digest = createHash("sha256");
          for (let offset = 0; offset < n; offset += BLOCK) {
            const size = Math.min(BLOCK, n - offset);
            const data = whole
              ? whole.subarray(offset, offset + size)
              : await v.readRange(p, offset, size);
            if (data.length !== size) throw Error("Incomplete file");
            digest.update(data);
            parts.push(await this.put(data, BLOCK));
          }
          if (key !== n + "-" + digest.digest("hex"))
            throw Error("Workspace changed");
        }
        rows.push([path, key, parts]);
      }
      return this.put(Buffer.from(JSON.stringify(rows)), MANIFEST);
    });
  }
  private async manifest(version: string) {
    const rows = JSON.parse(
      new TextDecoder("utf-8", { fatal: true }).decode(
        await this.get(version, MANIFEST),
      ),
    );
    if (!Array.isArray(rows) || rows.length > 4096)
      throw Error("Invalid history");
    const out = new Map<string, Item>();
    let total = 0;
    for (const row of rows) {
      if (!Array.isArray(row) || row.length !== 3)
        throw Error("Invalid history entry");
      const [path, key, parts] = row;
      validateVolumePath(path);
      if (
        out.has(path) ||
        !Array.isArray(parts) ||
        (path.includes("/") &&
          out.get(path.slice(0, path.lastIndexOf("/")))?.[0] !== null)
      )
        throw Error("Invalid history path");
      if (key === null) {
        if (parts.length) throw Error("Invalid directory");
      } else {
        const n = Number(key.split("-")[0]);
        if (
          !/^(0|[1-9][0-9]{0,7})-[a-f0-9]{64}$/.test(key) ||
          n > VOLUME_MAX_BYTES ||
          parts.length !== Math.ceil(n / BLOCK)
        )
          throw Error("Invalid history file");
        total += n;
        if (total > 256 << 20) throw Error("History too large");
        for (const part of parts) id(part);
      }
      out.set(path, [key, parts]);
    }
    return out;
  }
  /** Mount an immutable manifest without restoring or reading all its blocks. */
  async open(version: string): Promise<Volume> {
    const history = this,
      manifest = await this.manifest(version),
      tree = new FileIndex();
    for (const [path, [key]] of manifest) {
      if (key === null) tree.add(path, true);
      else tree.add(path, false, Number(key.split("-")[0]), key);
    }
    return new (class extends IndexedVolume {
      override sources = [history.store];
      protected override async index() {
        return tree;
      }
      async read(path: string, { maxBytes } = { maxBytes: VOLUME_MAX_BYTES }) {
        const size = tree.file(path).size!;
        if (size > maxBytes) throw Error("File exceeds limit");
        const data = new Uint8Array(size);
        let offset = 0;
        for await (const block of history.blocks(manifest.get(path)!)) {
          data.set(block, offset);
          offset += block.byteLength;
        }
        return data;
      }
      override async readRange(path: string, offset: number, length: number) {
        const size = tree.file(path).size!;
        if (
          !Number.isSafeInteger(offset) ||
          !Number.isSafeInteger(length) ||
          offset < 0 ||
          length < 0
        )
          throw Error("Invalid range");
        const end = Math.min(size, offset + length);
        const data = new Uint8Array(Math.max(0, end - offset));
        const parts = manifest.get(path)![1];
        for (
          let i = Math.floor(offset / BLOCK);
          i * BLOCK < end && offset < end;
          i++
        ) {
          const block = await history.get(parts[i], BLOCK);
          const start = i * BLOCK;
          if (block.length !== Math.min(BLOCK, size - start))
            throw Error("Incomplete history block");
          data.set(
            block.subarray(Math.max(0, offset - start), end - start),
            Math.max(0, start - offset),
          );
        }
        return data;
      }
    })();
  }
  /** List added, changed and removed relative paths without loading file bodies. */
  async diff(before: string, after: string) {
    const a = await this.manifest(before),
      b = await this.manifest(after);
    return {
      added: [...b.keys()].filter((k) => !a.has(k)).sort(order),
      removed: [...a.keys()].filter((k) => !b.has(k)).sort(order),
      changed: [...a.keys()]
        .filter((k) => b.has(k) && a.get(k)![0] !== b.get(k)![0])
        .sort(order),
    };
  }
  private async *blocks([key, parts]: Item) {
    if (key === null) throw Error("Expected a file");
    const digest = createHash("sha256");
    let size = 0;
    for (const part of parts) {
      const data = await this.get(part, BLOCK);
      if (data.length !== Math.min(BLOCK, Number(key.split("-")[0]) - size))
        throw Error("Incomplete history block");
      size += data.length;
      digest.update(data);
      yield data;
    }
    if (key !== size + "-" + digest.digest("hex"))
      throw Error("File digest mismatch");
  }
  /** Stream verified blocks without starting a session. */
  async *read(version: string, path: string): AsyncGenerator<Uint8Array> {
    const item = (await this.manifest(version)).get(validateVolumePath(path));
    if (!item) throw new VolumeFileNotFoundError(path);
    yield* this.blocks(item);
  }
  /** Restore one relative file or the full version. Overwriting requires replace=true. */
  restore(
    session: SandboxSession,
    version: string,
    options: { path?: string; replace?: boolean } = {},
  ): Promise<void> {
    const { path, replace } = options;
    return session.workspaceJob(async () => {
      const manifest = await this.manifest(version),
        transfer = new Transfer(session.vfs);
      const original = await session.vfs.stage(
          session.vfs.workspacePath,
          transfer,
        ),
        before = original.tree;
      const after: RunnerFileTree = Object.create(null);
      if (path === undefined) {
        if (Object.keys(before).length && replace !== true)
          throw Error("Workspace is not empty");
        for (const [p, item] of manifest) after[p] = item[0];
      } else {
        const item = manifest.get(validateVolumePath(path));
        if (!item) throw new VolumeFileNotFoundError(path);
        if (item[0] === null || before[path] === null)
          throw Error("Expected a file");
        if (Object.hasOwn(before, path) && replace !== true)
          throw Error("File exists");
        Object.assign(after, before);
        const parts = path.split("/");
        for (let i = 1; i < parts.length; i++) {
          const parent = parts.slice(0, i).join("/");
          if (before[parent] != null) throw Error("Expected a directory");
          after[parent] = null;
        }
        after[path] = item[0];
      }
      for (const [rel, key] of Object.entries(after)) {
        if (key !== null && key !== before[rel]) {
          const chunks = [];
          for await (const block of this.blocks(manifest.get(rel)!))
            chunks.push(block);
          transfer.received.set(rel, Buffer.concat(chunks));
        }
      }
      transfer.verify(before, after);
      await session.vfs.publish(
        { [session.vfs.workspacePath.slice(1)]: after },
        new Map([[session.vfs.workspacePath.slice(1), original]]),
        new AbortController().signal,
        transfer,
      );
    });
  }
}
