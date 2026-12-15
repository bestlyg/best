import assert from "node:assert/strict";
import { Context } from "@deepseek-ai/cordis";
import SystemPrompt from "@deepseek-ai/dsh-system-prompt";
import { ToolCallId } from "@deepseek-ai/dsh-llm/brand";
import Tools, { type ToolExecutionToken } from "@deepseek-ai/dsh-tools";
import { Sandbox } from "best-sandbox";
import { sandboxPlugin } from "best-sandbox/dsh";

// The harness normally supplies the scoped context. Create a fresh one offline.
const ctx = new Context();
await ctx.plugin(SystemPrompt);
await ctx.plugin(Tools);
const box = Sandbox.create();
const session = await box.spawn();
try {
  const plugin = ctx.plugin(sandboxPlugin(session, { timeout: 10 }));
  await plugin;
  const signal = new AbortController().signal;
  const call = async (name: string, code: string, id: string) => {
    const callId = ToolCallId(id);
    const tool = ctx.tools.executable(name);
    assert.ok(tool);
    const args = { code };
    const value = await tool.execute(args, {
      name,
      arguments: args,
      signal,
      callId,
      rootCallId: callId,
      token: Symbol() as ToolExecutionToken,
      deferContext() {},
      concludeTurn() {},
    });
    assert.ok(typeof value === "string");
    return JSON.parse(value);
  };
  const first = await call("sandbox_bash", "echo 21 > workspace/value", "one");
  assert.equal(first.exitCode, 0, first.stderr);
  const result = await call(
    "sandbox_ts",
    "import {readFileSync} from 'node:fs'; const n: number = Number(readFileSync('workspace/value','utf8')); console.log(n*2)",
    "two",
  );
  assert.equal(result.exitCode, 0, result.stderr);
  assert.equal(result.stdout.trim(), "42");
  assert.equal(result.callId, "two");
  await plugin.dispose();
  assert.equal(ctx.tools.definitions().length, 0);
  console.log("DSH", result.stdout.trim());
} finally {
  await ctx.fiber.dispose();
  await session.close();
  await box.close();
}
