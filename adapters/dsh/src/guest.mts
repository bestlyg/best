// Runs inside the sandbox. HTTP/2 only multiplexes the inherited stdio pipe.
// The DSH daemon and PTC workers have separate descriptors in the same view.
import { spawn, type ChildProcess } from "node:child_process";
import {
  createServer,
  type ServerHttp2Stream,
  type IncomingHttpHeaders,
} from "node:http2";
import { Duplex } from "node:stream";
import { fileURLToPath } from "node:url";

import { DirectoryVolume } from "best-sandbox";
import { VolumeCapabilities, VolumeFileNotFoundError, VOLUME_MAX_BYTES, validateVolumePath } from "best-vfs";
import { join } from "node:path";
import { lstat } from "node:fs/promises";
import {
  handleExec,
  handleTerminal,
  handleTerminalEnv,
  handleWhich,
  killAllTerminals,
} from "./guest-pty.js";

const root = process.env.BEST_SANDBOX_ROOT!;
if (!root) throw Error("Missing sandbox root");
const initialCwd = process.argv[4];
if (initialCwd && initialCwd !== "/") {
  process.chdir(join(root, validateVolumePath(initialCwd.slice(1))));
}
const volumes = new Map<string, DirectoryVolume>();
function volume(name: string) {
  if (!/^[-a-zA-Z0-9_.]+$/.test(name) || name === "dsh-runtime")
    throw Error("Invalid mount");
  validateVolumePath(name);
  if (!volumes.has(name))
    volumes.set(
      name,
      new DirectoryVolume(join(root, name), {
        capabilities:
          name === process.argv[3]
            ? VolumeCapabilities.readWrite()
            : VolumeCapabilities.readOnly(),
      }),
    );
  return volumes.get(name)!;
}
async function body(stream: ServerHttp2Stream, max: number) {
  const chunks: Buffer[] = [];
  for await (const b of stream) {
    max -= b.length;
    if (max < 0) throw Error("Input limit");
    chunks.push(b);
  }
  return Buffer.concat(chunks);
}
async function files(stream: ServerHttp2Stream, h: IncomingHttpHeaders) {
  if (h.op !== "commit") await body(stream, 0);
  const name = String(h.mount),
    v = volume(name);
  const path = Buffer.from(String(h.file), "base64url").toString();
  if (path) validateVolumePath(path);
  switch (h.op) {
    case "list": {
      const rows = [];
      for await (const row of v.iterDir(path)) {
        if (rows.length >= Number(h.entries)) throw Error("Directory limit");
        rows.push(row);
      }
      return stream.end(JSON.stringify(rows));
    }
    case "stat": {
      if ((await lstat(join(v.root, path))).isDirectory())
        return stream.end('{"isDir":true}');
      return stream.end(JSON.stringify(await v.stat(path)));
    }
    case "read":
      return stream.end(await v.read(path, { maxBytes: Number(h.max) }));
    case "range":
      return stream.end(
        await v.readRange(path, Number(h.offset), Number(h.length)),
      );
    case "remove":
    case "commit": {
      if (name !== process.argv[3]) throw Error("Read-only volume");
      if (h.op === "remove") {
        await v.unlink(path);
        return stream.end();
      }
      const content = await body(stream, VOLUME_MAX_BYTES);
      const segments = path.split("/");
      for (let i = 1; i < segments.length; i++)
        await v.mkdir(segments.slice(0, i).join("/")).catch((e) => {
          if (e.code !== "EEXIST") throw e;
        });
      return stream.end(
        await v.commit(path, content, {
          version: h.version === "new" ? null : String(h.version),
        }),
      );
    }
    default:
      throw Error("Unknown file operation");
  }
}
async function shell(stream: ServerHttp2Stream) {
  const { command, cwd, stdin, timeout, max } = JSON.parse(
    (await body(stream, 16 << 20)).toString(),
  );
  const dir = cwd === "/" ? root : join(root, validateVolumePath(cwd.slice(1)));
  const child = spawn("/bin/bash", ["--noprofile", "--norc", "-c", command], {
    cwd: dir,
    detached: process.platform !== "win32",
  });
  children.add(child);
  const out: Buffer[] = [],
    err: Buffer[] = [];
  let timedOut = false,
    stdoutLimited = false,
    stderrLimited = false;
  const timer = setTimeout(() => {
    timedOut = true;
    kill(child);
  }, timeout);
  stream.once("close", () => {
    if (children.has(child)) kill(child);
  });
  for (const [source, target] of [
    [child.stdout, out],
    [child.stderr, err],
  ] as const) {
    let left = max;
    source.on("data", (data: Buffer) => {
      if (left > 0) target.push(data.subarray(0, left));
      left -= data.length;
      if (left < 0) {
        if (target === out) stdoutLimited = true;
        else stderrLimited = true;
        kill(child);
      }
    });
  }
  child.once("error", () => stream.close());
  child.stdin.on("error", () => {});
  child.stdin.end(stdin);
  child.on("exit", () => kill(child));
  child.once("close", (exitCode, signal) => {
    clearTimeout(timer);
    children.delete(child);
    stream.end(
      JSON.stringify({
        exitCode: exitCode ?? 1,
        timedOut,
        signal,
        stdoutLimited,
        stderrLimited,
        outputLimited: stdoutLimited || stderrLimited,
        stdout: Buffer.concat(out).toString(),
        stderr: Buffer.concat(err).toString(),
      }),
    );
  });
}

const server = createServer({ settings: { maxConcurrentStreams: 128 } });
const children = new Set<ChildProcess>();
function kill(child: ChildProcess) {
  if (!child.pid) return;
  try {
    process.kill(-child.pid, "SIGKILL");
  } catch {
    child.kill("SIGKILL");
  }
}
function start(args: string[], ptc = false) {
  const child = spawn(process.execPath, args, {
    detached: process.platform !== "win32",
    stdio: ptc
      ? [
          "ignore",
          "pipe",
          "pipe",
          "ignore",
          "ignore",
          "ignore",
          "ignore",
          "pipe",
        ]
      : ["pipe", "pipe", "inherit"],
    env: ptc
      ? {
          DSH_SUBPROCESS_CONTROL: "pipe",
          PATH: process.env.PATH,
          TMPDIR: process.env.TMPDIR,
          TMP: process.env.TMP,
          TEMP: process.env.TEMP,
        }
      : process.env,
  });
  children.add(child);
  child.on("exit", () => kill(child));
  child.on("close", () => children.delete(child));
  for (const stream of child.stdio) stream?.on("error", () => kill(child));
  return child;
}
const asset = (name: string) => fileURLToPath(new URL(name, import.meta.url));
type Pipes = Partial<
  Record<"stdout" | "stderr" | "status" | "control", ServerHttp2Stream>
> & { heap?: number; limit?: number };
const pending = new Map<string, Pipes>();
server.on("stream", (stream, headers) => {
  stream.on("error", () => stream.destroy());
  const path = headers[":path"];
  if (path === "/files" || path === "/bash") {
    const work = path === "/files" ? files(stream, headers) : shell(stream);
    void work.catch((error) => {
      if (stream.destroyed) return;
      if (!stream.headersSent)
        stream.respond({
          ":status":
            error instanceof VolumeFileNotFoundError || error.code === "ENOENT"
              ? 404
              : 400,
        });
      stream.end();
    });
    return;
  }
  if (path === "/terminal-env" || path === "/which" || path === "/exec") {
    const work =
      path === "/terminal-env"
        ? handleTerminalEnv(stream)
        : path === "/which"
          ? handleWhich(stream)
          : handleExec(stream, root, children, kill);
    void work.catch(() => {
      if (stream.destroyed) return;
      if (!stream.headersSent) stream.respond({ ":status": 400 });
      stream.end();
    });
    return;
  }
  if (path === "/terminal")
    return handleTerminal(stream, root, children, kill);
  if (path === "/root") return stream.end(root);
  if (path === "/cwd") return stream.end(process.cwd());
  if (path === "/daemon") {
    const child = start([
      asset("daemon.mjs"),
      "serve",
      "--stdio",
      "--ripgrep",
      process.argv[2],
    ]);
    stream.respond();
    stream.pipe(child.stdin!);
    child.stdout!.pipe(stream);
    stream.on("close", () => kill(child));
    child.on("error", () => stream.close());
    return;
  }
  const match = path?.match(/^\/ptc\/(\d+)\/(stdout|stderr|status|control)$/);
  if (!match) return stream.close();
  const [, id, name] = match;
  const pipes = pending.get(id) ?? {};
  pending.set(id, pipes);
  if (name === "control") {
    pipes.heap = Number(headers.heap);
    pipes.limit = Number(headers.limit);
  }
  pipes[name as "control" | "stdout" | "stderr" | "status"] = stream;
  stream.respond();
  const { stdout, stderr, status, control } = pipes;
  if (!stdout || !stderr || !status || !control) return;
  pending.delete(id);
  const { heap = 0, limit = 0 } = pipes;
  if (
    !Number.isSafeInteger(heap) ||
    heap < 1 ||
    !Number.isSafeInteger(limit) ||
    limit < 1
  ) {
    stdout.end();
    stderr.end();
    control.end();
    status.end("1");
    return;
  }
  const child = start(
    [
      "--max-old-space-size=" + heap,
      "--experimental-vm-modules",
      asset("ptc.mjs"),
      String(limit),
    ],
    true,
  );
  const channel = child.stdio.at(7) as Duplex;
  child.stdout!.pipe(stdout);
  child.stderr!.pipe(stderr);
  control.pipe(channel).pipe(control);
  const stop = () => {
    if (children.has(child)) kill(child);
  };
  status.on("end", stop).on("close", stop).resume();
  child.on("error", () => {
    stderr.end();
    stdout.end();
    control.end();
  });
  child.once("close", (code) => {
    status.end(String(code ?? 1));
    control.end();
  });
});
const pipe = Duplex.from({ readable: process.stdin, writable: process.stdout });
function end() {
  killAllTerminals();
  for (const child of children) kill(child);
  pipe.destroy();
}
server.on("sessionError", end);
pipe.on("error", end).on("close", end);
process.stdin.on("end", end);
process.on("SIGTERM", end);
server.emit("connection", pipe);
