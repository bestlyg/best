import test from "node:test";
import assert from "node:assert/strict";
import {
  mkdir,
  mkdtemp,
  readFile,
  realpath,
  rename,
  rm,
  symlink,
  writeFile,
} from "node:fs/promises";
import { homedir, tmpdir } from "node:os";
import { join } from "node:path";
import { serialize, initial } from "@best-sandbox/ui/model";
import { SandboxHost } from "../dist/host.js";

const scope = "global";
async function setup(t, parent = tmpdir()) {
  const root = await realpath(await mkdtemp(join(parent, "bs-grants-")));
  const directory = join(root, "private"),
    input = join(root, "project");
  await mkdir(input);
  await writeFile(join(input, "sample.txt"), "input");
  t.after(async () => {
    await host.close();
    await rm(root, { recursive: true, force: true });
  });
  function create(options = {}) {
    return new SandboxHost({ directory, mode: "native", ...options });
  }
  const host = create();
  const request = (op, params = {}) => host.request({ op, scope, ...params });
  const change = async (id, spec, revision) =>
    request(spec ? "grant" : "revoke", {
      revision: revision ?? (await request("load")).management.volumeRevision,
      id,
      text: spec
        ? JSON.stringify({ bind: false, writable: false, ...spec })
        : undefined,
    });
  return { host, create, root, directory, input, request, change };
}
function config(grants, writable = false) {
  return serialize({
    ...initial,
    mounts: Object.fromEntries(
      grants.map((g) => [
        g.name,
        {
          type: "directory",
          path: g.path,
          writable: writable && g.writable,
          mode: "sync",
        },
      ]),
    ),
  });
}

test("approved folder reads and named volume writes respect DSH permissions, persistence and revocation", async (t) => {
  const { host, create, input, request, change } = await setup(t);
  const before = await request("load");
  const folder = await change("input", { source: "folder", path: input });
  assert.equal(folder.text, before.text);
  assert.equal(folder.revision, before.revision);
  await assert.rejects(
    change("results", { source: "volume" }, before.management.volumeRevision),
    /重新加载/,
  );
  const after = await change("results", { source: "volume", writable: true });
  const grants = after.management.mounts;
  assert.deepEqual(
    grants.map((g) => g.source),
    ["folder", "volume"],
  );
  const text = config(grants, true);
  await request("save", { revision: after.revision, text });
  const attach = (to, sessionId, mode) =>
    to.attach({ sessionId, mode, workspaceRoot: input });
  attach(host, "limited", "workspace-write");
  await host.withSession("limited", async (w) => {
    assert.equal(
      w.stats.volumes.find((v) => v.path === "/results").access,
      "只读",
    );
    await assert.rejects(w.session.vfs.upload("/results/copy", "bad"));
  });
  attach(host, "writer", "danger-full-access");
  await host.withSession("writer", async (w) => {
    const info = w.stats.volumes.find((v) => v.path === "/results");
    assert.equal(info.type, "持久数据卷");
    assert.equal(info.access, "可写");
    await assert.rejects(w.session.vfs.upload("/input/sample.txt", "bad"));
    const r = await w.session.bash(
      "cat ../input/sample.txt > ../results/copy",
      { cwd: "/workspace" },
    );
    assert.equal(r.exitCode, 0, r.stderr);
  });
  await assert.rejects(change("results"), /释放/);
  await host.close();
  assert.equal(await readFile(join(grants[1].path, "copy"), "utf8"), "input");
  const restarted = create();
  try {
    attach(restarted, "reader", "read-only");
    await restarted.withSession("reader", async (w) => {
      assert.equal(
        (await w.session.bash("cat ../results/copy", { cwd: "/workspace" }))
          .stdout,
        "input",
      );
    });
    await restarted.release("session:reader");
    const state = await restarted.request({ op: "load", scope });
    const detached = await restarted.request({
      op: "save",
      scope,
      revision: state.revision,
      text: before.text,
    });
    const revoked = await restarted.request({
      op: "revoke",
      scope,
      revision: detached.management.volumeRevision,
      id: "results",
    });
    assert.equal(revoked.management.mounts.length, 1);
    assert.equal(await readFile(join(grants[1].path, "copy"), "utf8"), "input");
    await assert.rejects(
      restarted.request({ op: "preview", scope, text }),
      /未授权/,
    );
  } finally {
    await restarted.close();
  }
});

test("draft imports cannot grant new roots, bypass read-only access or swap a folder after approval", async (t) => {
  const { host, input, directory, request, change, root } = await setup(t);
  try {
    const grant = { source: "folder", path: input };
    for (const id of [
      "../outside",
      "workspace",
      "dsh-runtime",
      "constructor",
      "tmp",
    ])
      await assert.rejects(change(id, grant));
    for (const path of [
      root,
      directory,
      ".",
      join(input, "sample.txt"),
      join(root, "missing"),
    ])
      await assert.rejects(change("bad", { ...grant, path }));
    await assert.rejects(change("bad", { source: "volume", path: input }));
    const alias = join(root, "link");
    await symlink(input, alias, "dir");
    await assert.rejects(change("alias", { ...grant, path: alias }));
    const { management } = await change("data", grant);
    await assert.rejects(change("copy", grant), /重叠/);
    const text = config(management.mounts);
    for (const draft of [
      text.replace(input, directory),
      text.replace("writable = false", "writable = true"),
      text.replace(/mode = "sync"\s*$/, 'mode = "bind"'),
    ]) {
      assert.notEqual(draft, text);
      await assert.rejects(request("preview", { text: draft }), /未授权|直挂/);
    }
    await rename(input, input + "-old");
    await mkdir(input);
    await assert.rejects(request("preview", { text }), /目录已变化/);
    await change("data");
  } finally {
    await host.close();
  }
});

test("deployment grants stay pinned and private volume catalogs follow ownerKey", async (t) => {
  const { host, create, input, root, change } = await setup(t);
  const base = join(root, "base.toml");
  await writeFile(
    base,
    serialize({ mounts: { fixed: { type: "directory", path: input } } }),
  );
  await change("cache", { source: "volume" });
  await host.close();
  for (const options of [
    { base },
    { allowVolumeManagement: false },
    { mode: "provider" },
    { ownerKey: "other" },
    { base, allowVolumeManagement: true },
  ]) {
    const managed = create(options);
    try {
      const state = await managed.request({ op: "load", scope });
      assert.equal(
        !!state.management.volumeRevision,
        !!(options.ownerKey || options.allowVolumeManagement),
      );
      if (!options.allowVolumeManagement)
        assert.ok(!state.management.mounts.some((g) => g.name === "cache"));
      await assert.rejects(
        managed.request({
          op: "revoke",
          scope,
          id: "fixed",
          revision: state.management.volumeRevision,
        }),
      );
      if (!options.ownerKey)
        await assert.rejects(
          managed.request({
            op: "grant",
            scope,
            id: "extra",
            revision: state.management.volumeRevision,
            text: JSON.stringify({
              source: "folder",
              path: input,
              writable: true,
              bind: false,
            }),
          }),
        );
    } finally {
      await managed.close();
    }
  }
});
test(
  "Docker maps a read-only host folder and a writable named volume only with explicit bind grants",
  { skip: !process.env.BEST_TEST_DOCKER },
  async (t) => {
    const { host, create, root, input, change } = await setup(t, homedir());
    await change("project", { source: "folder", path: input, bind: true });
    await change("output", { source: "volume", writable: true, bind: true });
    await host.close();
    const base = join(root, "grants.toml");
    const docker = { image: "python:3.12-slim" };
    await writeFile(base, serialize({ backend: { docker } }));
    const managed = create({ base, allowVolumeManagement: true });
    try {
      const { revision, management } = await managed.request({
        op: "load",
        scope,
      });
      const output = management.mounts.find((g) => g.name === "output").path;
      const text = serialize({
        backend: { type: "docker", docker },
        mounts: {
          project: { type: "directory", path: input, mode: "bind" },
          output: {
            type: "directory",
            path: output,
            writable: true,
            mode: "bind",
          },
        },
      });
      await managed.request({ op: "save", scope, revision, text });
      managed.attach({
        sessionId: "docker",
        workspaceRoot: input,
        mode: "danger-full-access",
      });
      await managed.withSession("docker", async (w) => {
        const result = await w.session.bash(
          "! touch /project/blocked && cat /project/sample.txt > /output/copy",
        );
        assert.equal(result.exitCode, 0, result.stderr);
        assert.equal(await readFile(join(output, "copy"), "utf8"), "input");
      });
    } finally {
      await managed.close();
    }
  },
);
