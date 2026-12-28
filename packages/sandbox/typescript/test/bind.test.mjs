import { workMounts } from "./mounts.mjs";
import assert from "node:assert/strict";
import { test } from "node:test";
import { execFileSync } from "node:child_process";
import { homedir } from "node:os";
import { join } from "node:path";
import {
  mkdir,
  mkdtemp,
  readFile,
  rm,
  truncate,
  writeFile,
  stat,
} from "node:fs/promises";
import * as b from "../dist/index.mjs";
import * as vfs from "best-vfs";

const image = "python:3.12-slim";
const docker = !!process.env.BEST_TEST_DOCKER;
const rw = { mode: "bind", capabilities: vfs.VolumeCapabilities.readWrite() };
async function root(t) {
  const dir = await mkdtemp(join(homedir(), "bs-bind-"));
  t.after(() => rm(dir, { recursive: true, force: true }));
  return dir;
}

test("only trusted configuration may grant complete bind directories", async (t) => {
  const dir = await root(t);
  const config = join(dir, "sandbox.toml");
  const layer = join(dir, "base.toml");
  await writeFile(layer, '[sandbox.backend]\ntype="local"');
  await writeFile(
    config,
    `[sandbox.backend]
type = "docker"
[sandbox.backend.docker]
image = "${image}"
lifecycle = "session"
[sandbox.mounts.project]
type = "directory"
path = '${dir}'
mode = "bind"
writable = true`,
  );
  const c = await b.SandboxConfig.fromFile(config);
  const box = await c.create();
  assert.equal(box.backend.lifecycle, "session");
  await assert.rejects(
    c.create({ mounts: { "/project": new vfs.MemoryVolume() } }),
    /Duplicate/,
  );
  await assert.rejects(b.SandboxConfig.fromFiles([config, layer]), /mounts/);
  await assert.rejects(
    box.spawn({ permissions: { denyRead: ["/project/secret"] } }),
    /bind/,
  );
  await assert.rejects(
    box.spawn({ permissions: { denyWrite: ["/project/secret"] } }),
    /bind/,
  );
  await assert.rejects(
    box.spawn({ mounts: { "/alias": new b.DirectoryVolume(dir) } }),
    /Overlapping/,
  );
  for (const nested of [
    new vfs.CompositeVolume({
      nested: new vfs.ManifestVolume({ x: [new b.DirectoryVolume(dir), "a"] }),
    }),
    new vfs.DatabaseVolume(join(dir, "data.db"), "test"),
    new vfs.GitVolume(dir, "a".repeat(40)),
  ])
    await assert.rejects(
      box.spawn({ mounts: { "/alias": nested } }),
      /Overlapping/,
    );
  await box.close();
  await assert.rejects(
    (await c.create({ workspaceCommit: "manual" })).spawn(),
    /manual/,
  );
  for (const opts of [
    { path: "." },
    { type: "http" },
    { mode: "fuse" },
    { writable: 1 },
  ])
    assert.throws(
      () =>
        new b.SandboxConfig({
          mounts: { project: { type: "directory", path: dir, ...opts } },
        }),
    );
  assert.throws(
    () => new b.DockerSandboxBackend(image, { lifecycle: "shared" }),
  );
  const mounts = { "/project": new b.DirectoryVolume(dir, rw) };
  class DerivedDocker extends b.DockerSandboxBackend {}
  class DerivedLinux extends b.LinuxSandboxBackend {}
  class DerivedMacOS extends b.MacOSSandboxBackend {}
  for (const backend of [
    new b.WSLBackend(),
    new DerivedMacOS(),
    new DerivedDocker(image),
    new DerivedLinux(),
  ]) {
    const rejected = b.Sandbox.create({ backend, mounts });
    t.after(() => rejected.close());
    await assert.rejects(rejected.spawn(), /bind/);
  }
  const partial = new b.DirectoryVolume(dir, {
    mode: "bind",
    capabilities: new vfs.VolumeCapabilities({ create: true }),
  });
  await assert.rejects(
    b.Sandbox.create({
      backend: new b.DockerSandboxBackend(image),
      mounts: { "/partial": partial },
    }).spawn(),
    /bind/,
  );
});

test("a rejected dynamic mount keeps the previous view", async (t) => {
  const dir = await root(t);
  for (const [backend, options, reason] of [
    [new b.WSLBackend(), {}, /local Linux/],
    [
      new b.MacOSSandboxBackend(),
      { mounts: { "/other": new b.DirectoryVolume(dir) } },
      /Overlapping/,
    ],
    [
      new b.DockerSandboxBackend(image),
      { mounts: { "/other": new b.DirectoryVolume(dir) } },
      /Overlapping/,
    ],
  ]) {
    const box = b.Sandbox.create({ backend, ...options });
    t.after(() => box.close());
    await using s = await box.spawn();
    await s.setResource("/data", new vfs.MemoryVolume({ x: "old" }));
    await assert.rejects(
      s.setResource("/data", new b.DirectoryVolume(dir, { mode: "bind" })),
      reason,
    );
    assert.equal(await s.vfs.readFile("/data/x"), "old");
    assert.equal(s.instanceId, undefined);
    if (process.platform === "darwin" && backend.name === "macos")
      assert.equal((await s.bash("cat data/x")).stdout, "old");
    await s.setResource("/data", null);
  }
});

for (const platform of ["linux", "macos", "docker"])
  test(
    platform +
      " bind bypasses staging for large files and persists a private cache",
    {
      skip:
        platform === "docker"
          ? !docker
          : platform === "macos"
            ? process.platform !== "darwin"
            : process.platform !== "linux",
    },
    async (t) => {
      const dir = await root(t);
      const project = join(dir, "project"),
        cache = join(dir, "cache");
      await mkdir(project);
      await mkdir(cache, { mode: 0o700 });
      await writeFile(join(project, "big"), "");
      await truncate(join(project, "big"), 65 << 20);
      await writeFile(
        join(project, "main.sh"),
        'wc -c < big; echo cached > "${BEST_SANDBOX_ROOT%/}/cache/file"; exit 7',
      );
      const box = b.Sandbox.create({
        backend:
          platform === "docker"
            ? new b.DockerSandboxBackend(image)
            : platform === "macos"
              ? new b.MacOSSandboxBackend()
              : new b.LinuxSandboxBackend(),
        mounts: {
          "/cache": new b.DirectoryVolume(cache, rw),
        },
      });
      t.after(() => box.close());
      await using a = await box.spawn();
      await a.setResource(
        "/project",
        new b.DirectoryVolume(project, { mode: "bind" }),
      );
      await assert.rejects(
        a.setResource("/alias", new b.DirectoryVolume(project)),
        /Overlapping/,
      );
      const out = await a.runFile("/project/main.sh", { cwd: "/project" });
      assert.equal(out.exitCode, 7, out.stderr);
      assert.equal(+out.stdout, 65 << 20);
      assert.equal(await readFile(join(cache, "file"), "utf8"), "cached\n");
      assert.notEqual(
        (await a.bash('touch "${BEST_SANDBOX_ROOT%/}/project/no"')).exitCode,
        0,
      );
      await using other = await box.spawn({
        permissions: { denyWrite: ["/cache"] },
      });
      const denied = await other.bash(
        'cat "${BEST_SANDBOX_ROOT%/}/cache/file"; touch "${BEST_SANDBOX_ROOT%/}/cache/no"',
      );
      assert.equal(denied.stdout, "cached\n");
      assert.notEqual(denied.exitCode, 0);
      assert.equal((await stat(cache)).mode & 0o777, 0o700);
    },
  );

test(
  "Docker reuses only clean session containers and discards failed writes",
  { skip: !docker },
  async (t) => {
    class NamedDocker extends b.DockerSandboxBackend {
      name = "team-container";
    }
    const box = b.Sandbox.create({
      backend: new NamedDocker(image, { lifecycle: "session" }),
      workspaceMode: "incremental",
    });
    t.after(() => box.close());
    await using s = await box.spawn({ mounts: workMounts() });
    const one = await s.bash(
      "echo $HOSTNAME; echo ok >/workspace/a; touch /tmp/x",
      { env: { FIRST: "yes" } },
    );
    const two = await s.bash(
      'test -f /tmp/x && test -z "$FIRST" && echo $HOSTNAME && cat /workspace/a',
    );
    assert.equal(two.exitCode, 0, two.stderr);
    assert.equal(two.stdout, one.stdout + "ok\n");
    assert.equal(
      (await s.bash("echo failed > /workspace/a; exit 7")).exitCode,
      7,
    );
    assert.equal((await s.bash("cat /workspace/a")).stdout, "ok\n");
    await s.vfs.writeFile("/workspace/a", "modified");
    assert.equal((await s.bash("cat /workspace/a")).stdout, "modified");
    const cancelled = (await s.bash("echo $HOSTNAME")).stdout.trim();
    assert.match(cancelled, /^[a-f0-9]{12}$/);
    await assert.rejects(
      s.bash("sleep 30", { signal: AbortSignal.timeout(300) }),
    );
    assert.equal(
      execFileSync("docker", ["ps", "-aq", "--filter", "id=" + cancelled], {
        encoding: "utf8",
      }).trim(),
      "",
    );
    const last = (await s.bash("echo $HOSTNAME")).stdout.trim();
    assert.match(last, /^[a-f0-9]{12}$/);
    await s.close();
    assert.equal(
      execFileSync("docker", ["ps", "-aq", "--filter", "id=" + last], {
        encoding: "utf8",
      }).trim(),
      "",
    );
  },
);
