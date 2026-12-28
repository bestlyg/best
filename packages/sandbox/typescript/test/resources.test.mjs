import { workMounts } from "./mounts.mjs";
import { test } from "node:test";
import assert from "node:assert/strict";
import { createServer } from "node:http";
import * as b from "../dist/index.mjs";
import * as vfs from "best-vfs";
import { Budget } from "../dist/budget.mjs";
test("coalesced range requests check file size and ETag", async (t) => {
  const requests = [],
    server = createServer((req, res) => {
      res.setHeader("ETag", '"a"');
      if (req.method === "HEAD") {
        res.setHeader("Content-Length", 1 << 30);
        return res.end();
      }
      if (req.url === "/whole") return res.end();
      const [start, end] = req.headers.range.slice(6).split("-").map(Number);
      requests.push([start, end, req.headers["if-match"]]);
      if (req.url === "/changed") res.setHeader("ETag", '"b"');
      res.writeHead(206, {
        "Content-Range":
          "bytes " +
          start +
          "-" +
          end +
          "/" +
          ((1 << 30) + Number(req.url === "/invalid")),
      });
      res.end(Buffer.alloc(end - start + 1, 120));
    });
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  t.after(() => server.close());
  const base = "http://127.0.0.1:" + server.address().port;
  const volume = new vfs.HttpVolume({
    a: base + "/a",
    invalid: base + "/invalid",
    whole: base + "/whole",
    "z/nested": base + "/a",
    z0: base + "/a",
    changed: base + "/changed",
  });
  assert.equal((await volume.stat("a")).size, 1 << 30);
  assert.equal(requests.length, 0);
  const chunks = await Promise.all(
    Array.from({ length: 8 }, (_, i) => volume.readRange("a", i, 4096)),
  );
  assert.ok(chunks.every((v) => v.length === 4096 && v[0] === 120));
  assert.equal((await volume.readRange("a", 5000, 1))[0], 120);
  assert.deepEqual(requests, [[0, 262143, '"a"']]);
  assert.deepEqual(
    (await volume.listDir("")).map((e) => e.name),
    ["a", "changed", "invalid", "whole", "z", "z0"],
  );
  assert.deepEqual(await volume.listDir("z"), [
    { name: "nested", type: "file" },
  ]);
  const budget = new Budget({
    ioChunkBytes: 1024,
    executionCacheBytes: 1800,
    cacheTtlMs: 10000,
  });
  try {
    const view = volume.view(budget, "/data");
    for (const offset of [0, 1, 1024, 0]) {
      assert.equal((await view.readRange("a", offset, 1))[0], 120);
      assert(budget.bytes <= 1800);
    }
    assert.deepEqual(requests.slice(1), [
      [0, 1023, '"a"'],
      [1024, 2047, '"a"'],
      [0, 1023, '"a"'],
    ]);
    await assert.rejects(view.readRange("whole", 0, 1), /Range support/);
  } finally {
    budget.close();
  }
  for (const name of ["invalid", "changed"])
    await assert.rejects(volume.readRange(name, 0, 1));
});
test("dynamic resources are read-only, serialized and revocable", async (t) => {
  const box = b.Sandbox.create({ mounts: { "/fixed": new vfs.MemoryVolume() } }),
    s = await box.spawn({ mounts: workMounts() });
  t.after(async () => {
    await s.close();
    await box.close();
  });
  for (const path of ["/fixed", "/workspace", "/tmp", "/x/y"])
    await assert.rejects(s.setResource(path, new vfs.MemoryVolume()));
  await assert.rejects(
    s.setResource(
      "/skills",
      new vfs.MemoryVolume(
        {},
        { capabilities: vfs.VolumeCapabilities.readWrite() },
      ),
    ),
  );
  await s.setResource("/skills", new vfs.MemoryVolume({ x: "old" }));
  const first = s.bash("cat skills/x");
  await s.setResource("/skills", new vfs.MemoryVolume({ x: "new" }));
  assert.equal((await first).stdout, "old");
  assert.equal((await s.bash("cat skills/x")).stdout, "new");
  await s.setResource("/skills", null);
  assert.equal((await s.bash("test ! -e skills/x")).exitCode, 0);
  await assert.rejects(s.vfs.download("/skills/x"));
});

test("shared I/O waiters wake on close and release", async () => {
  const first = new Budget({ ioConcurrency: 1 }),
    second = new Budget({ ioConcurrency: 1 });
  try {
    let ready,
      entered = false;
    await first.io(1, async () => {
      const closed = second.io(1, async () => {
        throw Error("unexpected entry");
      });
      ready = first.io(1, async () => {
        entered = true;
      });
      second.close();
      await assert.rejects(closed, /in-flight/);
      assert.equal(entered, false);
    });
    await ready;
    assert.equal(entered, true);
  } finally {
    second.close();
    first.close();
  }
});
