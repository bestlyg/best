import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { SandboxManager } from "best-sandbox";

const cases = JSON.parse(
  await readFile(
    new URL("../../contracts/sandbox-manager.json", import.meta.url),
    "utf8",
  ),
);
test("sandbox_manager uses TOML keys, atomic validation and private state", () => {
  const manager = new SandboxManager(
    { timeout: 30, ioConcurrency: 4 },
    { timeout: 10 },
    { timeout: 2 },
  );
  for (const [request, changed, timeout, concurrency] of cases.steps) {
    const r = manager.handle(request);
    assert.deepEqual(r.limits, { timeout, io_concurrency: concurrency });
    assert.equal(r.changed, changed);
    r.ceilings.timeout = 999;
    r.limits.timeout = 999;
  }
  assert.deepEqual(manager.parameters().properties.limits.properties, {
    timeout: { type: "integer", minimum: 2, maximum: 30 },
    io_concurrency: { type: "integer", minimum: 1, maximum: 4 },
  });
  for (const request of cases.invalid)
    assert.throws(() => manager.handle(request));
  assert.deepEqual(manager.limits, { timeout: 10, ioConcurrency: 4 });
  assert.throws(() => new SandboxManager({}));
  assert.throws(() => new SandboxManager({ timeout: 10 }, { timeout: 11 }));
  assert.throws(() => new SandboxManager({ timeout: 10 }, {}, { files: 1 }));
});
