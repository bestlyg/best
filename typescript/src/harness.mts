import type { SandboxSession } from "./core.mjs";

export type Runner = Pick<SandboxSession, "bash" | "ts"> &
  Partial<Pick<SandboxSession, "runtimes" | "js" | "python">>;
/** Host-defined timeout in seconds and byte limit. Model arguments cannot change these bounds. */
export type ToolOptions = { timeout?: number; maxOutputBytes?: number };

export function commands(session: Runner, options: ToolOptions) {
  const { timeout = 30, maxOutputBytes = 65536 } = options;
  const enabled = session.runtimes ?? (["bash", "ts"] as const);
  return enabled.map((kind) => {
    const execute = session[kind]?.bind(session);
    if (!execute) throw Error("Missing runtime method");
    const language =
      kind === "ts"
        ? "TypeScript (Node.js, erasable types only)"
        : kind === "js"
          ? "Node.js ES module"
          : kind;
    return {
      name: `sandbox_${kind}`,
      description: `Run ${language} code in this session. Use relative paths under workspace/ for files. Check exitCode and stderr.`,
      run(code: string, signal?: AbortSignal, callId?: string) {
        if (typeof code !== "string" || !code.trim())
          throw Error("Expected nonempty code");
        return execute(code, { timeout, maxOutputBytes, signal, callId });
      },
    };
  });
}
