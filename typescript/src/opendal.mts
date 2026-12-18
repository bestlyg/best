import { createRequire } from "node:module";
import type { Operator } from "opendal";
import {
  validateVolumePath,
  sha256Digest,
  VOLUME_MAX_BYTES,
  VolumeFileNotFoundError,
  Volume,
  type VolumeEntry,
  type VolumeFileStat,
  type VolumeCommitOptions,
  type VolumeOptions,
  type VolumeReadOptions,
} from "./volumes.mjs";

function key(path: string) {
  validateVolumePath(path);
  if (path.trim() !== path) throw Error("Ambiguous OpenDAL path");
  return path;
}

// Do not propagate provider diagnostics (endpoints, headers, credentials) into a guest.
async function request<T>(path: string, fn: () => Promise<T>): Promise<T> {
  try {
    return await fn();
  } catch (error) {
    const message = error instanceof Error ? error.message : "";
    if (/^NotFound\b/.test(message)) throw new VolumeFileNotFoundError(path);
    if (/^(ConditionNotMatch|AlreadyExists)\b/.test(message))
      throw Error("Version conflict");
    throw Error("OpenDAL operation failed");
  }
}

/** Optional host-side Apache OpenDAL adapter. The default is read-only. */
export class OpenDALVolume extends Volume {
  private readonly operator: Operator;
  constructor(
    scheme: string,
    options: Record<string, string> = {},
    opts: VolumeOptions = {},
  ) {
    super();
    if (
      scheme.toLowerCase() === "fs" &&
      (!options.root || options.root === "/")
    )
      throw Error("Use a dedicated OpenDAL root");
    let binding: typeof import("opendal");
    try {
      binding = createRequire(import.meta.url)("opendal");
    } catch {
      throw Error("Install opendal with pnpm add opendal@^0.50.0");
    }
    try {
      this.operator = new binding.Operator(scheme, options);
    } catch {
      throw Error("Invalid OpenDAL configuration");
    }
    const caps = this.operator.capability();
    this.capabilities = opts.capabilities ?? this.capabilities;
    const c = this.capabilities;
    if (
      !caps.stat ||
      (c.read && !caps.read) ||
      (c.listDir && !caps.list) ||
      (c.write && !(caps.writeWithIfMatch && caps.readWithIfMatch)) ||
      (c.create && !caps.writeWithIfNotExists) ||
      (c.mkdir && !caps.createDir) ||
      c.delete ||
      c.rename ||
      c.rmdir
    )
      throw Error("Unsupported OpenDAL capabilities");
  }
  override async listDir(path: string): Promise<VolumeEntry[]> {
    const entries: VolumeEntry[] = [];
    for await (const entry of this.iterDir(path)) entries.push(entry);
    return entries.sort((a, b) =>
      a.name < b.name ? -1 : a.name > b.name ? 1 : 0,
    );
  }
  override async *iterDir(path: string): AsyncIterable<VolumeEntry> {
    const prefix = path ? key(path) + "/" : "";
    const cursor = await request(path, () => this.operator.lister(prefix));
    for (;;) {
      const entry = await request(path, () => cursor.next());
      if (!entry) break;
      const full = entry.path();
      if (full === prefix || (!prefix && full === "/")) continue;
      const name = full.slice(prefix.length);
      if (
        !full.startsWith(prefix) ||
        key(name.replace(/\/$/, "")).includes("/")
      )
        throw Error("Invalid directory entry");
      if (name.endsWith("/"))
        yield { name: name.slice(0, -1), type: "directory" };
      else {
        const meta = entry.metadata();
        const size = meta.contentLength;
        if (size != null && size > BigInt(Number.MAX_SAFE_INTEGER))
          throw Error("Invalid OpenDAL size");
        yield {
          name,
          type: "file",
          ...(size != null && { size: Number(size) }),
          ...(meta.etag && { version: meta.etag }),
        };
      }
    }
  }
  override async stat(path: string): Promise<VolumeFileStat> {
    key(path);
    const meta = await request(path, () => this.operator.stat(path));
    if (meta.isDirectory()) return { isDir: true };
    if (
      meta.contentLength == null ||
      meta.contentLength > BigInt(Number.MAX_SAFE_INTEGER)
    )
      throw Error("Missing or invalid OpenDAL size");
    return {
      size: Number(meta.contentLength),
      version: meta.etag ?? undefined,
    };
  }
  private async bytes(
    path: string,
    offset: number,
    length: number,
    whole: boolean,
  ) {
    if (
      !Number.isSafeInteger(offset) ||
      !Number.isSafeInteger(length) ||
      offset < 0 ||
      length < 0 ||
      length > VOLUME_MAX_BYTES
    )
      throw Error("Invalid read range");
    const { size, version } = await this.stat(path);
    if (size == null) throw Error("Expected a file");
    if (whole && size > length) throw Error("File exceeds limit");
    const count = Math.min(length, size - offset);
    if (count <= 0) return new Uint8Array();
    const result = await request(path, () =>
      this.operator.read(path, {
        offset: BigInt(offset),
        size: BigInt(count),
        ...(version && this.operator.capability().readWithIfMatch
          ? { ifMatch: version }
          : {}),
      }),
    );
    if (result.length !== count) throw Error("Invalid OpenDAL read length");
    return new Uint8Array(result);
  }
  override async read(path: string, { maxBytes }: VolumeReadOptions) {
    return this.bytes(path, 0, maxBytes, true);
  }
  override async readRange(path: string, offset: number, length: number) {
    return this.bytes(path, offset, length, false);
  }
  override async commit(
    path: string,
    content: Uint8Array,
    { version }: VolumeCommitOptions,
  ) {
    key(path);
    if (
      content.byteLength > VOLUME_MAX_BYTES ||
      !(version === null
        ? this.capabilities.create
        : this.capabilities.write && version)
    )
      throw Error("Write denied");
    const result = await request(path, () =>
      this.operator.write(
        path,
        Buffer.from(content),
        version === null ? { ifNotExists: true } : { ifMatch: version },
      ),
    );
    if (this.capabilities.write && !result.etag)
      throw Error("Missing OpenDAL ETag after commit");
    return result.etag ?? (await sha256Digest(content));
  }
  override async mkdir(path: string) {
    key(path);
    if (!this.capabilities.mkdir) throw Error("Write denied");
    await request(path, () => this.operator.createDir(path + "/"));
  }
}
