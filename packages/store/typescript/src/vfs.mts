import {
  VolumeCapabilities,
  VolumeFileNotFoundError,
  VOLUME_MAX_BYTES,
  type VolumeReadOptions,
  type VolumeCommitOptions,
} from "best-vfs";
import { StreamVolume } from "best-vfs/extension";
import { BestStore, MissingPath, StoreConflict } from "./store.mjs";

type Options = {
  branch?: string;
  version?: string;
  writable?: boolean;
  createOnly?: boolean;
};
async function translate<T>(job: Promise<T>) {
  try {
    return await job;
  } catch (err) {
    if (err instanceof MissingPath)
      throw new VolumeFileNotFoundError(err.message);
    throw err;
  }
}
/** 只读分支、固定版本、可写工作区或只允许创建文件的专用卷。 */
export class VersionedVolume extends StreamVolume {
  private readonly branch: string;
  private readonly version?: string;
  constructor(
    private store: BestStore,
    {
      branch = "main",
      version,
      writable = false,
      createOnly = false,
    }: Options = {},
  ) {
    super();
    if (
      (writable && createOnly) ||
      (version !== undefined && (writable || createOnly))
    )
      throw Error("Incompatible volume mode");
    this.storagePaths = store.storagePaths;
    this.branch = branch;
    this.version = version;
    this.capabilities = writable
      ? VolumeCapabilities.readWrite()
      : new VolumeCapabilities({ create: createOnly });
  }
  override get syncOnly() {
    return this.capabilities.writable;
  }
  private async tip(
    action:
      | "read"
      | "create"
      | "write"
      | "delete"
      | "mkdir"
      | "rmdir"
      | "rename" = "read",
  ) {
    if (!this.capabilities[action]) throw Error("Permission denied");
    return this.version ?? this.store.head(this.branch);
  }
  override async listDir(path: string) {
    const entries = await translate(this.store.list(await this.tip(), path));
    return entries.map(({ size, ...item }) =>
      size === null ? item : { ...item, size },
    );
  }
  override async stat(path: string) {
    const { type, size, version } = await translate(
      this.store.stat(await this.tip(), path),
    );
    return { isDir: type === "directory", size: size ?? undefined, version };
  }
  override async read(
    path: string,
    { maxBytes }: VolumeReadOptions = { maxBytes: VOLUME_MAX_BYTES },
  ) {
    const tip = await this.tip(),
      { size } = await translate(this.store.stat(tip, path));
    if (size !== null && size > maxBytes)
      throw Error("File exceeds byte limit");
    return this.store.read(tip, path);
  }
  override async readRange(path: string, offset: number, length: number) {
    return translate(this.store.read(await this.tip(), path, offset, length));
  }
  private async match(tip: string, path: string, version: string | null) {
    let current = null;
    try {
      current = (await this.store.stat(tip, path)).version;
    } catch (err) {
      if (!(err instanceof MissingPath)) throw err;
    }
    if (version !== current) throw Error("Version conflict");
  }
  override async commit(
    path: string,
    content: Uint8Array,
    { version }: VolumeCommitOptions,
  ) {
    const tip = await this.tip(version === null ? "create" : "write");
    await this.match(tip, path, version);
    if (path.includes("/"))
      await translate(
        this.store.stat(tip, path.slice(0, path.lastIndexOf("/"))),
      );
    try {
      const next = await this.store.commit(this.branch, tip, {
        [path]: content,
      });
      return (await this.store.stat(next, path)).version;
    } catch (e) {
      if (e instanceof StoreConflict)
        throw Error("Version conflict", { cause: e });
      throw e;
    }
  }
  override async unlinkIfVersion(path: string, version: string) {
    const tip = await this.tip("delete");
    await this.match(tip, path, version);
    await this.store.commit(this.branch, tip, { [path]: null });
  }
  override async unlink(path: string) {
    await translate(
      this.store.commit(this.branch, await this.tip("delete"), {
        [path]: null,
      }),
    );
  }
  override async mkdir(path: string) {
    await translate(
      this.store.mkdir(this.branch, await this.tip("mkdir"), path),
    );
  }
  override async rmdir(path: string) {
    await translate(
      this.store.rmdir(this.branch, await this.tip("rmdir"), path),
    );
  }
  override async rename(source: string, target: string) {
    await translate(
      this.store.rename(this.branch, await this.tip("rename"), source, target),
    );
  }
}
