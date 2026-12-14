import { createHash, randomUUID } from "node:crypto";
import type { SandboxPermissions } from "./policy.mjs";
/** Identifies the authorization domain. Increment version to start a new storage namespace. */
export type SandboxIdentity = {
  userId: string;
  projectId?: string | null;
  tenantId?: string | null;
  version?: number;
};
export const id = () => randomUUID().replaceAll("-", "");
export function valid(s: string) {
  if (typeof s !== "string" || !s.trim()) throw Error("Invalid identity");
  return s;
}
const hash = (s: string) => createHash("sha256").update(s).digest("hex");
/** Derive portable storage keys from identity and task IDs. Creating keys does not persist any files. */
export class SandboxStorage {
  readonly root: string;
  readonly conversation: string;
  readonly shared: string;
  readonly workspace: string;
  readonly snapshots: string;
  constructor(
    identity: SandboxIdentity,
    conversationId: string,
    executionId: string,
  ) {
    const { tenantId = null, userId, projectId = null, version = 1 } = identity;
    valid(userId);
    if (tenantId !== null) valid(tenantId);
    if (projectId !== null) valid(projectId);
    if (!Number.isSafeInteger(version) || version < 1)
      throw Error("Invalid version");
    const key = JSON.stringify([tenantId, userId, projectId, version]).replace(
      /[\x7f-\uffff]/g,
      (c) => "\\u" + c.charCodeAt(0).toString(16).padStart(4, "0"),
    );
    this.root = "sandboxes/" + hash(key);
    this.shared = this.root + "/shared";
    this.conversation =
      this.root + "/conversations/" + hash(valid(conversationId));
    this.workspace = this.conversation + "/workspace";
    this.snapshots =
      this.conversation + "/snapshots/" + hash(valid(executionId));
  }
}
/** Per-session identity, storage keys and effective policy passed to trusted callbacks. */
export type SessionScope = Readonly<{
  identity: SandboxIdentity;
  conversationId: string;
  executionId: string;
  storage: SandboxStorage;
  permissions: SandboxPermissions;
  sandboxId: string;
}>;
/** Output of a host command. A nonzero exit status indicates a command failure. */
export type CommandResult = {
  stdout: string;
  stderr?: string;
  exitCode?: number;
};
/** Execution output with the session-local call ID and a separate timeout flag. */
export type SandboxResult = Required<CommandResult> & {
  timedOut: boolean;
  callId: string;
};
/** Expose a named host callback to scripts. Treat every argument as untrusted input. */
export class Command {
  constructor(
    readonly name: string,
    readonly handler: (
      scope: SessionScope,
      args: readonly string[],
    ) => string | CommandResult | Promise<string | CommandResult>,
  ) {
    if (
      !/^[a-z][a-z0-9_-]{0,63}$/.test(name) ||
      "bash sh python python3 env exit cd eval exec cat ls rm cp mv chmod mkdir printf echo pwd true false test export"
        .split(" ")
        .includes(name) ||
      typeof handler !== "function"
    )
      throw Error("Reserved or invalid command");
  }
}
/** Host-only functions callable through the session API. Script access requires an explicit Command. */
export type Services = Record<string, (scope: SessionScope, input: any) => any>;
export type Tree = Record<string, string | null>;
/** Protocol v1 request. Trees contain relative file names, Base64 file content and null directory entries. */
export type Frame = {
  protocol: 1;
  kind: "bash" | "python";
  code: string;
  timeout: number;
  maxOutput: number;
  commands: string[];
  trees: Record<string, Tree>;
  live: string[];
  writable: string[];
  denyWrite: string[];
};
/** A successful staged update returns a complete tree for each changed mount. */
export type Reply = Required<CommandResult> & {
  timedOut?: boolean;
  trees?: Record<string, Tree>;
};
export type Dispatch = (frame: Record<string, any>) => Promise<unknown>;
/** One open handle. Observe cancellation and finish all owned work before resolving a run. */
export interface Execution {
  readonly instanceId?: string;
  run(frame: Frame, dispatch: Dispatch, signal: AbortSignal): Promise<Reply>;
  close(): Promise<void>;
}
/** Open a session-scoped execution handle and release any retained resources on close. */
export interface SandboxBackend {
  readonly name: string;
  readonly volumeMode?: "sync" | "fuse";
  readonly supportsCommands?: boolean;
  readonly supportsNetwork?: boolean;
  open(scope: SessionScope, signal: AbortSignal): Promise<Execution>;
  close?(): Promise<void>;
}
/** Receive lifecycle metadata synchronously. Enqueue slow telemetry outside the execution path. */
export interface Observer {
  record(event: Readonly<Record<string, unknown>>): void;
}
/** Accept a JSON event string. Do not put secrets in application-supplied IDs. */
export interface Logger {
  info(message: string): void;
}
/** Wrap a trusted execution factory. The provider must enforce the capabilities it advertises. */
export class CustomBackend implements SandboxBackend {
  readonly name = "custom";
  constructor(
    readonly open: SandboxBackend["open"],
    readonly supportsCommands = true,
    readonly supportsNetwork = false,
  ) {}
}
