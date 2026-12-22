import { checkOptions } from "./options.mjs";
import { source, StreamVolume, reader, children } from "./views.mjs";
import {
  Volume,
  VolumeCapabilities,
  MemoryVolume,
  VolumeFileNotFoundError,
  validateVolumePath,
  type VolumeEntry,
  type VolumeFileStat,
  type VolumeReadOptions,
  type VolumeCommitOptions,
  type VolumeCapability,
} from "./volumes.mjs";

export type UnionConflict = "error" | "first" | "last";
export type UnionVolumeOptions = {
  conflict?: UnionConflict;
  writeTarget?: string;
  maxEntries?: number;
};
type Group = { entry: VolumeEntry; names: string[] };

/** Equal directories merge. Writes require an explicit source name. */
export class UnionVolume extends StreamVolume {
  override get syncOnly(): boolean {
    return true;
  }

  private readonly layers = new Map<string, Volume>();
  private readonly order: string[];
  private readonly strict: boolean;
  private readonly limit: number;
  private readonly target?: string;
  constructor(
    sources: Readonly<Record<string, Volume>>,
    options: UnionVolumeOptions = {},
  ) {
    super();
    checkOptions(options, ["conflict", "writeTarget", "maxEntries"]);
    const { conflict = "error", writeTarget, maxEntries = 100000 } = options;
    if (
      !sources ||
      ![Object.prototype, null].includes(Object.getPrototypeOf(sources)) ||
      !Object.keys(sources).length ||
      !["error", "first", "last"].includes(conflict)
    )
      throw Error("Expected named sources and a valid conflict policy");
    if (
      !Number.isSafeInteger(maxEntries) ||
      maxEntries < 1 ||
      maxEntries > 1000000
    )
      throw Error("Invalid union scan limit");
    for (const [name, v] of Object.entries(sources)) {
      if (
        /[/:]/.test(validateVolumePath(name)) ||
        /^\p{Decimal_Number}+$/u.test(name)
      )
        throw Error("Expected a non-numeric source name without / or :");
      this.layers.set(name, source(v));
    }
    this.sources = [...this.layers.values()];
    this.order = [...this.layers.keys()];
    if (conflict === "last") this.order.reverse();
    this.strict = conflict === "error";
    this.limit = maxEntries;
    this.target = writeTarget;
    if (writeTarget !== undefined) {
      const caps = this.layers.get(writeTarget)?.capabilities;
      if (!caps) throw Error("Unknown write target");
      if (!(
        caps.write ||
        caps.create ||
        caps.delete ||
        caps.mkdir ||
        caps.rmdir
      ))
        throw Error("Write target is read-only");
      this.capabilities = new VolumeCapabilities({ ...caps, rename: false });
    }
  }
  private async scan(parent: string, layers: string[], only?: string) {
    const groups = new Map<string, Group>();
    let remaining = this.limit;
    for (const name of layers) {
      const layer = this.layers.get(name)!;
      const direct = only !== undefined && layer.constructor === MemoryVolume;
      const child = direct
        ? (layer as MemoryVolume).lookup(parent, only)
        : undefined;
      const entries = direct ? (child ? [child] : []) : children(layer, parent);
      for await (const entry of entries) {
        if (--remaining < 0) throw Error("Union scan limit exceeded");
        if (
          validateVolumePath(entry.name).includes("/") ||
          !["file", "directory"].includes(entry.type)
        )
          throw Error("Invalid directory entry");
        if (only !== undefined && entry.name !== only) continue;
        const group = groups.get(entry.name);
        if (!group) groups.set(entry.name, { entry, names: [name] });
        else {
          if (
            group.names.at(-1) === name ||
            entry.type !== group.entry.type ||
            (this.strict && entry.type === "file")
          )
            throw Error("Union conflict at " + parent + "/" + entry.name);
          group.names.push(name);
        }
        if (only !== undefined) break;
      }
    }
    return groups;
  }
  private async lookup(
    path: string,
    missing = false,
  ): Promise<Group | undefined> {
    let layers = this.order,
      parent = "";
    const parts = validateVolumePath(path).split("/");
    for (const [i, part] of parts.entries()) {
      const group = (await this.scan(parent, layers, part)).get(part);
      if (!group) {
        if (missing && i === parts.length - 1) return;
        throw new VolumeFileNotFoundError(path);
      }
      if (i === parts.length - 1) return group;
      if (group.entry.type !== "directory") throw Error("Expected a directory");
      layers = group.names;
      parent = parent ? parent + "/" + part : part;
    }
  }
  /** Contributors in precedence order, including shadowed files. */
  async origins(path: string): Promise<readonly string[]> {
    return path ? (await this.lookup(path))!.names : [...this.order];
  }
  override async *iterDir(path: string): AsyncIterable<VolumeEntry> {
    let layers = this.order;
    if (path) {
      const { entry, names } = (await this.lookup(path))!;
      if (entry.type !== "directory") throw Error("Expected a directory");
      layers = names;
    }
    for (const { entry, names } of (await this.scan(path, layers)).values()) {
      yield entry.version === undefined
        ? entry
        : {
            ...entry,
            version:
              entry.type === "file"
                ? names[0] + ":" + entry.version
                : undefined,
          };
    }
  }
  private async file(path: string) {
    const { entry, names } = (await this.lookup(path))!;
    if (entry.type !== "file") throw Error("Expected a file");
    return this.layers.get(names[0])!;
  }
  override async stat(path: string): Promise<VolumeFileStat> {
    const { entry, names } = (await this.lookup(path))!;
    if (entry.type === "directory") return { isDir: true };
    const info = await this.layers.get(names[0])!.stat(path);
    return info.version === undefined
      ? info
      : { ...info, version: names[0] + ":" + info.version };
  }
  override async read(path: string, options: VolumeReadOptions) {
    return (await this.file(path)).read(path, options);
  }
  override async readRange(path: string, offset: number, length: number) {
    const [v, p] = reader(await this.file(path), path);
    if (v.rangeMode === "whole")
      return (await v.read(p, { maxBytes: 8 << 20 })).slice(
        offset,
        offset + length,
      );
    return v.readRange(p, offset, length);
  }
  private async writable(path: string, op: VolumeCapability, create = false) {
    if (!this.target || !this.capabilities[op])
      throw Error("Permission denied");
    const group = await this.lookup(path, create);
    if (create && group) throw Error("File exists");
    if (
      group &&
      (group.names[0] !== this.target ||
        (["delete", "rmdir"].includes(op) && group.names.length > 1))
    )
      throw Error("Cannot change another source or reveal a hidden file");
    return this.layers.get(this.target)!;
  }
  override async commit(
    path: string,
    content: Uint8Array,
    { version }: VolumeCommitOptions,
  ) {
    const v = await this.writable(
      path,
      version === null ? "create" : "write",
      version === null,
    );
    const prefix = this.target + ":";
    if (version !== null && !version.startsWith(prefix))
      throw Error("Version conflict");
    const token = await v.commit(path, content, {
      version: version === null ? null : version.slice(prefix.length),
    });
    return prefix + token;
  }
  override async mkdir(path: string) {
    await (await this.writable(path, "mkdir", true)).mkdir(path);
  }
  override async rmdir(path: string) {
    await (await this.writable(path, "rmdir")).rmdir(path);
  }
  override async unlink(path: string) {
    await (await this.writable(path, "delete")).unlink(path);
  }
}
