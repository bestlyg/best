import { test } from "node:test";
import assert from "node:assert/strict";
import { readFile, mkdtemp, rm, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { tmpdir } from "node:os";
import { zipSync } from "fflate";
import * as b from "../dist/index.mjs";

const sample = JSON.parse(
  await readFile(
    new URL("../../contracts/union.json", import.meta.url),
    "utf8",
  ),
);
const rw = { capabilities: b.VolumeCapabilities.readWrite() };
const layers = () =>
  Object.fromEntries(
    Object.entries(sample.sources).map(([name, files]) => [
      name,
      new b.MemoryVolume(files, rw),
    ]),
  );
const bytes = (s) => new TextEncoder().encode(s);
const text = (data) => new TextDecoder().decode(data);

test("explicit mounts and deny paths", async () => {
  const vol = new b.MemoryVolume(
    { a: "yes", "hidden/file": "secret", hidden2: "ok" },
    rw,
  );
  const denyRead = ["/tmp/hidden"];
  const fs = new b.VirtualFileSystem({}, { denyRead, denyWrite: ["/tmp/a"] });
  denyRead.length = 0;
  assert.deepEqual(await fs.listDir("/"), []);
  fs.mount("/tmp", vol);
  assert.deepEqual(
    (await fs.listDir("/tmp")).map((e) => e.name),
    ["a", "hidden2"],
  );
  for (const p of ["/tmp", "bad", "/", "/a/b", "/.."])
    assert.throws(() => fs.mount(p, vol));
  await assert.rejects(fs.writeFile("/tmp/a", "x"));
  await assert.rejects(fs.readFile("/tmp/hidden/file"));
  await assert.rejects(fs.rename("/tmp/hidden2", "/tmp/hidden/file"));
  assert.equal(await fs.readFile("/tmp/a"), "yes");
  fs.unmount("/tmp");
  await assert.rejects(fs.stat("/tmp"));
  assert.equal(text(await vol.read("a")), "yes");
});
for (const c of sample.priority)
  test("union contract " + c.policy, async () => {
    const vol = new b.UnionVolume(layers(), { conflict: c.policy });
    const fs = new b.VirtualFileSystem(
      { "/data": vol },
      { denyRead: ["/data/root"] },
    );
    assert.deepEqual((await fs.find("/")).sort(), sample.visible);
    assert.deepEqual(
      (await fs.listDir("/data/docs/api")).map((e) => e.name),
      ["a.md", "b.md"],
    );
    assert.equal(await fs.readFile("/data/docs/common.md"), c.value);
    assert.deepEqual(await vol.origins("docs/common.md"), c.origins);
    assert.equal(text(await fs.readRange("/data/docs/api/b.md", 0, 3)), "世");
    assert.equal((await fs.stat("/data/docs/api")).isDir, true);
    for (const p of [...sample.forbidden, ...sample.invalid])
      await assert.rejects(fs.download(p));
    await assert.rejects(fs.writeFile("/data/file", "x"));
    await assert.rejects(fs.find("/", "**/*", undefined, 1));
  });
test("union conflicts and scan budget", async () => {
  const merged = new b.UnionVolume(layers());
  await assert.rejects(merged.listDir("docs"), /conflict/);
  await assert.rejects(merged.read("docs/common.md"), /conflict/);
  assert.equal(text(await merged.read("docs/api/a.md")), "hello");
  const mix = new b.UnionVolume(
    {
      a: new b.MemoryVolume({ "p/q": "a" }),
      b: new b.MemoryVolume({ p: "b" }),
    },
    { conflict: "first" },
  );
  await assert.rejects(mix.read("p/q"), /conflict/);
  await assert.rejects(
    new b.UnionVolume(layers(), { maxEntries: 1 }).listDir(""),
    /limit/,
  );
  assert.throws(
    () => new b.UnionVolume({ x: new b.MemoryVolume() }, { writeTarget: "x" }),
  );
  assert.throws(() => new b.UnionVolume(layers(), { writeTarget: "absent" }));
});
test("explicit target, stale version and shadowed deletes", async () => {
  const src = layers();
  const fs = new b.VirtualFileSystem({
    "/docs": new b.UnionVolume(src, { writeTarget: "local", conflict: "last" }),
  });
  await fs.mkdir("/docs/new");
  const path = "/docs/new/file";
  const version = await fs.writeFile(path, "v1", { exclusive: true });
  assert.equal(text(await src.local.read("new/file")), "v1");
  assert.equal((await fs.stat(path)).version, version);
  const result = await Promise.allSettled(
    ["a", "b"].map((s) => fs.commit(path, bytes(s), { version })),
  );
  assert.equal(result.filter((x) => x.status === "rejected").length, 1);
  await assert.rejects(fs.writeFile("/docs/root", "changed"));
  await assert.rejects(fs.remove("/docs/docs/common.md"));
  await assert.rejects(
    fs.writeFile("/docs/root", "changed", { exclusive: true }),
  );
  await fs.remove(path);
  await fs.remove("/docs/new", true);
  assert.equal(text(await src.base.read("root")), "zero");
});
test("bounded, isolated cache and complete listings", async () => {
  const base = new b.MemoryVolume({ a: "a", b: "b" }, rw);
  const cache = new b.CachedVolume(base, { maxBytes: 150 });
  const data = await cache.read("a");
  data[0] = 0;
  await base.commit("a", bytes("z"), {
    version: (await base.stat("a")).version,
  });
  assert.equal(text(await cache.read("a")), "a");
  await assert.rejects(cache.read("a", { maxBytes: 0 }));
  await cache.read("b");
  assert.equal(text(await cache.read("a")), "z");
  assert.ok(cache.cachedBytes > 0 && cache.cachedBytes <= 150);
  cache.invalidate();
  assert.equal(cache.cachedBytes, 0);
  const listing = new b.CachedVolume(base, { ttlMs: 5 });
  for await (const entry of listing.iterDir("")) {
    assert.ok(entry);
    break;
  }
  assert.equal((await listing.listDir("")).length, 2);
  await base.unlink("b");
  await new Promise((resolve) => setTimeout(resolve, 20));
  assert.equal((await listing.listDir("")).length, 1);
});
test("directory, snapshots and invalid archives", async (t) => {
  const dir = await mkdtemp(join(tmpdir(), "best-vfs-"));
  t.after(() => rm(dir, { force: true, recursive: true }));
  const fs = new b.VirtualFileSystem(
    {
      "/local": new b.DirectoryVolume(dir, rw),
      "/out": new b.MemoryVolume({}, rw),
    },
    { denyRead: ["/local/private"] },
  );
  await writeFile(join(dir, "private"), "hidden");
  await fs.mkdir("/local/f");
  await fs.writeFile("/local/f/文", "hello");
  await fs.rename("/local/f/文", "/local/f/file");
  const archive = await fs.snapshot("/local");
  await fs.restore(archive, { mount: "/out" });
  assert.equal(await fs.readFile("/out/f/file"), "hello");
  await assert.rejects(fs.restore(archive, { mount: "/out" }));
  assert.deepEqual(await fs.find("/out"), ["/out/f/file"]);
  await assert.rejects(
    fs.restore(zipSync({ ok: bytes("a"), "../escape": bytes("b") }), {
      mount: "/out",
      replace: true,
    }),
  );
  assert.equal(await fs.readFile("/out/f/file"), "hello");
});
test("bounded nested fallback and streaming", async () => {
  class Source extends b.Volume {
    async listDir() {
      throw Error("Must stream");
    }
    async *iterDir() {
      for (let i = 0; i < 100000; i++) yield { name: String(i), type: "file" };
    }
    async read(path, { maxBytes }) {
      assert.equal(maxBytes, 8 << 20);
      return bytes("abcdef");
    }
  }
  const fs = new b.VirtualFileSystem({
    "/z": new b.CompositeVolume({ a: new Source() }),
  });
  await assert.rejects(fs.listDir("/z/a", 4), /limit/);
  assert.equal(text(await fs.readRange("/z/a/1", 1, 2)), "bc");
});
test("stream, glob, directory metadata and direct capabilities", async (t) => {
  const base = new b.MemoryVolume({
    "folder/📄.md": "00123",
    "one.md": "1",
    "folder/sub/two.md": "2",
    other: "3",
  });
  await assert.rejects(
    base.commit("created", bytes("data"), { version: null }),
  );
  const vol = new b.CompositeVolume({
    tree: base,
    files: new b.ManifestVolume({ "d/n": [base, "one.md"] }),
  });
  const dir = await mkdtemp(join(tmpdir(), "best-vfs-"));
  t.after(() => rm(dir, { force: true, recursive: true }));
  const fs = new b.VirtualFileSystem({
    "/a": vol,
    "/b": new b.DirectoryVolume(dir, rw),
  });
  for (const path of ["/a/tree", "/a/tree/folder", "/a/files/d"])
    assert.equal((await fs.stat(path)).isDir, true);
  assert.deepEqual(await fs.find("/a/tree", "*.md"), ["/a/tree/one.md"]);
  assert.deepEqual(await fs.find("/a/tree", "**/?.md"), [
    "/a/tree/folder/📄.md",
  ]);
  assert.equal((await fs.find("/a/tree", "**/*.md")).length, 3);
  const result = [];
  for await (const data of fs.iterBytes("/a/tree/folder/📄.md", 2))
    result.push(text(data));
  assert.deepEqual(result, ["00", "12", "3"]);
  const version = await fs.writeFile("/b/a", "old");
  assert.equal((await fs.stat("/b/a")).version, version);
  await fs.commit("/b/a", bytes("new"), { version });
  await assert.rejects(fs.commit("/b/a", bytes("stale"), { version }));
});
test("symlink and restore preflight", async (t) => {
  const { symlink, readdir } = await import("node:fs/promises");
  const dir = await mkdtemp(join(tmpdir(), "best-vfs-"));
  t.after(() => rm(dir, { force: true, recursive: true }));
  const source = new b.VirtualFileSystem({
    "/a": new b.MemoryVolume({ ok: "yes", z: "no" }),
  });
  const fs = new b.VirtualFileSystem(
    { "/b": new b.DirectoryVolume(dir, rw) },
    { denyWrite: ["/b/z"] },
  );
  await assert.rejects(
    fs.restore(await source.snapshot("/a"), { mount: "/b" }),
  );
  assert.deepEqual(await readdir(dir), []);
  await writeFile(join(dir, "file"), "source");
  await symlink(join(dir, "file"), join(dir, "link"));
  await assert.rejects(fs.readFile("/b/link"));
  await assert.rejects(fs.writeFile("/b/link", "changed"));
  assert.equal(await readFile(join(dir, "file"), "utf8"), "source");
});

test("a read stream stops when its mount binding changes", async () => {
  const volume = new b.MemoryVolume({ a: "abc" });
  const fs = new b.VirtualFileSystem({ "/work": volume });
  const stream = fs.iterBytes("/work/a", 1)[Symbol.asyncIterator]();
  assert.equal(text((await stream.next()).value), "a");
  fs.mount("/other", new b.MemoryVolume());
  assert.equal(text((await stream.next()).value), "b");
  fs.unmount("/work");
  fs.mount("/work", volume);
  await assert.rejects(stream.next(), /Mount changed/);
});

test("ZIP replacement honors an independent delete capability", async () => {
  const fs = new b.VirtualFileSystem({
    "/empty": new b.MemoryVolume(),
    "/work": new b.MemoryVolume(
      { a: "remove" },
      {
        capabilities: new b.VolumeCapabilities({ delete: true }),
      },
    ),
  });
  await fs.restore(await fs.snapshot("/empty"), {
    mount: "/work",
    replace: true,
  });
  assert.deepEqual(await fs.listDir("/work"), []);
});

test("failed write and failed verification stop retries", async () => {
  class UncertainVolume extends b.MemoryVolume {
    attempts = 0;
    async commit() {
      this.attempts++;
      throw Error("lost response");
    }
    async stat() {
      throw Error("cannot verify");
    }
  }
  const volume = new UncertainVolume(
    {},
    { capabilities: b.VolumeCapabilities.readWrite() },
  );
  const fs = new b.VirtualFileSystem({ "/work": volume });
  const checkpoint = new Map(),
    original = new Map([["work", { tree: {}, versions: new Map() }]]);
  for (let i = 0; i < 2; i++)
    await assert.rejects(
      fs.applyDiff({ work: { a: "eA==" } }, original, { checkpoint }),
      /Commit outcome unknown: \/work\/a/,
    );
  assert.equal(volume.attempts, 1);
  assert.deepEqual(checkpoint.get("/work/a"), { op: "unknown" });
});
