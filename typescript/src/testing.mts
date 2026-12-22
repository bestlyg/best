import assert from "node:assert/strict";
import type { SandboxBackend } from "./contracts.mjs";
import { Sandbox } from "./core.mjs";
import { VirtualFileSystem } from "./vfs.mjs";
import { MemoryVolume, type Volume, VolumeCapabilities } from "./volumes.mjs";

/** Check a disposable volume containing only sample.txt with the six bytes sample. */
export async function checkVolumeContract(
  volume: Volume,
  { writable = false }: { writable?: boolean } = {},
): Promise<void> {
  const fs = new VirtualFileSystem({ "/input": volume });
  const entries = await fs.listDir("/input");
  assert.deepEqual(
    entries.map((e) => [e.name, e.type]),
    [["sample.txt", "file"]],
  );
  const name = "sample.txt";
  assert(entries[0].size === undefined || entries[0].size === 6);
  assert.equal(await fs.readFile("/input/sample.txt"), "sample");
  assert.equal((await volume.stat(name)).size, 6);
  assert.equal(
    new TextDecoder().decode(await volume.readRange(name, 1, 3)),
    "amp",
  );
  await assert.rejects(volume.read(name, { maxBytes: 5 }));
  if (!writable) return;
  const version = await volume.commit("probe", Buffer.from("0"), {
    version: null,
  });
  assert(version, "Missing version");
  try {
    const results = await Promise.allSettled(
      ["a", "b"].map((v) =>
        volume.commit("probe", Buffer.from(v), { version }),
      ),
    );
    const updates = results.filter((r) => r.status === "fulfilled");
    assert.equal(updates.length, 1, "Expected one versioned update");
    assert.equal(updates[0].value, (await volume.stat("probe")).version);
    assert(
      ["a", "b"].includes(
        new TextDecoder().decode(await volume.read("probe", { maxBytes: 1 })),
      ),
    );
  } finally {
    await volume.unlink("probe");
  }
}

/** Run two Bash calls against a disposable backend, then close it. */
export async function checkBackendContract(
  backend: SandboxBackend,
): Promise<void> {
  const box = Sandbox.create({ backend, runtimes: ["bash"] });
  try {
    const session = await box.spawn({
      mounts: {
        "/output": new MemoryVolume(
          {},
          { capabilities: VolumeCapabilities.readWrite() },
        ),
      },
    });
    try {
      const path = "/output/contract.txt";
      const ok = await session.bash('printf ok > "output/contract.txt"');
      assert.equal(ok.exitCode, 0);
      assert.equal(await session.vfs.readFile(path), "ok");
      const failed = await session.bash(
        'printf bad > "output/contract.txt"; exit 7',
      );
      assert.equal(failed.exitCode, 7);
      assert.equal(await session.vfs.readFile(path), "ok");
    } finally {
      await session.close();
    }
    assert.equal(box.list().length, 0);
  } finally {
    await box.close();
  }
}
