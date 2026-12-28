import type { Budget } from "./budget.mjs";
/** Default byte limit for file transfers and staged volume snapshots. */
export const VOLUME_MAX_BYTES = 64 * 1024 * 1024;
/** Validate a nonempty, relative POSIX path within a volume. */
export function validateVolumePath(path: string) {
  if (
    !path ||
    path.split("/").some((s) => !s || s === "." || s === "..") ||
    /[\\\x00-\x1f]/.test(path)
  )
    throw Error("Expected a relative POSIX path");
  return path;
}
/** Return a lowercase SHA-256 hex digest of the supplied bytes. */
export async function sha256Digest(data: Uint8Array) {
  const bytes = await crypto.subtle.digest(
    "SHA-256",
    data.buffer instanceof ArrayBuffer ? data : new Uint8Array(data),
  );
  return Array.from(new Uint8Array(bytes), (b) =>
    b.toString(16).padStart(2, "0"),
  ).join("");
}
/** Maximum number of bytes the provider may return in a read. */
export type VolumeReadOptions = { maxBytes: number };
/** Require a matching version, or null to create a new file. */
export type VolumeCommitOptions = { version: string | null };
/** Optional byte size and version token used for range reads and conditional updates. */
export type VolumeFileStat = {
  isDir?: boolean;
  size?: number;
  version?: string;
};
/** One immediate child. An omitted size means unknown, never zero. */
export interface VolumeEntry {
  readonly name: string;
  readonly type: "file" | "directory";
  readonly size?: number;
  readonly version?: string;
}
/** One operation that a volume can permit or deny. */
export type VolumeCapability =
  | "read"
  | "listDir"
  | "create"
  | "write"
  | "delete"
  | "rename"
  | "mkdir"
  | "rmdir";
/** Operations the volume permits before path restrictions. The default permits only reading and listing. */
export class VolumeCapabilities {
  readonly read: boolean = true;
  readonly listDir: boolean = true;
  readonly write: boolean = false;
  readonly create: boolean = false;
  readonly delete: boolean = false;
  readonly mkdir: boolean = false;
  readonly rmdir: boolean = false;
  readonly rename: boolean = false;
  constructor(options: Partial<Record<VolumeCapability, boolean>> = {}) {
    for (const [k, v] of Object.entries(options)) {
      if (!Object.hasOwn(this, k) || typeof v !== "boolean")
        throw Error("Invalid capability");
      Object.assign(this, { [k]: v });
    }
    Object.freeze(this);
  }
  static readOnly() {
    return new VolumeCapabilities();
  }
  static readWrite() {
    return new VolumeCapabilities({
      write: true,
      create: true,
      delete: true,
      mkdir: true,
      rmdir: true,
      rename: true,
    });
  }
  get writable(): boolean {
    return (
      this.write ||
      this.create ||
      this.delete ||
      this.mkdir ||
      this.rmdir ||
      this.rename
    );
  }
}
/** A requested file or directory does not exist in this volume. */
export class VolumeFileNotFoundError extends Error {}
/** Host-side file provider. Paths are relative. List the root with an empty string. */
export abstract class Volume {
  get syncOnly(): boolean {
    return false;
  }

  capabilities = new VolumeCapabilities();
  get composable(): boolean {
    return true;
  }
  /** Read strategy for file providers. Adaptive readers can require a whole-file reservation. */
  get rangeMode(): "whole" | "range" | "adaptive" {
    return this.readRange === Volume.prototype.readRange ? "whole" : "range";
  }
  /** Return a reader shared by this source's live callbacks in one execution. */
  executionView(): Volume {
    return this;
  }
  /** Complete listings keyed by "" for the requested path and immediate subdirectory names. Decline oversized batches. */
  async listTree(
    path: string,
    maxEntries: number,
    maxBytes: number,
  ): Promise<ReadonlyMap<string, readonly VolumeEntry[]> | undefined> {
    return undefined;
  }
  /** Return byte sizes in input order, or undefined to let the SDK query individual files. */
  async metadataSizes(
    paths: readonly string[],
  ): Promise<readonly (number | undefined)[] | undefined> {
    return undefined;
  }
  view(budget: Budget, root: string): Volume {
    return this;
  }
  get pinsMetadata() {
    return false;
  }
  /** Return candidate files relative to the search directory. The caller rechecks permissions and matches. */
  searchCandidates(
    path: string,
    glob: string,
    pattern: string | undefined,
    limit: number,
  ): AsyncIterable<string> | undefined {
    return undefined;
  }
  abstract listDir(path: string): Promise<VolumeEntry[]>;
  /** Stream children to the VFS. Paged providers can override this method. */
  async *iterDir(path: string): AsyncIterable<VolumeEntry> {
    yield* await this.listDir(path);
  }
  abstract read(path: string, options: VolumeReadOptions): Promise<Uint8Array>;
  async metadataSize(path: string): Promise<number | undefined> {
    // The default stat reads the entire file, which would defeat lazy listing.
    if (this.stat !== Volume.prototype.stat)
      return (await this.stat(path)).size;
  }
  async stat(path: string): Promise<VolumeFileStat> {
    const data = await this.read(path, { maxBytes: VOLUME_MAX_BYTES });
    return { size: data.length, version: await sha256Digest(data) };
  }
  async readRange(path: string, offset: number, length: number) {
    return (await this.read(path, { maxBytes: VOLUME_MAX_BYTES })).slice(
      offset,
      offset + length,
    );
  }
  /** Compare the supplied version before replacing data. A missing version requests creation only. */
  async commit(
    path: string,
    content: Uint8Array,
    opts: VolumeCommitOptions,
  ): Promise<string> {
    throw Error("Write denied");
  }
  /** Optional atomic compare-and-delete supplied by the provider. */
  unlinkIfVersion?(path: string, version: string): Promise<void>;
  async unlink(path: string): Promise<void> {
    throw Error("Remove denied");
  }
  async rename(source: string, target: string): Promise<void> {
    throw Error("Rename denied");
  }
  async mkdir(path: string): Promise<void> {
    throw Error("Create denied");
  }
  async rmdir(path: string): Promise<void> {
    throw Error("Remove denied");
  }
}
/** A top-level absolute path per volume. The SDK copies the mapping and shares the volume instances. */
export type VolumeMounts = Readonly<Record<`/${string}`, Volume>>;
/** Shared capability options for memory, directory, database and OpenDAL volumes. */
export type VolumeOptions = { capabilities?: VolumeCapabilities };
/** An in-memory file tree with content-based versions. Share an instance only within one trust domain. */
export class MemoryVolume extends Volume {
  override get syncOnly(): boolean {
    return this.capabilities.writable;
  }

  // Contents are stored once under their parent. A null entry is a directory.
  private versions = new WeakMap<Uint8Array, Promise<string>>();
  private dirs = new Map<string, Map<string, Uint8Array | null>>([
    ["", new Map()],
  ]);
  constructor(
    files: Record<string, string | Uint8Array> = {},
    opts: VolumeOptions = {},
  ) {
    super();
    this.capabilities = opts.capabilities ?? this.capabilities;
    for (const [path, data] of Object.entries(files)) {
      validateVolumePath(path);
      const i = path.lastIndexOf("/");
      const parent = path.slice(0, Math.max(0, i));
      for (
        let p = parent;
        p && !this.dirs.has(p);
        p = p.slice(0, Math.max(0, p.lastIndexOf("/")))
      )
        this.dirs.set(p, new Map());
      this.dirs
        .get(parent)!
        .set(
          path.slice(i + 1),
          typeof data === "string"
            ? new TextEncoder().encode(data)
            : new Uint8Array(data),
        );
    }
    for (const path of this.dirs.keys()) {
      if (!path) continue;
      const [dir, name] = this.parent(path);
      if (dir.has(name)) throw Error("File conflicts with directory");
      dir.set(name, null);
    }
  }
  private parent(path: string) {
    const i = validateVolumePath(path).lastIndexOf("/");
    const dir = this.dirs.get(path.slice(0, Math.max(0, i)));
    if (!dir) throw new VolumeFileNotFoundError(path);
    return [dir, path.slice(i + 1)] as const;
  }
  override async stat(path: string): Promise<VolumeFileStat> {
    if (this.dirs.has(path)) return { isDir: true };
    const bytes = this.data(path);
    let digest = this.versions.get(bytes);
    if (!digest) {
      digest = sha256Digest(bytes);
      this.versions.set(bytes, digest);
    }
    return { size: bytes.length, version: await digest };
  }
  private data(path: string) {
    const [dir, name] = this.parent(path);
    const data = dir.get(name);
    if (!data) throw new VolumeFileNotFoundError(path);
    return data;
  }
  override get rangeMode(): "whole" | "range" | "adaptive" {
    return this.read !== MemoryVolume.prototype.read &&
      this.readRange === MemoryVolume.prototype.readRange
      ? "whole"
      : "range";
  }
  override async readRange(path: string, offset: number, length: number) {
    if (this.read !== MemoryVolume.prototype.read)
      return super.readRange(path, offset, length);
    return this.data(path).slice(offset, offset + length);
  }
  lookup(parent: string, name: string): VolumeEntry | undefined {
    const data = this.dirs.get(parent)?.get(name);
    if (data === undefined) return;
    return data === null
      ? { name, type: "directory" }
      : { name, type: "file", size: data.length };
  }
  override async metadataSize(path: string) {
    return this.data(path).length;
  }
  *children(path: string): Iterable<VolumeEntry> {
    const dir = this.dirs.get(path);
    if (!dir) throw new VolumeFileNotFoundError(path);
    for (const [name, data] of dir) {
      yield data === null
        ? { name, type: "directory" }
        : { name, type: "file", size: data.length };
    }
  }
  async listDir(path: string): Promise<VolumeEntry[]> {
    return [...this.children(path)].sort((a, b) =>
      a.name < b.name ? -1 : a.name > b.name ? 1 : 0,
    );
  }
  async read(
    path: string,
    { maxBytes }: VolumeReadOptions = { maxBytes: VOLUME_MAX_BYTES },
  ) {
    const data = this.data(path);
    if (data.length > maxBytes) throw Error("File exceeds limit");
    return data.slice();
  }
  override async commit(
    path: string,
    content: Uint8Array,
    { version }: VolumeCommitOptions,
  ) {
    if (
      !(version === null ? this.capabilities.create : this.capabilities.write)
    )
      throw Error("Permission denied");
    const [dir, name] = this.parent(path);
    const old = dir.get(name);
    if (
      old === null ||
      (old ? await sha256Digest(old) : null) !== version ||
      this.parent(path)[0] !== dir ||
      dir.get(name) !== old
    )
      throw Error("Version conflict");
    dir.set(name, new Uint8Array(content));
    return sha256Digest(content);
  }
  override async unlinkIfVersion(path: string, version: string) {
    if (!this.capabilities.delete) throw Error("Permission denied");
    const [dir, name] = this.parent(path);
    const old = dir.get(name);
    if (
      !old ||
      (await sha256Digest(old)) !== version ||
      this.parent(path)[0] !== dir ||
      dir.get(name) !== old
    )
      throw Error("Version conflict");
    dir.delete(name);
  }
  override async unlink(path: string) {
    if (!this.capabilities.delete) throw Error("Permission denied");
    const [dir, name] = this.parent(path);
    if (!dir.get(name)) throw new VolumeFileNotFoundError(path);
    dir.delete(name);
  }
  override async mkdir(path: string) {
    if (!this.capabilities.mkdir) throw Error("Permission denied");
    const [dir, name] = this.parent(path);
    if (dir.has(name)) throw Error("Invalid directory");
    this.dirs.set(path, new Map());
    dir.set(name, null);
  }
  override async rmdir(path: string) {
    if (!this.capabilities.rmdir) throw Error("Permission denied");
    const [dir, name] = this.parent(path);
    const child = this.dirs.get(path);
    if (!child) throw new VolumeFileNotFoundError(path);
    if (child.size) throw Error("Directory not empty");
    this.dirs.delete(path);
    dir.delete(name);
  }
  override async rename(source: string, target: string) {
    if (!this.capabilities.rename) throw Error("Permission denied");
    const [src, from] = this.parent(source);
    const [dst, to] = this.parent(target);
    const data = src.get(from);
    if (!data) throw new VolumeFileNotFoundError(source);
    if (dst.has(to)) throw Error("Version conflict");
    // Commit the move in one turn, without copying or yielding.
    dst.set(to, data);
    src.delete(from);
  }
}
