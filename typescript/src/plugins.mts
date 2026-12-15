import type { RuntimeKind } from "./runtimes.mjs";

/** A new session is visible in the active registry. Compute may still be deferred. */
export interface SessionOpenEvent {
  readonly op: "session.open";
  readonly sandboxId: string;
  readonly backend: string;
}

/** The session has left the registry, including after a failed start. */
export interface SessionCloseEvent {
  readonly op: "session.close";
  readonly sandboxId: string;
  readonly backend: string;
}

/** The backend has opened an execution handle. Provider IDs are optional. */
export interface InstanceOpenEvent {
  readonly op: "instance.open";
  readonly sandboxId: string;
  readonly backend: string;
  readonly instanceId?: string;
}

/** An enabled execution has entered the queue. Script contents are excluded. */
export interface ExecutionStartEvent {
  readonly op: "execution.start";
  readonly sandboxId: string;
  readonly backend: string;
  readonly callId: string;
  readonly kind: RuntimeKind;
}

/** Final status and elapsed milliseconds since submission, including queue time. */
export interface ExecutionEndEvent {
  readonly op: "execution.end";
  readonly sandboxId: string;
  readonly backend: string;
  readonly callId: string;
  readonly status: "succeeded" | "failed" | "timed_out" | "cancelled";
  readonly elapsedMs: number;
}

/** Raw incremental file bytes transferred for one completed Runner request. */
export interface WorkspaceTransferEvent {
  readonly op: "workspace.transfer";
  readonly sandboxId: string;
  readonly backend: string;
  readonly sentBytes: number;
  readonly receivedBytes: number;
}

/** Narrow on op to access event-specific fields. */
export type SandboxEvent =
  | WorkspaceTransferEvent
  | SessionOpenEvent
  | SessionCloseEvent
  | InstanceOpenEvent
  | ExecutionStartEvent
  | ExecutionEndEvent;

/** Synchronous lifecycle callbacks. Each event goes to onEvent before its specific hook. */
export interface SandboxPlugin {
  readonly name?: string;
  onEvent?(event: SandboxEvent): void;
  onSessionOpen?(event: SessionOpenEvent): void;
  onSessionClose?(event: SessionCloseEvent): void;
  onInstanceOpen?(event: InstanceOpenEvent): void;
  onExecutionStart?(event: ExecutionStartEvent): void;
  onWorkspaceTransfer?(event: WorkspaceTransferEvent): void;
  onExecutionEnd?(event: ExecutionEndEvent): void;
}

/** Send one JSON line per event to logger.info using the cross-SDK field names. */
export function loggerPlugin(logger: {
  info(message: string): void;
}): SandboxPlugin {
  if (typeof logger?.info !== "function")
    throw TypeError("logger.info must be a function");
  return {
    name: "logger",
    onEvent: (event) => logger.info(JSON.stringify(event)),
  };
}

const hooks = [
  "onEvent",
  "onSessionOpen",
  "onSessionClose",
  "onInstanceOpen",
  "onExecutionStart",
  "onWorkspaceTransfer",
  "onExecutionEnd",
] as const satisfies readonly (keyof SandboxPlugin)[];

export function preparePlugins(plugins: readonly SandboxPlugin[] = []) {
  if (!Array.isArray(plugins)) throw TypeError("Expected a plugins array");
  for (const plugin of plugins) {
    if (
      !plugin ||
      typeof plugin !== "object" ||
      !hooks.some((name) => typeof plugin[name] === "function")
    )
      throw TypeError(
        "Expected a SandboxPlugin with at least one lifecycle hook",
      );
    for (const name of hooks) {
      if (plugin[name] !== undefined && typeof plugin[name] !== "function")
        throw TypeError(name + " must be a function");
    }
  }
  return Object.freeze([...plugins]);
}

function notify(fn: () => void) {
  try {
    const result: unknown = fn();
    // A JS caller can still pass an async callback to a void signature.
    if (result instanceof Promise) void result.catch(() => {});
  } catch {
    // One failing hook must not suppress other hooks or affect the execution.
  }
}

export function dispatch(
  plugins: readonly SandboxPlugin[],
  event: SandboxEvent,
) {
  Object.freeze(event);
  for (const plugin of plugins) {
    notify(() => plugin.onEvent?.(event));
    notify(() => {
      switch (event.op) {
        case "session.open":
          return plugin.onSessionOpen?.(event);
        case "session.close":
          return plugin.onSessionClose?.(event);
        case "instance.open":
          return plugin.onInstanceOpen?.(event);
        case "execution.start":
          return plugin.onExecutionStart?.(event);
        case "workspace.transfer":
          return plugin.onWorkspaceTransfer?.(event);
        case "execution.end":
          return plugin.onExecutionEnd?.(event);
      }
    });
  }
}
