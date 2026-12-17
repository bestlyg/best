import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdtemp, readFile, rm, symlink } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import * as sdk from "best-sandbox";

const {
  SandboxBackend,
  LocalBackend,
  BackendExecution,
  ExecutionPipe,
  Sandbox,
} = sdk;

test("public backend classes share one contract", () => {
  for (const [name, cls] of Object.entries(sdk)) {
    if (/^[A-Z].*Backend$/.test(name) && cls !== SandboxBackend)
      assert.ok(cls.prototype instanceof SandboxBackend, name);
  }
  assert.ok(ExecutionPipe.prototype instanceof BackendExecution);
});

test("local backend binds each session scope and checks the platform", async () => {
  class Echo extends LocalBackend {
    name = "echo";
    supportsCommands = false;
    supportsIncremental = false;
    async run(scope) {
      return { stdout: scope.sandboxId, stderr: "", exitCode: 0 };
    }
  }
  const backend = new Echo();
  assert.throws(
    () => Sandbox.create({ backend, workspaceMode: "incremental" }),
    /workspace/,
  );
  const box = Sandbox.create({ backend });
  try {
    const a = await box.spawn(),
      b = await box.spawn();
    assert.notEqual(a.sandboxId, b.sandboxId);
    for (const session of [a, b, a]) {
      assert.equal((await session.bash("probe")).stdout, session.sandboxId);
      assert.equal(session.instanceId, session.sandboxId);
    }
  } finally {
    await box.close();
  }
  backend.platform = "foreign";
  await assert.rejects(
    backend.open({}, AbortSignal.timeout(1000)),
    /Wrong host/,
  );
});

test(
  "renaming a local subclass preserves its native isolation",
  { skip: !["darwin", "linux"].includes(process.platform) },
  async () => {
    const Native =
      process.platform === "darwin"
        ? sdk.MacOSSandboxBackend
        : sdk.LinuxSandboxBackend;
    class Named extends Native {
      name = "named";
    }
    const box = Sandbox.create({ backend: new Named({ volumeMode: "sync" }) });
    try {
      const session = await box.spawn();
      assert.equal((await session.bash("printf hello")).stdout, "hello");
    } finally {
      await box.close();
    }
  },
);

test(
  "cancel before releasing a session, then close the backend once",
  { timeout: 5000 },
  async () => {
    const log = [];
    const started = Promise.withResolvers();
    class Handle extends BackendExecution {
      async run(frame, dispatch, signal) {
        started.resolve();
        return new Promise((_, reject) =>
          signal.addEventListener(
            "abort",
            () => {
              log.push("cancel");
              reject(signal.reason);
            },
            { once: true },
          ),
        );
      }
      async close() {
        log.push("release");
      }
    }
    class Backend extends SandboxBackend {
      name = "lease";
      async open(scope) {
        log.push("open");
        return new Handle(scope.sandboxId);
      }
      async close() {
        log.push("close");
      }
    }
    const box = Sandbox.create({ backend: new Backend() });
    try {
      const session = await box.spawn();
      const call = session.bash("wait", { callId: "wait" });
      await started.promise;
      assert.equal(session.cancel("wait"), true);
      await Promise.allSettled([call]);
    } finally {
      await box.close();
    }
    await box.close();
    assert.deepEqual(log, ["open", "cancel", "release", "close"]);
  },
);

test("callback handle rejects cancellation and releases once", async () => {
  const log = [];
  const handle = BackendExecution.create({
    instanceId: "id",
    async run(frame) {
      log.push("run");
      return frame;
    },
    async close() {
      log.push("release");
    },
  });
  const signal = AbortSignal.timeout(2000);
  assert.equal(handle.instanceId, "id");
  await assert.rejects(handle.run({}, null, AbortSignal.abort()), {
    name: "AbortError",
  });
  assert.deepEqual(await handle.run({ answer: 42 }, null, signal), {
    answer: 42,
  });
  await Promise.all([handle.close(), handle.close()]);
  await assert.rejects(handle.run({}, null, signal), /closed/);
  assert.deepEqual(log, ["run", "release"]);
});

test("full sync helpers enforce limits, reject traversal and leave host stdin alone", async (t) => {
  const parent = await mkdtemp(join(tmpdir(), "backend-"));
  t.after(() => rm(parent, { recursive: true, force: true }));
  const root = await mkdtemp(join(parent, "empty-"));
  const files = {
    nested: null,
    "nested/x": "AP8=",
    empty: "",
    "empty-dir": null,
  };
  const limits = { files: 4, fileBytes: 2, workspaceBytes: 2 };
  const listeners = process.stdin.listenerCount("data");
  await sdk.stageFiles(root, files, limits);
  assert.deepEqual({ ...(await sdk.collectFiles(root, limits)) }, files);
  assert.equal(process.stdin.listenerCount("data"), listeners);
  await assert.rejects(
    sdk.stageFiles(root, { empty: "eA==" }),
    /empty staging/,
  );
  assert.equal((await readFile(join(root, "empty"))).length, 0);
  await assert.rejects(sdk.collectFiles(root, { workspaceBytes: 1 }), /limit/i);
  if (process.platform !== "win32") {
    await symlink(join(root, "nested/x"), join(root, "link"));
    await assert.rejects(sdk.collectFiles(root), /Unsafe/i);
  }
  for (const bad of [
    { "../escaped": "YQ==" },
    { "/abs": "" },
    { "bad\\path": "" },
    { bad: "!@!" },
    { "a/b/c": null },
    { a: "YWJj" },
  ]) {
    const target = await mkdtemp(join(parent, "invalid-"));
    await assert.rejects(
      sdk.stageFiles(target, bad, { files: 2, fileBytes: 2 }),
    );
  }
  await assert.rejects(readFile(join(parent, "escaped")), { code: "ENOENT" });
});

test(
  "public process transport reuses a child and rejects concurrent calls",
  { timeout: 10000 },
  async () => {
    const program = `
    import { createInterface } from 'node:readline';
    const lines = createInterface({input:process.stdin})[Symbol.asyncIterator]();
    for await (const line of lines) {
      console.log(JSON.stringify({op:"probe", pid:process.pid}));
      const reply = JSON.parse((await lines.next()).value);
      console.log(JSON.stringify({result:{exitCode:0,stdout:reply.value,stderr:""}}));
      if (!JSON.parse(line).keep) { process.stdin.destroy(); break; }
    }
  `;
    const argv = [process.execPath, "--input-type=module", "-e", program];
    const pids = [];
    const waiting = Promise.withResolvers(),
      release = Promise.withResolvers();
    async function dispatch(msg) {
      assert.equal(msg.op, "probe");
      pids.push(msg.pid);
      waiting.resolve();
      await release.promise;
      return "ok";
    }
    const signal = AbortSignal.timeout(8000);
    const pipe = new ExecutionPipe(argv, { persistent: true });
    try {
      const pending = pipe.run({ keep: true }, dispatch, signal);
      await waiting.promise;
      await assert.rejects(pipe.run({ keep: true }, dispatch, signal), /busy/);
      release.resolve();
      assert.equal((await pending).stdout, "ok");
      assert.equal(
        (await pipe.run({ keep: true }, dispatch, signal)).stdout,
        "ok",
      );
      assert.equal(pids.length, 2);
      assert.equal(pids[0], pids[1]);
    } finally {
      release.resolve();
      await pipe.close();
    }
    assert.equal(
      (await sdk.executeProcess(argv, { keep: false }, dispatch, signal))
        .stdout,
      "ok",
    );
    assert.equal(pids.length, 3);
  },
);

test("prepareGuest only probes on a cache hit", async () => {
  const cmd = await sdk.prepareGuest(async (command, payload, signal) => {
    signal.throwIfAborted();
    assert.match(command, /best-sandbox-prepare probe mjs /);
    assert.equal(payload, "");
    return "cached";
  }, AbortSignal.timeout(5000));
  assert.ok(cmd.startsWith('node "$HOME/.best-sandbox-exec/'));
});
