import type { ResourceLimits } from "./limits.mjs";
import { commandParser } from "./command.mjs";
import { z } from "zod";
import type { RuntimeKind } from "./runtimes.mjs";
import { createHash, randomUUID } from "node:crypto";
import type { SandboxPermissions } from "./policy.mjs";
import {
  resolveIdentity,
  validateSandboxId,
  type SandboxIdentity,
} from "./identity.mjs";
export { validateSandboxId, type SandboxIdentity } from "./identity.mjs";
/** Generate a random identifier for a sandbox, session, execution or call. */
export const createSandboxId = () => randomUUID().replaceAll("-", "");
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
    this.session =
      this.root + "/sessions/" + hash(validateSandboxId(sessionId));
    this.workspace = this.session + "/workspace";
    this.snapshots =
      this.session + "/snapshots/" + hash(validateSandboxId(executionId));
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
  limits: ResourceLimits;
  sandboxId: string;
}>;
/** Output of a host command. A nonzero exit status indicates a command failure. */
export type CommandResult = {
  stdout: string;
  stderr: string;
  exitCode: number;
  file?: string;
};
/** Execution output with the session-local call ID and a separate timeout flag. */
export type SandboxResult = Omit<CommandResult, "file"> & {
  timedOut: boolean;
  callId: string;
};
// Avoid silently replacing non-finite numbers with null or dropping invalid values.
function jsonValue(_key: string, value: unknown) {
  if (
    (typeof value === "number" && !Number.isFinite(value)) ||
    typeof value === "undefined" ||
    typeof value === "function" ||
    typeof value === "symbol"
  )
    throw TypeError("Expected a JSON value");
  return value;
}

/** Expose a host callback with Zod input and output schemas. */
export class Command<
  InputSchema extends z.ZodType = z.ZodType<any>,
  OutputSchema extends z.ZodType = z.ZodType,
> {
  private readonly parse;
  readonly positionals: readonly string[];
  readonly fileInput?: string;
  readonly fileOutput?: string;
  readonly resultMode: "value" | "streams";
  readonly input: InputSchema;
  readonly output: OutputSchema;
  readonly handler: (
    scope: SessionScope,
    input: z.output<InputSchema>,
  ) => z.input<OutputSchema> | Promise<z.input<OutputSchema>>;

  constructor(
    readonly name: string,
    options: {
      positionals?: readonly string[];
      fileInput?: string;
      fileOutput?: string;
      resultMode?: "value" | "streams";
      input: InputSchema;
      output: OutputSchema;
      handler: (
        scope: SessionScope,
        input: z.output<InputSchema>,
      ) => z.input<OutputSchema> | Promise<z.input<OutputSchema>>;
    },
  ) {
    if (
      !/^[a-z][a-z0-9_-]{0,63}$/.test(name) ||
      "bash sh python python3 node env exit cd eval exec cat ls rm cp mv chmod mkdir printf echo pwd true false test export"
        .split(" ")
        .includes(name) ||
      typeof options?.handler !== "function"
    )
      throw Error("Reserved or invalid command");
    if (
      [options.input, options.output].some(
        (schema) => !(schema instanceof z.ZodType),
      )
    )
      throw TypeError("Expected Zod input and output schemas");
    this.input = options.input;
    this.output = options.output;
    this.handler = options.handler;
    if (
      options.positionals !== undefined &&
      !Array.isArray(options.positionals)
    )
      throw TypeError("Expected positional fields");
    this.positionals = Object.freeze([...(options.positionals ?? [])]);
    this.fileInput = options.fileInput;
    this.fileOutput = options.fileOutput;
    this.resultMode = options.resultMode ?? "value";
    if (
      !["value", "streams"].includes(this.resultMode) ||
      (this.fileOutput && this.resultMode !== "streams")
    )
      throw Error("File output requires streams result mode");
    this.parse = commandParser(
      this.input,
      this.positionals,
      this.fileInput,
      this.fileOutput,
    );
  }

  /** @internal */
  async dispatch(
    scope: SessionScope,
    args: string[],
    file?: string,
  ): Promise<CommandResult> {
    try {
      const data = this.parse(args, file);
      const result = await this.execute(scope, data);
      const toFile =
        this.fileOutput !== undefined && Object.hasOwn(data, this.fileOutput);
      if (!result.exitCode && toFile !== (result.file !== undefined))
        return { stdout: "", stderr: "Invalid command output\n", exitCode: 1 };
      return result;
    } catch {
      return { stdout: "", stderr: "Invalid command input\n", exitCode: 2 };
    }
  }

  /** Validate a structured request, run the handler and emit the checked output. */
  invoke(
    scope: SessionScope,
    input: z.input<InputSchema>,
  ): Promise<CommandResult> {
    return this.execute(scope, input);
  }

  private async execute(
    scope: SessionScope,
    input: unknown,
  ): Promise<CommandResult> {
    // Never pass validation issues or host exceptions to the script.
    const failure = {
      stdout: "",
      stderr: "Invalid command input\n",
      exitCode: 2,
    };
    if (!input || typeof input !== "object" || Array.isArray(input))
      return failure;
    try {
      const request = await this.input.parseAsync(input);
      failure.stderr = "Command failed\n";
      failure.exitCode = 1;
      const result = await this.handler(scope, request);
      failure.stderr = "Invalid command output\n";
      const checked = await this.output.parseAsync(result);
      if (this.resultMode === "streams") {
        if (
          !checked ||
          typeof checked !== "object" ||
          Array.isArray(checked) ||
          Object.keys(checked).some(
            (k) => !["stdout", "stderr", "exitCode", "file"].includes(k),
          )
        )
          return failure;
        const {
          stdout = "",
          stderr = "",
          exitCode = 0,
          file,
        } = checked as Partial<CommandResult>;
        if (
          typeof stdout !== "string" ||
          typeof stderr !== "string" ||
          !Number.isInteger(exitCode) ||
          exitCode < 0 ||
          exitCode > 255 ||
          (file !== undefined &&
            (typeof file !== "string" || Buffer.byteLength(file) > 8 << 20))
        )
          return failure;
        const out = Buffer.byteLength(stdout),
          err = Buffer.byteLength(stderr);
        const limit = scope.limits.outputBytes ?? 1 << 20;
        if (
          scope.limits.stderrBytes === undefined
            ? out + err > limit
            : out > limit || err > scope.limits.stderrBytes
        )
          return failure;
        return {
          stdout,
          stderr,
          exitCode,
          ...(exitCode === 0 && file !== undefined ? { file } : {}),
        };
      }
      const stdout =
        typeof checked === "string"
          ? checked
          : JSON.stringify(checked, jsonValue) + "\n";
      return { stdout, stderr: "", exitCode: 0 };
    } catch {
      return failure;
    }
  }
}
/** Host-only functions callable through the session API. Script access requires an explicit Command. */
export type SandboxServices = Record<
  string,
  (scope: SessionScope, input: any) => any
>;
/** Staged volume entries keyed by relative path, with Base64, incremental size-digest keys or null for directories. */
export type RunnerFileTree = Record<string, string | null>;
/** A single Runner protocol for inline source and mounted scripts. */
export type RunnerFrame = {
  protocol: 8;
  limits?: ResourceLimits;
  workspaceCache?: string;
  collectOnFailure?: boolean;
  purgeCache?: boolean;
  kind: RuntimeKind;
  entry?: string;
  argv?: readonly string[];
  cwd?: string;
  stdin?: string;
  commandFiles?: Record<string, [string, string]>;
  /** Explicit guest overrides. Missing means no additional variables. */
  env?: Readonly<Record<string, string>>;
  code: string;
  timeout: number;
  maxOutput: number;
  commands: string[];
  /** One descriptor per mount name without the leading slash. Bind sources are local only. */
  mounts: Record<
    string,
    | { mode: "sync"; files: RunnerFileTree; writable: boolean }
    | { mode: "bind"; source: string; writable: boolean }
    | { mode: "fuse" | "webdav" | "projfs"; writable: boolean }
  >;
  denyWrite: string[];
};
/** A successful staged update returns a complete tree for each changed mount. */
export type RunnerReply = Omit<CommandResult, "file"> & {
  timedOut?: boolean;
  outputLimited?: boolean;
  trees?: Record<string, RunnerFileTree>;
};
/** Handle a Runner callback for a host command or live volume operation. */
export type RunnerDispatch = (frame: Record<string, any>) => Promise<unknown>;
/** One open handle. Observe cancellation and finish all owned work before resolving a run. */
export interface BackendExecution {
  readonly instanceId?: string;
  run(
    frame: RunnerFrame,
    dispatch: RunnerDispatch,
    signal: AbortSignal,
  ): Promise<RunnerReply>;
  close(): Promise<void>;
}
/** Open a session-scoped execution handle and release any retained resources on close. */
export interface SandboxBackend {
  readonly name: string;
  readonly volumeMode?: "sync" | "fuse" | "webdav" | "projfs";
  readonly supportsCommands?: boolean;
  readonly supportsNetwork?: boolean;
  open(scope: SessionScope, signal: AbortSignal): Promise<BackendExecution>;
  close?(): Promise<void>;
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
