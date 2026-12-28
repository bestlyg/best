import { AsyncLocalStorage } from "node:async_hooks";
import assert from "node:assert/strict";
import { Context } from "@deepseek-ai/cordis";
import SystemPrompt from "@deepseek-ai/dsh-system-prompt";
import { ToolCallId } from "@deepseek-ai/dsh-llm/brand";
import Tools, {
  defineTool,
  type ToolExecutionToken,
} from "@deepseek-ai/dsh-tools";
import { Sandbox, type RuntimeExecutor } from "best-sandbox";
import { MemoryVolume, VolumeCapabilities } from "best-vfs";

// The application defines bash once. Only its execution dependency changes.
const execution = new AsyncLocalStorage<RuntimeExecutor>();
const bash = defineTool({
  name: "bash",
  description: "Run a shell command and return its output.",
  parameters: { command: { type: "string", required: true } },
  output: {
    schema: { type: "string" },
    render: (_, text) => [{ type: "text", text }],
  },
  async execute({ command }, { signal, callId }) {
    const run = execution.getStore();
    if (!run) throw Error("No execution context for this request");
    const result = await run(command, { signal, callId });
    if (result.exitCode)
      throw Error(result.stderr || "Exit " + result.exitCode);
    return result.stdout;
  },
});

const ctx = new Context();
await ctx.plugin(SystemPrompt);
await ctx.plugin(Tools);
ctx.tools.register(bash);
const original = ctx.tools.definitions();

const box = Sandbox.create();
const session = await box.spawn({
  mounts: {
    "/workspace": new MemoryVolume(
      {},
      { capabilities: VolumeCapabilities.readWrite() },
    ),
  },
});
try {
  assert.deepEqual(
    ctx.tools.definitions().map((t) => t.name),
    ["bash"],
  );
  const call = async (command: string, id: string) => {
    const callId = ToolCallId(id);
    const tool = ctx.tools.executable("bash");
    assert.ok(tool);
    const args = { command };
    const value = await tool.execute(args, {
      name: "bash",
      arguments: args,
      callId,
      rootCallId: callId,
      signal: AbortSignal.timeout(15000),
      token: Symbol() as ToolExecutionToken,
      deferContext() {},
      concludeTurn() {},
    });
    assert.ok(typeof value === "string");
    return value;
  };
  await assert.rejects(call("echo ignored", "outside"), /No execution context/);
  const execute = session.bindRuntime("bash", { timeout: 10 });
  await execution.run(execute, async () => {
    await call("echo 21 > workspace/value", "one");
    const output = await call("echo $((2 * $(cat workspace/value)))", "two");
    assert.equal(output.trim(), "42");
    assert.equal(session.inspect().executions.two, "succeeded");
    assert.equal(await session.vfs.readFile("/workspace/value"), "21\n");
    console.log("DSH", output.trim());
  });
  assert.deepEqual(ctx.tools.definitions(), original);
  assert.equal(execution.getStore(), undefined);
} finally {
  await ctx.fiber.dispose();
  await session.close();
  await box.close();
}
