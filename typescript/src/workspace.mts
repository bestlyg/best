import { createHash } from "node:crypto";
import { VOLUME_MAX_BYTES, Volume, validateVolumePath } from "./volumes.mjs";
import type { Snapshot, VirtualFileSystem } from "./vfs.mjs";
import type { BackendFileTree } from "./contracts.mjs";

// SDK paths include a leading slash. worker trees use the mount name.
const BLOCK = 1 << 20;
const digest = (data: Uint8Array) =>
  createHash("sha256").update(data).digest("hex");

export function encodedSize(value: string) {
  // Check the alphabet and round-trip only the tail to verify canonical padding.
  if (
    typeof value !== "string" ||
    value.length % 4 ||
    !/^[A-Za-z0-9+/]*={0,2}$/.test(value)
  )
    throw Error("Invalid Base64 file");
  const tail = value.slice(-4),
    data = Buffer.from(tail, "base64");
  if (data.toString("base64") !== tail) throw Error("Invalid Base64 file");
  return ((value.length - tail.length) / 4) * 3 + data.length;
}

export function decodeBlock(value: string, limit: number) {
  if (encodedSize(value) > limit) throw Error("Block exceeds limit");
  return Buffer.from(value, "base64");
}

export class Transfer {
  entries = 0;
  private source = new Map<string, number>();
  private blocks = new Map<string, { size: number; parts: Buffer[] }>();
  readonly received = new Map<string, Buffer>();
  private last?: { path: string; data: Uint8Array };
  sentBytes = 0;
  receivedBytes = 0;
  private size = 0;
  constructor(
    private vfs: VirtualFileSystem,
    private maxFile = VOLUME_MAX_BYTES,
    private maxTotal = 256 << 20,
    readonly fileLimit = 4096,
  ) {}
  async describe(rel: string) {
    const path = "/" + rel,
      [v, p] = this.vfs.resolve(path, "read"),
      { size, version } = await v.stat(p);
    if (
      size === undefined ||
      !Number.isSafeInteger(size) ||
      size < 0 ||
      size > Math.min(this.maxFile, this.maxTotal - this.size)
    )
      throw Error("Workspace exceeds limit");
    this.size += size;
    let hash = v.stat === Volume.prototype.stat ? version : undefined;
    if (!hash) {
      const data = await this.vfs.download(path, size);
      if (data.length !== size) throw Error("File size changed");
      hash = digest(data);
    }
    this.source.set(rel, size);
    return { key: size + "-" + hash, version };
  }
  async dispatch(f: Record<string, any>) {
    const path = validateVolumePath(f.path),
      { offset, length } = f;
    if (!Number.isSafeInteger(offset) || offset < 0)
      throw Error("Invalid offset");
    if (f.method === "get") {
      const size = this.source.get(path);
      if (
        size === undefined ||
        !Number.isSafeInteger(length) ||
        length <= 0 ||
        length > Math.min(BLOCK, size - offset, this.maxTotal - this.sentBytes)
      )
        throw Error("Invalid range");
      const [v, p] = this.vfs.resolve("/" + path, "read");
      let data: Uint8Array;
      if (v.readRange === Volume.prototype.readRange) {
        if (this.last?.path !== path)
          this.last = { path, data: await v.read(p, { maxBytes: size }) };
        data = this.last.data.subarray(offset, offset + length);
      } else data = await v.readRange(p, offset, length);
      if (data.length !== length) throw Error("Incomplete block");
      this.sentBytes += length;
      if (offset + length === size) this.last = undefined;
      return Buffer.from(data).toString("base64");
    }
    if (f.method !== "put") throw Error("Unknown workspace operation");
    const block = decodeBlock(
        f.data,
        Math.min(
          BLOCK,
          this.maxFile - offset,
          this.maxTotal - this.receivedBytes,
        ),
      ),
      file = this.blocks.get(path) ?? { size: 0, parts: [] as Buffer[] };
    if (offset !== file.size || !block.length)
      throw Error("Invalid workspace block");
    file.parts.push(block);
    file.size += block.length;
    this.receivedBytes += block.length;
    this.blocks.set(path, file);
    if (this.blocks.size > this.fileLimit) throw Error("Too many files");
    return true;
  }
  // Validate the complete batch before publishing any of its mounts.
  verify(
    originals: Map<string, Snapshot>,
    updates: Record<string, BackendFileTree>,
  ) {
    let total = 0,
      count = 0;
    for (const [name, { tree: before }] of originals) {
      const after = updates[name];
      if (!after || (count += Object.keys(after).length) > this.fileLimit)
        throw Error("Invalid workspace manifest");
      for (const [rel, key] of Object.entries(after)) {
        const path = name + "/" + validateVolumePath(rel);
        if (key === null) continue;
        if (before[rel] === key) {
          total += this.source.get(path)!;
          continue;
        }
        const data =
          this.received.get(path) ??
          Buffer.concat(this.blocks.get(path)?.parts ?? []);
        if (key !== data.length + "-" + digest(data))
          throw Error("Workspace digest mismatch");
        this.blocks.delete(path);
        this.received.set(path, data);
        total += data.length;
      }
    }
    if (this.blocks.size || total > this.maxTotal)
      throw Error("Invalid workspace transfer");
  }
}
