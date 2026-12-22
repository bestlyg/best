import { workMounts } from "./mounts.mjs";
import assert from "node:assert/strict";
import { test } from "node:test";
import { Sandbox } from "best-sandbox";

test("the application keeps its own names, arguments and return shape", async () => {
  const box = Sandbox.create();
  const session = await box.spawn({ mounts: workMounts() });
  const run = session.bindRuntime("bash");
  const tools = {
    bash: async ({ command }) => (await run(command)).stdout.trim(),
    lookup: String,
  };
  try {
    assert.equal(session.instanceId, undefined);
    assert.deepEqual(session.inspect().executions, {});
    await tools.bash({ command: "echo 21 > workspace/n" });
    assert.equal(
      await tools.bash({ command: "echo $((2 * $(cat workspace/n)))" }),
      "42",
    );
    assert.equal(await session.vfs.readFile("/workspace/n"), "21\n");
    assert.deepEqual(Object.keys(tools), ["bash", "lookup"]);
    assert.equal(tools.lookup, String);
  } finally {
    await session.close();
    await box.close();
  }
  await assert.rejects(run("echo after-close"), /closed/i);
  assert.throws(() => session.bindRuntime("bash"), /closed/i);
});

test("callbacks capture budgets and ignore extra model fields", async () => {
  const box = Sandbox.create();
  const session = await box.spawn();
  try {
    assert.throws(() => session.bindRuntime("bash", { timeout: 0 }));
    const limits = { timeout: 0.2 };
    const run = session.bindRuntime("bash", limits);
    limits.timeout = 60;
    for (const code of [" ", null, { command: "echo ignored" }])
      await assert.rejects(run(code), /nonempty/);
    assert.deepEqual(session.inspect().executions, {});
    const timed = await run("sleep 5", { timeout: 60 });
    assert.equal(timed.exitCode, 124);
    assert.equal(timed.timedOut, true);
    const small = session.bindRuntime("bash", { maxOutputBytes: 3 });
    assert.ok((await small("printf abcdef", { maxOutputBytes: 999 })).exitCode);
    assert.equal(
      (
        await session.bindRuntime("bash")('echo "$EXTRA"', {
          env: { EXTRA: "leak" },
        })
      ).stdout,
      "\n",
    );
  } finally {
    await session.close();
    await box.close();
  }
});

test("callbacks forward IDs, cancellation and failures", async () => {
  const box = Sandbox.create();
  const session = await box.spawn();
  try {
    const run = session.bindRuntime("bash");
    const failed = await run("exit 7", { callId: "failed" });
    assert.equal(failed.callId, "failed");
    assert.equal(failed.exitCode, 7);
    const ac = new AbortController();
    const pending = run("sleep 10", { callId: "stop", signal: ac.signal });
    ac.abort();
    await assert.rejects(pending, { name: "AbortError" });
    assert.equal(session.inspect().executions.stop, "cancelled");
    await assert.rejects(
      run("echo ignored", { callId: "skip", signal: ac.signal }),
      { name: "AbortError" },
    );
    assert.equal(session.inspect().executions.skip, undefined);
    assert.equal((await run("echo ready")).stdout.trim(), "ready");
  } finally {
    await session.close();
    await box.close();
  }
});

test("bindings never cross session boundaries", async () => {
  const box = Sandbox.create();
  const a = await box.spawn({ mounts: workMounts() }),
    b = await box.spawn({ mounts: workMounts() });
  try {
    const left = a.bindRuntime("bash"),
      right = b.bindRuntime("bash");
    await left("echo private > workspace/value", { callId: "same" });
    assert.equal(
      (await right("test ! -e workspace/value", { callId: "same" })).exitCode,
      0,
    );
    assert.equal(await a.vfs.readFile("/workspace/value"), "private\n");
  } finally {
    await a.close();
    await b.close();
    await box.close();
  }
});
