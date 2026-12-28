import assert from "node:assert/strict";
import { Agent, type AgentTool } from "@earendil-works/pi-agent-core";
import { obj, str } from "@earendil-works/pi-schema";
import { Sandbox, type RuntimeExecutor, type SandboxResult } from "best-sandbox";
import { MemoryVolume, VolumeCapabilities } from "best-vfs";

const parameters = obj({ command: str({ minLength: 1 }) });
function bashTool(
  run: RuntimeExecutor,
): AgentTool<typeof parameters, SandboxResult> {
  return {
    name: "bash",
    label: "Bash",
    description: "Run a shell command and return its output.",
    parameters,
    executionMode: "sequential",
    replay: "never",
    async execute(callId, { command }, signal) {
      const details = await run(command, { callId, signal });
      const isError = details.exitCode !== 0;
      const text = isError
        ? details.stderr || "Exit " + details.exitCode
        : details.stdout;
      return { content: [{ type: "text", text }], details, isError };
    },
  };
}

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
  const bash = bashTool(session.bindRuntime("bash", { timeout: 10 }));
  const agent = new Agent({
    initialState: { tools: [bash] },
    streamFn: () => {
      throw Error("This example calls tools offline");
    },
  });
  assert.deepEqual(
    agent.state.tools.map((t) => t.name),
    ["bash"],
  );
  await bash.execute("one", { command: "echo 21 > workspace/value" });
  const result = await bash.execute("two", {
    command: "echo $((2 * $(cat workspace/value)))",
  });
  assert.equal(result.isError, false);
  assert.equal(result.details.callId, "two");
  assert.equal(result.details.stdout.trim(), "42");
  assert.equal(await session.vfs.readFile("/workspace/value"), "21\n");
  console.log("Pi Agent", result.details.stdout.trim());
} finally {
  await session.close();
  await box.close();
}
