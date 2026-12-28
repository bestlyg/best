import { workMounts } from "./mounts.mjs";
import { z } from "zod";
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import * as b from "best-sandbox";
import * as vfs from "best-vfs";
const fixture = (name) =>
  fileURLToPath(new URL("../../contracts/" + name, import.meta.url));

test("Node ESM shares staged files, command callbacks and call environment", async (t) => {
  const previous = process.env.HOST_ONLY_MARKER;
  process.env.HOST_ONLY_MARKER = "private";
  t.after(() => {
    if (previous === undefined) delete process.env.HOST_ONLY_MARKER;
    else process.env.HOST_ONLY_MARKER = previous;
  });
  const config = await b.SandboxConfig.fromFile(fixture("javascript.toml"));
  const source = new vfs.MemoryVolume({
    "report.mjs": await readFile(fixture("report.mjs")),
  });
  const box = await config.create({
    mounts: { "/input": source },
    commands: [
      new b.Command("job_label", {
        input: z.strictObject({ suffix: z.string() }),
        output: z.string(),
        handler: (scope, request) => scope.env.LABEL + "-" + request.suffix,
      }),
    ],
  });
  const s = await box.spawn({ mounts: workMounts() });
  try {
    assert.deepEqual(s.runtimes, ["js", "bash", "python"]);
    assert.equal(
      (await s.run("bash", "echo 21 > workspace/value")).exitCode,
      0,
    );
    const r = await s.js('import "./input/report.mjs"', {
      env: { LABEL: "once" },
    });
    assert.equal(r.exitCode, 0, r.stderr);
    assert.equal(r.stdout, "once undefined undefined\n");
    assert.equal(
      (await s.python("print(open('workspace/report').read())")).stdout,
      "once-total:42\n",
    );
    assert.equal(
      (await s.run("js", "console.log(process.env.LABEL)")).stdout,
      "session\n",
    );
    const denied = await s.js(
      'import {writeFile} from "node:fs/promises"; await writeFile("input/data", "x")',
    );
    assert.notEqual(denied.exitCode, 0);
  } finally {
    await s.close();
    await box.close();
  }
});

test("runtime selection rejects invalid entries and disabled calls before compute", async () => {
  for (const runtimes of [
    [],
    ["ts", "ts"],
    [{ kind: "ts" }],
    ["node"],
    "js",
    [null],
  ]) {
    assert.throws(() => b.Sandbox.create({ runtimes }), /runtime/);
  }
  assert.throws(
    () =>
      new b.Command("node", {
        input: z.strictObject({}),
        output: z.string(),
        handler: () => "",
      }),
    /Reserved/,
  );
  await b.SandboxConfig.fromFiles([
    fixture("base.toml"),
    fixture("javascript.toml"),
  ]);
  const box = b.Sandbox.create();
  const s = await box.spawn();
  try {
    assert.deepEqual(s.runtimes, ["bash", "ts"]);
    await assert.rejects(s.python("ignored"), /disabled/);
    assert.throws(() => s.runtimes.push("js"));
    await assert.rejects(s.js("ignored"), /disabled/);
    await assert.rejects(s.run("other", "ignored"), /Unknown/);
    assert.deepEqual(s.inspect().executions, {});
    assert.equal(s.instanceId, undefined);
  } finally {
    await s.close();
    await box.close();
  }
});

test("Node failures skip write-back and respect limits and cancellation", async () => {
  const runtimes = ["bash", "python", "js"];
  const box = b.Sandbox.create({ runtimes });
  runtimes.length = 0;
  const s = await box.spawn({ mounts: workMounts() });
  try {
    assert.deepEqual(s.runtimes, ["bash", "python", "js"]);
    const failed = await s.js(
      'import {writeFile} from "node:fs/promises"; await writeFile("workspace/drop", "x"); process.exitCode = 7',
    );
    assert.equal(failed.exitCode, 7);
    assert.deepEqual(await s.vfs.listDir("/workspace"), []);
    const output = await s.js('console.log("abcdef")', { maxOutputBytes: 3 });
    assert.notEqual(output.exitCode, 0);
    assert.match(output.stderr, /limit/);
    assert.equal(output.outputLimited, true);
    assert.equal(failed.outputLimited, false);
    const wait = "await new Promise(r => setTimeout(r, 5000))";
    const timed = await s.js(wait, { timeout: 0.3 });
    assert.equal(timed.exitCode, 124);
    assert.equal(timed.timedOut, true);
    const pending = s.js(wait, { callId: "stop" });
    await new Promise((resolve) => setTimeout(resolve, 100));
    assert.ok(s.cancel("stop"));
    await assert.rejects(pending, { name: "AbortError" });
    assert.equal(s.inspect().executions.stop, "cancelled");
    assert.equal((await s.js("console.log(42)")).stdout, "42\n");
  } finally {
    await s.close();
    await box.close();
  }
});

test("only enabled runtimes can be bound", async () => {
  const box = b.Sandbox.create({ runtimes: ["js"] });
  const s = await box.spawn();
  try {
    await assert.rejects(s.python("print(0)"), /disabled/);
    assert.throws(() => s.bindRuntime("bash"), /disabled/);
    assert.equal((await s.bindRuntime("js")("console.log(42)")).stdout, "42\n");
  } finally {
    await s.close();
    await box.close();
  }
});

test(
  "JavaScript uses the Node binary in the Docker image",
  { skip: !process.env.BEST_TEST_NODE_IMAGE },
  async () => {
    const box = b.Sandbox.create({
      runtimes: ["js"],
      backend: new b.DockerSandboxBackend(process.env.BEST_TEST_NODE_IMAGE),
    });
    const s = await box.spawn({ mounts: workMounts() });
    try {
      const result = await s.js(
        'import {writeFile} from "node:fs/promises"; await writeFile("workspace/data", process.env.LABEL)',
        { env: { LABEL: "ok" } },
      );
      assert.equal(result.exitCode, 0, result.stderr);
      assert.equal(await s.vfs.readFile("/workspace/data"), "ok");
    } finally {
      await s.close();
      await box.close();
    }
  },
);

test("default Node runtime bindings and configuration execute TypeScript without Python", async () => {
  const cfg = await b.SandboxConfig.fromFile(fixture("base.toml"));
  const box = await cfg.create();
  const session = await box.spawn({ mounts: workMounts() });
  try {
    assert.deepEqual(session.runtimes, ["bash", "ts"]);
    const code =
      "type User = { n: number }; const user: User = await Promise.resolve({n:21}); console.log(user.n*2)";
    const r = await session.ts(code);
    assert.equal(r.exitCode, 0, r.stderr);
    assert.equal(r.stdout, "42\n");
    assert.equal((await session.bindRuntime("ts")(code)).stdout, r.stdout);
  } finally {
    await session.close();
    await box.close();
  }
});
