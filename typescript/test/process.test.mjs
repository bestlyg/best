import { test } from "node:test";
import assert from "node:assert/strict";
import * as b from "../dist/index.mjs";
test(
  "process binary roundtrip, EOF and commit in one execution",
  { skip: process.platform === "win32", timeout: 20000 },
  async (t) => {
    const box = b.Sandbox.create({
      backend: b.localBackend({ volumeMode: "sync" }),
    });
    t.after(() => box.close());
    const s = await box.spawn();
    const p = s.startProcess(["bash", "-c", "cat; printf done > result"], {
      cwd: "/workspace",
    });
    const data = Buffer.alloc(350000, 255);
    p.stdin.end(data);
    const chunks = [];
    for await (const bytes of p.stdout) chunks.push(bytes);
    assert.equal((await p.result).exitCode, 0);
    assert.equal(Buffer.concat(chunks).length, data.length);
    assert.ok(Buffer.concat(chunks).equals(data));
    assert.equal(await s.vfs.readFile("/workspace/result"), "done");
  },
);
test("indexed candidates are relative, permission checked and bounded", async (t) => {
  class Index extends b.MemoryVolume {
    async *searchCandidates() {
      yield "ok";
      yield "hidden";
    }
  }
  const box = b.Sandbox.create({
    mounts: { "/assets": new Index({ ok: "abc", hidden: "secret" }) },
  });
  t.after(() => box.close());
  const { vfs } = await box.spawn({
    permissions: { denyRead: ["/assets/hidden"] },
  });
  assert.deepEqual(await vfs.find("/assets"), ["/assets/ok"]);
  assert.equal((await vfs.stat("/assets/ok")).size, 3);
  assert.equal(
    Buffer.from(await vfs.readRange("/assets/ok", 1, 2)).toString(),
    "bc",
  );
  await assert.rejects(vfs.find("/assets", "*", undefined, 1), /budget/);
  await assert.rejects(vfs.readRange("/assets/hidden", 0, 1));
});
import { mkdtemp, writeFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
test("directory reads a slice beyond the whole-file fallback budget", async (t) => {
  const dir = await mkdtemp(join(tmpdir(), "best-range-"));
  t.after(() => rm(dir, { recursive: true, force: true }));
  await writeFile(join(dir, "file"), "abcdefgh");
  class Whole extends b.MemoryVolume {
    async read(path, opts) {
      assert.equal(opts.maxBytes, 3);
      return super.read(path, opts);
    }
  }
  const box = b.Sandbox.create({
    mounts: {
      "/src": new b.DirectoryVolume(dir),
      "/remote": new Whole({ file: "abcdef" }),
    },
    limits: { volumeFallbackBytes: 3 },
  });
  t.after(() => box.close());
  const s = await box.spawn();
  assert.equal(
    Buffer.from(await s.vfs.readRange("/src/file", 6, 5)).toString(),
    "gh",
  );
  await assert.rejects(s.vfs.readRange("/remote/file", 0, 1), /limit/);
});
