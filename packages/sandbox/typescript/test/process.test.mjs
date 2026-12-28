import { workMounts } from "./mounts.mjs";
import { test } from "node:test";
import assert from "node:assert/strict";
import * as b from "../dist/index.mjs";
import * as bvfs from "best-vfs";
test(
  "process binary roundtrip, EOF and commit in one execution",
  { skip: process.platform === "win32", timeout: 20000 },
  async (t) => {
    const box = b.Sandbox.create({
      backend: b.localBackend({ volumeMode: "sync" }),
    });
    t.after(() => box.close());
    const s = await box.spawn({ mounts: workMounts() });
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
  class Index extends bvfs.MemoryVolume {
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
  class Whole extends bvfs.MemoryVolume {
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

test("nested indexes skip traversal, retain visible paths and share the search budget", async (t) => {
  const calls = [],
    closed = [];
  class Index extends bvfs.MemoryVolume {
    async *searchCandidates(path, glob, pattern, limit) {
      calls.push([path, glob, pattern, limit]);
      try {
        yield "ok.txt";
        yield "hidden";
      } finally {
        closed.push(path);
      }
    }
    async *iterDir() {
      throw Error("indexed subtree must not be scanned");
    }
  }
  const indexed = new Index({
    "tenant/ok.txt": "abc",
    "tenant/hidden": "secret",
  });
  const tree = new bvfs.CompositeVolume({
    db: new bvfs.SubVolume(indexed, "tenant"),
    local: new bvfs.MemoryVolume({ a: "text" }),
    blocked: indexed,
  });
  const box = b.Sandbox.create({ mounts: { "/docs": tree } });
  t.after(() => box.close());
  const { vfs } = await box.spawn({
    permissions: { denyRead: ["/docs/db/hidden", "/docs/blocked"] },
  });
  assert.deepEqual((await vfs.searchCandidates("/docs", "db/*.txt", "abc", 10)).sort(), [
    "/docs/db/ok.txt",
    "/docs/local/a",
  ]);
  assert.equal(calls.length, 1);
  assert.deepEqual(calls[0].slice(0, 3), ["tenant", "**/*", "abc"]);
  assert.ok(calls[0][3] > 0 && calls[0][3] <= 7);
  assert.deepEqual(await vfs.find("/docs/db", "*.txt", "abc"), [
    "/docs/db/ok.txt",
  ]);
  assert.deepEqual(calls.at(-1), ["tenant", "*.txt", "abc", 4096]);
  await assert.rejects(vfs.find("/docs/db", "*", undefined, 1), /budget/);
  assert.deepEqual(closed, ["tenant", "tenant", "tenant"]);
  await assert.rejects(
    vfs.find("/docs/db", "*", undefined, 8, AbortSignal.abort()),
    /abort/i,
  );
  assert.equal(calls.length, 3);
});
