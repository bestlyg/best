import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import * as b from "../dist/index.mjs";

test("logical path options, TOML layers and static and dynamic collisions", async (t) => {
  const dir = await mkdtemp(join(tmpdir(), "bs-paths-"));
  t.after(() => rm(dir, { recursive: true, force: true }));
  const base = join(dir, "sandbox.toml");
  await writeFile(
    base,
    'workspace_path = "/project"\ntemp_path = "/scratch"\n',
  );
  const config = await b.SandboxConfig.fromFile(base);
  await assert.rejects(b.SandboxConfig.fromFiles([base, base]));
  const box = await config.create();
  t.after(() => box.close());
  assert.deepEqual([box.workspacePath, box.tempPath], ["/project", "/scratch"]);
  const override = await config.create({
    workspacePath: "/docs",
    tempPath: "/cache",
  });
  assert.deepEqual(
    [override.workspacePath, override.tempPath],
    ["/docs", "/cache"],
  );
  await override.close();
  for (const bad of [
    "",
    "/",
    "data",
    "/a/b",
    "/../etc",
    "/usr",
    "/com1",
    "/Bad",
    null,
    "/x\n",
  ]) {
    for (const [option, field] of [
      ["workspacePath", "workspace_path"],
      ["tempPath", "temp_path"],
    ]) {
      assert.throws(() => new b.SandboxConfig({ [field]: bad }));
      assert.throws(() => b.Sandbox.create({ [option]: bad }));
    }
  }
  await assert.rejects(config.create({ tempPath: "/project" }));
  const vol = new b.MemoryVolume();
  for (const target of ["/project", "/scratch"])
    await assert.rejects(config.create({ mounts: { [target]: vol } }));
  await assert.rejects(box.spawn({ mounts: { "/scratch": vol } }));
  const s = await box.spawn();
  await assert.rejects(s.setResource("/scratch", vol));
  assert.deepEqual(Object.keys(s.vfs.bindings()), ["/project"]);
  await s.vfs.writeFile("/project/x", "ok");
  const data = await s.snapshot();
  const locked = await box.spawn({ permissions: { denyWrite: ["/project"] } });
  await assert.rejects(locked.restore(data), /denied/);
});

for (const workspaceMode of ["sync", "incremental"])
  test(
    "configured workspace, history, scratch and Node environment " +
      workspaceMode,
    async (t) => {
      const box = b.Sandbox.create({
        workspacePath: "/project",
        tempPath: "/scratch",
        workspaceMode,
        mounts: { "/workspace": new b.MemoryVolume({ input: "data" }) },
        backend: b.localBackend({ volumeMode: "sync" }),
      });
      t.after(() => box.close());
      const s = await box.spawn();
      assert.equal(s.scope.workspacePath, "/project");
      assert.equal(s.vfs.workspacePath, "/project");
      await s.vfs.writeFile("/project/x", "hello");
      const result = await s.bash(
        'set -eu; test "$PWD" = "$BEST_SANDBOX_WORKSPACE"; cat x ../workspace/input > "$TMPDIR/part"; cat "$TMPDIR/part" > "$BEST_SANDBOX_WORKSPACE/out"',
        { cwd: "/project" },
      );
      assert.equal(result.exitCode, 0, result.stderr);
      assert.equal(await s.vfs.readFile("/project/out"), "hellodata");
      const check = await s.ts(
        'import {tmpdir} from "node:os"; import {existsSync,readFileSync} from "node:fs";' +
          'const p:string=tmpdir(); if (!p.endsWith("/scratch") || existsSync(p+"/part")) throw Error(p);' +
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
      await s.vfs.writeFile("/project/x", "edited");
      await history.restore(s, version, { replace: true });
      assert.equal(await s.vfs.readFile("/project/x"), "hello");
      const other = await box.spawn();
      await other.restore(data);
      assert.equal(await other.vfs.readFile("/project/out"), "hellodata");
      assert.equal(await other.vfs.readFile("/workspace/input"), "data");
    },
  );
