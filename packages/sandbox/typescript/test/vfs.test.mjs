import { workMounts } from "./mounts.mjs";
import assert from "node:assert/strict";
import { test } from "node:test";
import { zipSync } from "fflate";
import { Sandbox, localBackend, VirtualFileSystem, createSandboxId, validateSandboxId } from "best-sandbox";
import { OpenDALVolume, VolumeFileNotFoundError, MemoryVolume, VolumeCapabilities, VOLUME_MAX_BYTES, validateVolumePath, sha256Digest } from "best-vfs";

test("volume paths, content versions and sandbox identifiers", async () => {
  const id = createSandboxId();
  assert.match(validateSandboxId(id), /^[a-f0-9]{32}$/);
  assert.throws(() => validateSandboxId(" "));
  const path = validateVolumePath("docs/a.txt");
  assert.throws(() => validateVolumePath("../a.txt"));
  assert.equal(VOLUME_MAX_BYTES, 64 * 1024 * 1024);
  const volume = new MemoryVolume({ [path]: "abc" });
  const data = await volume.read(path, { maxBytes: VOLUME_MAX_BYTES });
  const stat = await volume.stat(path);
  assert.equal(stat.version, await sha256Digest(data));
  const shared = new Uint8Array(new SharedArrayBuffer(data.byteLength));
  shared.set(data);
  assert.equal(stat.version, await sha256Digest(shared));
  assert.equal(
    stat.version,
    "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
  );
  await assert.rejects(volume.read("missing"), VolumeFileNotFoundError);
});

test("standalone VFS grants only its visible files to a fixed session view", async () => {
  const fs = new VirtualFileSystem({}, { denyRead: ["/src/secret.ts"] });
  const src = new MemoryVolume({
    "main.ts": "console.log(42)",
    "secret.ts": "private",
  });
  fs.mount("/src", src);
  assert.throws(() => fs.mount("/src", src));
  assert.deepEqual(await fs.listDir("/src"), [
    { name: "main.ts", type: "file", size: 15 },
  ]);
  const box = Sandbox.create({
    vfs: fs,
    backend: localBackend({ volumeMode: "sync" }),
  });
  fs.mount("/late", src);
  const s = await box.spawn({ mounts: workMounts() });
  try {
    assert.deepEqual(await s.vfs.listDir("/"), [
      { name: "src", type: "directory" },
      { name: "workspace", type: "directory" },
    ]);
    assert.throws(() => s.vfs.mount("/more", src));
    await assert.rejects(s.runFile("/src/secret.ts"), /denied/);
    await assert.rejects(s.vfs.writeFile("/src/main.ts", "x"), /denied/);
    await assert.rejects(s.runFile("/workspace/main.py"), /disabled/);
    for (const path of [
      "/workspace/../main.ts",
      "/workspace/a.txt",
      "/workspace/missing.ts",
    ])
      await assert.rejects(s.runFile(path));
    assert.equal(s.instanceId, undefined);
    const r = await s.runFile("/src/main.ts");
    assert.equal(r.stdout, "42\n", r.stderr);
  } finally {
    await s.close();
    await box.close();
  }
  await assert.rejects(s.vfs.listDir("/"));
  assert.equal(await fs.readFile("/src/main.ts"), "console.log(42)");
});

test("real entry names, relative imports and staged rollback", async () => {
  const fs = new VirtualFileSystem({
    "/workspace": new MemoryVolume(
      {},
      { capabilities: VolumeCapabilities.readWrite() },
    ),
  });
  await fs.mkdir("/workspace/sub");
  await fs.writeFile("/workspace/sub/n.mts", "export const n:number=42");
  const path = "/workspace/sub/main file.ts";
  await fs.writeFile(
    path,
    'import { n } from "./n.mts"; const x: number = n; console.log(x, process.env.LABEL, import.meta.filename.endsWith("main file.ts"))',
  );
  const box = Sandbox.create({ vfs: fs, runtimes: ["ts", "bash", "js"] });
  const s = await box.spawn();
  try {
    const r = await s.runFile(path, { env: { LABEL: "ok" }, callId: "file-1" });
    assert.equal(r.exitCode, 0, r.stderr);
    assert.equal(r.stdout, "42 ok true\n");
    assert.equal(r.callId, "file-1");
    await s.vfs.writeFile(
      "/workspace/run.mjs",
      'import {writeFile} from "node:fs/promises"; await writeFile("workspace/result","42")',
    );
    assert.equal((await s.runFile("/workspace/run.mjs")).exitCode, 0);
    await s.vfs.writeFile(
      "/workspace/fail.sh",
      "echo bad > workspace/result; exit 9",
    );
    assert.equal((await s.runFile("/workspace/fail.sh")).exitCode, 9);
  } finally {
    await s.close();
    await box.close();
  }
  assert.equal(await fs.readFile("/workspace/result"), "42");
});

test("queued ZIP snapshot, explicit replacement and permission preflight", async () => {
  const box = Sandbox.create();
  const s = await box.spawn({ mounts: workMounts() });
  let zip;
  try {
    await s.vfs.mkdir("/workspace/empty");
    await s.vfs.upload("/workspace/文件", Uint8Array.of(0, 255));
    const job = s.bash("echo saved > workspace/log");
    zip = await s.snapshot("/workspace");
    assert.equal((await job).exitCode, 0);
    await s.vfs.writeFile("/workspace/extra", "keep");
    await assert.rejects(s.restore(zip, { mount: "/workspace" }), /not empty/);
    await s.restore(zip, { mount: "/workspace", replace: true });
    assert.deepEqual(await s.vfs.listDir("/workspace"), [
      { name: "empty", type: "directory" },
      { name: "log", type: "file", size: 6 },
      { name: "文件", type: "file", size: 2 },
    ]);
  } finally {
    await s.close();
  }
  const next = await box.spawn({ mounts: workMounts() });
  try {
    await next.restore(zip, { mount: "/workspace" });
    assert.equal(await next.vfs.readFile("/workspace/log"), "saved\n");
    assert.deepEqual(
      [...(await next.vfs.download("/workspace/文件"))],
      [0, 255],
    );
    assert.equal(next.instanceId, undefined);
  } finally {
    await next.close();
  }
  const locked = await box.spawn({
    mounts: workMounts(),
    permissions: { denyWrite: ["/workspace/log"] },
  });
  try {
    await assert.rejects(
      locked.restore(zip, { mount: "/workspace" }),
      /denied/,
    );
    assert.deepEqual(await locked.vfs.listDir("/workspace"), []);
  } finally {
    await locked.close();
    await box.close();
  }
});

test("invalid ZIP entries are rejected before any write", async () => {
  const box = Sandbox.create();
  const s = await box.spawn({ mounts: workMounts() });
  try {
    for (const name of ["../escape", "/input/a", "a\\b", "C:/tmp", "x/file"]) {
      const zip = zipSync({ x: Uint8Array.of(1), [name]: Uint8Array.of(2) });
      await assert.rejects(s.restore(zip, { mount: "/workspace" }));
      assert.deepEqual(await s.vfs.listDir("/workspace"), []);
    }
    await assert.rejects(
      s.restore(
        zipSync({ link: [Uint8Array.of(1), { attrs: 0xa1ff0000, os: 3 }] }),
        { mount: "/workspace" },
      ),
    );
  } finally {
    await s.close();
    await box.close();
  }
});

test("OpenDAL uses native guarded creation, stat and range reads", async () => {
  const volume = new OpenDALVolume(
    "memory",
    {},
    { capabilities: new VolumeCapabilities({ create: true, mkdir: true }) },
  );
  const fs = new VirtualFileSystem({ "/store": volume });
  await fs.mkdir("/store/src");
  await fs.writeFile("/store/src/run.ts", "console.log(42)");
  assert.deepEqual(await fs.listDir("/store"), [
    { name: "src", type: "directory" },
  ]);
  assert.deepEqual(await fs.listDir("/store/src"), [
    { name: "run.ts", type: "file", size: 15 },
  ]);
  assert.equal(
    Buffer.from(await volume.readRange("src/run.ts", 12, 8)).toString(),
    "42)",
  );
  assert.equal((await volume.readRange("src/run.ts", 20, 8)).length, 0);
  await assert.rejects(fs.download("/store/src/run.ts", 3), /limit/);
  await assert.rejects(
    fs.writeFile("/store/src/run.ts", "replace"),
    /conflict/,
  );
  await assert.rejects(fs.readFile("/store/missing"), VolumeFileNotFoundError);
  assert.throws(
    () =>
      new OpenDALVolume(
        "memory",
        {},
        { capabilities: new VolumeCapabilities({ write: true }) },
      ),
    /Unsupported/,
  );
  const box = Sandbox.create({
    vfs: fs,
    backend: localBackend({ volumeMode: "sync" }),
  });
  const s = await box.spawn();
  try {
    assert.equal((await s.runFile("/store/src/run.ts")).stdout, "42\n");
  } finally {
    await s.close();
    await box.close();
  }
});

test("mount mappings are copied and layers never shadow", async () => {
  const shared = new MemoryVolume({ rate: "6" });
  const mounts = { "/catalog": shared };
  const fs = new VirtualFileSystem(mounts);
  const box = Sandbox.create({ mounts });
  mounts["/catalog"] = new MemoryVolume({ rate: "99" });
  assert.equal(await fs.readFile("/catalog/rate"), "6");
  assert.throws(() => Sandbox.create({ vfs: fs, mounts }), /Duplicate/);
  await assert.rejects(box.spawn({ mounts }), /Duplicate/);
  await assert.rejects(box.spawn({ vfs: fs }), /Duplicate/);
  const workspace = new MemoryVolume(
    {},
    { capabilities: VolumeCapabilities.readWrite() },
  );
  const extra = { "/workspace": workspace };
  const order = new VirtualFileSystem({
    "/order": new MemoryVolume({ count: "7" }),
  });
  const s = await box.spawn({ vfs: order, mounts: extra });
  try {
    delete extra["/workspace"];
    assert.deepEqual(s.inspect().mounts, ["/catalog", "/order", "/workspace"]);
    assert.equal(await s.vfs.readFile("/catalog/rate"), "6");
    assert.equal(await s.vfs.readFile("/order/count"), "7");
    await s.vfs.writeFile("/workspace/out", "42");
    assert.equal(
      new TextDecoder().decode(await workspace.read("out", { maxBytes: 2 })),
      "42",
    );
    assert.equal(s.instanceId, undefined);
  } finally {
    await s.close();
  }
  const next = await box.spawn();
  try {
    assert.deepEqual(await next.vfs.listDir("/"), [
      { name: "catalog", type: "directory" },
    ]);
    await assert.rejects(next.vfs.listDir("/workspace"));
  } finally {
    await next.close();
    await box.close();
  }
});

test("all entry points require a valid path-to-volume mapping", async () => {
  const box = Sandbox.create();
  const src = new MemoryVolume();
  for (const mounts of [
    [],
    new Map(),
    { "/input": {} },
    { [Symbol()]: src },
    ...["input", "/", "/etc", "/Upper", "/input/child", "/a\n"].map((k) => ({
      [k]: src,
    })),
  ]) {
    assert.throws(() => new VirtualFileSystem(mounts));
    assert.throws(() => Sandbox.create({ mounts }));
    await assert.rejects(box.spawn({ mounts }));
  }
  assert.deepEqual(box.list(), []);
  await box.close();
});

test("defaults are snapshots without freezing caller-owned arrays", async (t) => {
  const paths = ["/workspace/private"];
  const commands = [];
  const box = Sandbox.create({ permissions: { denyWrite: paths }, commands });
  t.after(() => box.close());
  paths.length = 0;
  commands.push(null);
  const s = await box.spawn({ mounts: workMounts() });
  await assert.rejects(
    s.vfs.writeFile("/workspace/private", "no"),
    /Write denied/,
  );
  assert.throws(
    () => Sandbox.create({ permissions: { deny_write: [] } }),
    /Unknown option/,
  );
});
