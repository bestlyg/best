// Connect the official DSH client to the Python SDK in a separate process.
import { resolve } from "node:path";
import assert from "node:assert/strict";
import { Context } from "@deepseek-ai/cordis";
import SystemPrompt from "@deepseek-ai/dsh-system-prompt";
import { ToolCallId } from "@deepseek-ai/dsh-llm/brand";
import Tools, { type ToolExecutionToken } from "@deepseek-ai/dsh-tools";
import * as mcp from "@deepseek-ai/dsh-mcp-client";

const ctx = new Context();
try {
  await ctx.plugin(SystemPrompt);
  await ctx.plugin(Tools);
  const python = process.env.PYTHON;
  const server = ["-m", "best_sandbox.dsh"];
  await ctx.plugin(mcp, {
    serverName: "best",
    transport: "stdio",
    command: python ?? "uv",
    args: python
      ? server
      : [
          "run",
          "--isolated",
          "--locked",
          "--no-dev",
          "--project",
          resolve(import.meta.dirname, "../../python"),
          "--extra",
          "dsh",
          "python",
          ...server,
        ],
    startupTimeoutMs: 20000,
  });
  const name = "mcp__best__sandbox_python";
  const tool = ctx.tools.executable(name);
  assert.ok(tool);
  const args = { code: "print(6 * 7)" };
  const callId = ToolCallId("demo");
  const value = await tool.execute(args, {
    name,
    arguments: args,
    callId,
    rootCallId: callId,
    token: Symbol() as ToolExecutionToken,
    deferContext() {},
    concludeTurn() {},
    signal: AbortSignal.timeout(15000),
  });
  assert.ok(value && typeof value === "object" && "structuredContent" in value);
  const result = value.structuredContent;
  assert.ok(result && typeof result === "object" && "exit_code" in result);
  assert.equal(result.exit_code, 0);
  assert.ok("stdout" in result && typeof result.stdout === "string");
  assert.equal(result.stdout.trim(), "42");
  console.log("DSH → Python", result.stdout.trim());
} finally {
  await ctx.fiber.dispose();
}
