// Connect the official DSH client to the Python SDK in a separate process.
import assert from "node:assert/strict";
import { Context } from "@deepseek-ai/cordis";
import SystemPrompt from "@deepseek-ai/dsh-system-prompt";
import Tools from "@deepseek-ai/dsh-tools";
import * as mcp from "@deepseek-ai/dsh-mcp-client";

const ctx = new Context();
try {
  await ctx.plugin(SystemPrompt);
  await ctx.plugin(Tools);
  await ctx.plugin(mcp, {
    serverName: "best",
    transport: "stdio",
    command: process.env.PYTHON ?? "python3",
    args: ["-m", "best_sandbox.dsh"],
    env: process.env.PYTHONPATH ? { PYTHONPATH: process.env.PYTHONPATH } : {},
    failOnStartupError: true,
    startupTimeoutMs: 20000,
  });
  const name = "mcp__best__sandbox_python";
  const tool = ctx.tools.executable(name);
  assert.ok(tool);
  const args = { code: "print(6 * 7)" };
  const value = await tool.execute(args, {
    name,
    arguments: args,
    callId: "demo",
    signal: AbortSignal.timeout(15000),
  });
  assert.equal(value.structuredContent.exit_code, 0);
  assert.equal(value.structuredContent.stdout.trim(), "42");
  console.log("DSH → Python", value.structuredContent.stdout.trim());
} finally {
  await ctx.fiber.dispose();
}
