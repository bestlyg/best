import assert from "node:assert/strict";
import { Sandbox, loggerPlugin, type SandboxPlugin } from "best-sandbox";
import { MemoryVolume } from "best-vfs";

const lines: string[] = [];
const counts = new Map<string, number>();
const metrics: SandboxPlugin = {
  name: "metrics",
  onExecutionEnd(event) {
    counts.set(event.status, (counts.get(event.status) ?? 0) + 1);
  },
};

const box = Sandbox.create({
  plugins: [
    loggerPlugin({
      info(text) {
        lines.push(text);
      },
    }),
    metrics,
    {
      async onBeforeExecute() {
        return {
          mounts: { "/input": new MemoryVolume({ "value.txt": "42" }) },
          env: { SOURCE: "input/value.txt" },
        };
      },
    },
  ],
});
const session = await box.spawn();
try {
  const result = await session.bash('cat "$SOURCE"', { callId: "demo" });
  assert.ok(session.lastSync?.complete);
  assert.equal(result.stdout.trim(), "42");
} finally {
  await session.close();
  await box.close();
}

const logs = lines.map((line) => JSON.parse(line));
assert.equal(logs.at(-1).op, "session.close");
const end = logs.find((event) => event.op === "execution.end");
assert.equal(end.callId, "demo");
assert.ok(end.elapsedMs >= 0);
console.log("plugins", counts.get("succeeded"), end.status);
