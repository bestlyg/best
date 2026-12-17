import { Budget } from "./budget.mjs";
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
  // The documentation playground also uses MemoryVolume directly in a browser.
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
/** Host-side file provider. Paths are relative. List the root with an empty string. */
export abstract class Volume {
  capabilities = new VolumeCapabilities();
  abstract listDir(path: string): Promise<VolumeEntry[]>;
  /** Stream children to the VFS. Paged providers can override this method. */
  async *iterDir(path: string): AsyncIterable<VolumeEntry> {
    yield* await this.listDir(path);
  }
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
/** Shared capability options for memory, directory, database and OpenDAL volumes. */
export type VolumeOptions = { capabilities?: VolumeCapabilities };
/** An in-memory file tree with content-based versions. Share an instance only within one trust domain. */
export class MemoryVolume extends Volume {
  // Contents are stored once under their parent. A null entry is a directory.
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
  private data(path: string) {
    const [dir, name] = this.parent(path);
    const data = dir.get(name);
    if (!data) throw new VolumeFileNotFoundError(path);
    return data;
  }
  /** @internal */
  slice(path: string, offset: number, length: number) {
    return this.data(path).slice(offset, offset + length);
  }
  /** @internal */
  override async metadataSize(path: string) {
    return this.data(path).length;
  }
  /** @internal */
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
  override async unlink(path: string) {
    const [dir, name] = this.parent(path);
    if (!dir.get(name)) throw new VolumeFileNotFoundError(path);
    dir.delete(name);
  }
  override async mkdir(path: string) {
    const [dir, name] = this.parent(path);
    if (dir.has(name)) throw Error("Invalid directory");
    this.dirs.set(path, new Map());
    dir.set(name, null);
  }
  override async rmdir(path: string) {
    const [dir, name] = this.parent(path);
    const child = this.dirs.get(path);
    if (!child) throw new VolumeFileNotFoundError(path);
    if (child.size) throw Error("Directory not empty");
    this.dirs.delete(path);
    dir.delete(name);
  }
  override async rename(source: string, target: string) {
    await this.commit(target, await this.read(source), { version: null });
    await this.unlink(source);
  }
}
/** Read authorized HTTP resources via HEAD and bounded, versioned Range requests. */
export class HttpVolume extends Volume {
  private paths: string[];
  private urls: Map<string, string>;
  private headers: Headers;
  private pinned = false;
  private budget = new Budget();
  private scope = "";
  private inflight = new Map<string, Promise<unknown>>();
  constructor(
    files: Record<string, string>,
    options: { headers?: Record<string, string> } = {},
  ) {
    super();
    this.urls = new Map(Object.entries(files));
    for (const u of this.urls.values())
      if (!["https:", "http:"].includes(new URL(u).protocol))
        throw Error("Invalid URL");
    this.paths = [...this.urls.keys()].map(validateVolumePath).sort();
    for (const path of this.paths) {
      for (let i = path.indexOf("/"); i >= 0; i = path.indexOf("/", i + 1)) {
        if (this.urls.has(path.slice(0, i)))
          throw Error("File conflicts with directory");
      }
    }
    this.headers = new Headers(options.headers);
    for (const k of ["range", "if-match", "if-range"]) this.headers.delete(k);
    this.headers.set("accept-encoding", "identity");
  }
  /** @internal */
  view(budget: Budget, root: string) {
    const view: HttpVolume = Object.assign(
      Object.create(HttpVolume.prototype),
      this,
    );
    view.inflight = new Map();
    view.scope = root;
    view.budget = budget;
    view.pinned = true;
    return view;
  }
  async listDir(path: string): Promise<VolumeEntry[]> {
    const entries: VolumeEntry[] = [];
    for await (const entry of this.iterDir(path)) entries.push(entry);
    return entries.sort((a, b) =>
      a.name < b.name ? -1 : a.name > b.name ? 1 : 0,
    );
  }
  private lowerBound(key: string, low = 0) {
    let high = this.paths.length;
    while (low < high) {
      const mid = Math.floor((low + high) / 2);
      if (this.paths[mid] < key) low = mid + 1;
      else high = mid;
    }
    return low;
  }
  override async *iterDir(path: string): AsyncIterable<VolumeEntry> {
    const prefix = path ? validateVolumePath(path) + "/" : "";
    let i = this.lowerBound(prefix);
    if (path && !this.paths[i]?.startsWith(prefix))
      throw new VolumeFileNotFoundError(path);
    while (this.paths[i]?.startsWith(prefix)) {
      const current = this.paths[i].slice(prefix.length);
      const slash = current.indexOf("/");
      if (slash < 0) {
        yield { name: current, type: "file" };
        i++;
      } else {
        const name = current.slice(0, slash);
        yield { name, type: "directory" };
        // Skip every descendant of this child. ASCII '0' follows '/'.
        i = this.lowerBound(prefix + name + "0", i + 1);
      }
    }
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
    while (
      !this.inflight.has(key) &&
      this.inflight.size >= this.budget.concurrency
    )
      await new Promise((resolve) => setTimeout(resolve, 5));
    if (!this.inflight.has(key))
      this.inflight.set(
        key,
        (this.pinned
          ? load()
          : this.budget.io(
              key.startsWith("head:")
                ? 0
                : Math.max(this.budget.chunk, this.budget.fallback),
              load,
              false,
            )
        ).finally(() => {
          this.inflight.delete(key);
        }),
      );
    return this.inflight.get(key) as Promise<T>;
  }
  private async head(path: string) {
    const cached = this.budget.get<VolumeFileStat>(
      "head:" + this.scope + "/" + path,
    );
    if (cached) return cached;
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
      if (this.pinned && info) this.pin(path, info);
      return info;
    });
  }
  /** @internal */
  override async metadataSize(path: string) {
    return (await this.head(path))?.size;
  }
  private pin(path: string, info: VolumeFileStat) {
    const key = "head:" + this.scope + "/" + path;
    this.budget.put(
      key,
      info,
      192 + Buffer.byteLength(key) + Buffer.byteLength(info.version ?? ""),
      undefined,
      true,
    );
  }
  private remember(key: string, data: Uint8Array, tag?: string) {
    if (!this.pinned && !tag) return;
    const id = "block:" + this.scope + ":" + key;
    this.budget.put(id, data, 128 + data.length + Buffer.byteLength(id));
  }
  override async stat(path: string): Promise<VolumeFileStat> {
    const info = await this.head(path);
    if (info) return info;
    const data = await this.read(path, {
      maxBytes: this.budget.fallback,
    }).catch((e) => {
      if (this.pinned)
        this.budget.fail(
          "HTTP whole-file fallback failed or exceeded byte limit",
        );
      throw e;
    });
    this.remember(JSON.stringify([path, null, -1]), data);
    const result = { size: data.length };
    if (this.pinned) this.pin(path, result);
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
    const bytes = Buffer.concat(chunks, size);
    return new Uint8Array(bytes.buffer, bytes.byteOffset, bytes.length);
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
    const end = Math.min(start + this.budget.chunk, info.size!),
      key = JSON.stringify([path, info.version, start]),
      full = JSON.stringify([path, info.version, -1]);
    for (const k of [full, key]) {
      const data = this.budget.get<Uint8Array>("block:" + this.scope + ":" + k);
      if (data) {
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
          if (info.size! > this.budget.fallback) {
            if (!this.pinned)
              throw Error("Large HTTP files require Range support");
            this.budget.fail("Large HTTP files require Range support");
          }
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
      const start = Math.floor(offset / this.budget.chunk) * this.budget.chunk,
        part = await this.part(path, info, start);
      result.set(part.subarray(offset - start, end - start), offset - base);
      offset = start + part.length;
    }
    return result;
  }
}
