import { checkOptions } from "./options.mjs";
import type { ResourceLimits } from "./limits.mjs";
import { commandParser } from "./command.mjs";
import { z } from "zod";
import type { RuntimeKind } from "./runtimes.mjs";
import { randomUUID } from "node:crypto";
import type { SandboxPermissions } from "./policy.mjs";
import type { SandboxIdentity } from "./identity.mjs";
export { validateSandboxId, type SandboxIdentity } from "./identity.mjs";
/** Generate a random identifier for a sandbox, session, execution or call. */
export const createSandboxId = () => randomUUID().replaceAll("-", "");
/** Per-session identity, identifiers and effective policy passed to trusted callbacks. */
export type SessionScope = Readonly<{
  identity: Required<SandboxIdentity>;
  /** Trusted call variables in commands and session defaults in services. */
  env: Readonly<Record<string, string>>;
  sessionId: string;
  executionId: string;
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
/** Execution output with the call ID, timeout and output limit flags. */
export type SandboxResult = Omit<CommandResult, "file"> & {
  timedOut: boolean;
  outputLimited: boolean;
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
export type BackendFileTree = Record<string, string | null>;
/** A single worker protocol for inline source and mounted scripts. */
export type BackendFrame = {
  protocol: 10;
  limits?: ResourceLimits;
  workspaceCache?: string;
  collectOnFailure?: boolean;
  purgeCache?: boolean;
  kind: RuntimeKind;
  entry?: string;
  argv?: readonly string[];
  cwd?: string;
  stdin?: string;
  duplex?: boolean;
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
    | { mode: "sync"; files: BackendFileTree; writable: boolean }
    | { mode: "bind"; source: string; writable: boolean }
    | { mode: "fuse" | "webdav" | "projfs"; writable: boolean }
  >;
  denyWrite: string[];
};
/** A successful staged update returns a complete tree for each changed mount. */
export type BackendReply = {
  exitCode: number;
  stdout?: string;
  stderr?: string;
  timedOut?: boolean;
  outputLimited?: boolean;
  trees?: Record<string, BackendFileTree>;
};
/** Handle an execution worker callback for a host command or live volume operation. */
export type BackendDispatch = (frame: Record<string, any>) => Promise<unknown>;
/** Execution handle for one session. Override run and release owned resources in close. */
export abstract class BackendExecution {
  constructor(readonly instanceId?: string) {}
  abstract run(
    frame: BackendFrame,
    dispatch: BackendDispatch,
    signal: AbortSignal,
  ): Promise<BackendReply>;

  /** @internal */
  retire?: () => void;
  /** Stateless handles need no cleanup. */
  async close(): Promise<void> {}

  /** Bind an execution callback and optional release function to one session. */
  static create(options: {
    instanceId?: string;
    run: BackendExecution["run"];
    close?: BackendExecution["close"];
  }): BackendExecution {
    return new CallbackExecution(options);
  }
}

class CallbackExecution extends BackendExecution {
  private closed = false;
  constructor(
    private readonly options: Parameters<typeof BackendExecution.create>[0],
  ) {
    super(options.instanceId);
  }
  async run(
    frame: BackendFrame,
    dispatch: BackendDispatch,
    signal: AbortSignal,
  ) {
    signal.throwIfAborted();
    if (this.closed) throw Error("Execution handle closed");
    return this.options.run(frame, dispatch, signal);
  }
  override async close() {
    if (!this.closed) {
      this.closed = true;
      await this.options.close?.();
    }
  }
}

/** Implement run for independent calls, or open for a session-owned execution. */
export abstract class SandboxBackend {
  abstract readonly name: string;
  readonly volumeMode: "sync" | "fuse" | "webdav" | "projfs" = "sync";
  readonly platform?: NodeJS.Platform;
  readonly supportsProcess: boolean = false;
  readonly supportsCommands: boolean = false;
  readonly supportsNetwork: boolean = false;
  readonly sharedSyncInput: boolean = false;
  readonly supportsIncremental: boolean = false;
  readonly readOnlyFuse: boolean = false;

  /** Stateless entry point, bound to each session by the default open. */
  run?(
    scope: SessionScope,
    frame: BackendFrame,
    dispatch: BackendDispatch,
    signal: AbortSignal,
  ): Promise<BackendReply>;

  /** Override to acquire a session-specific resource. */
  async open(
    scope: SessionScope,
    signal: AbortSignal,
  ): Promise<BackendExecution> {
    signal.throwIfAborted();
    if (this.platform !== undefined && this.platform !== process.platform)
      throw Error("Wrong host platform");
    if (!this.run) throw TypeError("Backend must implement run or open");
    return BackendExecution.create({
      instanceId: scope.sandboxId,
      run: this.run.bind(this, scope),
    });
  }

  /** Called after the sandbox has closed all its sessions. */
  async close(): Promise<void> {}

  /** Build a backend with exactly one run or open callback and optional shared cleanup. */
  static create(
    options: {
      name: string;
      close?: SandboxBackend["close"];
      supportsCommands?: boolean;
      sharedSyncInput?: boolean;
      supportsIncremental?: boolean;
      supportsNetwork?: boolean;
    } & (
      | { run: NonNullable<SandboxBackend["run"]>; open?: never }
      | { open: SandboxBackend["open"]; run?: never }
    ),
  ): SandboxBackend {
    checkOptions(options, [
      "name",
      "run",
      "open",
      "close",
      "supportsCommands",
      "sharedSyncInput",
      "supportsIncremental",
      "supportsNetwork",
    ]);
    const {
      name,
      run,
      open,
      close,
      supportsCommands = false,
      sharedSyncInput = false,
      supportsIncremental = false,
      supportsNetwork = false,
    } = options;
    if (typeof name !== "string" || !name.trim())
      throw TypeError("Expected a backend name");
    if (
      (run === undefined) === (open === undefined) ||
      typeof (run ?? open) !== "function"
    )
      throw TypeError("Expected exactly one run or open callback");
    if (close !== undefined && typeof close !== "function")
      throw TypeError("Expected a close callback");
    if (
      ![
        supportsCommands,
        supportsIncremental,
        supportsNetwork,
        sharedSyncInput,
      ].every((v) => typeof v === "boolean")
    )
      throw TypeError("Expected boolean backend capabilities");
    return new (class extends SandboxBackend {
      readonly name = name;
      override readonly supportsCommands = supportsCommands;
      override readonly sharedSyncInput = sharedSyncInput;
      override readonly supportsIncremental = supportsIncremental;
      override readonly supportsNetwork = supportsNetwork;
      override readonly run = run;
      override async open(scope: SessionScope, signal: AbortSignal) {
        signal.throwIfAborted();
        return open ? open(scope, signal) : super.open(scope, signal);
      }
      override async close() {
        await close?.();
      }
    })();
  }
}
