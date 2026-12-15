import assert from "node:assert/strict";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { tmpdir } from "node:os";
import { mkdtemp, mkdir, writeFile, rm } from "node:fs/promises";
import { join } from "node:path";
import * as b from "best-sandbox";

const config = (name) =>
  b.SandboxConfig.fromFile(
    fileURLToPath(
      new URL("../../contracts/" + name + ".toml", import.meta.url),
    ),
  );
function platform(t, value) {
  const original = Object.getOwnPropertyDescriptor(process, "platform");
  Object.defineProperty(process, "platform", { value });
  t.after(() => Object.defineProperty(process, "platform", original));
}

test("Windows config, distribution validation and local selection", async (t) => {
  for (const cls of [b.WSLBackend, b.WinFspBackend]) {
    const { name, volumeMode } = new cls();
    assert.equal(volumeMode, "fuse");
    assert.equal(new cls({ volumeMode: "sync" }).volumeMode, "sync");
    assert.throws(() => new cls({ volumeMode: "invalid" }));
    const backend = await (await config(name)).backend();
    assert(backend instanceof cls);
    assert.equal(backend.volumeMode, "fuse");
    await assert.rejects(
      new b.SandboxConfig({
        backend: { type: name, [name]: { unexpected: 1 } },
      }).backend(),
    );
  }
  for (const distribution of [
    "",
    "a;b",
    "a/b",
    "Ubuntu\n",
    "--help",
    "A".repeat(129),
    1,
  ])
    assert.throws(() => new b.WSLBackend({ distribution }));
  platform(t, "win32");
  assert(b.localBackend() instanceof b.WSLBackend);
  assert(b.localBackend({ image: "local" }) instanceof b.DockerSandboxBackend);
  const backend = { type: "local", docker: { image: "local" } };
  assert.equal(
    (await new b.SandboxConfig({ backend }).backend()).name,
    "docker",
  );
  backend.wsl = { distribution: "My Distro" };
  assert.equal(
    (await new b.SandboxConfig({ backend }).backend()).distribution,
    "My Distro",
  );
});

test("no Windows host fallback or unsupported native commands", async (t) => {
  platform(t, "darwin");
  for (const backend of [new b.WSLBackend(), new b.WinFspBackend()]) {
    const box = b.Sandbox.create({ backend });
    await assert.rejects(box.spawn({ deferCompute: false }), /Windows host/);
    assert.deepEqual(box.list(), []);
  }
  const box = b.Sandbox.create({
    backend: new b.WinFspBackend(),
    commands: [new b.Command("demo", () => "no")],
  });
  await assert.rejects(box.spawn(), /commands unavailable/);
});

test(
  "wsl.exe gets an argv vector and a duplex Linux frame",
  { skip: process.platform === "win32" },
  async (t) => {
    const root = await mkdtemp(join(tmpdir(), "bs-wsl-"));
    const previous = process.env.SystemRoot;
    t.after(async () => {
      if (previous === undefined) delete process.env.SystemRoot;
      else process.env.SystemRoot = previous;
      await rm(root, { recursive: true, force: true });
    });
    await mkdir(join(root, "System32"));
    await writeFile(
      join(root, "System32", "wsl.exe"),
      [
        "#!" + process.execPath,
        'const assert=require("node:assert/strict");',
        'assert.deepEqual(process.argv.slice(2),["--distribution","My Distro","--cd","/","--exec","/usr/local/bin/best-sandbox-runner","--wsl2"]);',
        'let i=0;require("node:readline").createInterface({input:process.stdin}).on("line",line=>{',
        " const data=JSON.parse(line);",
        " if(i++===0) {",
        ' assert.equal(data.backend,"linux");assert.deepEqual(data.live,["input"]);assert.deepEqual(data.trees.input,{});',
        ' assert.equal(data.env.TEST,"42");assert.equal(data.code,"echo 42");',
        ' console.log(JSON.stringify({op:"volume",method:"read",path:"/input/file",offset:1,length:2}));',
        ' } else if(i===2){assert.equal(Buffer.from(data.value,"base64").toString(),"42");',
        ' console.log(JSON.stringify({op:"command",name:"demo",args:["42"]}));',
        ' } else {assert.equal(data.value.stdout,"42");console.log(JSON.stringify({result:{stdout:"ok",stderr:"",exitCode:0,trees:{}}}));process.exit(0);}',
        "});",
      ].join("\n"),
      { mode: 0o755 },
    );
    platform(t, "win32");
    process.env.SystemRoot = root;
    const box = b.Sandbox.create({
      backend: new b.WSLBackend({ distribution: "My Distro" }),
      mounts: { "/input": new b.MemoryVolume({ file: "-42-" }) },
      commands: [new b.Command("demo", (_, args) => args[0])],
    });
    const s = await box.spawn();
    try {
      assert.equal(
        (await s.bash("echo 42", { env: { TEST: "42" }, timeout: 4 })).stdout,
        "ok",
      );
    } finally {
      await s.close();
      await box.close();
    }
  },
);

for (const name of ["winfsp", "wsl"]) {
  test(
    "real Windows " + name + " live and staged writes",
    {
      skip:
        process.platform !== "win32" ||
        !process.env["BEST_TEST_" + name.toUpperCase()],
    },
    async () => {
      const box = await (
        await config(name)
      ).create({
        mounts: {
          "/input": new b.MemoryVolume({ x: "42" }),
          "/output": new b.MemoryVolume(
            {},
            { capabilities: b.VolumeCapabilities.readWrite() },
          ),
        },
      });
      const s = await box.spawn();
      try {
        await s.writeFile(
          "/workspace/main.mts",
          [
            'import {readFileSync,writeFileSync} from "node:fs"',
            'const n: string = readFileSync("input/x","utf8")',
            'if(n!==process.env.EXPECTED) throw Error("unexpected input")',
            'writeFileSync("output/a",n)',
            'writeFileSync("workspace/ok",n)',
          ].join("\n"),
        );
        const result = await s.runFile("/workspace/main.mts", {
          env: { EXPECTED: "42" },
        });
        assert.equal(result.exitCode, 0, result.stderr);
        assert.equal(await s.readFile("/output/a"), "42");
        assert.equal(await s.readFile("/workspace/ok"), "42");
        const failure = await s.ts(
          'import {writeFileSync} from "node:fs";writeFileSync("workspace/ok","0");process.exit(7)',
        );
        assert.equal(failure.exitCode, 7, failure.stderr);
        assert.equal(await s.readFile("/workspace/ok"), "42");
      } finally {
        await s.close();
        await box.close();
      }
    },
  );
}

test("Windows directory volumes reject device and stream names", async (t) => {
  const dir = await mkdtemp(join(tmpdir(), "bs-names-"));
  t.after(() => rm(dir, { recursive: true, force: true }));
  const v = new b.DirectoryVolume(dir);
  platform(t, "win32");
  for (const name of [
    "a:stream",
    "d:",
    "LPT1.txt",
    "NUL",
    "con .txt",
    "x ",
    "x.",
  ])
    await assert.rejects(v.read(name), /Invalid Windows path/);
});
