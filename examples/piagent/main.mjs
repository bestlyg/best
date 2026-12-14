import assert from "node:assert/strict";
import { Agent } from "@earendil-works/pi-agent-core";
import { Sandbox } from "best-sandbox";
import { sandboxTools } from "best-sandbox/piagent";

const box = Sandbox.create();
const session = await box.spawn();
try {
  const agent = new Agent({
    initialState: { tools: sandboxTools(session, { timeout: 10 }) },
    streamFn: () => {
      throw Error("This example calls tools offline");
    },
  });
  const [bash, python] = agent.state.tools;
  const first = await bash.execute("one", {
    code: "echo 21 > workspace/value",
  });
  assert.equal(first.details.exitCode, 0, first.details.stderr);
  const result = await python.execute("two", {
    code: "print(2 * int(open('workspace/value').read()))",
  });
  assert.equal(result.details.exitCode, 0, result.details.stderr);
  assert.equal(result.details.callId, "two");
  assert.equal(result.details.stdout.trim(), "42");
  console.log("Pi Agent", result.details.stdout.trim());
} finally {
  await session.close();
  await box.close();
}
