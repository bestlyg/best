import { test } from "node:test";
import assert from "node:assert/strict";
import { createServer } from "node:http";
import { setTimeout as delay } from "node:timers/promises";
import * as b from "../dist/index.mjs";
import * as vfs from "best-vfs";
import { Budget } from "../dist/budget.mjs";
import { DirectoryCache } from "../dist/metadata.mjs";
import { StagedFiles } from "../dist/staging.mjs";

test("rename has exactly one winner and cannot leave a copy", async () => {
  const v = new vfs.MemoryVolume(
    { a: "ok" },
    { capabilities: vfs.VolumeCapabilities.readWrite() },
  );
  const fs = new b.VirtualFileSystem({ "/data": v });
  const r = await Promise.allSettled(
    ["b", "c"].map((n) => fs.rename("/data/a", "/data/" + n)),
  );
  assert.equal(r.filter((x) => x.status === "fulfilled").length, 1);
  assert.equal((await fs.listDir("/data")).length, 1);
});
test("slow page keeps cursor and bounds parallelism", async () => {
  let active = 0,
    peak = 0;
  class Slow extends vfs.Volume {
    async listDir() {
      return Array.from({ length: 5 }, (_, i) => ({
        name: String(i),
        type: "file",
      }));
    }
    async stat(name) {
      peak = Math.max(peak, ++active);
      await delay(45);
      active--;
      return { size: Number(name) };
    }
  }
  const budget = new Budget({
    cacheTtlMs: 60,
    directoryPageEntries: 4,
    ioConcurrency: 2,
  });
  const cache = new DirectoryCache(
    new b.VirtualFileSystem({ "/data": new Slow() }),
    budget,
  );
  try {
    await budget.io(budget.directoryBytes, async () => {
      const page = await cache.page("/data", 0, true);
      assert.deepEqual(
        page.entries.map((x) => x.size),
        [0, 1, 2, 3],
      );
      assert.equal((await cache.page("/data", page.next, true)).next, null);
      assert.equal(peak, 2);
    });
  } finally {
    budget.close();
  }
});
test("aggregate sync input checked before read", async () => {
  let reads = 0;
  class Count extends vfs.MemoryVolume {
    async read(...args) {
      reads++;
      return super.read(...args);
    }
  }
  const v = new Count({ x: "1234" });
  const staged = new StagedFiles(
    new b.VirtualFileSystem({ "/a": v, "/b": v }),
    { syncInputBytes: 7 },
    false,
    false,
  );
  await assert.rejects(
    staged.prepare({
      a: { mode: "sync", writable: false },
      b: { mode: "sync", writable: false },
    }),
    /limit/,
  );
  assert.equal(reads, 1);
});
for (const head of [true, false])
  test("HTTP fallback once per call with HEAD " + head, async (t) => {
    const body = Buffer.from("abcdef".repeat(100000));
    let gets = 0;
    const origin = createServer((req, res) => {
      if (req.method === "GET") gets++;
      res.writeHead(!head && req.method === "HEAD" ? 405 : 200, {
        "Content-Length": body.length,
      });
      res.end(req.method === "HEAD" ? undefined : body);
    });
    await new Promise((resolve) => origin.listen(0, "127.0.0.1", resolve));
    t.after(() => origin.close());
    const vol = new vfs.HttpVolume({
      x: "http://127.0.0.1:" + origin.address().port + "/x",
    });
    for (let i = 0; i < 2; i++)
      assert(
        Buffer.from(await vol.readRange("x", 111, 550000)).equals(
          body.subarray(111, 550111),
        ),
      );
    assert.equal(gets, 2);
  });
