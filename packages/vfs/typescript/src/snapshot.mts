import { crc32 } from "node:zlib";
import type { Readable } from "node:stream";
import type { Entry, ZipFile } from "yauzl";
import { createRequire } from "node:module";
import { validateVolumePath } from "./volumes.mjs";
export type FileTree = Record<string, string | null>;

export const INLINE_LIMIT = 32 << 20;
// @types/yauzl still describes v2. The promise API in v3 always reads entries lazily.
type Reader = ZipFile & {
  eachEntry(): AsyncIterable<Entry>;
  openReadStreamPromise(entry: Entry): Promise<Readable>;
};
type ZipModule = {
  fromBufferPromise(
    data: Buffer,
    options: { strictFileNames: boolean },
  ): Promise<Reader>;
};

/** @internal Keep the optional ZIP reader out of the public declaration graph. */
export async function zipIndex(data: Uint8Array) {
  if (data.byteLength > 2 * INLINE_LIMIT) throw Error("Archive exceeds limit");
  // Load the optional CommonJS reader on demand. Node 22 can expose an
  // empty default export on the first dynamic import via a workspace link.
  let yauzl: ZipModule;
  try {
    yauzl = createRequire(import.meta.url)("yauzl") as ZipModule;
  } catch (error) {
    if (
      error instanceof Error &&
      (error as NodeJS.ErrnoException).code === "MODULE_NOT_FOUND" &&
      error.message.includes("'yauzl'")
    )
      throw Error(
        "Install this optional dependency with pnpm add yauzl@^3.4.0",
        { cause: error },
      );
    throw error;
  }
  const { fromBufferPromise } = yauzl;
  const tree: Record<string, Entry | null> = Object.create(null);
  let remaining = INLINE_LIMIT;
  const zip = await fromBufferPromise(
    Buffer.from(data.buffer, data.byteOffset, data.byteLength),
    {
      strictFileNames: true,
    },
  );
  let count = zip.entryCount;
  try {
    if (count > 4096) throw Error("Too many entries");
    for await (const entry of zip.eachEntry()) {
      const path = validateVolumePath(entry.fileName.replace(/\/$/, ""));
      const directory = entry.fileName.endsWith("/");
      const mode = entry.externalFileAttributes >>> 28;
      if (
        Object.hasOwn(tree, path) ||
        entry.isEncrypted() ||
        ![0, 8].includes(entry.compressionMethod) ||
        (mode && mode !== (directory ? 4 : 8)) ||
        (directory && entry.uncompressedSize)
      )
        throw Error("Invalid snapshot entry");
      if (entry.uncompressedSize > remaining)
        throw Error("Snapshot exceeds limit");
      if (directory) await readEntry(zip, entry, 0, 0);
      remaining -= entry.uncompressedSize;
      tree[path] = directory ? null : entry;
    }
    // Non-empty directories can be implicit in a ZIP.
    for (let path of Object.keys(tree)) {
      while (path.includes("/")) {
        path = path.slice(0, path.lastIndexOf("/"));
        if (Object.hasOwn(tree, path)) {
          if (tree[path] !== null) throw Error("File conflicts with directory");
          break;
        }
        if (++count > 4096) throw Error("Too many entries");
        tree[path] = null;
      }
    }
    return { zip, tree };
  } catch (error) {
    zip.close();
    throw error;
  }
}

/** @internal */
export async function readEntry(
  zip: Reader,
  entry: Entry,
  offset: number,
  length: number,
) {
  const data = Buffer.alloc(
    Math.max(0, Math.min(entry.uncompressedSize - offset, length)),
  );
  let position = 0,
    crc = 0;
  for await (const chunk of await zip.openReadStreamPromise(entry)) {
    const end = position + chunk.length;
    if (end > entry.uncompressedSize) throw Error("Invalid file size");
    crc = crc32(chunk, crc);
    const start = Math.max(offset, position),
      stop = Math.min(end, offset + data.length);
    if (start < stop)
      chunk.copy(data, start - offset, start - position, stop - position);
    position = end;
  }
  if (position !== entry.uncompressedSize || crc !== entry.crc32)
    throw Error("Invalid snapshot content");
  return data;
}

/** Validate all entries before asking any volume to commit a change. */
export async function unpack(data: Uint8Array): Promise<FileTree> {
  const { zip, tree } = await zipIndex(new Uint8Array(data));
  const result: FileTree = Object.create(null);
  try {
    for (const [path, entry] of Object.entries(tree)) {
      result[path] = entry
        ? (await readEntry(zip, entry, 0, entry.uncompressedSize)).toString(
            "base64",
          )
        : null;
    }
    return result;
  } finally {
    zip.close();
  }
}
