import { workMounts } from "./mounts.mjs";
import { z } from "zod";
import assert from "node:assert/strict";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { existsSync } from "node:fs";
import { tmpdir } from "node:os";
import { mkdtemp, mkdir, writeFile, rm } from "node:fs/promises";
import { join } from "node:path";
import * as b from "best-sandbox";
import * as vfs from "best-vfs";
import { ExecutionPipe } from "best-sandbox/backend";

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

test("a custom backend name cannot select a different Windows driver", async (t) => {
  platform(t, "win32");
  t.mock.method(ExecutionPipe.prototype, "run", async (frame) => frame);
  for (const [Driver, expected] of [
    [b.ProjFSBackend, "projfs"],
    [b.WinFspBackend, "winfsp"],
  ]) {
    class Named extends Driver {
      name = "team-windows";
    }
    const handle = await new Named().open({ sandboxId: "id" });
    try {
      const frame = await handle.run({}, null, AbortSignal.timeout(1000));
      assert.equal(frame.backend, expected);
    } finally {
      await handle.close();
    }
  }
});

test("Windows config, distribution validation and local selection", async (t) => {
  for (const cls of [b.WSLBackend, b.WinFspBackend, b.ProjFSBackend]) {
    const { name, volumeMode } = new cls();
    assert.equal(volumeMode, name === "projfs" ? "projfs" : "fuse");
    assert.equal(new cls({ volumeMode: "sync" }).volumeMode, "sync");
    assert.throws(() => new cls({ volumeMode: "invalid" }));
    assert.throws(() => new cls({ image: "unused" }), /Unknown option/);
    const backend = await (await config(name)).backend();
    assert(backend instanceof cls);
    assert.equal(backend.volumeMode, volumeMode);
    await assert.rejects(
      new b.SandboxConfig({
        backend: { type: name, [name]: { unexpected: 1 } },
      }).backend(),
    );
  }
  for (const volumeMode of ["fuse", "webdav"])
    assert.throws(() => new b.ProjFSBackend({ volumeMode }));
  for (const C of [
    b.WSLBackend,
    b.WinFspBackend,
    b.LinuxSandboxBackend,
    b.MacOSSandboxBackend,
  ])
    assert.throws(() => new C({ volumeMode: "projfs" }));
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
  assert.throws(() => b.localBackend({ image: "local" }), /Unknown option/);
  const backend = { type: "local", docker: { image: "local" } };
  assert.equal((await new b.SandboxConfig({ backend }).backend()).name, "wsl");
  assert.equal(
    (
      await new b.SandboxConfig({
        backend: { ...backend, type: "docker" },
      }).backend()
    ).name,
    "docker",
  );
  for (const type of ["linux", "docker"])
    await assert.rejects(
      new b.SandboxConfig({
        backend: { type, [type]: { python: "unknown" } },
      }).backend(),
      /configuration keys/,
    );
  backend.wsl = { distribution: "My Distro" };
  assert.equal(
    (await new b.SandboxConfig({ backend }).backend()).distribution,
    "My Distro",
  );
});

test("no Windows host fallback or unsupported native commands", async (t) => {
  platform(t, "darwin");
  for (const backend of [
    new b.WSLBackend(),
    new b.WinFspBackend(),
    new b.ProjFSBackend(),
  ]) {
    const box = b.Sandbox.create({ backend });
    await assert.rejects(box.spawn({ deferCompute: false }), /Windows host/);
    assert.deepEqual(box.list(), []);
  }
  for (const backend of [new b.WinFspBackend(), new b.ProjFSBackend()]) {
    const box = b.Sandbox.create({
      backend,
      commands: [
        new b.Command("demo", {
          input: z.strictObject({}),
          output: z.string(),
          handler: () => "no",
        }),
      ],
    });
    await assert.rejects(box.spawn(), /commands unavailable/);
  }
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
        'assert.deepEqual(process.argv.slice(2,9),["--distribution","My Distro","--cd","/","--exec","/bin/sh","-c"]);assert.ok(process.argv[9].includes("exec node"));assert.ok(process.argv[11].endsWith("execution.mjs"));',
        'let i=0;require("node:readline").createInterface({input:process.stdin}).on("line",line=>{',
        " const data=JSON.parse(line);",
        " if(i++===0) {",
        ' assert.equal(data.backend,"linux");assert.deepEqual(data.mounts.input,{mode:"fuse",writable:false});',
        ' assert.equal(data.env.TEST,"42");assert.equal(data.code,"echo 42");',
        ' console.log(JSON.stringify({op:"volume",method:"read",path:"/input/file",offset:1,length:2}));',
        ' } else if(i===2){assert.equal(Buffer.from(data.value,"base64").toString(),"42");',
        ' console.log(JSON.stringify({op:"command",name:"demo",args:["--value","42"]}));',
        ' } else {assert.equal(data.value.stdout,"42");console.log(JSON.stringify({result:{stdout:"ok",stderr:"",exitCode:0,trees:{}}}));process.exit(0);}',
        "});",
      ].join("\n"),
      { mode: 0o755 },
    );
    platform(t, "win32");
    process.env.SystemRoot = root;
    const box = b.Sandbox.create({
      backend: new b.WSLBackend({ distribution: "My Distro" }),
      mounts: { "/input": new vfs.MemoryVolume({ file: "-42-" }) },
      commands: [
        new b.Command("demo", {
          input: z.strictObject({ value: z.number().int() }),
          output: z.string(),
          handler: (_, request) => String(request.value),
        }),
      ],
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

test("ProjFS projects only authorized read-only volumes and shares whole-file downloads", async () => {
  const backend = new b.ProjFSBackend();
  let reads = 0;
  class Input extends vfs.MemoryVolume {
    async read(path, opts) {
      reads++;
      return super.read(path, opts);
    }
  }
  backend.open = async () => ({
    async run(cfg, dispatch) {
      assert.deepEqual(cfg.mounts.assets, { mode: "projfs", writable: false });
      assert(cfg.mounts.output.writable);
      assert.equal(cfg.mounts.output.files.x, "eA==");
      const call = (method, path, extra = {}) =>
        dispatch({ op: "volume", method, path, ...extra });
      assert.deepEqual(await call("list", "/assets/", { details: true }), {
        entries: [{ name: "data", type: "file", size: 4 }],
        next: null,
      });
      assert.deepEqual(await call("stat", "/assets/data"), { size: 4 });
      assert.equal(reads, 0);
      for (const path of ["/assets/secret", "/workspace/x", "/output/x"])
        await assert.rejects(call("read", path, { offset: 0, length: 1 }));
      for (const offset of [0, 2])
        assert.equal(
          await call("read", "/assets/data", { offset, length: 2 }),
          "NDI=",
        );
      assert.equal(reads, 1);
      return { exitCode: 0, stdout: "ok", stderr: "", trees: {} };
    },
    async close() {},
  });
  const box = b.Sandbox.create({
    backend,
    mounts: {
      "/assets": new Input({ data: "4242", secret: "hidden" }),
      "/output": new vfs.MemoryVolume(
        { x: "x" },
        { capabilities: vfs.VolumeCapabilities.readWrite() },
      ),
    },
    permissions: new b.SandboxPermissions({ denyRead: ["/assets/secret"] }),
  });
  const s = await box.spawn({ mounts: workMounts() });
  try {
    assert.equal((await s.ts("1")).stdout, "ok");
  } finally {
    await s.close();
    await box.close();
  }
});

for (const name of ["winfsp", "wsl", "projfs"]) {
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
          "/input": new vfs.MemoryVolume({ x: "42" }),
          "/output": new vfs.MemoryVolume(
            {},
            { capabilities: vfs.VolumeCapabilities.readWrite() },
          ),
        },
      });
      const s = await box.spawn({ mounts: workMounts() });
      try {
        await s.vfs.writeFile(
          "/workspace/main.mts",
          [
            'import {readFileSync,writeFileSync,readdirSync} from "node:fs"',
            'import assert from "node:assert/strict"',
            'assert.deepEqual(readdirSync("input"),["x"])',
            'assert.deepEqual(readdirSync("output"),[])',
            'const n: string = readFileSync("input/x","utf8")',
            'if(n!==process.env.EXPECTED) throw Error("unexpected input")',
            'assert.throws(()=>writeFileSync("input/x","0"))',
            'writeFileSync("output/a",n)',
            'assert.equal(readFileSync("output/a","utf8"),n)',
            'import {tmpdir} from "node:os"',
            'import {basename,join} from "node:path"',
            'const root=process.env.BEST_SANDBOX_ROOT!+"/workspace"',
            'if (basename(root)!=="workspace" || tmpdir()===root) throw Error("unexpected workspace")',
            'if (tmpdir()!==process.env.TMPDIR || process.env.TMP!==tmpdir() || process.env.TEMP!==tmpdir()) throw Error("inconsistent temporary directory")',
            'writeFileSync(join(tmpdir(),"temp"),n)',
            'writeFileSync(join(root,"ok"),readFileSync(join(process.env.TMPDIR!,"temp")))',
            "console.log(process.cwd())",
          ].join("\n"),
        );
        const result = await s.runFile("/workspace/main.mts", {
          env: { EXPECTED: "42" },
        });
        assert.equal(result.exitCode, 0, result.stderr);
        if (name !== "wsl")
          assert.equal(existsSync(result.stdout.trim()), false);
        assert.equal(await s.vfs.readFile("/output/a"), "42");
        assert.equal(await s.vfs.readFile("/workspace/ok"), "42");
        const failure = await s.ts(
          'import {writeFileSync} from "node:fs";writeFileSync("workspace/ok","0");process.exit(7)',
        );
        assert.equal(failure.exitCode, 7, failure.stderr);
        assert.equal(await s.vfs.readFile("/workspace/ok"), "42");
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
  await writeFile(join(dir, "normal.txt"), "ok");
  const v = new b.DirectoryVolume(dir);
  platform(t, "win32");
  assert.equal(new TextDecoder().decode(await v.read("normal.txt")), "ok");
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
