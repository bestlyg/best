import type {
  TerminalBackend,
  TerminalBackendSession,
  TerminalSessionStatus,
} from "@deepseek-ai/dsh-terminal";
import { createInterface } from "node:readline";
import { setTimeout as sleep } from "node:timers/promises";
import { StringDecoder } from "node:string_decoder";
import { logical, type SandboxHost } from "./host.js";

// Runs inside the guest. Never open a terminal on the SDK host. Signals are
// acknowledged only after the kernel identifies and signals the foreground group.
const helper = String.raw`
import os,pty,signal,select,sys,base64,json
pid,fd=pty.fork()
if pid==0:
    os.execv("/bin/bash",["bash","--noprofile","--norc","-i"])
def reply(**kw):
    print(json.dumps(kw),flush=True)
reply(pid=pid)
pending=b""
try:
    while True:
        ready,_,_=select.select([0,fd],[],[])
        if fd in ready:
            try: data=os.read(fd,8192)
            except OSError: break
            if not data: break
            reply(data=base64.b64encode(data).decode())
        if 0 in ready:
            data=os.read(0,65536)
            if not data: break
            pending+=data
            while b"\n" in pending:
                line,pending=pending.split(b"\n",1)
                msg=json.loads(line)
                if "signal" in msg:
                    group=os.tcgetpgrp(fd)
                    if group<=0: raise RuntimeError()
                    os.killpg(group,getattr(signal,msg["signal"]))
                    reply(ack=msg["id"],group=group)
                else:
                    data=msg["text"].encode()
                    while data: data=data[os.write(fd,data):]
finally:
    os.close(fd)
    if not os.waitpid(pid,os.WNOHANG)[0]:
        try: os.kill(pid,signal.SIGKILL)
        except ProcessLookupError: pass
        os.waitpid(pid,0)
`;
export function terminalBackend(host: SandboxHost): TerminalBackend {
  return {
    type: "best-sandbox",
    async spawn(spec) {
      spec.signal?.throwIfAborted();
      return host.withSession(spec.owner.session.id, async (w) => {
        if (w.stop || w.busy || w.stats.running)
          throw Error("执行环境已被占用，请在两轮之间打开终端");
        const cwd = logical(w, spec.cwd ?? ".");
        const p = w.session.startProcess(
          ["python3", "-I", "-u", "-c", helper],
          {
            cwd,
            timeout: 3600,
            maxOutputBytes: 32 << 20,
          },
        );
        w.terminal = true;
        let state: TerminalSessionStatus = { kind: "running" },
          scroll = "",
          dropped = false,
          active = false,
          delta = "",
          last = 0,
          seq = 0;
        const ready = Promise.withResolvers<number>();
        const decoder = new StringDecoder();
        const waiting = new Map<number, (pgid: number) => void>();
        const lines = createInterface({ input: p.stdout });
        lines.on("line", (line) => {
          try {
            const frame = JSON.parse(line);
            if (frame.pid) ready.resolve(frame.pid);
            if (frame.ack) waiting.get(frame.ack)?.(frame.group);
            if (frame.data) {
              const text = decoder.write(Buffer.from(frame.data, "base64"));
              last = Date.now();
              if (scroll.length + text.length > 65536) dropped = true;
              scroll = (scroll + text).slice(-65536);
              if (active) delta = (delta + text).slice(-65536);
            }
          } catch {
            p.kill();
          }
        });
        const done = p.result
          .then(
            (r) => {
              state = { kind: "exited", exitCode: r.exitCode, signal: null };
              if (r.exitCode) throw Error("终端未正常退出");
            },
            () => {
              state = { kind: "exited", exitCode: null, signal: null };
              throw Error("终端已取消");
            },
          )
          .finally(() => {
            ready.reject(
              Error("无法启动 PTY，请检查来宾的 Python 3 和伪终端支持"),
            );
            w.terminal = false;
            delete w.stop;
          });
        void done.catch(() => {});
        const close = async () => {
          p.stdin.end();
          const timer = setTimeout(p.kill, 3000);
          try {
            await done;
          } finally {
            clearTimeout(timer);
          }
        };
        w.stop = close;
        const abort = () => p.kill();
        spec.signal?.addEventListener("abort", abort, { once: true });
        let pid: number;
        try {
          pid = await ready.promise;
        } finally {
          spec.signal?.removeEventListener("abort", abort);
        }
        const session: TerminalBackendSession = {
          pid,
          motd: scroll,
          status: () => state,
          close,
          read({ offset = 0, count = 100 }) {
            const lines = scroll.split("\n"),
              end = Math.max(0, lines.length - offset),
              start = Math.max(0, end - count);
            return {
              text: lines.slice(start, end).join("\n"),
              totalLines: lines.length,
              lineBegin: offset,
              lineEnd: lines.length - start,
              truncated: dropped || start > 0,
            };
          },
          async signal(signal) {
            if (
              !["SIGINT", "SIGTERM", "SIGKILL", "SIGTSTP", "SIGHUP"].includes(
                signal,
              ) ||
              state.kind !== "running"
            )
              throw Error("无效终端信号");
            const id = ++seq,
              ack = Promise.withResolvers<number>();
            waiting.set(id, ack.resolve);
            const timer = setTimeout(
              () => ack.reject(Error("终端信号未确认")),
              3000,
            );
            try {
              p.stdin.write(JSON.stringify({ id, signal }) + "\n");
              return { delivered: true, targetPgid: await ack.promise };
            } finally {
              clearTimeout(timer);
              waiting.delete(id);
            }
          },
          startSend({ text, submit, signal }) {
            signal?.throwIfAborted();
            if (
              active ||
              state.kind !== "running" ||
              Buffer.byteLength(text) > 65536
            )
              throw Error("终端不可用或输入过长");
            active = true;
            delta = "";
            last = Date.now();
            const start = last;
            p.stdin.write(
              JSON.stringify({ text: text + (submit ? "\r" : "") }) + "\n",
            );
            let settled = false;
            const cancel = () => {
              if (settled) return false;
              void session.signal("SIGINT").catch(() => {});
              return true;
            };
            signal?.addEventListener("abort", cancel, { once: true });
            return {
              cancel,
              readOutput() {
                const text = delta;
                delta = "";
                return { delta: text, truncated: dropped };
              },
              done: (async () => {
                try {
                  while (
                    state.kind === "running" &&
                    Date.now() - last < 400 &&
                    Date.now() - start < 15000
                  )
                    await sleep(50);
                  return {
                    viewport: delta,
                    waitReason:
                      state.kind !== "running"
                        ? ("session_exit" as const)
                        : Date.now() - start >= 15000
                          ? ("timeout" as const)
                          : ("inferred_idle" as const),
                    sessionStatus: state,
                    truncated: dropped,
                  };
                } finally {
                  active = false;
                  settled = true;
                  signal?.removeEventListener("abort", cancel);
                }
              })(),
            };
          },
        };
        return session;
      });
    },
  };
}
