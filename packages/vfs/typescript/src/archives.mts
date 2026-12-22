import { execFile } from "node:child_process";
import { realpathSync, statSync } from "node:fs";
import { dirname } from "node:path";
import { promisify } from "node:util";
import { INLINE_LIMIT, zipIndex, readEntry } from "./snapshot.mjs";
import { FileIndex, StreamVolume } from "./views.mjs";
import {
  VOLUME_MAX_BYTES,
  type VolumeEntry,
  type VolumeReadOptions,
  type VolumeFileStat,
} from "./volumes.mjs";

export abstract class IndexedVolume extends StreamVolume {
  protected abstract index(): Promise<FileIndex>;
  override async *iterDir(path: string): AsyncIterable<VolumeEntry> {
    yield* (await this.index()).children(path);
  }
  override async stat(path: string): Promise<VolumeFileStat> {
    const index = await this.index();
    if (index.isDirectory(path)) return { isDir: true };
    const { size, version } = index.file(path);
    return { size, version };
  }
}
/** Read a validated ZIP in memory without extracting paths on the host. */
export class ArchiveVolume extends IndexedVolume {
  private data: Uint8Array;
  private archive!: Awaited<ReturnType<typeof zipIndex>>;
  private ready?: Promise<FileIndex>;
  constructor(data: Uint8Array) {
    super();
    if (!(data instanceof Uint8Array) || data.byteLength > 2 * INLINE_LIMIT)
      throw Error("Expected a bounded ZIP");
    this.data = new Uint8Array(data);
  }
  protected override index() {
    return (this.ready ??= this.load());
  }
  private async load() {
    const archive = await zipIndex(this.data);
    const index = new FileIndex();
    for (const [path, entry] of Object.entries(archive.tree))
      index.add(path, entry === null, entry?.uncompressedSize);
    this.archive = archive;
    return index;
  }
  async read(
    path: string,
    { maxBytes }: VolumeReadOptions = { maxBytes: VOLUME_MAX_BYTES },
  ) {
    const { size } = (await this.index()).file(path);
    if (size! > maxBytes) throw Error("File exceeds limit");
    return this.readRange(path, 0, size!);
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
    (await this.index()).file(path);
    const data = await readEntry(
      this.archive.zip,
      this.archive.tree[path]!,
      offset,
      length,
    );
    return new Uint8Array(data.buffer, data.byteOffset, data.length);
  }
}
/** Read tracked regular files from a trusted local Git commit, never the working tree. */
export class GitVolume extends IndexedVolume {
  private repository: string;
  private commitId: string;
  private ready?: Promise<FileIndex>;
  constructor(repository: string, commitId: string) {
    super();
    this.repository = realpathSync(repository);
    this.storagePaths = [this.repository];
    if (
      !statSync(this.repository).isDirectory() ||
      !/^[a-f0-9]{40}(?:[a-f0-9]{24})?$/.test(commitId)
    )
      throw Error("Expected a local repository and full commit ID");
    this.commitId = commitId;
  }
  private async git(limit: number, ...args: string[]) {
    const env = Object.fromEntries(
      Object.entries(process.env).filter(([key]) => !key.startsWith("GIT_")),
    );
    Object.assign(env, {
      GIT_NO_LAZY_FETCH: "1",
      GIT_NO_REPLACE_OBJECTS: "1",
      GIT_TERMINAL_PROMPT: "0",
      GIT_CEILING_DIRECTORIES: dirname(this.repository),
    });
    try {
      const { stdout } = await promisify(execFile)(
        "git",
        ["-C", this.repository, "-c", "protocol.allow=never", ...args],
        {
          env,
          encoding: "buffer",
          timeout: 30000,
          maxBuffer: Math.max(limit, 1),
          windowsHide: true,
        },
      );
      return stdout;
    } catch {
      throw Error("Cannot read local Git object or output exceeds limit");
    }
  }
  protected override index() {
    return (this.ready ??= this.load());
  }
  private async load() {
    if (
      (await this.git(128, "cat-file", "-t", this.commitId))
        .toString()
        .trim() !== "commit"
    )
      throw Error("Expected a commit");
    const data = await this.git(
      4 << 20,
      "ls-tree",
      "-rlz",
      "--full-tree",
      this.commitId,
    );
    const index = new FileIndex();
    for (const row of new TextDecoder("utf-8", { fatal: true })
      .decode(data)
      .split("\0")) {
      if (!row) continue;
      const tab = row.indexOf("\t");
      const [mode, kind, id, size] = row.slice(0, tab).split(/\s+/);
      if (kind === "blob" && (mode === "100644" || mode === "100755"))
        index.add(row.slice(tab + 1), false, Number(size), id);
    }
    return index;
  }
  async read(
    path: string,
    { maxBytes }: VolumeReadOptions = { maxBytes: VOLUME_MAX_BYTES },
  ) {
    const info = await this.stat(path);
    if (info.size! > Math.min(maxBytes, VOLUME_MAX_BYTES))
      throw Error("File exceeds limit");
    const data = await this.git(info.size!, "cat-file", "blob", info.version!);
    if (data.length !== info.size) throw Error("Invalid Git blob length");
    return new Uint8Array(data);
  }
}
