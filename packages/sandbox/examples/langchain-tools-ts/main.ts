import assert from "node:assert/strict";
import { tool } from "@langchain/core/tools";
import { z } from "zod";
import { Sandbox, SandboxManager, type RuntimeExecutor } from "best-sandbox";
import { MemoryVolume, VolumeCapabilities } from "best-vfs";

function bashTool(execute: RuntimeExecutor) {
  return tool(
    async ({ command }, config) => {
      const result = await execute(command, { signal: config.signal });
      if (result.exitCode)
        throw Error(result.stderr || "Exit " + result.exitCode);
      return result.stdout;
    },
    {
      name: "bash",
      description: "Run a shell command and return its output.",
      schema: z.strictObject({ command: z.string().min(1) }),
    },
  );
}

// The host restricts this conversation to two settings for the next instance.
const manager = new SandboxManager(
  { timeout: 30, outputBytes: 65536 },
  { timeout: 5 },
);
const sandboxManager = tool(
  async (request) => JSON.stringify(manager.handle(request)),
  {
    name: "sandbox_manager",
    description: "Inspect, preview, update or reset the next sandbox's limits.",
    schema: manager.parameters(),
  },
);
const result = await sandboxManager.invoke({
  action: "update",
  limits: { timeout: 10 },
});
assert.equal(JSON.parse(result).changed, true);
const box = Sandbox.create({ limits: manager.limits });
const session = await box.spawn({
  mounts: {
    "/workspace": new MemoryVolume(
      {},
      { capabilities: VolumeCapabilities.readWrite() },
    ),
  },
});
try {
  assert.equal(session.scope.limits.timeout, 10);
  const bash = bashTool(session.bindRuntime("bash"));
  assert.equal(bash.name, "bash");
  await bash.invoke({ command: "echo 21 > workspace/value" });
  const output = await bash.invoke({
    command: "echo $((2 * $(cat workspace/value)))",
  });
  assert.equal(output.trim(), "42");
  assert.equal(await session.vfs.readFile("/workspace/value"), "21\n");
  console.log("LangChain", output.trim());
} finally {
  await session.close();
  await box.close();
}
