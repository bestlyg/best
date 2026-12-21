import type { Context } from "@deepseek-ai/cordis";
import { approveEscalation } from "@deepseek-ai/dsh-sandbox";
import { defineTool } from "@deepseek-ai/dsh-tools";
import { SandboxManager, type ResourceLimits } from "best-sandbox";
import type { SandboxHost } from "./host.js";

// Minimum, initial value and maximum. Keep enough headroom to restart the
// control process. Never offer host-wide caches, mounts or execution location.
const MiB = 1 << 20;
const ranges: Record<string, [number, number, number]> = {
  timeout: [30, 3600, 3600],
  output_bytes: [MiB, 32 * MiB, 32 * MiB],
  stderr_bytes: [65536, 32 * MiB, 32 * MiB],
  transfer_seconds: [15, 120, 600],
  execution_cache_bytes: [65536, 16 * MiB, 64 * MiB],
  mount_cache_bytes: [65536, 8 * MiB, 16 * MiB],
  io_concurrency: [1, 8, 16],
  io_chunk_bytes: [4096, 256 * 1024, MiB],
  directory_page_entries: [1, 256, 1024],
  directory_prefetch_entries: [1, 16384, 32768],
  volume_operations: [100, 100000, 100000],
  volume_entries: [100, 100000, 100000],
};
type Values = Record<string, number>;
const sdkName = (key: string) =>
  key.replace(/_([a-z])/g, (_, c) => c.toUpperCase()) as keyof ResourceLimits;
export function activeLimits(limits: ResourceLimits): Values {
  return Object.fromEntries(
    Object.entries(ranges).map(([key, [, initial]]) => [
      key,
      limits[sdkName(key)] ?? initial,
    ]),
  );
}
export function sessionManager(
  config: Values,
  admin: Values,
  overrides: Values,
) {
  const high: Values = {},
    low: Values = {},
    defaults: Values = {};
  for (const [key, [min, initial, max]] of Object.entries(ranges)) {
    const sdk = sdkName(key);
    const pinned = Math.min(config[key] ?? Infinity, admin[key] ?? Infinity);
    high[sdk] = pinned === Infinity ? max : pinned;
    defaults[sdk] = pinned === Infinity ? initial : pinned;
    low[sdk] = Math.min(min, high[sdk]);
  }
  const manager = new SandboxManager(high, defaults, low);
  if (Object.keys(overrides).length)
    manager.handle({ action: "update", limits: overrides });
  return manager;
}

export function registerManager(ctx: Context, host: SandboxHost) {
  ctx.tools.register(
    defineTool({
      name: "sandbox_manager",
      host: "independent",
      description:
        "For sandbox configuration use inspect first. It returns owner UI paths, execution environment, effective permission, mounted paths, saved settings, and limit ranges. Use preview alone for a read-only configuration summary, or pass partial limits to preview/update. Only limits can be updated or reset. Changes apply after this turn and running jobs finish. Files are checkpointed, retained PTC variables are lost. Never changes host, permissions or mounts.",
      parameters: {
        action: {
          type: "string",
          required: true,
          enum: ["inspect", "preview", "update", "reset"],
        },
        limits: {
          type: "object",
          additionalProperties: false,
          description:
            "Partial patch for preview/update. Seconds for timeout and transfer_seconds, bytes for *_bytes, counts otherwise.",
          properties: Object.fromEntries(
            Object.keys(ranges).map((k) => [k, { type: "integer" as const }]),
          ),
        },
      },
      output: {
        schema: { type: "string" },
        render: (_args, value) => [{ type: "text", text: value }],
      },
      presentCall: (args) => ({
        card: "generic",
        title: "管理沙盒参数",
        kind:
          args.action === "inspect" || args.action === "preview"
            ? "read"
            : "other",
        rawInput: args,
      }),
      async execute(args, exec) {
        const agent = exec.agent;
        if (!agent) throw Error("sandbox_manager 需要当前会话");
        const result = await host.manage(
          agent.session.id,
          args,
          async (diff, mode) => {
            await approveEscalation(
              {
                requestedMode: "danger-full-access",
                effectiveMode: mode,
                subject: "sandbox settings",
                justification: `sandbox_manager ${args.action} ${JSON.stringify(diff)}。仅调整当前会话。本轮与后台任务结束后保存工作区并释放旧实例，PTC 变量会清除。`,
              },
              {
                approver: ctx.get("approval"),
                agent,
                callId: exec.callId,
                toolName: "sandbox_manager",
                signal: exec.signal,
              },
            );
          },
          exec.signal,
        );
        return JSON.stringify(result);
      },
    }),
  );
}
