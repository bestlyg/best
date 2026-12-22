import { checkOptions } from "./options.mjs";
import { constants, realpathSync, statSync, promises as fs } from "node:fs";
import { join, resolve, dirname } from "node:path";
import { randomUUID } from "node:crypto";
import {
  Volume,
  type VolumeOptions,
  type VolumeEntry,
  type VolumeCommitOptions,
  type VolumeReadOptions,
  validateVolumePath,
  sha256Digest,
  VolumeFileNotFoundError,
  VOLUME_MAX_BYTES,
} from "./volumes.mjs";

/** Project a private host directory. Other processes must not replace its entries while in use. */
export class DirectoryVolume extends Volume {
  override get syncOnly(): boolean {
    return true;
  }

  readonly root: string;
  private writing = Promise.resolve();
  constructor(root: string, opts: VolumeOptions = {}) {
    super();
    checkOptions(opts, ["capabilities"]);
    this.root = realpathSync.native(resolve(root));
    if (!statSync(this.root).isDirectory() || dirname(this.root) === this.root)
      throw Error("Root mount denied");
    this.capabilities = opts.capabilities ?? this.capabilities;
  }
  private async path(path: string) {
    if ((await fs.realpath(this.root)) !== this.root)
      throw Error("Expected canonical directory");
    let p = this.root;
    for (const x of path ? validateVolumePath(path).split("/") : []) {
      if (
        process.platform === "win32" &&
        (/[<>:"|?*]|[. ]$/.test(x) ||
          /^(?:CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|(?:COM|LPT)[0-9¹²³])$/i.test(
            x.split(".")[0].trimEnd(),
          ))
      )
        throw Error("Invalid Windows path component");
      p = join(p, x);
      const st = await fs.lstat(p).catch((e) => {
        if (e.code !== "ENOENT") throw e;
      });
      if (st?.isSymbolicLink()) throw Error("Symlinks denied");
      if (st && process.platform === "win32" && (await fs.realpath(p)) !== p)
        throw Error("Unsupported Windows alias");
    }
    return p;
  }
  async listDir(path: string): Promise<VolumeEntry[]> {
    const entries: VolumeEntry[] = [];
    for await (const entry of this.iterDir(path)) entries.push(entry);
    return entries.sort((a, b) =>
      a.name < b.name ? -1 : a.name > b.name ? 1 : 0,
    );
  }
  override async *iterDir(path: string): AsyncIterable<VolumeEntry> {
    const dir = await this.path(path);
    for await (const { name } of await fs.opendir(dir)) {
      const info = await fs.lstat(join(dir, name));
      if (info.isDirectory()) yield { name, type: "directory" };
      else if (info.isFile()) yield { name, type: "file", size: info.size };
      else throw Error("Unsupported file type");
    }
  }
  override async stat(
    path: string,
    includeVersion = true,
  ): Promise<import("./volumes.mjs").VolumeFileStat> {
    const info = await fs.lstat(await this.path(path)).catch((e) => {
      if (e.code === "ENOENT") throw new VolumeFileNotFoundError(path);
      throw e;
    });
    if (info.isDirectory()) return { isDir: true };
    if (!info.isFile()) throw Error("Expected a regular file");
    if (
      !includeVersion ||
      !this.capabilities.write ||
      info.size > VOLUME_MAX_BYTES
    )
      return { size: info.size };
    return super.stat(path);
  }
  async read(
    path: string,
    { maxBytes }: VolumeReadOptions = { maxBytes: VOLUME_MAX_BYTES },
  ) {
    const p = await this.path(path);
    const stat = await fs.lstat(p).catch((e) => {
      if (e.code === "ENOENT") throw new VolumeFileNotFoundError(path);
      throw e;
    });
    if (!stat.isFile() || stat.size > maxBytes)
      throw Error("Invalid file or size");
    const f = await fs.open(
      p,
      constants.O_RDONLY | (constants.O_NOFOLLOW ?? 0),
    );
    try {
      const buf = Buffer.alloc(stat.size + 1);
      let size = 0;
      while (size < buf.length) {
        const n = (await f.read(buf, size, buf.length - size, null)).bytesRead;
        if (!n) break;
        size += n;
      }
      if (size > stat.size) throw Error("File changed");
      return new Uint8Array(buf.subarray(0, size));
    } finally {
      await f.close();
    }
  }
  override get rangeMode(): "whole" | "range" | "adaptive" {
    return this.read !== DirectoryVolume.prototype.read &&
      this.readRange === DirectoryVolume.prototype.readRange
      ? "whole"
      : "range";
  }
  override async readRange(path: string, offset: number, length: number) {
    if (
      !Number.isSafeInteger(offset) ||
      offset < 0 ||
      !Number.isSafeInteger(length) ||
      length < 0 ||
      length > VOLUME_MAX_BYTES ||
      !Number.isSafeInteger(offset + length)
    )
      throw RangeError("Invalid byte range");
    if (this.read !== DirectoryVolume.prototype.read)
      return super.readRange(path, offset, length);
    const p = await this.path(path);
    const stat = await fs.lstat(p).catch((e) => {
      if (e.code === "ENOENT") throw new VolumeFileNotFoundError(path);
      throw e;
    });
    if (!stat.isFile()) throw Error("Expected a regular file");
    const data = new Uint8Array(
      Math.max(0, Math.min(length, stat.size - offset)),
    );
    const f = await fs.open(
      p,
      constants.O_RDONLY | (constants.O_NOFOLLOW ?? 0),
    );
    try {
      let n = 0;
      while (n < data.length) {
        const count = (await f.read(data, n, data.length - n, offset + n))
          .bytesRead;
        if (!count) break;
        n += count;
      }
      return data.subarray(0, n);
    } finally {
      await f.close();
    }
  }
  override async commit(
    path: string,
    content: Uint8Array,
    { version }: VolumeCommitOptions,
  ) {
    if (
      !(version === null ? this.capabilities.create : this.capabilities.write)
    )
      throw Error("Permission denied");
    const job = this.writing.then(async () => {
      const p = await this.path(path),
        tmp = join(dirname(p), ".best-" + randomUUID());
      await fs.writeFile(tmp, content, { flag: "wx", mode: 0o600 });
      try {
        if (version === null) await fs.link(tmp, p);
        else {
          if ((await sha256Digest(await this.read(path))) !== version)
            throw Error("Version conflict");
          await fs.rename(tmp, p);
        }
      } finally {
        await fs.rm(tmp, { force: true });
      }
      return sha256Digest(content);
    });
    this.writing = job.then(
      () => {},
      () => {},
    );
    return job;
  }
  override async mkdir(path: string) {
    if (!this.capabilities.mkdir) throw Error("Permission denied");
    await fs.mkdir(await this.path(path));
  }
  override async rmdir(path: string) {
    if (!this.capabilities.rmdir) throw Error("Permission denied");
    await fs.rmdir(await this.path(path));
  }
  override async unlink(path: string) {
    if (!this.capabilities.delete) throw Error("Permission denied");
    await fs.unlink(await this.path(path));
  }
  override async rename(source: string, target: string) {
    if (!this.capabilities.rename) throw Error("Permission denied");
    await fs.link(await this.path(source), await this.path(target));
    await fs.unlink(await this.path(source));
  }
}
