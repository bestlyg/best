import { workMounts } from "./mounts.mjs";
import { test } from "node:test";
import assert from "node:assert/strict";
import * as b from "../dist/index.mjs";
import * as vfs from "best-vfs";
test("history deduplicates blocks, compares versions and restores a file", async (t) => {
  const store = new vfs.MemoryVolume(
      {},
      { capabilities: vfs.VolumeCapabilities.readWrite() },
    ),
    history = new b.WorkspaceHistory(store),
    box = b.Sandbox.create(),
    s = await box.spawn({ mounts: workMounts() });
  t.after(async () => {
    await s.close();
    await box.close();
  });
  await s.vfs.mkdir("/workspace/sub");
  await s.vfs.upload("/workspace/sub/a", Buffer.alloc(2 << 20, 120));
  await s.vfs.writeFile("/workspace/b", "before");
  const first = await history.capture(s, "/workspace");
  assert.equal(await history.capture(s, "/workspace"), first);
  assert.equal((await store.listDir("")).length, 3);
  await s.vfs.writeFile("/workspace/b", "after");
  await s.vfs.remove("/workspace/sub/a");
  const second = await history.capture(s, "/workspace");
  assert.deepEqual(await history.diff(first, second), {
    added: [],
    changed: ["b"],
    removed: ["sub/a"],
  });
  const view = await history.open(first);
  assert.equal(Buffer.from(await view.read("b")).toString(), "before");
  assert.deepEqual(
    (await view.listDir("sub")).map((x) => x.name),
    ["a"],
  );
  assert.equal(
    Buffer.from(await view.readRange("sub/a", (1 << 20) - 2, 4)).toString(),
    "xxxx",
  );
  await assert.rejects(view.unlink("b"));
  await history.restore(s, first, { mount: "/workspace", path: "sub/a" });
  assert.equal(await s.vfs.readFile("/workspace/b"), "after");
  const lengths = [];
  for await (const block of history.read(first, "sub/a"))
    lengths.push(block.length);
  assert.deepEqual(lengths, [1 << 20, 1 << 20]);
  await assert.rejects(history.restore(s, first, { mount: "/workspace" }));
  await history.restore(s, first, { mount: "/workspace", replace: true });
  assert.equal(await history.capture(s, "/workspace"), first);
  await store.commit(first, Buffer.from("[]"), { version: first });
  await assert.rejects(
    history.restore(s, first, { mount: "/workspace", replace: true }),
    /digest/,
  );
});
test("configured resource ceilings cannot be raised by scripts", async (t) => {
  const box = await new b.SandboxConfig({
      workspace_mode: "incremental",
      limits: { files: 2, workspace_bytes: 16, output_bytes: 8, timeout: 1 },
    }).create(),
    s = await box.spawn({ mounts: workMounts() });
  t.after(async () => {
    await s.close();
    await box.close();
  });
  assert.notEqual(
    (await s.bash("printf 123456789", { maxOutputBytes: 1024 })).exitCode,
    0,
  );
  assert.equal((await s.bash("sleep 5", { timeout: 5 })).timedOut, true);
  await assert.rejects(s.bash("touch a b c", { cwd: "/workspace" }));
  await assert.rejects(
    s.bash("echo 123456789123456789 > x", { cwd: "/workspace" }),
  );
  assert.deepEqual(await s.vfs.listDir("/workspace"), []);
  assert.throws(() => b.Sandbox.create({ limits: { files: -2 } }));
  assert.throws(() => new b.SandboxConfig({ limits: { cpuSeconds: 1 } }));
});

test("history ranges check only the requested blocks", async (t) => {
  const store = new vfs.MemoryVolume(
    {},
    { capabilities: vfs.VolumeCapabilities.readWrite() },
  );
  const history = new b.WorkspaceHistory(store);
  const box = b.Sandbox.create(),
    s = await box.spawn({ mounts: workMounts() });
  t.after(async () => {
    await s.close();
    await box.close();
  });
  await s.vfs.upload(
    "/workspace/x",
    Buffer.concat([Buffer.alloc(1 << 20, 97), Buffer.from("last")]),
  );
  const view = await history.open(await history.capture(s, "/workspace"));
  await store.unlink(await vfs.sha256Digest(Buffer.from("last")));
  assert.equal(Buffer.from(await view.readRange("x", 0, 2)).toString(), "aa");
  await assert.rejects(
    view.readRange("x", 1 << 20, 1),
    vfs.VolumeFileNotFoundError,
  );
  await assert.rejects(view.read("x"), vfs.VolumeFileNotFoundError);
});
