import type {
  BackendFileTree,
  BackendFrame,
  BackendReply,
} from "./contracts.mjs";
import type { ResourceLimits } from "./limits.mjs";
import { INLINE_LIMIT } from "best-vfs/extension";
import { Transfer, encodedSize } from "./workspace.mjs";
import type { VirtualFileSystem, Snapshot } from "./vfs.mjs";
import { VOLUME_MAX_BYTES, validateVolumePath } from "best-vfs";

/** Count directories and unencoded bytes. Bound each read before allocating. */
export class InlineBudget {
  remaining: number;
  private files: number;
  private maxFile: number;
  constructor(limits: ResourceLimits = {}, inputOnly = false) {
    this.remaining = Math.min(
      limits.workspaceBytes ?? INLINE_LIMIT,
      INLINE_LIMIT,
    );
    this.files = limits.files ?? 4096;
    this.maxFile = inputOnly
      ? INLINE_LIMIT
      : (limits.fileBytes ?? INLINE_LIMIT);
  }
  allowance(size = 0) {
    const limit = Math.min(this.remaining, this.maxFile);
    if (this.files <= 0 || size > limit)
      throw Error("Sync transfer exceeds limit");
    return limit;
  }
  charge(size: number) {
    this.allowance(size);
    this.files--;
    this.remaining -= size;
  }
}

export function executionResult(
  reply: BackendReply,
  maxOutput: number,
  stderrBytes?: number,
) {
  if (!isRecord(reply)) throw Error("Invalid backend reply");
  const {
    exitCode,
    stdout = "",
    stderr = "",
    timedOut = false,
    outputLimited = false,
  } = reply;
  if (
    !Number.isSafeInteger(exitCode) ||
    typeof stdout !== "string" ||
    typeof stderr !== "string" ||
    typeof timedOut !== "boolean" ||
    typeof outputLimited !== "boolean" ||
    (timedOut && exitCode !== 124) ||
    (outputLimited && !exitCode)
  )
    throw Error("Invalid backend reply");
  // Fixed worker diagnostics replace stderr and are not script output.
  const diagnostic =
    (timedOut && stderr === "Timeout") ||
    (outputLimited && stderr === "Output limit exceeded");
  const out = Buffer.byteLength(stdout);
  if (
    out > maxOutput ||
    (!diagnostic &&
      Buffer.byteLength(stderr) > (stderrBytes ?? maxOutput - out))
  )
    throw Error("Output exceeds limit");
  return { exitCode, stdout, stderr, timedOut, outputLimited };
}

export function isRecord(value: unknown) {
  return (
    value !== null &&
    typeof value === "object" &&
    [Object.prototype, null].includes(Object.getPrototypeOf(value))
  );
}

export function validateParents(tree: BackendFileTree) {
  for (const path of Object.keys(tree)) {
    const i = path.lastIndexOf("/");
    if (i !== -1 && tree[path.slice(0, i)] !== null)
      throw Error("Missing parent directory");
  }
}

/** Last staged publication. All paths are logical and exclude live and bind writes. */
export interface WorkspaceSyncResult {
  readonly status: "pending" | "committed" | "discarded" | "failed" | "skipped";
  readonly complete: boolean;
  readonly written: readonly string[];
  readonly deleted: readonly string[];
  readonly pending: readonly string[];
  readonly conflicts: readonly string[];
  readonly unknown: readonly string[];
  readonly sentBytes: number;
  readonly receivedBytes: number;
}

export class StagedFiles {
  private written: string[] = [];
  private deleted: string[] = [];
  private conflicts: string[] = [];
  private pending = new Map<string, boolean>();
  private checkpoint = new Map<string, { op: string; version?: string }>();
  report(status: WorkspaceSyncResult["status"]): WorkspaceSyncResult {
    return Object.freeze({
      status,
      complete: status === "committed",
      written: Object.freeze([...this.written]),
      deleted: Object.freeze([...this.deleted]),
      pending: Object.freeze([...this.pending.keys()]),
      conflicts: Object.freeze([...this.conflicts]),
      unknown: Object.freeze([...this.checkpoint].flatMap(([path, step]) => step.op === "unknown" ? [path] : [])),
      sentBytes: this.transfer?.sentBytes ?? 0,
      receivedBytes: this.transfer?.receivedBytes ?? 0,
    });
  }

  readonly transfer?: Transfer;
  private original = new Map<string, Snapshot>();
  private updates: Record<string, BackendFileTree> = Object.create(null);
  constructor(
    private vfs: VirtualFileSystem,
    private limits: ResourceLimits,
    incremental: boolean,
    private shared: boolean,
  ) {
    if (incremental)
      this.transfer = new Transfer(
        vfs,
        Math.min(limits.fileBytes ?? VOLUME_MAX_BYTES, VOLUME_MAX_BYTES),
        limits.workspaceBytes,
        limits.files,
      );
  }
  async prepare(mounts: BackendFrame["mounts"]) {
    const shared = this.shared ? new InlineBudget(this.limits) : undefined;
    let remaining = this.limits.syncInputBytes ?? INLINE_LIMIT;
    const live = new Set<string>();
    for (const [name, mount] of Object.entries(mounts)) {
      const root = "/" + name;
      if (mount.mode === "sync") {
        const budget = shared ?? new InlineBudget(this.limits, true);
        budget.remaining = Math.min(budget.remaining, remaining);
        const before = budget.remaining;
        const snapshot = await this.vfs.stage(root, this.transfer, budget);
        remaining -= before - budget.remaining;
        if (mount.writable) {
          this.original.set(name, snapshot);
          mount.files = { ...snapshot.tree };
        } else mount.files = snapshot.tree;
      } else if (mount.mode !== "bind") live.add(root);
    }
    return live;
  }
  accept(trees: Record<string, BackendFileTree> = {}) {
    if (!isRecord(trees)) throw Error("Invalid backend trees");
    const delta = this.shared ? new InlineBudget(this.limits) : undefined;
    for (const [name, tree] of Object.entries(trees)) {
      if (!this.original.has(name) || !isRecord(tree))
        throw Error("Expected a writable synchronized mount");
      // Shared inputs have an independent output delta, including deletions.
      const incremental = this.transfer;
      if (incremental && Object.keys(tree).length > incremental.fileLimit)
        throw Error("Invalid workspace manifest");
      const budget = new InlineBudget(this.shared ? {} : this.limits);
      const after: BackendFileTree = Object.create(null);
      for (const [path, value] of Object.entries(tree)) {
        validateVolumePath(path);
        if (value !== null && typeof value !== "string")
          throw Error("Invalid file value");
        if (!incremental)
          budget.charge(value === null ? 0 : encodedSize(value));
        after[path] = value;
      }
      if (delta && !incremental) {
        const before = this.original.get(name)!.tree;
        for (const path of Object.keys(before))
          if (!Object.hasOwn(after, path)) delta.charge(0);
        for (const [path, value] of Object.entries(after))
          if (!Object.hasOwn(before, path) || before[path] !== value)
            delta.charge(value === null ? 0 : encodedSize(value));
      }
      validateParents(after);
      this.updates[name] = after;
      const before = this.original.get(name)!.tree;
      for (const path of [
        ...new Set([...Object.keys(before), ...Object.keys(after)]),
      ].sort()) {
        if (
          !Object.hasOwn(after, path) ||
          !Object.hasOwn(before, path) ||
          before[path] !== after[path]
        )
          this.pending.set("/" + name + "/" + path, Object.hasOwn(after, path));
      }
    }
    this.transfer?.verify(this.original, this.updates);
  }
  commit(signal: AbortSignal) {
    return this.vfs.publish(
      this.updates,
      this.original,
      signal,
      this.transfer,
      (path, op) => {
        if (op === "conflict") {
          if (!this.conflicts.includes(path)) this.conflicts.push(path);
        } else if (op === "delete" || op === "rmdir") {
          this.deleted.push(path);
          if (!this.pending.get(path)) this.pending.delete(path);
        } else {
          this.written.push(path);
          this.pending.delete(path);
        }
      },
      this.checkpoint,
    );
  }
}
