import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import * as b from "../dist/index.mjs";

test("workspace and scratch are reserved and cannot be reconfigured", async (t) => {
  const dir = await mkdtemp(join(tmpdir(), "bs-paths-"));
  t.after(() => rm(dir, { recursive: true, force: true }));
  const file = join(dir, "sandbox.toml");
  for (const [option, field] of [
    ["workspacePath", "workspace_path"],
    ["tempPath", "temp_path"],
  ]) {
    await writeFile(file, field + ' = "/project"');
    await assert.rejects(b.SandboxConfig.fromFile(file));
    assert.throws(() => b.Sandbox.create({ [option]: "/project" }));
  }
  const volume = new b.MemoryVolume();
  for (const path of ["/workspace", "/tmp", "/usr", "/com1", "/dir/sub"])
    assert.throws(() => b.Sandbox.create({ mounts: { [path]: volume } }));
  const box = b.Sandbox.create();
  t.after(() => box.close());
  await assert.rejects(box.spawn({ mounts: { "/tmp": volume } }));
  const s = await box.spawn();
  for (const path of ["/tmp", "/workspace"])
    await assert.rejects(s.setResource(path, volume));
  assert.deepEqual(Object.keys(s.vfs.bindings()), ["/workspace"]);
  await s.vfs.writeFile("/workspace/x", "ok");
  const data = await s.snapshot();
  const locked = await box.spawn({
    permissions: { denyWrite: ["/workspace"] },
  });
  await assert.rejects(locked.restore(data), /denied/);
});

for (const workspaceMode of ["sync", "incremental"])
  test(
    "fixed workspace, history, scratch and Node environment " + workspaceMode,
    async (t) => {
      const box = b.Sandbox.create({
        workspaceMode,
        mounts: { "/project": new b.MemoryVolume({ input: "data" }) },
        backend: b.localBackend({ volumeMode: "sync" }),
      });
      t.after(() => box.close());
      const s = await box.spawn();
      await s.vfs.writeFile("/workspace/x", "hello");
      const result = await s.bash(
        'set -eu; test "$PWD" = "$BEST_SANDBOX_WORKSPACE"; cat x ../project/input > "$TMPDIR/part"; cat "$TMPDIR/part" > "$BEST_SANDBOX_WORKSPACE/out"',
        { cwd: "/workspace" },
      );
      assert.equal(result.exitCode, 0, result.stderr);
      assert.equal(await s.vfs.readFile("/workspace/out"), "hellodata");
      const check = await s.ts(
        'import {tmpdir} from "node:os"; import {existsSync,readFileSync} from "node:fs";' +
          'const p:string=tmpdir(); if (p!==process.env.TMPDIR || p===process.env.BEST_SANDBOX_WORKSPACE || existsSync(p+"/part")) throw Error(p);' +
          'console.log(readFileSync(process.env.BEST_SANDBOX_WORKSPACE+"/out","utf8"))',
      );
      assert.equal(check.stdout, "hellodata\n", check.stderr);
      const data = await s.snapshot();
      const history = new b.WorkspaceHistory(
        new b.MemoryVolume(
          {},
          { capabilities: b.VolumeCapabilities.readWrite() },
        ),
      );
      const version = await history.capture(s);
      await s.vfs.writeFile("/workspace/x", "edited");
      await history.restore(s, version, { replace: true });
      assert.equal(await s.vfs.readFile("/workspace/x"), "hello");
      const other = await box.spawn();
      await other.restore(data);
      assert.equal(await other.vfs.readFile("/workspace/out"), "hellodata");
      assert.equal(await other.vfs.readFile("/project/input"), "data");
      assert.deepEqual(
        (await other.vfs.listDir("/workspace")).map((x) => x.name).sort(),
        ["out", "x"],
      );
    },
  );
