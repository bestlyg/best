import { workMounts } from "./mounts.mjs";
import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import * as b from "../dist/index.mjs";
import * as vfs from "best-vfs";

test("scratch and system roots are reserved", async (t) => {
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
  const volume = new vfs.MemoryVolume();
  for (const path of ["/tmp", "/usr", "/com1", "/dir/sub"])
    assert.throws(() => b.Sandbox.create({ mounts: { [path]: volume } }));
  const box = b.Sandbox.create();
  t.after(() => box.close());
  await assert.rejects(box.spawn({ mounts: { "/tmp": volume } }));
  const s = await box.spawn({ mounts: workMounts() });
  for (const path of ["/tmp", "/workspace"])
    await assert.rejects(s.setResource(path, volume));
  assert.deepEqual(Object.keys(s.vfs.bindings()), ["/workspace"]);
  await s.vfs.writeFile("/workspace/x", "ok");
  const data = await s.snapshot("/workspace");
  const locked = await box.spawn({
    mounts: workMounts(),
    permissions: { denyWrite: ["/workspace"] },
  });
  await assert.rejects(locked.restore(data, { mount: "/workspace" }), /denied/);
});

for (const workspaceMode of ["sync", "incremental"])
  test(
    "explicit volume, history, scratch and Node environment " + workspaceMode,
    async (t) => {
      const box = b.Sandbox.create({
        workspaceMode,
        mounts: { "/project": new vfs.MemoryVolume({ input: "data" }) },
        backend: b.localBackend({ volumeMode: "sync" }),
      });
      t.after(() => box.close());
      const s = await box.spawn({ mounts: workMounts() });
      await s.vfs.writeFile("/workspace/x", "hello");
      const result = await s.bash(
        'set -eu; test "$PWD" = "${BEST_SANDBOX_ROOT%/}/workspace"; cat x ../project/input > "$TMPDIR/part"; cat "$TMPDIR/part" > "$BEST_SANDBOX_ROOT/workspace/out"',
        { cwd: "/workspace" },
      );
      assert.equal(result.exitCode, 0, result.stderr);
      assert.equal(await s.vfs.readFile("/workspace/out"), "hellodata");
      const check = await s.ts(
        'import {tmpdir} from "node:os"; import {existsSync,readFileSync} from "node:fs";' +
          'const p:string=tmpdir(); if (p!==process.env.TMPDIR || p===process.env.BEST_SANDBOX_ROOT || existsSync(p+"/part")) throw Error(p);' +
          'console.log(readFileSync(process.env.BEST_SANDBOX_ROOT+"/workspace/out","utf8"))',
      );
      assert.equal(check.stdout, "hellodata\n", check.stderr);
      const data = await s.snapshot("/workspace");
      const history = new b.WorkspaceHistory(
        new vfs.MemoryVolume(
          {},
          { capabilities: vfs.VolumeCapabilities.readWrite() },
        ),
      );
      const version = await history.capture(s, "/workspace");
      await s.vfs.writeFile("/workspace/x", "edited");
      await history.restore(s, version, { mount: "/workspace", replace: true });
      assert.equal(await s.vfs.readFile("/workspace/x"), "hello");
      const other = await box.spawn({ mounts: workMounts() });
      await other.restore(data, { mount: "/workspace" });
      assert.equal(await other.vfs.readFile("/workspace/out"), "hellodata");
      assert.equal(await other.vfs.readFile("/project/input"), "data");
      assert.deepEqual(
        (await other.vfs.listDir("/workspace")).map((x) => x.name).sort(),
        ["out", "x"],
      );
    },
  );

test("empty view and explicit workspace", async (t) => {
  const box = b.Sandbox.create();
  t.after(() => box.close());
  const s = await box.spawn();
  assert.deepEqual(s.inspect().mounts, []);
  assert.equal((await s.bash("printf root", { cwd: "/" })).stdout, "root");
  assert.deepEqual(await s.vfs.listDir("/"), []);
  await assert.rejects(s.snapshot("/workspace"), /Unknown mount/);
  await s.setResource("/workspace", new vfs.MemoryVolume({ x: "readonly" }));
  assert.equal(await s.vfs.readFile("/workspace/x"), "readonly");
  await assert.rejects(s.vfs.writeFile("/workspace/x", "no"));
  await s.setResource("/workspace", null);
  assert.deepEqual(await s.vfs.listDir("/"), []);
  const dir = await mkdtemp(join(tmpdir(), "bs-bind-"));
  t.after(() => rm(dir, { recursive: true, force: true }));
  const file = join(dir, "sandbox.toml");
  await writeFile(
    file,
    '[sandbox.backend]\ntype="docker"\n[sandbox.backend.docker]\nimage="test"\n[sandbox.mounts.workspace]\ntype="directory"\npath=' +
      JSON.stringify(dir) +
      '\nmode="bind"',
  );
  const config = await b.SandboxConfig.fromFile(file);
  const shared = await config.create();
  t.after(() => shared.close());
  const bound = await shared.spawn();
  assert.deepEqual(bound.inspect().mounts, ["/workspace"]);
  assert.equal(bound.instanceId, undefined);
});

test("incremental mounts share a budget and keep same-name files separate", async (t) => {
  const options = { capabilities: vfs.VolumeCapabilities.readWrite() };
  const box = b.Sandbox.create({
    backend: b.localBackend({ volumeMode: "sync" }),
    workspaceMode: "incremental",
    mounts: {
      "/workspace": new vfs.MemoryVolume({ n: "A" }, options),
      "/project": new vfs.MemoryVolume({ n: "B" }, options),
      "/input": new vfs.MemoryVolume({ n: "C" }),
    },
  });
  t.after(() => box.close());
  const s = await box.spawn();
  const result = await s.bash(
    "cat workspace/n project/n input/n; printf left > workspace/n; printf right > project/n",
  );
  assert.equal(result.stdout, "ABC");
  assert.equal(result.exitCode, 0);
  assert.equal(s.lastSync.sentBytes, 3);
  assert.equal(s.lastSync.receivedBytes, 9);
  assert.equal(
    (await s.bash("cat workspace/n project/n input/n")).stdout,
    "leftrightC",
  );
  assert.equal(s.lastSync.sentBytes, 0);
  assert.equal(s.lastSync.receivedBytes, 0);
  const data = await s.snapshot("/project");
  const history = new b.WorkspaceHistory(new vfs.MemoryVolume({}, options));
  const version = await history.capture(s, "/project");
  await s.close();
  const other = await box.spawn({
    mounts: { "/copy": new vfs.MemoryVolume({}, options) },
  });
  assert.equal(await other.vfs.readFile("/workspace/n"), "left");
  await other.restore(data, { mount: "/copy" });
  assert.equal(await other.vfs.readFile("/copy/n"), "right");
  await history.restore(other, version, { mount: "/workspace", replace: true });
  assert.equal(await other.vfs.readFile("/workspace/n"), "right");
  const limited = b.Sandbox.create({
    backend: b.localBackend({ volumeMode: "sync" }),
    workspaceMode: "incremental",
    limits: { workspaceBytes: 3 },
    mounts: {
      "/a": new vfs.MemoryVolume({ n: "12" }),
      "/b": new vfs.MemoryVolume({ n: "34" }),
    },
  });
  t.after(() => limited.close());
  await assert.rejects((await limited.spawn()).bash("true"), /limit/);
});

test("incremental output limits apply before writing any volume", async (t) => {
  const options = { capabilities: vfs.VolumeCapabilities.readWrite() };
  const box = b.Sandbox.create({
    backend: b.localBackend({ volumeMode: "sync" }),
    workspaceMode: "incremental",
    limits: { files: 1 },
    mounts: {
      "/first": new vfs.MemoryVolume({}, options),
      "/second": new vfs.MemoryVolume({}, options),
    },
  });
  t.after(() => box.close());
  const s = await box.spawn();
  await assert.rejects(s.bash("touch first/file second/file"), /limit/);
  assert.deepEqual(await s.vfs.listDir("/first"), []);
  assert.deepEqual(await s.vfs.listDir("/second"), []);
});
