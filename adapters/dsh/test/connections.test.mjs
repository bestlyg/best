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
import { checked, serialize } from "@best-sandbox/ui/model";

async function setup(t, options = {}) {
  const directory = await mkdtemp(join(tmpdir(), "bs-connections-"));
  t.after(() => rm(directory, { force: true, recursive: true }));
  const open = (opts = {}) => {
    const host = new SandboxHost({
      directory,
      mode: "native",
      ...options,
      ...opts,
    });
    t.after(() => host.close());
    const call = (op = "load", args = {}) =>
      host.request({ scope: "global", op, ...args });
    return { host, call };
  };
  return { ...open(), open, directory };
}
const draft = (type) => serialize({ backend: { type } });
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
  assert.throws(() => checked(text), /请填写/);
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
  assert.equal(checked(preview.effectiveText, ["cube"]).backend.type, "cube");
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
  await writeFile(base, '[backend.microvm]\nhost="pinned.invalid"');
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
