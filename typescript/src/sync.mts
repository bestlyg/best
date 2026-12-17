import {
  BackendExecution,
  type BackendFileTree,
  type BackendFrame,
  SandboxBackend,
  type SessionScope,
} from "./contracts.mjs";
import type { RuntimeKind } from "./runtimes.mjs";
import { INLINE_LIMIT } from "./snapshot.mjs";
import { parts } from "./vfs.mjs";

/** One authorized file snapshot and invocation for a trusted execution service. */
export type SyncRequest = Readonly<{
  scope: SessionScope;
  kind: RuntimeKind;
  code: string;
  entry?: string;
  argv: readonly string[];
  cwd?: string;
  stdin?: string;
  timeout: number;
  maxOutputBytes: number;
  files: Readonly<Record<string, Uint8Array | null>>;
  writableMounts: readonly string[];
}>;

/** Return only changed files and explicit deletions. Omitted paths stay intact. */
export type SyncResult = {
  exitCode: number;
  stdout?: string;
  stderr?: string;
  timedOut?: boolean;
  files?: Readonly<Record<string, Uint8Array | null>>;
  removed?: readonly string[];
};

/** Bridge a trusted isolated job API using absolute paths and bytes, without a local execution process. */
export class SyncBackend extends SandboxBackend {
  readonly name: string = "sync";
  override readonly volumeMode = "sync";
  override readonly supportsCommands = false;
  override readonly supportsNetwork = false;
  override readonly supportsIncremental = false;

  constructor(
    private readonly execute: (
      request: SyncRequest,
      signal: AbortSignal,
    ) => Promise<SyncResult>,
  ) {
    super();
    if (typeof execute !== "function")
      throw TypeError("Expected an async execution callback");
  }

  async open(
    scope: SessionScope,
    signal: AbortSignal,
  ): Promise<BackendExecution> {
    signal.throwIfAborted();
    const limits = scope.limits;
    if (
      limits.cpuSeconds ||
      limits.memoryBytes ||
      limits.processes ||
      limits.scratchBytes
    )
      throw Error("SyncBackend cannot enforce OS limits");
    return BackendExecution.create({
      run: async (frame, _dispatch, signal) => {
        signal.throwIfAborted();
        const files: Record<string, Uint8Array | null> = Object.create(null);
        const writable: string[] = [];
        const check = budget(scope);
        for (const [name, mount] of Object.entries(frame.mounts)) {
          const root = "/" + name;
          if (mount.mode !== "sync")
            throw Error("Expected a synchronized mount");
          if (scope.permissions.denies(root)) continue;
          files[root] = null;
          if (mount.writable) writable.push(root);
          for (const [rel, value] of Object.entries(mount.files)) {
            const data = value === null ? null : Buffer.from(value, "base64");
            check(data);
            files[root + "/" + rel] = data;
          }
        }
        const request: SyncRequest = Object.freeze({
          scope: Object.freeze({ ...scope, env: frame.env ?? scope.env }),
          kind: frame.kind,
          code: frame.code,
          entry: frame.entry,
          argv: frame.argv ?? [],
          cwd: frame.cwd,
          stdin: frame.stdin,
          timeout: frame.timeout,
          maxOutputBytes: frame.maxOutput,
          files: Object.freeze(files),
          writableMounts: Object.freeze(writable),
        });
        const result = await this.execute(request, signal);
        signal.throwIfAborted();
        const {
          exitCode,
          timedOut = false,
          stdout = "",
          stderr = "",
          files: changes = {},
          removed = [],
        } = result;
        if (
          !Number.isInteger(exitCode) ||
          exitCode < 0 ||
          exitCode > 255 ||
          typeof timedOut !== "boolean" ||
          (timedOut && exitCode !== 124) ||
          typeof stdout !== "string" ||
          typeof stderr !== "string" ||
          !changes ||
          typeof changes !== "object" ||
          Array.isArray(changes) ||
          !Array.isArray(removed)
        )
          throw Error("Invalid SyncResult");
        const out = Buffer.byteLength(stdout);
        if (
          out > frame.maxOutput ||
          Buffer.byteLength(stderr) >
            (scope.limits.stderrBytes ?? frame.maxOutput - out)
        )
          throw Error("Output exceeds limit");
        return {
          exitCode,
          stdout,
          stderr,
          timedOut,
          trees: updates(frame.mounts, request, changes, removed),
        };
      },
    });
  }
}

function budget(scope: SessionScope) {
  const { limits } = scope;
  let remaining = Math.min(limits.workspaceBytes ?? INLINE_LIMIT, INLINE_LIMIT);
  let count = limits.files ?? 4096;
  return (data: Uint8Array | null) => {
    if (data !== null && !(data instanceof Uint8Array))
      throw TypeError("Expected bytes or a directory");
    const size = data?.byteLength ?? 0;
    remaining -= size;
    if (
      --count < 0 ||
      remaining < 0 ||
      size > (limits.fileBytes ?? INLINE_LIMIT)
    )
      throw Error("Sync transfer exceeds limit");
  };
}

function updates(
  mounts: BackendFrame["mounts"],
  request: SyncRequest,
  changes: NonNullable<SyncResult["files"]>,
  removed: readonly string[],
) {
  // Keep the original snapshot private. The VFS rechecks each operation and version.
  const trees: Record<string, BackendFileTree> = Object.create(null);
  const check = budget(request.scope);
  function target(path: string): [BackendFileTree, string] {
    const [root, rel] = parts(path);
    const name = root.slice(1);
    const mount = mounts[name];
    if (
      !rel ||
      !request.writableMounts.includes(root) ||
      request.scope.permissions.denies(path, true) ||
      mount.mode !== "sync"
    )
      throw Error("Cannot modify path");
    trees[name] ??= Object.assign(Object.create(null), mount.files);
    return [trees[name], rel];
  }
  for (const path of removed) {
    check(null);
    const [tree, rel] = target(path);
    if (Object.hasOwn(changes, path) || !Object.hasOwn(tree, rel))
      throw Error("Invalid removal");
    delete tree[rel];
  }
  for (const [path, data] of Object.entries(changes)) {
    check(data);
    const [tree, rel] = target(path);
    tree[rel] = data === null ? null : Buffer.from(data).toString("base64");
  }
  for (const tree of Object.values(trees)) {
    for (const rel of Object.keys(tree)) {
      const i = rel.lastIndexOf("/");
      if (i !== -1 && tree[rel.slice(0, i)] !== null)
        throw Error("Missing parent directory");
    }
  }
  return trees;
}
