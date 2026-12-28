import { limitDefaults, type ResourceLimits } from "./limits.mjs";
import {
  DirectoryVolume as LocalDirectory,
  VirtualFileSystem as BaseFileSystem,
  type VolumeCommitOptions,
  type VolumeFileStat,
} from "best-vfs";
import {
  validateVolumePath,
  sha256Digest,
  VOLUME_MAX_BYTES,
  type VolumeMounts,
  type VolumeEntry,
  Volume,
  type VolumeCapability,
} from "best-vfs";
import { type SandboxPolicy, SandboxPermissions } from "./policy.mjs";
import type { BackendFileTree } from "./contracts.mjs";
import { type Transfer } from "./workspace.mjs";
import { InlineBudget } from "./staging.mjs";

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
    this.ensure();
    const done = this.activity?.();
    try {
      return await fn.apply(this, args);
    } finally {
      done?.();
    }
  };
}

/** Route logical paths to host volumes without allocating compute. Session views have fixed mounts. */
export class VirtualFileSystem extends BaseFileSystem {
  /** @internal */
  generation = 0;
  /** @internal */
  activity?: () => () => void;
  private guard?: () => void;
  constructor(
    mounts: VolumeMounts = {},
    permissions: Pick<SandboxPolicy, "denyRead" | "denyWrite"> = {},
  ) {
    const { denyRead, denyWrite } = new SandboxPermissions(permissions);
    super(mergeMounts(mounts), { denyRead, denyWrite });
  }
  /** @internal */
  ensure() {
    this.guard?.();
  }
  /** Add a top-level mount to a standalone view. Existing sessions retain their bindings. */
  override mount(target: string, source: Volume) {
    if (this.guard) throw Error("Session mounts are fixed");
    addMount(this.volumes, target, source);
    this.markMountChanged(target);
  }
  /** @internal */
  bindings(): VolumeMounts {
    this.ensure();
    return { ...this.volumes };
  }
  override unmount(target: string) {
    if (this.guard) throw Error("Session mounts are fixed");
    super.unmount(target);
  }
  /** @internal */
  inspectMounts() {
    this.ensure();
    return { mounts: this.bindings(), permissions: this.permissions };
  }
  /** @internal */
  detach() {
    // Only remove references from the session's own mount table.
    for (const path of Object.keys(this.volumes)) {
      delete this.volumes[path];
      this.markMountChanged(path);
    }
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
      this.markMountChanged(target);
      return;
    }
    const table = mergeMounts({ [target]: source });
    if (source.capabilities.writable || this.permissions.denies(target))
      throw Error("Expected an authorized read-only resource");
    validate({ ...this.volumes, ...table });
    Object.assign(this.volumes, table);
    this.markMountChanged(target);
  }
  /** Check both permissions and provider capabilities before returning a volume-relative path. */
  /** @internal */
  override resolve(path: string, op: VolumeCapability): [Volume, string] {
    this.ensure();
    return super.resolve(path, op);
  }
  /** @internal */
  canBatch(path: string) {
    return !this.permissions.denyRead.some((p) => p.startsWith(path + "/"));
  }
  /** @internal */
  override entries(
    path: string,
    charge?: (entry: VolumeEntry) => void,
    batch?: readonly VolumeEntry[],
  ) {
    return super.entries(path, charge, batch);
  }
  override async *iterDir(path: string): AsyncIterable<VolumeEntry> {
    this.ensure();
    for await (const entry of super.iterDir(path)) {
      this.ensure();
      yield entry;
    }
  }
  @tracked
  override async listDir(path: string, limit = 100000): Promise<VolumeEntry[]> {
    return super.listDir(path, limit);
  }
  @tracked
  override async readRange(path: string, offset: number, length: number) {
    return super.readRange(path, offset, length);
  }
  @tracked
  override async stat(path: string): Promise<VolumeFileStat> {
    // File browsing must not hash an entire local file on every range request.
    if (path !== "/" && parts(path)[1]) {
      const [volume, relative] = this.resolve(path, "read");
      if (volume instanceof LocalDirectory) return volume.stat(relative, false);
    }
    return super.stat(path);
  }
  /** Return file paths matching the glob. */
  @tracked
  override async find(
    path: string,
    glob = "**/*",
    pattern?: string,
    limit = 4096,
    signal?: AbortSignal,
  ) {
    return super.find(path, glob, pattern, limit, signal);
  }
  @tracked
  override async searchCandidates(
    path: string,
    glob = "**/*",
    pattern?: string,
    limit = 4096,
    signal?: AbortSignal,
  ) {
    return super.searchCandidates(path, glob, pattern, limit, signal);
  }
  @tracked
  override async download(path: string, maxBytes = VOLUME_MAX_BYTES) {
    return super.download(path, maxBytes);
  }
  @tracked
  override async upload(
    path: string,
    data: Uint8Array,
    { exclusive = false } = {},
  ) {
    return super.upload(path, data, { exclusive });
  }
  override async readFile(path: string) {
    return super.readFile(path);
  }
  override async writeFile(
    path: string,
    text: string,
    opts: { exclusive?: boolean } = {},
  ) {
    return super.writeFile(path, text, opts);
  }
  @tracked
  override async commit(
    path: string,
    data: Uint8Array,
    options: VolumeCommitOptions,
  ) {
    const version = await super.commit(path, data, options);
    this.generation++;
    return version;
  }
  @tracked
  override async mkdir(path: string) {
    await super.mkdir(path);
    this.generation++;
  }
  @tracked
  override async remove(path: string, directory = false) {
    await super.remove(path, directory);
    this.generation++;
  }
  @tracked
  override async rename(path: string, to: string) {
    await super.rename(path, to);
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
    const needsVersion = v.capabilities.write || v.capabilities.delete;
    const guard = this.pinMount(root);
    const visit = async (path: string) => {
      guard();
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
          guard();
          tree[rel] = key;
          if (needsVersion) versions.set(rel, version);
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
    if (!this.permissions.denies(root)) await visit(root);
    guard();
    return { tree, versions };
  }
  /** Build a ZIP of the visible files under one mount. */
  @tracked
  override async snapshot(mount: string) {
    return super.snapshot(mount);
  }
  /** Validate the staged diff before writing. Each commit is independent and failures can leave partial changes. */
  /** @internal */
  async publish(
    changes: Record<string, BackendFileTree>,
    snapshots: Map<string, Snapshot>,
    signal: AbortSignal,
    transfer?: Transfer,
    progress?: (path: string, op: string) => void,
    checkpoint?: Map<string, { op: string; version?: string }>,
  ) {
    return this.applyDiff(changes, snapshots, {
      check: () => {
        signal.throwIfAborted();
        this.ensure();
      },
      bytes: transfer
        ? (path) => transfer.received.get(path.slice(1)) ?? Buffer.alloc(0)
        : undefined,
      progress,
      checkpoint,
    });
  }

  /** Restore a validated ZIP to one mount. Existing contents require explicit replacement. */
  @tracked
  override async restore(
    data: Uint8Array,
    options: { mount: string; replace?: boolean },
  ) {
    try {
      await super.restore(data, options);
    } finally {
      this.generation++;
    }
  }
}
