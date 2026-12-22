import { liveView } from "./live-view.js";
import { connect, type ClientHttp2Stream } from "node:http2";
import { Duplex } from "node:stream";
import { resolveRgPath } from "@deepseek-ai/dsh-util-ripgrep";
import type { SubprocessHandle } from "@deepseek-ai/dsh-subprocess";
import type { World, HostOptions } from "./host.js";

async function text(stream: ClientHttp2Stream) {
  stream.setEncoding("utf8");
  let result = "";
  for await (const b of stream) {
    result += b;
    if (result.length > 8192) throw Error("来宾响应过长");
  }
  return result;
}

export async function openGuest(w: World, options: HostOptions) {
  if (w.guest) return w.guest;
  if (w.failed || w.terminal || w.stop || w.busy)
    throw Error("沙盒执行环境不可用");
  const mac = w.box.backend.name === "macos";
  const node =
    options.node ??
    (mac
      ? process.execPath
      : w.box.backend.name === "docker"
        ? "node"
        : "/run/best/node");
  const rg = options.ripgrep ?? (mac ? await resolveRgPath() : "/usr/bin/rg");
  if (w.guest) return w.guest;
  if (w.failed || w.terminal || w.stop || w.busy)
    throw Error("沙盒执行环境已被占用");
  const p = w.session.startProcess(
    [
      node,
      w.cwd === "/" ? "dsh-runtime/guest.mjs" : "../dsh-runtime/guest.mjs",
      rg,
      w.capabilities.writable ? w.cwd.slice(1) : "",
    ],
    {
      cwd: w.cwd,
      timeout: 3600,
      maxOutputBytes: 32 << 20,
    },
  );
  const pipe = Duplex.from({ readable: p.stdout, writable: p.stdin });
  const session = connect("http://localhost", { createConnection: () => pipe });
  session.on("error", () => pipe.destroy());
  const request = (path: string, headers: Record<string, string> = {}) => {
    const stream = session.request(
      { ":path": path, ":method": "POST", ...headers },
      { endStream: false },
    );
    stream.on("error", () => {});
    return stream;
  };
  const cwd = request("/cwd");
  cwd.end();
  const ready = text(cwd).then((s) => {
    if (!s.startsWith("/") || s.includes("\0")) throw Error("来宾工作目录无效");
    return s;
  });
  void ready.catch(() => {});
  let next = 0;
  const workers = new Set<number>();
  const finished = p.result
    .then((r) => {
      if (r.exitCode !== 0 || r.outputLimited || r.timedOut)
        throw Error("DSH 来宾进程未正常退出，工作区可能未同步");
    })
    .catch((e) => {
      w.failed = true;
      throw e;
    })
    .finally(() => {
      session.destroy();
      if (w.stop === stop) {
        delete w.stop;
        delete w.guest;
      }
    });
  void finished.catch(() => {});
  const stop = async () => {
    session.destroy();
    if (!p.stdin.destroyed) p.stdin.end();
    const timer = setTimeout(p.kill, 8000);
    try {
      await finished;
    } finally {
      clearTimeout(timer);
    }
  };
  const guest: Guest = {
    ready,
    workers,
    view: liveView(w, request),
    daemon: () => request("/daemon"),
    spawn(heap, limit) {
      // Four streams per worker. Keep capacity for daemon and nested calls.
      if (workers.size >= 30) throw Error("本实例的 PTC 并发数已满");
      const id = ++next;
      const path = "/ptc/" + id + "/";
      const stdout = request(path + "stdout"),
        stderr = request(path + "stderr"),
        status = request(path + "status");
      stdout.end();
      stderr.end();
      const control = request(path + "control", {
        heap: String(heap),
        limit: String(limit),
      });
      workers.add(id);
      const done = text(status)
        .then((value) => ({ exitCode: value === "0" ? 0 : 1, signal: null }))
        .catch(() => ({ exitCode: 1, signal: null }))
        .finally(() => {
          workers.delete(id);
          status.end();
        });
      void done.catch(() => {});
      return {
        stdin: undefined,
        stdout,
        stderr,
        control,
        collected: {},
        done,
        terminate() {
          if (!status.destroyed && !status.writableEnded) status.end();
        },
        async waitForExit(signal) {
          if (signal?.aborted) return false;
          let cancel: () => void;
          const abort = new Promise<boolean>((resolve) => {
            cancel = () => resolve(false);
            signal?.addEventListener("abort", cancel, { once: true });
          });
          try {
            return await Promise.race([done.then(() => true), abort]);
          } finally {
            signal?.removeEventListener("abort", cancel!);
          }
        },
      };
    },
  };
  w.stop = stop;
  w.guest = guest;
  return guest;
}
export type Guest = {
  view: ReturnType<typeof liveView>;
  ready: Promise<string>;
  workers: Set<number>;
  daemon(): ClientHttp2Stream;
  spawn(heap: number, limit: number): SubprocessHandle;
};
