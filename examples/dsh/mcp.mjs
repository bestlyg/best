// Connect the official DSH client to the Python SDK in a separate process.
import { execFileSync } from "node:child_process";
import assert from "node:assert/strict";
import { Context } from "@deepseek-ai/cordis";
import SystemPrompt from "@deepseek-ai/dsh-system-prompt";
import Tools from "@deepseek-ai/dsh-tools";
import * as mcp from "@deepseek-ai/dsh-mcp-client";

const ctx = new Context();
try {
  await ctx.plugin(SystemPrompt);
  await ctx.plugin(Tools);
  const plugin = JSON.parse(
    execFileSync(
      process.env.PYTHON ?? "python3",
      ["-m", "best_sandbox.dsh", "--plugin-config"],
      { encoding: "utf8" },
    ),
  );
  assert.equal(plugin.name, "@deepseek-ai/dsh-mcp-client");
  await ctx.plugin(mcp, {
    ...plugin.config,
    env: process.env.PYTHONPATH ? { PYTHONPATH: process.env.PYTHONPATH } : {},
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
