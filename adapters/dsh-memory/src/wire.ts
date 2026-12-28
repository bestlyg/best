import type { TypertRemoteContribution } from "@deepseek-ai/dsh-typert-protocol";
import type { MemoryRequest } from "@best-memory/ui/model";

const codec = {
  mode: "strict" as const,
  typeSymbol: "string",
  create: () => ({
    parse(v: unknown) {
      if (typeof v !== "string") throw TypeError("Expected a JSON string");
      return v;
    },
  }),
};

export const remote: TypertRemoteContribution = {
  package: "@best-memory/dsh",
  descriptors: [
    {
      id: "@best-memory/dsh#bestMemory/control",
      service: "bestMemory",
      namespace: "bestMemory",
      method: "control",
      invocation: { kind: "direct" },
      parameters: [{ name: "payload", wire: "payload", source: "json", codec }],
      result: codec,
    },
  ],
};

const VALID_OPS = new Set<string>([
  "snapshot",
  "save",
  "reset",
  "preview",
  "save_connection",
  "delete_connection",
  "test_connection",
  "save_db_connection",
  "delete_db_connection",
  "test_db_connection",
  "sync_vectors",
  "rebuild_vectors",
  "test_recall",
  "observe_manual",
  "run_processor",
  "list_memories",
  "withdraw_memory",
  "set_delivery_mode",
  "run_dreaming",
  "release",
  "view/list",
  "view/read",
  "storage/list",
  "storage/read",
  "ai/preview",
  "session/info",
]);

export function parsePayload(value: string): MemoryRequest {
  if (typeof value !== "string" || value.length > 300000) {
    throw Error("请求过大");
  }
  const input = JSON.parse(value);
  if (
    !input ||
    typeof input !== "object" ||
    typeof input.scope !== "string" ||
    typeof input.op !== "string" ||
    !VALID_OPS.has(input.op)
  ) {
    throw Error("无效记忆管理请求");
  }
  for (const [k, v] of Object.entries(input)) {
    if (
      !["op", "scope", "revision", "text", "payload"].includes(k) ||
      typeof v !== "string"
    ) {
      throw Error("无效记忆管理字段");
    }
  }
  return input as MemoryRequest;
}
