import { createServer } from "node:http";
import test from "node:test";
import assert from "node:assert/strict";
import { SandboxHost, CubeAdmin } from "../dist/index.js";
import { inherited, saveTurn } from "../dist/exec-host.js";
import { workspaceAction } from "../dist/artifacts.js";
import { mkdtemp, rm, writeFile, readFile, readdir } from "node:fs/promises";
import { tmpdir, hostname } from "node:os";
import { join } from "node:path";
import { createHash } from "node:crypto";
import { Sandbox } from "e2b";
import { MemoryVolume, VolumeCapabilities } from "best-vfs";
import {
  decode,
  serialize,
  checked,
  dshInitial,
} from "@best-sandbox/ui/model";

async function setup(t, opts = {}, globalToml) {
  const directory = await mkdtemp(join(tmpdir(), "bs-state-"));
  if (globalToml) await writeFile(join(directory, "global.toml"), globalToml);
  const host = new SandboxHost({ directory, ...opts });
  t.after(async () => {
    try {
      await host.close();
    } finally {
      await rm(directory, { recursive: true, force: true });
    }
  });
  const attach = (
    sessionId,
    mode = "workspace-write",
    parent,
    share,
    version,
  ) =>
    host.attach(
      { sessionId, mode, workspaceRoot: directory },
      parent,
      share,
      version,
    );
  const call = (name, op, id, text, revision) =>
    workspaceAction(host, {
      scope: "session:" + name,
      op: "workspace/" + op,
      id,
      text,
      revision,
    });
  return { host, attach, call, directory };
}
test("pool shares a backend, not private workspace; fork at a specific turn, subagent references and resume", async (t) => {
  const { host, attach, call } = await setup(t);
  attach("a");
  attach("b");
  const [a, b] = await Promise.all(
    ["a", "b"].map((id) => host.withSession(id, async (w) => w)),
  );
  assert.equal(a.box, b.box);
  assert.notEqual(a.session, b.session);
  const { version } = await call("a", "upload", "f", btoa("one"));
  await assert.rejects(call("b", "download", "/workspace/f"));
  await call("a", "upload", "g", btoa("two"));
  attach("side", "workspace-write", "a", false, version);
  assert.equal(
    atob((await call("side", "download", "/workspace/f")).data),
    "one",
  );
  await assert.rejects(call("side", "download", "/workspace/g"));
  attach("child", "workspace-write", "a", true);
  assert.throws(() => attach("reader", "read-only", "a", true));
  await host.disposeSession("a");
  assert.equal(
    atob((await call("child", "download", "/workspace/g")).data),
    "two",
  );
  await host.disposeSession("child");
  assert.equal(await host.live("a"), undefined);
  attach("a");
  assert.equal(atob((await call("a", "download", "/workspace/g")).data), "two");
  await call("a", "restore", version);
  await assert.rejects(call("a", "download", "/workspace/g"));
  await call("a", "empty");
  await call("a", "erase-history");
  await assert.rejects(call("a", "restore", version));
  attach("ro", "read-only");
  await assert.rejects(call("ro", "upload", "file", ""), /只读/);
  await assert.rejects(call("ro", "restore", version), /只读/);
});
test("stale docked tabs cannot start another instance or mutate a replacement", async (t) => {
  const { host, attach, call } = await setup(t);
  attach("pinned");
  const { stats } = await call("pinned", "list");
  const stale = (op) =>
    workspaceAction(host, {
      scope: "session:pinned",
      op: "workspace/" + op,
      instanceId: stats.id,
    });
  await host.release("session:pinned", stats.id);
  await assert.rejects(stale("list"), /实例已变化/);
  assert.equal(await host.live("pinned"), undefined);
  await call("pinned", "upload", "keep.txt", btoa("kept"));
  await assert.rejects(stale("empty"), /实例已变化/);
  assert.equal(
    atob((await call("pinned", "download", "/workspace/keep.txt")).data),
    "kept",
  );
});
test("trusted presets, pinned downloads, LRU, job deferral and owner limits", async (t) => {
  const { host, attach, call } = await setup(t, {
    ownerKey: "tenant",
    maxInstances: 1,
    presets: { local: '[sandbox.backend]\ntype="local"' },
  });
  attach("a");
  attach("b");
  await assert.rejects(call("a", "route", "local", "sandbox"), /沙盒配置/);
  const { revision } = await host.request({ op: "load", scope: "global" });
  const enable = (defaultHost) =>
    host.request({
      op: "save",
      scope: "global",
      revision,
      text: serialize({
        ...dshInitial,
        routing: { default_host: defaultHost, show_switcher: true },
      }),
    });
  await assert.rejects(enable("local"), /未允许/);
  await enable("sandbox");
  await assert.rejects(call("a", "route", "untrusted", "sandbox"), /未知环境/);
  await call("a", "route", "local", "sandbox");
  const { version } = await call("a", "upload", "a", btoa("ab"));
  await assert.rejects(call("a", "route", "local", "sandbox"), /实例已变化/);
  await assert.rejects(call("a", "download", "/workspace/a", "1", "old"));
  await assert.rejects(call("a", "upload", "../escape", btoa("ab")));
  const a = await host.live("a");
  let stopped = false;
  a.stop = async () => {
    stopped = true;
  };
  await saveTurn(
    host,
    { id: "a" },
    { jobs: { list: () => [{ status: "running" }] } },
  );
  assert.equal(stopped, false);
  await assert.rejects(call("b", "list"), /容量/);
  delete a.stop;
  await call("b", "list");
  assert.equal(await host.live("a"), undefined);
  assert.equal(atob((await call("a", "download", "/workspace/a")).data), "ab");
  const record = {
    type: "plugin:best-sandbox/checkpoint",
    ignorable: true,
    data: { id: "a", version },
  };
  assert.equal(
    (await inherited({ seq: 1, readEvents: async () => [record] })).version,
    version,
  );
});
test("Cube template discovery accepts a bounded native list only on first-page 404", async (t) => {
  const { directory } = await setup(t);
  const base = join(directory, "base.toml"),
    key = join(directory, "key");
  const calls = [];
  let status = 404;
  let rows = [{ templateID: "test-id", aliases: ["demo"] }];
  const server = createServer((req, res) => {
    const path = new URL(req.url, "http://localhost").pathname;
    calls.push(path);
    res.setHeader("Content-Type", "application/json");
    if (req.headers["x-api-key"] !== "test-only") res.writeHead(401).end("{}");
    else if (path === "/v2/templates" && status === 200)
      res.end(JSON.stringify([{ templateID: "t", names: ["alias"] }]));
    else if (path === "/v2/templates")
      res.writeHead(status).end('{"message":"unavailable"}');
    else if (path === "/templates") res.end(JSON.stringify(rows));
    else res.writeHead(400).end("{}");
  });
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  t.after(() => server.close());
  const endpoint = "http://127.0.0.1:" + server.address().port;
  await writeFile(key, "test-only");
  await writeFile(
    base,
    `[sandbox.backend.cube]
endpoint="${endpoint}"
sandbox_url="${endpoint}"
template="test-id"
api_key_file=${JSON.stringify(key)}
`,
  );
  const admin = new CubeAdmin(directory, base);
  assert.deepEqual(await admin.templates(), {
    items: [{ id: "test-id", names: ["demo"] }],
    more: false,
  });
  assert.deepEqual(calls.splice(0), ["/v2/templates", "/templates"]);
  status = 200;
  assert.deepEqual((await admin.templates()).items, [
    { id: "t", names: ["alias"] },
  ]);
  assert.deepEqual(calls.splice(0), ["/v2/templates"]);
  const panel = new SandboxHost({ directory, base });
  t.after(() => panel.close());
  const result = await panel.request({ op: "templates", scope: "global" });
  assert.equal(result.management.cube, true);
  assert.deepEqual(result.templates.items, [{ id: "t", names: ["alias"] }]);
  assert.doesNotMatch(JSON.stringify(result), /test-only|api_key_file/);
  assert.deepEqual(calls.splice(0), ["/v2/templates"]);
  status = 403;
  await assert.rejects(admin.templates());
  assert.deepEqual(calls.splice(0), ["/v2/templates"]);
  status = 404;
  rows = [{ templateID: "../invalid" }];
  await assert.rejects(admin.templates(), /Invalid Cube template/);
  rows = Array.from({ length: 1001 }, (_, i) => ({ templateID: "id-" + i }));
  const page = await admin.templates();
  assert.equal(page.items.length, 1000);
  assert.equal(page.more, true);
  rows = [{ templateID: "test", aliases: ["a".repeat(4 << 20)] }];
  await assert.rejects(admin.templates(), /too large/);
});
test("Cube orphan cleanup requires a dead local owner, matching creation time and confirmation", async (t) => {
  const { directory } = await setup(t);
  const base = join(directory, "base.toml"),
    key = join(directory, "key"),
    endpoint = "https://example.invalid";
  await writeFile(key, "dummy");
  await writeFile(
    base,
    '[sandbox.backend.cube]\nendpoint="' +
      endpoint +
      '"\nsandbox_url="' +
      endpoint +
      '"\ntemplate="t"\napi_key_file=' +
      JSON.stringify(key),
  );
  const admin = new CubeAdmin(directory, base);
  const path = join(
    directory,
    "cube",
    createHash("sha256")
      .update(JSON.stringify([hostname(), endpoint]))
      .digest("hex"),
  );
  const startedAt = new Date(Date.now() - 120000);
  t.mock.method(Sandbox, "getInfo", async (id) => ({
    sandboxId: id,
    startedAt: id === "different" ? new Date() : startedAt,
  }));
  const kill = t.mock.method(Sandbox, "kill", async () => true);
  for (const id of ["mine", "different", "active"]) {
    admin.track(endpoint, id);
    const f = join(path, id + ".json");
    const r = JSON.parse(await readFile(f));
    if (id !== "active") r.pid = 2147483647;
    r.at = Number(startedAt);
    await writeFile(f, JSON.stringify(r));
  }
  const panel = new SandboxHost({ directory, base });
  t.after(() => panel.close());
  const result = await panel.request({
    op: "reconcile",
    scope: "global",
    text: '["mine"]',
  });
  assert.deepEqual(result.reconciliation.pending, ["mine"]);
  assert.deepEqual(result.reconciliation.unknown, ["different"]);
  assert.deepEqual((await admin.reconcile()).pending, ["mine"]);
  assert.equal(kill.mock.callCount(), 0);
  assert.deepEqual(
    (await admin.reconcile(["mine", "different", "active", "unknown"])).removed,
    ["mine"],
  );
  assert.equal(kill.mock.callCount(), 1);
  assert.equal((await readdir(path)).length, 2);
});
test("a restricted view cannot replace the complete checkpoint with a filtered copy", async (t) => {
  const { host, attach, call } = await setup(t, {
    presets: {
      hidden:
        '[sandbox]\ndefault_permissions="p"\n[sandbox.permissions.p.filesystem]\ndeny_read=["/workspace/private"]',
      normal: '[sandbox.backend]\ntype="local"',
    },
  });
  attach("a");
  await call("a", "upload", "private", btoa("private"));
  await host.release("session:a");
  host.select("a", "hidden");
  await assert.rejects(call("a", "download", "/workspace/private"));
  await host.release("session:a");
  host.select("a", "normal");
  assert.equal(
    atob((await call("a", "download", "/workspace/private")).data),
    "private",
  );
});

test("permission changes preserve committed files, never widen a shared child's access or replay work", async (t) => {
  const { host, attach, call, directory } = await setup(t);
  attach("parent");
  attach("child", "workspace-write", "parent", true);
  await call("parent", "upload", "saved", btoa("before"));
  const old = await host.live("parent");
  const started = Promise.withResolvers(),
    finish = Promise.withResolvers();
  const operation = host.bound("parent", false, async (w) => {
    started.resolve();
    await finish.promise;
    assert.equal(w.policy.mode, "workspace-write");
    await host.bound("parent", true, async (pinned) => {
      assert.equal(pinned, old);
      await pinned.session.vfs.writeFile("/workspace/saved", "after");
    });
  });
  await started.promise;
  host.setMode("parent", "danger-full-access");
  assert.equal(await host.live("parent"), old);
  await assert.rejects(
    host.bound("parent", true, async () => {}),
    /旧进程/,
  );
  finish.resolve();
  await operation;
  await host.ready("parent");
  await assert.rejects(host.ready("child"), /权限/);
  await assert.rejects(call("child", "download", "/workspace/saved"), /权限/);
  const saved = () =>
    call("parent", "download", "/workspace/saved").then((r) => atob(r.data));
  assert.equal(await saved(), "after");
  const full = await host.live("parent");
  assert.notEqual(full, old);
  assert.equal(full.policy.mode, "danger-full-access");
  host.setMode("child", "danger-full-access");
  assert.equal(await host.withSession("child", async (w) => w), full);
  host.setMode("child", "read-only");
  await assert.rejects(host.ready("child"), /权限/);
  assert.equal(await saved(), "after");
  assert.equal((await host.live("parent")).policy.mode, "danger-full-access");
  host.setMode("parent", "read-only");
  await host.ready("child");
  await assert.rejects(
    host.run(
      {
        sessionId: "parent",
        mode: "danger-full-access",
        workspaceRoot: directory,
      },
      async () => {},
    ),
    /权限/,
  );
  await assert.rejects(call("parent", "upload", "saved", btoa("no")), /只读/);
  assert.equal(await saved(), "after");
});

test(
  "downgrade preempts a queued upgrade and revokes running scripts without waiting for turn end",
  { timeout: 7500 },
  async (t) => {
    const started = Promise.withResolvers();
    const { host, attach, call } = await setup(t, {
      prepare: () => {
        started.resolve();
        return {};
      },
    });
    attach("a");
    await call("a", "upload", "saved", btoa("committed"));
    const w = await host.live("a");
    host.beginTurn("a");
    const task = host.bound("a", false, async () =>
      w.session.bash("sleep 30; echo late > saved"),
    );
    const outcome = task.catch(() => undefined);
    await started.promise;
    host.setMode("a", "danger-full-access");
    await new Promise((resolve) => setTimeout(resolve, 55));
    host.setMode("a", "read-only");
    await host.ready("a");
    assert.equal(host.lastReason("a"), "permission_revoked");
    assert.notEqual((await outcome)?.exitCode, 0);
    assert.equal(
      atob((await call("a", "download", "/workspace/saved")).data),
      "committed",
    );
    assert.equal((await host.live("a")).policy.mode, "read-only");
    host.endTurn("a");
  },
);

test(
  "background shells drain on upgrade, while ordinary turn ownership does not block",
  { timeout: 5000 },
  async (t) => {
    const directory = await mkdtemp(join(tmpdir(), "bs-job-permission-"));
    let running = true;
    const host = new SandboxHost(
      { directory },
      (id, shellOnly) => id === "job" && (!shellOnly || running),
    );
    t.after(async () => {
      await host.close();
      await rm(directory, { recursive: true, force: true });
    });
    host.attach({
      sessionId: "job",
      mode: "workspace-write",
      workspaceRoot: directory,
    });
    const old = await host.withSession("job", async (w) => w);
    host.beginTurn("job");
    host.setMode("job", "danger-full-access");
    await new Promise((resolve) => setTimeout(resolve, 100));
    assert.equal(await host.live("job"), old);
    running = false;
    await host.ready("job");
    assert.equal(await host.live("job"), undefined);
    assert.equal(host.lastReason("job"), undefined);
    host.endTurn("job");
  },
);

test("a checkpoint failure blocks the next step and leaves no old privileged world", async (t) => {
  const { host, attach, call } = await setup(t);
  attach("a", "danger-full-access");
  await call("a", "upload", "f", btoa("saved"));
  const w = await host.live("a");
  t.mock.method(w.journal, "save", async () => {
    throw Error("disk full");
  });
  host.setMode("a", "read-only");
  await assert.rejects(host.ready("a"), /检查点/);
  assert.equal(await host.live("a"), undefined);
  await assert.rejects(call("a", "download", "/workspace/f"), /检查点/);
});

test("explicit shared forks, scoped preparation, invalidation and restore", async (t) => {
  const reasons = [];
  const { host, attach, call } = await setup(t, {
    forkPolicy: "share",
    prepare: async (target) => ({ env: { SOURCE_ID: target.session } }),
    onInvalidated: (_, e) => reasons.push(e.reason),
  });
  attach("parent");
  await call("parent", "upload", "f", btoa("before"));
  attach("fork", "workspace-write", "parent", false);
  assert.equal(host.root("fork"), "session:parent");
  assert.equal(
    atob((await call("fork", "download", "/workspace/f")).data),
    "before",
  );
  await host.withSession("fork", async (w) => {
    assert.equal(
      (await w.session.bash('printf "$SOURCE_ID"')).stdout,
      "session:parent",
    );
  });
  await host.invalidate("fork", "permission_revoked");
  assert.deepEqual(reasons, ["permission_revoked"]);
  assert.equal((await call("parent", "info")).reason, "permission_revoked");
  assert.equal(
    atob((await call("parent", "download", "/workspace/f")).data),
    "before",
  );
  assert.equal((await call("parent", "info")).reason, undefined);
});

test("template allowlist keeps endpoint and network grants locked", async (t) => {
  const dir = await mkdtemp(join(tmpdir(), "bs-templates-"));
  t.after(() => rm(dir, { recursive: true, force: true }));
  const key = join(dir, "key"),
    base = join(dir, "base.toml");
  const preset = (id, url = "https://example.invalid") =>
    '[sandbox.backend]\ntype="cube"\n[sandbox.backend.cube]\ntemplate=' +
    JSON.stringify(id) +
    "\nendpoint=" +
    JSON.stringify(url) +
    '\nsandbox_url="https://guest.invalid"\napi_key_file=' +
    JSON.stringify(key);
  await writeFile(base, preset("small"));
  await writeFile(key, "fixture");
  const { host, attach, call } = await setup(t, {
    base,
    templates: { cube: ["large"] },
    presets: {
      allowed: preset("large"),
      bad: preset("untrusted"),
      host: preset("large", "https://other.invalid"),
      network:
        preset("large") +
        '\n[sandbox.permissions.remote.network]\nmode="allow"',
    },
  });
  for (const name of ["bad", "host", "network", "allowed"]) {
    attach(name);
    host.select(name, name);
    if (name === "allowed") {
      await call(name, "list");
      assert.equal((await call(name, "info")).network, "deny");
    } else await assert.rejects(call(name, "list"), /批准|联网/);
  }
});

test("owner routing needs host permission, a private idle session and explicit selection", async (t) => {
  const locked = await setup(t, { mode: "native" });
  locked.attach("one");
  await assert.rejects(
    locked.call("one", "route", undefined, "local"),
    /未允许/,
  );
  const { host, call, attach } = await setup(t, {
    mode: "native",
    allowLocalHost: true,
  });
  attach("first");
  const initial = await call("first", "info");
  assert.equal(initial.local, true);
  assert.equal(initial.showSwitcher, false);
  await assert.rejects(
    call("first", "route", undefined, "sandbox"),
    /沙盒配置/,
  );
  host.beginTurn("first");
  const { revision } = await host.request({ op: "load", scope: "global" });
  await host.request({
    op: "save",
    scope: "global",
    revision,
    text: serialize({
      ...dshInitial,
      routing: { default_host: "sandbox", show_switcher: true },
    }),
  });
  assert.equal((await call("first", "info")).local, true);
  assert.equal((await call("first", "info")).showSwitcher, true);
  await assert.rejects(
    call("first", "route", undefined, "local"),
    /结束当前任务/,
  );
  host.endTurn("first");
  assert.equal((await call("first", "route", undefined, "local")).local, true);
  await assert.rejects(call("first", "list"), /使用 DSH 本机/);
  await call("first", "route", undefined, "sandbox");
  await call("first", "upload", "keep", btoa("saved"));
  const { instanceId } = await call("first", "info");
  await assert.rejects(
    call("first", "route", undefined, "local", "stale"),
    /实例已变化/,
  );
  const world = await host.live("first");
  const failedSave = t.mock.method(world.journal, "save", async () => {
    throw Error("checkpoint failed");
  });
  await assert.rejects(
    call("first", "route", undefined, "local", instanceId),
    /checkpoint failed/,
  );
  assert.equal(host.local("first"), false);
  assert.equal(await host.live("first"), world);
  failedSave.mock.restore();
  await call("first", "route", undefined, "local", instanceId);
  assert.equal(await host.live("first"), undefined);
  await call("first", "route", undefined, "sandbox");
  assert.equal(
    atob((await call("first", "download", "/workspace/keep")).data),
    "saved",
  );
  await host.release("session:first");
  attach("child", "workspace-write", "first", true);
  for (const id of ["child", "first"])
    await assert.rejects(call(id, "route", undefined, "local"), /共享会话/);
  await host.disposeSession("child");
  await call("first", "route", undefined, "local");
  await host.disposeSession("first");
  attach("first");
  assert.equal((await call("first", "info")).local, false);
});
test("routing is owner-scoped, validated, and applied only to new private sessions", async (t) => {
  const { directory, host, attach, call } = await setup(t, {
    mode: "native",
    allowLocalHost: true,
    ownerKey: "a",
  });
  const before = await host.request({ scope: "global", op: "load" });
  const save = async (value, scope = "global") =>
    host.request({
      scope,
      op: "save",
      revision:
        scope === "global"
          ? before.revision
          : (await host.request({ op: "load", scope })).revision,
      text: serialize({ routing: value }),
    });
  const settings = { default_host: "sandbox", show_switcher: true };
  attach("local");
  host.beginTurn("local");
  host.endTurn("local");
  attach("blank");
  await assert.rejects(save(settings, "session:local"), /全局/);
  await assert.rejects(save({ ...settings, default_host: "root" }));
  await assert.rejects(save({ ...settings, show_switcher: "true" }));
  await assert.rejects(save({ ...settings, allowLocalHost: true }));
  const after = await save(settings);
  assert.equal(host.local("blank"), false);
  assert.deepEqual({ ...decode(after.text).routing }, settings);
  assert.notEqual(after.revision, before.revision);
  await assert.rejects(save(settings), /重新加载/);
  attach("local");
  assert.ok(host.local("local"));
  attach("new");
  assert.equal(host.local("new"), false);
  for (const [key, allowed] of [
    ["a", true],
    ["b", true],
    ["a", false],
  ]) {
    const other = new SandboxHost({
      directory,
      mode: "native",
      allowLocalHost: allowed,
      ownerKey: key,
    });
    t.after(() => other.close());
    const policy = {
      sessionId: "s",
      mode: "workspace-write",
      workspaceRoot: directory,
    };
    other.attach(policy);
    assert.equal(other.local("s"), allowed && key === "b");
    assert.equal(other.routeInfo("s").showSwitcher, allowed && key === "a");
    other.attach(
      { ...policy, sessionId: "saved" },
      undefined,
      false,
      undefined,
      true,
    );
    assert.equal(other.local("saved"), false);
    if (!allowed)
      await assert.rejects(
        other.request({
          scope: "global",
          op: "save",
          revision: after.revision,
          text: serialize({ routing: settings }),
        }),
        /未允许/,
      );
  }
  await call("new", "route", undefined, "sandbox");
  const hidden = await host.request({
    scope: "global",
    op: "save",
    revision: after.revision,
    text: serialize({
      routing: { default_host: "local", show_switcher: false },
    }),
  });
  assert.equal(host.local("new"), false);
  assert.equal(host.local("blank"), true);
  assert.equal(hidden.management.routing.showSwitcher, false);
  await assert.rejects(call("new", "route", undefined, "local"), /沙盒配置/);
  assert.equal((await call("new", "list")).entries.length, 0);
});
test("running local jobs keep host selection locked until completion", async (t) => {
  let busy = true;
  const host = new SandboxHost(
    { mode: "native", allowLocalHost: true },
    () => busy,
  );
  t.after(() => host.close());
  host.attach({
    sessionId: "test",
    workspaceRoot: tmpdir(),
    mode: "read-only",
  });
  assert.throws(() => host.route("test", true), /结束当前任务/);
  busy = false;
  host.route("test", true);
  host.attach(
    { sessionId: "child", workspaceRoot: tmpdir(), mode: "read-only" },
    "test",
    true,
  );
  assert.equal(host.local("child"), true);
  assert.equal(host.root("child"), "session:child");
  busy = true;
  assert.throws(() => host.route("test", false), /结束当前任务/);
  busy = false;
  host.route("test", false);
  host.attach(
    { sessionId: "sandbox-child", workspaceRoot: tmpdir(), mode: "read-only" },
    "test",
    true,
  );
  assert.equal(host.local("sandbox-child"), false);
  assert.equal(host.root("sandbox-child"), "session:test");
  const sandboxDefault = await setup(
    t,
    { mode: "native", allowLocalHost: true },
    serialize({ routing: { default_host: "sandbox", show_switcher: true } }),
  );
  sandboxDefault.attach("manual-local", "read-only");
  sandboxDefault.host.route("manual-local", true);
  sandboxDefault.attach("manual-child", "read-only", "manual-local", true);
  assert.equal(sandboxDefault.host.local("manual-child"), false);
  assert.equal(sandboxDefault.host.root("manual-child"), "session:manual-child");
});
test("management exposes approved directory choices and releases only selected idle instances", async (t) => {
  const { host, attach, call, directory } = await setup(t, { maxInstances: 3 });
  for (const id of ["one", "two", "three"]) {
    attach(id);
    await call(id, "list");
  }
  const snapshot = await host.request({ op: "load", scope: "global" });
  assert.equal(snapshot.management.capacity, 3);
  assert.ok(snapshot.management.backends.includes("local"));
  host.beginTurn("two");
  const ids = snapshot.instances.slice(0, 2).map((i) => i.id);
  const after = await host.request({
    op: "release-idle",
    scope: "global",
    text: JSON.stringify(ids),
  });
  assert.deepEqual(
    after.instances.map((i) => i.scope),
    ["session:two", "session:three"],
  );
  assert.equal(after.instances[0].busy, true);
  await assert.rejects(
    host.request({ op: "release", scope: "global", id: ids[1] }),
    /正在使用/,
  );
  host.endTurn("two");
  const base = join(directory, "base.toml");
  await writeFile(
    base,
    '[sandbox.mounts.repo]\ntype="directory"\npath=' +
      JSON.stringify(directory),
  );
  const admin = new SandboxHost({ base, directory: join(directory, "admin") });
  try {
    const config = await admin.request({ op: "load", scope: "global" });
    assert.deepEqual(config.management.mounts, [
      { name: "repo", path: directory, bind: false, writable: false },
    ]);
    await assert.rejects(
      admin.request({
        op: "save",
        scope: "global",
        revision: config.revision,
        text:
          '[sandbox.mounts.repo]\ntype="directory"\npath=' +
          JSON.stringify(directory) +
          "\nwritable=true",
      }),
      /未授权/,
    );
  } finally {
    await admin.close();
  }
});
test(
  "native macOS diagnostics expose the explicitly granted Node executable only",
  { skip: process.platform !== "darwin" },
  async (t) => {
    const { host, attach } = await setup(t, { mode: "native" });
    const state = await host.request({ op: "load", scope: "global" });
    const probe = await host.request({
      op: "tools",
      scope: "global",
      text: state.text,
    });
    assert.match(probe.notice.split(" · ")[0], /node/);
    attach("mac");
    await host.withSession("mac", async (w) => {
      const result = await w.session.bash("node --version");
      assert.equal(result.exitCode, 0, result.stderr);
      assert.equal(result.stdout.trim(), process.version);
    });
  },
);

test("global TOML previews and saves manager, routing and sandbox together without leaking host fields into scopes", async (t) => {
  const { host, attach, directory } = await setup(t, {
    mode: "native",
    allowLocalHost: true,
  });
  const global = (op = "load", fields = {}) =>
    host.request({ scope: "global", op, ...fields });
  const before = await global();
  assert.equal(before.management.capacity, 16);
  assert.equal(before.management.idleSeconds, 300);
  assert.equal(decode(before.text).routing.default_host, "local");
  attach("test");
  const data = {
    manager: { max_instances: 2, idle_seconds: 37 },
    routing: { default_host: "sandbox", show_switcher: true },
    limits: { timeout: 7 },
    backend: { type: "local" },
  };
  const text = serialize(data);
  const preview = await global("preview", { text });
  assert.equal(decode(preview.effectiveText).manager.idle_seconds, 37);
  assert.equal(decode(preview.effectiveText).routing.show_switcher, true);
  assert.equal(preview.management.capacity, 16);
  assert.equal(host.local("test"), true);
  const bad =
    text +
    '\n[sandbox.mounts.untrusted]\ntype="directory"\npath="/not-authorized"';
  await assert.rejects(
    global("save", { text: bad, revision: before.revision }),
    /授权/,
  );
  assert.equal((await global()).revision, before.revision);
  assert.equal(host.local("test"), true);
  const after = await global("save", { text, revision: before.revision });
  assert.equal(after.management.capacity, 2);
  assert.equal(after.management.idleSeconds, 37);
  assert.equal(host.local("test"), false);
  assert.equal(await readFile(join(directory, "global.toml"), "utf8"), text);
  assert.throws(() => checked(text));
  for (const scope of after.scopes.filter((k) => k !== "global")) {
    const scoped = await global("load", { scope });
    assert.equal(checked(scoped.text).limits.timeout, 7);
    for (const op of ["save", "preview"])
      await assert.rejects(
        global(op, { scope, text, revision: scoped.revision }),
        /全局/,
      );
  }
  const updated = await global("save", {
    text: "[sandbox.limits]\ntimeout=8",
    revision: after.revision,
  });
  assert.equal(updated.management.capacity, 2);
  assert.equal(decode(updated.text).routing.default_host, "sandbox");
  assert.equal(decode(updated.text).manager.idle_seconds, 37);
  assert.equal(updated.management.routing.showSwitcher, true);
  const restarted = new SandboxHost({
    mode: "native",
    allowLocalHost: true,
    directory,
  });
  t.after(() => restarted.close());
  const loaded = await restarted.request({ scope: "global", op: "load" });
  assert.equal(loaded.management.capacity, 2);
  assert.equal(loaded.management.idleSeconds, 37);
  assert.equal(loaded.management.routing.defaultHost, "sandbox");
  assert.equal(loaded.text, updated.text);
});

test("owner controls respect deployment caps, reject invalid data and leave the previous document intact", async (t) => {
  const { host } = await setup(t, { maxInstances: 4, idleSeconds: 45 });
  const before = await host.request({ scope: "global", op: "load" });
  for (const text of [
    "[sandbox]\n[host.manager]\nmax_instances=5",
    "[sandbox]\n[host.manager]\nidle_seconds=46",
    "[sandbox]\n[host.manager]\nmax_instances=1.2",
    "[sandbox]\n[host.manager]\nidle_seconds=0",
    "[sandbox]\n[host.manager]\nmax_instances=true",
    "[sandbox]\n[host.manager]\nother=1",
    "[sandbox]\n[host.routing]\ndefault_host='local'",
    "[sandbox]\n[host.routing]\nshow_switcher=true",
    "[sandbox]\n[host]\nmanager=5",
  ]) {
    await assert.rejects(
      host.request({
        scope: "global",
        op: "save",
        text,
        revision: before.revision,
      }),
      /宿主|上限/,
    );
  }
  const after = await host.request({ scope: "global", op: "load" });
  assert.equal(after.revision, before.revision);
  assert.equal(after.management.capacity, 4);
  assert.equal(after.management.idleSeconds, 45);
});

test("lowering capacity keeps running sessions, then evicts enough idle sessions and re-arms the idle timer", async (t) => {
  const { host, attach, call } = await setup(t);
  for (const id of ["a", "b", "c", "d"]) attach(id);
  for (const id of ["a", "b", "c"]) await call(id, "list");
  host.beginTurn("b");
  const before = await host.request({ scope: "global", op: "load" });
  const save = (revision, idle) =>
    host.request({
      scope: "global",
      op: "save",
      revision,
      text: serialize({ manager: { max_instances: 1, idle_seconds: idle } }),
    });
  const reduced = await save(before.revision, 30);
  assert.equal(reduced.instances.length, 3);
  await assert.rejects(call("d", "list"), /容量/);
  assert.equal(
    (await host.request({ scope: "global", op: "load" })).instances.length,
    3,
  );
  host.endTurn("b");
  await call("d", "list");
  const now = await save(reduced.revision, 1);
  assert.deepEqual(
    now.instances.map((w) => w.scope),
    ["session:d"],
  );
  const deadline = Date.now() + 5000;
  while ((await host.live("d")) && Date.now() < deadline)
    await new Promise((r) => setTimeout(r, 50));
  assert.equal(await host.live("d"), undefined);
});

test("the downloadable global file loads at startup, stays editable and leaves SDK sessions free of DSH fields", async (t) => {
  const sample = await readFile(
    new URL("../../../docs/public/dsh-global.toml", import.meta.url),
    "utf8",
  );
  const { host, attach } = await setup(
    t,
    { mode: "native", allowLocalHost: true },
    sample,
  );
  const snapshot = await host.request({ op: "load", scope: "global" });
  assert.equal(snapshot.text, sample);
  assert.equal(snapshot.management.capacity, 16);
  assert.equal(snapshot.management.idleSeconds, 300);
  attach("one");
  assert.ok(!host.local("one"));
  assert.ok(host.showSwitcher());
  const scoped = await host.request({ op: "load", scope: "session:one" });
  assert.equal(checked(scoped.text, undefined, false, true).limits.timeout, 120);
  await host.withSession("one", async (w) =>
    assert.equal(w.session.scope.limits.timeout, 120),
  );
});

test("scopes edit deltas, inherit untouched fields, and invalidate stale child revisions", async (t) => {
  const { host, attach } = await setup(
    t,
    {},
    serialize({
      backend: { type: "local" },
      limits: { timeout: 120, output_bytes: 1024 },
    }),
  );
  attach("a");
  attach("b");
  const scope = "session:a";
  const load = (scope) => host.request({ scope, op: "load" });
  const put = async (scope, layer) =>
    host.request({
      scope,
      op: "save",
      text: serialize(layer),
      revision: (await load(scope)).revision,
    });
  const ws = (await load(scope)).scopes.find((k) => k.startsWith("workspace:"));
  await put(ws, { limits: { timeout: 60 } });
  const session = await put(scope, { limits: { timeout: 30 } });
  assert.equal(session.origins["limits.timeout"], ws);
  assert.equal(session.origins["limits.output_bytes"], "global");
  assert.deepEqual({ ...checked(session.scopeText).limits }, { timeout: 30 });
  assert.deepEqual(
    { ...checked(session.text).limits },
    { timeout: 30, output_bytes: 1024 },
  );
  assert.equal(checked((await load("session:b")).text).limits.timeout, 60);
  assert.equal(
    await host.withSession("a", (w) => w.session.scope.limits.timeout),
    30,
  );
  await put("global", { limits: { timeout: 90, output_bytes: 2048 } });
  await assert.rejects(
    host.request({
      scope,
      op: "save",
      text: session.scopeText,
      revision: session.revision,
    }),
    /重新加载/,
  );
  await assert.rejects(
    host.request({
      scope,
      op: "probe",
      text: session.scopeText,
      revision: session.revision,
    }),
    /重新加载/,
  );
  const now = await load(scope);
  assert.equal(checked(now.text).limits.output_bytes, 2048);
  const preview = await host.request({
    scope,
    op: "preview",
    text: "[sandbox.limits]\nfiles = 7",
  });
  const result = checked(preview.effectiveText);
  assert.equal(result.limits.timeout, 60);
  assert.equal(result.limits.files, 7);
  assert.equal(result.limits.output_bytes, 2048);
  const reset = await host.request({
    scope,
    op: "reset",
    revision: now.revision,
  });
  assert.equal(checked(reset.text).limits.timeout, 60);
  assert.deepEqual(checked(reset.scopeText), {});
  assert.equal(
    await host.withSession("a", (w) => w.session.scope.limits.timeout),
    30,
  );
  await host.release(scope);
  assert.equal(
    await host.withSession("a", (w) => w.session.scope.limits.timeout),
    60,
  );
  const cleared = await put(ws, {});
  assert.equal(cleared.source, "global");
  assert.equal(checked((await load(scope)).text).limits.timeout, 90);
});
test("only the owner edits host tables, scoped backend changes never inherit mounts", async (t) => {
  const { host, attach } = await setup(
    t,
    {},
    serialize({
      mounts: { data: { type: "directory", path: "/not-granted" } },
    }),
  );
  attach("a");
  const scope = "session:a";
  const { revision } = await host.request({ scope, op: "load" });
  const save = (text) => host.request({ scope, op: "save", revision, text });
  for (const text of [
    "[manager]\nmax_instances=1",
    "[limits]\ntimeout=1",
    "[sandbox]\n[host.manager]\nmax_instances=1",
    "[sandbox.routing]\nshow_switcher=true",
    "[sandbox]\n[host]\nallow_local_host=true",
    "[sandbox]\n[scope]\nglobal=true",
  ])
    await assert.rejects(save(text));
  await assert.rejects(save('[sandbox.backend]\ntype="cube"'), /重新声明挂载/);
  await assert.rejects(
    save('[sandbox.mounts.repo]\ntype="directory"\npath="/repo"'),
    /同时声明/,
  );
  const empty = await save('[sandbox.backend]\ntype="local"\n[sandbox.mounts]');
  assert.deepEqual(Object.keys(checked(empty.text).mounts), []);
});

test("the private checkpoint follows ownership, never the mount name", async (t) => {
  let external;
  const { host, attach, call } = await setup(t, {
    mounts: () => (external ? { "/workspace": external } : {}),
  });
  const loaded = await host.request({ scope: "global", op: "load" });
  await host.request({
    scope: "global",
    op: "save",
    revision: loaded.revision,
    text: serialize({ ...dshInitial, cwd: "/workspace" }),
  });
  attach("swap");
  const { version } = await call("swap", "upload", "private", btoa("old"));
  await host.release("session:swap");
  external = new MemoryVolume(
    { sample: "public" },
    { capabilities: VolumeCapabilities.readWrite() },
  );
  const view = await call("swap", "list");
  assert.deepEqual(
    view.entries.map((e) => e.name),
    ["sample"],
  );
  assert.deepEqual(view.points, []);
  await assert.rejects(call("swap", "restore", version), /私有/);
  await assert.rejects(call("swap", "empty"), /私有/);
  await call("swap", "upload", "new", btoa("external"));
  await host.release("session:swap");
  assert.equal(Buffer.from(await external.read("new")).toString(), "external");
  external = undefined;
  assert.equal(
    atob((await call("swap", "download", "/workspace/private")).data),
    "old",
  );
  await assert.rejects(call("swap", "download", "/workspace/new"));
});

test("a host-injected BestStore workspace survives release without a private journal", async (t) => {
  const { BestStore } = await import("best-store");
  const { VersionedVolume } = await import("best-store/vfs");
  const store = await BestStore.open();
  const base = await store.head();
  await store.fork("dsh", base);
  const { host, attach, call } = await setup(
    t,
    {
      mounts: () => ({
        "/workspace": new VersionedVolume(store, { branch: "dsh", writable: true }),
      }),
    },
    serialize({ ...dshInitial, cwd: "/workspace" }),
  );
  t.after(() => store.close());
  attach("versioned");
  await call("versioned", "upload", "sample", btoa("21"));
  await host.release("session:versioned");
  const restored = await call("versioned", "download", "/workspace/sample");
  assert.equal(atob(restored.data), "21");
  assert.deepEqual((await call("versioned", "list")).points, []);
  assert.equal(await store.head(), base);
  const diff = await store.diff(base, await store.head("dsh"));
  assert.deepEqual(diff.added, ["sample"]);
});
