// Self-contained Node execution worker. The compiled module can also run on a Linux guest.
import { isMainThread } from "node:worker_threads";
import { createRequire } from "node:module";
import * as fs from "node:fs";
import { spawn, execFileSync, execFile } from "node:child_process";
import { promisify } from "node:util";
import { createHash, randomBytes } from "node:crypto";
import { join, dirname, basename, isAbsolute } from "node:path";
import { tmpdir, homedir } from "node:os";
import { createInterface } from "node:readline";
import { createServer } from "node:net";
import { once } from "node:events";
import type {
  BackendFrame,
  BackendFileTree,
  BackendReply,
} from "./contracts.mjs";
import type { ResourceLimits } from "./limits.mjs";

type Config = BackendFrame & {
  backend: string;
  image?: string;
  python?: string;
  runtimePaths?: string[];
};
const MiB = 1 << 20,
  mac = process.platform === "darwin",
  dockerSession = process.argv.includes("--docker-session");
if (import.meta.main && process.argv[2] === "--fuse") {
  fuseService(process.argv[3], process.argv[4], JSON.parse(process.argv[5]));
  process.exit(0);
}
const windows = process.platform === "win32";
// The execution module is also deployed as a single file in Linux guests.
function checkNativeBinding() {
  try {
    createRequire(import.meta.url).resolve("koffi");
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code !== "MODULE_NOT_FOUND")
      throw error;
    throw Error(
      "Install the native binding in the execution environment with pnpm add koffi@^3.5.0",
      { cause: error },
    );
  }
}
if (windows) checkNativeBinding();
// WinFsp imports fuseService from this module inside its own worker. Avoid a
// circular initialization there, but still validate files in application workers.
const win = windows && isMainThread ? await import("./windows.mjs") : undefined;
async function fileChecks() {
  return windows ? (win ?? (await import("./windows.mjs"))) : undefined;
}
let lines: AsyncIterator<string>;
const controller = new AbortController();
const signal = controller.signal;
const asyncExec = promisify(execFile);
function check(ok: unknown, message = "Invalid execution request"): asserts ok {
  if (!ok) throw Error(message);
}
function send(data: unknown) {
  process.stdout.write(JSON.stringify(data) + "\n");
}
let queue = Promise.resolve();
function serialize<T>(call: () => Promise<T>) {
  const task = queue.then(call);
  queue = task.then(
    () => {},
    () => {},
  );
  return task;
}
async function request(op: string, args: object = {}) {
  signal.throwIfAborted();
  send({ op, ...args });
  const { value, done } = await lines.next();
  check(!done && value.length <= 4 * MiB, "Callback interrupted");
  const msg = JSON.parse(value);
  check(Object.hasOwn(msg, "value"), "Callback failed");
  return msg.value;
}
const callback = (op: string, args: object) =>
  serialize(() => request(op, args));
function relative(p: string) {
  check(
    p
      .split("/")
      .every(
        (s) =>
          s &&
          !s.includes("\0") &&
          s !== "." &&
          s !== ".." &&
          !s.includes("\\"),
      ),
  );
  return p;
}
const hash = (d: Buffer | string) =>
  createHash("sha256").update(d).digest("hex");
function privateDir(path: string) {
  try {
    fs.mkdirSync(path, { mode: 0o700 });
  } catch (e: any) {
    if (e.code !== "EEXIST") throw e;
  }
  if (win) {
    win.safe(path);
    return path;
  }
  const st = fs.lstatSync(path);
  check(
    st.isDirectory() && !(st.mode & 0o077) && st.uid === process.geteuid!(),
    "Unsafe temporary directory",
  );
  return path;
}
function mark(p: string) {
  fs.writeFileSync(p, "");
}
function tempRoot(docker: boolean) {
  if (mac && docker)
    return privateDir(
      join(homedir(), "Library", "Caches", "best-sandbox-docker"),
    );
  if (win)
    return privateDir(join(fs.realpathSync(tmpdir()), "best-sandbox-private"));
  const base = privateDir(
    join(fs.realpathSync(tmpdir()), "best-sandbox-" + process.geteuid!()),
  );
  const scan = join(base, ".last-scan");
  if (!fs.existsSync(scan) || Date.now() - fs.statSync(scan).mtimeMs > 600000) {
    mark(scan);
    for (const name of fs.readdirSync(base)) {
      if (!/^(best-work-[a-zA-Z0-9_-]+|bs-[a-zA-Z0-9_-]+)$/.test(name))
        continue;
      const p = join(base, name);
      try {
        const st = fs.lstatSync(p);
        if (
          !st.isDirectory() ||
          Date.now() - fs.lstatSync(join(p, ".execution-lease")).mtimeMs <=
            86400000
        )
          continue;
        const view = join(p, "view");
        if (
          fs.existsSync(view) &&
          fs
            .readdirSync(view)
            .some((n) => fs.lstatSync(join(view, n)).dev !== st.dev)
        )
          continue;
        fs.rmSync(p, { recursive: true });
      } catch {}
    }
  }
  return base;
}
function prune(cache: string, mounts: BackendFrame["mounts"]) {
  // Retain a cached body while any synchronized mount references it.
  const keys = new Set(
    Object.values(mounts).flatMap((m) =>
      m.mode === "sync" ? Object.values(m.files) : [],
    ),
  );
  for (const key of fs.readdirSync(cache))
    if (!key.startsWith(".") && !keys.has(key)) fs.unlinkSync(join(cache, key));
}
export async function stage(
  root: string,
  files: BackendFileTree,
  limits: ResourceLimits,
  cache?: string,
  enforceInputLimits = false,
) {
  const checks = await fileChecks();
  checks?.safe(root);
  check(
    fs.lstatSync(root).isDirectory(),
    "Expected an empty staging directory",
  );
  const folder = await fs.promises.opendir(root);
  try {
    check(
      (await folder.read()) === null,
      "Expected an empty staging directory",
    );
  } finally {
    await folder.close();
  }
  let remaining = cache ? (limits.workspaceBytes ?? 256 * MiB) : 32 * MiB;
  if (enforceInputLimits) {
    remaining = Math.min(remaining, limits.workspaceBytes ?? remaining);
    const seen = new Set<string>();
    for (const rel of Object.keys(files)) {
      let prefix = "";
      for (const part of relative(rel).split("/")) {
        prefix += "/" + part;
        seen.add(prefix);
        check(seen.size <= (limits.files ?? 4096), "File count limit exceeded");
      }
    }
  }
  check(
    Object.keys(files).length <= (limits.files ?? 4096),
    "File count limit exceeded",
  );
  for (const [path, value] of Object.entries(files)) {
    const dest = join(root, relative(path));
    if (checks) for (const name of path.split("/")) checks.component(name);
    fs.mkdirSync(dirname(dest), { recursive: true });
    if (value === null) {
      fs.mkdirSync(dest, { recursive: true });
      continue;
    }
    if (!cache) {
      const maxFile = enforceInputLimits
        ? Math.min(remaining, limits.fileBytes ?? remaining)
        : remaining;
      check(
        typeof value === "string" && value.length <= 4 * Math.ceil(maxFile / 3),
        "Staged file limit exceeded",
      );
      const data = Buffer.from(value, "base64");
      check(data.length <= maxFile, "Staged file limit exceeded");
      if (enforceInputLimits)
        check(data.toString("base64") === value, "Invalid Base64 file");
      remaining -= data.length;
      fs.writeFileSync(dest, data, { flag: "wx" });
      continue;
    }
    check(/^\d{1,9}-[a-f0-9]{64}$/.test(value));
    const size = Number(value.split("-")[0]);
    check(
      size <= Math.min(remaining, 64 * MiB, limits.fileBytes ?? 64 * MiB),
      "Workspace limit exceeded",
    );
    remaining -= size;
    const blob = join(cache, value);
    if (!fs.existsSync(blob)) {
      const temp = join(cache, ".part-" + randomBytes(8).toString("hex"));
      fs.writeFileSync(temp, "", { flag: "wx" });
      try {
        for (let offset = 0; offset < size; offset += MiB) {
          const length = Math.min(size - offset, MiB);
          const data = Buffer.from(
            await callback("workspace", {
              path: basename(root) + "/" + path,
              method: "get",
              offset,
              length,
            }),
            "base64",
          );
          check(data.length === length);
          fs.appendFileSync(temp, data);
        }
        fs.renameSync(temp, blob);
      } finally {
        fs.rmSync(temp, { force: true });
      }
    }
    fs.copyFileSync(blob, dest);
    if (
      fs.statSync(dest).size !== size ||
      hash(fs.readFileSync(dest)) !== value.split("-")[1]
    ) {
      fs.unlinkSync(blob);
      throw Error("Workspace digest mismatch");
    }
  }
}
export async function collect(
  root: string,
  before: BackendFileTree,
  limits: ResourceLimits,
  cache?: string,
  budget = {
    bytes: Math.min(limits.workspaceBytes ?? 32 * MiB, 32 * MiB),
    files: limits.files ?? 4096,
  },
) {
  const checks = await fileChecks();
  const files: BackendFileTree = Object.create(null);
  async function visit(dir: string, prefix = "") {
    checks?.safe(dir);
    check(fs.lstatSync(dir).isDirectory(), "Unsafe sandbox directory");
    const folder = await fs.promises.opendir(dir);
    for await (const item of folder) {
      check(budget.files-- > 0, "File count limit exceeded");
      const path = relative(prefix + item.name),
        p = join(dir, item.name),
        st = fs.lstatSync(p);
      checks?.safe(p);
      if (st.isDirectory()) {
        files[path] = null;
        await visit(p, path + "/");
        continue;
      }
      check(st.isFile() && st.nlink === 1, "Unsafe sandbox file");
      check(
        st.size <=
          Math.min(budget.bytes, limits.fileBytes ?? 64 * MiB, 64 * MiB),
        "Workspace limit exceeded",
      );
      budget.bytes -= st.size;
      const fd = fs.openSync(
        p,
        fs.constants.O_NOFOLLOW |
          fs.constants.O_RDONLY |
          fs.constants.O_NONBLOCK,
      );
      const data = Buffer.alloc(st.size);
      try {
        let offset = 0;
        while (offset < st.size) {
          const n = fs.readSync(fd, data, offset, st.size - offset, null);
          check(n);
          offset += n;
        }
      } finally {
        fs.closeSync(fd);
      }
      if (!cache) {
        files[path] = data.toString("base64");
        continue;
      }
      const id = (files[path] = data.length + "-" + hash(data));
      if (before[path] !== id) {
        for (let offset = 0; offset < data.length; offset += MiB)
          await callback("workspace", {
            path: basename(root) + "/" + path,
            method: "put",
            offset,
            data: data.subarray(offset, offset + MiB).toString("base64"),
          });
        fs.writeFileSync(join(cache, id), data);
      }
    }
  }
  await visit(root);
  return files;
}

// Serialized into the private command directory. File arguments stay inside isolation.
async function client() {
  const fs = await import("node:fs"),
    net = await import("node:net"),
    p = await import("node:path"),
    crypto = await import("node:crypto");
  const [root, name, source, dest, ...args] = process.argv.slice(2);
  function flag(key: string) {
    const values: string[] = [];
    for (const [i, v] of args.entries()) {
      if (key && v === "--" + key) values.push(args[i + 1]);
      if (key && v.startsWith("--" + key + "="))
        values.push(v.slice(key.length + 3));
    }
    if (values.length > 1 || (values.length && !values[0])) throw Error();
    return values[0];
  }
  const path = flag(source),
    out = flag(dest);
  let file: string | undefined;
  if (path) {
    const fd = fs.openSync(path, "r"),
      data = Buffer.alloc(2097153);
    let n = 0;
    try {
      while (n < data.length) {
        const count = fs.readSync(fd, data, n, data.length - n, null);
        if (!count) break;
        n += count;
      }
    } finally {
      fs.closeSync(fd);
    }
    if (n === data.length) throw Error();
    file = data.subarray(0, n).toString("base64");
  }
  const line = JSON.stringify({ name, args, file }) + "\n";
  let text = "";
  if (process.platform === "darwin") {
    const socket = net.createConnection(root + "/host.sock");
    socket.write(line);
    socket.setEncoding("utf8");
    for await (const chunk of socket) text += chunk;
  } else {
    fs.writeFileSync(root + "/in", line);
    text = fs.readFileSync(root + "/out", "utf8");
  }
  const result = JSON.parse(text);
  if (!result.exitCode && out) {
    const part = p.join(p.dirname(out), "." + crypto.randomUUID());
    fs.writeFileSync(part, result.file, { flag: "wx" });
    fs.renameSync(part, out);
  }
  process.stdout.write(result.stdout);
  process.stderr.write(result.stderr);
  process.exitCode = result.exitCode;
}
async function handleCommand(line: string) {
  try {
    const { name, args, file } = JSON.parse(line);
    return await serialize(async () => {
      const result = await request("command", { name, args, file });
      if (result.bytes) {
        const sizes: number[] = result.bytes;
        const total = sizes.reduce((a, b) => a + b, 0);
        check(total <= 32 * MiB && sizes.length <= 3);
        const data = Buffer.alloc(total);
        let offset = 0;
        while (offset < total) {
          const part = Buffer.from(
            await request("commandChunk", { offset }),
            "base64",
          );
          check(part.length > 0 && offset + part.length <= total);
          offset += part.copy(data, offset);
        }
        offset = 0;
        sizes.forEach((size, i) => {
          result[["stdout", "stderr", "file"][i]] = data.toString(
            "utf8",
            offset,
            offset + size,
          );
          offset += size;
        });
      }
      return JSON.stringify(result) + "\n";
    });
  } catch {
    return "{}\n";
  }
}
const quote = (s: string) => "'" + s.replaceAll("'", "'\"'\"'") + "'";
async function commands(bin: string, cfg: Config) {
  const root = mac ? bin : "/run/best/bin";
  fs.writeFileSync(
    join(bin, ".client.mjs"),
    "(" +
      client.toString() +
      ")().catch(()=>{process.stderr.write('Invalid command output\\n');process.exitCode=1})",
  );
  for (const name of cfg.commands) {
    check(/^[a-zA-Z][a-zA-Z0-9_-]*$/.test(name));
    const args = [
      mac ? process.execPath : "/run/best/node",
      root + "/.client.mjs",
      root,
      name,
      ...(cfg.commandFiles?.[name] ?? ["", ""]),
    ];
    fs.writeFileSync(
      join(bin, name),
      "#!/bin/sh\nexec " +
        (mac ? "" : "/usr/bin/flock " + root + "/lock ") +
        args.map(quote).join(" ") +
        ' "$@"\n',
      { mode: 0o700 },
    );
  }
  if (mac) {
    const server = createServer((socket) => {
      socket.on("error", () => {});
      let data = "";
      socket.setEncoding("utf8");
      socket.on("data", (chunk) => {
        data += chunk;
        if (data.length >= 4 * MiB) {
          socket.destroy();
          return;
        }
        if (data.includes("\n")) {
          socket.pause();
          void handleCommand(data).then((result) => socket.end(result));
        }
      });
    });
    server.listen(join(bin, "host.sock"));
    await once(server, "listening");
    return () => server.close();
  }
  mark(join(bin, "lock"));
  execFileSync("/usr/bin/mkfifo", [join(bin, "in"), join(bin, "out")]);
  // Nonblocking descriptors let cancellation interrupt an idle command channel.
  const fifo = fs.openSync(
    join(bin, "in"),
    fs.constants.O_RDWR | fs.constants.O_NONBLOCK,
  );
  let data = "",
    busy = false,
    closed = false;
  // Opening a FIFO for blocking writes can pin a libuv thread indefinitely
  // when a script exits before reading its reply. Both open and write must
  // remain cancellable, even for a reply larger than the pipe buffer.
  async function reply(result: string) {
    const bytes = Buffer.from(result);
    let output: number | undefined,
      pos = 0;
    try {
      while (pos < bytes.length && !closed && !signal.aborted) {
        try {
          output ??= fs.openSync(
            join(bin, "out"),
            fs.constants.O_WRONLY | fs.constants.O_NONBLOCK,
          );
          pos += fs.writeSync(output, bytes, pos, bytes.length - pos);
        } catch (error: any) {
          if (error.code !== "ENXIO" && error.code !== "EAGAIN") throw error;
          await new Promise((resolve) => setTimeout(resolve, 2));
        }
      }
    } finally {
      if (output !== undefined) fs.closeSync(output);
    }
  }
  const decoder = new TextDecoder();
  const buf = Buffer.alloc(65536);
  const timer = setInterval(() => {
    if (busy) return;
    try {
      const n = fs.readSync(fifo, buf);
      data += decoder.decode(buf.subarray(0, n), { stream: true });
      if (data.length >= 4 * MiB) {
        controller.abort();
        return;
      }
      if (data.includes("\n")) {
        busy = true;
        void handleCommand(data)
          .then(reply)
          .catch(() => controller.abort())
          .finally(() => {
            busy = false;
            data = "";
          });
      }
    } catch (e: any) {
      if (e.code !== "EAGAIN") controller.abort();
    }
  }, 3);
  return () => {
    closed = true;
    clearInterval(timer);
    fs.closeSync(fifo);
  };
}

// Linux FUSE 3 removed getdir and utime. Translate FUSE 2 slots up to create.
export function fuseService(
  path: string,
  mode: string,
  limits: ResourceLimits,
  custom?: (args: Record<string, unknown>) => any,
) {
  const ffi: typeof import("koffi") = createRequire(import.meta.url)("koffi");
  const arm = process.arch === "arm64";
  check(arm || process.arch === "x64", "Unsupported FUSE architecture");
  let v3 = false;
  const lib = (() => {
    if (custom) return;
    if (mac) return ffi.load("/usr/local/lib/libfuse.2.dylib");
    try {
      return ffi.load("libfuse.so.2");
    } catch {
      v3 = true;
      try {
        return ffi.load("libfuse3.so.4");
      } catch {
        return ffi.load("libfuse3.so.3");
      }
    }
  })();
  const prefix = "/" + basename(path),
    chunk = limits.ioChunkBytes ?? 262144;
  const capacity = mode === "ro" ? (limits.mountCacheBytes ?? 8 * MiB) : 0,
    ttl = limits.cacheTtlMs ?? 2000;
  const cache = new Map<
    string,
    { cost: number; expires: number; info: { dir: boolean; size?: number } }
  >();
  let used = 0;
  function remember(p: string, info: { dir: boolean; size?: number }) {
    const cost = 320 + Buffer.byteLength(p);
    if (!ttl || cost > capacity || (!info.dir && info.size === undefined))
      return;
    if (cache.has(p)) {
      used -= cache.get(p)!.cost;
      cache.delete(p);
    }
    while (used + cost > capacity) {
      const [name, item] = cache.entries().next().value!;
      used -= item.cost;
      cache.delete(name);
    }
    cache.set(p, { cost, expires: Date.now() + ttl, info });
    used += cost;
  }
  function volumePath(p: string) {
    if (custom) {
      check(p.startsWith("/files/"));
      p = p.slice("/files".length);
    }
    return prefix + p;
  }
  function rpc(method: string, p: string, extra: object = {}) {
    check(mode === "rw" || ["stat", "list", "read"].includes(method));
    if (!["stat", "list", "read"].includes(method)) {
      const stale = cache.get(p);
      if (stale) {
        used -= stale.cost;
        cache.delete(p);
      }
    }
    if (custom) return custom({ method, path: volumePath(p), ...extra });
    const data = Buffer.from(
      JSON.stringify({ method, path: prefix + p, ...extra }) + "\n",
    );
    for (let n = 0; n < data.length;) n += fs.writeSync(1, data, n);
    const blocks: Buffer[] = [];
    let bytes = 0;
    for (;;) {
      const buf = Buffer.alloc(65536),
        n = fs.readSync(0, buf);
      bytes += n;
      check(n && bytes <= 4 * MiB);
      blocks.push(buf.subarray(0, n));
      if (buf[n - 1] === 10) break;
    }
    const reply = JSON.parse(Buffer.concat(blocks).toString());
    check(Object.hasOwn(reply, "value"));
    return reply.value;
  }
  const ops = Buffer.alloc((v3 ? 31 : 33) * 8);
  function hook(
    slot: number,
    types: string[],
    fn: (path: string, ...args: any[]) => number,
  ) {
    if (v3) {
      if (slot === 0 || slot === 12) types.push("void *");
      if (slot === 8 || slot === 26) types.push("uint32_t");
      slot -= slot >= 14 ? 2 : slot >= 3 ? 1 : 0;
    }
    const type = ffi.proto("int", ["str", ...types]);
    const pointer = ffi.register((p: string, ...args: any[]) => {
      try {
        if (p !== "/") relative(p.slice(1));
        return fn(p, ...args);
      } catch {
        return -2;
      }
    }, ffi.pointer(type));
    ops.writeBigUInt64LE(pointer, slot * 8);
  }
  const ptr = "void *",
    off = "int64_t";
  hook(0, [ptr], (p, out) => {
    const entry = cache.get(p);
    let info;
    if (entry && entry.expires > Date.now()) {
      info = entry.info;
      cache.delete(p);
      cache.set(p, entry);
    } else
      info =
        p === "/" || (custom && p === "/files")
          ? { dir: true }
          : rpc("stat", p);
    const bits = (info.dir ? 0o40555 : 0o100444) | (mode === "rw" ? 0o222 : 0);
    // Darwin and the two Linux architectures use distinct stat layouts.
    if (custom) {
      const dst = Buffer.from(ffi.view(out, 128));
      dst.fill(0);
      dst.writeUInt32LE(bits, 16);
      dst.writeUInt16LE(1, 20);
      dst.writeBigInt64LE(BigInt(info.dir ? 0 : info.size), 40);
      return 0;
    }
    const buf = Buffer.from(ffi.view(out, mac || !arm ? 144 : 128));
    buf.fill(0);
    if (mac) {
      buf.writeUInt16LE(bits, 4);
      buf.writeUInt16LE(1, 6);
    } else if (arm) {
      buf.writeUInt32LE(bits, 16);
      buf.writeUInt32LE(1, 20);
    } else {
      buf.writeBigUInt64LE(1n, 16);
      buf.writeUInt32LE(bits, 24);
    }
    const uid = mac ? 16 : arm ? 24 : 28;
    buf.writeUInt32LE(process.getuid!(), uid);
    buf.writeUInt32LE(process.getgid!(), uid + 4);
    buf.writeBigInt64LE(BigInt(info.dir ? 0 : info.size), mac ? 96 : 48);
    return 0;
  });
  const fill = ffi.proto("int", [
    ptr,
    "str",
    ptr,
    off,
    ...(v3 ? ["uint32_t"] : []),
  ]);
  const append = (emit: any, buf: any, name: string, n: number) =>
    ffi.call(emit, fill, buf, name, null, n, ...(v3 ? [0] : []));
  hook(26, [ptr, ptr, off, ptr], (p, buf, emit, offset) => {
    for (let i = Number(offset); i < 2; i++)
      if (append(emit, buf, i ? ".." : ".", i + 1)) return 0;
    // WinFsp omits dot entries at the volume root. Node treats an empty
    // root as missing, so expose the volume one directory below it.
    if (custom && p === "/") {
      if (Number(offset) <= 2) ffi.call(emit, fill, buf, "files", null, 3);
      return 0;
    }
    let start = Math.max(0, Number(offset) - 2);
    for (;;) {
      const page = rpc("list", custom && p === "/files" ? "/files/" : p, {
        offset: start,
        details: false,
      });
      check(
        page.entries.length <= (limits.directoryPageEntries ?? 256) &&
          start + page.entries.length <= (limits.volumeEntries ?? 100000),
        "Directory budget exceeded",
      );
      for (const item of page.entries) {
        const name = relative(item.name);
        check(!name.includes("/"));
        if (append(emit, buf, name, start + 3)) return 0;
        remember((p === "/" ? "" : p) + "/" + name, {
          dir: item.type === "directory",
          size: item.size,
        });
        start++;
      }
      if (page.next === null) return 0;
      check(page.next === start && page.entries.length);
    }
  });
  hook(15, [ptr, "size_t", off, ptr], (p, buf, n, offset) => {
    const out = Buffer.from(ffi.view(buf, n));
    let total = 0;
    while (total < n) {
      const length = Math.min(n - total, chunk);
      const data = Buffer.from(
        rpc("read", p, { offset: Number(offset) + total, length }),
        "base64",
      );
      check(data.length <= length);
      total += data.copy(out, total);
      if (data.length < length) break;
    }
    return total;
  });
  hook(16, [ptr, "size_t", off, ptr], (p, buf, n, offset) => {
    const data = Buffer.from(ffi.view(buf, n));
    for (let i = 0; i < n; i += chunk)
      rpc("write", p, {
        offset: Number(offset) + i,
        data: data.subarray(i, i + chunk).toString("base64"),
      });
    return n;
  });
  hook(4, ["uint32_t"], (p) => {
    rpc("mkdir", p);
    return 0;
  });
  hook(5, [], (p) => {
    rpc("unlink", p);
    return 0;
  });
  hook(6, [], (p) => {
    rpc("rmdir", p);
    return 0;
  });
  hook(8, ["str"], (p, to, flags) => {
    if (flags) return -22;
    rpc("rename", p, { to: volumePath(to) });
    return 0;
  });
  hook(12, [off], (p, n) => {
    rpc("truncate", p, { size: Number(n) });
    return 0;
  });
  hook(32, ["uint32_t", ptr], (p) => {
    rpc("create", p);
    return 0;
  });
  if (!custom && v3 && mode === "rw") {
    hook(14, [ptr], (p, fi) => {
      if (fi) {
        const flags = Buffer.from(ffi.view(fi, 4)).readInt32LE(0);
        if (flags & fs.constants.O_TRUNC) rpc("truncate", p, { size: 0 });
      }
      return 0;
    });
  }
  if (custom) {
    hook(14, [ptr], () => 0);
    return ops;
  }
  const opts =
    mode +
    ",attr_timeout=0,entry_timeout=0" +
    (mac ? ",backend=fskit,local,nobrowse" : "");
  const args = ["best-sandbox", "-f", "-s", "-o", opts, path, null];
  const main = lib!.func("fuse_main_real", "int", [
    "int",
    "str *",
    ptr,
    "size_t",
    ptr,
  ]);
  check(main(6, args, ops, ops.length, null) === 0, "FUSE failed");
}

async function fuse(path: string, writable: boolean, limits: ResourceLimits) {
  checkNativeBinding();
  const device = fs.statSync(path).dev;
  const worker = spawn(
    process.execPath,
    [
      process.argv[1],
      "--fuse",
      path,
      writable ? "rw" : "ro",
      JSON.stringify(limits),
    ],
    { stdio: ["pipe", "pipe", "inherit"] },
  );
  const exited = once(worker, "exit");
  worker.stdin.on("error", () => {});
  const frames = createInterface({ input: worker.stdout });
  frames.on("line", (line) => {
    void callback("volume", JSON.parse(line)).then(
      (value) =>
        worker.stdin.write(JSON.stringify({ value: value ?? null }) + "\n"),
      () => worker.stdin.write('{"error":true}\n'),
    );
  });
  async function close() {
    try {
      if ((await fs.promises.stat(path)).dev !== device) {
        if (mac)
          await asyncExec("/sbin/umount", ["-f", path], { timeout: 5000 });
        else
          await asyncExec(
            resolve("fusermount") ?? "fusermount3",
            ["-u", path],
            { timeout: 5000 },
          );
      }
    } finally {
      if (worker.exitCode === null) worker.kill("SIGKILL");
      await exited;
    }
  }
  try {
    const end = Date.now() + 8000;
    while ((await fs.promises.stat(path)).dev === device) {
      signal.throwIfAborted();
      check(
        worker.exitCode === null && !worker.signalCode && Date.now() < end,
        "FUSE unavailable",
      );
      await new Promise((res) => setTimeout(res, 25));
    }
    return close;
  } catch (e) {
    await close();
    throw e;
  }
}
async function webdav(path: string, chunk: number) {
  const mount = await import("./webdav.mjs");
  return mount.webdav(path, chunk, callback, relative, check, signal);
}
function resolve(exe: string) {
  for (const d of isAbsolute(exe)
    ? ["/"]
    : (process.env.PATH ?? "").split(":")) {
    if (!isAbsolute(d)) continue;
    const p = join(d, exe);
    try {
      if (fs.statSync(p).isFile()) return fs.realpathSync(p);
    } catch {}
  }
}
function seatbelt(root: string, cfg: Config, python?: string) {
  const view = join(root, "view"),
    tmp = join(root, "tmp"),
    bin = join(root, "bin");
  const policy = [
    "(version 1)(deny default)",
    '(allow file-read* (literal "/"))',
    "(allow process-exec process-fork sysctl-read file-read-metadata)",
    "(allow signal (target same-sandbox))",
    '(allow file-write* (literal "/dev/null"))',
    "(allow pseudo-tty)",
    '(allow file-read* file-write* file-ioctl (literal "/dev/ptmx") (literal "/dev/tty"))',
    '(allow file-read* file-write* file-ioctl (require-all (regex #"^/dev/ttys[0-9]+$") (extension "com.apple.sandbox.pty")))',
  ];
  const rule = (p: string, mode = "allow file-read*", kind = "subpath") =>
    policy.push("(" + mode + " (" + kind + " " + JSON.stringify(p) + "))");
  for (const p of [
    view,
    tmp,
    bin,
    "/bin",
    "/sbin",
    "/usr/bin",
    "/usr/lib",
    "/usr/share",
    "/System",
    "/Library/Apple",
    "/dev/null",
    "/dev/random",
    "/dev/urandom",
    "/private/etc",
    "/private/var/db/timezone",
  ])
    rule(p);
  for (const item of cfg.runtimePaths ?? []) {
    const p = fs.realpathSync(item),
      st = fs.statSync(p);
    check(p !== "/" && (st.isFile() || st.isDirectory()));
    rule(p, undefined, st.isDirectory() ? "subpath" : "literal");
  }
  if (python) {
    const dir = dirname(python),
      prefix = dirname(dir);
    check(basename(dir) === "bin", "Expected Python installation");
    rule(dir);
    rule(join(prefix, "lib"));
    if (dirname(prefix).endsWith("Python.framework/Versions")) {
      rule(join(prefix, "Python"), undefined, "literal");
      rule(join(prefix, "Resources"));
    }
  }
  if (["js", "ts"].includes(cfg.kind)) {
    fs.writeFileSync(join(root, "package.json"), "{}");
    rule(join(root, "package.json"), undefined, "literal");
  }
  if (["js", "ts"].includes(cfg.kind) || cfg.commands.length)
    rule(process.execPath, undefined, "literal");
  if (cfg.commands.length)
    policy.push(
      "(allow network-outbound (remote unix-socket (path " +
        JSON.stringify(join(bin, "host.sock")) +
        ")))",
    );
  rule(tmp, "allow file-write*");
  for (const [key, m] of Object.entries(cfg.mounts)) {
    if (m.mode === "bind") {
      rule(m.source, "allow file-read*");
      if (m.writable) rule(m.source, "allow file-write*");
    } else if (m.writable) {
      rule(join(view, key), "allow file-write*");
    }
  }
  for (const path of cfg.denyWrite) rule(join(view, path), "deny file-write*");
  return ["/usr/bin/sandbox-exec", "-p", policy.join("\n")];
}
function seccomp() {
  const arch = process.arch;
  check(arch === "x64" || arch === "arm64", "Unsupported seccomp architecture");
  const [id, connect, sendmsg, sendmmsg, sendto] =
    arch === "x64"
      ? [0xc000003e, 42, 46, 307, 44]
      : [0xc00000b7, 203, 211, 269, 206];
  const deny = [6, 0, 0, 0x50001],
    kill = [6, 0, 0, 0x80000000];
  const ops = [
    [32, 0, 0, 4],
    [21, 1, 0, id],
    kill,
    [32, 0, 0, 0],
    [53, 0, 1, 1 << 30],
    kill,
  ];
  for (const n of [connect, sendmsg, sendmmsg, 425, 426, 427])
    ops.push([21, 0, 1, n], deny);
  ops.push([21, 0, 6, sendto]);
  for (const n of [48, 52]) ops.push([32, 0, 0, n], [21, 1, 0, 0], deny);
  ops.push([6, 0, 0, 0x7fff0000]);
  const data = Buffer.alloc(8 * ops.length);
  ops.forEach(([op, y, n, k], i) => {
    data.writeUInt16LE(op, i * 8);
    data[i * 8 + 2] = y;
    data[i * 8 + 3] = n;
    data.writeUInt32LE(k, i * 8 + 4);
  });
  return data;
}
function linux(root: string, cfg: Config) {
  const exe = resolve("bwrap");
  check(exe, "Bubblewrap required");
  const limits = cfg.limits ?? {};
  const args = ["/usr/bin/setpriv", "--no-new-privs", "/usr/bin/prlimit"];
  for (const [flag, n] of Object.entries({
    cpu: limits.cpuSeconds,
    as: limits.memoryBytes,
    nproc: limits.processes,
    fsize: limits.fileBytes,
  }))
    if (n) args.push("--" + flag + "=" + n + ":" + n);
  args.push(
    "--",
    exe,
    "--unshare-all",
    "--die-with-parent",
    "--new-session",
    "--cap-drop",
    "ALL",
    "--dev",
    "/dev",
    "--proc",
    "/proc",
    "--remount-ro",
    "/proc",
  );
  if (limits.scratchBytes) args.push("--size", String(limits.scratchBytes));
  args.push(
    "--tmpfs",
    "/tmp",
    "--unshare-user",
    "--uid",
    "65534",
    "--gid",
    "65534",
    "--seccomp",
    "3",
  );
  for (const p of [
    "/usr",
    "/bin",
    "/lib",
    "/lib64",
    "/sbin",
    "/etc/ld.so.cache",
    "/etc/alternatives",
    "/etc/fonts",
    "/etc/libreoffice",
  ])
    if (fs.existsSync(p)) args.push("--ro-bind", p, p);
  for (const [name, m] of Object.entries(cfg.mounts))
    args.push(
      m.writable ? "--bind" : "--ro-bind",
      m.mode === "bind" ? m.source : join(root, "view", name),
      "/" + name,
    );
  if (
    cfg.duplex ||
    cfg.kind === "ts" ||
    cfg.kind === "js" ||
    cfg.commands.length
  )
    args.push("--ro-bind", process.execPath, "/run/best/node");
  if (cfg.commands.length)
    args.push("--ro-bind", join(root, "bin"), "/run/best/bin");
  for (const [k, v] of Object.entries(cfg.env ?? {}))
    args.push("--setenv", k, v);
  return [...args, "--remount-ro", "/", "--chdir", cfg.cwd ?? "/", "--"];
}
function script(cfg: Config, python: string, node: string) {
  const { kind, entry, stdin, code } = cfg;
  let args: string[];
  if (kind === "bash")
    args = [
      "/bin/bash",
      "--noprofile",
      "--norc",
      ...(entry
        ? ["--"]
        : stdin !== undefined
          ? ["-c", code, "bash"]
          : ["-s", "--"]),
    ];
  else if (kind === "python")
    args = [
      python,
      "-I",
      "-B",
      ...(entry
        ? [
            "-c",
            "import os,runpy,sys;sys.argv.pop(0);p=os.path.abspath(sys.argv[0]);sys.path.insert(0,os.path.dirname(p));runpy.run_path(p,run_name='__main__')",
          ]
        : stdin !== undefined
          ? ["-c", code]
          : ["-"]),
    ];
  else {
    check(kind === "js" || kind === "ts");
    args = [node, "--no-global-search-paths"];
    if (kind === "ts") args.push("--experimental-strip-types");
    if (!entry)
      args.push(
        kind === "ts"
          ? "--input-type=module-typescript"
          : "--input-type=module",
        ...(stdin !== undefined ? ["--eval", code, "--"] : ["-"]),
      );
  }
  if (entry) {
    const depth =
      cfg.cwd && cfg.cwd !== "/" ? cfg.cwd.split("/").length - 1 : 0;
    args.push("../".repeat(depth) + "." + entry);
  }
  return args.concat(cfg.argv ?? []);
}

class Container {
  id?: string;
  root?: string;
  key?: string;
  fingerprint(cfg: Config) {
    return hash(
      JSON.stringify([cfg.mounts, cfg.image, cfg.limits, cfg.workspaceCache]),
    );
  }
  close() {
    if (this.id) {
      try {
        execFileSync("docker", ["rm", "-f", this.id], {
          timeout: 15000,
          stdio: "pipe",
        });
      } catch (e: any) {
        if (!String(e.stderr).includes("No such container"))
          throw Error("Docker cleanup failed");
      }
      this.id = undefined;
    }
    if (this.root) {
      fs.rmSync(this.root, { recursive: true, force: true });
      this.root = undefined;
    }
  }
  command(root: string, cfg: Config, args: string[]) {
    if (!this.id) {
      this.id = "best-" + randomBytes(16).toString("hex");
      const limits = cfg.limits ?? {};
      const user =
        Object.values(cfg.mounts).some((m) => m.mode === "bind") &&
        process.geteuid?.() &&
        process.getegid?.()
          ? process.geteuid() + ":" + process.getegid()
          : "65534:65534";
      const launch = [
        "run",
        "-d",
        "--rm",
        "--pull=never",
        "--name",
        this.id,
        "--read-only",
        "--network=none",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--pids-limit=" + (limits.processes ?? 96),
        "--memory=" + (limits.memoryBytes ?? 1 << 30),
        "--tmpfs",
        "/tmp:rw,nosuid,nodev,size=" + (limits.scratchBytes ?? 64 * MiB),
        "--user",
        user,
        "-e",
        "BEST_SANDBOX_ROOT=/",
      ];
      for (const key of ["HOME", "TMP", "TEMP", "TMPDIR"])
        launch.push("-e", key + "=/tmp");
      for (const [key, n] of Object.entries({
        cpu: limits.cpuSeconds,
        fsize: limits.fileBytes,
      }))
        if (n) launch.push("--ulimit", key + "=" + n + ":" + n);
      for (const [key, m] of Object.entries(cfg.mounts)) {
        const src = m.mode === "bind" ? m.source : join(root, "view", key);
        check(!/[,"\r\n]/.test(src));
        if (m.mode === "sync") {
          for (const p of [
            src,
            ...fs
              .readdirSync(src, { recursive: true, encoding: "utf8" })
              .map((n) => join(src, n)),
          ])
            fs.chmodSync(
              p,
              fs.statSync(p).isDirectory()
                ? m.writable
                  ? 0o777
                  : 0o755
                : m.writable
                  ? 0o666
                  : 0o444,
            );
        }
        launch.push(
          "--mount",
          "type=bind,source=" +
            src +
            ",target=/" +
            key +
            (m.writable ? "" : ",readonly") +
            (m.mode === "bind" ? ",bind-recursive=disabled" : ""),
        );
      }
      execFileSync(
        "docker",
        [...launch, "--entrypoint", "/bin/sleep", cfg.image!, "infinity"],
        { timeout: 30000, stdio: "pipe" },
      );
    }
    const cmd = ["docker", "exec", "-i", "-w", cfg.cwd ?? "/"];
    for (const [k, v] of Object.entries(cfg.env ?? {}))
      cmd.push("-e", k + "=" + v);
    return [...cmd, this.id, ...args];
  }
  idle() {
    return (
      execFileSync("docker", ["top", this.id!], {
        timeout: 5000,
        encoding: "utf8",
      })
        .trim()
        .split("\n").length === 2
    );
  }
}

async function capture(
  args: string[],
  cfg: Config,
  cwd: string,
  env?: NodeJS.ProcessEnv,
  fd?: number,
): Promise<BackendReply> {
  signal.throwIfAborted();
  const child = spawn(args[0], args.slice(1), {
    env,
    cwd,
    detached: true,
    stdio: ["pipe", "pipe", "pipe", ...(fd === undefined ? [] : [fd])],
  });
  const chunks: Buffer[][] = [[], []],
    budget = [cfg.maxOutput, cfg.limits?.stderrBytes];
  let timedOut = false,
    outputLimited = false;
  function kill() {
    if (!child.pid) return;
    try {
      process.kill(-child.pid, "SIGKILL");
    } catch {
      child.kill("SIGKILL");
    }
    child.stdout?.destroy();
    child.stderr?.destroy();
    child.stdin?.destroy();
  }
  const timeout = setTimeout(() => {
    timedOut = true;
    kill();
  }, cfg.timeout * 1000);
  signal.addEventListener("abort", kill, { once: true });
  try {
    child.stdin!.on("error", () => {});
    const closed = once(child, "close");
    if (!cfg.duplex) child.stdin!.end(cfg.stdin ?? (cfg.entry ? "" : cfg.code));
    [child.stdout!, child.stderr!].forEach(
      (stream, i) =>
        !(cfg.duplex && i === 0) &&
        stream.on("data", (chunk: Buffer) => {
          const k = budget[i] === undefined ? 0 : i;
          if ((budget[k]! -= chunk.length) < 0) {
            outputLimited = true;
            kill();
          } else chunks[i].push(chunk);
        }),
    );
    if (cfg.duplex) {
      let paused = false,
        canWrite = true;
      child.stdin!.on("drain", () => {
        canWrite = true;
      });
      child.stdout!.on("error", () => kill());
      child.stdout!.on("readable", () => {}); // Keep stdout in pull mode even when Node flushes child stdio on exit.
      do {
        const chunk: Buffer | null = paused
          ? null
          : child.stdout!.read(
              Math.min(65536, child.stdout!.readableLength) || undefined,
            );
        if (chunk && (budget[0]! -= chunk.length) < 0) {
          outputLimited = true;
          kill();
          break;
        }
        const r = await callback("pipe", {
          data: chunk?.toString("base64"),
          blocked: !canWrite,
        });
        paused = r.paused;
        if (r.data && !child.stdin!.destroyed)
          canWrite = child.stdin!.write(Buffer.from(r.data, "base64"));
        if (r.eof && !child.stdin!.writableEnded) child.stdin!.end();
        if (!chunk && !r.data)
          await new Promise((resolve) => setTimeout(resolve, 20));
      } while (
        !timedOut &&
        !outputLimited &&
        !child.stdout!.destroyed &&
        !child.stdout!.readableEnded
      );
    }
    const [code] = await closed;
    signal.throwIfAborted();
    return {
      exitCode: timedOut ? 124 : outputLimited ? 1 : (code ?? -1),
      stdout: Buffer.concat(chunks[0]).toString(),
      stderr: timedOut
        ? "Timeout"
        : outputLimited
          ? "Output limit exceeded"
          : Buffer.concat(chunks[1]).toString(),
      timedOut,
      outputLimited,
    };
  } finally {
    clearTimeout(timeout);
    signal.removeEventListener("abort", kill);
    kill();
  }
}

async function run(root: string, cfg: Config, container: Container) {
  const view = join(root, "view"),
    bin = join(root, "bin"),
    docker = cfg.backend === "docker";
  const python = mac && !docker ? resolve(cfg.python ?? "python3") : "python3";
  const py = python && basename(dirname(python)) === "bin" ? python : undefined;
  check(
    cfg.kind !== "python" || !mac || docker || py,
    "Python interpreter required",
  );
  const args = script(
    cfg,
    py ?? "python3",
    docker ? "node" : mac ? process.execPath : "/run/best/node",
  );
  if (docker) return capture(container.command(root, cfg, args), cfg, root);
  // A native host may explicitly allow this Node binary for its daemon.
  // Expose just that executable to Bash, never the host installation's bin directory.
  if (
    mac &&
    !cfg.commands.includes("node") &&
    cfg.runtimePaths?.some(
      (p) => fs.realpathSync(p) === fs.realpathSync(process.execPath),
    )
  ) {
    fs.symlinkSync(process.execPath, join(bin, "node"));
  }
  const tmp = mac ? join(root, "tmp") : "/tmp";
  const env = {
    LANG: "C.UTF-8",
    HOME: tmp,
    TMPDIR: tmp,
    TEMP: tmp,
    TMP: tmp,
    BEST_SANDBOX_ROOT: mac ? view : "/",
    PATH: mac
      ? [bin, ...(py ? [dirname(py)] : []), "/usr/bin", "/bin"].join(":")
      : "/run/best/bin:/usr/local/bin:/usr/bin:/bin",
  };
  const close = cfg.commands.length ? await commands(bin, cfg) : undefined;
  try {
    if (mac) {
      const limits = cfg.limits ?? {};
      check(
        !limits.memoryBytes && !limits.processes && !limits.scratchBytes,
        "macOS cannot enforce requested limits",
      );
      const cmd = seatbelt(root, cfg, py);
      if (limits.cpuSeconds || limits.fileBytes) {
        const statements = [];
        if (limits.cpuSeconds)
          statements.push("ulimit -t " + limits.cpuSeconds);
        if (limits.fileBytes) {
          check(
            limits.fileBytes >= 1024,
            "Minimum macOS file limit is 1024 bytes",
          );
          statements.push("ulimit -f " + Math.floor(limits.fileBytes / 1024));
        }
        cmd.push(
          "/bin/bash",
          "--norc",
          "--noprofile",
          "-c",
          statements.join(" && ") + ' && exec "$@"',
          "limits",
        );
      }
      if (Object.keys(cfg.env ?? {}).length)
        cmd.push(
          "/usr/bin/env",
          ...Object.entries(cfg.env!).map(([k, v]) => k + "=" + v),
        );
      return await capture(
        [...cmd, ...args],
        cfg,
        join(view, cfg.cwd ?? ""),
        env,
      );
    }
    const policy = join(root, "policy");
    fs.writeFileSync(policy, seccomp());
    const fd = fs.openSync(policy, "r");
    try {
      return await capture([...linux(root, cfg), ...args], cfg, view, env, fd);
    } finally {
      fs.closeSync(fd);
    }
  } finally {
    close?.();
  }
}

const container = new Container();
async function execute(cfg: Config): Promise<BackendReply> {
  check(cfg.protocol === 10, "Invalid protocol");
  check(["bash", "python", "js", "ts"].includes(cfg.kind), "Unknown runtime");
  const reserved = new Set(
    "PATH HOME TMPDIR TMP TEMP LANG ENV BASH_ENV NODE_OPTIONS NODE_PATH NODE_EXTRA_CA_CERTS NODE_V8_COVERAGE NODE_COMPILE_CACHE NODE_REDIRECT_WARNINGS BASHOPTS SHELLOPTS IFS CDPATH GLOBIGNORE PWD OLDPWD SHLVL _".split(
      " ",
    ),
  );
  let envSize = 0;
  for (const [key, value] of Object.entries(cfg.env ?? {})) {
    check(
      /^[a-zA-Z_][a-zA-Z0-9_]*$/.test(key) &&
        !reserved.has(key) &&
        !/^(BEST_SANDBOX_|LD_|DYLD_|PYTHON)/.test(key) &&
        typeof value === "string" &&
        !value.includes("\0"),
      "Invalid environment",
    );
    envSize += key.length + Buffer.byteLength(value) + 2;
    check(
      envSize <= 65536 && !/[\ud800-\udfff]/u.test(value),
      "Invalid environment",
    );
  }
  const docker = cfg.backend === "docker";
  check(
    (windows && ["winfsp", "projfs"].includes(cfg.backend)) ||
      docker ||
      (mac && cfg.backend === "macos") ||
      (process.platform === "linux" && cfg.backend === "linux"),
    "Unsupported isolation backend",
  );
  const base = tempRoot(docker),
    limits = {
      ...cfg.limits,
      ioChunkBytes: Math.min(
        cfg.limits?.ioChunkBytes ?? 262144,
        cfg.limits?.ioInflightBytes ?? 32 * MiB,
      ),
    };
  let cache: string | undefined;
  if (cfg.workspaceCache) {
    check(/^[a-f0-9-]{32,36}$/i.test(cfg.workspaceCache));
    cache = privateDir(join(base, "best-work-" + cfg.workspaceCache));
    mark(join(cache, ".execution-lease"));
    if (cfg.purgeCache) {
      container.close();
      fs.rmSync(cache, { recursive: true });
      return { stdout: "", stderr: "", exitCode: 0 };
    }
  }
  for (const key of ["cwd", "entry"] as const) {
    const p = cfg[key];
    if (p === undefined || (key === "cwd" && p === "/")) continue;
    check(p.startsWith("/"));
    const [name, ...parts] = relative(p.slice(1)).split("/");
    check(Object.hasOwn(cfg.mounts, name), "Unknown mount");
    if (key === "entry") {
      const rel = parts.join("/");
      const extensions = {
        bash: [".sh", ".bash"],
        python: [".py"],
        ts: [".ts", ".mts", ".cts"],
        js: [".js", ".mjs", ".cjs"],
      };
      check(
        cfg.code === "" &&
          extensions[cfg.kind].some((ext) => rel.endsWith(ext)),
        "Invalid script entry",
      );
      const mount = cfg.mounts[name];
      if (mount.mode === "sync")
        check(
          Object.hasOwn(mount.files, rel) &&
            typeof mount.files[rel] === "string",
          "Missing script entry",
        );
    }
  }
  if (cache) prune(cache, cfg.mounts);
  const reuse = container.id && container.key === container.fingerprint(cfg);
  if (!reuse) container.close();
  const root = reuse ? container.root! : fs.mkdtempSync(join(base, "bs-")),
    view = join(root, "view");
  const cleanups: (() => Promise<void>)[] = [];
  let profile: ReturnType<typeof import("./windows.mjs").profile> | undefined;
  let keep = false;
  try {
    if (!reuse) {
      if (!docker) mark(join(root, ".execution-lease"));
      for (const p of [view, join(root, "tmp"), join(root, "bin")])
        fs.mkdirSync(p);
      if (docker) win?.validate(cfg, false);
      else profile = win?.profile(root, cfg);
      for (const [key, m] of Object.entries(cfg.mounts)) {
        check(!relative(key).includes("/"));
        const p = join(view, key);
        check(m.mode === "bind" || !("source" in m), "Invalid bind");
        if (m.mode === "bind") {
          check(
            (docker || cfg.backend === "linux" || cfg.backend === "macos") &&
              (dockerSession || process.argv.includes("--local-bind")) &&
              isAbsolute(m.source) &&
              m.source !== "/" &&
              fs.realpathSync(m.source) === m.source,
            "Invalid bind",
          );
          if (cfg.backend === "macos") fs.symlinkSync(m.source, p);
          continue;
        }
        if (win && profile && m.mode === "fuse" && cfg.backend === "winfsp") {
          const count = Object.values(cfg.mounts).filter(
            (m) => m.mode === "fuse",
          ).length;
          cleanups.push(
            await win.mount(
              p,
              m.writable ? "rw" : "ro",
              profile.security(m.writable),
              {
                ...limits,
                mountCacheBytes: Math.floor(
                  (limits.mountCacheBytes ?? 8 * MiB) / count,
                ),
              },
              (frame) => callback("volume", frame),
            ),
          );
          continue;
        }
        fs.mkdirSync(p);
        profile?.grant(p, m.writable, true);
        if (
          win &&
          m.mode === "projfs" &&
          cfg.backend === "projfs" &&
          !m.writable
        )
          cleanups.push(
            await win.mount(p, "projfs", "", limits, (frame) =>
              callback("volume", frame),
            ),
          );
        else if (m.mode === "sync") await stage(p, m.files, limits, cache);
        else if (m.mode === "fuse" && !docker && !windows) {
          const count = Object.values(cfg.mounts).filter(
            (m) => m.mode === "fuse",
          ).length;
          cleanups.push(
            await fuse(p, m.writable, {
              ...limits,
              mountCacheBytes: Math.floor(
                (limits.mountCacheBytes ?? 8 * MiB) / count,
              ),
            }),
          );
        } else if (m.mode === "webdav" && mac && !docker && !m.writable)
          cleanups.push(await webdav(p, limits.ioChunkBytes ?? 262144));
        else throw Error("Unsupported live mount: " + m.mode);
      }
    }
    if (cache) await callback("phase", { stage: "execute" });
    const result =
      !docker && win && profile
        ? await win.launch(
            root,
            cfg,
            profile.sid,
            script(cfg, "python.exe", "node.exe"),
            signal,
          )
        : await run(root, cfg, container);
    if (cache) await callback("phase", { stage: "collect" });
    if (
      container.id &&
      (!dockerSession ||
        result.timedOut ||
        result.outputLimited ||
        !container.idle())
    ) {
      container.root = undefined;
      container.close();
    }
    if (!result.outputLimited && (!result.exitCode || cfg.collectOnFailure)) {
      const trees: Record<string, BackendFileTree> = Object.create(null);
      const budget = cache
        ? {
            bytes: limits.workspaceBytes ?? 256 * MiB,
            files: limits.files ?? 4096,
          }
        : undefined;
      for (const [name, m] of Object.entries(cfg.mounts)) {
        if (m.mode === "sync" && m.writable)
          m.files = trees[name] = await collect(
            join(view, name),
            m.files,
            limits,
            cache,
            budget,
          );
      }
      if (cache) prune(cache, cfg.mounts);
      result.trees = trees;
      if (container.id && !result.exitCode) {
        keep = true;
        container.root = root;
        container.key = container.fingerprint(cfg);
      }
    }
    return result;
  } finally {
    const cleanup = await Promise.allSettled(cleanups.map((f) => f()));
    await profile?.dispose();
    if (!keep) {
      container.root = undefined;
      container.close();
      check(
        cleanup.every((r) => r.status === "fulfilled"),
        "Failed to unmount volume",
      );
      fs.rmSync(root, { recursive: true, force: true });
    }
  }
}
async function main() {
  const input = createInterface({ input: process.stdin, crlfDelay: Infinity });
  lines = input[Symbol.asyncIterator]();
  process.umask(0o077);
  process.on("SIGTERM", () => controller.abort());
  input.on("close", () => {
    if (!fs.fstatSync(0).isFile()) controller.abort();
  });
  try {
    do {
      const { value, done } = await lines.next();
      if (done) break;
      check(value.length <= 64 * MiB);
      send({ result: await execute(JSON.parse(value)) });
    } while (dockerSession);
  } finally {
    container.close();
    input.close();
    process.stdin.destroy();
  }
}
if (isMainThread && import.meta.main)
  main().catch((e) => {
    console.error(e.message);
    process.exitCode = 1;
  });
