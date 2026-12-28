import { workMounts } from "./mounts.mjs";
import { test } from "node:test";
import assert from "node:assert/strict";
import {
  Sandbox,
  SandboxBackend,
  SyncBackend,
} from "../dist/index.mjs";
import { MemoryVolume, VolumeCapabilities } from "best-vfs";
import cases from "../../contracts/backend-replies.json" with { type: "json" };

async function setup(t, reply, options = {}) {
  const box = Sandbox.create({
    backend: SandboxBackend.create({
      name: "test",
      async run() {
        return reply;
      },
    }),
    mounts: { "/input": new MemoryVolume() },
    limits: { files: 2, fileBytes: 2, workspaceBytes: 3 },
    ...options,
  });
  t.after(() => box.close());
  return box.spawn({ mounts: workMounts() });
}

for (const [name, reply] of Object.entries(cases.invalid)) {
  test("reject before publishing: " + name, async (t) => {
    const s = await setup(t, reply);
    await s.vfs.writeFile("/workspace/x", "ok");
    await assert.rejects(s.bash("test", { maxOutputBytes: 3 }));
    assert.equal(await s.vfs.readFile("/workspace/x"), "ok");
  });
}
for (const [i, reply] of cases.valid.entries()) {
  test("valid reply " + i, async (t) => {
    const s = await setup(t, reply);
    const r = await s.bash("test", { maxOutputBytes: 3 });
    assert.equal(r.outputLimited, reply.outputLimited ?? false);
    assert.equal(r.timedOut, reply.timedOut ?? false);
    if (reply.trees) assert.equal(await s.vfs.readFile("/workspace/x"), "AB");
  });
}
test("sync write order is independent of backend directory order", async (t) => {
  const workspace = { b: "Yg==", aa: "Yw==", a: "YQ==" };
  const s = await setup(
    t,
    { exitCode: 0, trees: { workspace } },
    { limits: {} },
  );
  await s.bash("test");
  assert.deepEqual(s.lastSync.written, [
    "/workspace/a",
    "/workspace/b",
    "/workspace/aa",
  ]);
});
test("manual commit owns result", async (t) => {
  const tree = { x: "QUJD" };
  const s = await setup(
    t,
    { exitCode: 0, trees: { workspace: tree } },
    { workspaceCommit: "manual", limits: {} },
  );
  await s.bash("test");
  tree.x = "REVG";
  await s.commit();
  assert.equal(await s.vfs.readFile("/workspace/x"), "ABC");
});
test("sync input budget stops before read", async (t) => {
  const reads = [];
  class Count extends MemoryVolume {
    async read(path, opts) {
      reads.push(opts.maxBytes);
      return super.read(path, opts);
    }
  }
  const box = Sandbox.create({
    backend: new SyncBackend(async () =>
      assert.fail("oversized input reached provider"),
    ),
    limits: { workspaceBytes: 3 },
    mounts: Object.fromEntries(
      ["/a", "/b", "/c"].map((root) => [root, new Count({ x: "12" })]),
    ),
  });
  t.after(() => box.close());
  const s = await box.spawn();
  await assert.rejects(s.bash("test"), /transfer/);
  assert.deepEqual(reads, [3]);
});

test("call limits reject coercion and fractional bytes", async (t) => {
  const s = await setup(t, { exitCode: 0 });
  for (const options of [
    { timeout: true },
    { maxOutputBytes: 1.5 },
    { maxOutputBytes: "1" },
  ]) {
    await assert.rejects(s.bash("test", options), /execution limits/);
    assert.throws(() => s.bindRuntime("bash", options), /execution limits/);
  }
});

test("sync overflow never publishes and delta has a separate budget", async (t) => {
  const box = Sandbox.create({
    backend: new SyncBackend(async (job) =>
      job.code === "overflow"
        ? {
            exitCode: 1,
            outputLimited: true,
            files: { "/workspace/old": Buffer.from("no") },
          }
        : { exitCode: 0, files: { "/workspace/new": Buffer.from("ok") } },
    ),
    limits: { workspaceBytes: 2 },
    workspaceCommit: "completed",
  });
  t.after(() => box.close());
  const s = await box.spawn({ mounts: workMounts() });
  await s.vfs.writeFile("/workspace/old", "ab");
  assert.equal((await s.bash("overflow")).outputLimited, true);
  assert.equal(await s.vfs.readFile("/workspace/old"), "ab");
  await s.bash("add");
  assert.equal(await s.vfs.readFile("/workspace/new"), "ok");
});

test("sync reads unknown size once and resets budget per call", async (t) => {
  const reads = [];
  class Count extends MemoryVolume {
    async listDir(path) {
      return [{ name: "x", type: "file" }];
    }
    async read(path, opts) {
      reads.push(opts.maxBytes);
      return super.read(path, opts);
    }
  }
  const box = Sandbox.create({
    backend: new SyncBackend(async () => ({ exitCode: 0 })),
    limits: { workspaceBytes: 5, fileBytes: 4 },
    mounts: Object.fromEntries(
      ["/a", "/b"].map((root) => [
        root,
        new Count(
          { x: "12" },
          { capabilities: VolumeCapabilities.readWrite() },
        ),
      ]),
    ),
  });
  t.after(() => box.close());
  const s = await box.spawn();
  await s.bash("first");
  await s.bash("second");
  assert.deepEqual(reads, [4, 3, 4, 3]);
});

test("direct sync handle validates both directions", async (t) => {
  const calls = [];
  const backend = new SyncBackend(async (job) => {
    calls.push(job.code);
    if (job.code === "path")
      return { exitCode: 0, files: { "/workspace/a/x": Buffer.from("x") } };
    return { exitCode: 0, stdout: "too long" };
  });
  const box = Sandbox.create({ backend, limits: { workspaceBytes: 2 } });
  t.after(() => box.close());
  const s = await box.spawn({ mounts: workMounts() }),
    signal = new AbortController().signal;
  const handle = await backend.open(s.scope, signal);
  try {
    for (const [code, content, error] of [
      ["large", "QUJD", /transfer/],
      ["bad", "!", /Base64/],
      ["out", "YQ==", /Output/],
      ["path", "", /parent/],
    ]) {
      const frame = {
        protocol: 10,
        kind: "bash",
        code,
        timeout: 1,
        maxOutput: 2,
        commands: [],
        denyWrite: [],
        mounts: {
          workspace: { mode: "sync", writable: true, files: { x: content } },
        },
      };
      await assert.rejects(handle.run(frame, undefined, signal), error);
    }
    assert.deepEqual(calls, ["out", "path"]);
  } finally {
    await handle.close();
  }
});
