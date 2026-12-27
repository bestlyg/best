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
import { serialize, initial, dshInitial } from "@best-sandbox/ui/model";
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
    ...dshInitial,
    mounts: {
      ...dshInitial.mounts,
      ...Object.fromEntries(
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
    },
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
    for (const id of ["../outside", "dsh-runtime", "constructor", "tmp"])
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
  "macOS maps a read-only host folder and a writable named volume via standard bind grants and supports bind cwd in guest",
  { skip: process.platform !== "darwin" },
  async (t) => {
    const { host, input, request, change } = await setup(t);
    await change("project", { source: "folder", path: input, bind: true });
    await change("output", { source: "volume", writable: true, bind: true });
    const { revision, management } = await request("load");
    const output = management.mounts.find((g) => g.name === "output").path;
    const text = serialize({
      backend: { type: "macos" },
      cwd: "/output",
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
    await request("save", { revision, text });
    host.attach({
      sessionId: "macos-bind",
      workspaceRoot: input,
      mode: "danger-full-access",
    });
    await host.withSession("macos-bind", async (w) => {
      const guest = await host.guest(w);
      const readyCwd = await guest.ready;
      assert.equal(readyCwd, output);
      const result = await guest.view.bash(
        {
          command:
            '! touch "${BEST_SANDBOX_ROOT%/}/project/blocked" && cat "${BEST_SANDBOX_ROOT%/}/project/sample.txt" > copy',
          timeoutMs: 10000,
          stdoutMaxBytes: 65536,
        },
        "/output",
        AbortSignal.timeout(10000),
      );
      assert.equal(result.exitCode, 0, result.stderr);
      assert.equal(await readFile(join(output, "copy"), "utf8"), "input");
    });
  },
);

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

function refs(mounts) {
  return serialize({
    ...dshInitial,
    mounts: {
      ...dshInitial.mounts,
      ...Object.fromEntries(
        Object.entries(mounts).map(([name, type]) => [
          name,
          typeof type === "string" ? { type } : type,
        ]),
      ),
    },
  });
}
test("typed views attach only selected roots, preserve SQLite and isolate memory across pooled sessions", async (t) => {
  const { host, change, input, request } = await setup(t);
  const seed = "private fixture";
  await change("single", { source: "file", path: join(input, "sample.txt") });
  await change("tempfiles", {
    source: "memory",
    writable: true,
    files: [{ path: "seed.txt", value: seed }],
  });
  await change("data", { source: "database", writable: true });
  await change("lazy", {
    source: "generated",
    files: [{ path: "about.txt", value: "{{name}}/{{path}}" }],
  });
  await change("docs", {
    source: "memory",
    files: [{ path: "reports/draft", value: "source" }],
  });
  await change("reports", { source: "sub", parent: "docs", prefix: "reports" });
  await change("edit", {
    source: "overlay",
    writable: true,
    parent: "reports",
  });
  await change("chosen", {
    source: "manifest",
    files: [
      { path: "chosen.txt", value: { parent: "single", key: "sample.txt" } },
    ],
  });
  const state = await change("bundle", {
    source: "composite",
    files: [
      { path: "input", value: "chosen" },
      { path: "info", value: "lazy" },
      { path: "mirror", value: "tempfiles" },
    ],
  });
  assert.doesNotMatch(JSON.stringify(state), /private fixture|{{name}}/);
  await assert.rejects(change("docs"), /引用/);
  const text = refs({
    tempfiles: { type: "memory", writable: true },
    edit: { type: "overlay", writable: true },
    data: { type: "database", writable: true },
    bundle: "composite",
    single: "file",
  });
  const preview = await request("preview", { text });
  assert.doesNotMatch(preview.effectiveText, /sample.txt|private fixture/);
  await request("save", { revision: state.revision, text });
  const run = (sessionId, mode, fn) => {
    host.attach({ sessionId, mode, workspaceRoot: input });
    return host.withSession(sessionId, (w) => fn(w.session.vfs, w));
  };
  await run("a", "danger-full-access", async (vfs, w) => {
    assert.equal(
      await vfs.readFile("/bundle/info/about.txt"),
      "lazy/about.txt",
    );
    assert.equal(await vfs.readFile("/bundle/input/chosen.txt"), "input");
    assert.deepEqual(
      (await vfs.listDir("/single")).map((e) => e.name),
      ["sample.txt"],
    );
    await assert.rejects(vfs.readFile("/docs/reports/draft"));
    await assert.rejects(vfs.upload("/single/sample.txt", Buffer.from("bad")));
    assert.match(
      w.stats.volumes.find((v) => v.path === "/data").type,
      /SQLite/,
    );
    await vfs.upload("/tempfiles/seed.txt", Buffer.from("changed"));
    assert.equal(await vfs.readFile("/bundle/mirror/seed.txt"), "changed");
    await assert.rejects(
      vfs.upload("/bundle/mirror/seed.txt", Buffer.from("bad")),
    );
    await vfs.upload("/data/saved", Buffer.from("retained"));
    await vfs.upload("/edit/draft", Buffer.from("copy"));
    assert.equal(await vfs.readFile("/edit/draft"), "copy");
  });
  await run("b", "workspace-write", async (vfs) => {
    assert.equal(await vfs.readFile("/tempfiles/seed.txt"), seed);
    assert.equal(await vfs.readFile("/data/saved"), "retained");
    assert.equal(await vfs.readFile("/edit/draft"), "source");
    await assert.rejects(vfs.upload("/edit/draft", Buffer.from("bad")));
  });
});

test("owner-only remote sources keep credentials private and reject forged drafts and invalid grants", async (t) => {
  const { request, change, directory, input } = await setup(t);
  const token = "nonpublic-fixture";
  const http = {
    source: "http",
    token,
    files: [{ path: "report", value: "https://example.invalid/private-file" }],
  };
  const state = await change("docs", http);
  assert.doesNotMatch(JSON.stringify(state), /nonpublic-fixture|private-file/);
  for (const spec of [
    { ...http, writable: true },
    { ...http, bind: true },
    { ...http, files: [{ path: "report", value: "file:///x" }] },
    {
      ...http,
      files: [
        ...http.files,
        { path: "other", value: "https://other.invalid/file" },
      ],
    },
    {
      ...http,
      files: [{ path: "report", value: "http://example.invalid/report" }],
    },
    { source: "file", path: join(directory, "volume-grants.json") },
    { source: "memory", files: [{ path: "../denied", value: "" }] },
    { source: "sub", parent: "missing", prefix: "dir" },
    { source: "overlay", parent: "bad" },
    { source: "generated", files: [], command: "untrusted" },
    {
      source: "s3",
      bucket: "demo",
      region: "us-east-1",
      prefix: "",
      endpoint: "",
      user: "",
      secret: "",
      writable: true,
    },
  ])
    await assert.rejects(change("bad", spec));
  for (const spec of [
    { type: "memory" },
    { type: "http", writable: true },
    { type: "http", token },
    { type: "http", mode: "bind" },
    { type: "directory", path: input },
  ])
    await assert.rejects(request("preview", { text: refs({ docs: spec }) }));
  await change("bucket", {
    source: "s3",
    bucket: "demo",
    region: "us-east-1",
    prefix: "reports",
    endpoint: "",
    user: "test",
    secret: token,
    writable: true,
  });
  await change("dav", {
    source: "webdav",
    endpoint: "https://example.invalid/dav/",
    user: "test",
    secret: token,
  });
  const preview = await request("preview", {
    text: refs({
      docs: "http",
      bucket: { type: "s3", writable: true },
      dav: "webdav",
    }),
  });
  assert.doesNotMatch(
    JSON.stringify(preview),
    /nonpublic-fixture|example.invalid/,
  );
});

test("pinned Git, ZIP and HTTP contents reach a real Bash process", async (t) => {
  const { host, change, input, root, request } = await setup(t);
  const { execFileSync } = await import("node:child_process");
  const git = (...args) =>
    execFileSync("git", [
      "-C",
      input,
      "-c",
      "commit.gpgsign=false",
      "-c",
      "user.name=Test",
      "-c",
      "user.email=test@example.invalid",
      ...args,
    ]);
  git("init", "-q");
  git("add", "sample.txt");
  git("commit", "-qm", "fixture");
  const commit = git("rev-parse", "HEAD").toString().trim();
  const path = join(root, "fixture.zip");
  await writeFile(path, git("archive", "--format=zip", commit));
  await writeFile(join(input, "sample.txt"), "modified");
  await change("code", { source: "git", path: input, commit });
  await change("archive", { source: "archive", path });
  const { createServer } = await import("node:http");
  const server = createServer((req, res) =>
    res.writeHead(200, { "Content-Length": 6 }).end("remote"),
  );
  await new Promise((done) => server.listen(0, "127.0.0.1", done));
  t.after(() => {
    server.closeAllConnections();
    server.close();
  });
  const state = await change("remote", {
    source: "http",
    token: "",
    files: [
      { path: "x", value: "http://127.0.0.1:" + server.address().port + "/x" },
    ],
  });
  const text = refs({ code: "git", archive: "archive", remote: "http" });
  await request("save", { text, revision: state.revision });
  host.attach({ sessionId: "git", mode: "read-only", workspaceRoot: input });
  await host.withSession("git", async (w) => {
    const r = await w.session.bash(
      "cat ../code/sample.txt ../archive/sample.txt ../remote/x",
      { cwd: "/workspace" },
    );
    assert.equal(r.exitCode, 0, r.stderr);
    assert.equal(r.stdout, "inputinputremote");
  });
});

test("OpenDAL reads only the selected S3 prefix and WebDAV resource through local protocol fixtures", async (t) => {
  const { createServer } = await import("node:http");
  const { host, change, request, input } = await setup(t);
  const routes = [];
  const server = createServer((req, res) => {
    routes.push([req.method, req.url]);
    if (req.method === "PROPFIND")
      return res
        .writeHead(207, { "Content-Type": "application/xml" })
        .end(
          '<d:multistatus xmlns:d="DAV:"><d:response><d:href>/note</d:href><d:propstat><d:prop><d:resourcetype/><d:getcontentlength>5</d:getcontentlength></d:prop><d:status>HTTP/1.1 200 OK</d:status></d:propstat></d:response></d:multistatus>',
        );
    res.writeHead(200, { "Content-Length": "5", ETag: '"v1"' }).end("hello");
  });
  await new Promise((done) => server.listen(0, "127.0.0.1", done));
  t.after(() => {
    server.closeAllConnections();
    server.close();
  });
  const options = {
    user: "",
    secret: "",
    endpoint: "http://127.0.0.1:" + server.address().port,
  };
  await change("s3data", {
    ...options,
    source: "s3",
    region: "us-east-1",
    bucket: "demo",
    prefix: "data",
  });
  const state = await change("dav", { ...options, source: "webdav" });
  await request("save", {
    text: refs({ s3data: "s3", dav: "webdav" }),
    revision: state.revision,
  });
  host.attach({ sessionId: "object", mode: "read-only", workspaceRoot: input });
  await host.withSession("object", async (w) => {
    for (const path of ["/s3data/note", "/dav/note"])
      assert.equal(await w.session.vfs.readFile(path), "hello");
  });
  assert.deepEqual(
    routes.filter((r) => r[0] === "GET"),
    [
      ["GET", "/demo/data/note"],
      ["GET", "/note"],
    ],
  );
});

test("owner can choose an authorized volume named workspace without shadowing it", async (t) => {
  const { host, change, request, input } = await setup(t);
  const saved = await change("workspace", { source: "folder", path: input });
  await request("save", {
    revision: saved.revision,
    text: config(saved.management.mounts),
  });
  host.attach({
    sessionId: "named",
    workspaceRoot: input,
    mode: "workspace-write",
  });
  await host.withSession("named", async (w) => {
    assert.equal(w.journal, undefined);
    assert.equal(w.capabilities.writable, false);
    assert.equal(
      await w.session.vfs.readFile("/workspace/sample.txt"),
      "input",
    );
  });
});

test("owner can inspect and update granted volumes while preserving secret privacy and preventing cycles", async (t) => {
  const { host, create, root, input, request, change } = await setup(t);
  const other = join(root, "other");
  await mkdir(other);
  await writeFile(join(other, "next.txt"), "updated-folder");

  const update = async (id, spec, revision) =>
    request("update-grant", {
      revision: revision ?? (await request("load")).management.volumeRevision,
      id,
      text: JSON.stringify({ bind: false, writable: false, ...spec }),
    });

  // 1. Directory grant can update permissions/bind in-place (no self-overlap) and switch path.
  const created = await change("proj", { source: "folder", path: input });
  const oldRev = created.management.volumeRevision;
  const inspectedFolder = await request("inspect-grant", { id: "proj" });
  assert.equal(inspectedFolder.grantDetail.source, "folder");
  assert.equal(inspectedFolder.grantDetail.path, input);
  assert.equal(inspectedFolder.grantDetail.writable, false);
  assert.equal(inspectedFolder.grantDetail.bind, false);

  const widened = await update("proj", {
    source: "folder",
    path: input,
    writable: true,
    bind: true,
  });
  assert.equal(widened.management.mounts[0].writable, true);
  assert.equal(widened.management.mounts[0].bind, true);
  await assert.rejects(
    update("proj", { source: "folder", path: other }, oldRev),
    /重新加载/,
  );
  const moved = await update("proj", {
    source: "folder",
    path: other,
    writable: false,
    bind: false,
  });
  assert.equal(moved.management.mounts[0].path, other);
  assert.equal(moved.management.mounts[0].writable, false);

  // 2. Memory grant edit updates content while keeping load/preview private.
  await change("notes", {
    source: "memory",
    files: [{ path: "a.txt", value: "v1-secret-note" }],
  });
  const inspectedMem = await request("inspect-grant", { id: "notes" });
  assert.deepEqual(inspectedMem.grantDetail.options.files, [
    { path: "a.txt", value: "v1-secret-note" },
  ]);
  const memUpdated = await update("notes", {
    source: "memory",
    writable: true,
    files: [{ path: "a.txt", value: "v2-secret-note" }],
  });
  assert.doesNotMatch(JSON.stringify(memUpdated), /v2-secret-note/);
  const saveText = serialize({
    ...dshInitial,
    mounts: {
      ...dshInitial.mounts,
      proj: { type: "directory", path: other, mode: "sync", writable: false },
      notes: { type: "memory", writable: true },
    },
  });
  await request("save", { revision: memUpdated.revision, text: saveText });
  host.attach({ sessionId: "edit-check", workspaceRoot: input, mode: "read-only" });
  await host.withSession("edit-check", async (w) => {
    assert.equal(await w.session.vfs.readFile("/proj/next.txt"), "updated-folder");
    assert.equal(await w.session.vfs.readFile("/notes/a.txt"), "v2-secret-note");
  });

  // 3. HTTP & S3 preserve secrets on same target, never return plaintext secrets, and reject reuse across changed origins/endpoints.
  const secret = "top-secret-token-xyz";
  await change("docs", {
    source: "http",
    token: secret,
    files: [{ path: "r1", value: "https://example.invalid/a" }],
  });
  const inspectedHttp = await request("inspect-grant", { id: "docs" });
  assert.equal(inspectedHttp.grantDetail.hasToken, true);
  assert.doesNotMatch(JSON.stringify(inspectedHttp), /top-secret-token-xyz/);
  await update("docs", {
    source: "http",
    token: "",
    keepToken: true,
    files: [{ path: "r2", value: "https://example.invalid/b" }],
  });
  assert.equal((await request("inspect-grant", { id: "docs" })).grantDetail.hasToken, true);
  await assert.rejects(
    update("docs", {
      source: "http",
      token: "",
      keepToken: true,
      files: [{ path: "r2", value: "https://other.invalid/b" }],
    }),
    /站点地址已变化/,
  );
  await update("docs", {
    source: "http",
    token: "",
    files: [{ path: "r2", value: "https://other.invalid/b" }],
  });
  assert.equal(
    (await request("inspect-grant", { id: "docs" })).grantDetail.hasToken,
    undefined,
  );

  await change("bucket", {
    source: "s3",
    bucket: "demo",
    region: "us-east-1",
    prefix: "v1",
    endpoint: "https://s3.example.invalid",
    user: "ak-1",
    secret,
    writable: true,
  });
  const inspectedS3 = await request("inspect-grant", { id: "bucket" });
  assert.equal(inspectedS3.grantDetail.hasSecret, true);
  assert.equal(inspectedS3.grantDetail.options.prefix, "v1");
  assert.doesNotMatch(JSON.stringify(inspectedS3), /top-secret-token-xyz/);
  await update("bucket", {
    source: "s3",
    bucket: "demo",
    region: "us-east-1",
    prefix: "v2",
    endpoint: "https://s3.example.invalid",
    user: "ak-1",
    secret: "",
    keepSecret: true,
    writable: true,
  });
  assert.equal(
    (await request("inspect-grant", { id: "bucket" })).grantDetail.options.prefix,
    "v2",
  );
  await assert.rejects(
    update("bucket", {
      source: "s3",
      bucket: "demo",
      region: "us-east-1",
      prefix: "v2",
      endpoint: "https://evil.example.invalid",
      user: "ak-1",
      secret: "",
      keepSecret: true,
      writable: true,
    }),
    /服务地址或账号已变化/,
  );

  // 4. Dependency cycle prevention and fixed deployment grant protection.
  await change("sub1", { source: "sub", parent: "notes", prefix: "a" });
  await change("sub2", { source: "sub", parent: "sub1", prefix: "b" });
  await assert.rejects(
    update("sub1", { source: "sub", parent: "sub2", prefix: "a" }),
    /循环依赖/,
  );
  await assert.rejects(
    update("sub1", { source: "sub", parent: "sub1", prefix: "a" }),
    /已授权/,
  );
  // Renaming a referenced owner volume rewrites dependent views seamlessly.
  await update("notes", {
    source: "memory",
    nextName: "notes2",
    writable: true,
    files: [{ path: "a.txt", value: "v2-secret-note" }],
  });
  const renamedSub1 = await request("inspect-grant", { id: "sub1" });
  assert.equal(renamedSub1.grantDetail.options.parent, "notes2");

  await host.close();
  const base = join(root, "base.toml");
  await writeFile(
    base,
    serialize({ mounts: { fixed: { type: "directory", path: input } } }),
  );
  const managed = create({
    base,
    allowVolumeManagement: true,
    allowAdminMountEdit: false,
  });
  try {
    const state = await managed.request({ op: "load", scope });
    assert.equal(
      state.management.mounts.find((m) => m.name === "fixed").editable,
      undefined,
    );
    await assert.rejects(
      managed.request({ op: "inspect-grant", scope, id: "fixed" }),
      /管理员/,
    );
    await assert.rejects(
      managed.request({
        op: "update-grant",
        scope,
        id: "fixed",
        revision: state.management.volumeRevision,
        text: JSON.stringify({
          source: "folder",
          path: other,
          writable: true,
          bind: false,
        }),
      }),
      /管理员/,
    );
  } finally {
    await managed.close();
  }

  // 5. With allowVolumeManagement enabled (default allowAdminMountEdit), owner can inspect, update and rename fixed base mounts in place.
  await writeFile(
    base,
    serialize({
      limits: { timeout: 60 },
      mounts: {
        fixed: { type: "directory", path: input, mode: "sync", writable: false },
      },
    }),
  );
  const editableAdmin = create({
    base,
    allowVolumeManagement: true,
  });
  try {
    const loaded = await editableAdmin.request({ op: "load", scope });
    const fixedGrant = loaded.management.mounts.find((m) => m.name === "fixed");
    assert.equal(fixedGrant.editable, true);
    const detail = await editableAdmin.request({
      op: "inspect-grant",
      scope,
      id: "fixed",
    });
    assert.equal(detail.grantDetail.admin, true);
    assert.equal(detail.grantDetail.path, input);
    assert.equal(detail.grantDetail.writable, false);
    assert.equal(detail.grantDetail.bind, false);
    const updated = await editableAdmin.request({
      op: "update-grant",
      scope,
      id: "fixed",
      revision: detail.grantDetail.revision,
      text: JSON.stringify({
        source: "folder",
        nextName: "fixed2",
        path: other,
        writable: true,
        bind: true,
      }),
    });
    const afterGrant = updated.management.mounts.find(
      (m) => m.name === "fixed2",
    );
    assert.equal(
      updated.management.mounts.some((m) => m.name === "fixed"),
      false,
    );
    assert.equal(afterGrant.path, other);
    assert.equal(afterGrant.writable, true);
    assert.equal(afterGrant.bind, true);
    assert.equal(updated.ceilings.timeout, 60);
    await assert.rejects(
      editableAdmin.request({
        op: "update-grant",
        scope,
        id: "fixed2",
        revision: detail.grantDetail.revision,
        text: JSON.stringify({
          source: "folder",
          path: input,
          writable: false,
          bind: false,
        }),
      }),
      /重新加载/,
    );
    await assert.rejects(
      editableAdmin.request({
        op: "update-grant",
        scope,
        id: "fixed2",
        revision: (
          await editableAdmin.request({
            op: "inspect-grant",
            scope,
            id: "fixed2",
          })
        ).grantDetail.revision,
        text: JSON.stringify({
          source: "memory",
          writable: false,
          bind: false,
        }),
      }),
      /管理员目录仅支持/,
    );
  } finally {
    await editableAdmin.close();
  }
});
