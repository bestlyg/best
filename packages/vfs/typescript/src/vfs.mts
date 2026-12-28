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
import { type VfsPolicy, VfsPermissions } from "./policy.mjs";
import { matches } from "./glob.mjs";
import { reader } from "./views.mjs";
import { unpack, INLINE_LIMIT, type FileTree } from "./snapshot.mjs";

class SnapshotBudget {
  remaining: number = INLINE_LIMIT;
  entries = 4096;
  allowance(size = 0) {
    if (this.entries <= 0 || size > this.remaining)
      throw Error("Snapshot exceeds limit");
    return this.remaining;
  }
  charge(size: number) {
    this.allowance(size);
    this.remaining -= size;
    this.entries--;
  }
}
function addMount(
  table: Record<string, Volume>,
  target: string,
  source: Volume,
) {
  if (
    typeof target !== "string" ||
    !target.startsWith("/") ||
    validateVolumePath(target.slice(1)).includes("/")
  )
    throw Error("Invalid mount");
  if (!(source instanceof Volume)) throw TypeError("Expected Volume");
  if (Object.hasOwn(table, target)) throw Error("Duplicate mount: " + target);
  table[target] = source;
}

function mergeMounts(...layers: (VolumeMounts | undefined)[]) {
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

type Snapshot = {
  tree: FileTree;
  versions: Map<string, string | undefined>;
};
function parts(path: string) {
  if (!path.startsWith("/")) throw Error("Expected absolute path");
  const [name, ...rest] = validateVolumePath(path.slice(1)).split("/");
  return ["/" + name, rest.join("/")];
}

/** Route absolute paths through a capability and path filter to explicit mounts. */
export class VirtualFileSystem {
  protected fallback = 8 << 20;
  protected readonly permissions: VfsPermissions;
  protected readonly volumes: Record<string, Volume>;
  private readonly mountRevisions = new Map<string, symbol>();
  constructor(mounts: VolumeMounts = {}, permissions: VfsPolicy = {}) {
    this.permissions = new VfsPermissions(permissions);
    this.volumes = mergeMounts(mounts);
  }
  /** @internal */
  inspectMounts() {
    return {
      mounts: { ...this.volumes } as VolumeMounts,
      permissions: this.permissions,
    };
  }
  mount(target: string, source: Volume) {
    addMount(this.volumes, target, source);
    this.markMountChanged(target);
  }
  unmount(target: string) {
    if (!Object.hasOwn(this.volumes, target)) throw Error("Unknown mount");
    delete this.volumes[target];
    this.markMountChanged(target);
  }
  protected markMountChanged(root: string) {
    if (Object.hasOwn(this.volumes, root))
      this.mountRevisions.set(root, Symbol());
    else this.mountRevisions.delete(root);
  }
  protected pinMount(root: string) {
    const volume = this.volumes[root],
      revision = this.mountRevisions.get(root);
    return () => {
      if (
        volume !== this.volumes[root] ||
        revision !== this.mountRevisions.get(root)
      )
        throw Error("Mount changed during file operation");
    };
  }
  protected resolve(path: string, op: VolumeCapability): [Volume, string] {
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
  async listDir(path: string, limit = 100000): Promise<VolumeEntry[]> {
    if (!Number.isSafeInteger(limit) || limit < 1)
      throw RangeError("Invalid directory limit");
    if (path === "/") {
      const roots = Object.keys(this.volumes)
        .filter(
          (k) =>
            this.volumes[k].capabilities.listDir && !this.permissions.denies(k),
        )
        .sort();
      if (roots.length > limit) throw Error("Directory limit exceeded");
      return roots.map((k) => ({ name: k.slice(1), type: "directory" }));
    }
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
  /** Stream visible children in provider order. */
  async *iterDir(path: string): AsyncIterable<VolumeEntry> {
    if (path === "/") {
      const roots = await this.listDir(path);
      const pins = roots.map((entry) => this.pinMount("/" + entry.name));
      for (const [i, entry] of roots.entries()) {
        pins[i]();
        yield entry;
      }
      return;
    }
    yield* this.entries(path);
  }
  protected async *entries(
    path: string,
    charge?: (entry: VolumeEntry) => void,
    batch?: readonly VolumeEntry[],
  ): AsyncIterable<VolumeEntry> {
    const [v, p] = this.resolve(path, "listDir");
    const guard = this.pinMount(parts(path)[0]);
    const seen = new Set<string>();
    const entries =
      batch ??
      (charge && Object.getPrototypeOf(v) === MemoryVolume.prototype
        ? (v as MemoryVolume).children(p)
        : v.iterDir(p));
    for await (const entry of entries) {
      guard();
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
  async readRange(path: string, offset: number, length: number) {
    const [v, p] = reader(...this.resolve(path, "read"));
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
  async stat(path: string): Promise<import("./volumes.mjs").VolumeFileStat> {
    if (path === "/") {
      return { isDir: true };
    }
    if (!parts(path)[1]) {
      this.resolve(path, "listDir");
      return { isDir: true };
    }
    const [v, p] = this.resolve(path, "read");
    if (v.stat !== Volume.prototype.stat) return v.stat(p);
    const i = path.lastIndexOf("/");
    for await (const e of this.entries(path.slice(0, i))) {
      if (e.name === path.slice(i + 1))
        return e.type === "directory"
          ? { isDir: true }
          : { size: e.size, version: e.version };
    }
    throw new VolumeFileNotFoundError(path);
  }
  /** Match paths relative to the starting directory. Pattern is a provider hint only. */
  async find(
    path: string,
    glob = "**/*",
    pattern?: string,
    limit = 4096,
    signal?: AbortSignal,
  ) {
    const files = await this.searchCandidates(
      path,
      glob,
      pattern,
      limit,
      signal,
    );
    const start = path === "/" ? 1 : path.length + 1;
    return files
      .filter((f) => matches(f.slice(start), glob))
      .sort((a, b) => Buffer.compare(Buffer.from(a), Buffer.from(b)));
  }
  /** Enumerate bounded candidates. A provider may use both hints to narrow the search. */
  async searchCandidates(
    path: string,
    glob = "**/*",
    pattern?: string,
    limit = 4096,
    signal?: AbortSignal,
  ) {
    validateVolumePath(glob);
    if ([...glob].length > 512) throw Error("Glob is too long");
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
    const queue =
      path === "/"
        ? (await this.listDir("/", limit)).map((e) => "/" + e.name)
        : [path];
    const guards = new Map(
      queue.map((path) => [parts(path)[0], this.pinMount(parts(path)[0])]),
    );
    while (queue.length) {
      signal?.throwIfAborted();
      const dir = queue.pop()!;
      const guard = guards.get(parts(dir)[0])!;
      guard();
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
          guard();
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
  async download(path: string, maxBytes = VOLUME_MAX_BYTES) {
    if (
      !Number.isSafeInteger(maxBytes) ||
      maxBytes < 0 ||
      maxBytes > VOLUME_MAX_BYTES
    )
      throw RangeError("Invalid byte limit");
    const [v, p] = this.resolve(path, "read"),
      data = await v.read(p, { maxBytes });
    if (!(data instanceof Uint8Array) || data.length > maxBytes)
      throw Error("File exceeds limit");
    return data;
  }
  /** Stream a stable source in bounded reads. An empty block marks EOF. */
  async *iterBytes(
    path: string,
    chunkBytes = 256 << 10,
  ): AsyncIterable<Uint8Array> {
    if (
      !Number.isSafeInteger(chunkBytes) ||
      chunkBytes < 1 ||
      chunkBytes > VOLUME_MAX_BYTES
    )
      throw RangeError("Invalid chunk size");
    const [v] = reader(...this.resolve(path, "read"));
    const guard = this.pinMount(parts(path)[0]);
    if (v.rangeMode === "whole") {
      const data = await this.download(path, this.fallback);
      for (let i = 0; i < data.length; i += chunkBytes) {
        guard();
        yield data.slice(i, i + chunkBytes);
      }
      return;
    }
    let offset = 0;
    for (;;) {
      guard();
      const data = await this.readRange(path, offset, chunkBytes);
      guard();
      if (!data.length) return;
      yield data;
      offset += data.length;
    }
  }
  /** Decode a logical file as UTF-8. */
  async readFile(path: string) {
    return new TextDecoder("utf-8", { fatal: true }).decode(
      await this.download(path),
    );
  }
  /** Create with null, or update only if the observed version still matches. */
  async commit(
    path: string,
    data: Uint8Array,
    { version }: import("./volumes.mjs").VolumeCommitOptions,
  ) {
    if (!(data instanceof Uint8Array) || data.length > VOLUME_MAX_BYTES)
      throw Error("Invalid file");
    const [v, p] = this.resolve(path, version === null ? "create" : "write");
    return v.commit(p, data, { version });
  }
  /** Conditionally replace a file or create it. Exclusive mode always requests a new file. */
  async upload(path: string, data: Uint8Array, { exclusive = false } = {}) {
    const [root, rel] = parts(path),
      v = this.volumes[root];
    if (
      !v ||
      !rel ||
      data.byteLength > VOLUME_MAX_BYTES ||
      this.permissions.denies(path, true)
    )
      throw Error("Write denied");
    const guard = this.pinMount(root);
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
    guard();
    return this.commit(path, data, { version });
  }
  /** Encode text as UTF-8 and apply the same version checks as a binary upload. */
  async writeFile(
    path: string,
    text: string,
    opts: { exclusive?: boolean } = {},
  ) {
    return this.upload(path, new TextEncoder().encode(text), opts);
  }
  async mkdir(path: string) {
    const [v, p] = this.resolve(path, "mkdir");
    await v.mkdir(p);
  }
  async remove(path: string, directory = false) {
    const [v, p] = this.resolve(path, directory ? "rmdir" : "delete");
    if (directory) await v.rmdir(p);
    else await v.unlink(p);
  }
  /** Move an entry within a single volume after checking both paths. */
  async rename(path: string, to: string) {
    const [v, p] = this.resolve(path, "rename"),
      [w, q] = this.resolve(to, "rename");
    if (v !== w || parts(path)[0] !== parts(to)[0])
      throw Error("Cross-volume rename");
    if (
      [...this.permissions.denyRead, ...this.permissions.denyWrite].some(
        (k) => k.startsWith(path + "/") || k.startsWith(to + "/"),
      )
    )
      throw Error("Cannot rename across a restricted subtree");
    await v.rename(p, q);
  }
  private async snapshotTree(root: string): Promise<Snapshot> {
    const budget = new SnapshotBudget();
    const tree: FileTree = Object.create(null),
      versions = new Map<string, string | undefined>();
    const v = this.volumes[root];
    if (!v) throw Error("Unknown mount");
    const needsVersion = v.capabilities.write || v.capabilities.delete;
    const guard = this.pinMount(root);
    const visit = async (path: string) => {
      guard();
      for await (const item of this.entries(path)) {
        const full = path + "/" + item.name,
          rel = full.slice(root.length + 1);
        if (item.type === "directory") {
          budget.charge(0);
          tree[rel] = null;
          await visit(full);
        } else {
          const limit = budget.allowance(item.size);
          let version = item.version;
          if (needsVersion && !version && v.stat !== Volume.prototype.stat) {
            const info = await v.stat(rel);
            budget.allowance(info.size);
            version = info.version;
          }
          guard();
          const bytes = await this.download(full, limit);
          guard();
          budget.charge(bytes.length);
          if (needsVersion)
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
    await visit(root);
    guard();
    return { tree, versions };
  }
  /** Build a ZIP of the visible files under one mount. */
  async snapshot(mount: string) {
    const { zipSync } = await importPeer(
      "fflate@^0.8.4",
      () => import("fflate"),
    );
    const { tree } = await this.snapshotTree(mount);
    const files: Record<string, Uint8Array> = Object.create(null);
    for (const [k, data] of Object.entries(tree))
      files[data === null ? k + "/" : k] = Buffer.from(data ?? "", "base64");
    return zipSync(files);
  }
  /** Apply a validated file tree. The caller owns the checkpoint for a manual retry. */
  protected async applyDiff(
    changes: Record<string, FileTree>,
    snapshots: Map<string, Snapshot>,
    {
      check = () => {},
      bytes = (_path: string, value: string) =>
        Buffer.from(value, "base64") as Uint8Array,
      progress,
      checkpoint = new Map<string, { op: string; version?: string }>(),
    }: {
      check?: () => void;
      bytes?: (path: string, value: string) => Uint8Array;
      progress?: (path: string, op: string) => void;
      checkpoint?: Map<string, { op: string; version?: string }>;
    } = {},
  ) {
    type Op = "delete" | "rmdir" | "mkdir" | "write" | "create";
    const jobs: {
      path: string;
      rel: string;
      op: Op;
      volume: Volume;
      version?: string;
      data?: Uint8Array;
      guard: () => void;
    }[] = [];
    const targets = new Map<Volume, Map<string, Set<string>>>();
    const conflict = (path: string): never => {
      progress?.(path, "conflict");
      throw Error("Version conflict: " + path);
    };
    const stat = async (volume: Volume, rel: string) => {
      try {
        return await volume.stat(rel);
      } catch (error) {
        if (
          !(error instanceof VolumeFileNotFoundError) &&
          (error as NodeJS.ErrnoException)?.code !== "ENOENT"
        )
          throw error;
      }
    };
    for (const [name, after] of Object.entries(changes)) {
      const root = "/" + name;
      const guard = this.pinMount(root);
      const { tree: before, versions } = snapshots.get(name)!;
      const paths = new Set([...Object.keys(before), ...Object.keys(after)]);
      for (const rel of [...paths].sort()) {
        validateVolumePath(rel);
        const prev = Object.hasOwn(before, rel) ? before[rel] : undefined;
        const now = Object.hasOwn(after, rel) ? after[rel] : undefined;
        if (prev === now) continue;
        const path = root + "/" + rel;
        const replacing =
          prev !== undefined &&
          now !== undefined &&
          (prev === null || now === null);
        const remove = prev === null ? "rmdir" : "delete";
        const op: Op =
          now === undefined
            ? remove
            : now === null
              ? "mkdir"
              : prev === undefined || replacing
                ? "create"
                : "write";
        const [volume, key] = this.resolve(path, op);
        if (replacing) this.resolve(path, remove);
        const bound = targets.get(volume) ?? new Map<string, Set<string>>();
        for (const [alias, keys] of bound) {
          if (alias === root) continue;
          for (const other of keys)
            if (
              key === other ||
              key.startsWith(other + "/") ||
              other.startsWith(key + "/")
            )
              conflict(path);
        }
        const keys = bound.get(root) ?? new Set<string>();
        keys.add(key);
        bound.set(root, keys);
        targets.set(volume, bound);
        const add = (action: Op) => {
          const data =
            action === "write" || action === "create"
              ? bytes(path, now!)
              : undefined;
          if (data && data.length > VOLUME_MAX_BYTES)
            throw Error("File exceeds limit");
          jobs.push({
            path,
            rel: key,
            volume,
            op: action,
            guard,
            data,
            version: versions.get(rel),
          });
        };
        if (replacing) add(remove);
        add(op);
      }
    }

    const completed = new Set<string>();
    for (const job of jobs) {
      check();
      job.guard();
      const previous = checkpoint.get(job.path);
      if (previous) {
        if (previous.op === "unknown")
          throw Error("Commit outcome unknown: " + job.path);
        if (!completed.has(job.path)) {
          const info = await stat(job.volume, job.rel);
          job.guard();
          if (
            previous.op === "mkdir"
              ? !info?.isDir
              : previous.op === "delete" || previous.op === "rmdir"
                ? info !== undefined
                : !previous.version || info?.version !== previous.version
          )
            conflict(job.path);
          completed.add(job.path);
        }
        if (previous.op === job.op || job.op === "delete" || job.op === "rmdir")
          continue;
      }
      if (job.op === "write" || job.op === "delete") {
        if (
          !job.version ||
          (await stat(job.volume, job.rel))?.version !== job.version
        )
          conflict(job.path);
        job.guard();
      }
    }

    const rank: Record<Op, number> = {
      delete: 0,
      rmdir: 1,
      mkdir: 2,
      write: 3,
      create: 3,
    };
    for (const job of jobs.sort(
      (a, b) =>
        rank[a.op] - rank[b.op] ||
        (a.rel.length - b.rel.length) * (a.op === "rmdir" ? -1 : 1),
    )) {
      const { path, op, volume, rel, data, version, guard } = job;
      check();
      guard();
      const previous = checkpoint.get(path);
      if (previous && (previous.op === op || op === "delete" || op === "rmdir"))
        continue;
      let written: string | undefined;
      try {
        if (op === "mkdir") await volume.mkdir(rel);
        else if (op === "rmdir") await volume.rmdir(rel);
        else if (
          op === "delete" &&
          volume.unlinkIfVersion &&
          (!(volume instanceof MemoryVolume) ||
            volume.unlink === MemoryVolume.prototype.unlink ||
            volume.unlinkIfVersion !== MemoryVolume.prototype.unlinkIfVersion)
        )
          await volume.unlinkIfVersion(rel, version!);
        else if (op === "delete") {
          if ((await stat(volume, rel))?.version !== version)
            throw Error("Version conflict");
          guard();
          check();
          await volume.unlink(rel);
        } else
          written = await volume.commit(rel, data!, {
            version: op === "write" ? version! : null,
          });
      } catch (error) {
        if (
          error instanceof Error &&
          (error.message.startsWith("Version conflict") ||
            (error as NodeJS.ErrnoException).code === "EEXIST")
        )
          conflict(path);
        // A lost response may follow a successful mutation. Retry only if the
        // provider still reports the original state.
        let unchanged = false;
        try {
          const info = await stat(volume, rel);
          unchanged =
            op === "write" || op === "delete"
              ? !!version && info?.version === version
              : op === "rmdir"
                ? Boolean(info?.isDir)
                : info === undefined;
        } catch {
          /* No reliable baseline from the provider. */
        }
        if (!unchanged) {
          checkpoint.set(path, { op: "unknown" });
          throw Error("Commit outcome unknown: " + path, { cause: error });
        }
        throw error;
      }
      checkpoint.set(path, { op, version: written });
      progress?.(path, op);
    }
  }

  /** Restore a validated ZIP to one mount. Existing contents require explicit replacement. */
  async restore(
    data: Uint8Array,
    options: { mount: string; replace?: boolean },
  ) {
    const { mount, replace = false } = options;
    if (this.permissions.denies(mount, true)) throw Error("Permission denied");
    const guard = this.pinMount(mount);
    const tree = await unpack(data);
    guard();
    const original = await this.snapshotTree(mount);
    guard();
    if (Object.keys(original.tree).length && replace !== true)
      throw Error("Mount is not empty");
    await this.applyDiff(
      { [mount.slice(1)]: tree },
      new Map([[mount.slice(1), original]]),
    );
  }
}

/** Trusted host adapter. Keep this result out of untrusted file operations. */
export function fileSystemConfig(fs: VirtualFileSystem) {
  return fs.inspectMounts();
}
