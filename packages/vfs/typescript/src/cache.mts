import { Budget } from "./budget.mjs";
import { StreamVolume, source, reader, children } from "./views.mjs";
import { checkOptions } from "./options.mjs";
import {
  Volume,
  validateVolumePath,
  type VolumeFileStat,
  type VolumeEntry,
  type VolumeReadOptions,
  VOLUME_MAX_BYTES,
} from "./volumes.mjs";

export type CachedVolumeOptions = { maxBytes?: number; ttlMs?: number };

/** Read-only view for one trust domain. Invalidate after external changes or revocation. */
export class CachedVolume extends StreamVolume {
  override get syncOnly(): boolean {
    return true;
  }

  private readonly base: Volume;
  private readonly budget: Budget;
  private epoch = 0;

  constructor(volume: Volume, options: CachedVolumeOptions = {}) {
    super();
    checkOptions(options, ["maxBytes", "ttlMs"]);
    this.base = source(volume);
    const { maxBytes = 16 << 20, ttlMs = 2000 } = options;
    if (!Number.isSafeInteger(maxBytes) || maxBytes < 1 || maxBytes > 128 << 20)
      throw RangeError("Invalid cache size");
    if (!Number.isSafeInteger(ttlMs) || ttlMs < 1 || ttlMs > 86400000)
      throw RangeError("Invalid cache TTL");
    this.sources = [this.base];
    this.budget = new Budget(undefined, { maxBytes, ttlMs });
  }
  get cachedBytes() {
    return this.budget.bytes;
  }
  invalidate() {
    this.epoch++;
    this.budget.clear();
  }
  override async *iterDir(path: string): AsyncIterable<VolumeEntry> {
    const key = "dir:" + (path ? validateVolumePath(path) : "");
    const hit = this.budget.get<VolumeEntry[]>(key);
    if (hit) {
      for (const item of hit) yield { ...item };
      return;
    }
    const epoch = this.epoch;
    let cost = 128 + Buffer.byteLength(path);
    const entries: VolumeEntry[] = [];
    for await (const item of children(this.base, path)) {
      cost +=
        128 +
        Buffer.byteLength(item.name) +
        Buffer.byteLength(item.version ?? "");
      if (cost <= this.budget.capacity) entries.push({ ...item });
      else entries.length = 0;
      yield item;
    }
    // An interrupted iteration never becomes a complete cached directory.
    if (epoch === this.epoch) this.budget.put(key, entries, cost);
  }
  override async stat(path: string): Promise<VolumeFileStat> {
    const key = "stat:" + validateVolumePath(path);
    const hit = this.budget.get<VolumeFileStat>(key);
    if (hit) return { ...hit };
    const epoch = this.epoch,
      info = await this.base.stat(path);
    if (epoch === this.epoch)
      this.budget.put(
        key,
        { ...info },
        192 + Buffer.byteLength(path) + Buffer.byteLength(info.version ?? ""),
      );
    return info;
  }
  override async read(
    path: string,
    { maxBytes = VOLUME_MAX_BYTES }: VolumeReadOptions = {
      maxBytes: VOLUME_MAX_BYTES,
    },
  ) {
    const key = "read:" + validateVolumePath(path),
      epoch = this.epoch;
    const hit = this.budget.get<Uint8Array>(key);
    const data = hit ?? (await this.base.read(path, { maxBytes }));
    if (!(data instanceof Uint8Array) || data.length > maxBytes)
      throw Error("File exceeds limit");
    const cost = 128 + Buffer.byteLength(path) + data.length;
    if (!hit && epoch === this.epoch && cost <= this.budget.capacity)
      this.budget.put(key, new Uint8Array(data), cost);
    return hit ? new Uint8Array(hit) : data;
  }
  override async readRange(path: string, offset: number, length: number) {
    const key = JSON.stringify([
      "range",
      validateVolumePath(path),
      offset,
      length,
    ]);
    const hit = this.budget.get<Uint8Array>(key);
    if (hit) return new Uint8Array(hit);
    const epoch = this.epoch;
    const [v, p] = reader(this.base, path);
    if (v.rangeMode === "whole")
      return (await this.read(path, { maxBytes: this.budget.fallback })).slice(
        offset,
        offset + length,
      );
    const data = await v.readRange(p, offset, length);
    if (!(data instanceof Uint8Array) || data.length > length)
      throw Error("Invalid range response");
    const cost = 160 + Buffer.byteLength(path) + data.length;
    if (epoch === this.epoch && cost <= this.budget.capacity)
      this.budget.put(key, new Uint8Array(data), cost);
    return data;
  }
}
