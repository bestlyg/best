import type { Context } from "@deepseek-ai/cordis";
import { posix } from "node:path";
import { z } from "zod";
import type { NativeServices, Session } from "./exec-host.js";
import { serial, type SandboxHost, type World } from "./host.js";

// DSH still owns the tool, input schema, pre-execute policy, escalation, jobs
// and rendering. This executor handles ordinary workspace calls only.
const call = z.strictObject({
  command: z.string().refine((v) => !!v.trim() && !v.includes("\0")),
  description: z.string().trim().min(1).optional(),
  workdir: z.string().min(1).optional(),
  timeoutMs: z.number().int().positive().optional(),
  run_in_background: z.boolean().optional(),
});
type Execution = {
  agent?: { session: Session; id?: string };
  definition?: { host?: string; parameters?: Record<string, unknown> };
  host?: { id: string; cwd?: string };
  arguments?: unknown;
  signal?: AbortSignal;
  callId?: string;
  rootCallId?: string;
};
type Jobs = {
  start(spec: {
    kind: "bash";
    label: string;
    owner: string;
    toolCall: { callId: string; rootCallId: string };
    run(job: {
      append(text: string, opts: { channel: string; gapBefore?: true }): void;
    }): {
      cancel(): void;
      done: Promise<{
        status: "completed" | "failed" | "killed";
        detail: string;
        exitCode?: number;
      }>;
    };
  }): string;
};

function workspaceShell(w: World) {
  // Read-only also forbids writes to temporary directories. A guest with a
  // writable TMPDIR cannot provide that contract on its own.
  return (
    w.policy.mode === "workspace-write" &&
    !w.policy.additionalWritableRoots?.length &&
    ["macos", "docker"].includes(w.box.backend.name) &&
    w.stats.mounts.every(
      (p) => p === w.writeMount || w.session.scope.permissions.denies(p, true),
    )
  );
}

export async function nativeBash(
  ctx: Context,
  host: SandboxHost,
  services: NativeServices,
  exec: Execution,
  next: () => Promise<unknown>,
) {
  const { host: target, agent, signal, definition } = exec;
  const parsed = call.safeParse(exec.arguments);
  // An explicit approval request, an unsupported argument, or a runner that
  // can enforce the policy stays with the original DSH implementation.
  if (
    !target ||
    !agent ||
    !signal ||
    definition?.host !== "bound" ||
    !parsed.success
  )
    return next();
  const args = parsed.data;
  const policy = () =>
    services.sandboxPolicy.resolve({ session: agent.session });
  const id = agent.session.id;
  const w = await host.live(id);
  if (!w || !workspaceShell(w) || !w.guest) return next();
  const guest = w.guest;
  const cap = await services.execHosts.capabilities(
    services.execHosts.handle(target.id),
    { signal },
  );
  if (cap.sandbox?.enforcement !== "none" || cap.sandbox.runners?.length !== 0)
    return next();
  const ready = await guest.ready;
  const guestRoot = await guest.root;
  const base = target.cwd ?? cap.cwd;
  if (cap.cwd !== ready || base !== ready)
    throw Error("来宾工作目录与当前会话不一致");
  const cwd = posix.resolve(base, args.workdir ?? ".");
  const under = (parent: string, child: string) =>
    child === parent || child.startsWith(parent === "/" ? "/" : parent + "/");
  let logical: string;
  if (w.cwd !== "/" && under(ready, cwd)) {
    const rel = posix.relative(ready, cwd);
    logical = rel ? posix.join(w.cwd, rel) : w.cwd;
  } else if (under(guestRoot, cwd)) {
    const rel = posix.relative(guestRoot, cwd);
    logical = rel ? "/" + rel : "/";
  } else {
    throw Error("Bash 工作目录超出已授权挂载");
  }
  const root = "/" + logical.split("/")[1];
  if (
    (!(w.cwd === "/" && logical === "/") && !w.stats.mounts.includes(root)) ||
    root === "/dsh-runtime" ||
    w.session.scope.permissions.denies(logical)
  )
    throw Error("Bash 工作目录超出已授权挂载");
  const verify = async () => {
    const p = policy();
    if (
      p.sessionId !== id ||
      p.mode !== "workspace-write" ||
      p.workspaceRoot !== w.policy.workspaceRoot ||
      p.additionalWritableRoots?.length ||
      host.local(id) ||
      (await host.live(id)) !== w ||
      w.guest !== guest ||
      w.terminal ||
      w.failed ||
      !workspaceShell(w)
    )
      throw Error("沙盒权限或执行环境已变化");
  };
  await verify();
  signal.throwIfAborted();
  const shell = ctx.get("shell");
  if (!shell) throw Error("DSH Bash 服务不可用");
  const spec = shell.resolve({
    command: args.command,
    ...(args.timeoutMs !== undefined ? { timeoutMs: args.timeoutMs } : {}),
    sandboxPolicy: policy(),
  });
  if (
    !Number.isSafeInteger(spec.timeoutMs) ||
    spec.timeoutMs <= 0 ||
    !Number.isSafeInteger(spec.stdoutMaxBytes) ||
    spec.stdoutMaxBytes <= 0
  )
    throw Error("无效的执行限制");
  const timeoutMs = Math.min(
    spec.timeoutMs,
    (w.session.scope.limits.timeout ?? 3600) * 1000,
  );
  const execute = (abort: AbortSignal) =>
    serial(w, async () => {
      await verify();
      abort.throwIfAborted();
      const r = await guest.view.bash(spec, logical, abort);
      abort.throwIfAborted();
      w.stats.stdoutBytes += Buffer.byteLength(r.stdout);
      w.stats.stderrBytes += Buffer.byteLength(r.stderr);
      return {
        kind: "foreground",
        cwd,
        exitCode: r.signal ? null : r.exitCode,
        signal: r.signal,
        timedOut: r.timedOut,
        aborted: false,
        timeoutMs,
        stdout: { text: r.stdout, truncated: r.stdoutLimited },
        stderr: { text: r.stderr, truncated: r.stderrLimited },
        sandbox: { mode: "workspace-write", denied: false, remote: true },
      };
    });
  if (!args.run_in_background)
    return { isError: false, value: await execute(signal) };
  const jobs = ctx.get("jobs" as never) as Jobs | undefined;
  if (
    !jobs ||
    !definition.parameters?.run_in_background ||
    !agent.id ||
    !exec.callId ||
    !exec.rootCallId
  )
    return next();
  const jobId = jobs.start({
    kind: "bash",
    label: spec.command,
    owner: agent.id,
    toolCall: { callId: exec.callId, rootCallId: exec.rootCallId },
    run(job) {
      const control = new AbortController();
      return {
        cancel: () => control.abort(),
        done: execute(control.signal).then(
          (r) => {
            for (const channel of ["stdout", "stderr"] as const)
              job.append(r[channel].text, {
                channel,
                ...(r[channel].truncated ? { gapBefore: true as const } : {}),
              });
            if (r.timedOut || r.stdout.truncated || r.stderr.truncated)
              return {
                status: "failed" as const,
                detail: "Bash exceeded time or output limit",
              };
            if (r.signal)
              return {
                status: "killed" as const,
                detail: "signal: " + r.signal,
              };
            return {
              status: "completed" as const,
              detail: "exit code: " + r.exitCode,
              exitCode: r.exitCode,
            };
          },
          () =>
            control.signal.aborted
              ? { status: "killed" as const, detail: "Cancelled" }
              : { status: "failed" as const, detail: "Sandbox command failed" },
        ),
      };
    },
  });
  return { isError: false, value: { kind: "background", jobId, cwd } };
}
