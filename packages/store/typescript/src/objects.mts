import { mkdirSync, realpathSync } from "node:fs";
import { createHash, randomUUID } from "node:crypto";
import { mkdir, open, readFile, readdir, rename, rm } from "node:fs/promises";
import { resolve, join, dirname } from "node:path";
import { deflateSync, inflateSync } from "node:zlib";

export function digest(data: Uint8Array) {
  return createHash("sha256").update(data).digest("hex");
}
export const validKey = (s: string) => /^[a-f0-9]{64}$/.test(s);
export const encode = (tag: string, value: unknown) =>
  Buffer.from(tag + JSON.stringify(value));
const gear = Array.from({ length: 256 }, (_, i) =>
  createHash("sha256")
    .update(Buffer.from([i]))
    .digest()
    .readUInt32BE(),
);
export function* split(data: Uint8Array) {
  let state = 0,
    start = 0;
  for (let i = 0; i < data.length; i++) {
    state = ((state << 1) + gear[data[i]]) >>> 0;
    const size = i + 1 - start;
    if (size >= 65536 || (size >= 8192 && (state & 16383) === 0)) {
      yield data.subarray(start, i + 1);
      start = i + 1;
      state = 0;
    }
  }
  if (start < data.length) yield data.subarray(start);
}
export function pack(
  raw: Buffer,
  prior?: { key: string; old: Buffer },
): [Buffer, string | null] {
  const zipped = deflateSync(raw, { level: 3 });
  const full =
    zipped.length < raw.length
      ? Buffer.concat([Buffer.from("z"), zipped])
      : Buffer.concat([Buffer.from("r"), raw]);
  if (!prior) return [full, null];
  const { key, old } = prior;
  let prefix = 0,
    suffix = 0;
  const common = Math.min(raw.length, old.length);
  while (prefix < common && raw[prefix] === old[prefix]) prefix++;
  while (
    suffix < common - prefix &&
    raw.at(-suffix - 1) === old.at(-suffix - 1)
  )
    suffix++;
  const header = Buffer.alloc(8);
  header.writeUInt32BE(prefix);
  header.writeUInt32BE(suffix, 4);
  const delta = Buffer.concat([
    header,
    deflateSync(raw.subarray(prefix, raw.length - suffix), { level: 3 }),
  ]);
  return delta.length + 64 < full.length ? [delta, key] : [full, null];
}
export function unpack(data: Buffer, old?: Buffer): Buffer {
  if (!old) {
    if (data[0] === 114) return data.subarray(1);
    if (data[0] === 122) return inflateSync(data.subarray(1));
    throw Error("Unknown representation");
  }
  const left = data.readUInt32BE(),
    right = data.readUInt32BE(4);
  if (left + right > old.length) throw Error("Invalid delta");
  return Buffer.concat([
    old.subarray(0, left),
    inflateSync(data.subarray(8)),
    old.subarray(old.length - right),
  ]);
}
export function links(raw: Buffer): string[] {
  const tag = raw.toString("ascii", 0, 1);
  if (tag === "B") return [];
  const fields = JSON.parse(raw.subarray(1).toString());
  if (tag === "C") return [fields[0], ...fields[1]];
  if (tag === "T") return fields.map((e: string[]) => e[2]);
  if (tag === "F") return fields[1].map((e: string[]) => e[0]);
  throw Error("Unknown object");
}

/** 本机独占目录中的不可变块。 */
export class DiskBlobs {
  /** @internal */
  readonly root: string;
  constructor(path: string) {
    mkdirSync(resolve(path), { recursive: true, mode: 0o700 });
    this.root = realpathSync.native(resolve(path));
  }
  private path(key: string, directory = false) {
    if (
      !(directory ? /^[a-f0-9]{32}\/$/ : /^[a-f0-9]{32}\/[a-f0-9]{64}$/).test(
        key,
      )
    )
      throw Error("Invalid blob path");
    return join(this.root, key);
  }
  async read(key: string) {
    return readFile(this.path(key));
  }
  async write(key: string, data: Uint8Array) {
    const path = this.path(key),
      dir = dirname(path),
      tmp = join(dir, randomUUID());
    await mkdir(dir, { recursive: true, mode: 0o700 });
    const handle = await open(tmp, "wx", 0o600);
    try {
      try {
        await handle.writeFile(data);
        await handle.sync();
      } finally {
        await handle.close();
      }
      await rename(tmp, path);
      if (process.platform !== "win32") {
        const folder = await open(dir, "r");
        try {
          await folder.sync();
        } finally {
          await folder.close();
        }
      }
    } finally {
      await rm(tmp, { force: true });
    }
  }
  async *keys(prefix: string) {
    let names: string[];
    try {
      names = await readdir(this.path(prefix, true));
    } catch (e) {
      if ((e as NodeJS.ErrnoException).code === "ENOENT") return;
      throw e;
    }
    for (const name of names) if (validKey(name)) yield prefix + name;
  }
  async delete(key: string) {
    await rm(this.path(key), { force: true });
  }
}
type Location = { Bucket: string; Key: string };
type S3Client = {
  getObject(
    input: Location,
  ): Promise<{ Body?: { transformToByteArray(): Promise<Uint8Array> } }>;
  putObject(input: Location & { Body: Uint8Array }): Promise<unknown>;
  listObjectsV2(input: {
    Bucket: string;
    Prefix: string;
    ContinuationToken?: string;
  }): Promise<{
    Contents?: { Key?: string }[];
    IsTruncated?: boolean;
    NextContinuationToken?: string;
  }>;
  deleteObject(input: Location): Promise<unknown>;
};
/** 接收宿主创建的 AWS SDK v3 S3 聚合客户端。 */
export class S3Blobs {
  constructor(
    private client: S3Client,
    private bucket: string,
  ) {}
  async read(key: string) {
    const { Body } = await this.client.getObject({
      Bucket: this.bucket,
      Key: key,
    });
    if (!Body) throw Error("Missing body");
    return Buffer.from(await Body.transformToByteArray());
  }
  async write(key: string, data: Uint8Array) {
    await this.client.putObject({ Bucket: this.bucket, Key: key, Body: data });
  }
  async *keys(prefix: string): AsyncGenerator<string> {
    let token: string | undefined;
    for (;;) {
      const page = await this.client.listObjectsV2({
        Bucket: this.bucket,
        Prefix: prefix,
        ContinuationToken: token,
      });
      for (const item of page.Contents ?? []) if (item.Key) yield item.Key;
      if (!page.IsTruncated) return;
      token = page.NextContinuationToken;
      if (!token) throw Error("Missing S3 continuation token");
    }
  }
  async delete(key: string) {
    await this.client.deleteObject({ Bucket: this.bucket, Key: key });
  }
}
