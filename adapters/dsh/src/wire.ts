import type { TypertRemoteContribution } from "@deepseek-ai/dsh-typert-protocol";
import type { Request } from "@best-sandbox/ui/model";
// A single strict string envelope keeps the browser independent of SDK/Node imports.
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
  package: "@best-sandbox/dsh",
  descriptors: [
    {
      id: "@best-sandbox/dsh#bestSandbox/control",
      service: "bestSandbox",
      namespace: "bestSandbox",
      method: "control",
      invocation: { kind: "direct" },
      parameters: [{ name: "payload", wire: "payload", source: "json", codec }],
      result: codec,
    },
  ],
};
export function payload(value: string): Request & { instanceId?: string } {
  if (typeof value !== "string" || value.length > 300000)
    throw Error("请求过大");
  const input = JSON.parse(value);
  if (
    !input ||
    typeof input !== "object" ||
    typeof input.scope !== "string" ||
    typeof input.op !== "string" ||
    Object.keys(input).some(
      (k) =>
        !(
          ["op", "scope", "revision", "text", "id"].includes(k) ||
          (k === "instanceId" && input.op.startsWith("workspace/"))
        ) || typeof input[k] !== "string",
    )
  )
    throw Error("无效请求");
  return input;
}
