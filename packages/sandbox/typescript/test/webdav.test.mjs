import { workMounts } from "./mounts.mjs";
import { test } from "node:test";
import { strict as assert } from "node:assert";
import { createServer } from "node:http";
import { once } from "node:events";
import { fileURLToPath } from "node:url";
import * as b from "best-sandbox";
import * as vfs from "best-vfs";

test("macOS defaults to WebDAV and other backends reject it", async () => {
  const config = await b.SandboxConfig.fromFile(
    fileURLToPath(new URL("../../contracts/macos.toml", import.meta.url)),
  );
  assert.equal((await config.backend()).volumeMode, "webdav");
  assert.equal(new b.MacOSSandboxBackend().volumeMode, "webdav");
  if (process.platform === "darwin") {
    assert.equal(b.localBackend().volumeMode, "webdav");
    assert.equal(
      (await new b.SandboxConfig({ backend: { type: "local" } }).backend())
        .volumeMode,
      "webdav",
    );
  } else assert.throws(() => b.localBackend({ volumeMode: "webdav" }));
  for (const mode of ["sync", "fuse", "webdav"])
    assert.equal(
      new b.MacOSSandboxBackend({ volumeMode: mode }).volumeMode,
      mode,
    );
  for (const Backend of [b.LinuxSandboxBackend, b.WSLBackend, b.WinFspBackend])
    assert.throws(() => new Backend({ volumeMode: "webdav" }));
});

const mac = { skip: process.platform !== "darwin" };
test(
  "WebDAV or ProjFS reads selected HTTP files and runs a TypeScript entry from a second mount",
  {
    skip:
      process.platform !== "darwin" &&
      !(process.platform === "win32" && process.env.BEST_TEST_PROJFS),
  },
  async () => {
    const requests = [];
    const server = createServer((req, res) => {
      requests.push([req.method, req.url, req.headers.authorization]);
      res.writeHead(200, { "Content-Length": "2" });
      res.end("42");
    });
    server.listen(0, "127.0.0.1");
    await once(server, "listening");
    const url = "http://127.0.0.1:" + server.address().port;
    const box = b.Sandbox.create({
      backend:
        process.platform === "win32"
          ? new b.ProjFSBackend()
          : new b.MacOSSandboxBackend(),
      mounts: {
        "/assets": new vfs.HttpVolume(
          { "a & 字.txt": url + "/a", unused: url + "/unused" },
          { headers: { Authorization: "Bearer demo" } },
        ),
        "/scripts": new vfs.MemoryVolume({
          "run.mts": `
import {readFileSync,readdirSync,statSync,writeFileSync} from "node:fs";
if(statSync("assets/unused").size!==2) throw Error("stat failed");
const files: string[]=readdirSync('assets');
if(files.length!==2 || statSync("assets/a & 字.txt").size!==2) throw Error('bad listing');
writeFileSync('workspace/out',readFileSync('assets/a & 字.txt'));
`,
        }),
      },
    });
    try {
      const s = await box.spawn({ mounts: workMounts() });
      try {
        const r = await s.runFile("/scripts/run.mts");
        assert.equal(r.exitCode, 0, r.stderr);
        assert.equal(await s.vfs.readFile("/workspace/out"), "42");
        assert.deepEqual(
          requests.filter(([method]) => method === "GET"),
          [["GET", "/a", "Bearer demo"]],
        );
      } finally {
        await s.close();
      }
    } finally {
      await box.close();
      server.close();
      server.closeAllConnections();
    }
  },
);

test(
  "WebDAV reads empty files, preserves sync writes and cleans up on timeout",
  mac,
  async () => {
    const box = b.Sandbox.create({
      mounts: {
        "/input": new vfs.MemoryVolume({ empty: "", "nested/file": "42" }),
        "/output": new vfs.MemoryVolume(
          {},
          { capabilities: vfs.VolumeCapabilities.readWrite() },
        ),
      },
    });
    const s = await box.spawn();
    try {
      const result = await s.bash(
        "test -f input/empty && test ! -s input/empty && cat input/nested/file > output/report",
      );
      assert.equal(result.exitCode, 0, result.stderr);
      assert.equal(await s.vfs.readFile("/output/report"), "42");
      const failure = await s.bash("echo failed > output/report; sleep 20", {
        timeout: 2,
      });
      assert.equal(failure.timedOut, true);
      assert.equal(await s.vfs.readFile("/output/report"), "42");
      assert.equal((await s.bash("cat input/nested/file")).stdout, "42");
    } finally {
      await s.close();
      await box.close();
    }
  },
);

test(
  "WebDAV projects only the selected generated file",
  { skip: process.platform !== "darwin" },
  async (t) => {
    const calls = [];
    const generate = (key) => {
      calls.push(key);
      return key;
    };
    const gen = new vfs.GeneratedVolume({
      foo: () => generate("foo"),
      bar: () => generate("bar"),
    });
    const selected = new vfs.ManifestVolume({ a: [gen, "foo"], b: [gen, "bar"] });
    const box = b.Sandbox.create({
      mounts: { "/input": new vfs.CompositeVolume({ nested: selected }) },
    });
    const session = await box.spawn();
    t.after(async () => {
      await session.close();
      await box.close();
    });
    const result = await session.bash("cat input/nested/a");
    assert.equal(result.stdout, "foo", result.stderr);
    assert.deepEqual(calls, ["foo"]);
  },
);
