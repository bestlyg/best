import { files as liveFiles } from "./live-view.js";
import type { Context } from "@deepseek-ai/cordis";
import {
  ShellExecutor,
  type ShellExecRequest,
  type ShellExecSpec,
  type ShellExecution,
  type ShellRunResult,
} from "@deepseek-ai/dsh-shell";
import {
  FileSystem,
  FsError,
  FsVersion,
  FsTargetKey,
  type FsTarget,
  type FsWriteIntent,
  type FsEditRequest,
  type FsMoveOutcome,
  type FsInfo,
} from "@deepseek-ai/dsh-fs";
import { applyHunks, type PatchHunk } from "@deepseek-ai/dsh-fs-patch";
import type { SandboxExecutionPolicy as Policy } from "@deepseek-ai/dsh-sandbox";
import { createHash } from "node:crypto";
import { posix } from "node:path";
import { logical, serial, SandboxHost, type World } from "./host.js";
import { VOLUME_MAX_BYTES, VolumeFileNotFoundError } from "best-sandbox";

function policyMatches(host: SandboxHost, w: World, p?: Policy) {
  if (
    p &&
    (p.mode !== w.policy.mode ||
      p.workspaceRoot !== w.policy.workspaceRoot ||
      (p.sessionId && host.root(p.sessionId) !== w.scope))
  )
    throw Error("DSH 权限或工作区已变化");
}
export class SandboxShell extends ShellExecutor {
  constructor(
    ctx: Context,
    private host: SandboxHost,
    private mode: Policy["mode"],
  ) {
    super(ctx);
  }
  get sandboxMode() {
    return this.mode;
  }
  get program() {
    return { dialect: "bash" as const, executable: "bash" };
  }
  resolve(request: ShellExecRequest): ShellExecSpec {
    const timeoutMs = request.timeoutMs ?? 30000,
      stdoutMaxBytes = request.stdoutMaxBytes ?? 1048576;
    if (
      !Number.isSafeInteger(timeoutMs) ||
      timeoutMs <= 0 ||
      !Number.isSafeInteger(stdoutMaxBytes) ||
      stdoutMaxBytes <= 0
    )
      throw Error("无效的执行限制");
    return {
      ...request,
      workdir: request.workdir ?? ".",
      timeoutMs: Math.min(3600000, timeoutMs),
      onExpiry: request.onExpiry ?? "kill",
      stdoutMaxBytes: Math.min(33554432, stdoutMaxBytes),
      sandboxPolicy: request.sandboxPolicy,
    };
  }
  async execute(spec: ShellExecSpec): Promise<ShellExecution> {
    spec.signal?.throwIfAborted();
    const w = await this.host.world();
    policyMatches(this.host, w, spec.sandboxPolicy);
    const stop = new AbortController(),
      signal = spec.signal
        ? AbortSignal.any([spec.signal, stop.signal])
        : stop.signal;
    const cwd = logical(w, spec.workdir);
    let state: ShellRunResult | undefined,
      consumed = false,
      finished = false;
    const sandbox = {
      mode: w.policy.mode,
      denied: false,
      enforcement: "partial" as const,
    };
    const result = serial(w, async (): Promise<ShellRunResult> => {
      const start = { timeoutMs: spec.timeoutMs, signal: null, sandbox };
      try {
        signal.throwIfAborted();
        const r = w.guest
          ? await w.guest.view.bash(spec, cwd, signal)
          : await w.session.bash(spec.command, {
              signal,
              cwd,
              stdin: spec.stdin,
              timeout: spec.timeoutMs / 1000,
              maxOutputBytes: spec.stdoutMaxBytes,
              env: spec.env,
            });
        w.stats.stdoutBytes += Buffer.byteLength(r.stdout);
        w.stats.stderrBytes += Buffer.byteLength(r.stderr);
        return {
          ...start,
          exitCode: r.exitCode,
          timedOut: r.timedOut,
          aborted: false,
          stdout: { text: r.stdout, truncated: r.outputLimited },
          stderr: { text: r.stderr, truncated: r.outputLimited },
        };
      } catch (error) {
        if (!signal.aborted) throw error;
        return {
          ...start,
          aborted: true,
          timedOut: false,
          exitCode: null,
          stdout: { text: "", truncated: false },
          stderr: { text: "", truncated: false },
        };
      }
    });
    const done = result.then(
      (r) => {
        state = r;
        finished = true;
      },
      () => {
        finished = true;
      },
    );
    function reader(key: "stdout" | "stderr") {
      return {
        readFrom(from: number) {
          const output = state?.[key],
            buf = Buffer.from(output?.text ?? "");
          return {
            text: buf.subarray(from).toString(),
            nextOffset: buf.length,
            lossy: output?.truncated ?? false,
          };
        },
      };
    }
    return {
      get status() {
        return !finished
          ? "running"
          : !state || state.aborted || state.timedOut
            ? "killed"
            : "completed";
      },
      get exitCode() {
        return state?.exitCode ?? null;
      },
      signal: null,
      sandbox,
      done,
      result: () => result,
      kill() {
        if (finished || signal.aborted) return false;
        stop.abort();
        return true;
      },
      observed: { stdout: reader("stdout"), stderr: reader("stderr") },
      readOutput() {
        if (!state || consumed) return { delta: "", lossy: false };
        consumed = true;
        return {
          delta: state.stdout.text + state.stderr.text,
          lossy: state.stdout.truncated || state.stderr.truncated,
        };
      },
    };
  }
}

const version = (data: Uint8Array | string) =>
  FsVersion(createHash("sha256").update(data).digest("hex"));
const decode = (data: Uint8Array) => {
  try {
    return new TextDecoder("utf-8", { fatal: true }).decode(data);
  } catch {
    throw new FsError("文件不是 UTF-8", "FS_NOT_TEXT");
  }
};
type Expected = { version: FsVersion };
function patch(before: string, hunks: readonly PatchHunk[]) {
  const applied = applyHunks(before, hunks);
  if (!applied.ok) throw new FsError("补丁上下文不匹配", "FS_PATCH_MISMATCH");
  return applied.after;
}
export class SandboxFiles extends FileSystem {
  constructor(
    ctx: Context,
    private host: SandboxHost,
    private mode: Policy["mode"],
  ) {
    super(ctx);
  }
  get sandboxMode() {
    return this.mode;
  }
  private target(w: World, path: string) {
    return {
      displayPath: path,
      targetKey: FsTargetKey(w.stats.id + ":" + path),
    };
  }
  async resolve(
    path: string,
    opts: { cwd?: string; signal?: AbortSignal } = {},
  ) {
    opts.signal?.throwIfAborted();
    const w = await this.host.world();
    return this.target(w, logical(w, path, opts.cwd));
  }
  processPath(t: FsTarget) {
    return t.displayPath;
  }
  fileUrl(t: FsTarget) {
    return (
      "file://" + t.displayPath.split("/").map(encodeURIComponent).join("/")
    );
  }
  contains(a: FsTarget, b: FsTarget) {
    return (
      a.targetKey === b.targetKey || b.targetKey.startsWith(a.targetKey + "/")
    );
  }
  private path(w: World, t: FsTarget) {
    if (
      t.displayPath.split("/")[1] === "dsh-runtime" ||
      this.target(w, t.displayPath).targetKey !== t.targetKey
    )
      throw new FsError("目标属于其他沙盒", "FS_PERMISSION_DENIED");
    return t.displayPath;
  }
  private async run<T>(
    t: FsTarget,
    signal: AbortSignal | undefined,
    fn: (w: World, path: string) => Promise<T>,
  ) {
    try {
      const w = await this.host.world();
      return await serial(w, () => {
        signal?.throwIfAborted();
        return fn(w, this.path(w, t));
      });
    } catch (e) {
      if (e instanceof FsError) throw e;
      if (signal?.aborted) throw new FsError("已取消", "FS_ABORTED");
      if (e instanceof VolumeFileNotFoundError)
        throw new FsError("文件不存在", "FS_NOT_FOUND");
      throw new FsError(
        "无法访问沙盒文件",
        /denied/i.test(String(e)) ? "FS_PERMISSION_DENIED" : "FS_IO_ERROR",
      );
    }
  }
  async stat(t: FsTarget, signal?: AbortSignal): Promise<FsInfo | undefined> {
    return this.run(t, signal, async (w, p) => {
      try {
        const meta = await liveFiles(w).stat(p);
        if (meta.isDir)
          return { type: "directory", version: version(t.targetKey) };
        if (
          meta.size !== undefined &&
          meta.version &&
          ((w.privateMount && p.startsWith(w.privateMount + "/")) ||
            !w.writeMount ||
            !p.startsWith(w.writeMount + "/") ||
            !w.capabilities.writable)
        )
          return {
            type: "file",
            size: meta.size,
            version:
              w.privateMount && p.startsWith(w.privateMount + "/")
                ? FsVersion(meta.version)
                : version(meta.version),
          };
        if (meta.size !== undefined) {
          if (meta.size > VOLUME_MAX_BYTES)
            throw Error("Metadata digest exceeds limit");
          const digest = createHash("sha256");
          for (let offset = 0; offset < meta.size;) {
            signal?.throwIfAborted();
            const block = await liveFiles(w).readRange(
              p,
              offset,
              Math.min(meta.size - offset, 262144),
            );
            if (!block.length)
              throw new FsError("文件已变化", "FS_STALE_VERSION");
            digest.update(block);
            offset += block.length;
          }
          return {
            type: "file",
            size: meta.size,
            version: FsVersion(digest.digest("hex")),
          };
        }
        const bytes = await liveFiles(w).download(
          p,
          Math.min(
            w.session.scope.limits.volumeFallbackBytes ?? 8388608,
            w.session.scope.limits.ioInflightBytes ?? 33554432,
          ),
        );
        return { type: "file", size: bytes.length, version: version(bytes) };
      } catch (e) {
        if (e instanceof VolumeFileNotFoundError) return;
        throw e;
      }
    });
  }
  async lstat(path: string, opts?: { cwd?: string }, signal?: AbortSignal) {
    return this.stat(await this.resolve(path, opts), signal);
  }
  async readBytes(t: FsTarget, signal: AbortSignal | undefined, max: number) {
    return this.run(t, signal, (w, p) =>
      liveFiles(w).download(p, Math.min(max, VOLUME_MAX_BYTES)),
    );
  }
  async readByteRange(
    t: FsTarget,
    r: { offset: number; length: number },
    signal?: AbortSignal,
  ) {
    if (![r.offset, r.length].every((v) => Number.isSafeInteger(v) && v >= 0))
      throw new FsError("无效读取范围", "FS_IO_ERROR");
    return this.run(t, signal, (w, p) =>
      liveFiles(w).readRange(p, r.offset, r.length),
    );
  }
  async readText(t: FsTarget, signal?: AbortSignal) {
    return decode(await this.readBytes(t, signal, VOLUME_MAX_BYTES));
  }
  async streamText(t: FsTarget, signal?: AbortSignal) {
    const provider = this;
    const info = await this.stat(t, signal);
    if (!info || info.type !== "file")
      throw new FsError("文件不存在", "FS_NOT_FOUND");
    return (async function* () {
      const decoder = new TextDecoder("utf-8", { fatal: true });
      let offset = 0;
      while (offset < info.size!) {
        signal?.throwIfAborted();
        const bytes = await provider.readByteRange(
          t,
          { offset, length: Math.min(262144, info.size! - offset) },
          signal,
        );
        if (!bytes.length) throw new FsError("文件已变化", "FS_STALE_VERSION");
        offset += bytes.length;
        yield decoder.decode(bytes, { stream: true });
      }
      yield decoder.decode();
    })();
  }
  async listDir(t: FsTarget, signal?: AbortSignal) {
    return this.run(t, signal, async (w, p) =>
      (await liveFiles(w).listDir(p))
        .filter((e) => p !== "/" || e.name !== "dsh-runtime")
        .map(({ name, type, size }) => ({
          name,
          type,
          size,
          target: this.target(w, posix.join(p, name)),
        })),
    );
  }
  private async previous(
    w: World,
    p: string,
    expected: FsWriteIntent | Expected | undefined,
    policy?: Policy,
  ) {
    policyMatches(this.host, w, policy);
    if (
      !w.capabilities.writable ||
      !w.writeMount ||
      !p.startsWith(w.writeMount + "/")
    )
      throw new FsError("仅允许修改已授权的工作区", "FS_SANDBOX_DENIED");
    let old: Uint8Array | undefined;
    try {
      old = await liveFiles(w).download(p);
    } catch (e) {
      if (!(e instanceof VolumeFileNotFoundError)) throw e;
    }
    if (expected) {
      if ("kind" in expected && expected.kind === "createIfAbsent") {
        if (old) throw new FsError("文件已存在", "FS_ALREADY_EXISTS");
      } else if (!old || expected.version !== version(old))
        throw new FsError("文件版本已变化", "FS_STALE_VERSION");
    }
    return old;
  }
  async writeBytes(
    t: FsTarget,
    bytes: Uint8Array,
    expected?: FsWriteIntent,
    signal?: AbortSignal,
    policy?: Policy,
  ) {
    return this.run(t, signal, async (w, p) => {
      const old = await this.previous(w, p, expected, policy);
      signal?.throwIfAborted();
      await liveFiles(w).upload(p, bytes, { exclusive: !old });
      return {
        operation: old ? ("update" as const) : ("create" as const),
        version: version(bytes),
      };
    });
  }
  private async change(
    t: FsTarget,
    fn: (before: string | null) => string,
    expected?: FsWriteIntent | Expected,
    signal?: AbortSignal,
    policy?: Policy,
  ) {
    return this.run(t, signal, async (w, p) => {
      const old = await this.previous(w, p, expected, policy);
      const before = old ? decode(old) : null,
        after = fn(before);
      signal?.throwIfAborted();
      await liveFiles(w).writeFile(p, after, { exclusive: !old });
      return {
        operation: old ? ("update" as const) : ("create" as const),
        version: version(after),
        before,
        after,
      };
    });
  }
  writeText(
    t: FsTarget,
    text: string,
    expected?: FsWriteIntent,
    signal?: AbortSignal,
    policy?: Policy,
  ) {
    return this.change(t, () => text, expected, signal, policy);
  }
  private async modify(
    t: FsTarget,
    fn: (before: string) => string,
    expected?: Expected,
    signal?: AbortSignal,
    policy?: Policy,
  ) {
    const result = await this.change(
      t,
      (old) => {
        if (old === null) throw new FsError("文件不存在", "FS_NOT_FOUND");
        return fn(old);
      },
      expected,
      signal,
      policy,
    );
    return { ...result, before: result.before! };
  }
  editText(
    t: FsTarget,
    edit: FsEditRequest,
    expected?: Expected,
    signal?: AbortSignal,
    policy?: Policy,
  ) {
    return this.modify(
      t,
      (before) => {
        const first = before.indexOf(edit.oldString);
        if (!edit.oldString || first < 0)
          throw new FsError("找不到原文", "FS_EDIT_NOT_FOUND");
        if (!edit.replaceAll && before.indexOf(edit.oldString, first + 1) >= 0)
          throw new FsError("多处匹配", "FS_AMBIGUOUS_EDIT");
        return before.replaceAll(edit.oldString, () => edit.newString);
      },
      expected,
      signal,
      policy,
    );
  }
  patchText(
    t: FsTarget,
    hunks: readonly PatchHunk[],
    expected?: Expected,
    signal?: AbortSignal,
    policy?: Policy,
  ) {
    return this.modify(
      t,
      (before) => patch(before, hunks),
      expected,
      signal,
      policy,
    );
  }
  async deleteFile(
    t: FsTarget,
    expected?: Expected,
    signal?: AbortSignal,
    policy?: Policy,
  ) {
    return this.run(t, signal, async (w, p) => {
      const old = await this.previous(w, p, expected, policy);
      if (!old) throw new FsError("文件不存在", "FS_NOT_FOUND");
      const before = decode(old);
      signal?.throwIfAborted();
      await liveFiles(w).remove(p);
      return { before };
    });
  }
  async moveFile(
    a: FsTarget,
    b: FsTarget,
    opts: {
      hunks?: readonly PatchHunk[];
      expectedSource?: Expected;
      expectedDestination?: FsWriteIntent;
    },
    signal?: AbortSignal,
    policy?: Policy,
  ): Promise<FsMoveOutcome> {
    return this.run(a, signal, async (w, p) => {
      const to = this.path(w, b);
      if (p === to) throw new FsError("源与目标相同", "FS_SAME_TARGET");
      const old = await this.previous(w, p, opts.expectedSource, policy);
      if (!old) throw new FsError("文件不存在", "FS_NOT_FOUND");
      const dest = await this.previous(w, to, opts.expectedDestination, policy),
        sourceBefore = decode(old),
        after = opts.hunks ? patch(sourceBefore, opts.hunks) : sourceBefore;
      const destination = {
        operation: dest ? ("update" as const) : ("create" as const),
        before: dest ? decode(dest) : null,
        after,
        version: version(after),
      };
      signal?.throwIfAborted();
      await liveFiles(w).writeFile(to, after, { exclusive: !dest });
      try {
        await liveFiles(w).remove(p);
        return { sourceBefore, destination, sourceDeleted: true as const };
      } catch {
        return {
          sourceBefore,
          destination,
          sourceDeleted: false as const,
          sourceFailure: {
            code: "FS_IO_ERROR" as const,
            message: "目标已写入，源文件未删除",
          },
        };
      }
    });
  }
}
