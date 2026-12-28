import { workMounts } from "./mounts.mjs";
import assert from "node:assert/strict";
import { test } from "node:test";
import { mkdtemp, writeFile, rm } from "node:fs/promises";
import { existsSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { setTimeout as sleep } from "node:timers/promises";
import { Sandbox, SandboxConfig, SandboxBackend } from "best-sandbox";
import { MemoryVolume } from "best-vfs";

async function until(predicate) {
  const deadline = performance.now() + 5000;
  while (!predicate()) {
    assert.ok(performance.now() < deadline, "expiry not observed");
    await sleep(30);
  }
}

test("configure lifecycle in trusted TOML, reject unknown fields and overrides", async (t) => {
  for (const lifecycle of [
    null,
    [],
    { extra: 1 },
    { session_idle_seconds: true },
    { session_max_seconds: 86401 },
    { session_idle_seconds: -1 },
    { cleanup_interval_seconds: 0 },
    { cleanup_interval_seconds: 3601 },
    { session_max_seconds: 0.5 },
    { sessionMaxSeconds: 2 },
  ]) {
    assert.throws(() => new SandboxConfig({ lifecycle }));
  }
  assert.throws(() =>
    Sandbox.create({ lifecycle: { session_max_seconds: 1 } }),
  );
  const dir = await mkdtemp(join(tmpdir(), "lifecycle-"));
  t.after(() => rm(dir, { recursive: true, force: true }));
  const path = join(dir, "sandbox.toml");
  await writeFile(
    path,
    "[sandbox.lifecycle]\nsession_idle_seconds = 0\nsession_max_seconds = 0\n",
  );
  await SandboxConfig.fromFiles([path, path]);
  const config = await SandboxConfig.fromFile(path);
  await assert.rejects(config.create({ lifecycle: {} }), /already configured/);
  const box = await config.create();
  await box.spawn();
  assert.equal(box.timer, undefined);
  await box.close();
});

test("idle expiry skips scripts, services and file operations until completion", async (t) => {
  let resume;
  const gate = new Promise((resolve) => {
    resume = resolve;
  });
  class SlowVolume extends MemoryVolume {
    async read(...args) {
      await gate;
      return super.read(...args);
    }
  }
  const box = Sandbox.create({
    lifecycle: {
      sessionIdleSeconds: 1,
      sessionMaxSeconds: 0,
      cleanupIntervalSeconds: 1,
    },
    mounts: { "/data": new SlowVolume({ n: "42" }) },
    services: { wait: () => gate },
    backend: SandboxBackend.create({
      name: "custom",
      open: async () => ({
        async run() {
          await gate;
          return { exitCode: 0 };
        },
        async close() {},
      }),
    }),
  });
  t.after(() => {
    resume();
    return box.close();
  });
  const [idle, service, reader, script] = await Promise.all(
    Array.from({ length: 4 }, () => box.spawn()),
  );
  const work = Promise.all([
    service.call("wait"),
    reader.vfs.readFile("/data/n"),
    script.bash("wait"),
  ]);
  await until(() => !box.get(idle.sandboxId));
  assert.equal(box.list().length, 3);
  resume();
  assert.equal((await work)[1], "42");
  assert.equal((await reader.vfs.listDir("/")).length, 1);
  await assert.rejects(idle.vfs.listDir("/"), /Session closed/);
  await until(() => !box.list().length);
  assert.equal(box.timer, undefined);
});

test("max age cancels running and queued scripts", async () => {
  let releases = 0;
  const box = Sandbox.create({
    backend: SandboxBackend.create({
      name: "custom",
      open: async () => ({
        async run(_frame, _dispatch, signal) {
          await sleep(5000, null, { signal });
          return { exitCode: 0 };
        },
        async close() {
          releases++;
        },
      }),
    }),
    lifecycle: {
      sessionIdleSeconds: 0,
      sessionMaxSeconds: 1,
      cleanupIntervalSeconds: 60,
    },
  });
  const s = await box.spawn();
  const results = await Promise.allSettled([s.bash("sleep"), s.bash("queued")]);
  assert.ok(
    results.every(
      (r) => r.status === "rejected" && r.reason.name === "AbortError",
    ),
  );
  await s.close();
  assert.equal(releases, 1);
  await box.close();
});

test("cascade detaches private views without clearing host volumes", async () => {
  const trace = [];
  const backend = SandboxBackend.create({
    name: "custom",
    open: async (scope) => ({
      instanceId: "vm-" + scope.sandboxId,
      async close() {
        trace.push(scope.sandboxId);
      },
    }),
  });
  backend.close = async () => trace.push("backend");
  const box = Sandbox.create({ backend });
  const vol = new MemoryVolume({ n: "saved" });
  const a = await box.spawn({ mounts: workMounts(), deferCompute: false });
  const b = await box.spawn({
    deferCompute: false,
    mounts: { "/workspace": vol },
  });
  await a.vfs.writeFile("/workspace/n", "discard");
  await Promise.all([box.close(), a.close(), box.close()]);
  assert.deepEqual(box.list(), []);
  assert.equal(a.instanceId, "vm-" + a.sandboxId);
  assert.deepEqual(a.inspect().mounts, []);
  assert.deepEqual(b.inspect().mounts, []);
  assert.equal(trace.pop(), "backend");
  assert.deepEqual(trace.sort(), [a.sandboxId, b.sandboxId].sort());
  assert.equal(
    new TextDecoder().decode(await vol.read("n", { maxBytes: 64 })),
    "saved",
  );
  await assert.rejects(box.spawn({ mounts: workMounts() }), /Sandbox closed/);
});

test("a late backend handle is released during shutdown", async () => {
  let resolve,
    releases = 0;
  const box = Sandbox.create({
    backend: SandboxBackend.create({
      name: "custom",
      open: () =>
        new Promise((r) => {
          resolve = r;
        }),
    }),
  });
  const opening = box.spawn({ deferCompute: false });
  const closing = box.close();
  resolve({
    async close() {
      releases++;
    },
  });
  await assert.rejects(opening, /Session closed/);
  await closing;
  assert.equal(releases, 1);
  assert.deepEqual(box.list(), []);
});

test(
  "automatic close purges a real incremental cache",
  { skip: process.platform === "win32" },
  async () => {
    const box = await new SandboxConfig({
      lifecycle: { session_idle_seconds: 1, cleanup_interval_seconds: 1 },
      workspace_mode: "incremental",
    }).create();
    const s = await box.spawn({ mounts: workMounts() });
    await s.vfs.writeFile("/workspace/n", "1");
    assert.equal((await s.bash("cat workspace/n")).stdout, "1");
    const path = join(
      tmpdir(),
      "best-sandbox-" + process.geteuid(),
      "best-work-" + s.token,
    );
    assert.ok(existsSync(path));
    await until(() => !box.list().length);
    assert.ok(!existsSync(path));
    await box.close();
  },
);

test("cleanup failure does not skip siblings or backend", async () => {
  const events = [];
  const backend = SandboxBackend.create({
    name: "custom",
    open: async ({ sessionId }) => ({
      async close() {
        events.push(sessionId);
        if (sessionId === "broken") throw Error("release failure");
      },
    }),
  });
  backend.close = async () => events.push("backend");
  const box = Sandbox.create({ backend });
  await box.spawn({ sessionId: "broken", deferCompute: false });
  await box.spawn({ sessionId: "ok", deferCompute: false });
  await assert.rejects(box.close(), /release failure/);
  assert.equal(events.pop(), "backend");
  assert.deepEqual(events.sort(), ["broken", "ok"]);
  assert.deepEqual(box.list(), []);
});

test(
  "closing during a blocked host callback releases the worker before forced termination",
  { skip: process.platform === "win32", timeout: 10000 },
  async (t) => {
    const { Transfer } = await import("../dist/workspace.mjs");
    const ready = Promise.withResolvers();
    const late = Promise.withResolvers();
    t.mock.method(Transfer.prototype, "dispatch", async () => {
      ready.resolve();
      return late.promise;
    });
    const box = Sandbox.create({ workspaceMode: "incremental" });
    const s = await box.spawn({ mounts: workMounts() });
    try {
      await s.vfs.writeFile("/workspace/input", "example");
      const job = assert.rejects(s.bash("true"), { name: "AbortError" });
      await ready.promise;
      const start = performance.now();
      await box.close();
      await job;
      assert.ok(performance.now() - start < 3000);
      assert.deepEqual(box.list(), []);
    } finally {
      late.resolve();
      await box.close();
    }
  },
);
