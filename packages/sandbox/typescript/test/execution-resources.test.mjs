import { workMounts } from "./mounts.mjs";
import test from "node:test";
import assert from "node:assert/strict";
import { mkdtemp, rm } from "node:fs/promises";
import { join } from "node:path";
import { tmpdir } from "node:os";
import { z } from "zod";
import * as b from "best-sandbox";
import * as vfs from "best-vfs";
import { Budget } from "../dist/budget.mjs";
import { DirectoryCache } from "../dist/metadata.mjs";

test("per-execution inputs, commands and revocation", async (t) => {
  const events = [];
  const command = new b.Command("probe", {
    input: z.object({}),
    output: z.object({}),
    handler: () => ({}),
  });
  const box = b.Sandbox.create({
    plugins: [
      {
        onSessionInvalidated: (e) => events.push(e.reason),
        async onBeforeExecute({ env }) {
          if (env.CASE === "fail") throw Error("revoked");
          if (env.CASE === "grant")
            return {
              mounts: {
                "/input": new vfs.MemoryVolume({
                  "run.sh": 'printf "$TAG"; probe',
                }),
              },
              env: { TAG: "ready" },
              commands: [command],
            };
          if (env.CASE === "bad")
            return {
              mounts: {
                "/input": new vfs.MemoryVolume(
                  {},
                  { capabilities: vfs.VolumeCapabilities.readWrite() },
                ),
              },
            };
          return {};
        },
      },
    ],
  });
  t.after(() => box.close());
  const s = await box.spawn();
  await assert.rejects(s.bash("false", { env: { CASE: "fail" } }), /revoked/);
  assert.equal(s.instanceId, undefined);
  await assert.rejects(s.bash("false", { env: { CASE: "bad" } }), /read-only/);
  const r = await s.runFile("/input/run.sh", { env: { CASE: "grant" } });
  assert.equal(r.exitCode, 0, r.stderr);
  assert.match(r.stdout, /^ready\{/);
  assert.ok(!s.inspect().mounts.includes("/input"));
  assert.equal(
    (await s.bash('test -z "$TAG" && test ! -e input && ! command -v probe'))
      .exitCode,
    0,
  );
  await Promise.all([
    s.invalidate("permission_revoked"),
    s.invalidate("identity_changed"),
  ]);
  assert.deepEqual(events, ["permission_revoked"]);
  await assert.rejects(s.bash("false"), /closed/);
});
test("manual sync conflicts and partial reports", async (t) => {
  const box = b.Sandbox.create({ workspaceCommit: "manual" });
  t.after(() => box.close());
  const s = await box.spawn({ mounts: workMounts() });
  await s.bash("echo a >workspace/a; echo b >workspace/b");
  assert.equal(s.lastSync.status, "pending");
  assert.equal(s.lastSync.pending.length, 2);
  await s.commit();
  assert.ok(s.lastSync.complete);
  assert.equal(s.lastSync.written.length, 2);
  await s.bash("rm workspace/b; echo z >workspace/a");
  await s.vfs.upload("/workspace/a", Buffer.from("external"));
  await assert.rejects(s.commit(), /conflict/);
  assert.deepEqual(s.lastSync.conflicts, ["/workspace/a"]);
  assert.equal(s.lastSync.pending.length, 2);
  await s.discard();
  assert.equal(s.lastSync.status, "discarded");
  await s.bash("rm workspace/b");
  await s.commit();
  assert.deepEqual(s.lastSync.deleted, ["/workspace/b"]);
});
test("two-level listing reuses metadata and honors restricted descendants", async (t) => {
  const dir = await mkdtemp(join(tmpdir(), "bs-tree-"));
  t.after(() => rm(dir, { recursive: true, force: true }));
  const path = join(dir, "db");
  const writer = new vfs.DatabaseVolume(path, "n", {
    capabilities: vfs.VolumeCapabilities.readWrite(),
  });
  await writer.mkdir("a");
  await writer.commit("a/ok", Buffer.from("x"), { version: null });
  const db = new vfs.DatabaseVolume(path, "n");
  assert.equal(await db.listTree("", 1, 65536), undefined);
  assert.equal(await db.listTree("", 100, 32), undefined);
  let calls = 0;
  const original = db.listTree.bind(db);
  db.listTree = (...args) => {
    calls++;
    return original(...args);
  };
  for (const denied of [false, true]) {
    const budget = new Budget({});
    try {
      const view = new b.VirtualFileSystem(
        { "/data": db },
        { denyRead: denied ? ["/data/a/ok"] : [] },
      );
      const cache = new DirectoryCache(view, budget);
      await cache.get("/data");
      const { entries } = await cache.get("/data/a");
      assert.deepEqual(
        entries.map((e) => e.name),
        denied ? [] : ["ok"],
      );
      assert.equal(calls, 1);
    } finally {
      budget.close();
    }
  }
});
test("only claim known idle leases, quarantine failures and retry delete", async () => {
  const vms = [];
  const backend = new b.E2BSandboxBackend({
    template: "t",
    apiKey: "fixture",
    idleSeconds: 10,
    failureRetentionSeconds: 20,
    maxInstances: 2,
    provider: async () => {
      const vm = {
        sandboxId: String(vms.length),
        kills: 0,
        async setTimeout(ms) {
          this.ms = ms;
        },
        async kill() {
          this.kills++;
          if (this.sandboxId === "1")
            throw Object.assign(Error("delete"), {
              status: this.kills === 1 ? 503 : 404,
            });
        },
        commands: {
          async run(cmd, opts) {
            if (cmd.includes("prepare probe ")) {
              await opts.onStdout("cached");
              return { async wait() {} };
            }
            return {
              async sendStdin() {},
              async wait() {
                await opts.onStdout('{"result":{"exitCode":1}}\n');
              },
            };
          },
        },
      };
      vms.push(vm);
      return vm;
    },
  });
  const box = b.Sandbox.create({ backend });
  const s = await box.spawn({ deferCompute: false });
  await s.close();
  await assert.rejects(backend.openExisting(s.scope, "wrong"), /unavailable/);
  await assert.rejects(
    backend.openExisting(
      { ...s.scope, identity: { key: "other", version: 1 } },
      "0",
    ),
    /unavailable/,
  );
  const handle = await backend.openExisting(s.scope, "0");
  await handle.close();
  assert.equal(vms.length, 1);
  const f = await box.spawn();
  assert.equal((await f.bash("false")).exitCode, 1);
  await f.close();
  assert.equal(vms[0].ms, 20000);
  await assert.rejects(backend.openExisting(f.scope, "0"), /unavailable/);
  const next = await box.spawn({ deferCompute: false });
  assert.equal(next.instanceId, "1");
  await next.invalidate("permission_revoked");
  assert.equal(vms[1].kills, 2);
  const denied = await box.spawn({ deferCompute: false });
  vms[2].kill = async function () {
    if (++this.kills === 1)
      throw Object.assign(Error("denied"), { status: 403 });
  };
  await assert.rejects(denied.invalidate("permission_revoked"), /denied/);
  assert.equal(vms[2].kills, 1);
  await assert.rejects(box.spawn({ deferCompute: false }), /cleanup pending/);
  await box.close();
  assert.equal(vms[2].kills, 2);
  assert.equal(vms[0].kills, 1);
});

test("partial write and automatic skip are observable", async (t) => {
  class Partial extends vfs.MemoryVolume {
    async commit(path, data, options) {
      if (path === "b") throw Error("quota");
      return super.commit(path, data, options);
    }
  }
  const volume = new Partial(
    {},
    { capabilities: vfs.VolumeCapabilities.readWrite() },
  );
  const box = b.Sandbox.create();
  t.after(() => box.close());
  const s = await box.spawn({ mounts: { "/workspace": volume } });
  await assert.rejects(
    s.bash("echo a >workspace/a; echo b >workspace/b"),
    /quota/,
  );
  assert.equal(s.lastSync.status, "failed");
  assert.deepEqual(s.lastSync.written, ["/workspace/a"]);
  assert.deepEqual(s.lastSync.pending, ["/workspace/b"]);
  assert.equal(await s.vfs.readFile("/workspace/a"), "a\n");
  await s.bash("false");
  assert.equal(s.lastSync.status, "skipped");
  assert.equal(s.lastSync.complete, false);
});
test(
  "cancellation during preparation unblocks the queue without allocation",
  { timeout: 3000 },
  async (t) => {
    const entered = Promise.withResolvers();
    let opened = false;
    const box = b.Sandbox.create({
      backend: b.SandboxBackend.create({
        name: "check",
        open: async () => {
          opened = true;
          throw Error("unexpected allocation");
        },
      }),
      plugins: [
        {
          onBeforeExecute() {
            entered.resolve();
            return new Promise(() => {});
          },
        },
      ],
    });
    t.after(() => box.close());
    const s = await box.spawn();
    const result = assert.rejects(s.bash("false"));
    await entered.promise;
    await s.invalidate("permission_revoked");
    await result;
    assert.equal(opened, false);
  },
);
