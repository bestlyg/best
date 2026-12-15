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
  const bytes = await crypto.subtle.digest("SHA-256", new Uint8Array(data));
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
/** Operations the volume permits before session restrictions. The default permits only reading and listing. */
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
/** Host-side file provider. Paths are relative, the root is empty and directory entries end in a slash. */
export abstract class Volume {
  capabilities = new VolumeCapabilities();
  abstract listDir(path: string): Promise<string[]>;
  abstract read(path: string, options: VolumeReadOptions): Promise<Uint8Array>;
  /** @internal */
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
/** Shared construction options for memory, directory and OpenDAL volumes. */
export type VolumeOptions = { capabilities?: VolumeCapabilities };
/** An in-memory file tree with content-based versions. Share an instance only within one trust domain. */
export class MemoryVolume extends Volume {
  private files = new Map<string, Uint8Array>();
  private dirs = new Set<string>();
  constructor(
    files: Record<string, string | Uint8Array> = {},
    opts: VolumeOptions = {},
  ) {
    super();
    this.capabilities = opts.capabilities ?? this.capabilities;
    for (const [k, v] of Object.entries(files)) {
      this.files.set(
        validateVolumePath(k),
        typeof v === "string" ? new TextEncoder().encode(v) : new Uint8Array(v),
      );
      const parts = k.split("/");
      while (parts.length > 1) {
        parts.pop();
        this.dirs.add(parts.join("/"));
      }
    }
    for (const d of this.dirs)
      if (this.files.has(d)) throw Error("File conflicts with directory");
  }
  /** @internal */
  override async metadataSize(path: string) {
    return this.files.get(path)?.length;
  }
  async listDir(path: string) {
    if (path && !this.dirs.has(path)) throw new VolumeFileNotFoundError(path);
    const prefix = path ? path + "/" : "";
    const direct = (p: string) =>
      p.startsWith(prefix) && !p.slice(prefix.length).includes("/");
    return [
      ...Array.from(this.files.keys())
        .filter(direct)
        .map((n) => n.slice(prefix.length)),
      ...Array.from(this.dirs)
        .filter(direct)
        .map((n) => n.slice(prefix.length) + "/"),
    ].sort();
  }
  async read(
    path: string,
    { maxBytes }: VolumeReadOptions = { maxBytes: VOLUME_MAX_BYTES },
  ) {
    const data = this.files.get(path);
    if (!data) throw new VolumeFileNotFoundError(path);
    if (data.length > maxBytes) throw Error("File exceeds limit");
    return data.slice();
  }
  override async commit(
    path: string,
    content: Uint8Array,
    { version }: VolumeCommitOptions,
  ) {
    validateVolumePath(path);
    const old = this.files.get(path);
    if (
      (old ? await sha256Digest(old) : null) !== version ||
      this.files.get(path) !== old
    )
      throw Error("Version conflict");
    if (
      this.dirs.has(path) ||
      (path.includes("/") &&
        !this.dirs.has(path.slice(0, path.lastIndexOf("/"))))
    )
      throw Error("Invalid parent");
    this.files.set(path, new Uint8Array(content));
    return sha256Digest(content);
  }
  override async unlink(path: string) {
    if (!this.files.delete(path)) throw new VolumeFileNotFoundError(path);
  }
  override async mkdir(path: string) {
    if (
      this.files.has(path) ||
      this.dirs.has(path) ||
      (path.includes("/") &&
        !this.dirs.has(path.slice(0, path.lastIndexOf("/"))))
    )
      throw Error("Invalid directory");
    this.dirs.add(validateVolumePath(path));
  }
  override async rmdir(path: string) {
    if ((await this.listDir(path)).length) throw Error("Directory not empty");
    this.dirs.delete(path);
  }
  override async rename(source: string, target: string) {
    await this.commit(target, await this.read(source), { version: null });
    await this.unlink(source);
  }
}
/** Read explicitly mapped URLs on the host without following redirects. Only use trusted endpoints. */
export class HttpVolume extends Volume {
  private index: MemoryVolume;
  private urls: Map<string, string>;
  constructor(
    files: Record<string, string>,
    private options: { headers?: Record<string, string> } = {},
  ) {
    super();
    this.urls = new Map(Object.entries(files));
    for (const u of this.urls.values())
      if (!["https:", "http:"].includes(new URL(u).protocol))
        throw Error("Invalid URL");
    this.index = new MemoryVolume(files);
  }
  async listDir(path: string) {
    return this.index.listDir(path);
  }
  /** @internal */
  override async metadataSize(path: string) {
    const url = this.urls.get(path);
    if (!url) throw new VolumeFileNotFoundError(path);
    const headers = new Headers(this.options.headers);
    headers.set("accept-encoding", "identity");
    const res = await fetch(url, {
      method: "HEAD",
      headers,
      redirect: "error",
      signal: AbortSignal.timeout(5000),
    });
    const size = res.headers.get("content-length");
    if (
      res.ok &&
      size &&
      !res.headers.has("content-encoding") &&
      Number.isSafeInteger(Number(size))
    )
      return Number(size);
  }
  async read(path: string, { maxBytes }: VolumeReadOptions) {
    const url = this.urls.get(path);
    if (!url) throw new VolumeFileNotFoundError(path);
    const res = await fetch(url, {
      headers: this.options.headers,
      redirect: "error",
      signal: AbortSignal.timeout(20000),
    });
    if (!res.ok || !res.body) throw Error("HTTP volume request failed");
    const reader = res.body.getReader(),
      chunks: Uint8Array[] = [];
    let size = 0;
    try {
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        if ((size += value.length) > maxBytes)
          throw Error("File exceeds limit");
        chunks.push(value);
      }
    } finally {
      await reader.cancel();
    }
    const bytes = new Uint8Array(size);
    let cursor = 0;
    for (const chunk of chunks) {
      bytes.set(chunk, cursor);
      cursor += chunk.length;
    }
    return bytes;
  }
}
