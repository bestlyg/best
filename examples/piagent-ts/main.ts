import assert from "node:assert/strict";
import { Agent } from "@earendil-works/pi-agent-core";
import { Sandbox } from "best-sandbox";
import { attachSandboxTools } from "best-sandbox/piagent";

const box = Sandbox.create();
const session = await box.spawn();
try {
  const agent = new Agent({
    streamFn: () => {
      throw Error("This example calls tools offline");
    },
  });
  const detach = attachSandboxTools(agent, session, { timeout: 10 });
  const [bash, ts] = agent.state.tools;
  const first = await bash.execute("one", {
    code: "echo 21 > workspace/value",
  });
  assert.equal(first.details.exitCode, 0, first.details.stderr);
  const result = await ts.execute("two", {
    code: "import {readFileSync} from 'node:fs'; const n: number = Number(readFileSync('workspace/value','utf8')); console.log(n*2)",
  });
  assert.equal(result.details.exitCode, 0, result.details.stderr);
  assert.equal(result.details.callId, "two");
  assert.equal(result.details.stdout.trim(), "42");
  detach();
  assert.equal(agent.state.tools.length, 0);
  console.log("Pi Agent", result.details.stdout.trim());
} finally {
  await session.close();
  await box.close();
}
