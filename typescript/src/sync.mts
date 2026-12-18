import {
  BackendExecution,
  type BackendFileTree,
  type BackendFrame,
  SandboxBackend,
  type SessionScope,
} from "./contracts.mjs";
import type { RuntimeKind } from "./runtimes.mjs";
import {
  InlineBudget,
  isRecord,
  executionResult,
  validateParents,
} from "./staging.mjs";
import { encodedSize } from "./workspace.mjs";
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
  outputLimited?: boolean;
  files?: Readonly<Record<string, Uint8Array | null>>;
  removed?: readonly string[];
};

/** Bridge a trusted isolated job API using absolute paths and bytes, without a local execution process. */
export class SyncBackend extends SandboxBackend {
  override readonly sharedSyncInput = true;
  readonly name: string = "sync";
  override readonly volumeMode = "sync";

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

  override async open(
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
        // A handle may be used directly without session staging.
        const budget = new InlineBudget(limits);
        budget.remaining = Math.min(
          budget.remaining,
          limits.syncInputBytes ?? budget.remaining,
        );
        for (const [name, mount] of Object.entries(frame.mounts)) {
          const root = "/" + name;
          if (mount.mode !== "sync")
            throw Error("Expected a synchronized mount");
          if (scope.permissions.denies(root)) continue;
          files[root] = null;
          if (mount.writable) writable.push(root);
          for (const [rel, value] of Object.entries(mount.files)) {
            budget.charge(value === null ? 0 : encodedSize(value));
            const data = value === null ? null : Buffer.from(value, "base64");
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
        const { files: changes = {}, removed = [] } = result;
        const reply = executionResult(
          result,
          frame.maxOutput,
          limits.stderrBytes,
        );
        if (
          reply.exitCode < 0 ||
          reply.exitCode > 255 ||
          !isRecord(changes) ||
          !Array.isArray(removed)
        )
          throw Error("Invalid SyncResult");
        return {
          ...reply,
          trees: updates(frame.mounts, request, changes, removed),
        };
      },
    });
  }
}

function updates(
  mounts: BackendFrame["mounts"],
  request: SyncRequest,
  changes: NonNullable<SyncResult["files"]>,
  removed: readonly string[],
) {
  // Keep the original snapshot private. The VFS rechecks each operation and version.
  const trees: Record<string, BackendFileTree> = Object.create(null);
  const budget = new InlineBudget(request.scope.limits);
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
    budget.charge(0);
    const [tree, rel] = target(path);
    if (Object.hasOwn(changes, path) || !Object.hasOwn(tree, rel))
      throw Error("Invalid removal");
    delete tree[rel];
  }
  for (const [path, data] of Object.entries(changes)) {
    if (data !== null && !(data instanceof Uint8Array))
      throw TypeError("Expected bytes or a directory");
    budget.charge(data?.byteLength ?? 0);
    const [tree, rel] = target(path);
    tree[rel] = data === null ? null : Buffer.from(data).toString("base64");
  }
  for (const tree of Object.values(trees)) validateParents(tree);
  return trees;
}
