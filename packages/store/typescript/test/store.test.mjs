import assert from "node:assert/strict";
import test from "node:test";
import { createHash } from "node:crypto";
import { mkdtemp, readFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { BestStore, DiskBlobs, StoreConflict } from "best-store";
import { VersionedVolume } from "best-store/vfs";
import { split } from "../dist/objects.mjs";
import { CompositeVolume } from "best-vfs";
import {
  DirectoryVolume,
  DockerSandboxBackend,
  Sandbox,
  WorkspaceHistory,
} from "best-sandbox";
import { VolumeMemoryFileStore } from "best-memory";

test("portable CDC, deltas, range reads and incremental replication", async (t) => {
  const f = JSON.parse(
    await readFile(new URL("../../contracts/v1.json", import.meta.url)),
  );
  const data = Buffer.concat(
    Array.from({ length: 6000 }, (_, i) =>
      createHash("sha256").update(String(i)).digest(),
    ),
  );
  assert.deepEqual(
    [...split(data)].map((x) => x.length),
    f.chunks,
  );
  const s = await BestStore.open(),
    dest = await BestStore.open();
  t.after(async () => {
    await s.close();
    await dest.close();
  });
  assert.equal(await s.head(), f.initial);
  const base = await s.commit(
    "main",
    f.initial,
    { "🤖/a": data, "目录/\ue000": "书", "目录/𐀀": "📚", empty: "" },
    "初稿",
  );
  assert.equal(base, f.base);
  const first = await s.syncTo(dest, base, "main", f.initial);
  const copy = Buffer.from(data);
  copy[0] = 33;
  const next = await s.commit("main", base, { "🤖/a": copy }, "edit");
  assert.equal(next, f.changed);
  assert.equal((await s.stats()).deltas, 1);
  assert.deepEqual(
    await s.read(next, "🤖/a", 15420, 40),
    copy.subarray(15420, 15460),
  );
  assert.ok((await s.syncTo(dest, next, "main", base)) < first);
  assert.equal(await s.syncTo(dest, next, "main", next), 0);
  assert.deepEqual(await dest.read(next, "🤖/a"), copy);
  await assert.rejects(s.syncTo(dest, base, "main", next), StoreConflict);
  await s.gc();
  assert.deepEqual(await s.read(base, "🤖/a"), data);
});

test("two SQLite connections, disjoint edits, conflict rollback, pins and branch cleanup", async (t) => {
  const dir = await mkdtemp(join(tmpdir(), "best-store-"));
  const opts = {
    path: join(dir, "db"),
    blobs: new DiskBlobs(join(dir, "blobs")),
  };
  const s = await BestStore.open(opts),
    peer = await BestStore.open(opts);
  t.after(async () => {
    await s.close();
    await peer.close();
    await rm(dir, { recursive: true, force: true });
  });
  const root = await s.head();
  const writers = await Promise.allSettled([
    s.commit("main", root, { a: "x" }),
    peer.commit("main", root, { a: "y" }),
  ]);
  assert.equal(
    writers.filter((r) => r.reason instanceof StoreConflict).length,
    1,
  );
  const base = await s.head();
  await s.fork("test", base);
  const ours = await s.commit("main", base, { a: null, "d/one": "1" });
  const theirs = await peer.commit("test", base, { a: "z", "d/two": "2" });
  const stats = await s.stats();
  await assert.rejects(
    s.merge("main", ours, theirs),
    (err) => err instanceof StoreConflict && err.paths.join() === "a",
  );
  assert.deepEqual(await s.stats(), stats);
  assert.equal(await s.head(), ours);
  const tip = await s.merge("main", ours, theirs, { a: "theirs" });
  assert.deepEqual((await s.describe(tip)).parents, [ours, theirs]);
  assert.deepEqual(await s.diff(ours, tip), {
    added: ["a", "d/two"],
    removed: [],
    changed: [],
  });
  assert.equal(await s.merge("test", theirs, tip), tip);
  await s.gc();
  const abandoned = await s.commit("test", tip, { extra: "orphan" });
  await s.pin("p", abandoned);
  await s.deleteBranch("test", abandoned);
  assert.equal(await s.gc(), 0);
  await s.unpin("p", abandoned);
  assert.equal(await s.gc(), 4);
  await assert.rejects(s.describe(abandoned));
  await assert.rejects(s.commit("main", tip, { 0: "ok", "a/../evil": "fail" }));
  assert.equal(await s.head(), tip);
});

test("history restores a session, body volume is create-only and kept out of the workspace", async (t) => {
  const s = await BestStore.open(),
    base = await s.head();
  t.after(() => s.close());
  for (const branch of ["history", "memory"]) await s.fork(branch, base);
  const v = new VersionedVolume(s, { writable: true });
  const box = Sandbox.create({ mounts: { "/work": v } });
  const session = await box.spawn();
  try {
    await session.vfs.writeFile("/work/file", "before");
    const fixed = new VersionedVolume(s, { version: await s.head() });
    const history = new WorkspaceHistory(
      new VersionedVolume(s, { branch: "history", createOnly: true }),
    );
    const checkpoint = await history.capture(session, "/work");
    await session.vfs.writeFile("/work/file", "after");
    assert.equal((await fixed.read("file")).toString(), "before");
    await assert.rejects(fixed.unlink("file"), /denied/);
    await history.restore(session, checkpoint, {
      mount: "/work",
      replace: true,
    });
    assert.equal(await session.vfs.readFile("/work/file"), "before");
    const memory = new VersionedVolume(s, {
      branch: "memory",
      createOnly: true,
    });
    const files = new VolumeMemoryFileStore(memory);
    const pair = await files.putImmutable("hidden");
    assert.deepEqual(await files.putImmutable("hidden"), pair);
    assert.equal(await files.read(...pair), "hidden");
    await assert.rejects(memory.unlink(pair[0]), /denied/);
    await assert.rejects(v.read(pair[0]));
    await v.mkdir("empty");
    await v.rename("file", "empty/name");
    await assert.rejects(v.rmdir("empty"));
    await assert.rejects(v.unlinkIfVersion("empty/name", "stale"));
    await v.unlink("empty/name");
    await v.rmdir("empty");
  } finally {
    await session.close();
    await box.close();
  }
});

test("a bind cannot expose storage behind a composite versioned volume", async (t) => {
  const dir = await mkdtemp(join(tmpdir(), "best-store-bind-"));
  try {
    for (const options of [
      { path: join(dir, "local.db") },
      { blobs: new DiskBlobs(join(dir, "blocks")) },
    ]) {
      const store = await BestStore.open(options);
      const box = Sandbox.create({
        backend: new DockerSandboxBackend("unused"),
        mounts: {
          "/raw": new DirectoryVolume(dir, { mode: "bind" }),
          "/version": new CompositeVolume({
            nested: new VersionedVolume(store),
          }),
        },
      });
      try {
        await assert.rejects(box.spawn(), /Overlapping/);
      } finally {
        await box.close();
        await store.close();
      }
    }
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});

test("a large batch shares all identical files and stores one final directory tree", async (t) => {
  const s = await BestStore.open();
  t.after(() => s.close());
  const files = Object.fromEntries(
    Array.from({ length: 1000 }, (_, i) => ["reports/" + i, "shared"]),
  );
  const tip = await s.commit("main", await s.head(), files);
  assert.equal((await s.stats()).objects, 7);
  assert.equal((await s.list(tip, "reports")).length, 1000);
  assert.equal(await s.gc(), 0);
  const saved = await s.stats();
  await assert.rejects(s.commit("main", tip, { a: "partial", z: null }));
  assert.deepEqual(await s.stats(), saved);
  assert.equal(await s.head(), tip);
});
