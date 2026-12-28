import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { setTimeout as delay } from "node:timers/promises";
import * as b from "../dist/index.mjs";
import * as vfs from "best-vfs";
import { Budget, VolumeLimitError } from "../dist/budget.mjs";
import { DirectoryCache } from "../dist/metadata.mjs";

function live(mounts, limits, check, options = {}) {
  const backend = new b.LinuxSandboxBackend({ volumeMode: "fuse" });
  backend.open = async () => ({
    async run(cfg, dispatch) {
      await check(cfg, (method, path, extra = {}) =>
        dispatch({ op: "volume", method, path, ...extra }),
      );
      return { exitCode: 0, stdout: "", stderr: "", trees: {} };
    },
    async close() {},
  });
  return b.Sandbox.create({ backend, mounts, limits, ...options });
}
async function execute(box, n = 1) {
  const s = await box.spawn();
  try {
    for (let i = 0; i < n; i++) await s.bash("true");
  } finally {
    await s.close();
    await box.close();
  }
}
test("TOML and programmatic limits share validation and frame keys", async (t) => {
  const dir = await mkdtemp(join(tmpdir(), "bs-limits-"));
  t.after(() => rm(dir, { recursive: true, force: true }));
  const path = join(dir, "sandbox.toml");
  await writeFile(
    path,
    "[sandbox.limits]\ndirectory_page_entries=3\ndirectory_prefetch_entries=11\nio_chunk_bytes=1024\nmount_cache_bytes=777\n",
  );
  const cfg = await b.SandboxConfig.fromFile(path);
  await assert.rejects(cfg.create({ limits: {} }), /already configured/);
  const box = await cfg.create(),
    s = await box.spawn();
  try {
    assert.deepEqual(s.scope.limits, {
      directoryPageEntries: 3,
      directoryPrefetchEntries: 11,
      ioChunkBytes: 1024,
      mountCacheBytes: 777,
    });
  } finally {
    await s.close();
    await box.close();
  }
  for (const value of [0, 129, true])
    assert.throws(() => b.Sandbox.create({ limits: { ioConcurrency: value } }));
  await writeFile(path, "[sandbox.limits]\ncache_ttl_ms=0\n");
  await assert.rejects(b.SandboxConfig.fromFile(path));
});

test("LRU, expiry, pinned versions and shared size and request admission", async () => {
  const a = new Budget({
      processCacheBytes: 200,
      executionCacheBytes: 120,
      ioConcurrency: 3,
    }),
    c = new Budget({
      processCacheBytes: 150,
      ioInflightBytes: 100,
      ioConcurrency: 2,
    });
  try {
    assert(a.put("one", 1, 60) && a.put("two", 2, 60));
    assert.equal(a.get("one"), 1);
    assert(c.put("other", 3, 60));
    assert.equal(a.get("two"), undefined);
    assert.equal(a.bytes + c.bytes, 120);
    assert(a.put("big", 4, 110));
    assert.equal(a.get("one"), undefined);
    assert.equal(c.bytes, 0);
    assert(!a.put("huge", 5, 121));
    assert(c.put("ttl", 6, 10, 1));
    await delay(12);
    assert.equal(c.get("ttl"), undefined);
    for (const [amount, expected] of [
      [40, 2],
      [60, 1],
    ]) {
      let active = 0,
        peak = 0;
      await Promise.all(
        [a, c, a, c, a, c].map((scope) =>
          scope.io(amount, async () => {
            peak = Math.max(peak, ++active);
            await delay(10);
            active--;
          }),
        ),
      );
      assert.equal(peak, expected);
    }
    assert(a.put("pin", 7, 100, undefined, true));
    assert.throws(() => c.put("pin", 8, 100, undefined, true), /version/);
    assert.equal(a.get("pin"), 7);
  } finally {
    a.close();
    c.close();
  }
  assert.equal(a.bytes + c.bytes, 0);
});
test("authorized pages, no file reads, versions stay on host and scans reset", async () => {
  let scans = 0;
  class Catalog extends vfs.Volume {
    async *iterDir() {
      scans++;
      yield { name: "secret", type: "file", size: 17 };
      yield { name: "sub", type: "directory" };
      for (let i = 0; i < 2048; i++)
        yield { name: String(i), type: "file", size: i, version: "host-only" };
    }
    async listDir() {
      assert.fail("use iterator");
    }
    async read() {
      assert.fail("unexpected read");
    }
  }
  const box = live(
    { "/assets": new Catalog() },
    { directoryPageEntries: 31, volumeEntries: 2050 },
    async (cfg, call) => {
      assert.equal(cfg.protocol, 10);
      assert.equal(cfg.limits.directoryPageEntries, 31);
      const result = [];
      let offset = 0;
      do {
        const page = await call("list", "/assets/", { offset });
        assert(page.entries.length <= 31);
        result.push(...page.entries);
        offset = page.next;
        assert(offset === null || offset === result.length);
      } while (offset !== null);
      assert.deepEqual(result, [
        { name: "sub", type: "directory" },
        ...Array.from({ length: 2048 }, (_, i) => ({
          name: String(i),
          type: "file",
          size: i,
        })),
      ]);
      assert.deepEqual(await call("stat", "/assets/0"), { size: 0 });
      await assert.rejects(
        call("stat", "/assets/secret"),
        vfs.VolumeFileNotFoundError,
      );
    },
    { permissions: new b.SandboxPermissions({ denyRead: ["/assets/secret"] }) },
  );
  await execute(box, 2);
  assert.equal(scans, 2);
});
test("alias mutations invalidate authorized directory snapshots", async () => {
  const volume = new vfs.MemoryVolume(
    { x: "a" },
    { capabilities: vfs.VolumeCapabilities.readWrite() },
  );
  const fs = new b.VirtualFileSystem({ "/a": volume, "/b": volume });
  const budget = new Budget({}),
    cache = new DirectoryCache(fs, budget);
  try {
    assert.equal((await cache.get("/a")).index.get("x").size, 1);
    await fs.writeFile("/b/x", "abc");
    assert.equal((await cache.get("/a")).index.get("x").size, 3);
    await fs.rename("/b/x", "/b/y");
    assert.deepEqual([...(await cache.get("/a")).index.keys()], ["y"]);
    await fs.remove("/b/y");
    assert.equal((await cache.get("/a")).index.size, 0);
  } finally {
    budget.close();
  }
});
test("a guest cannot mask a failed resource limit", async () => {
  class Slow extends vfs.Volume {
    async listDir() {
      return [
        { name: "x", type: "file", size: 4 },
        { name: "y", type: "directory" },
      ];
    }
    async read() {
      assert.fail("known oversize must fail before reading");
    }
  }
  for (const [limits, message] of [
    [{ volumeEntries: 1 }, /entry limit/],
    [{ volumeOperations: 1 }, /operation limit/],
    [{ ioInflightBytes: 128 }, /in-flight/],
    [{ directoryPageEntries: 1, executionCacheBytes: 64 }, /pagination/],
    [{ ioChunkBytes: 1 }, /chunk limit/],
    [{ volumeFallbackBytes: 2 }, /fallback/],
  ]) {
    const box = live({ "/data": new Slow() }, limits, async (cfg, call) => {
      try {
        await call("list", "/data");
        await call("read", "/data/x", { offset: 0, length: 2 });
      } catch (e) {
        assert(e instanceof VolumeLimitError);
      }
    });
    await assert.rejects(execute(box), message);
  }
});
test("three sessions reading two mounts share the in-flight cap", async () => {
  let active = 0,
    peak = 0;
  class Large extends vfs.Volume {
    async listDir() {
      return [{ name: "x", type: "file", size: 2 ** 35 }];
    }
    async read() {
      assert.fail("no whole file");
    }
    async readRange(path, offset, length) {
      assert.equal(offset, 2 ** 34);
      assert.equal(length, 1024);
      peak = Math.max(peak, ++active);
      await delay(10);
      active--;
      return Buffer.alloc(length);
    }
  }
  const v = new Large();
  const check = async (cfg, call) => {
    const chunks = await Promise.all(
      ["/a/x", "/b/x"].map((path) =>
        call("read", path, { offset: 2 ** 34, length: 1024 }),
      ),
    );
    assert(
      chunks.every((x) => Buffer.from(x, "base64").equals(Buffer.alloc(1024))),
    );
  };
  await Promise.all(
    Array.from({ length: 3 }, () =>
      execute(
        live(
          { "/a": v, "/b": v },
          { ioChunkBytes: 1024, ioInflightBytes: 2048, ioConcurrency: 4 },
          check,
        ),
      ),
    ),
  );
  assert.equal(peak, 2);
});

test(
  "real FUSE spans kernel directory buffers and reads a file above the fallback limit",
  {
    skip: !process.env.BEST_TEST_FUSE,
  },
  async () => {
    const { createHash } = await import("node:crypto");
    const blob = Buffer.alloc(10 << 20);
    for (let i = 0; i < blob.length; i++) blob[i] = i % 256;
    const files = Object.fromEntries(
      Array.from({ length: 4096 }, (_, i) => [
        "a" + String(i).padStart(5, "0") + ".txt",
        "ok",
      ]),
    );
    const box = b.Sandbox.create({
      backend: b.localBackend({ volumeMode: "fuse" }),
      mounts: { "/assets": new vfs.MemoryVolume({ ...files, blob }) },
      limits: {
        directoryPageEntries: 64,
        ioChunkBytes: 65536,
        volumeFallbackBytes: 1024,
        cacheTtlMs: 10000,
      },
    });
    const session = await box.spawn();
    try {
      const result = await session.ts(
        `
import fs from "node:fs";
import { createHash } from "node:crypto";
import assert from "node:assert/strict";

const names=fs.readdirSync("assets").sort();
const expected=Array.from({ length:4096 },(_,i)=>"a"+String(i).padStart(5,"0")+".txt");
assert.deepEqual(names,[...expected,"blob"]);
console.log(createHash("sha256").update(fs.readFileSync("assets/blob")).digest("hex"));
`,
        { timeout: 40 },
      );
      assert.equal(result.exitCode, 0, result.stderr);
      assert.equal(
        result.stdout.trim(),
        createHash("sha256").update(blob).digest("hex"),
      );
    } finally {
      await session.close();
      await box.close();
    }
  },
);

test(
  "live reads respect an in-flight budget smaller than the configured chunk",
  { skip: !process.env.BEST_TEST_FUSE },
  async (t) => {
    const box = b.Sandbox.create({
      backend: b.localBackend({ volumeMode: "fuse" }),
      mounts: { "/assets": new vfs.MemoryVolume({ x: "z".repeat(65537) }) },
      limits: { ioChunkBytes: 65536, ioInflightBytes: 4096 },
    });
    t.after(() => box.close());
    await using session = await box.spawn();
    const result = await session.bash("wc -c < assets/x");
    assert.equal(result.exitCode, 0, result.stderr);
    assert.equal(result.stdout.trim(), "65537");
  },
);

test("unknown size is enriched once without reading contents", async () => {
  let stats = 0;
  class Catalog extends vfs.Volume {
    async listDir() {
      return [{ name: "x", type: "file" }];
    }
    async stat() {
      stats++;
      return { size: 0, version: "private" };
    }
    async read() {
      assert.fail("unexpected download");
    }
  }
  await execute(
    live({ "/data": new Catalog() }, {}, async (cfg, call) => {
      const page = await call("list", "/data");
      assert.deepEqual(page.entries, [{ name: "x", type: "file" }]);
      assert.equal(stats, 0);
      const details = await call("list", "/data", { details: true });
      assert.deepEqual(details.entries, [{ name: "x", type: "file", size: 0 }]);
      assert.deepEqual(await call("stat", "/data/x"), { size: 0 });
      assert.equal(stats, 1);
    }),
  );
});

test("first page, rewind and nested whole-file fallback", async () => {
  class Counter extends vfs.Volume {
    calls = 0;
    async listDir() {
      assert.fail("must stream");
    }
    async *iterDir() {
      for (let i = 0; i < 10000; i++) {
        this.calls++;
        yield { name: String(i), type: "file", size: 4 };
      }
    }
    async read(path, { maxBytes }) {
      assert.equal(maxBytes, 4);
      return Buffer.from("data");
    }
  }
  const source = new Counter();
  const mount = new vfs.CompositeVolume({
    docs: new vfs.SubVolume(source, "root"),
  });
  await execute(
    live(
      { "/assets": mount },
      { directoryPageEntries: 32, volumeFallbackBytes: 4 },
      async (cfg, call) => {
        const path = "/assets/docs",
          first = await call("list", path);
        assert.equal(first.next, 32);
        assert.equal(source.calls, 32);
        assert.deepEqual(await call("stat", path + "/2"), { size: 4 });
        assert.deepEqual(await call("list", path), first);
        assert.equal(source.calls, 32);
        assert.equal((await call("list", path, { offset: 10 })).next, 42);
        assert.equal(source.calls, 42);
        assert.equal(
          Buffer.from(
            await call("read", path + "/1", { offset: 1, length: 2 }),
            "base64",
          ).toString(),
          "at",
        );
      },
    ),
  );
});

test("concurrent details and next page reuse the cursor", async () => {
  class Slow extends vfs.Volume {
    async *iterDir() {
      for (let i = 0; i < 8; i++) {
        await delay(1);
        yield { name: String(i), type: "file" };
      }
    }
    async listDir() {
      assert.fail("unexpected eager list");
    }
    async read() {
      assert.fail("unexpected eager read");
    }
    async stat() {
      await delay(1);
      return { size: 0 };
    }
  }
  const budget = new Budget({ directoryPageEntries: 4 }),
    fs = new b.VirtualFileSystem({ "/data": new Slow() }),
    cache = new DirectoryCache(fs, budget);
  try {
    await cache.page("/data", 0, false);
    const [detail, second] = await Promise.all([
      cache.page("/data", 0, true),
      cache.page("/data", 4, false),
    ]);
    assert.equal(detail.entries[0].size, 0);
    assert.equal(second.entries[0].name, "4");
    assert.deepEqual(await cache.page("/data", 8, false), {
      entries: [],
      next: null,
    });
    cache.clear();
    await assert.rejects(cache.page("/data", 4, false), /expired/);
  } finally {
    budget.close();
  }
});

test("volumes choose staging independently of the mount name", async () => {
  class Staged extends vfs.Volume {
    get syncOnly() {
      return true;
    }
    async listDir() {
      return [];
    }
    async read() {
      throw Error("No data");
    }
  }
  class LiveMemory extends vfs.MemoryVolume {
    get syncOnly() {
      return false;
    }
  }
  await execute(
    live(
      {
        "/workspace": new LiveMemory(
          {},
          { capabilities: vfs.VolumeCapabilities.readWrite() },
        ),
        "/reports": new Staged(),
      },
      {},
      async (cfg) => {
        assert.equal(cfg.mounts.workspace.mode, "fuse");
        assert.equal(cfg.mounts.reports.mode, "sync");
      },
    ),
  );
});
