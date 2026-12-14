import { SandboxConfig, Mount, MemoryVolume } from "best-sandbox";
import assert from "node:assert/strict";
const cfg = await SandboxConfig.fromFile(process.argv[2]);
const box = await cfg.create({
  mounts: [new Mount("/input", new MemoryVolume({ value: "21" }))],
});
try {
  const s = await box.spawn();
  try {
    assert.equal(s.instanceId, undefined);
    const first = await s.bash("cat input/value > workspace/x");
    assert.equal(first.exitCode, 0, first.stderr);
    const second = await s.python("print(2*int(open('workspace/x').read()))");
    assert.equal(second.exitCode, 0, second.stderr);
    assert.equal(second.stdout.trim(), "42");
  } finally {
    await s.close();
  }
  const next = await box.spawn();
  try {
    assert.equal(next.instanceId, undefined);
    assert.ok(!(await next.listDir("/workspace")).includes("x"));
  } finally {
    await next.close();
  }
  console.log(box.backend.name, "ok");
} finally {
  await box.close();
}
