import { crc32 } from "node:zlib";
import type { Readable } from "node:stream";
import yauzl, { type Entry, type ZipFile } from "yauzl";
import { validateVolumePath } from "./volumes.mjs";
import type { BackendFileTree } from "./contracts.mjs";

export const INLINE_LIMIT = 32 << 20;
// @types/yauzl still describes v2. The promise API in v3 always reads entries lazily.
type Reader = ZipFile & {
  eachEntry(): AsyncIterable<Entry>;
  openReadStreamPromise(entry: Entry): Promise<Readable>;
};
const { fromBufferPromise } = yauzl as typeof yauzl & {
  fromBufferPromise(
    data: Buffer,
    options: { strictFileNames: boolean },
  ): Promise<Reader>;
};

/** Validate all entries in memory before asking any volume to commit a change. */
export async function unpack(data: Uint8Array): Promise<BackendFileTree> {
  if (data.byteLength > 2 * INLINE_LIMIT) throw Error("Archive exceeds limit");
  const tree: BackendFileTree = Object.create(null);
  let remaining = INLINE_LIMIT;
  const zip = await fromBufferPromise(Buffer.from(data), {
    strictFileNames: true,
  });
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
        throw Error("Invalid workspace entry");
      if (entry.uncompressedSize > remaining)
        throw Error("Workspace exceeds limit");
      const chunks: Buffer[] = [];
      let length = 0;
      for await (const chunk of await zip.openReadStreamPromise(entry)) {
        length += chunk.length;
        if (length > entry.uncompressedSize) throw Error("Invalid file size");
        chunks.push(chunk);
      }
      const content = Buffer.concat(chunks);
      if (length !== entry.uncompressedSize || crc32(content) !== entry.crc32)
        throw Error("Invalid workspace content");
      remaining -= length;
      tree[path] = directory ? null : content.toString("base64");
    }
  } finally {
    zip.close();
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
  return tree;
}
