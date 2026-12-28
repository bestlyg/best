import { workMounts } from "./mounts.mjs";
import { z } from "zod";
import { test } from "node:test";
import assert from "node:assert/strict";
import * as b from "../dist/index.mjs";
import * as vfs from "best-vfs";
import {
  readFile,
  mkdtemp,
  copyFile,
  chmod,
  stat,
  rm,
  writeFile,
} from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { unzipSync } from "fflate";
const fixtures = new URL("../../contracts/", import.meta.url).pathname;
async function temp(t) {
  const dir = await mkdtemp(join(tmpdir(), "best-"));
  t.after(() => rm(dir, { recursive: true, force: true }));
  return dir;
}
test("isolation keys and session scope are stable across fresh handles", async () => {
  assert.notEqual(
    b.Sandbox.create().identity.key,
    b.Sandbox.create().identity.key,
  );
  const identity = { key: "build" };
  const box = b.Sandbox.create({
    identity,
    services: { info: (scope) => scope },
  });
  identity.key = "changed";
  const a = await box.spawn({ mounts: workMounts(), sessionId: "job" });
  const other = await box.spawn({ mounts: workMounts(), sessionId: "job" });
  const fresh = await box.spawn({ mounts: workMounts() });
  try {
    const scope = await a.call("info", null);
    assert.deepEqual(scope.identity, { key: "build", version: 1 });
    assert.ok(Object.isFrozen(scope.identity));
    assert.equal(scope.sessionId, "job");
    assert.notEqual(scope.executionId, other.scope.executionId);
    assert.notEqual(scope.sandboxId, other.sandboxId);
    assert.deepEqual(scope.identity, other.scope.identity);
    assert.notEqual(fresh.scope.sessionId, "job");
    assert.deepEqual(fresh.scope.identity, scope.identity);
    await a.vfs.writeFile("/workspace/n", "42");
    assert.deepEqual(await other.vfs.listDir("/workspace"), []);
  } finally {
    await Promise.all([a.close(), other.close(), fresh.close()]);
    await box.close();
  }
});

test("validate all backend option names but resolve only the selected backend", async () => {
  assert.throws(
    () => new b.DockerSandboxBackend("local", { python: "unused" }),
    TypeError,
  );
  assert.throws(
    () => new b.MicroVMBackend("vm", { python: "unused" }),
    TypeError,
  );
  const backend = { type: "macos", e2b: { api_key_file: "/not/read" } };
  assert.equal(
    (await new b.SandboxConfig({ backend }).backend()).name,
    "macos",
  );
  for (const name of ["linux", "docker", "e2b"]) {
    await assert.rejects(
      new b.SandboxConfig({
        backend: { ...backend, [name]: { python: "unused" } },
      }).backend(),
      /configuration keys/,
    );
  }
});

test("reject invalid identifiers and unknown options before starting a session", async () => {
  const box = b.Sandbox.create();
  for (const invalid of [
    "",
    "  ",
    "\ud800",
    null,
    false,
    0,
    { key: 42 },
    { key: "build", unexpected: true },
  ]) {
    assert.throws(() => b.Sandbox.create({ identity: invalid }));
    await assert.rejects(box.spawn({ sessionId: invalid }), /identifier/);
    await assert.rejects(box.spawn({ executionId: invalid }), /identifier/);
  }
  for (const version of [0, -1, true, 1.2, "2", 2 ** 53, null]) {
    assert.throws(() =>
      b.Sandbox.create({ identity: { key: "build", version } }),
    );
  }
  await assert.rejects(box.spawn({ unexpected: "bad" }), /Unknown option/);
  assert.deepEqual(box.list(), []);
  const session = await box.spawn();
  await assert.rejects(session.bash("true", { callId: " " }));
  assert.deepEqual(session.inspect().executions, {});
  await session.close();
});

test("TOML inheritance and administrator caps", async () => {
  const base = join(fixtures, "base.toml");
  const cfg = await b.SandboxConfig.fromFile(base, {
    requirements: join(fixtures, "requirements.toml"),
  });
  const p = cfg.permissions("reports");
  assert.ok(
    p.denies("/workspace/private") &&
      p.denies("/workspace/managed", true) &&
      p.denies("/workspace/locked", true),
  );
  await b.SandboxConfig.fromFiles([base, base]);
  await assert.rejects(
    new b.SandboxConfig({
      backend: { local: { volume_mode: "sync" } },
    }).backend(),
    /configuration keys/,
  );
  assert.throws(
    () => new b.LinuxSandboxBackend({ python: "unused" }),
    /Unknown option/,
  );
  assert.throws(
    () => new b.SandboxConfig({ permissions: { a: { extends: "a" } } }),
  );
  const s = await (
    await cfg.create({ profile: "reports", identity: "reports" })
  ).spawn({ mounts: workMounts() });
  assert.equal(s.scope.identity.key, "reports");
  await assert.rejects(s.vfs.writeFile("/workspace/locked", "x"));
  await s.close();
});
test("directory ownership, version conflicts and snapshots", async (t) => {
  const dir = await temp(t);
  const vol = new b.DirectoryVolume(dir, {
    capabilities: vfs.VolumeCapabilities.readWrite(),
  });
  const box = b.Sandbox.create({ services: { add: (_, n) => n + 1 } });
  const opts = { mounts: { "/workspace": vol } };
  const a = await box.spawn(opts),
    other = await box.spawn({ mounts: workMounts() });
  await a.vfs.mkdir("/workspace/out");
  await a.vfs.writeFile("/workspace/out/试", "hello");
  assert.equal(await a.call("add", 2), 3);
  assert.deepEqual(await other.vfs.listDir("/workspace"), []);
  assert.equal(
    Buffer.from(
      unzipSync(await a.vfs.snapshot("/workspace"))["out/试"],
    ).toString(),
    "hello",
  );
  await assert.rejects(
    a.vfs.writeFile("/workspace/out/试", "changed", { exclusive: true }),
  );
  await assert.rejects(other.vfs.readFile("/workspace/../test"));
  await Promise.all([a.close(), other.close()]);
  assert.equal(box.list().length, 0);
  const s = await box.spawn(opts);
  assert.equal(await s.vfs.readFile("/workspace/out/试"), "hello");
  await s.close();
});
test("custom backend, instrumentation and cancellation", async () => {
  const events = [];
  const backend = b.SandboxBackend.create({
    name: "custom",
    open: async () => ({
      async run(frame, dispatch, signal) {
        if (frame.code === "slow")
          await new Promise((resolve, reject) =>
            signal.addEventListener("abort", () => reject(signal.reason)),
          );
        return { exitCode: 0, stdout: "ok", stderr: "" };
      },
      async close() {
        events.push("release");
      },
    }),
  });
  const s = await b.Sandbox.create({
    backend,
    plugins: [
      {
        onEvent() {
          throw Error();
        },
      },
      b.loggerPlugin({ info: (m) => events.push(JSON.parse(m).op) }),
    ],
  }).spawn();
  const slow = s.bash("slow", { callId: "abc" });
  await new Promise((r) => setTimeout(r, 10));
  assert.equal(s.cancel("abc"), true);
  await assert.rejects(slow);
  assert.equal((await s.ts("secret input")).stdout, "ok");
  await s.close();
  assert.deepEqual(events.slice(-2), ["release", "session.close"]);
});
test("native workspace, commands, cancellation and denied host files", async (t) => {
  const dir = await temp(t);
  await writeFile(join(dir, "private"), "private");
  const box = b.Sandbox.create({
    backend: b.localBackend({ volumeMode: "sync" }),
    commands: [
      new b.Command("say_hi", {
        input: z.strictObject({ name: z.string() }),
        output: z.string(),
        handler: (scope, request) => scope.executionId + " " + request.name,
      }),
    ],
  });
  const s = await box.spawn({
    mounts: workMounts(),
    executionId: "turn",
    commands: [
      new b.Command("day_name", {
        input: z.strictObject({}),
        output: z.string(),
        handler: () => "Monday",
      }),
    ],
  });
  t.after(() => s.close());
  assert.equal(
    (await s.bash("say_hi --name Ada > workspace/msg && day_name")).stdout,
    "Monday",
  );
  assert.equal(
    (
      await s.ts(
        "import { readFileSync } from 'node:fs'; const msg: string = readFileSync('workspace/msg','utf8'); console.log(msg)",
      )
    ).stdout.trim(),
    "turn Ada",
  );
  assert.ok((await s.bash("cat " + join(dir, "private"))).exitCode);
  assert.equal((await s.bash("echo lost > workspace/msg; exit 9")).exitCode, 9);
  assert.equal(await s.vfs.readFile("/workspace/msg"), "turn Ada");
  assert.equal((await s.bash("sleep 3", { timeout: 0.4 })).timedOut, true);
  assert.equal((await s.bash("echo after")).stdout, "after\n");
});
test("conditional write conflict and unsupported operations", async (t) => {
  const mem = new vfs.MemoryVolume(
    { test: "v1" },
    { capabilities: new vfs.VolumeCapabilities({ write: true }) },
  );
  const cmd = new b.Command("change_version", {
    input: z.strictObject({}),
    output: z.string(),
    async handler() {
      await mem.commit("test", Buffer.from("v2"), {
        version: (await mem.stat("test")).version,
      });
      return "";
    },
  });
  const s = await b.Sandbox.create({
    backend: b.localBackend({ volumeMode: "sync" }),
    mounts: { "/source": mem },
    commands: [cmd],
  }).spawn();
  t.after(() => s.close());
  await assert.rejects(
    s.bash("change_version && echo fail > source/test"),
    /Version conflict/,
  );
  assert.equal(await s.vfs.readFile("/source/test"), "v2");
  await assert.rejects(s.vfs.writeFile("/source/new", "x"));
  await assert.rejects(s.bash("echo fail > source/new"));
});
for (const mode of ["docker", "fuse"])
  test(
    "optional " + mode,
    { skip: !process.env["BEST_TEST_" + mode.toUpperCase()] },
    async (t) => {
      const backend =
        mode === "docker"
          ? new b.DockerSandboxBackend("python:3.12-slim")
          : b.localBackend({
              volumeMode: "fuse",
              ...(process.platform === "darwin"
                ? { python: process.env.BEST_TEST_PYTHON }
                : {}),
            });
      const s = await b.Sandbox.create({
        backend,
        mounts: {
          "/source": new vfs.MemoryVolume({
            file: "123",
            "read.sh": 'cat "$SOURCE" > workspace/x',
          }),
        },
      }).spawn({ mounts: workMounts() });
      t.after(() => s.close());
      const r = await s.runFile("/source/read.sh", {
        env: { SOURCE: "source/file" },
      });
      assert.equal(r.exitCode, 0, r.stderr);
      assert.equal(await s.vfs.readFile("/workspace/x"), "123");
    },
  );
for (const cube of [true, false])
  test(
    "cloud protocol and identity pooling " + (cube ? "cube" : "e2b"),
    async () => {
      const cases = JSON.parse(
        await readFile(join(fixtures, "identity.json"), "utf8"),
      );
      const actions = [],
        received = [];
      const config = {
        apiKey: "fixture",
        template: "guest",
        idleSeconds: 30,
        maxInstances: cases.length,
        provider: async (opts) => {
          actions.push("allocate");
          assert.equal(opts.secure, true);
          assert.equal(opts.allowInternetAccess, false);
          return {
            sandboxId: String(actions.length),
            async setTimeout() {},
            async kill() {
              actions.push("kill");
            },
            commands: {
              async run(program, opts) {
                if (program.includes("best-sandbox-prepare probe ")) {
                  await opts.onStdout("cached");
                  return { async wait() {} };
                }
                assert.ok(
                  program.startsWith(`node "$HOME/.best-sandbox-exec/`) &&
                    program.endsWith(`.mjs"`) &&
                    opts.stdin,
                );
                return {
                  async sendStdin(line) {
                    const frame = JSON.parse(line);
                    assert.equal(frame.backend, "linux");
                    assert.deepEqual(
                      [frame.protocol, frame.kind],
                      [10, received.length ? "js" : "bash"],
                    );
                    received.push(frame.env);
                  },
                  async wait() {
                    await opts.onStdout('{"result":{"exitCode":0,"stdout":"o');
                    await opts.onStdout('k","stderr":""}}\n');
                  },
                  async kill() {},
                };
              },
            },
          };
        },
      };
      const backend = cube
        ? new b.CubeSandboxBackend({
            ...config,
            endpoint: "https://cube.example",
            sandboxUrl: "https://guest.example",
          })
        : new b.E2BSandboxBackend(config);
      for (const { identity, sessionId, vm } of cases) {
        const box = b.Sandbox.create({
          backend,
          identity,
          runtimes: ["bash", "js"],
        });
        const s = await box.spawn({ sessionId });
        assert.equal(s.instanceId, undefined);
        const result = received.length
          ? await s.js("console.log(1)")
          : await s.bash("echo ok", { env: { FIRST: "yes" } });
        assert.equal(result.stdout, "ok");
        assert.equal(s.instanceId, String(vm));
        await s.close();
      }
      await backend.close();
      assert.deepEqual(received, [
        { FIRST: "yes" },
        ...Array(cases.length - 1).fill({}),
      ]);
      const count = new Set(cases.map((c) => c.vm)).size;
      assert.deepEqual(actions, [
        ...Array(count).fill("allocate"),
        ...Array(count).fill("kill"),
      ]);
    },
  );
for (const kind of ["agentenv", "microvm"])
  test("remote CLI " + kind, async (t) => {
    const dir = await temp(t),
      cli = join(dir, "guest");
    await copyFile(join(fixtures, "guest.py"), cli);
    await chmod(cli, 0o700);
    const backend =
      kind === "agentenv"
        ? new b.AgentEnvBackend("example", cli)
        : new b.MicroVMBackend("vm.example", { ssh: cli });
    const s = await b.Sandbox.create({ backend, runtimes: ["python"] }).spawn();
    assert.equal(
      (await s.python("print(7)", { env: { MODE: "guest" } })).stdout,
      "7\n",
    );
    await s.close();
    assert.ok(await stat(join(dir, "ok")));
  });
test("cancel AgentENV readiness without uploading or losing the VM", async (t) => {
  const dir = await temp(t);
  const cli = join(dir, "guest");
  await copyFile(join(fixtures, "guest.py"), cli);
  await chmod(cli, 0o700);
  await writeFile(join(dir, "cold"), "");
  const ac = new AbortController();
  const backend = new b.AgentEnvBackend("example", cli);
  const opening = assert.rejects(backend.open({}, ac.signal), {
    name: "AbortError",
  });
  try {
    const deadline = AbortSignal.timeout(5000);
    while (!(await stat(join(dir, "checking")).catch(() => false))) {
      deadline.throwIfAborted();
      await new Promise((resolve) => setTimeout(resolve, 20));
    }
  } finally {
    ac.abort();
    await opening;
  }
  assert.ok(await stat(join(dir, "ok")));
  await assert.rejects(stat(join(dir, "request")), { code: "ENOENT" });
});
test("Linux defaults to FUSE with or without an explicit config", async () => {
  const cfg = new b.SandboxConfig({ backend: { type: "linux" } });
  assert.equal((await cfg.backend()).volumeMode, "fuse");
  assert.equal(new b.LinuxSandboxBackend().volumeMode, "fuse");
  assert.equal(
    new b.LinuxSandboxBackend({ volumeMode: "sync" }).volumeMode,
    "sync",
  );
});
test("concurrent pool release keeps one idle VM and deletes the other", async () => {
  const killed = [];
  let created = 0;
  const opts = {
    apiKey: "fixture",
    template: "guest",
    provider: async () => {
      const sandboxId = String(++created);
      return {
        sandboxId,
        commands: {
          async run(command, opts) {
            assert.match(command, /best-sandbox-prepare probe /);
            await opts.onStdout("cached");
            return { async wait() {} };
          },
        },
        async setTimeout() {
          await Promise.resolve();
        },
        async kill() {
          killed.push(sandboxId);
        },
      };
    },
  };
  const backend = new b.E2BSandboxBackend({
    ...opts,
    idleSeconds: 30,
    maxInstances: 2,
  });
  const box = b.Sandbox.create({ backend });
  try {
    const sessions = await Promise.all([
      box.spawn({ deferCompute: false }),
      box.spawn({ deferCompute: false }),
    ]);
    await Promise.all(sessions.map((s) => s.close()));
    assert.equal(killed.length, 1);
  } finally {
    await box.close();
  }
  assert.deepEqual(killed.sort(), ["1", "2"]);
  assert.throws(() => new b.E2BSandboxBackend({ ...opts, idleSeconds: 0.5 }));
});

test("malformed cloud streams retire the VM without dispatching after the final result", async (t) => {
  const actions = [];
  let chunks;
  const backend = new b.CubeSandboxBackend({
    template: "test",
    apiKey: "fixture",
    endpoint: "https://example.invalid",
    sandboxUrl: "https://guest.invalid",
    idleSeconds: 30,
    provider: async () => ({
      sandboxId: "test-only",
      async setTimeout() {},
      async kill() {
        actions.push("retired");
      },
      commands: {
        async run(program, opts) {
          if (program.includes("best-sandbox-prepare probe ")) {
            await opts.onStdout("cached");
            return { async wait() {} };
          }
          return {
            async sendStdin() {
              actions.push("send");
            },
            async wait() {
              for (const chunk of chunks) await opts.onStdout(chunk);
            },
            async kill() {
              return true;
            },
          };
        },
      },
    }),
  });
  const box = b.Sandbox.create({ backend });
  t.after(() => box.close());
  for (chunks of JSON.parse(
    await readFile(join(fixtures, "cloud-frames.json"), "utf8"),
  )) {
    actions.length = 0;
    const session = await box.spawn();
    await assert.rejects(session.bash("true"), /cloud|runtime result/);
    await session.close();
    assert.deepEqual(actions, ["send", "retired"]);
  }
});
test("trusted sandbox layers replace lists, inherit individual settings and reject host controls", async (t) => {
  const config = await b.SandboxConfig.fromFiles(
    ["defaults.toml", "overrides.toml"].map((name) => join(fixtures, name)),
  );
  const box = await config.create();
  try {
    const s = await box.spawn();
    assert.deepEqual(s.runtimes, ["bash"]);
    assert.deepEqual(s.scope.limits, { timeout: 30, outputBytes: 4096 });
    assert.deepEqual(
      { ...box.env },
      { APP_ENV: "production", LABEL: "inherited" },
    );
    assert.equal(s.lifecycle.sessionIdleSeconds, 60);
    assert.equal(s.lifecycle.sessionMaxSeconds, 300);
  } finally {
    await box.close();
  }
  const bad = join(await temp(t), "bad.toml");
  for (const text of [
    "[limits]\ntimeout=1",
    "[sandbox]\n[host.manager]",
    "sandbox=[]",
    "[sandbox]\nlimits=2",
  ]) {
    await writeFile(bad, text);
    await assert.rejects(
      b.SandboxConfig.fromFiles([join(fixtures, "defaults.toml"), bad]),
    );
  }
});
