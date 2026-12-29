import { DirectoryVolume } from "./directory.mjs";
import { randomUUID } from "node:crypto";
import {
  Volume,
  VolumeCapabilities,
  MemoryVolume,
  VolumeFileNotFoundError,
  validateVolumePath,
  VOLUME_MAX_BYTES,
  sha256Digest,
  type VolumeEntry,
  type VolumeFileStat,
  type VolumeCommitOptions,
  type VolumeReadOptions,
} from "./volumes.mjs";

export function source(v: Volume, listing = true) {
  if (!(v instanceof Volume)) throw TypeError("Expected a Volume");
  if (!v.composable) throw Error("Volume requires a top-level mount");
  if (!v.capabilities.read || (listing && !v.capabilities.listDir))
    throw Error("Source volume is not readable or listable");
  return v;
}
function limit(n: number) {
  if (!Number.isSafeInteger(n) || n <= 0 || n > VOLUME_MAX_BYTES)
    throw Error("Invalid volume byte limit");
  return n;
}
function split(path: string) {
  const index = path.lastIndexOf("/");
  return [index < 0 ? "" : path.slice(0, index), path.slice(index + 1)];
}
export class FileIndex {
  private dirs = new Map<string, Map<string, VolumeEntry>>([["", new Map()]]);
  add(path: string, directory = false, size?: number, version?: string) {
    const [parent, name] = split(validateVolumePath(path));
    if (path.split("/").length > 256 || Buffer.byteLength(path) > 4096)
      throw Error("Indexed path exceeds limit");
    let current = directory ? path : parent;
    const keys = [];
    while (!this.dirs.has(current)) {
      keys.push(current);
      current = split(current)[0];
    }
    for (const key of keys.reverse()) {
      const [base, child] = split(key);
      const entries = this.dirs.get(base)!;
      if (entries.has(child)) throw Error("File conflicts with directory");
      entries.set(child, { name: child, type: "directory" });
      this.dirs.set(key, new Map());
    }
    if (!directory) {
      const entries = this.dirs.get(parent)!;
      if (entries.has(name) || this.dirs.has(path))
        throw Error("File conflicts with directory");
      entries.set(name, {
        name,
        type: "file",
        ...(size !== undefined ? { size } : {}),
        ...(version !== undefined ? { version } : {}),
      });
    }
  }
  isDirectory(path: string) {
    return this.dirs.has(path);
  }
  file(path: string) {
    const [base, name] = split(validateVolumePath(path));
    const item = this.dirs.get(base)?.get(name);
    if (item?.type !== "file") throw new VolumeFileNotFoundError(path);
    return item;
  }
  *children(path: string) {
    const dir = this.dirs.get(path);
    if (!dir) throw new VolumeFileNotFoundError(path);
    for (const entry of dir.values()) yield { ...entry };
  }
}
/** Adapter base. Override iterDir or listDir and declare storagePaths and sources. */
export abstract class StreamVolume extends Volume {
  storagePaths: string[] = [];
  sources: Volume[] = [];
  async listDir(path: string): Promise<VolumeEntry[]> {
    const items = [];
    for await (const item of this.iterDir(path)) items.push(item);
    return items;
  }
}
export function children(v: Volume, path: string) {
  return v.constructor === MemoryVolume
    ? (v as MemoryVolume).children(path)
    : v.iterDir(path);
}
type Route = readonly [Volume, string];
abstract class Projection extends StreamVolume {
  /** @internal */
  abstract route(path: string): Route;
  override async stat(path: string): Promise<VolumeFileStat> {
    const [v, key] = this.route(path);
    return v.stat(key);
  }
  async read(
    path: string,
    { maxBytes }: VolumeReadOptions = { maxBytes: VOLUME_MAX_BYTES },
  ): Promise<Uint8Array> {
    const [v, key] = this.route(path);
    const data = await v.read(key, { maxBytes });
    if (data.byteLength > maxBytes) throw Error("File exceeds limit");
    return data;
  }
  override async readRange(path: string, offset: number, length: number) {
    const [v, key] = this.route(path);
    return v.readRange(key, offset, length);
  }
}
export function* storagePaths(volume: Volume): Iterable<string> {
  const seen = new Set<Volume>(),
    pending = [volume];
  while (pending.length) {
    const current = pending.pop()!;
    if (seen.has(current)) continue;
    seen.add(current);
    if (current instanceof DirectoryVolume) yield current.root;
    else if (current instanceof StreamVolume) {
      yield* current.storagePaths;
      for (const child of current.sources) pending.push(child);
    }
  }
}
export function reader(volume: Volume, path: string): Route {
  while (volume instanceof Projection) {
    const [v, key] = volume.route(path);
    if (v === volume) break;
    volume = v;
    path = key;
  }
  return [volume, path];
}
/** Expose only explicitly mapped files, under host-selected names. */
export class ManifestVolume extends Projection {
  private index = new FileIndex();
  private files = new Map<string, Route>();
  constructor(files: Readonly<Record<string, readonly [Volume, string]>>) {
    super();
    for (const [path, [v, key]] of Object.entries(files)) {
      this.index.add(path);
      this.files.set(path, [source(v, false), validateVolumePath(key)]);
      this.sources.push(v);
    }
  }
  /** @internal */
  route(path: string) {
    const item = this.files.get(validateVolumePath(path));
    if (!item) throw new VolumeFileNotFoundError(path);
    return item;
  }
  override async stat(path: string): Promise<VolumeFileStat> {
    return this.index.isDirectory(path) ? { isDir: true } : super.stat(path);
  }
  override async *iterDir(path: string): AsyncIterable<VolumeEntry> {
    yield* this.index.children(path);
  }
}
/** Expose a single relative directory of a source as a read-only root. */
export class SubVolume extends Projection {
  private prefix: string;
  constructor(volume: Volume, prefix: string) {
    super();
    this.sources = [source(volume)];
    this.prefix = validateVolumePath(prefix);
  }
  /** @internal */
  route(path: string): Route {
    return [this.sources[0], this.prefix + "/" + validateVolumePath(path)];
  }
  override searchCandidates(
    path: string,
    glob: string,
    pattern: string | undefined,
    limit: number,
  ): AsyncIterable<string> | undefined {
    const source = this.sources[0],
      key = path ? this.route(path)[1] : this.prefix;
    return source.searchCandidates(key, glob, pattern, limit);
  }
  override async *iterDir(path: string): AsyncIterable<VolumeEntry> {
    yield* children(this.sources[0], path ? this.route(path)[1] : this.prefix);
  }
}
/** Present multiple sources as disjoint read-only child directories. */
export class CompositeVolume extends Projection {
  private roots = new Map<string, Volume>();
  constructor(children: Readonly<Record<string, Volume>>) {
    super();
    for (const [name, v] of Object.entries(children)) {
      if (validateVolumePath(name).includes("/"))
        throw Error("Expected a single directory name");
      this.roots.set(name, source(v));
    }
    this.sources = [...this.roots.values()];
  }
  override async stat(path: string): Promise<VolumeFileStat> {
    const [v, key] = this.split(path);
    return key ? v.stat(key) : { isDir: true };
  }
  private split(path: string): Route {
    const [name, ...keys] = validateVolumePath(path).split("/");
    const v = this.roots.get(name);
    if (!v) throw new VolumeFileNotFoundError(path);
    return [v, keys.join("/")];
  }
  /** @internal */
  route(path: string): Route {
    const item = this.split(path);
    if (!item[1]) throw Error("Expected a file");
    return item;
  }
  override searchCandidates(
    path: string,
    glob: string,
    pattern: string | undefined,
    limit: number,
  ): AsyncIterable<string> | undefined {
    if (!path) return undefined;
    const [source, key] = this.split(path);
    return source.searchCandidates(key, glob, pattern, limit);
  }
  override async *iterDir(path: string): AsyncIterable<VolumeEntry> {
    if (!path)
      for (const name of this.roots.keys()) yield { name, type: "directory" };
    else yield* children(...this.split(path));
  }
}
class Queue {
  private pending = Promise.resolve();
  run<T>(fn: () => Promise<T>) {
    const result = this.pending.then(fn);
    this.pending = result.then(
      () => {},
      () => {},
    );
    return result;
  }
}
/** Render a fixed list of host callbacks on demand, once per successful file. */
export class GeneratedVolume extends StreamVolume {
  private index = new FileIndex();
  private files;
  private values = new Map<string, Buffer>();
  private remaining: number;
  private queue = new Queue();
  constructor(
    files: Readonly<
      Record<string, () => string | Uint8Array | Promise<string | Uint8Array>>
    >,
    maxBytes: number = 8 << 20,
  ) {
    super();
    this.remaining = limit(maxBytes);
    this.files = new Map(Object.entries(files));
    for (const [name, fn] of this.files) {
      this.index.add(name);
      if (typeof fn !== "function")
        throw TypeError("Expected a file generator");
    }
  }
  override async stat(path: string): Promise<VolumeFileStat> {
    return this.index.isDirectory(path) ? { isDir: true } : super.stat(path);
  }
  override async *iterDir(path: string): AsyncIterable<VolumeEntry> {
    yield* this.index.children(path);
  }
  private value(path: string, maxBytes: number) {
    return this.queue.run(async () => {
      const fn = this.files.get(validateVolumePath(path));
      if (!fn) throw new VolumeFileNotFoundError(path);
      let data = this.values.get(path);
      if (!data) {
        const result = await fn();
        if (typeof result !== "string" && !(result instanceof Uint8Array))
          throw TypeError("Expected text or bytes");
        const size = Buffer.byteLength(result);
        if (size > Math.min(this.remaining, maxBytes))
          throw Error("Generated file exceeds limit");
        data =
          typeof result === "string"
            ? Buffer.from(result, "utf8")
            : Buffer.from(result);
        this.values.set(path, data);
        this.remaining -= size;
      }
      if (data.length > maxBytes) throw Error("File exceeds limit");
      return data;
    });
  }
  async read(
    path: string,
    { maxBytes }: VolumeReadOptions = { maxBytes: VOLUME_MAX_BYTES },
  ) {
    return new Uint8Array(await this.value(path, maxBytes));
  }
  override async readRange(path: string, offset: number, length: number) {
    return new Uint8Array(
      (await this.value(path, VOLUME_MAX_BYTES)).subarray(
        offset,
        offset + length,
      ),
    );
  }
}
/** Keep bounded, private file edits and deletions over a stable lower tree. */
export class OverlayVolume extends Projection {
  override capabilities = new VolumeCapabilities({
    write: true,
    create: true,
    delete: true,
  });
  private remaining: number;
  private changes = new Map<
    string,
    { data: Uint8Array; version: string } | null
  >();
  private queue = new Queue();
  constructor(lower: Volume, maxBytes: number = 8 << 20) {
    super();
    this.sources = [source(lower)];
    this.remaining = limit(maxBytes);
  }
  /** @internal */
  route(path: string): Route {
    const item = this.changes.get(validateVolumePath(path));
    if (item === null) throw new VolumeFileNotFoundError(path);
    return [item ? this : this.sources[0], path];
  }
  override async stat(path: string): Promise<VolumeFileStat> {
    if (this.route(path)[0] !== this) {
      const info = await super.stat(path);
      if (info.isDir || info.version || (info.size ?? 0) > VOLUME_MAX_BYTES)
        return info;
      const data = await this.read(path, { maxBytes: VOLUME_MAX_BYTES });
      return { size: data.length, version: await sha256Digest(data) };
    }
    const item = this.changes.get(path)!;
    return { size: item.data.length, version: item.version };
  }
  override async *iterDir(path: string): AsyncIterable<VolumeEntry> {
    const prefix = path ? validateVolumePath(path) + "/" : "";
    for await (const entry of children(this.sources[0], path))
      if (!this.changes.has(prefix + entry.name)) yield entry;
    for (const [key, item] of this.changes) {
      const [base, name] = split(key);
      if (item && base === path)
        yield {
          name,
          type: "file",
          size: item.data.length,
          version: item.version,
        };
    }
  }
  override async read(
    path: string,
    opts: VolumeReadOptions = { maxBytes: VOLUME_MAX_BYTES },
  ) {
    if (this.route(path)[0] !== this) return super.read(path, opts);
    const data = this.changes.get(path)!.data;
    if (data.byteLength > opts.maxBytes) throw Error("File exceeds limit");
    return data.slice();
  }
  override async readRange(path: string, offset: number, length: number) {
    if (this.route(path)[0] !== this)
      return super.readRange(path, offset, length);
    return this.changes.get(path)!.data.slice(offset, offset + length);
  }
  private change(path: string, content: Uint8Array | null) {
    let cost =
      (content?.length ?? 0) - (this.changes.get(path)?.data.length ?? 0);
    if (!this.changes.has(path)) cost += 192 + Buffer.byteLength(path);
    if (cost > this.remaining) throw Error("Overlay exceeds limit");
    this.remaining -= cost;
    const version = randomUUID();
    this.changes.set(
      path,
      content ? { data: new Uint8Array(content), version } : null,
    );
    return version;
  }
  override async commit(
    path: string,
    content: Uint8Array,
    opts: VolumeCommitOptions,
  ) {
    return this.queue.run(async () => {
      const { version } = opts;
      if (version === null) {
        const [parent, name] = split(validateVolumePath(path));
        for await (const entry of this.iterDir(parent))
          if (entry.name === name) throw Error("File exists");
      } else {
        const current = await this.stat(path);
        if (current.isDir || !version || current.version !== version)
          throw Error("Version conflict");
      }
      return this.change(path, content);
    });
  }
  override async unlink(path: string) {
    await this.queue.run(async () => {
      if ((await this.stat(path)).isDir) throw Error("Expected a file");
      this.change(path, null);
    });
  }
}
