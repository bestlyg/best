import { limitDefaults, type ResourceLimits } from "./limits.mjs";
import { importPeer } from "./optional.mjs";
import {
  MemoryVolume,
  validateVolumePath,
  sha256Digest,
  VOLUME_MAX_BYTES,
  VolumeFileNotFoundError,
  type VolumeMounts,
  type VolumeEntry,
  Volume,
  type VolumeCapability,
} from "./volumes.mjs";
import { type SandboxPolicy, SandboxPermissions } from "./policy.mjs";
import type { BackendFileTree } from "./contracts.mjs";
import { type Transfer } from "./workspace.mjs";
import { InlineBudget } from "./staging.mjs";
import { unpack } from "./snapshot.mjs";

const reservedRoots = new Set(
  "etc bin sbin usr lib lib64 var dev tmp proc home root opt sys run".split(
    " ",
  ),
);

function addMount(
  table: Record<string, Volume>,
  target: string,
  source: Volume,
) {
  if (
    typeof target !== "string" ||
    !/^\/[a-z][a-z0-9_-]{0,254}$/.test(target) ||
    /^\/(?:con|prn|aux|nul|com[0-9]|lpt[0-9])$/.test(target) ||
    reservedRoots.has(target.slice(1))
  )
    throw Error("Invalid mount");
  if (!(source instanceof Volume)) throw TypeError("Expected Volume");
  if (Object.hasOwn(table, target)) throw Error("Duplicate mount: " + target);
  table[target] = source;
}

export function mergeMounts(...layers: (VolumeMounts | undefined)[]) {
  const table: Record<string, Volume> = Object.create(null);
  for (const layer of layers) {
    if (layer === undefined) continue;
    if (
      !layer ||
      typeof layer !== "object" ||
      ![Object.prototype, null].includes(Object.getPrototypeOf(layer)) ||
      Object.getOwnPropertySymbols(layer).length
    )
      throw TypeError(
        "Expected mounts to map absolute paths to Volume instances",
      );
    for (const [target, source] of Object.entries(layer))
      addMount(table, target, source);
  }
  return table;
}

export type Snapshot = {
  tree: BackendFileTree;
  versions: Map<string, string | undefined>;
};
export function parts(path: string) {
  if (!path.startsWith("/")) throw Error("Expected absolute path");
  const [name, ...rest] = validateVolumePath(path.slice(1)).split("/");
  return ["/" + name, rest.join("/")];
}

function tracked<A extends unknown[], R>(
  fn: (this: VirtualFileSystem, ...args: A) => Promise<R>,
) {
  return async function (this: VirtualFileSystem, ...args: A) {
    const done = this.activity?.();
    try {
      return await fn.apply(this, args);
    } finally {
      done?.();
    }
  };
}

/** Route logical paths to host volumes without allocating compute. Session views have fixed mounts. */
export class VirtualFileSystem {
  /** @internal */
  generation = 0;
  /** @internal */
  activity?: () => () => void;
  private fallback: number = limitDefaults.volumeFallbackBytes;
  private guard?: () => void;
  private permissions: SandboxPermissions;
  private readonly volumes: Record<string, Volume>;
  constructor(
    mounts: VolumeMounts = {},
    permissions: Pick<SandboxPolicy, "denyRead" | "denyWrite"> = {},
  ) {
    this.permissions = new SandboxPermissions(permissions);
    this.volumes = mergeMounts(mounts);
  }
  private ensure() {
    this.guard?.();
  }
  /** Add a top-level mount to a standalone view. Existing sessions retain their bindings. */
  mount(target: string, source: Volume) {
    if (this.guard) throw Error("Session mounts are fixed");
    addMount(this.volumes, target, source);
  }
  /** @internal */
  bindings(): VolumeMounts {
    this.ensure();
    return { ...this.volumes };
  }
  /** @internal */
  restrict(policy: SandboxPermissions) {
    this.ensure();
    const { denyRead, denyWrite } = this.permissions;
    return policy.intersect({ denyRead, denyWrite, network: "allow" });
  }
  /** @internal */
  detach() {
    // Only remove references from the session's own mount table.
    for (const path of Object.keys(this.volumes)) delete this.volumes[path];
  }
  /** @internal */
  bind(
    guard: () => void,
    activity: () => () => void,
    limits: ResourceLimits = {},
  ): VolumeMounts {
    this.fallback = Math.min(
      limits.ioInflightBytes ?? limitDefaults.ioInflightBytes,
      limits.volumeFallbackBytes ?? limitDefaults.volumeFallbackBytes,
    );
    for (const p of [
      ...this.permissions.denyRead,
      ...this.permissions.denyWrite,
    ])
      if (!Object.hasOwn(this.volumes, parts(p)[0]))
        throw Error("Permission refers to unmounted volume");
    this.guard = guard;
    this.activity = activity;
    return this.volumes;
  }
  /** @internal */
  resource(
    target: string,
    source: Volume | null,
    validate: (volumes: VolumeMounts) => void,
  ) {
    this.ensure();
    if (source === null) {
      delete this.volumes[target];
      return;
    }
    const table = mergeMounts({ [target]: source });
    if (source.capabilities.writable || this.permissions.denies(target))
      throw Error("Expected an authorized read-only resource");
    validate({ ...this.volumes, ...table });
    Object.assign(this.volumes, table);
  }
  /** Check both permissions and provider capabilities before returning a volume-relative path. */
  /** @internal */
  resolve(path: string, op: VolumeCapability): [Volume, string] {
    this.ensure();
    const [root, rel] = parts(path),
      v = this.volumes[root];
    if (
      !v ||
      !v.capabilities[op] ||
      this.permissions.denies(path, !["read", "listDir"].includes(op))
    )
      throw Error("Permission denied");
    if (!rel && op !== "listDir") throw Error("File path required");
    return [v, rel];
  }
  /** List the visible children of a logical directory, excluding denied paths. */
  @tracked
  async listDir(
    path: string,
    limit = Number.MAX_SAFE_INTEGER,
  ): Promise<VolumeEntry[]> {
    this.ensure();
    if (!Number.isSafeInteger(limit) || limit < 1)
      throw RangeError("Invalid directory limit");
    if (path === "/")
      return Object.keys(this.volumes)
        .filter((k) => !this.permissions.denies(k))
        .map((k) => ({ name: k.slice(1), type: "directory" }));
    const visible: VolumeEntry[] = [];
    let left = limit;
    for await (const entry of this.entries(path, () => {
      if (--left < 0) throw Error("Directory limit exceeded");
    }))
      visible.push(entry);
    return visible.sort((a, b) =>
      a.name < b.name ? -1 : a.name > b.name ? 1 : 0,
    );
  }
  /** @internal */
  canBatch(path: string) {
    return !this.permissions.denyRead.some((p) => p.startsWith(path + "/"));
  }
  /** @internal */
  async *entries(
    path: string,
    charge?: (entry: VolumeEntry) => void,
    batch?: readonly VolumeEntry[],
  ): AsyncIterable<VolumeEntry> {
    const [v, p] = this.resolve(path, "listDir");
    const seen = new Set<string>();
    const entries =
      batch ??
      (charge && Object.getPrototypeOf(v) === MemoryVolume.prototype
        ? (v as MemoryVolume).children(p)
        : v.iterDir(p));
    for await (const entry of entries) {
      const { name, type, size, version } = entry;
      if (
        typeof name !== "string" ||
        validateVolumePath(name).includes("/") ||
        seen.has(name) ||
        (type !== "file" && type !== "directory") ||
        (size !== undefined &&
          (type !== "file" || !Number.isSafeInteger(size) || size < 0)) ||
        (version !== undefined && typeof version !== "string")
      )
        throw Error("Invalid directory entry");
      charge?.(entry);
      seen.add(name);
      if (this.permissions.denies(path + "/" + name)) continue;
      yield {
        name,
        type,
        ...(v.capabilities.read && size !== undefined && { size }),
        ...(v.capabilities.read && version !== undefined && { version }),
      };
    }
  }
  /** Read through the provider's range interface, without bypassing read restrictions. */
  @tracked
  async readRange(path: string, offset: number, length: number) {
    const [v, p] = this.resolve(path, "read");
    if (
      !Number.isSafeInteger(offset) ||
      offset < 0 ||
      !Number.isSafeInteger(length) ||
      length < 0 ||
      length > VOLUME_MAX_BYTES ||
      !Number.isSafeInteger(offset + length)
    )
      throw RangeError("Invalid byte range");
    if (!length) return new Uint8Array();
    if (v.rangeMode === "whole") {
      const all = await v.read(p, { maxBytes: this.fallback });
      if (!(all instanceof Uint8Array) || all.length > this.fallback)
        throw Error("File exceeds range fallback budget");
      return new Uint8Array(all.subarray(offset, offset + length));
    }
    const data = await v.readRange(p, offset, length);
    if (!(data instanceof Uint8Array) || data.length > length)
      throw Error("Invalid range response");
    return data;
  }
  @tracked
  async stat(path: string): Promise<import("./volumes.mjs").VolumeFileStat> {
    if (path === "/") {
      this.ensure();
      return { isDir: true };
    }
    if (!parts(path)[1]) {
      this.resolve(path, "listDir");
      return { isDir: true };
    }
    const [v, p] = this.resolve(path, "read");
    if (v.stat !== Volume.prototype.stat) return v.stat(p);
    if (v instanceof MemoryVolume) return v.inspectEntry(p);
    const i = path.lastIndexOf("/");
    for await (const e of this.entries(path.slice(0, i))) {
      if (e.name === path.slice(i + 1))
        return e.type === "directory"
          ? { isDir: true }
          : { size: e.size, version: e.version };
    }
    throw new VolumeFileNotFoundError(path);
  }
  /** Candidates only. Always recheck content and glob semantics before returning matches. */
  @tracked
  async find(
    path: string,
    glob = "**/*",
    pattern?: string,
    limit = 4096,
    signal?: AbortSignal,
  ) {
    if (!Number.isSafeInteger(limit) || limit < 1 || limit > 100000)
      throw RangeError("Invalid search limit");
    const files: string[] = [];
    let remaining = limit,
      bytes = 4 << 20;
    const charge = (name: string) => {
      signal?.throwIfAborted();
      if (--remaining < 0 || (bytes -= Buffer.byteLength(name) + 64) < 0)
        throw Error("Search budget exceeded");
    };
    const queue = [path];
    while (queue.length) {
      signal?.throwIfAborted();
      const dir = queue.pop()!;
      const [v, p] = this.resolve(dir, "listDir");
      // Each child may have its own index. Only the search root shares the
      // caller's glob base. A broader hint avoids dropping nested matches.
      const indexed = v.searchCandidates(
        p,
        dir === path ? glob : "**/*",
        pattern,
        Math.max(1, remaining),
      );
      if (indexed) {
        for await (const candidate of indexed) {
          const full = dir + "/" + validateVolumePath(candidate);
          charge(full);
          if (!this.permissions.denies(full)) files.push(full);
        }
        continue;
      }
      for await (const entry of this.entries(dir, (e) =>
        charge(dir + "/" + e.name),
      )) {
        const full = dir + "/" + entry.name;
        if (entry.type === "directory") queue.push(full);
        else files.push(full);
      }
    }
    return files;
  }
  /** Read a logical file as bytes, rejecting content above the supplied byte limit. */
  @tracked
  async download(path: string, maxBytes = VOLUME_MAX_BYTES) {
    const [v, p] = this.resolve(path, "read"),
      data = await v.read(p, { maxBytes });
    if (data.length > maxBytes) throw Error("File exceeds limit");
    return data;
  }
  /** Decode a logical file as UTF-8. */
  async readFile(path: string) {
    return new TextDecoder("utf-8", { fatal: true }).decode(
      await this.download(path),
    );
  }
  /** Conditionally replace a file or create it. Exclusive mode always requests a new file. */
  @tracked
  async upload(path: string, data: Uint8Array, { exclusive = false } = {}) {
    this.ensure();
    const [root, rel] = parts(path),
      v = this.volumes[root];
    if (
      !v ||
      !rel ||
      data.byteLength > VOLUME_MAX_BYTES ||
      this.permissions.denies(path, true)
    )
      throw Error("Write denied");
    let version: string | null = null;
    if (v.capabilities.write && !exclusive) {
      try {
        const stat = await v.stat(rel);
        if (!stat.version) throw Error("Missing version");
        version = stat.version;
      } catch (e) {
        if (!(e instanceof VolumeFileNotFoundError)) throw e;
      }
    }
    this.resolve(path, version === null ? "create" : "write");
    const result = await v.commit(rel, data, { version });
    this.generation++;
    return result;
  }
  /** Encode text as UTF-8 and apply the same version checks as a binary upload. */
  async writeFile(
    path: string,
    text: string,
    opts: { exclusive?: boolean } = {},
  ) {
    return this.upload(path, new TextEncoder().encode(text), opts);
  }
  @tracked
  async mkdir(path: string) {
    const [v, p] = this.resolve(path, "mkdir");
    await v.mkdir(p);
    this.generation++;
  }
  @tracked
  async remove(path: string, directory = false) {
    const [v, p] = this.resolve(path, directory ? "rmdir" : "delete");
    if (directory) await v.rmdir(p);
    else await v.unlink(p);
    this.generation++;
  }
  /** Move an entry within a single volume after checking both paths. */
  @tracked
  async rename(path: string, to: string) {
    const [v, p] = this.resolve(path, "rename"),
      [w, q] = this.resolve(to, "rename");
    if (v !== w || parts(path)[0] !== parts(to)[0])
      throw Error("Cross-volume rename");
    await v.rename(p, q);
    this.generation++;
  }
  /** Stage the permitted view and remember the versions needed for write-back. */
  /** @internal */
  async stage(
    root: string,
    transfer?: Transfer,
    budget = new InlineBudget(),
  ): Promise<Snapshot> {
    const tree: BackendFileTree = Object.create(null),
      versions = new Map<string, string | undefined>();
    this.ensure();
    const v = this.volumes[root];
    if (!v) throw Error("Unknown mount");
    const visit = async (path: string) => {
      for await (const item of this.entries(path)) {
        if (transfer && ++transfer.entries > transfer.fileLimit)
          throw Error("Too many files");
        const full = path + "/" + item.name,
          rel = full.slice(root.length + 1);
        if (item.type === "directory") {
          if (!transfer) budget.charge(0);
          tree[rel] = null;
          await visit(full);
        } else if (transfer) {
          const { key, version } = await transfer.describe(full.slice(1));
          tree[rel] = key;
          if (v.capabilities.write) versions.set(rel, version);
        } else {
          const limit = budget.allowance(item.size);
          let version = item.version;
          if (
            v.capabilities.write &&
            !version &&
            v.stat !== Volume.prototype.stat
          ) {
            const info = await v.stat(rel);
            budget.allowance(info.size);
            version = info.version;
          }
          const bytes = await this.download(full, limit);
          budget.charge(bytes.length);
          if (v.capabilities.write)
            versions.set(
              rel,
              !version && v.stat === Volume.prototype.stat
                ? await sha256Digest(bytes)
                : version,
            );
          tree[rel] = Buffer.from(
            bytes.buffer,
            bytes.byteOffset,
            bytes.byteLength,
          ).toString("base64");
        }
      }
    };
    if (!this.permissions.denies(root)) await visit(root);
    return { tree, versions };
  }
  /** Build a ZIP of the visible files under one mount. */
  @tracked
  async snapshot(mount: string) {
    const { zipSync } = await importPeer(
      "fflate@^0.8.4",
      () => import("fflate"),
    );
    const { tree } = await this.stage(mount);
    const files: Record<string, Uint8Array> = Object.create(null);
    for (const [k, data] of Object.entries(tree))
      files[data === null ? k + "/" : k] = Buffer.from(data ?? "", "base64");
    return zipSync(files);
  }
  /** Validate the staged diff before writing. Each commit is independent and failures can leave partial changes. */
  /** @internal */
  async publish(
    changes: Record<string, BackendFileTree>,
    snapshots: Map<string, Snapshot>,
    signal: AbortSignal,
    transfer?: Transfer,
    progress?: (path: string, op: string) => void,
  ) {
    const jobs: {
      path: string;
      op: string;
      rank: number;
      action: () => Promise<unknown>;
    }[] = [];
    for (const [name, after] of Object.entries(changes)) {
      const { tree: before, versions } = snapshots.get(name)!;
      // Filesystems return entries in different orders. Match Python's stable
      // per-volume order so the same files commit before a partial failure.
      const paths = new Set([...Object.keys(before), ...Object.keys(after)]);
      for (const rel of [...paths].sort()) {
        validateVolumePath(rel);
        const prev = before[rel],
          now = Object.hasOwn(after, rel) ? after[rel] : undefined;
        if (prev === now) continue;
        const path = "/" + name + "/" + rel;
        const replacing =
          prev !== undefined &&
          now !== undefined &&
          (prev === null || now === null);
        if (replacing) {
          const [v, p] = this.resolve(
            "/" + name + "/" + rel,
            prev === null ? "rmdir" : "delete",
          );
          if (
            prev !== null &&
            (!versions.get(rel) ||
              (await v.stat(p)).version !== versions.get(rel))
          ) {
            progress?.(path, "conflict");
            throw Error("Version conflict");
          }
          jobs.push(
            prev === null
              ? {
                  path,
                  op: "rmdir",
                  rank: -2e8 - p.length,
                  action: () => v.rmdir(p),
                }
              : {
                  path,
                  op: "delete",
                  rank: -3e8 + p.length,
                  action: () => v.unlink(p),
                },
          );
        }
        const op =
          now === undefined
            ? prev === null
              ? "rmdir"
              : "delete"
            : now === null
              ? "mkdir"
              : prev === undefined || replacing
                ? "create"
                : "write";
        const [v, p] = this.resolve("/" + name + "/" + rel, op);
        const version = replacing ? null : (versions.get(rel) ?? null);
        if (
          ["delete", "write"].includes(op) &&
          (!version || (await v.stat(p)).version !== version)
        ) {
          progress?.(path, "conflict");
          throw Error("Version conflict");
        }
        const data = transfer
          ? (transfer.received.get(path.slice(1)) ?? Buffer.alloc(0))
          : Buffer.from(now ?? "", "base64");
        if (data.length > VOLUME_MAX_BYTES) throw Error("File exceeds limit");
        jobs.push({
          path,
          op,
          rank:
            op === "mkdir"
              ? -1e8 + p.length
              : op === "rmdir"
                ? -2e8 - p.length
                : op === "delete"
                  ? -3e8 + p.length
                  : p.length,
          action: () => {
            switch (op) {
              case "mkdir":
                return v.mkdir(p);
              case "rmdir":
                return v.rmdir(p);
              case "delete":
                return v.unlink(p);
              default:
                return v.commit(p, data, { version });
            }
          },
        });
      }
    }
    for (const job of jobs.sort((a, b) => a.rank - b.rank)) {
      signal.throwIfAborted();
      await job.action();
      progress?.(job.path, job.op);
    }
  }

  /** Restore a validated ZIP to one mount. Existing contents require explicit replacement. */
  @tracked
  async restore(
    data: Uint8Array,
    options: { mount: string; replace?: boolean },
  ) {
    const { mount, replace = false } = options;
    this.ensure();
    if (this.permissions.denies(mount, true)) throw Error("Permission denied");
    const tree = await unpack(data);
    const original = await this.stage(mount);
    if (Object.keys(original.tree).length && replace !== true)
      throw Error("Workspace is not empty");
    await this.publish(
      { [mount.slice(1)]: tree },
      new Map([[mount.slice(1), original]]),
      new AbortController().signal,
    );
  }
}
