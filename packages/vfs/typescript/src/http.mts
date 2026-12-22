import * as http from "node:http";
import * as https from "node:https";
import { Budget } from "./budget.mjs";
import {
  Volume,
  VolumeFileNotFoundError,
  VOLUME_MAX_BYTES,
  validateVolumePath,
  type VolumeEntry,
  type VolumeReadOptions,
  type VolumeFileStat,
} from "./volumes.mjs";

/** Read authorized HTTP resources via HEAD and bounded, versioned Range requests. */
export class HttpVolume extends Volume {
  private paths: string[];
  private urls: Map<string, string>;
  private headers: Headers;
  private readonly agents = {
    http: new http.Agent({ keepAlive: true, maxFreeSockets: 1, timeout: 5000 }),
    https: new https.Agent({
      keepAlive: true,
      maxFreeSockets: 1,
      timeout: 5000,
    }),
  };
  private pinned = false;
  private budget = new Budget();
  private scope = "";
  private waiters = new Set<() => void>();
  private inflight = new Map<string, Promise<unknown>>();
  constructor(
    files: Record<string, string>,
    options: { headers?: Record<string, string> } = {},
  ) {
    super();
    // Node limits idle sockets per origin. Also bound them across a URL manifest.
    for (const agent of Object.values(this.agents)) {
      agent.on("free", (socket: import("node:net").Socket) => {
        if (Object.keys(agent.freeSockets).length > 8) socket.destroy();
      });
    }
    this.urls = new Map(Object.entries(files));
    for (const u of this.urls.values())
      if (
        !["https:", "http:"].includes(new URL(u).protocol) ||
        new URL(u).username ||
        new URL(u).password
      )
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
  override get rangeMode() {
    return "adaptive" as const;
  }
  override get pinsMetadata() {
    return this.pinned;
  }
  override view(budget: Budget, root: string) {
    const view: HttpVolume = Object.assign(
      Object.create(Object.getPrototypeOf(this)),
      this,
    );
    view.waiters = new Set();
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
  /** Release connections and retained range data after the final request. */
  close() {
    if (this.pinned) return;
    this.budget.clear();
    this.agents.http.destroy();
    this.agents.https.destroy();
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
    const secure = new URL(url).protocol === "https:";
    const res = await new Promise<http.IncomingMessage>((resolve, reject) => {
      const request = (secure ? https : http).request(
        url,
        {
          method,
          headers: Object.fromEntries(headers),
          agent: secure ? this.agents.https : this.agents.http,
          signal: AbortSignal.timeout(method === "HEAD" ? 5000 : 20000),
        },
        resolve,
      );
      request.on("error", reject);
      request.end();
    });
    if (
      (res.headers["content-encoding"] ?? "identity").toLowerCase() !==
      "identity"
    ) {
      res.destroy();
      throw Error("Encoded response");
    }
    if (method === "HEAD") {
      for await (const _ of res) throw Error("Unexpected response body");
      if (!res.complete) throw Error("Incomplete HTTP headers");
    }
    return res;
  }
  private async once<T>(key: string, load: () => Promise<T>) {
    while (
      !this.inflight.has(key) &&
      this.inflight.size >= this.budget.concurrency
    )
      await new Promise<void>((resolve) => this.waiters.add(resolve));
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
          for (const wake of this.waiters) wake();
          this.waiters.clear();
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
      if (![200, 405, 501].includes(r.statusCode!))
        throw Error("HTTP metadata unavailable");
      const n = r.headers["content-length"],
        etag = r.headers["etag"];
      const info =
        r.statusCode! === 200 &&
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
    if (!this.urls.has(path)) {
      const prefix = validateVolumePath(path) + "/";
      if (this.paths[this.lowerBound(prefix)]?.startsWith(prefix))
        return { isDir: true };
      throw new VolumeFileNotFoundError(path);
    }
    const info = await this.head(path);
    if (info) return info;
    return { size: (await this.fallback(path)).length };
  }
  private fallback(path: string) {
    return this.once("full:" + path, () => this.downloadFull(path));
  }
  private async downloadFull(path: string) {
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
    if (this.pinned) this.pin(path, { size: data.length });
    return data;
  }
  private async body(res: http.IncomingMessage, maxBytes: number) {
    const chunks: Buffer[] = [];
    let size = 0;
    try {
      for await (const chunk of res) {
        if ((size += chunk.length) > maxBytes)
          throw Error("File exceeds limit");
        chunks.push(chunk);
      }
    } finally {
      if (!res.complete) res.destroy();
    }
    const expected = res.headers["content-length"];
    if (!res.complete || (expected !== undefined && size !== Number(expected)))
      throw Error("Incomplete HTTP body");
    const result = Buffer.concat(chunks, size);
    return new Uint8Array(result.buffer, result.byteOffset, result.length);
  }
  async read(
    path: string,
    { maxBytes }: VolumeReadOptions = { maxBytes: VOLUME_MAX_BYTES },
  ) {
    const r = await this.request(path);
    if (r.statusCode! !== 200) {
      r.destroy();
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
        return { whole: k === full, data };
      }
    }
    return this.once(key, async () => {
      const r = await this.request(path, "GET", {
        Range: "bytes=" + start + "-" + (end - 1),
        ...(info.version ? { "If-Match": info.version } : {}),
      });
      const whole = r.statusCode! === 200;
      try {
        if (info.version && r.headers["etag"] !== info.version)
          throw Error("HTTP version changed");
        if (whole) {
          if (info.size! > this.budget.fallback) {
            if (!this.pinned)
              throw Error("Large HTTP files require Range support");
            this.budget.fail("Large HTTP files require Range support");
          }
        } else if (
          r.statusCode! !== 206 ||
          r.headers["content-range"] !==
            "bytes " + start + "-" + (end - 1) + "/" + info.size
        )
          throw Error("Invalid Content-Range");
      } catch (e) {
        r.destroy();
        throw e;
      }
      const expected = whole ? info.size! : end - start,
        data = await this.body(r, expected);
      if (data.length !== expected) throw Error("Incomplete HTTP body");
      this.remember(whole ? full : key, data, info.version);
      return { whole, data };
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
    const info = await this.head(path);
    if (!info)
      return new Uint8Array(
        (await this.fallback(path)).subarray(offset, offset + length),
      );
    const end = Math.min(info.size!, offset + length),
      result = new Uint8Array(Math.max(0, end - offset)),
      base = offset;
    while (offset < end) {
      const start = Math.floor(offset / this.budget.chunk) * this.budget.chunk,
        { data: part, whole } = await this.part(path, info, start);
      if (whole) {
        result.set(part.subarray(offset, end), offset - base);
        break;
      }
      result.set(part.subarray(offset - start, end - start), offset - base);
      offset = start + part.length;
    }
    return result;
  }
}
