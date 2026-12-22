import { resourceLimits, type ResourceLimits } from "./limits.mjs";
import { checkOptions } from "./options.mjs";
import { spawn } from "node:child_process";
import { createInterface } from "node:readline";
import {
  type BackendFrame,
  type BackendFileTree,
  type BackendReply,
  type BackendDispatch,
  BackendExecution,
} from "./contracts.mjs";
export function wire(v: unknown) {
  const line = JSON.stringify(v) + "\n";
  if (Buffer.byteLength(line) > 64 * 1024 * 1024)
    throw Error("Encoded frame exceeds 64 MiB limit");
  return line;
}
export async function reply(
  dispatch: BackendDispatch,
  msg: Record<string, unknown>,
) {
  try {
    const data = wire({ value: (await dispatch(msg)) ?? null });
    if (Buffer.byteLength(data) < 4194304) return data;
  } catch {}
  return '{"error":true}\n';
}
function connect(argv: string[], persistent: boolean, stopOnEof: boolean) {
  const child = spawn(argv[0], argv.slice(1), { stdio: "pipe" });
  const closed = new Promise<number | null>((resolve, reject) => {
    child.on("error", reject);
    child.on("close", resolve);
  });
  // A missing executable can reject before the line reader ends.
  void closed.catch(() => {});
  let error = "";
  child.stderr.on("data", (chunk) => {
    if (error.length < 8192) error += chunk;
  });
  child.stdin.on("error", () => {});
  const lines = createInterface({ input: child.stdout, crlfDelay: Infinity });
  const iterator = lines[Symbol.asyncIterator]();
  let stopped = false;
  const stop = () => {
    if (stopped) return;
    stopped = true;
    if (!stopOnEof && !persistent && process.platform !== "win32")
      child.kill("SIGTERM");
    // An execution worker blocked on a callback needs EOF to unwind and drop its view.
    child.stdin.end();
    setTimeout(() => child.kill("SIGKILL"), 4000).unref();
  };
  return {
    child,
    closed,
    iterator,
    stop,
    diagnostic: () => error.slice(0, 300),
  };
}

/** A single serialized execution channel. Broken requests are never replayed. */
export class ExecutionPipe extends BackendExecution {
  private pipe?: ReturnType<typeof connect>;
  private readonly argv: string[];
  private readonly persistent: boolean;
  private readonly stopOnEof: boolean;
  private busy = false;

  constructor(
    argv: readonly string[],
    options: { persistent?: boolean; stopOnEof?: boolean } = {},
  ) {
    super();
    checkOptions(options, ["persistent", "stopOnEof"]);
    for (const value of [options.persistent, options.stopOnEof])
      if (value !== undefined && typeof value !== "boolean")
        throw TypeError("Expected boolean pipe options");
    if (
      !Array.isArray(argv) ||
      !argv[0] ||
      argv.some((arg) => typeof arg !== "string" || arg.includes("\0"))
    )
      throw TypeError("Expected a trusted executable and argument list");
    this.argv = [...argv];
    this.persistent = options.persistent ?? false;
    this.stopOnEof = options.stopOnEof ?? false;
  }
  override async close(): Promise<void> {
    await this.stop(true);
  }
  private async stop(check: boolean) {
    const active = this.pipe;
    this.pipe = undefined;
    if (active) {
      if (active.child.exitCode === null && !active.child.signalCode)
        active.stop();
      const status = await active.closed.catch(() => null);
      if (check && this.persistent && status !== 0)
        throw Error("Execution pipe cleanup could not be confirmed");
    }
  }
  async run<T extends BackendFrame>(
    frame: T,
    dispatch: BackendDispatch,
    signal: AbortSignal,
  ): Promise<BackendReply> {
    signal.throwIfAborted();
    if (this.busy) throw Error("Execution pipe busy");
    const current = (this.pipe ??= connect(
      this.argv,
      this.persistent,
      this.stopOnEof,
    ));
    this.busy = true;
    const { child, closed, iterator, stop } = current;
    signal.addEventListener("abort", stop, { once: true });
    let keep = false;
    try {
      child.stdin.write(wire(frame));
      for (;;) {
        const { value: line, done } = await iterator.next();
        if (done) break;
        if (line.length > 67108864) throw Error("Response limit");
        const msg = JSON.parse(line);
        if (msg.result) {
          if (!this.persistent && (await closed)) break;
          signal.throwIfAborted();
          keep = this.persistent;
          return msg.result;
        }
        // A host callback can outlive its execution. Never deliver a late
        // response to a cancelled or subsequently reopened pipe.
        signal.throwIfAborted();
        let cancel!: () => void;
        const aborted = new Promise<never>((_, reject) => {
          cancel = () => reject(signal.reason);
          signal.addEventListener("abort", cancel, { once: true });
        });
        try {
          const response = await Promise.race([reply(dispatch, msg), aborted]);
          signal.throwIfAborted();
          child.stdin.write(response);
        } finally {
          signal.removeEventListener("abort", cancel);
        }
      }
      await closed;
      signal.throwIfAborted();
      throw Error("Runtime failed: " + current.diagnostic());
    } finally {
      signal.removeEventListener("abort", stop);
      try {
        if (!keep) await this.stop(false);
      } finally {
        this.busy = false;
      }
    }
  }
}

/** Exchange one frame with a trusted protocol process, without a shell or retry. */
export async function executeProcess<T extends BackendFrame>(
  argv: readonly string[],
  frame: T,
  dispatch: BackendDispatch,
  signal: AbortSignal,
  options: { stopOnEof?: boolean } = {},
): Promise<BackendReply> {
  checkOptions(options, ["stopOnEof"]);
  return new ExecutionPipe(argv, { stopOnEof: options.stopOnEof }).run(
    frame,
    dispatch,
    signal,
  );
}

/** Materialize one synchronized mount in a private, empty directory owned by the caller. */
export async function stageFiles(
  root: string,
  files: BackendFileTree,
  limits: ResourceLimits = {},
): Promise<void> {
  if (!files || typeof files !== "object" || Array.isArray(files))
    throw TypeError("Expected a synchronized file tree");
  const { stage } = await import("./execution.mjs");
  await stage(root, files, resourceLimits(limits), undefined, true);
}

/** Read a complete synchronized mount after all writers have stopped. */
export async function collectFiles(
  root: string,
  limits: ResourceLimits = {},
): Promise<BackendFileTree> {
  const { collect } = await import("./execution.mjs");
  return collect(root, {}, resourceLimits(limits));
}
