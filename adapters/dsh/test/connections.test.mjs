import assert from "node:assert/strict";
import {
  mkdtemp,
  readdir,
  readFile,
  rm,
  stat,
  writeFile,
} from "node:fs/promises";
import { createServer } from "node:http";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import { SandboxHost } from "../dist/index.js";
import { checked, decode, dshInitial, serialize } from "@best-sandbox/ui/model";

async function setup(t, options = {}) {
  const directory = await mkdtemp(join(tmpdir(), "bs-connections-"));
  const hosts = [];
  t.after(async () => {
    try {
      for (const host of hosts) await host.close();
    } finally {
      await rm(directory, { force: true, recursive: true });
    }
  });
  const open = (opts = {}) => {
    const host = new SandboxHost({
      directory,
      mode: "native",
      ...options,
      ...opts,
    });
    hosts.push(host);
    const call = (op = "load", args = {}) =>
      host.request({ scope: "global", op, ...args });
    return { host, call };
  };
  return { ...open(), open, directory };
}
const draft = (type) =>
  serialize({
    cwd: dshInitial.cwd,
    mounts: dshInitial.mounts,
    backend: { type },
  });
const save = (snapshot, id, settings, apiKey) => ({
  revision: snapshot.management.connections.revision,
  id,
  text: JSON.stringify({ settings, apiKey }),
});

test("owner connections keep secrets out of scopes and diagnostics, rotate credentials, support Cube discovery and reopen", async (t) => {
  const { call, directory, open } = await setup(t);
  const server = createServer((req, res) => {
    if (
      req.url.startsWith("/v2/templates") &&
      req.headers["x-api-key"] === "fake-v2"
    )
      res
        .writeHead(200, { "Content-Type": "application/json" })
        .end(JSON.stringify([{ templateID: "t", names: ["sample"] }]));
    else res.writeHead(403).end(JSON.stringify({ message: "fake-v1" }));
  });
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  t.after(() => server.close());
  const endpoint = "http://127.0.0.1:" + server.address().port;
  const settings = {
    endpoint,
    sandbox_url: endpoint,
    template: "t",
    volume_mode: "sync",
  };
  const initial = await call();
  assert.equal(initial.management.connections.entries.cube, null);
  assert.equal(initial.management.connections.entries.agentenv, undefined);
  await assert.rejects(
    call("save-backend", save(initial, "cube", settings)),
    /API Key/,
  );
  const before = await call(
    "save-backend",
    save(initial, "cube", settings, "fake-v1"),
  );
  assert.deepEqual(before.management.connections.entries.cube, settings);
  assert.doesNotMatch(JSON.stringify(before), /fake-v1|api_key_file|\.key"/);
  const keys = async () =>
    (await readdir(directory)).filter((x) => x.endsWith(".key"));
  const [first] = await keys();
  if (process.platform !== "win32") {
    for (const name of [first, "connections.toml"])
      assert.equal((await stat(join(directory, name))).mode & 0o777, 0o600);
  }
  await assert.rejects(
    call("templates"),
    (e) => !/fake-v1/.test(e.message) && /Cube/.test(e.message),
  );
  await assert.rejects(
    call("save-backend", save(initial, "cube", settings, "fake-v2")),
    /重新加载/,
  );
  await assert.rejects(
    call(
      "save-backend",
      save(before, "cube", {
        ...settings,
        sandbox_url: "https://other.invalid",
      }),
    ),
    /API Key/,
  );
  await assert.rejects(
    call(
      "save-backend",
      save(before, "cube", { ...settings, max_instances: 0 }, "fake-bad"),
    ),
  );
  assert.deepEqual(await keys(), [first]);
  const updated = await call(
    "save-backend",
    save(before, "cube", settings, "fake-v2"),
  );
  const files = await keys();
  assert.equal(files.length, 1);
  assert.notEqual(first, files[0]);
  const restart = open().call;
  assert.deepEqual((await restart("templates")).templates.items, [
    { id: "t", names: ["sample"] },
  ]);
  const edited = await restart(
    "save-backend",
    save(updated, "cube", { ...settings, template: "new" }),
  );
  assert.deepEqual(await keys(), files);
  const text = draft("cube");
  assert.throws(() => checked(text, undefined, false, true), /请填写/);
  const saved = await restart("save", { text, revision: edited.revision });
  const preview = await restart("preview", { text: saved.text });
  assert.doesNotMatch(
    saved.text + preview.effectiveText,
    /fake-|api_key|127\.0\.0\.1|connection-/,
  );
  assert.doesNotMatch(
    await readFile(join(directory, "connections.toml"), "utf8"),
    /fake-/,
  );
  assert.equal(decode(preview.effectiveText).backend.type, "cube");
  await restart("check", { text: preview.effectiveText });
  assert.equal(
    (await open({ ownerKey: "other" }).call()).management.connections.entries
      .cube,
    null,
  );
  const deleted = await restart("remove-backend", {
    id: "cube",
    revision: edited.management.connections.revision,
  });
  assert.equal(deleted.management.cube, false);
  assert.deepEqual(await keys(), []);
  await assert.rejects(restart("check", { text }), /请填写|授权/);
});

test("owner settings cannot override administrator connections, custom commands or private credential paths", async (t) => {
  const { call, directory, open } = await setup(t);
  const s = await call();
  const endpoint = "https://control.example.invalid";
  const cube = { template: "t", endpoint, sandbox_url: endpoint };
  for (const [id, settings] of [
    ["docker", { image: "-it" }],
    ["microvm", { host: "-oBadOption" }],
    ["microvm", { host: "host", ssh: "/custom" }],
    ["microvm", { host: "host", identity_file: "/custom" }],
    ["microvm", { host: "host", port: 65536 }],
    ["cube", { ...cube, endpoint: "http://control.example.invalid" }],
    ["cube", { ...cube, sandbox_url: "https://user@guest.example.invalid" }],
    ["cube", { ...cube, endpoint: endpoint + "?key=x" }],
    ["e2b", { template: "t", api_key_file: "/custom" }],
    ["agentenv", { template: "t" }],
  ])
    await assert.rejects(
      call(
        "save-backend",
        save(
          s,
          id,
          settings,
          ["cube", "e2b"].includes(id) ? "test-only" : undefined,
        ),
      ),
      id,
    );
  await assert.rejects(
    call("save-backend", {
      ...save(s, "cube", {}),
      text: '{"apiKey":"fake"}bad',
    }),
    (e) => !e.message.includes("fake"),
  );
  await assert.rejects(call("test-backend", { id: "local" }), /请选择/);
  const next = await call(
    "save-backend",
    save(s, "microvm", { host: "dev@guest.invalid", port: 2222 }),
  );
  await call("check", { text: draft("microvm") });
  await assert.rejects(
    call("check", {
      text: serialize({
        backend: { type: "microvm", microvm: { host: "other.invalid" } },
      }),
    }),
    /批准/,
  );
  const base = join(directory, "fixed.toml");
  await writeFile(base, '[sandbox.backend.microvm]\nhost="pinned.invalid"');
  const fixed = open({ base }).call;
  assert.equal((await fixed()).management.connections, undefined);
  await fixed("check", { text: draft("microvm") });
  await assert.rejects(
    fixed("save-backend", save(next, "docker", { image: "node:24" })),
    /管理员/,
  );
  const mixed = open({ base, allowBackendManagement: true }).call;
  const view = await mixed();
  assert.equal(view.management.connections.entries.microvm, undefined);
  assert.doesNotMatch(JSON.stringify(view), /guest.invalid|pinned.invalid/);
  await assert.rejects(
    mixed("remove-backend", save(view, "microvm", {})),
    /管理员/,
  );
  await mixed(
    "save-backend",
    save(view, "e2b", { template: "demo" }, "test-only"),
  );
  const provider = open({
    mode: "provider",
    allowBackendManagement: true,
  }).call;
  assert.equal(
    (await provider()).management.connections.entries.agentenv,
    null,
  );
});

test("changing a saved connection needs released instances and keeps other sessions local", async (t) => {
  const { call, host, directory } = await setup(t);
  const saved = await call(
    "save-backend",
    save(await call(), "microvm", { host: "guest.invalid" }),
  );
  for (const sessionId of ["one", "two"])
    host.attach({
      sessionId,
      workspaceRoot: directory,
      mode: "workspace-write",
    });
  const scope = "session:one";
  const { revision } = await call("load", { scope });
  await call("save", { scope, revision, text: draft("microvm") });
  assert.notEqual(
    (await call("load", { scope: "session:two" })).text,
    draft("microvm"),
  );
  // Opening a lazy session must never establish an SSH connection.
  const id = await host.withSession("one", async (w) => w.stats.id);
  const req = save(saved, "microvm", { host: "other.invalid" });
  await assert.rejects(call("save-backend", req), /先释放/);
  await assert.rejects(call("remove-backend", req), /先释放/);
  await call("release", { id });
  await call("remove-backend", req);
});

test("Cube probe sends selected template to the configured control plane, never echoes a provider error", async (t) => {
  const { call } = await setup(t);
  const calls = [];
  const server = createServer(async (req, res) => {
    let raw = "";
    for await (const chunk of req) raw += chunk;
    calls.push({ url: req.url, secret: req.headers["x-api-key"], raw });
    res
      .writeHead(401, { "Content-Type": "application/json" })
      .end(JSON.stringify({ message: "rejected fake-test-key" }));
  });
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  t.after(() => server.close());
  const endpoint = "http://127.0.0.1:" + server.address().port;
  const settings = {
    endpoint,
    sandbox_url: endpoint,
    template: "node-linux",
    volume_mode: "sync",
  };
  await call(
    "save-backend",
    save(await call(), "cube", settings, "fake-test-key"),
  );
  assert.equal(calls.length, 0);
  await assert.rejects(
    call("test-backend", { id: "cube", text: "ignored-draft" }),
    (error) => !error.message.includes("fake-test-key"),
  );
  assert.equal(calls.length, 1);
  assert.equal(calls[0].url, "/v2/sandboxes");
  assert.equal(calls[0].secret, "fake-test-key");
  assert.match(calls[0].raw, /node-linux/);
  assert.doesNotMatch(calls[0].raw, /ignored-draft/);
  assert.equal((await call()).instances.length, 0);
});

test("draft Cube templates are bounded, credential isolated, paginated and never persisted", async (t) => {
  const { call, directory, open } = await setup(t);
  const calls = [];
  let mode = "v2";
  const server = createServer((req, res) => {
    const url = new URL(req.url, "http://localhost");
    calls.push(url.pathname);
    if (req.headers["x-api-key"] !== "test-token")
      return res.writeHead(403).end();
    if (mode === "redirect")
      return res.writeHead(302, { Location: "/leaked" }).end();
    if (mode === "echo")
      return res.end(
        JSON.stringify([{ templateID: "ok", names: ["test-token"] }]),
      );
    if (mode === "native" && url.pathname === "/v2/templates")
      return res.writeHead(404).end();
    if (url.pathname === "/templates")
      return res.end(
        JSON.stringify([
          {
            templateID: "t",
            aliases: ["name"],
            status: "READY",
            memoryMB: 2048,
          },
        ]),
      );
    if (!url.searchParams.has("nextToken")) {
      res.setHeader("x-next-token", "next+page");
      return res.end(
        JSON.stringify([
          { templateID: "first", names: ["a"], buildStatus: "building" },
        ]),
      );
    }
    if (
      mode === "late-error" ||
      url.searchParams.get("nextToken") !== "next+page"
    )
      return res.writeHead(404).end();
    res.end(
      JSON.stringify([
        {
          templateID: "second",
          names: ["b"],
          buildStatus: "ready",
          cpuCount: 2,
          diskSizeMB: 4096,
          ignored: "test-token",
        },
      ]),
    );
  });
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  t.after(() => server.close());
  const endpoint = "http://127.0.0.1:" + server.address().port;
  const revision = (await call()).management.connections.revision;
  const request = {
    revision,
    text: JSON.stringify({ endpoint, apiKey: "test-token" }),
  };
  const first = await call("templates", request);
  assert.deepEqual(first.templates, {
    items: [
      { id: "first", names: ["a"], status: "BUILDING" },
      {
        id: "second",
        names: ["b"],
        status: "READY",
        cpuCount: 2,
        diskSizeMB: 4096,
      },
    ],
    more: false,
  });
  assert.doesNotMatch(JSON.stringify(first), /test-token|next\+page/);
  mode = "native";
  assert.deepEqual((await call("templates", request)).templates.items, [
    { id: "t", names: ["name"], status: "READY", memoryMB: 2048 },
  ]);
  for (mode of ["redirect", "echo", "late-error"]) {
    calls.length = 0;
    await assert.rejects(
      call("templates", request),
      (e) => !e.message.includes("test-token"),
    );
    assert.ok(calls.every((p) => p === "/v2/templates"));
  }
  assert.deepEqual(await readdir(directory), []);
  const base = join(directory, "fixed.toml");
  await writeFile(
    base,
    '[sandbox.backend.cube]\ntemplate="admin"\nendpoint="https://example.invalid"\nsandbox_url="https://guest.invalid"\napi_key_file=' +
      JSON.stringify(join(directory, "key")),
  );
  calls.length = 0;
  await assert.rejects(
    open({ base, allowBackendManagement: true }).call("templates", request),
  );
  await assert.rejects(call("templates", { ...request, revision: "stale" }));
  await assert.rejects(
    call("templates", { revision, text: JSON.stringify({ endpoint }) }),
  );
  assert.equal(calls.length, 0);
});

test("only confirmed idle instances migrate, preserving workspaces and refusing stale, busy and invalid switches", async (t) => {
  const { host, call, directory } = await setup(t);
  const endpoint = "https://control.example.invalid";
  const config = {
    endpoint,
    sandbox_url: "https://guest.example.invalid",
    template: "v1",
    volume_mode: "sync",
  };
  const saved = await call(
    "save-backend",
    save(await call(), "cube", config, "fake-key"),
  );
  await call("save", { revision: saved.revision, text: draft("cube") });
  const worlds = [];
  for (const sessionId of ["first", "second"]) {
    host.attach({
      sessionId,
      workspaceRoot: directory,
      mode: "workspace-write",
    });
    const world = await host.withSession(sessionId, async (w) => w);
    await world.session.vfs.writeFile("/workspace/id", sessionId);
    worlds.push(world);
  }
  const ids = worlds.map((w) => w.stats.id);
  const change = (release, template = "v2") =>
    call("save-backend", {
      id: "cube",
      revision: saved.management.connections.revision,
      text: JSON.stringify({ settings: { ...config, template }, release }),
    });
  await assert.rejects(change(ids.slice(1)), /已变化/);
  await assert.rejects(change(ids, ""));
  host.beginTurn("second");
  await assert.rejects(change(ids), /先结束/);
  host.endTurn("second");
  assert.equal((await call()).instances.length, 2);
  assert.equal(
    (await call()).management.connections.entries.cube.template,
    "v1",
  );
  const oldSave = worlds[0].journal.save;
  worlds[0].journal.save = async () => {
    throw Error("checkpoint failed");
  };
  await assert.rejects(change(ids), /checkpoint failed/);
  worlds[0].journal.save = oldSave;
  assert.equal(
    (await call()).management.connections.entries.cube.template,
    "v1",
  );
  const result = await change(ids);
  assert.equal(result.instances.length, 0);
  assert.equal(result.management.connections.entries.cube.template, "v2");
  for (const id of ["first", "second"]) {
    const w = await host.withSession(id, async (w) => w);
    assert.equal(ids.includes(w.stats.id), false);
    assert.equal(await w.session.vfs.readFile("/workspace/id"), id);
  }
});
