import { z } from "zod";
import { Command, SandboxConfig } from "best-sandbox";
import { VolumeCapabilities, MemoryVolume } from "best-vfs";
import { diagnoseBackend } from "best-sandbox/backend";
import assert from "node:assert/strict";
import { parseArgs } from "node:util";

const { positionals, values } = parseArgs({
  options: { reuse: { type: "boolean" }, diagnose: { type: "boolean" } },
  allowPositionals: true,
});
const cfg = await SandboxConfig.fromFile(
  positionals[0] ?? import.meta.dirname + "/sandbox.toml",
);
if (values.diagnose) {
  const report = diagnoseBackend(await cfg.backend());
  console.log(JSON.stringify(report));
  if (report.missing.length) process.exitCode = 1;
} else await run();

async function run() {
  // The optional check needs a backend with callbacks and positive idle_seconds.
  const box = await cfg.create({
    mounts: { "/input": new MemoryVolume({ value: "21" }) },
    commands: values.reuse
      ? [
          new Command("job_label", {
            input: z.strictObject({}),
            output: z.string(),
            handler: (scope) => scope.executionId,
          }),
        ]
      : [],
  });
  try {
    let instance;
    const s = await box.spawn({
      mounts: {
        "/workspace": new MemoryVolume(
          {},
          { capabilities: VolumeCapabilities.readWrite() },
        ),
      },
      sessionId: "first",
      executionId: "one",
    });
    try {
      assert.equal(s.instanceId, undefined);
      const first = await s.bash('cat "$PROBE_INPUT" > workspace/x', {
        env: { PROBE_INPUT: "input/value" },
      });
      assert.equal(first.exitCode, 0, first.stderr);
      await s.vfs.writeFile(
        "/workspace/probe.mts",
        "import {readFileSync} from 'node:fs'; const n: number = Number(readFileSync('workspace/x','utf8')); console.log(n*2)",
      );
      const second = await s.runFile("/workspace/probe.mts");
      assert.equal(second.exitCode, 0, second.stderr);
      assert.equal(second.stdout.trim(), "42");
      if (values.reuse) {
        instance = s.instanceId;
        assert.ok(instance);
        assert.equal((await s.bash("job_label")).stdout, "one");
      }
    } finally {
      await s.close();
    }
    const next = await box.spawn({
      mounts: {
        "/workspace": new MemoryVolume(
          {},
          { capabilities: VolumeCapabilities.readWrite() },
        ),
      },
      sessionId: "second",
      executionId: "two",
    });
    try {
      assert.equal(next.instanceId, undefined);
      assert.ok(
        !(await next.vfs.listDir("/workspace")).some((e) => e.name === "x"),
      );
      if (values.reuse) {
        // Check the guest view and the new callback scope on the same VM.
        const result = await next.bash("test ! -e workspace/x && job_label");
        assert.equal(result.exitCode, 0, result.stderr);
        assert.equal(result.stdout, "two");
        assert.equal(next.instanceId, instance);
      }
    } finally {
      await next.close();
    }
  } finally {
    await box.close();
  }
  console.log(box.backend.name, values.reuse ? "reuse ok" : "ok");
}
