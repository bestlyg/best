import { createHash, randomUUID } from "node:crypto";
import { constants } from "node:fs";
import { open, realpath } from "node:fs/promises";
import { dirname, join, relative } from "node:path";
import { z } from "zod";
import type { World } from "./host.js";
import { search } from "./search.js";

const prefix = "/dsh-runtime/spill/";
const location = " Full formatted result stored at: ";
const suffix =
  ". Use read with offset/limit, or grep this path to search within it.)";
const readArgs = z.strictObject({
  file_path: z.string(),
  offset: z.int().positive().default(1),
  limit: z.int().positive().default(2000),
});
type Block = { type: string; text?: string };
type Receipt = {
  file: string;
  root: string;
  hash: string;
  bytes: number;
  owner: string;
  instance: string;
};

// Keep only bounded receipts. A model-supplied path is never resolved on the host.
// The local spill backend must have saved exactly the accepted text. A changed
// file, a different session, a new guest, and non-text results all fail closed.
export class GuestSpills {
  private entries = new Map<string, Receipt>();
  clear(owner: string) {
    for (const [key, r] of this.entries)
      if (r.owner === owner) this.entries.delete(key);
  }
  publish(
    owner: string,
    w: World,
    root: string,
    tool: string,
    original: readonly Block[],
    retained: string,
  ) {
    const at = retained.lastIndexOf(location);
    if (at < 0 || !retained.endsWith(suffix) || !root) return retained;
    const file = retained.slice(at + location.length, -suffix.length);
    const session =
      "session-" +
      createHash("sha256").update(owner).digest("hex").slice(0, 12);
    if (dirname(file) !== join(root, session) || !/^[\w.-]+$/.test(tool))
      return retained;
    const name = file.slice(dirname(file).length + 1);
    if (!/^[0-9a-f]{12}-/.test(name) || name.slice(13) !== tool + ".txt")
      return retained;
    const budget = Math.min(
      8 << 20,
      w.session.scope.limits.syncInputBytes ?? Infinity,
    );
    const hash = createHash("sha256");
    let bytes = 0;
    for (const block of original) {
      if (block.type !== "text" || block.text === undefined) return retained;
      bytes += Buffer.byteLength(block.text);
      if (bytes > budget)
        return (
          retained.slice(0, at) +
          " Result exceeds the guest retrieval budget. Request a smaller result.)"
        );
      hash.update(block.text);
    }
    const path = prefix + randomUUID() + ".txt";
    if (this.entries.size >= 512)
      this.entries.delete(this.entries.keys().next().value!);
    this.entries.set(path, {
      file,
      root,
      hash: hash.digest("hex"),
      bytes,
      owner,
      instance: w.stats.id,
    });
    return retained.slice(0, at) + location + path + suffix;
  }
  handle(
    owner: string,
    w: World,
    tool: string,
    input: unknown,
    signal?: AbortSignal,
  ) {
    const args = input as Record<string, unknown> | undefined;
    const path =
      tool === "read"
        ? args?.file_path
        : tool === "grep"
          ? args?.path
          : undefined;
    if (typeof path !== "string" || !path.startsWith(prefix)) return;
    return this.retrieve(owner, w, path, tool, input, signal);
  }
  private async retrieve(
    owner: string,
    w: World,
    path: string,
    tool: string,
    input: unknown,
    signal?: AbortSignal,
  ) {
    const receipt = this.entries.get(path);
    const invalid = () => Error("此工具结果已失效或不属于当前会话");
    if (
      !receipt ||
      receipt.owner !== owner ||
      receipt.instance !== w.stats.id ||
      w.failed
    )
      throw invalid();
    signal?.throwIfAborted();
    const data = await verified(receipt).catch(() => {
      throw invalid();
    });
    signal?.throwIfAborted();
    if (this.entries.get(path) !== receipt || w.failed) throw invalid();
    if (tool === "grep") return search(w, tool, input, signal, { path, data });
    const { offset, limit } = readArgs.parse(input);
    const lines = [];
    let totalLines = 0,
      left = Math.min(64 << 10, w.session.scope.limits.outputBytes ?? Infinity);
    for (let start = 0; start < data.length;) {
      const newline = data.indexOf(10, start);
      const end = newline < 0 ? data.length : newline;
      totalLines++;
      if (
        totalLines >= offset &&
        lines.length < Math.min(limit, 2000) &&
        left > 0
      ) {
        const stop = Math.min(end, start + left, start + 8192);
        const text =
          data.toString("utf8", start, stop).replace(/\r$/, "") +
          (stop < end ? "… [truncated]" : "");
        lines.push({ number: totalLines, text });
        left -= Buffer.byteLength(text) + 16;
      }
      start = end + 1;
    }
    if (offset > Math.max(1, totalLines)) throw Error("offset 超出文件范围");
    return { path, offset, lines, totalLines };
  }
}
async function verified(r: Receipt) {
  const root = await realpath(r.root);
  if ((await realpath(r.file)) !== join(root, relative(r.root, r.file)))
    throw Error("realpath");
  const fd = await open(
    r.file,
    constants.O_RDONLY | constants.O_NOFOLLOW | constants.O_NONBLOCK,
  );
  try {
    const stat = await fd.stat();
    if (
      !stat.isFile() ||
      stat.nlink !== 1 ||
      stat.size !== r.bytes ||
      (process.platform !== "win32" &&
        ((stat.mode & 0o077) !== 0 || stat.uid !== process.getuid?.()))
    )
      throw Error("Invalid spill file");
    const data = Buffer.alloc(r.bytes);
    let offset = 0;
    while (offset < data.length) {
      const { bytesRead } = await fd.read(data, offset, data.length - offset);
      if (!bytesRead) throw Error("read");
      offset += bytesRead;
    }
    if (createHash("sha256").update(data).digest("hex") !== r.hash)
      throw Error("hash");
    return data;
  } finally {
    await fd.close();
  }
}
