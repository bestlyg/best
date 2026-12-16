import type { VirtualFileSystem } from "./vfs.mjs";
import {
  VolumeFileNotFoundError,
  Volume,
  type VolumeEntry,
  HttpVolume,
} from "./volumes.mjs";
import type { Budget } from "./budget.mjs";
type Directory = { entries: VolumeEntry[]; index: Map<string, VolumeEntry> };

/** Per-execution authorized metadata, paging and whole-file fallback. */
export class DirectoryCache {
  private generation = 0;
  constructor(
    private vfs: VirtualFileSystem,
    readonly budget: Budget,
  ) {}
  clear() {
    this.generation++;
  }
  private key(kind: string, path: string) {
    return (
      kind + ":" + this.generation + ":" + this.vfs.generation + ":" + path
    );
  }
  async get(path: string): Promise<Directory> {
    const [volume] = this.vfs.resolve(path, "listDir");
    const key = this.key("directory", path);
    const existing = this.budget.get<Directory>(key);
    if (existing) return existing;
    const entries: VolumeEntry[] = [],
      index = new Map<string, VolumeEntry>();
    let cost = 256 + Buffer.byteLength(path);
    const charge = (child: VolumeEntry) => {
      if (--this.budget.entries < 0)
        this.budget.fail("Volume entry limit exceeded");
      cost +=
        192 +
        Buffer.byteLength(child.name) +
        Buffer.byteLength(child.version ?? "");
      if (cost > this.budget.directoryBytes)
        this.budget.fail("Volume directory exceeds in-flight byte limit");
    };
    for await (const child of this.vfs.entries(path, charge)) {
      entries.push(child);
      index.set(child.name, child);
    }
    const result = { entries, index };
    this.budget.put(
      key,
      result,
      cost,
      volume.capabilities.writable ? 250 : undefined,
    );
    return result;
  }
  async size(path: string, v: Volume, p: string, listing = false) {
    const key = this.key("size", path);
    const cached = this.budget.get<number>(key);
    if (cached !== undefined) return cached;
    let size: number | undefined;
    if (listing || v.stat === Volume.prototype.stat) {
      size = await v.metadataSize(p);
      if (size === undefined && !listing)
        return (await this.whole(path, v, p)).length;
    } else size = (await v.stat(p)).size;
    if (size === undefined && listing) return;
    if (size === undefined || !Number.isSafeInteger(size) || size < 0)
      throw Error("Missing or invalid file size");
    if (v.constructor !== HttpVolume)
      this.budget.put(
        key,
        size,
        128 + Buffer.byteLength(path),
        v.capabilities.writable ? 250 : undefined,
      );
    return size;
  }
  async page(
    path: string,
    offset: number,
    details: boolean,
    http?: HttpVolume,
  ) {
    const { entries } = await this.get(path);
    if (!Number.isSafeInteger(offset) || offset < 0 || offset > entries.length)
      throw Error("Invalid directory offset");
    const page: VolumeEntry[] = [];
    let remaining = Math.min(1 << 20, this.budget.inflight);
    for (const child of entries.slice(offset, offset + this.budget.page)) {
      const { name, type } = child;
      let size = child.size;
      if (details && type === "file" && size === undefined) {
        const [volume, p] = this.vfs.resolve(path + "/" + name, "read");
        size = await this.size(
          path + "/" + name,
          http ?? volume,
          p,
          true,
        ).catch(() => undefined);
      }
      const item = size === undefined ? { name, type } : { name, type, size };
      remaining -= Buffer.byteLength(JSON.stringify(item)) + 1;
      if (remaining < 0) {
        if (!page.length)
          this.budget.fail("Volume entry exceeds page byte limit");
        break;
      }
      page.push(item);
    }
    const end = offset + page.length;
    if (end < entries.length && !this.budget.get(this.key("directory", path)))
      this.budget.fail("Insufficient cache or TTL for directory pagination");
    return { entries: page, next: end < entries.length ? end : null };
  }
  async whole(path: string, v: Volume, p: string) {
    const key = this.key("whole", path);
    const cached = this.budget.get<Uint8Array>(key);
    if (cached) return cached;
    const maxBytes = this.budget.fallback;
    const i = path.lastIndexOf("/");
    const dir = this.budget.get<Directory>(
      this.key("directory", path.slice(0, i)),
    );
    if ((dir?.index.get(path.slice(i + 1))?.size ?? 0) > maxBytes)
      this.budget.fail("Volume whole-file fallback exceeds byte limit");
    const data = await v.read(p, { maxBytes }).catch((e) => {
      if (e instanceof VolumeFileNotFoundError) throw e;
      return this.budget.fail(
        "Volume whole-file fallback failed or exceeded byte limit",
      );
    });
    if (data.byteLength > maxBytes)
      this.budget.fail("Volume whole-file fallback exceeds byte limit");
    if (!v.capabilities.writable)
      this.budget.put(
        key,
        data,
        data.byteLength + Buffer.byteLength(path) + 128,
      );
    return data;
  }
}
