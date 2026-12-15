import { createHash, randomUUID } from "node:crypto";
import type { SandboxPermissions } from "./policy.mjs";
import { resolveIdentity, valid, type SandboxIdentity } from "./identity.mjs";
export { valid, type SandboxIdentity } from "./identity.mjs";
export const id = () => randomUUID().replaceAll("-", "");
const hash = (s: string) => createHash("sha256").update(s).digest("hex");
/** Derive portable storage keys. A session ID groups workspaces across runs without persisting files. */
export class SandboxStorage {
  readonly root: string;
  readonly session: string;
  readonly shared: string;
  readonly workspace: string;
  readonly snapshots: string;
  constructor(
    identity: SandboxIdentity | string,
    sessionId: string,
    executionId: string,
  ) {
    const { key, version } = resolveIdentity(identity);
    this.root = "sandboxes/" + hash(JSON.stringify([key, version]));
    this.shared = this.root + "/shared";
    this.session = this.root + "/sessions/" + hash(valid(sessionId));
    this.workspace = this.session + "/workspace";
    this.snapshots = this.session + "/snapshots/" + hash(valid(executionId));
    Object.freeze(this);
  }
}
/** Per-session identity, storage keys and effective policy passed to trusted callbacks. */
export type SessionScope = Readonly<{
  identity: Required<SandboxIdentity>;
  /** Trusted call variables in commands and session defaults in services. */
  env: Readonly<Record<string, string>>;
  sessionId: string;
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
      "bash sh python python3 node env exit cd eval exec cat ls rm cp mv chmod mkdir printf echo pwd true false test export"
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
/** Use v1 for Bash/Python, v2 for JavaScript v3 for TypeScript and v4 for files. Trees contain Base64 files and null directories. */
export type Frame = (
  | { protocol: 1; kind: "bash" | "python" }
  | { protocol: 2; kind: "js" }
  | { protocol: 3; kind: "ts" }
  | { protocol: 4; kind: "bash" | "python" | "js" | "ts"; entry: string }
) & {
  /** Explicit guest overrides. Missing means no additional variables. */
  env?: Readonly<Record<string, string>>;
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
