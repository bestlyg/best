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
/** Read authorized HTTP resources via HEAD and bounded, versioned Range requests. */
export class HttpVolume extends Volume {
  private index: MemoryVolume;
  private urls: Map<string, string>;
  private headers: Headers;
  private pinned = false;
  private stats = new Map<string, VolumeFileStat | undefined>();
  private blocks = new Map<string, Uint8Array>();
  private bytes = 0;
  private inflight = new Map<string, Promise<unknown>>();
  private static block = 256 << 10;
  private static budget = 8 << 20;
  constructor(
    files: Record<string, string>,
    options: { headers?: Record<string, string> } = {},
  ) {
    super();
    this.urls = new Map(Object.entries(files));
    for (const u of this.urls.values())
      if (!["https:", "http:"].includes(new URL(u).protocol))
        throw Error("Invalid URL");
    this.index = new MemoryVolume(files);
    this.headers = new Headers(options.headers);
    for (const k of ["range", "if-match", "if-range"]) this.headers.delete(k);
    this.headers.set("accept-encoding", "identity");
  }
  /** @internal */
  view() {
    const view = new HttpVolume(Object.fromEntries(this.urls), {
      headers: Object.fromEntries(this.headers.entries()),
    });
    view.pinned = true;
    return view;
  }
  async listDir(path: string) {
    return this.index.listDir(path);
  }
  private async request(
    path: string,
    method = "GET",
    extra: Record<string, string> = {},
  ) {
    const url = this.urls.get(path);
    if (!url) throw new VolumeFileNotFoundError(path);
    const headers = new Headers(this.headers);
    for (const [k, v] of Object.entries(extra)) headers.set(k, v);
    const res = await fetch(url, {
      method,
      headers,
      redirect: "error",
      signal: AbortSignal.timeout(method === "HEAD" ? 5000 : 20000),
    });
    if (
      (res.headers.get("content-encoding") ?? "identity").toLowerCase() !==
      "identity"
    ) {
      await res.body?.cancel();
      throw Error("Encoded response");
    }
    return res;
  }
  private async once<T>(key: string, load: () => Promise<T>) {
    if (!this.inflight.has(key))
      this.inflight.set(
        key,
        load().finally(() => {
          this.inflight.delete(key);
        }),
      );
    return this.inflight.get(key) as Promise<T>;
  }
  private async head(path: string) {
    if (this.stats.has(path)) return this.stats.get(path);
    return this.once("head:" + path, async () => {
      const r = await this.request(path, "HEAD");
      if (![200, 405, 501].includes(r.status))
        throw Error("HTTP metadata unavailable");
      const n = r.headers.get("content-length"),
        etag = r.headers.get("etag");
      const info =
        r.status === 200 &&
        n &&
        /^\d+$/.test(n) &&
        Number.isSafeInteger(Number(n))
          ? {
              size: Number(n),
              version:
                etag?.startsWith('"') && etag.endsWith('"') ? etag : undefined,
            }
          : undefined;
      if (this.pinned) this.stats.set(path, info);
      return info;
    });
  }
  /** @internal */
  override async metadataSize(path: string) {
    return (await this.head(path))?.size;
  }
  private remember(key: string, data: Uint8Array, tag?: string) {
    if (data.length > HttpVolume.budget || (!this.pinned && !tag)) return;
    this.bytes -= this.blocks.get(key)?.length ?? 0;
    this.blocks.delete(key);
    while (this.bytes + data.length > HttpVolume.budget) {
      const [old, block] = this.blocks.entries().next().value!;
      this.blocks.delete(old);
      this.bytes -= block.length;
    }
    this.blocks.set(key, data);
    this.bytes += data.length;
  }
  override async stat(path: string): Promise<VolumeFileStat> {
    const info = await this.head(path);
    if (info) return info;
    const data = await this.read(path, { maxBytes: VOLUME_MAX_BYTES });
    this.remember(JSON.stringify([path, null, -1]), data);
    const result = { size: data.length };
    if (this.pinned) this.stats.set(path, result);
    return result;
  }
  private async body(res: Response, maxBytes: number) {
    if (!res.body) throw Error("Missing body");
    const reader = res.body.getReader(),
      chunks: Uint8Array[] = [];
    let size = 0;
    try {
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        if ((size += value.length) > maxBytes)
          throw Error("File exceeds limit");
        chunks.push(value);
      }
    } finally {
      await reader.cancel();
    }
    if (
      res.headers.has("content-length") &&
      size !== Number(res.headers.get("content-length"))
    )
      throw Error("Incomplete HTTP body");
    return new Uint8Array(Buffer.concat(chunks, size));
  }
  async read(path: string, { maxBytes }: VolumeReadOptions) {
    const r = await this.request(path);
    if (r.status !== 200) {
      await r.body?.cancel();
      throw Error("Expected complete response");
    }
    return this.body(r, maxBytes);
  }
  private async part(path: string, info: VolumeFileStat, start: number) {
    const end = Math.min(start + HttpVolume.block, info.size!),
      key = JSON.stringify([path, info.version, start]),
      full = JSON.stringify([path, info.version, -1]);
    for (const k of [full, key]) {
      const data = this.blocks.get(k);
      if (data) {
        this.blocks.delete(k);
        this.blocks.set(k, data);
        return k === full ? data.subarray(start, end) : data;
      }
    }
    return this.once(key, async () => {
      const r = await this.request(path, "GET", {
        Range: "bytes=" + start + "-" + (end - 1),
        ...(info.version ? { "If-Match": info.version } : {}),
      });
      const whole = r.status === 200;
      try {
        if (info.version && r.headers.get("etag") !== info.version)
          throw Error("HTTP version changed");
        if (whole) {
          if (info.size! > HttpVolume.budget)
            throw Error("Large HTTP files require Range support");
        } else if (
          r.status !== 206 ||
          r.headers.get("content-range") !==
            "bytes " + start + "-" + (end - 1) + "/" + info.size
        )
          throw Error("Invalid Content-Range");
      } catch (e) {
        await r.body?.cancel();
        throw e;
      }
      const expected = whole ? info.size! : end - start,
        data = await this.body(r, expected);
      if (data.length !== expected) throw Error("Incomplete HTTP body");
      this.remember(whole ? full : key, data, info.version);
      return whole ? data.subarray(start, end) : data;
    });
  }
  override async readRange(path: string, offset: number, length: number) {
    if (
      !Number.isSafeInteger(offset) ||
      !Number.isSafeInteger(length) ||
      offset < 0 ||
      length < 0 ||
      length > VOLUME_MAX_BYTES
    )
      throw Error("Invalid range");
    if (!length) return new Uint8Array();
    const info = await this.stat(path),
      end = Math.min(info.size!, offset + length),
      result = new Uint8Array(Math.max(0, end - offset)),
      base = offset;
    while (offset < end) {
      const start = Math.floor(offset / HttpVolume.block) * HttpVolume.block,
        part = await this.part(path, info, start);
      result.set(part.subarray(offset - start, end - start), offset - base);
      offset = start + part.length;
    }
    return result;
  }
}
