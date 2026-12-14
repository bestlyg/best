import type { SandboxSession } from "./core.mjs";

export type Runner = Pick<SandboxSession, "bash" | "python">;
/** Host-defined timeout in seconds and byte limit. Model arguments cannot change these bounds. */
export type ToolOptions = { timeout?: number; maxOutputBytes?: number };

export function commands(session: Runner, options: ToolOptions) {
  const { timeout = 30, maxOutputBytes = 65536 } = options;
  return (["bash", "python"] as const).map((kind) => ({
    name: `sandbox_${kind}`,
    description: `Run ${kind} code in this session. Use relative paths under workspace/ for files. Check exitCode and stderr.`,
    run(code: string, signal?: AbortSignal, callId?: string) {
      if (typeof code !== "string" || !code.trim())
        throw Error("Expected nonempty code");
      return session[kind](code, { timeout, maxOutputBytes, signal, callId });
    },
  }));
}
