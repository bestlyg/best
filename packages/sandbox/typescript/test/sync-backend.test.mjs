import { workMounts } from "./mounts.mjs";
import { test } from "node:test";
import assert from "node:assert/strict";
import { Sandbox, SyncBackend } from "../dist/index.mjs";
import { MemoryVolume } from "best-vfs";

test("sync job uses a filtered view and commits explicit changes", async (t) => {
  const backend = new SyncBackend(async (job, signal) => {
    signal.throwIfAborted();
    assert.equal(job.scope.env.LABEL, "new");
    assert.deepEqual(
      [job.kind, job.entry, job.code, job.cwd, job.stdin, job.argv],
      ["bash", "/input/main.sh", "", "/workspace", "b", ["a"]],
    );
    assert.equal(
      Buffer.from(job.files["/input/main.sh"]).toString(),
      "example",
    );
    assert(!Object.hasOwn(job.files, "/input/secret"));
    assert.deepEqual(job.writableMounts, ["/workspace"]);
    return {
      exitCode: 0,
      stdout: "ok",
      files: {
        "/workspace/new": null,
        "/workspace/new/bin": new Uint8Array([255]),
      },
      removed: ["/workspace/old"],
    };
  });
  const box = Sandbox.create({
    backend,
    mounts: {
      "/input": new MemoryVolume({ "main.sh": "example", secret: "x" }),
    },
    permissions: { denyRead: ["/input/secret"] },
    workspaceCommit: "manual",
    env: { LABEL: "old" },
  });
  t.after(() => box.close());
  const s = await box.spawn({ mounts: workMounts() });
  await s.vfs.writeFile("/workspace/old", "delete");
  await s.vfs.writeFile("/workspace/keep", "keep");
  assert.equal(
    (
      await s.runFile("/input/main.sh", {
        argv: ["a"],
        stdin: "b",
        cwd: "/workspace",
        env: { LABEL: "new" },
      })
    ).stdout,
    "ok",
  );
  assert.equal(await s.vfs.readFile("/workspace/old"), "delete");
  await s.commit();
  assert.equal(await s.vfs.readFile("/workspace/keep"), "keep");
  assert.deepEqual([...(await s.vfs.download("/workspace/new/bin"))], [255]);
  await assert.rejects(s.vfs.readFile("/workspace/old"));
});
test("failed jobs and invalid updates leave files unchanged", async (t) => {
  const backend = new SyncBackend(async (job) => {
    const files = { "/workspace/x": Buffer.from("bad") };
    if (job.code === "failure") return { exitCode: 1, files };
    if (job.code === "oversize")
      return { exitCode: 0, stdout: "好", stderr: "!", files };
    return { exitCode: 0, files: { ...files, [job.code]: Buffer.from("x") } };
  });
  const box = Sandbox.create({
    backend,
    mounts: { "/input": new MemoryVolume() },
    permissions: { denyWrite: ["/workspace/no"] },
  });
  t.after(() => box.close());
  const s = await box.spawn({ mounts: workMounts() });
  await s.vfs.writeFile("/workspace/x", "base");
  for (const code of [
    "/input/other",
    "/workspace/no",
    "/workspace/../x",
    "/unknown/y",
    "/workspace/none/x",
    "oversize",
  ])
    await assert.rejects(s.bash(code, { maxOutputBytes: 3 }));
  assert.equal((await s.bash("failure")).exitCode, 1);
  assert.equal(await s.vfs.readFile("/workspace/x"), "base");
});
test("sync rejects unsupported features and excess data", async (t) => {
  const backend = new SyncBackend(async () =>
    assert.fail("unsafe job reached provider"),
  );
  assert.throws(
    () => Sandbox.create({ backend, workspaceMode: "incremental" }),
    /stream/,
  );
  for (const [options, error] of [
    [{ permissions: { network: "allow" } }, /offline/],
    [{ limits: { processes: 1 } }, /OS limits/],
    [{ limits: { workspaceBytes: 3 } }, /transfer/],
  ]) {
    const box = Sandbox.create({
      backend,
      mounts: {
        "/a": new MemoryVolume({ x: "aa" }),
        "/b": new MemoryVolume({ y: "bb" }),
      },
      ...options,
    });
    t.after(() => box.close());
    await assert.rejects(async () => (await box.spawn()).bash("job"), error);
  }
});
test("sync cancellation reaches the service", { timeout: 3000 }, async (t) => {
  const started = Promise.withResolvers();
  const backend = new SyncBackend(async (_, signal) => {
    started.resolve();
    await new Promise((resolve) =>
      signal.addEventListener("abort", resolve, { once: true }),
    );
    return { exitCode: 0, files: { "/workspace/late": Buffer.from("bad") } };
  });
  const box = Sandbox.create({ backend });
  t.after(() => box.close());
  const s = await box.spawn({ mounts: workMounts() });
  const call = s.bash("job", { callId: "job" });
  await started.promise;
  assert(s.cancel("job"));
  await assert.rejects(call);
  await assert.rejects(s.vfs.readFile("/workspace/late"));
});
