import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { MemoryVolume, VirtualFileSystem, VolumeCapabilities } from "best-vfs";
import {
  BestMemory,
  ContextualChunker,
  MemoryEngine,
  SlidingTextChunker,
  SQLiteVectorIndex,
  AccessContext,
  SourceRef,
  MemoryRef,
  SpaceRef,
  MemoryViewVolume,
  VolumeMemoryFileStore,
  VersionConflict,
  PermissionDenied,
  identity,
  refKey,
  EpisodeProcessor,
} from "best-memory";
const c = JSON.parse(
  readFileSync(new URL("../../contracts/lifecycle.json", import.meta.url)),
);
const space = new SpaceRef(c.tenant, c.space),
  grant = new AccessContext(c.tenant, c.principal, [space], [space]);
const event = {
  ref: new SourceRef(space, "inline", c.sourceId, "1"),
  speaker: "user",
  text: c.text,
};
const ref = new MemoryRef(space, c.memoryId, 1);
const record = {
  ref,
  layer: "fact",
  title: c.title,
  subject: "project",
  speaker: "user",
  content: c.content,
  sources: [event.ref],
};
const revision = { record, expectedVersion: 0, operationId: "create" };
const withdrawn = {
  ref: new SourceRef(space, "inline", c.sourceId, "2"),
  speaker: "user",
  withdrawn: true,
};
const plan = {
  mounts: [
    {
      path: "/notes",
      sources: [{ space, locator: "fact" }],
      writeSpace: space,
      tasks: ["review"],
    },
  ],
};
const volume = () =>
  new MemoryVolume({}, { capabilities: VolumeCapabilities.readWrite() });
async function open(t, options = {}) {
  const app = await new BestMemory(options).start();
  t.after(() => app.close());
  return app;
}
test("shared source -> memory -> VFS -> withdrawal contract", async (t) => {
  const files = new VolumeMemoryFileStore(volume());
  const app = await open(t, { files, views: { docs: plan } });
  const { engine } = app;
  const receipts = await engine.observe(grant, space, [event]);
  assert.deepEqual(await engine.observe(grant, space, [event]), receipts);
  await engine.publish(grant, revision);
  assert.equal(engine.store.get(ref).content, null);
  assert.deepEqual(await engine.recall(grant.narrow([]), c.query, 512), []);
  assert.deepEqual(
    await engine.recall(grant, c.query, 512, { allowedRefs: [] }),
    [],
  );
  assert.deepEqual(
    (await engine.recall(grant, c.query, 512))
      .map((e) => (e.layer ? "memory" : "source"))
      .sort(),
    c.expectedBeforeWithdrawal.sort(),
  );
  const view = await app.openView("docs", grant, { task: "review" });
  const adapter = new MemoryViewVolume(view),
    fs = new VirtualFileSystem({ "/knowledge": adapter });
  const index = "/knowledge/notes/index.md";
  assert.ok((await fs.readFile(index)).includes(c.title));
  const filesInView = (await fs.listDir("/knowledge/notes")).filter(
    (e) => e.name !== "index.md",
  );
  assert.equal(filesInView.length, 1);
  const file = filesInView[0].name;
  assert.equal(await fs.readFile("/knowledge/notes/" + file), c.expectedBody);
  await assert.rejects(
    adapter.commit("notes/x", Buffer.of(1), { version: null }),
    /denied/,
  );
  await assert.rejects(adapter.read("notes/../x"));
  await assert.rejects(adapter.read("notes/" + file, { maxBytes: 1 }), /limit/);
  assert.equal((await view.search(c.query, 512)).length, 1);
  await assert.rejects(
    engine.observe(grant, space, [withdrawn], {
      expectedPreviousVersions: new Map([[withdrawn.ref, "wrong"]]),
    }),
    VersionConflict,
  );
  await engine.observe(grant, space, [withdrawn], {
    expectedPreviousVersions: new Map([[withdrawn.ref, "1"]]),
  });
  assert.deepEqual(
    await engine.recall(grant, c.query, 512),
    c.expectedAfterWithdrawal,
  );
  assert.ok(!(await fs.readFile(index)).includes(c.title));
  await assert.rejects(adapter.read("notes/" + file), /not found/);
});
test("conditional file creation, UTF-8, tampering and path limits", async () => {
  const v = volume(),
    store = new VolumeMemoryFileStore(v, 4);
  const [a, b] = await Promise.all([
    store.putImmutable("文"),
    store.putImmutable("文"),
  ]);
  assert.deepEqual(a, b);
  assert.equal(await store.read(...a), "文");
  await assert.rejects(store.putImmutable("中文"), /limit/);
  await assert.rejects(store.read("../" + a[0], a[1]), /key/);
  await v.commit(a[0], Buffer.of(1), { version: (await v.stat(a[0])).version });
  await assert.rejects(store.putImmutable("文"), /digest/);
  assert.throws(() => new VolumeMemoryFileStore(new MemoryVolume()));
});
test("cross-tenant, read-only scope, exact selection, view write preflight", async (t) => {
  const other = new SpaceRef("other", space.spaceId);
  assert.throws(
    () => new AccessContext(space.tenantId, "x", [other]),
    PermissionDenied,
  );
  const app = await open(t, { views: { docs: plan } });
  const { engine } = app;
  const view = await app.openView("docs", grant);
  await assert.rejects(
    view.observe("/notes", [
      event,
      { ...event, ref: { ...event.ref, space: other } },
    ]),
    PermissionDenied,
  );
  assert.equal(engine.store.seq(space), 0);
  await assert.rejects(
    engine.observe(new AccessContext(c.tenant, c.principal, [space]), space, [
      event,
    ]),
    PermissionDenied,
  );
  await view.observe("/notes", [event]);
  await engine.publish(grant, revision);
  const restricted = await app.openView(
    "docs",
    grant,
    {},
    { allowedRefs: [event.ref] },
  );
  assert.deepEqual(await restricted.references(), []);
  assert.throws(() => restricted.writeTarget("/notes"), PermissionDenied);
  assert.equal(
    (
      await engine.readEvidenceBatch(grant, [ref, event.ref], {
        allowedRefs: [ref],
      })
    ).length,
    1,
  );
  assert.equal(
    await engine.readEvidence(new AccessContext("other", "x", [other]), ref),
    undefined,
  );
});
test("exact replay, stale revision, parent withdrawal and restoration precondition", async (t) => {
  const { engine } = await open(t);
  await engine.observe(grant, space, [event]);
  await assert.rejects(
    engine.observe(grant, space, [{ ...event, text: "changed" }]),
    VersionConflict,
  );
  const r = await engine.publish(grant, revision);
  assert.deepEqual(await engine.publish(grant, revision), r);
  await assert.rejects(
    engine.publish(grant, { ...revision, operationId: "other" }),
    VersionConflict,
  );
  const child = {
    ...record,
    ref: new MemoryRef(space, "child", 1),
    sources: [],
    parents: [ref],
  };
  await engine.publish(grant, {
    record: child,
    operationId: "child",
    expectedVersion: 0,
  });
  assert.equal((await engine.readEvidence(grant, child.ref)).text, c.content);
  await engine.observe(grant, space, [withdrawn]);
  assert.equal(
    await engine.readEvidence(grant, child.ref, { historical: true }),
    undefined,
  );
  const restore = { ...event, ref: { ...event.ref, sourceVersion: "3" } };
  await assert.rejects(
    engine.observe(grant, space, [restore]),
    VersionConflict,
  );
  await engine.observe(grant, space, [restore], {
    expectedPreviousVersions: new Map([[restore.ref, "2"]]),
  });
  assert.equal(
    await engine.readEvidence(grant, child.ref, { historical: true }),
    undefined,
  );
});
test("concurrent writes serialize optimistic revisions, including a second SQLite client", async (t) => {
  const root = mkdtempSync(join(tmpdir(), "best-memory-"));
  t.after(() => rmSync(root, { recursive: true, force: true }));
  const { engine: a } = await open(t, { storageRoot: root });
  const { engine: b } = await open(t, { storageRoot: root });
  await a.observe(grant, space, [event]);
  const writes = await Promise.allSettled([
    a.publish(grant, revision),
    b.publish(grant, { ...revision, operationId: "second" }),
  ]);
  assert.equal(writes.filter((w) => w.status === "fulfilled").length, 1);
  assert.ok(
    writes.find((w) => w.status === "rejected").reason instanceof
      VersionConflict,
    String(writes.find((w) => w.status === "rejected").reason),
  );
  await a.close();
  await b.close();
  const { engine } = await open(t, { storageRoot: root });
  assert.equal((await engine.readEvidence(grant, ref)).text, c.content);
});
test("non-retained source is reauthorized, never indexed or sent to the embedding model", async (t) => {
  let allow = true,
    reads = 0;
  const embedded = [];
  const { engine } = await open(t, {
    connections: [
      {
        connectionId: "inline",
        providerId: "remote",
        policy: {
          persistContent: false,
          recheckAccessOnUse: true,
          indexContent: false,
          persistDerivations: false,
        },
      },
    ],
    providers: [
      {
        providerId: "remote",
        async query() {
          return [{ ...event, ref: new SourceRef(space, "inline", "live-only", "1") }];
        },
        async readMany(_, rows, scope) {
          assert.equal(scope.writeSpaces, undefined);
          reads++;
          return rows.map(({ ref }) => ({
            ref,
            status: allow ? "ok" : "denied",
            text: c.text,
            actualVersion: ref.sourceVersion,
          }));
        },
      },
    ],
    embedding: {
      async embed(texts) {
        embedded.push(...texts);
        return texts.map(() => [1, 0]);
      },
    },
  });
  await engine.observe(grant, space, [event], { waitFor: "indexed" });
  assert.equal(engine.store.get(event.ref).text, null);
  assert.equal((await engine.readEvidence(grant, event.ref)).requestOnly, true);
  const trace = { stages: [] };
  assert.deepEqual(await engine.recall(grant, c.query, 1, {
    sourceQueries: [{ space, connectionId: "inline" }],
    overhead: () => 2,
    trace,
  }), []);
  assert.equal(trace.hasRequestOnlyCandidates, true);
  assert.equal(new Map(trace.stages).get("visible"), 0);
  assert.deepEqual(embedded, [c.query]);
  await assert.rejects(engine.publish(grant, revision), PermissionDenied);
  allow = false;
  assert.equal(await engine.readEvidence(grant, event.ref), undefined);
  assert.ok(reads >= 2);
});
test("vector channel, CJK lexical channel and source withdrawal during reranking", async (t) => {
  const { engine } = await open(t, {
    preset: "recommended",
    embedding: {
      async embed(texts) {
        return texts.map(() => [1, 0]);
      },
    },
  });
  const [r] = await engine.observe(
    grant,
    space,
    [{ ...event, text: "计划代号" }],
    { waitFor: "indexed" },
  );
  assert.ok(
    (await engine.status(grant, space, r.operationId)).reached("vector"),
  );
  const trace = {};
  assert.equal((await engine.recall(grant, "计划", 120, { trace })).length, 1);
  assert.deepEqual(trace.channels, { lexical: 1, vector: 1 });
  assert.equal((await engine.recall(grant, "unrelated", 120)).length, 1);
  const { engine: second } = await open(t, {
    reranker: {
      async rank(_, candidates) {
        await second.observe(grant, space, [withdrawn]);
        return candidates.map((e) => e.ref);
      },
    },
  });
  await second.observe(grant, space, [event]);
  assert.deepEqual(await second.recall(grant, "aurora", 512), []);
});
test("processors advance atomically and a failed batch can be retried", async (t) => {
  let fail = true;
  const { engine } = await open(t, {
    processors: {
      custom: {
        process({ event }) {
          return event.seq === 1
            ? fail
              ? [revision, { ...revision, operationId: "collision" }]
              : [revision]
            : [];
        },
      },
    },
  });
  const [r] = await engine.observe(grant, space, [event]);
  await assert.rejects(
    engine.runProcessor(grant, space, "custom"),
    VersionConflict,
  );
  assert.equal(engine.store.get(ref), undefined);
  assert.ok(
    !(await engine.status(grant, space, r.operationId)).reached(
      "processor:custom",
    ),
  );
  fail = false;
  assert.equal((await engine.runProcessor(grant, space, "custom")).length, 1);
  assert.equal((await engine.runProcessor(grant, space, "custom")).length, 0);
  assert.ok(
    (await engine.status(grant, space, r.operationId)).reached(
      "processor:custom",
    ),
  );
});
test("native episodes advance on edit and withdrawal", async (t) => {
  const app = await new BestMemory({ formation: true }).start();
  t.after(() => app.close());
  const engine = app.engine;
  const [, episode] = await engine.observe(grant, space, [event]);
  assert.equal(episode.ref.memoryId, identity("episode", "inline", c.sourceId));
  assert.equal((await engine.readEvidence(grant, episode.ref)).text, c.text);
  const [, next] = await engine.observe(grant, space, [withdrawn]);
  assert.equal(next.ref.version, 2);
  assert.equal(await engine.readEvidence(grant, next.ref), undefined);
});
test("host preset chain, model quotes, explicit clocks and Unicode excerpts", async (t) => {
  const app = await open(t, {
    presets: [{ name: "host", version: "1", extends: "advanced@1.0.0" }],
    preset: "host@1",
    model: {
      async complete() {
        return "[]";
      },
      async completeJson() {
        return [
          {
            subject: "project",
            predicate: "codename",
            value: "aurora",
            quote: "aurora",
          },
        ];
      },
    },
  });
  assert.deepEqual(app.describe().extends, ["advanced@1.0.0"]);
  const [, fact] = await app.engine.observe(grant, space, [event], {
    processors: ["facts"],
  });
  const [s] = (await app.engine.readEvidence(grant, fact.ref)).sourceSelectors;
  assert.equal(c.text.slice(s.locator.startChar, s.locator.endChar), "aurora");
  const [piece] = await app.engine.recall(grant, "aurora", 3, {
    allowedRefs: [event.ref],
  });
  assert.equal(Array.from(piece.text).length, 3);
  await assert.rejects(app.engine.recall(grant, "x", 1, { at: "2026-01-01" }));
  assert.throws(
    () =>
      new BestMemory({
        presets: [{ name: "x", version: "1", extends: "x" }],
        preset: "x",
      }),
    /Cyclic/,
  );
});

test("concurrent consumers drain once and equivalent source episodes do not consume twice the context", async (t) => {
  const { engine } = await open(t, { preset: "advanced" });
  const [receipt] = await engine.observe(grant, space, [event], {
    waitFor: "accepted",
  });
  const results = await Promise.all([
    engine.runProcessor(grant, space, "episodes"),
    engine.runProcessor(grant, space, "episodes"),
  ]);
  assert.equal(results.flat().length, 1);
  assert.equal(
    (await engine.status(grant, space, receipt.operationId)).consumerOffsets[
      "processor:episodes"
    ],
    2,
  );
  assert.equal((await engine.recall(grant, c.query, 1024)).length, 1);
});
test("partial model ranking keeps eligible remainder and independently sourced duplicate statements", async (t) => {
  const { engine } = await open(t, {
    reranker: {
      async rank(_, candidates) {
        return [candidates[1].ref];
      },
    },
  });
  await engine.observe(grant, space, [
    event,
    { ...event, ref: { ...event.ref, sourceId: "second" } },
  ]);
  assert.equal((await engine.recall(grant, c.query, 512)).length, 2);
});

test("ephemeral vector progress is rebuilt after reopening persisted semantics", async (t) => {
  const dir = mkdtempSync(join(tmpdir(), "best-vector-progress-"));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const options = {
    path: join(dir, "memory.sqlite"),
    embedding: { async embed(texts) { return texts.map(() => [1, 0]); } },
  };
  let receipt;
  await using first = await new MemoryEngine(options).start();
  [receipt] = await first.observe(grant, space, [event], { waitFor: "indexed" });
  assert.ok((await first.status(grant, space, receipt.operationId)).reached("vector"));
  await first.close();
  await using reopened = await new MemoryEngine(options).start();
  assert.equal((await reopened.status(grant, space, receipt.operationId)).reached("vector"), false);
  await reopened.syncIndex(grant, space);
  const matches = await reopened.recall(grant, "unmatched-phrase", 512);
  assert.equal(matches.length, 1);
  assert.ok((await reopened.status(grant, space, receipt.operationId)).reached("vector"));
});

test("historical vectors cannot consume the current recall candidate budget", async () => {
  const embedding = {
    async embed(values) { return values.map(text => text === "latest note" ? [1, 1] : [1, 0]); },
  };
  await using engine = await new MemoryEngine({ embedding }).start();
  for (let i = 1; i <= 401; i++) {
    await engine.observe(grant, space, [
      { ref: new SourceRef(space, "inline", "revised", String(i)), text: "previous", speaker: "user" },
    ], { waitFor: "indexed" });
  }
  const latest = new SourceRef(space, "inline", "revised", "402");
  await engine.observe(grant, space, [{ ref: latest, text: "latest note", speaker: "user" }], { waitFor: "indexed" });
  const result = await engine.recall(grant, "zebra", 512, { limit: 1 });
  assert.equal(refKey(result[0].ref), refKey(latest));
});

test("SQLite vector progress follows the actual index, and a failed rebuild leaves the prior index", async (t) => {
  const dir = mkdtempSync(join(tmpdir(), "best-vector-rebuild-"));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  let fail = false;
  const options = {
    path: join(dir, "memory.sqlite"),
    vectorRevision: "test-embedding-v1",
    embedding: { async embed(values) {
      if (fail) throw Error("embedding temporarily unavailable");
      return values.map(() => [1, 0]);
    } },
  };
  const indexPath = join(dir, "vectors.sqlite");
  let operationId;
  const original = new SQLiteVectorIndex(indexPath);
  try {
    await using engine = await new MemoryEngine({ ...options, vectors: original }).start();
    const [receipt] = await engine.observe(grant, space, [event], { waitFor: "indexed" });
    operationId = receipt.operationId;
    fail = true;
    await assert.rejects(engine.rebuildIndex(grant, space), /embedding temporarily unavailable/);
    assert.equal(original.count(), 1);
    assert.ok((await engine.status(grant, space, operationId)).reached("vector"));
  } finally {
    original.close();
  }
  const reopen = new SQLiteVectorIndex(indexPath);
  try {
    await using engine = await new MemoryEngine({ ...options, vectors: reopen }).start();
    await engine.syncIndex(grant, space); // No embedding call on an already consumed index.
    assert.ok((await engine.status(grant, space, operationId)).reached("vector"));
  } finally { reopen.close(); }
  const replacement = new SQLiteVectorIndex(join(dir, "replacement.sqlite"));
  try {
    fail = false;
    await using engine = await new MemoryEngine({ ...options, vectors: replacement }).start();
    assert.equal((await engine.status(grant, space, operationId)).reached("vector"), false);
    await engine.rebuildIndex(grant, space);
    assert.equal(replacement.count(), 1);
    assert.ok((await engine.status(grant, space, operationId)).reached("vector"));
  } finally { replacement.close(); }
});

test("long evidence reduces overlap within the vector limit and reindexes when the limit changes", async (t) => {
  const dir = mkdtempSync(join(tmpdir(), "best-vector-long-evidence-"));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const batches = [];
  const text = "a🚦cdefghijklmn";
  const indexPath = join(dir, "vectors.sqlite");
  const options = {
    path: join(dir, "memory.sqlite"),
    vectorRevision: "test-embedding-v1",
    chunker: new ContextualChunker(new SlidingTextChunker(5, 2)),
    embedding: {
      async embed(values) {
        batches.push(values.map((value) => value.split("\n").at(-1)));
        return values.map(() => [1, 0]);
      },
    },
  };
  let operationId;
  const index = new SQLiteVectorIndex(indexPath, 3);
  try {
    await using engine = await new MemoryEngine({ ...options, vectors: index }).start();
    const [receipt] = await engine.observe(grant, space, [{ ...event, text }], { waitFor: "indexed" });
    operationId = receipt.operationId;
    assert.deepEqual(batches, [["a🚦cde", "efghi", "jklmn"]]);
    assert.equal((await engine.readEvidence(grant, event.ref)).text, text);
    assert.ok((await engine.status(grant, space, operationId)).reached("vector"));
    await engine.rebuildIndex(grant, space);
    assert.deepEqual(batches.at(-1), ["a🚦cde", "efghi", "jklmn"]);
  } finally {
    index.close();
  }
  batches.length = 0;
  const expanded = new SQLiteVectorIndex(indexPath, 4);
  try {
    await using engine = await new MemoryEngine({ ...options, vectors: expanded }).start();
    assert.equal((await engine.status(grant, space, operationId)).reached("vector"), false);
    await engine.syncIndex(grant, space);
    assert.deepEqual(batches, [["a🚦cde", "defgh", "ghijk", "jklmn"]]);
    assert.ok((await engine.status(grant, space, operationId)).reached("vector"));
  } finally {
    expanded.close();
  }
});
