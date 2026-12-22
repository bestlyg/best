import assert from "node:assert/strict";
import test from "node:test";
import * as sandbox from "best-sandbox";
import * as vfs from "best-vfs";

test("BestVFS mounts preserve permissions and ownership across sessions", async () => {
  assert.equal(sandbox.Volume, vfs.Volume);
  assert.equal(sandbox.MemoryVolume, vfs.MemoryVolume);
  const source = new vfs.MemoryVolume({ public: "ok", secret: "hidden" });
  const fs = new vfs.VirtualFileSystem(
    {
      "/data": new vfs.UnionVolume({ base: source }),
      "/out": new vfs.MemoryVolume(
        {},
        { capabilities: vfs.VolumeCapabilities.readWrite() },
      ),
    },
    { denyRead: ["/data/secret"], denyWrite: ["/out/locked"] },
  );
  const box = sandbox.Sandbox.create({ vfs: fs });
  fs.unmount("/data");
  try {
    const session = await box.spawn();
    try {
      assert.equal(await session.vfs.readFile("/data/public"), "ok");
      await assert.rejects(session.vfs.readFile("/data/secret"), /denied/i);
      await assert.rejects(
        session.vfs.writeFile("/out/locked", "blocked"),
        /denied/i,
      );
      assert.throws(() => session.vfs.unmount("/out"), /fixed/);
      await session.vfs.writeFile("/out/result", "saved");
    } finally {
      await session.close();
    }
    assert.equal(await fs.readFile("/out/result"), "saved");
  } finally {
    await box.close();
  }
  assert.throws(
    () =>
      sandbox.Sandbox.create({
        vfs: new vfs.VirtualFileSystem({ "/tmp": source }),
      }),
    /mount/i,
  );
});
