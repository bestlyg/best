import { test } from "node:test";
import assert from "node:assert/strict";
import { Sandbox } from "../dist/index.mjs";
import { Transfer } from "../dist/workspace.mjs";
test("incremental workspace sends only changed file bodies", async (t) => {
  const counts = [],
    verify = Transfer.prototype.verify;
  t.mock.method(Transfer.prototype, "verify", function (...args) {
    verify.call(this, ...args);
    counts.push([this.sentBytes, this.receivedBytes]);
  });
  const box = Sandbox.create({
      workspaceMode: "incremental",
      workspaceCommit: "completed",
    }),
    s = await box.spawn();
  t.after(async () => {
    await s.close();
    await box.close();
  });
  const m = 1 << 20;
  await s.upload("/workspace/one", Buffer.alloc(9 * m, 1));
  for (let i = 0; i < 2; i++)
    assert.equal(
      (await s.bash('test -f "$BEST_SANDBOX_WORKSPACE/one"')).exitCode,
      0,
    );
  await s.upload("/workspace/two", Buffer.alloc(24 * m, 2));
  assert.equal(
    (await s.bash('cd "$BEST_SANDBOX_WORKSPACE"; echo ok > log;exit 7'))
      .exitCode,
    7,
  );
  assert.deepEqual(counts, [
    [9 * m, 0],
    [0, 0],
    [24 * m, 3],
  ]);
  assert.equal(await s.readFile("/workspace/log"), "ok\n");
  await s.bash(
    'cd "$BEST_SANDBOX_WORKSPACE"; rm one log; mkdir log; echo hello > log/sub; : > empty',
  );
  assert.deepEqual(await s.listDir("/workspace"), ["empty", "log/", "two"]);
  await s.bash('cd "$BEST_SANDBOX_WORKSPACE"; rm -r log; echo hello > log');
  assert.equal(await s.readFile("/workspace/log"), "hello\n");
  assert.deepEqual(counts.at(-1), [0, 6]);
  await s.upload("/workspace/big", Buffer.alloc(64 * m));
  assert.equal((await s.bash("true")).exitCode, 0);
  assert.deepEqual(counts.at(-1), [64 * m, 0]);
});
for (const workspaceMode of ["sync", "incremental"])
  test("manual commit and conflicts " + workspaceMode, async (t) => {
    const box = Sandbox.create({ workspaceMode, workspaceCommit: "manual" }),
      s = await box.spawn();
    t.after(async () => {
      await s.close();
      await box.close();
    });
    const path = "/workspace/log",
      script = 'echo diagnostic > "$BEST_SANDBOX_WORKSPACE/log";exit 7';
    await s.bash(script);
    assert.deepEqual(await s.listDir("/workspace"), []);
    await assert.rejects(s.bash("true"), /discard/);
    await s.discard();
    await s.bash(script);
    await s.commit();
    assert.equal(await s.readFile(path), "diagnostic\n");
    await s.bash('echo guest > "$BEST_SANDBOX_WORKSPACE/log"');
    await s.writeFile(path, "host");
    await assert.rejects(s.commit(), /Version conflict/);
    await s.discard();
    assert.equal(await s.readFile(path), "host");
  });
