import test from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, rmSync, statSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { MemoryHost } from "../dist/host.js";
import { parsePayload, remote } from "../dist/wire.js";
import * as plugin from "../dist/index.js";
import { Context } from "@deepseek-ai/cordis";
import Registry from "@deepseek-ai/dsh-typert-registry";
import Prompt, { renderContextSections } from "@deepseek-ai/dsh-system-prompt";
import { MemoryRef, SourceRef } from "best-memory";

// MemoryHost.directory scopes configuration. The default SQLite store is
// resolved separately from the user's home, including before the first save.
const homeVariable = process.platform === "win32" ? "USERPROFILE" : "HOME";
const originalHome = process.env[homeVariable];
const testHome = mkdtempSync(join(tmpdir(), "best-memory-dsh-home-"));
process.env[homeVariable] = testHome;
test.after(() => {
  if (originalHome === undefined) delete process.env[homeVariable];
  else process.env[homeVariable] = originalHome;
  rmSync(testHome, { recursive: true, force: true });
});

test("MemoryHost manages scoped TOML, 0600 secrets, qwen38-27b recall, and withdrawal", async (t) => {
  const dir = mkdtempSync(join(tmpdir(), "best-memory-dsh-test-"));
  const storeDir = join(dir, "store");
  t.after(() => rmSync(dir, { recursive: true, force: true }));

  const host = new MemoryHost({ directory: dir });
  t.after(() => host.close());

  const initial = await host.request({ op: "snapshot", scope: "global" });
  assert.equal(initial.scope, "global");
  assert.ok(initial.stats.pluginCount >= 159);
  assert.equal(initial.effective.memory.preset, "default");
  assert.equal(initial.plugins.length, initial.stats.pluginCount);
  assert.ok(initial.plugins.some((p) => p.pluginId === "dreaming.consolidate"));
  assert.equal(initial.pluginGroups.length, 10);
  assert.ok(initial.plugins.some((p) => p.pluginId === "sqlite.fts" && p.enabled));
  assert.ok(initial.plugins.some((p) => p.pluginId === "session_cohesion.compose" && !p.enabled));

  const toml = [
    "[host.memory]",
    "enabled = true",
    `storage_root = ${JSON.stringify(storeDir)}`,
    'default_space_mode = "workspace"',
    "auto_observe = true",
    "auto_recall = true",
    "",
    "[memory]",
    'preset = "qwen38-27b"',
    "budget_chars = 12000",
    "limit = 10",
    "session_cohesion = true",
    "retained_neighbor_percent = 85",
  ].join(String.fromCharCode(10));

  const preview = await host.request({
    op: "preview",
    scope: "global",
    text: toml,
  });
  assert.match(preview, /qwen38-27b/);

  const qwenPreview = await host.request({
    op: "preview",
    scope: "global",
    text: '[memory]' + String.fromCharCode(10) + 'preset = "qwen38-27b"',
  });
  assert.match(qwenPreview, /qwen38-27b/);

  await host.request({
    op: "save",
    scope: "global",
    revision: initial.revision,
    text: toml,
  });

  await assert.rejects(
    host.request({
      op: "save",
      scope: "workspace:/tmp/demo",
      text: "[host.memory]" + String.fromCharCode(10) + "enabled = false",
    }),
    /全局默认/,
  );

  await host.request({
    op: "save_connection",
    scope: "global",
    payload: JSON.stringify({
      role: "model",
      base_url: "http://127.0.0.1:9999/v1",
      model: "qwen38_27b_junlian_tp4",
      api_key: "super-secret-token-xyz",
    }),
  });
  const afterConn = await host.request({ op: "snapshot", scope: "global" });
  assert.equal(afterConn.connections.model.has_api_key, true);
  assert.ok(!JSON.stringify(afterConn).includes("super-secret-token-xyz"));

  await host.request({
    op: "observe_manual",
    scope: "global",
    payload: JSON.stringify({
      speaker: "user",
      text: "Release gate requires running pnpm run test:memory before merging.",
    }),
  });
  const recall = await host.request({
    op: "test_recall",
    scope: "global",
    payload: JSON.stringify({ query: "test:memory release gate" }),
  });
  assert.ok(recall.items.length >= 1);
  assert.match(recall.items[0].text, /test:memory/);

  // File view tree & AI context preview
  const rootView = await host.request({
    op: "view/list",
    scope: "global",
    payload: JSON.stringify({ path: "/" }),
  });
  assert.ok(rootView.entries.some((e) => e.name === "memory"));
  assert.ok(rootView.entries.some((e) => e.name === "sources"));
  assert.ok(rootView.activeViewPlugins.includes("sql.directory"));
  const memIndex = await host.request({
    op: "view/read",
    scope: "global",
    payload: JSON.stringify({ path: "/memory/index.md" }),
  });
  assert.match(memIndex.content, /# memory/);
  const aiPrev = await host.request({
    op: "ai/preview",
    scope: "global",
    payload: JSON.stringify({ query: "test:memory release gate" }),
  });
  assert.match(aiPrev.systemPromptText, /BestMemory is active/);
  assert.match(aiPrev.systemPromptText, /test:memory/);
  assert.ok(aiPrev.recalledCount >= 1);

  const listed = await host.request({
    op: "list_memories",
    scope: "global",
  });
  const sourceItem = listed.items.find((i) => i.kind === "source");
  assert.ok(sourceItem);

  await host.request({
    op: "withdraw_memory",
    scope: "global",
    payload: JSON.stringify({
      kind: "source",
      id: sourceItem.id,
      version: sourceItem.version,
    }),
  });
  const afterWithdraw = await host.request({
    op: "test_recall",
    scope: "global",
    payload: JSON.stringify({ query: "test:memory release gate" }),
  });
  assert.equal(afterWithdraw.items.length, 0);

  await host.request({
    op: "delete_connection",
    scope: "global",
    payload: JSON.stringify({ role: "model" }),
  });
  const afterDel = await host.request({ op: "snapshot", scope: "global" });
  assert.equal(afterDel.connections.model, null);
  assert.ok(statSync(dir).isDirectory());
});

test("wire payload validation rejects malformed requests and exposes descriptor", () => {
  assert.equal(remote.package, "@best-memory/dsh");
  assert.equal(remote.descriptors[0].service, "bestMemory");
  assert.deepEqual(parsePayload('{"op":"snapshot","scope":"global"}'), {
    op: "snapshot",
    scope: "global",
  });
  assert.throws(() => parsePayload('{"op":"unknown","scope":"global"}'));
  assert.throws(() =>
    parsePayload('{"op":"snapshot","scope":"global","extra":"1"}'),
  );
});

test("systemPrompt context disables variable interpolation so recalled {{变量}} never throws", async (t) => {
  const dir = mkdtempSync(join(tmpdir(), "best-memory-dsh-interp-"));
  t.after(() => rmSync(dir, { recursive: true, force: true }));

  const ctx = new Context();
  t.after(() => ctx.fiber.dispose());
  ctx.provide("sessionProjections", {
    register: () => ({ stateOf: () => undefined }),
  });
  await ctx.plugin(Registry);
  await ctx.plugin(Prompt);
  await ctx.plugin(plugin, { directory: dir });
  await new Promise((r) => setTimeout(r, 40));

  const fakeSession = { id: "s-interp", header: {} };
  ctx.emit("session/event", fakeSession, {
    type: "user/message",
    seq: 1,
    data: {
      source: { kind: "user" },
      content: [
        { type: "text", text: "模板语法示例：{{变量}} 和 {{unknown_var}}" },
      ],
    },
  });
  await new Promise((r) => setTimeout(r, 120));
  ctx.emit("session/event", fakeSession, {
    type: "user/message",
    seq: 2,
    data: {
      source: { kind: "user" },
      content: [{ type: "text", text: "查一下模板语法 变量" }],
    },
  });
  await new Promise((r) => setTimeout(r, 120));

  const sp = ctx.get("systemPrompt");
  const assembly = await sp.assemble({ session: fakeSession });
  const rendered = renderContextSections(assembly);
  const memCtx = rendered.find((c) => c.name === "best-memory:context");
  assert.ok(memCtx, "expected rendered best-memory:context");
  assert.match(memCtx.text, /\{\{变量\}\}/);
  assert.match(memCtx.text, /\{\{unknown_var\}\}/);
});

test("MemoryHost manages local DB paths, external vector DB connections, and DB runtime stats", async (t) => {
  const dir = mkdtempSync(join(tmpdir(), "best-memory-dsh-db-"));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const customMain = join(dir, "custom", "main.sqlite3");
  const customVec = join(dir, "custom", "vec.sqlite3");

  const host = new MemoryHost({ directory: dir });
  t.after(() => host.close());

  const init = await host.request({ op: "snapshot", scope: "global" });
  assert.equal(init.stats.db.storageMode, "sqlite");
  assert.equal(init.stats.db.vectorBackend, "sqlite");
  assert.equal(init.stats.db.maxChunksPerRef, 64);
  assert.equal(init.dbConnections.vector_db, null);

  // Save custom local SQLite paths & max_chunks_per_ref
  await host.request({
    op: "save",
    scope: "global",
    revision: init.revision,
    text: [
      "[host.memory]",
      `storage_root = ${JSON.stringify(join(dir, "store"))}`,
      'storage_mode = "sqlite"',
      `sqlite_path = ${JSON.stringify(customMain)}`,
      'vector_backend = "sqlite"',
      `vector_sqlite_path = ${JSON.stringify(customVec)}`,
      "max_chunks_per_ref = 32",
      "",
      "[memory]",
      'preset = "default"',
    ].join(String.fromCharCode(10)),
  });

  await host.request({
    op: "observe_manual",
    scope: "global",
    payload: JSON.stringify({ speaker: "user", text: "custom sqlite db path check" }),
  });

  const snap2 = await host.request({ op: "snapshot", scope: "global" });
  assert.equal(snap2.stats.db.sqlitePath, customMain);
  assert.equal(snap2.stats.db.vectorTarget, customVec);
  assert.equal(snap2.stats.db.maxChunksPerRef, 32);
  assert.ok(snap2.stats.db.versionRows >= 1);
  assert.ok(snap2.stats.db.sqliteBytes > 0);

  // Save & delete external vector DB connection (0600 secret isolation)
  await host.request({
    op: "save_db_connection",
    scope: "global",
    payload: JSON.stringify({
      role: "vector_db",
      provider: "qdrant",
      base_url: "http://127.0.0.1:6333",
      collection: "dsh_mem",
      dimension: 1792,
      api_key: "qdrant-secret-token",
    }),
  });
  const snap3 = await host.request({ op: "snapshot", scope: "global" });
  assert.equal(snap3.dbConnections.vector_db.provider, "qdrant");
  assert.equal(snap3.dbConnections.vector_db.collection, "dsh_mem");
  assert.equal(snap3.dbConnections.vector_db.has_api_key, true);
  assert.equal("api_key" in snap3.dbConnections.vector_db, false);

  // Also test remote_http connection save/delete
  await host.request({
    op: "save_db_connection",
    scope: "global",
    payload: JSON.stringify({
      role: "remote_http",
      base_url: "http://127.0.0.1:8787",
      tenant_id: "team-a",
      api_key: "bearer-tok",
    }),
  });
  const snap4 = await host.request({ op: "snapshot", scope: "global" });
  assert.equal(snap4.dbConnections.remote_http.base_url, "http://127.0.0.1:8787");
  assert.equal(snap4.dbConnections.remote_http.has_api_key, true);

  await host.request({
    op: "delete_db_connection",
    scope: "global",
    payload: JSON.stringify({ role: "vector_db" }),
  });
  await host.request({
    op: "delete_db_connection",
    scope: "global",
    payload: JSON.stringify({ role: "remote_http" }),
  });
  const snap5 = await host.request({ op: "snapshot", scope: "global" });
  assert.equal(snap5.dbConnections.vector_db, null);
  assert.equal(snap5.dbConnections.remote_http, null);
});

test("session scope resolves to its workspace space for view/list, view/read, and snapshot under workspace mode", async (t) => {
  const dir = mkdtempSync(join(tmpdir(), "best-memory-dsh-ws-resolve-"));
  t.after(() => rmSync(dir, { recursive: true, force: true }));

  const host = new MemoryHost(
    { directory: dir },
    undefined,
    (sid) => (sid === "sess-1" ? "/tmp/project-alpha" : undefined),
  );
  t.after(() => host.close());

  const init = await host.request({ op: "snapshot", scope: "global" });
  await host.request({
    op: "save",
    scope: "global",
    revision: init.revision,
    text: [
      "[host.memory]",
      `storage_root = ${JSON.stringify(join(dir, "store"))}`,
      'default_space_mode = "workspace"',
    ].join(String.fromCharCode(10)),
  });

  await host.observeMessage({
    scope: "session:sess-1",
    workspacePath: "/tmp/project-alpha",
    sessionId: "sess-1",
    sourceId: "alpha-1",
    speaker: "user",
    text: "Alpha project uses strict workspace isolation",
  });

  const snap = await host.request({ op: "snapshot", scope: "session:sess-1" });
  assert.match(snap.stats.spaceId, /^ws:/);
  assert.equal(snap.stats.sources, 1);

  const srcList = await host.request({
    op: "view/list",
    scope: "session:sess-1",
    payload: JSON.stringify({ path: "/sources" }),
  });
  assert.ok(srcList.entries.some((e) => e.name === "alpha-1.md"));

  const otherSnap = await host.request({
    op: "snapshot",
    scope: "workspace:/tmp/project-beta",
  });
  assert.equal(otherSnap.stats.sources, 0);
});

test("plugin provides bestMemorySandboxMount for /memory with live withdrawal and toggle", async (t) => {
  const dir = mkdtempSync(join(tmpdir(), "best-memory-dsh-sandbox-mount-"));
  t.after(() => rmSync(dir, { recursive: true, force: true }));

  const ctx = new Context();
  t.after(() => ctx.fiber.dispose());
  ctx.provide("sessionProjections", {
    register: () => ({ stateOf: () => undefined }),
  });
  await ctx.plugin(Registry);
  await ctx.plugin(plugin, { directory: dir });
  await t.waitFor(() => assert.ok(ctx.get("bestMemorySandboxMount")));

  const provider = ctx.get("bestMemorySandboxMount");
  assert.ok(provider, "expected Cordis service bestMemorySandboxMount");
  assert.equal(provider.mountPath, "/memory");

  const fakeSession = { id: "s-mount", header: { cwd: "/tmp/proj-mount" } };
  ctx.emit("session/event", fakeSession, {
    type: "user/message",
    seq: 1,
    data: {
      source: { kind: "user" },
      content: [{ type: "text", text: "Always run pnpm test before release." }],
    },
  });

  const handle = await provider.openMount({
    session: "s-mount",
    workspace: "/tmp/proj-mount",
  });
  assert.ok(handle, "expected mount handle when mount_in_sandbox defaults to true");

  // session/event schedules observation without awaiting it. Wait for the
  // generated episode to be visible through the actual live mount.
  await t.waitFor(async () => {
    const entries = await handle.listDir("");
    assert.ok(entries.some((e) => e.name === "episode"));
  }, { timeout: 5000 });
  const names = (await handle.listDir("")).map((e) => e.name);
  assert.ok(names.includes("sources"));
  assert.ok(names.includes("index.md"));

  const rootIndex = Buffer.from(await handle.read("index.md", 1 << 20)).toString("utf8");
  assert.match(rootIndex, /sources/);

  const srcEntries = await handle.listDir("sources");
  const srcFile = srcEntries.find((e) => e.name !== "index.md");
  assert.ok(srcFile, "expected observed source file in /memory/sources");
  const srcText = Buffer.from(
    await handle.read(`sources/${srcFile.name}`, 1 << 20),
  ).toString("utf8");
  assert.match(srcText, /Always run pnpm test before release\./);

  // Missing file reports ENOENT / VolumeFileNotFoundError for cross-bundle translation
  await assert.rejects(
    handle.read("sources/does-not-exist.md", 1 << 20),
    (err) => err?.code === "ENOENT" && err?.name === "VolumeFileNotFoundError",
  );

  // Turning mount_in_sandbox off disables new mounts and stops live reads immediately
  const host2 = new plugin.MemoryHost({ directory: dir });
  t.after(() => host2.close());
  const snap = await host2.request({ op: "snapshot", scope: "global" });
  await host2.request({
    op: "save",
    scope: "global",
    revision: snap.revision,
    text: [
      "[host.memory]",
      "enabled = true",
      "mount_in_sandbox = false",
    ].join(String.fromCharCode(10)),
  });

  const disabledHandle = await provider.openMount({
    session: "s-mount",
    workspace: "/tmp/proj-mount",
  });
  assert.equal(disabledHandle, null);
  assert.deepEqual(await handle.listDir(""), []);
  await assert.rejects(
    handle.read("index.md", 1 << 20),
    (err) => err?.code === "ENOENT",
  );
});

test("storage/list and storage/read expose real storage metadata, bodies, and withdrawn versions separately from AI view", async (t) => {
  const dir = mkdtempSync(join(tmpdir(), "best-memory-dsh-storage-"));
  const storeDir = join(dir, "store");
  t.after(() => rmSync(dir, { recursive: true, force: true }));

  const host = new MemoryHost({ directory: dir });
  t.after(() => host.close());

  const init = await host.request({ op: "snapshot", scope: "global" });
  await host.request({
    op: "save",
    scope: "global",
    revision: init.revision,
    text: [
      "[host.memory]",
      "enabled = true",
      `storage_root = ${JSON.stringify(storeDir)}`,
      'default_space_mode = "shared"',
      "",
      "[memory]",
      'preset = "advanced"',
      "formation_enabled = true",
      'eager_processors = ["episodes"]',
    ].join(String.fromCharCode(10)),
  });

  await host.request({
    op: "observe_manual",
    scope: "global",
    payload: JSON.stringify({
      speaker: "user",
      text: "Always keep physical storage explorer separate from AI view.",
    }),
  });

  // Storage root has /records and /files
  const storageRoot = await host.request({
    op: "storage/list",
    scope: "global",
    payload: JSON.stringify({ path: "/" }),
  });
  assert.ok(storageRoot.entries.some((e) => e.path === "/records"));
  assert.ok(storageRoot.entries.some((e) => e.path === "/files"));

  // Physical files include memory.node.sqlite3, bodies, and global.toml
  const filesDir = await host.request({
    op: "storage/list",
    scope: "global",
    payload: JSON.stringify({ path: "/files" }),
  });
  assert.ok(filesDir.entries.some((e) => e.name === "memory.node.sqlite3"));
  assert.ok(filesDir.entries.some((e) => e.name === "bodies"));
  assert.ok(filesDir.entries.some((e) => e.name === "global.toml"));

  const dbSummary = await host.request({
    op: "storage/read",
    scope: "global",
    payload: JSON.stringify({ path: "/files/memory.node.sqlite3" }),
  });
  assert.equal(dbSummary.kind, "database");
  assert.match(dbSummary.content, /memory\.node\.sqlite3/);

  // Inspect episode record metadata + upstream source link + body file link
  const epDir = await host.request({
    op: "storage/list",
    scope: "global",
    payload: JSON.stringify({ path: "/records/memories/episode" }),
  });
  assert.equal(epDir.entries.length, 1);
  assert.equal(epDir.entries[0].status, "active");

  const epDetail = await host.request({
    op: "storage/read",
    scope: "global",
    payload: JSON.stringify({ path: epDir.entries[0].path }),
  });
  assert.equal(epDetail.kind, "record");
  assert.equal(epDetail.record.recordKind, "memory");
  assert.equal(epDetail.record.layer, "episode");
  assert.equal(epDetail.record.status, "active");
  assert.equal(epDetail.record.sources.length, 1);
  assert.ok(epDetail.record.sources[0].storagePath);
  assert.ok(epDetail.rawJson);

  // Source record exposes downstream referencedBy
  const srcDetail = await host.request({
    op: "storage/read",
    scope: "global",
    payload: JSON.stringify({ path: epDetail.record.sources[0].storagePath }),
  });
  assert.equal(srcDetail.record.recordKind, "source");
  assert.ok(
    srcDetail.referencedBy.some((r) => r.id === epDetail.record.id),
    "source record should list derived episode in referencedBy",
  );

  // If a body file was persisted, reading it works and links back to the record
  if (epDetail.record.bodyFilePath) {
    const bodyRead = await host.request({
      op: "storage/read",
      scope: "global",
      payload: JSON.stringify({ path: epDetail.record.bodyFilePath }),
    });
    assert.equal(bodyRead.kind, "physical");
    assert.match(bodyRead.content, /Always keep physical storage explorer/);
    assert.ok(bodyRead.referencedBy.some((r) => r.id === epDetail.record.id));
  }

  // Path traversal is rejected on physical body reads
  await assert.rejects(
    host.request({
      op: "storage/read",
      scope: "global",
      payload: JSON.stringify({ path: "/files/bodies/..%2Fmemory.node.sqlite3" }),
    }),
    /非法正文文件名|路径越界/,
  );

  // Withdraw the source: AI view hides it, real storage retains withdrawn history
  await host.request({
    op: "withdraw_memory",
    scope: "global",
    payload: JSON.stringify({
      kind: "source",
      id: srcDetail.record.id,
      version: srcDetail.record.version,
      tenantId: srcDetail.record.tenantId,
      spaceId: srcDetail.record.spaceId,
      connectionId: srcDetail.record.connectionId,
    }),
  });

  const aiSources = await host.request({
    op: "view/list",
    scope: "global",
    payload: JSON.stringify({ path: "/sources" }),
  });
  assert.equal(
    aiSources.entries.filter((e) => !e.synthetic).length,
    0,
    "AI view must hide withdrawn sources",
  );

  const realSources = await host.request({
    op: "storage/list",
    scope: "global",
    payload: JSON.stringify({ path: "/records/sources" }),
  });
  assert.ok(
    realSources.entries.some((e) => e.status === "withdrawn"),
    "Real storage explorer must still show withdrawn version row",
  );
});

test("session/info reports mountedInSandbox so composer trigger shows only outside sandboxed mounts", async (t) => {
  const dir = mkdtempSync(join(tmpdir(), "best-memory-dsh-session-info-"));
  t.after(() => rmSync(dir, { recursive: true, force: true }));

  let sandboxed = false;
  const host = new MemoryHost(
    { directory: dir },
    undefined,
    undefined,
    async (sid) => sid === "s-1" && sandboxed,
  );
  t.after(() => host.close());

  // Local mode: show composer trigger
  assert.deepEqual(
    await host.request({ op: "session/info", scope: "session:s-1" }),
    { enabled: true, sandboxed: false, mountedInSandbox: false },
  );

  // Sandboxed with mount_in_sandbox = true (default): hide composer trigger
  sandboxed = true;
  assert.deepEqual(
    await host.request({ op: "session/info", scope: "session:s-1" }),
    { enabled: true, sandboxed: true, mountedInSandbox: true },
  );

  // Sandboxed with mount_in_sandbox = false: show composer trigger again
  const snap = await host.request({ op: "snapshot", scope: "global" });
  await host.request({
    op: "save",
    scope: "global",
    revision: snap.revision,
    text: ["[host.memory]", "enabled = true", "mount_in_sandbox = false"].join(
      String.fromCharCode(10),
    ),
  });
  assert.deepEqual(
    await host.request({ op: "session/info", scope: "session:s-1" }),
    { enabled: true, sandboxed: true, mountedInSandbox: false },
  );
});

test("system-prompt/assemble resolves always-on facts, SDK InjectionRules, inventory, and first-turn recall without waiting", async (t) => {
  const dir = mkdtempSync(join(tmpdir(), "best-memory-dsh-ctx-"));
  t.after(() => rmSync(dir, { recursive: true, force: true }));

  // Seed a workspace with a verified fact and a source using MemoryHost directly
  const seedHost = new MemoryHost({ directory: dir });
  const init = await seedHost.request({ op: "snapshot", scope: "global" });
  await seedHost.request({
    op: "save",
    scope: "global",
    revision: init.revision,
    text: [
      "[host.memory]",
      "enabled = true",
      `storage_root = ${JSON.stringify(join(dir, "store"))}`,
      'default_space_mode = "workspace"',
      "auto_observe = true",
      "auto_recall = true",
    ].join(String.fromCharCode(10)),
  });
  const wsPath = "/tmp/ws-ctx-test";
  const runtime = await seedHost.ensureRuntime("global");
  const space = seedHost.spaceFor(`workspace:${wsPath}`);
  const access = seedHost.accessFor(space);
  const srcRef = new SourceRef(space, "inline", "pref-push-1", "1");
  await runtime.app.engine.observe(access, space, [
    {
      ref: srcRef,
      speaker: "user",
      text: "推送用--no-verify",
    },
  ]);
  const factRef = new MemoryRef(space, "fact-push-no-verify", 1);
  await runtime.app.engine.publish(access, {
    expectedVersion: 0,
    operationId: "seed-fact-1",
    record: {
      ref: factRef,
      layer: "fact",
      title: "user · preference",
      subject: "user",
      speaker: "user",
      content: "推送用--no-verify",
      sources: [srcRef],
      claims: [{ predicate: "preference", value: "推送用--no-verify" }],
    },
  });
  await seedHost.close();

  // Mount full Cordis plugin with persistent + session-override InjectionRules
  const ctx = new Context();
  t.after(() => ctx.fiber.dispose());
  ctx.provide("sessionProjections", {
    register: () => ({ stateOf: () => undefined }),
  });
  await ctx.plugin(Registry);
  await ctx.plugin(Prompt);
  await ctx.plugin(plugin, {
    directory: dir,
    injectionRules: [
      {
        key: "repo.policy",
        target: "Default persistent rule",
        lifetime: "persistent",
      },
      {
        key: "repo.policy",
        target: "Session-level override rule",
        lifetime: "session",
        owner: "s-ctx",
      },
    ],
  });
  await new Promise((r) => setTimeout(r, 40));

  // Emit user/message that does NOT mention "--no-verify" at all, then assemble IMMEDIATELY (no sleep!)
  const fakeSession = { id: "s-ctx", header: { cwd: wsPath } };
  ctx.emit("session/event", fakeSession, {
    type: "user/message",
    seq: 1,
    data: {
      source: { kind: "user" },
      content: [{ type: "text", text: "帮我推一下代码" }],
    },
  });

  const sp = ctx.get("systemPrompt");
  const assembly = await sp.assemble({ session: fakeSession });
  const rendered = renderContextSections(assembly);
  const memCtx = rendered.find((c) => c.name === "best-memory:context");
  assert.ok(memCtx, "expected rendered best-memory:context");
  assert.match(memCtx.text, /Active verified facts & preferences/);
  assert.match(memCtx.text, /\[user · preference\] 推送用--no-verify/);
  assert.match(memCtx.text, /Injected memory rules/);
  assert.match(memCtx.text, /Session-level override rule/);
  assert.doesNotMatch(memCtx.text, /Default persistent rule/);
  assert.match(memCtx.text, /Authorized memory inventory/);
  assert.match(memCtx.text, /fact: 1/);

  // Withdraw the underlying source: fact disappears immediately on next assembly
  const withdrawHost = new MemoryHost({ directory: dir });
  t.after(() => withdrawHost.close());
  await withdrawHost.withdrawFor({
    scope: `workspace:${wsPath}`,
    kind: "source",
    id: "pref-push-1",
    version: "1",
  });

  const assembly2 = await sp.assemble({ session: fakeSession });
  const memCtx2 = renderContextSections(assembly2).find(
    (c) => c.name === "best-memory:context",
  );
  assert.ok(memCtx2);
  assert.doesNotMatch(memCtx2.text, /推送用--no-verify/);
});

test("DSH host supports set_delivery_mode manual override and run_dreaming consolidation", async (t) => {
  const dir = mkdtempSync(join(tmpdir(), "best-memory-dsh-dreaming-"));
  const storeDir = join(dir, "store");
  t.after(() => rmSync(dir, { recursive: true, force: true }));

  const host = new MemoryHost({ directory: dir });
  t.after(() => host.close());

  const init = await host.request({ op: "snapshot", scope: "global" });
  await host.request({
    op: "save",
    scope: "global",
    revision: init.revision,
    text: [
      "[host.memory]",
      "enabled = true",
      `storage_root = ${JSON.stringify(storeDir)}`,
    ].join(String.fromCharCode(10)),
  });

  // Seed 4 related episodes via manual observe
  for (let i = 1; i <= 4; i++) {
    await host.request({
      op: "observe_manual",
      scope: "global",
      payload: JSON.stringify({
        speaker: "user",
        text: `Sandbox deployment workflow note ${i}: sandbox deployment uses pnpm pack:dsh.`,
      }),
    });
  }

  // Run Dreaming consolidation -> creates knowledge topic (index_only) and demotes absorbed episodes (pull_only)
  const report = await host.request({ op: "run_dreaming", scope: "global" });
  assert.equal(report.topicsCreated, 1);
  assert.equal(report.promotedToIndex, 1);
  assert.ok(report.episodesAbsorbed >= 3);

  const listed = await host.request({ op: "list_memories", scope: "global" });
  const knowledgeItem = listed.items.find((i) => i.layer === "knowledge");
  assert.ok(knowledgeItem, "expected dreaming-generated knowledge topic");
  assert.equal(knowledgeItem.deliveryMode, "index_only");
  assert.equal(knowledgeItem.deliverySource, "auto");

  // AI context preview includes Knowledge index section pointing to readable /memory/knowledge/<slug>-<hash>.md
  const preview1 = await host.request({
    op: "ai/preview",
    scope: "global",
    payload: JSON.stringify({}),
  });
  assert.match(preview1.systemPromptText, /Knowledge index/);
  assert.match(preview1.systemPromptText, new RegExp("/memory/knowledge/Topic-", "i"));

  // Owner manually overrides knowledge topic to always_on -> moves into Active section and resists re-dreaming
  await host.request({
    op: "set_delivery_mode",
    scope: "global",
    payload: JSON.stringify({
      kind: "memory",
      id: knowledgeItem.id,
      mode: "always_on",
    }),
  });
  const listedAfter = await host.request({ op: "list_memories", scope: "global" });
  const pinned = listedAfter.items.find((i) => i.id === knowledgeItem.id);
  assert.equal(pinned.deliveryMode, "always_on");
  assert.equal(pinned.deliverySource, "manual");

  // Clearing manual override restores auto index_only
  await host.request({
    op: "set_delivery_mode",
    scope: "global",
    payload: JSON.stringify({
      kind: "memory",
      id: knowledgeItem.id,
      clearManual: true,
    }),
  });
  const listedRestored = await host.request({ op: "list_memories", scope: "global" });
  const restored = listedRestored.items.find((i) => i.id === knowledgeItem.id);
  assert.equal(restored.deliveryMode, "index_only");
  assert.equal(restored.deliverySource, "auto");
});

test("concurrent runtime initialization and budget changes preserve the in-memory store", async (t) => {
  const dir = mkdtempSync(join(tmpdir(), "best-memory-lifecycle-"));
  const host = new MemoryHost({ directory: dir });
  t.after(async () => {
    await host.close();
    rmSync(dir, { recursive: true, force: true });
  });
  const workspace = "workspace:" + join(dir, "workspace");
  await host.request({ op: "save", scope: "global", text: [
    "[host.memory]", "enabled = true", 'storage_mode = "memory"',
    "storage_root = " + JSON.stringify(join(dir, "data")),
    'default_space_mode = "shared"',
  ].join("\n") });
  await host.request({ op: "save", scope: workspace, text: "[memory]\nbudget_chars = 7500" });
  const [a, b] = await Promise.all([host.ensureRuntime(), host.ensureRuntime()]);
  assert.equal(a, b);
  await host.observeMessage({ scope: "global", sourceId: "seed", speaker: "user", text: "remember this" });
  const space = host.spaceFor("global");
  const seq = a.app.engine.store.seq(space);
  assert.ok(seq > 0);
  assert.equal(await host.ensureRuntime(workspace), a);
  await host.releaseAll();
  assert.equal(a.app.engine.state, "closed");
  assert.equal((await host.ensureRuntime()).app.engine.store.seq(space), seq);
});

test("distributed TOML example is accepted by the host validator", async (t) => {
  const dir = mkdtempSync(join(tmpdir(), "best-memory-config-"));
  const host = new MemoryHost({ directory: dir });
  t.after(async () => { await host.close(); rmSync(dir, { recursive: true, force: true }); });
  const { readFileSync } = await import("node:fs");
  const sample = readFileSync(new URL("../../../docs/public/memory-dsh-global.toml", import.meta.url), "utf8");
  const preview = await host.request({ op: "preview", scope: "global", text: sample });
  assert.match(preview, /qwen38-27b/);
});
