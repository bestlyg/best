import { z } from "zod";
// The integration test supplies loopback endpoints for both official SDKs.
import assert from "node:assert/strict";
import {
  CubeSandboxBackend,
  E2BSandboxBackend,
  Sandbox,
  Command,
} from "best-sandbox";

const [kind, endpoint, mode] = process.argv.slice(2);
assert.equal(new URL(endpoint).hostname, "127.0.0.1");
assert.equal(process.env.E2B_API_URL, endpoint);
assert.equal(process.env.E2B_SANDBOX_URL, endpoint);
const options = {
  template: "fixture",
  apiKey: "fixture-control",
  volumeMode: "sync",
};
class NamedCube extends CubeSandboxBackend {
  name = "team-cloud";
}
const backend =
  kind === "cube"
    ? new NamedCube({ ...options, endpoint, sandboxUrl: endpoint })
    : new E2BSandboxBackend(options);
const box = Sandbox.create({
  backend,
  commands: [
    new Command("input_num", {
      input: z.strictObject({}),
      output: z.string(),
      handler: (scope) => scope.env.NUMBER,
    }),
  ],
});
try {
  const session = await box.spawn();
  try {
    if (mode === "denied" || mode === "timeout") {
      await assert.rejects(
        session.bash("input_num"),
        mode === "denied" ? /rejected/ : /readiness timed out/,
      );
    } else if (mode === "cancel") {
      await assert.rejects(
        session.bash("input_num", { signal: AbortSignal.timeout(1200) }),
        { name: "TimeoutError" },
      );
    } else if (mode === "unprepared") {
      await assert.rejects(session.bash("input_num"), /bubblewrap/);
    } else if (mode === "missing") {
      await assert.rejects(
        session.bash("input_num"),
        /traffic authentication required/i,
      );
    } else {
      const reply = await session.bash("input_num", {
        timeout: 10,
        env: { NUMBER: "21" },
      });
      assert.equal(reply.exitCode, 0);
      assert.equal(reply.stdout, "21");
      assert.equal(session.instanceId, "fixture-id");
    }
  } finally {
    await session.close();
  }
} finally {
  await box.close();
}
