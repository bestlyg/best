import { test } from "node:test";
import assert from "node:assert/strict";
import { createServer } from "node:http";
import * as b from "../dist/index.mjs";
test("coalesced range requests check file size and ETag", async (t) => {
  const requests = [],
    server = createServer((req, res) => {
      res.setHeader("ETag", '"a"');
      if (req.method === "HEAD") {
        res.setHeader("Content-Length", 1 << 30);
        return res.end();
      }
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
  const volume = new b.HttpVolume({
    a: base + "/a",
    invalid: base + "/invalid",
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
  for (const name of ["invalid", "changed"])
    await assert.rejects(volume.readRange(name, 0, 1));
});
test("dynamic resources are read-only, serialized and revocable", async (t) => {
  const box = b.Sandbox.create({ mounts: { "/fixed": new b.MemoryVolume() } }),
    s = await box.spawn();
  t.after(async () => {
    await s.close();
    await box.close();
  });
  for (const path of ["/fixed", "/workspace", "/tmp", "/x/y"])
    await assert.rejects(s.setResource(path, new b.MemoryVolume()));
  await assert.rejects(
    s.setResource(
      "/skills",
      new b.MemoryVolume(
        {},
        { capabilities: b.VolumeCapabilities.readWrite() },
      ),
    ),
  );
  await s.setResource("/skills", new b.MemoryVolume({ x: "old" }));
  const first = s.bash("cat skills/x");
  await s.setResource("/skills", new b.MemoryVolume({ x: "new" }));
  assert.equal((await first).stdout, "old");
  assert.equal((await s.bash("cat skills/x")).stdout, "new");
  await s.setResource("/skills", null);
  assert.equal((await s.bash("test ! -e skills/x")).exitCode, 0);
  await assert.rejects(s.download("/skills/x"));
});
