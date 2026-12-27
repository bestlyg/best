import { liveView } from "./live-view.js";
import { connect, type ClientHttp2Stream } from "node:http2";
import { constants as osConstants } from "node:os";
import { createInterface } from "node:readline";
import { Duplex, PassThrough } from "node:stream";
import { resolveRgPath } from "@deepseek-ai/dsh-util-ripgrep";
import {
  SubprocessExecutableNotFoundError,
  type SubprocessHandle,
  type SubprocessOutcome,
  type SubprocessSpawnSpec,
  type SubprocessTerminalActivity,
  type SubprocessTerminalEnvironment,
  type SubprocessTerminalForeground,
  type SubprocessTerminalHandle,
  type SubprocessTerminalSignal,
  type SubprocessTerminalSpawnSpec,
} from "@deepseek-ai/dsh-subprocess";
import type { World, HostOptions } from "./host.js";

const NL = String.fromCharCode(10);

function signalName(num: number | null | undefined): NodeJS.Signals | null {
  if (!num) return null;
  for (const [name, value] of Object.entries(osConstants.signals)) {
    if (value === num) return name as NodeJS.Signals;
  }
  return null;
}

async function text(stream: ClientHttp2Stream, max = 8192) {
  stream.setEncoding("utf8");
  let result = "";
  for await (const b of stream) {
    result += b;
    if (result.length > max) throw Error("来宾响应过长");
  }
  return result;
}

async function rpcJson<T>(
  stream: ClientHttp2Stream,
  body?: string,
  signal?: AbortSignal,
  max = 1 << 20,
): Promise<{ status: number; data?: T }> {
  const abort = () => stream.close();
  signal?.addEventListener("abort", abort, { once: true });
  try {
    signal?.throwIfAborted();
    let status = 200;
    stream.on("response", (h) => {
      status = Number(h[":status"] ?? 200);
    });
    if (body !== undefined) stream.end(body);
    else stream.end();
    const raw = await text(stream, max);
    signal?.throwIfAborted();
    if (status === 404) return { status };
    if (status !== 200) throw Error("来宾请求失败");
    return { status, data: raw ? (JSON.parse(raw) as T) : undefined };
  } finally {
    signal?.removeEventListener("abort", abort);
    stream.close();
  }
}

export async function openGuest(w: World, options: HostOptions): Promise<Guest> {
  if (w.guest) return w.guest;
  if (w.opening) return w.opening;
  const opening = createGuest(w, options).finally(() => {
    if (w.opening === opening) delete w.opening;
  });
  w.opening = opening;
  return opening;
}

async function createGuest(w: World, options: HostOptions): Promise<Guest> {
  if (w.guest) return w.guest;
  if (w.busy && !w.failed && !w.terminal && !w.stop) await w.queue;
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
      "dsh-runtime/guest.mjs",
      rg,
      w.capabilities.writable && w.writeMount ? w.writeMount.slice(1) : "",
      w.cwd,
    ],
    {
      cwd: "/",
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
  let resolvedCwd: string | undefined;
  const ready = text(cwd).then((s) => {
    if (!s.startsWith("/") || s.includes("\0")) throw Error("来宾工作目录无效");
    resolvedCwd = s;
    return s;
  });
  void ready.catch(() => {});
  const rootStream = request("/root");
  rootStream.end();
  const guestRoot = text(rootStream).then((s) => {
    if (!s.startsWith("/") || s.includes("\0")) throw Error("来宾根目录无效");
    return s;
  });
  void guestRoot.catch(() => {});
  let next = 0;
  let nextTerminal = 0;
  const workers = new Set<number>();
  const terminals = new Set<number>();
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
    get cwd() {
      return resolvedCwd;
    },
    ready,
    root: guestRoot,
    workers,
    terminals,
    view: liveView(w, request),
    daemon: () => request("/daemon"),
    async terminalEnvironment(signal) {
      const res = await rpcJson<SubprocessTerminalEnvironment>(
        request("/terminal-env"),
        undefined,
        signal,
        4096,
      );
      return res.data ?? { platform: "posix", defaultShell: "/bin/bash" };
    },
    async which(command, env, signal) {
      const res = await rpcJson<{ path: string }>(
        request("/which"),
        JSON.stringify({ command, env }),
        signal,
        4096,
      );
      if (res.status === 404 || !res.data?.path)
        throw new SubprocessExecutableNotFoundError(
          `best-sandbox: command ${JSON.stringify(command)} was not found in sandbox`,
        );
      return res.data.path;
    },
    exec(spec) {
      spec.signal?.throwIfAborted();
      const stream = request("/exec");
      const stdinText =
        typeof spec.stdio.stdin === "object" ? spec.stdio.stdin.data : undefined;
      const done = rpcJson<{
        exitCode: number | null;
        signal: NodeJS.Signals | null;
        stdout: string;
        stderr: string;
      }>(
        stream,
        JSON.stringify({
          argv: [...spec.argv],
          cwd: spec.cwd,
          env: spec.env,
          stdin: stdinText,
        }),
        spec.signal,
        4 << 20,
      ).then(
        (res) => ({
          exitCode: res.data?.exitCode ?? null,
          signal: res.data?.signal ?? null,
        }),
        () => ({ exitCode: null, signal: "SIGKILL" as const }),
      );
      void done.catch(() => {});
      return {
        stdin: undefined,
        stdout: undefined,
        stderr: undefined,
        control: undefined,
        collected: {},
        done,
        terminate() {
          if (!stream.destroyed) stream.close();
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
    async terminal(spec, onClose) {
      spec.signal?.throwIfAborted();
      if (terminals.size >= 16) throw Error("本实例的终端数量已满");
      const termId = ++nextTerminal;
      const stream = request("/terminal");
      const output = new PassThrough();
      const readyPid = Promise.withResolvers<number>();
      const outcome = Promise.withResolvers<SubprocessOutcome>();
      const pending = new Map<
        number,
        {
          resolve: (v: { ok: boolean; pgid?: number }) => void;
          reject: (e: Error) => void;
        }
      >();
      let seq = 0;
      let exited = false;
      let settled = false;
      let cleanup: Promise<void> | undefined;
      let activityRevision = 0;
      let activityKey = "";
      terminals.add(termId);
      w.touched = Date.now();
      let closedNotified = false;
      const notifyClosed = () => {
        if (closedNotified) return;
        closedNotified = true;
        terminals.delete(termId);
        w.touched = Date.now();
        onClose?.();
      };
      const failPending = (reason: Error) => {
        for (const p of pending.values()) p.reject(reason);
        pending.clear();
      };
      const finish = (result: SubprocessOutcome) => {
        if (settled) return;
        settled = true;
        exited = true;
        failPending(new Error("terminal process has exited"));
        output.end();
        outcome.resolve(result);
        notifyClosed();
      };
      const rl = createInterface({ input: stream });
      rl.on("line", (line) => {
        let msg: Record<string, unknown>;
        try {
          msg = JSON.parse(line);
        } catch {
          return;
        }
        if (msg.type === "ready") {
          const pid = Number(msg.pid);
          if (Number.isSafeInteger(pid) && pid > 0) readyPid.resolve(pid);
          else readyPid.reject(Error("终端启动失败"));
        } else if (msg.type === "output") {
          w.touched = Date.now();
          const buf = Buffer.from(String(msg.data ?? ""), "base64");
          if (buf.length && !output.writableEnded) output.write(buf);
        } else if (msg.type === "ack") {
          const waiter = pending.get(Number(msg.id));
          if (waiter) {
            pending.delete(Number(msg.id));
            waiter.resolve({
              ok: Boolean(msg.ok),
              ...(typeof msg.pgid === "number" ? { pgid: msg.pgid } : {}),
            });
          }
        } else if (msg.type === "exit") {
          finish({
            exitCode: typeof msg.exitCode === "number" ? msg.exitCode : null,
            signal: signalName(
              typeof msg.signal === "number" ? msg.signal : null,
            ),
          });
        } else if (msg.type === "error") {
          const err = new Error(String(msg.message ?? "终端启动失败"));
          readyPid.reject(err);
          if (!settled) {
            settled = true;
            exited = true;
            failPending(err);
            output.end();
            outcome.reject(err);
            notifyClosed();
          }
        }
      });
      stream.on("close", () => {
        readyPid.reject(Error("终端连接已断开"));
        finish({ exitCode: null, signal: null });
      });
      stream.on("error", (err) => {
        readyPid.reject(err);
        finish({ exitCode: null, signal: null });
      });
      const sendFrame = (frame: object) => {
        if (stream.destroyed || stream.writableEnded)
          throw new Error("terminal process has exited");
        stream.write(JSON.stringify(frame) + NL);
      };
      const callAck = (
        frame: Record<string, unknown>,
        timeoutMs = 5000,
      ): Promise<{ ok: boolean; pgid?: number }> => {
        if (exited || stream.destroyed || stream.writableEnded)
          return Promise.reject(new Error("terminal process has exited"));
        const id = ++seq;
        const waiter = Promise.withResolvers<{ ok: boolean; pgid?: number }>();
        pending.set(id, waiter);
        const timer = setTimeout(() => {
          if (pending.delete(id))
            waiter.reject(new Error("terminal operation timed out"));
        }, timeoutMs);
        try {
          sendFrame({ ...frame, id });
        } catch (err) {
          pending.delete(id);
          clearTimeout(timer);
          return Promise.reject(err);
        }
        return waiter.promise.finally(() => clearTimeout(timer));
      };
      const abort = () => {
        if (!stream.destroyed) stream.close();
      };
      spec.signal?.addEventListener("abort", abort, { once: true });
      let pid: number;
      try {
        sendFrame({
          type: "open",
          argv: [...spec.argv],
          cwd: spec.cwd,
          cols: spec.cols,
          rows: spec.rows,
          env: spec.env,
          terminalType: spec.terminalType,
        });
        pid = await readyPid.promise;
      } catch (err) {
        if (!stream.destroyed) stream.close();
        notifyClosed();
        throw err;
      } finally {
        spec.signal?.removeEventListener("abort", abort);
      }
      const handle: SubprocessTerminalHandle = {
        pid,
        output,
        done: outcome.promise,
        async write(data) {
          if (exited) throw new Error("terminal process has exited");
          w.touched = Date.now();
          const res = await callAck({ type: "write", data });
          if (!res.ok) throw new Error("terminal write failed");
        },
        async resize(cols, rows) {
          if (exited) throw new Error("terminal process has exited");
          const res = await callAck({ type: "resize", cols, rows });
          if (!res.ok) throw new Error("terminal resize failed");
        },
        async inspectForeground(): Promise<
          SubprocessTerminalForeground | undefined
        > {
          if (exited) return undefined;
          try {
            const res = await callAck({ type: "fg" }, 2000);
            if (!res.ok || !res.pgid) return undefined;
            return {
              processGroupId: res.pgid,
              inputWaiting: res.pgid === pid,
            };
          } catch {
            return undefined;
          }
        },
        async inspectActivity(): Promise<SubprocessTerminalActivity> {
          let state: SubprocessTerminalActivity["state"] = "unknown";
          if (exited) {
            state = "idle";
          } else {
            const fg = await handle.inspectForeground();
            if (fg !== undefined) {
              state = fg.processGroupId === pid ? "idle" : "busy";
            }
          }
          if (state !== activityKey) {
            activityKey = state;
            activityRevision++;
          }
          return { state, revision: activityRevision };
        },
        async signalForeground(signal: SubprocessTerminalSignal) {
          if (exited) throw new Error("terminal process has exited");
          const fg = await handle.inspectForeground();
          if (fg === undefined)
            throw new Error(
              `cannot resolve foreground process group for terminal ${pid}`,
            );
          if (signal === "SIGKILL" && fg.processGroupId === pid)
            throw new Error(
              "refusing to SIGKILL the terminal shell; terminate the terminal session instead",
            );
          const res = await callAck({ type: "signal", signal });
          if (!res.ok || !res.pgid)
            throw new Error(`failed to deliver ${signal} to terminal ${pid}`);
          return res.pgid;
        },
        terminate() {
          if (cleanup) return cleanup;
          cleanup = (async () => {
            if (!exited && !stream.destroyed && !stream.writableEnded) {
              try {
                sendFrame({ type: "terminate", graceMs: spec.graceMs });
              } catch {}
            }
            const timer = setTimeout(() => {
              if (!stream.destroyed) stream.close();
            }, Math.max(2000, spec.graceMs + 1500));
            try {
              await outcome.promise.catch(() => {});
            } finally {
              clearTimeout(timer);
              if (!stream.destroyed) stream.close();
              notifyClosed();
            }
          })();
          return cleanup;
        },
      };
      return handle;
    },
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
  readonly cwd?: string;
  view: ReturnType<typeof liveView>;
  ready: Promise<string>;
  root: Promise<string>;
  workers: Set<number>;
  terminals: Set<number>;
  daemon(): ClientHttp2Stream;
  terminalEnvironment(
    signal?: AbortSignal,
  ): Promise<SubprocessTerminalEnvironment>;
  which(
    command: string,
    env?: Readonly<Record<string, string>>,
    signal?: AbortSignal,
  ): Promise<string>;
  exec(spec: SubprocessSpawnSpec): SubprocessHandle;
  terminal(
    spec: SubprocessTerminalSpawnSpec,
    onClose?: () => void,
  ): Promise<SubprocessTerminalHandle>;
  spawn(heap: number, limit: number): SubprocessHandle;
};
