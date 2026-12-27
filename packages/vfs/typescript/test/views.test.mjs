import { test } from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { zipSync } from "fflate";
import * as b from "../dist/index.mjs";

const rw = { capabilities: b.VolumeCapabilities.readWrite() };
const text = async (p) => Buffer.from(await p).toString();
async function temp(t) {
  const dir = await mkdtemp(join(tmpdir(), "vfs-views-"));
  t.after(() => rm(dir, { recursive: true, force: true }));
  return dir;
}
test("a read-only projection reveals only named files and generates once", async (t) => {
  const dir = await temp(t);
  let calls = 0;
  const raw = new b.MemoryVolume({ "reports/a/file": "ok", private: "no" }, rw);
  const gen = new b.GeneratedVolume(
    {
      result: async () => {
        calls++;
        return "报告";
      },
      large: () => "x",
    },
    6,
  );
  const mount = new b.CompositeVolume({
    scope: new b.SubVolume(raw, "reports"),
    selected: new b.ManifestVolume({ "report/today": [gen, "result"] }),
  });
  const fs = new b.VirtualFileSystem();
  fs.mount("/assets", mount);
  assert.deepEqual(
    (await fs.listDir("/assets/selected/report")).map((x) => x.name),
    ["today"],
  );
  assert.equal(calls, 0);
  assert.equal(await fs.readFile("/assets/scope/a/file"), "ok");
  assert.deepEqual(
    await Promise.all(
      Array.from({ length: 5 }, () =>
        fs.readFile("/assets/selected/report/today"),
      ),
    ),
    Array(5).fill("报告"),
  );
  assert.equal(calls, 1);
  await assert.rejects(gen.read("large"));
  await assert.rejects(gen.read("result", { maxBytes: 2 }));
  await assert.rejects(
    mount.read("selected/result"),
    b.VolumeFileNotFoundError,
  );
  await assert.rejects(fs.writeFile("/assets/scope/a/file", "no"));
  await assert.rejects(mount.read("scope/../private"));
  assert.throws(
    () =>
      new b.ManifestVolume({
        p: [
          new b.MemoryVolume(
            {},
            { capabilities: new b.VolumeCapabilities({ read: false }) },
          ),
          "x",
        ],
      }),
  );
  assert.throws(
    () => new b.GeneratedVolume({ "a/b/c": () => 1, "a/b": () => 2 }),
  );
  assert.throws(() => new b.CompositeVolume({ "a/b": raw }));
});
test("overlay isolates edits, deletion and concurrent revisions", async () => {
  const base = new b.MemoryVolume({ "d/f": "lower", "d/untouched": "ok" });
  const vol = new b.OverlayVolume(base, 405);
  const { version } = await vol.stat("d/f");
  const results = await Promise.allSettled(
    [0, 1].map(() => vol.commit("d/f", Buffer.from("new"), { version })),
  );
  assert.equal(results.filter((x) => x.status === "fulfilled").length, 1);
  assert.equal(await text(vol.readRange("d/f", 1, 2)), "ew");
  const create = { version: null };
  await assert.rejects(vol.commit("d", Buffer.alloc(0), create));
  await vol.unlink("d/f");
  assert.deepEqual(
    (await vol.listDir("d")).map((x) => x.name),
    ["untouched"],
  );
  await assert.rejects(vol.read("d/f"));
  await vol.commit("d/f", Buffer.from("over"), create);
  await vol.commit("d/g", Buffer.from("extra"), create);
  await assert.rejects(vol.commit("d/h", Buffer.alloc(0), create));
  assert.equal(await text(base.read("d/f")), "lower");
  assert.equal(await text(vol.read("d/f")), "over");
});
test("overlay edits existing files over a versionless read-only DirectoryVolume", async (t) => {
  const dir = await temp(t);
  await writeFile(join(dir, "note.txt"), "lower-disk");
  const base = new b.DirectoryVolume(dir);
  assert.equal((await base.stat("note.txt")).version, undefined);
  const vol = new b.OverlayVolume(base);
  const stat = await vol.stat("note.txt");
  assert.ok(stat.version);
  await vol.commit("note.txt", Buffer.from("upper-edit"), {
    version: stat.version,
  });
  assert.equal(await text(vol.read("note.txt")), "upper-edit");
  assert.equal(await text(base.read("note.txt")), "lower-disk");
});
test("read-only ZIP and Git commit", async (t) => {
  const archive = (path) =>
    new b.ArchiveVolume(
      zipSync({ [path]: Buffer.from("123"), "empty/": new Uint8Array() }),
    );
  const vol = archive("a/b/c");
  assert.equal(await text(vol.readRange("a/b/c", 1, 3)), "23");
  assert.deepEqual(await vol.listDir("empty"), []);
  await assert.rejects(archive("../secret").listDir(""));
  await assert.rejects(vol.read("a/b/c", { maxBytes: 2 }));
  const dir = await temp(t);
  const git = (...args) =>
    execFileSync("git", ["-C", dir, ...args])
      .toString()
      .trim();
  git("init", "-q");
  await writeFile(join(dir, "a"), "frozen");
  git("add", "a");
  git(
    "-c",
    "user.name=Test",
    "-c",
    "user.email=test@example.com",
    "-c",
    "commit.gpgSign=false",
    "commit",
    "-qm",
    "initial",
  );
  const id = git("rev-parse", "HEAD");
  await writeFile(join(dir, "a"), "dirty");
  const repo = new b.GitVolume(dir, id);
  assert.equal(await text(repo.read("a")), "frozen");
  await assert.rejects(repo.read("a", { maxBytes: 2 }));
  assert.throws(() => new b.GitVolume(dir, "HEAD"));
});
test("SQLite separates namespaces, verifies writes and detects changes between pages", async (t) => {
  const path = join(await temp(t), "files.db");
  const db = new b.DatabaseVolume(path, "one", rw),
    other = new b.DatabaseVolume(path, "two", rw);
  const create = { version: null };
  await db.mkdir("logs");
  const token = await db.commit("logs/a", Buffer.from("abcdef"), create);
  const r = new b.DatabaseVolume(path, "one");
  assert.equal(await text(r.readRange("logs/a", 1, 3)), "bcd");
  assert.equal((await r.stat("logs/a")).version, token);
  await assert.rejects(r.unlink("logs/a"));
  await assert.rejects(r.read("logs/a", { maxBytes: 4 }));
  const results = await Promise.allSettled(
    [0, 1].map(() =>
      db.commit("logs/a", Buffer.from("new"), { version: token }),
    ),
  );
  assert.equal(results.filter((x) => x.status === "fulfilled").length, 1);
  assert.deepEqual(await other.listDir(""), []);
  await assert.rejects(db.rmdir("logs"));
  await db.rename("logs/a", "a");
  await db.rmdir("logs");
  await db.unlink("a");
  for (let i = 0; i < 129; i++)
    await db.commit(String(i), new Uint8Array(), create);
  assert.equal((await db.listDir("")).length, 129);
  assert.equal((await db.read("0")).length, 0);
  const v = await db.commit("0", Buffer.from("x"), {
    version: (await db.stat("0")).version,
  });
  await db.commit("0", new Uint8Array(), { version: v });
  assert.equal((await db.stat("0")).isDir, false);
  assert.equal((await db.read("0")).length, 0);
  const cursor = db.iterDir("");
  for (let i = 0; i < 128; i++) await cursor.next();
  await db.unlink("0");
  await assert.rejects(cursor.next(), /changed/);
});

test("ZIP listing does not inflate unrelated files, partial reads check full CRC", async () => {
  const bytes = Buffer.from(
    zipSync(
      { good: Buffer.from("hello"), bad: Buffer.from("damaged") },
      { level: 0 },
    ),
  );
  bytes[bytes.indexOf("damaged") + 6] ^= 1;
  const vol = new b.ArchiveVolume(bytes);
  assert.equal((await vol.stat("bad")).size, 7);
  assert.equal(await text(vol.readRange("good", 1, 2)), "el");
  await assert.rejects(vol.readRange("bad", 0, 1));
});

test("SQLite lock waits leave the event loop and a second database available", async (t) => {
  const { DatabaseSync } = await import("node:sqlite");
  const path = await temp(t);
  const a = join(path, "a.sqlite"),
    db = new b.DatabaseVolume(a, "a", rw);
  await db.mkdir("first");
  const lock = new DatabaseSync(a);
  lock.exec("BEGIN IMMEDIATE");
  try {
    const pending = db.mkdir("second");
    const independent = new b.DatabaseVolume(join(path, "b.sqlite"), "b", rw);
    await Promise.all([
      pending,
      (async () => {
        await independent.mkdir("other");
        await new Promise((resolve) => setTimeout(resolve, 30));
        lock.exec("ROLLBACK");
      })(),
    ]);
    assert.deepEqual(
      (await db.listDir("")).map((e) => e.name),
      ["first", "second"],
    );
  } finally {
    lock.close();
  }
});

test("the SQLite queue is shared across namespaces and recovers after saturation", async (t) => {
  const file = join(await temp(t), "queue.sqlite");
  const first = new b.DatabaseVolume(file, "first", rw);
  const second = new b.DatabaseVolume(file, "second", rw);
  await first.mkdir("data");
  const pending = Array.from({ length: 257 }, () => first.stat("data"));
  await assert.rejects(second.mkdir("overflow"), /queue limit/);
  assert.ok((await Promise.all(pending)).every((item) => item.isDir));
  await second.mkdir("accepted");
  assert.deepEqual(
    (await second.listDir("")).map((item) => item.name),
    ["accepted"],
  );
});
