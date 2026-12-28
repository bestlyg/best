import { workMounts } from "./mounts.mjs";
import { z } from "zod";
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFile, mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { Command, Sandbox, SandboxConfig, loggerPlugin } from "best-sandbox";
import { MemoryVolume } from "best-vfs";

const contracts = fileURLToPath(new URL("../../contracts/", import.meta.url));
test("guest programs, commands and services see the right environment layer", async (t) => {
  const temp = await mkdtemp(join(tmpdir(), "best-env-"));
  t.after(() => rm(temp, { recursive: true, force: true }));
  const deployment = join(temp, "deployment.toml");
  await writeFile(
    deployment,
    '[sandbox.env]\nAPP_ENV = "production"\nREGION = "east"',
  );
  const config = await SandboxConfig.fromFiles([
    join(contracts, "base.toml"),
    join(contracts, "env.toml"),
    deployment,
  ]);
  const events = [];
  const defaults = { REGION: "west" };
  const box = await config.create({
    runtimes: ["bash", "python"],
    env: defaults,
    mounts: {
      "/input": new MemoryVolume({
        "numbers.txt": "42",
        "read.py": 'import os; print(open(os.environ["INPUT_FILE"]).read())',
        "read.sh": 'printf "%s" "$APP_ENV"',
        literal: "$APP_ENV",
        ".env": "APP_ENV=ignored",
      }),
    },
    commands: [
      new Command("show_value", {
        input: z.strictObject({ value: z.string() }),
        output: z.string(),
        handler(scope, request) {
          assert.equal(request.value, "changed");
          return scope.env.APP_ENV;
        },
      }),
    ],
    services: { current: (scope) => scope.env.APP_ENV },
    plugins: [loggerPlugin({ info: (x) => events.push(x) })],
  });
  defaults.REGION = "late";
  assert.equal(box.env.REGION, "west");
  assert.equal(box.env.APP_ENV, "production");
  const values = { APP_ENV: "session-marker" };
  const s = await box.spawn({ mounts: workMounts(), env: values }),
    other = await box.spawn({ mounts: workMounts() });
  try {
    values.APP_ENV = "late";
    assert.equal(await s.call("current", null), "session-marker");
    assert.equal(await other.call("current", null), "production");
    assert.throws(() => {
      s.scope.env.APP_ENV = "changed";
    });
    const result = await s.bash(
      `set -e
test "$REGION" = west
test "$EMPTY_VALUE" = ""
test "\${EMPTY_VALUE+x}" = x
test -d "$BEST_SANDBOX_ROOT"
printf "%s:" "$APP_ENV"
bash input/read.sh
python3 input/read.py
export APP_ENV=changed
show_value --value "$APP_ENV"`,
      { env: { APP_ENV: "call-marker" } },
    );
    assert.equal(result.exitCode, 0, result.stderr);
    assert.equal(result.stdout, "call-marker:call-marker42\ncall-marker");
    assert.equal(await s.vfs.readFile("/input/literal"), "$APP_ENV");
    const value = "数据 ' \" = $(echo text)\n$HOME";
    const py = await s.python("import os; print(os.environ['APP_ENV'])", {
      env: { APP_ENV: value },
    });
    assert.equal(py.stdout, value + "\n");
    assert.equal(
      (await s.bash('printf "%s" "$APP_ENV"')).stdout,
      "session-marker",
    );
    assert.ok(!Object.hasOwn(s.inspect(), "env"));
  } finally {
    await Promise.all([s.close(), other.close()]);
    await box.close();
  }
  assert.doesNotMatch(events.join(""), /session-marker|call-marker/);
});

test("parallel sessions and queued invocations keep their own command contexts", async () => {
  const box = Sandbox.create({
    env: { LABEL: "default" },
    commands: [
      new Command("label", {
        input: z.strictObject({}),
        output: z.string(),
        handler: (scope) => scope.env.LABEL,
      }),
    ],
  });
  const a = await box.spawn({ env: { LABEL: "a" } }),
    b = await box.spawn({ env: { LABEL: "b" } });
  try {
    const env = { LABEL: "2" };
    const results = Promise.all([
      a.bash("label", { env: { LABEL: "1" } }),
      b.bash("label"),
      a.bash("label", { env }),
      a.bash("label"),
    ]);
    env.LABEL = "late";
    assert.deepEqual(
      (await results).map((r) => r.stdout),
      ["1", "b", "2", "a"],
    );
  } finally {
    await Promise.all([a.close(), b.close()]);
    await box.close();
  }
});

test("invalid environment rejected before starting compute", async () => {
  for (const name of JSON.parse(
    await readFile(join(contracts, "env-invalid.json"), "utf8"),
  )) {
    assert.throws(() => Sandbox.create({ env: { [name]: "x" } }));
  }
  for (const env of [
    [],
    null,
    { X: 1 },
    { X: "bad\0text" },
    { X: "\ud800" },
    { X: "测".repeat(22000) },
  ]) {
    assert.throws(() => new SandboxConfig({ env }));
  }
  const box = Sandbox.create();
  await assert.rejects(box.spawn({ env: { HOME: "x" } }));
  const s = await box.spawn();
  await assert.rejects(s.bash("true", { env: { PATH: "x" } }));
  assert.equal(s.instanceId, undefined);
  assert.deepEqual(s.inspect().executions, {});
  await s.close();
  await box.close();
});
