import { workMounts } from "./mounts.mjs";
import { test } from "node:test";
import assert from "node:assert/strict";
import { Sandbox } from "../dist/index.mjs";
test("incremental workspace sends only changed file bodies", async (t) => {
  const counts = [];
  const box = Sandbox.create({
      plugins: [
        {
          onWorkspaceTransfer: ({ sentBytes, receivedBytes }) =>
            counts.push([sentBytes, receivedBytes]),
        },
      ],
      workspaceMode: "incremental",
      workspaceCommit: "completed",
    }),
    s = await box.spawn({ mounts: workMounts() });
  t.after(async () => {
    await s.close();
    await box.close();
  });
  const m = 1 << 20;
  await s.vfs.upload("/workspace/one", Buffer.alloc(9 * m, 1));
  for (let i = 0; i < 3; i++)
    assert.equal(
      (await s.bash('test -f "$BEST_SANDBOX_ROOT/workspace/one"')).exitCode,
      0,
    );
  await s.vfs.upload("/workspace/two", Buffer.alloc(24 * m, 2));
  assert.equal(
    (await s.bash('cd "$BEST_SANDBOX_ROOT/workspace"; echo ok > log;exit 7'))
      .exitCode,
    7,
  );
  assert.deepEqual(counts, [
    [9 * m, 0],
    [0, 0],
    [0, 0],
    [24 * m, 3],
  ]);
  assert.equal(await s.vfs.readFile("/workspace/log"), "ok\n");
  await s.bash(
    'cd "$BEST_SANDBOX_ROOT/workspace"; rm one log; mkdir log; echo hello > log/sub; : > empty',
  );
  assert.deepEqual(await s.vfs.listDir("/workspace"), [
    { name: "empty", type: "file", size: 0 },
    { name: "log", type: "directory" },
    { name: "two", type: "file", size: 24 * m },
  ]);
  await s.bash(
    'cd "$BEST_SANDBOX_ROOT/workspace"; rm -r log; echo hello > log',
  );
  assert.equal(await s.vfs.readFile("/workspace/log"), "hello\n");
  assert.deepEqual(counts.at(-1), [0, 6]);
  await s.vfs.upload("/workspace/big", Buffer.alloc(64 * m));
  assert.equal((await s.bash("true")).exitCode, 0);
  assert.deepEqual(counts.at(-1), [64 * m, 0]);
});
for (const workspaceMode of ["sync", "incremental"])
  test("manual commit and conflicts " + workspaceMode, async (t) => {
    const box = Sandbox.create({ workspaceMode, workspaceCommit: "manual" }),
      s = await box.spawn({ mounts: workMounts() });
    t.after(async () => {
      await s.close();
      await box.close();
    });
    const path = "/workspace/log",
      script = 'echo diagnostic > "$BEST_SANDBOX_ROOT/workspace/log";exit 7';
    await s.bash(script);
    assert.deepEqual(await s.vfs.listDir("/workspace"), []);
    await assert.rejects(s.bash("true"), /discard/);
    await s.discard();
    await s.bash(script);
    await s.commit();
    assert.equal(await s.vfs.readFile(path), "diagnostic\n");
    await s.bash('echo guest > "$BEST_SANDBOX_ROOT/workspace/log"');
    await s.vfs.writeFile(path, "host");
    await assert.rejects(s.commit(), /Version conflict/);
    await s.discard();
    assert.equal(await s.vfs.readFile(path), "host");
  });

test("separate preparation, collection and stream budgets", async (t) => {
  const box = Sandbox.create({
    workspaceMode: "incremental",
    limits: { transferSeconds: 5, stderrBytes: 4, outputBytes: 3 },
  });
  const s = await box.spawn({ mounts: workMounts() });
  t.after(async () => {
    await s.close();
    await box.close();
  });
  await s.vfs.writeFile("/workspace/in", "hello");
  const r = await s.bash(
    "printf abc; printf 1234 >&2; cat workspace/in > workspace/out",
    { timeout: 1 },
  );
  assert.equal(r.exitCode, 0);
  assert.equal(await s.vfs.readFile("/workspace/out"), "hello");
  assert.notEqual((await s.bash("printf 12345 >&2")).exitCode, 0);
  assert.equal((await s.bash("sleep 2", { timeout: 0.3 })).timedOut, true);
});

test("timeout waiting for a transfer is not a completed script", async (t) => {
  const { SandboxBackend } = await import("../dist/index.mjs");
  let runs = 0;
  const backend = SandboxBackend.create({
    name: "custom",
    supportsIncremental: true,
    open: async () => ({
      async run(frame, dispatch, signal) {
        if (frame.purgeCache) return { exitCode: 0, stdout: "", stderr: "" };
        runs++;
        await dispatch({ op: "phase", stage: "execute" });
        await dispatch({ op: "phase", stage: "collect" });
        await new Promise((resolve, reject) => {
          const wait = setTimeout(resolve, 5000);
          signal.addEventListener(
            "abort",
            () => {
              clearTimeout(wait);
              reject(signal.reason);
            },
            { once: true },
          );
        });
        throw Error("should have been interrupted");
      },
      async close() {},
    }),
  });
  const box = Sandbox.create({
    backend,
    workspaceMode: "incremental",
    workspaceCommit: "completed",
    limits: { transferSeconds: 1 },
  });
  const s = await box.spawn({ mounts: workMounts() });
  t.after(async () => {
    await s.close();
    await box.close();
  });
  await s.vfs.writeFile("/workspace/input", "host");
  await assert.rejects(s.bash("false", { timeout: 30 }), /transfer timed out/);
  assert.equal(await s.vfs.readFile("/workspace/input"), "host");
  assert.equal(runs, 1);
});
