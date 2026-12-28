import assert from "node:assert/strict";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import {
  AccessContext,
  BestMemory,
  MemoryEngine,
  MemoryRef,
  SourceRef,
  SpaceRef,
  assembleContext,
  defineDataLayer,
  readFacts,
  resolveEffectiveDelivery,
  setDeliveryMode,
} from "best-memory";

const space = new SpaceRef("t", "project");
const access = new AccessContext("t", "owner", [space], [space]);
const source = new SourceRef(space, "inline", "s", "1");
const event = { ref: source, text: "The due date is Friday.", speaker: "user" };
const request = { requestId: "r", query: "deadline" };
const note = defineDataLayer({
  id: "project_note",
  acceptsData: (data) =>
    typeof data?.ticket === "string" && data.ticket.length > 0,
  indexes: { ticket: "data.ticket" },
  render: (data, ev) => data.ticket + " · " + ev.text,
});
function revision(layer, id, fields = {}, version = 1) {
  return {
    operationId: id + "-" + version,
    expectedVersion: version - 1,
    record: {
      ref: new MemoryRef(space, id, version),
      layer,
      subject: "project",
      speaker: "user",
      title: "Deadline",
      content: event.text,
      sources: [source],
      ...fields,
    },
  };
}
function writer(name) {
  return {
    consumesLayers: ["source"],
    producesLayers: [note.id],
    sourceOnly: true,
    process: () => [revision(note.id, name, { data: { ticket: "T-1" } })],
  };
}
const selector = (value) => ({ field: "ticket", values: new Set([value]) });

test("two producers share a registered layer; index, policy and evidence survive reopening", async (t) => {
  const dir = mkdtempSync(join(tmpdir(), "best-memory-layers-"));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const options = { storageRoot: dir, layers: [note] };
  {
    await using app = await new BestMemory({
      ...options,
      processors: { first: writer("a"), second: writer("b") },
      eagerProcessors: ["first", "second"],
      deliveryPolicy: { layerDefaults: { project_note: "always_on" } },
    }).start();
    await app.engine.observe(access, space, [event], { waitFor: "published" });
    const lookup = () => app.engine.readLayer(access, note.id, selector("T-1"));
    assert.deepEqual(
      (await lookup()).map((e) => e.data.ticket),
      ["T-1", "T-1"],
    );
    const prompt = await assembleContext({
      engine: app.engine,
      scope: access,
      request,
    });
    assert.deepEqual(
      prompt.alwaysOn.map((i) => i.text),
      Array(2).fill("T-1 · " + event.text),
    );
    const seq = app.engine.store.seq(space);
    await assert.rejects(
      app.engine.publish(access, revision(note.id, "bad", { data: {} })),
      /layer contract/,
    );
    assert.equal(app.engine.store.seq(space), seq);
    assert.deepEqual(
      await app.engine.readLayer(access.narrow([]), note.id, selector("T-1")),
      [],
    );
    assert.deepEqual(
      await app.engine.readLayer(access, note.id, selector("T-1"), {
        allowedRefs: [],
      }),
      [],
    );
    await app.engine.publish(
      access,
      revision(note.id, "a", { data: { ticket: "T-2" } }, 2),
    );
    assert.deepEqual(
      (await lookup()).map((e) => e.ref.memoryId),
      ["b"],
    );
  }
  {
    await using app = await new BestMemory({
      ...options,
      deliveryPolicy: { layerDefaults: { project_note: "index_only" } },
    }).start();
    const prompt = await assembleContext({
      engine: app.engine,
      scope: access,
      request,
    });
    assert.equal(prompt.alwaysOn.length, 0);
    assert.equal(prompt.indexEntries.length, 2);
    assert.equal(
      (await app.engine.readLayer(access, note.id, selector("T-2"))).length,
      1,
    );
    await app.engine.observe(access, space, [
      {
        ref: new SourceRef(space, "inline", "s", "2"),
        withdrawn: true,
        speaker: "user",
      },
    ]);
    assert.deepEqual(
      await app.engine.readLayer(access, note.id, selector("T-2")),
      [],
    );
    assert.deepEqual(
      (await assembleContext({ engine: app.engine, scope: access, request }))
        .indexEntries,
      [],
    );
  }
});

test("invalid declarations fail during assembly and malformed processor output leaves its checkpoint untouched", async () => {
  assert.throws(() => new MemoryEngine({ layers: [note, note] }), /duplicate/);
  assert.throws(
    () => new MemoryEngine({ layers: [{ id: "source" }] }),
    /Invalid/,
  );
  assert.throws(
    () =>
      new MemoryEngine({
        layers: [{ id: "bad", indexes: { field: "content" } }],
      }),
    /layer index/,
  );
  assert.throws(
    () => new MemoryEngine({ processors: { producer: writer("x") } }),
    /Unknown memory layer/,
  );
  const processor = {
    ...writer("x"),
    process: () => [revision(note.id, "bad")],
  };
  await using app = await new BestMemory({
    layers: [note],
    processors: { producer: processor },
  }).start();
  const engine = app.engine;
  await engine.observe(access, space, [event]);
  await assert.rejects(
    engine.runProcessor(access, space, "producer"),
    /layer contract/,
  );
  assert.equal(engine.store.offset(space, "processor:producer"), 0);
  processor.process = () => [revision("episode", "wrong-layer")];
  await assert.rejects(
    engine.runProcessor(access, space, "producer"),
    /Undeclared processor output/,
  );
  processor.process = writer("good").process;
  await engine.runProcessor(access, space, "producer");
  assert.equal((await engine.readLayer(access, note.id)).length, 1);
});

test("legacy rows remain readable, retryable and retractable; structured reads require valid data", async () => {
  await using app = await new BestMemory().start();
  const engine = app.engine;
  await engine.observe(access, space, [event]);
  for (const [id, layer, claims] of [
    ["empty", "fact", []],
    [
      "multi",
      "fact",
      [
        { predicate: "a", value: "b" },
        { predicate: "c", value: "d" },
      ],
    ],
    ["external", "retired", []],
  ]) {
    const old = revision(layer, id, { claims });
    await assert.rejects(
      engine.publish(access, old),
      /layer contract|Unknown memory layer/,
    );
    // Seed the immutable shape accepted by older writers, without rewriting its version.
    const [receipt] = engine.store.commit([
      {
        row: structuredClone(old.record),
        expected: 0,
        operationId: old.operationId,
        indexText: event.text,
      },
    ]);
    assert.equal(
      (await engine.readEvidence(access, old.record.ref)).layerStatus,
      layer === "fact" ? "invalid" : "unregistered",
    );
    assert.deepEqual(await engine.publish(access, old), receipt);
    assert.deepEqual(await readFacts(engine, access), []);
    assert.deepEqual(await engine.readLayer(access, "fact"), []);
    const withdrawn = revision(
      layer,
      id,
      { withdrawn: true, content: null, sources: [] },
      2,
    );
    await engine.publish(access, withdrawn);
    assert.equal(await engine.readEvidence(access, old.record.ref), undefined);
  }
  const badTrace = revision("action_trace", "trace", {
    claims: [{ predicate: "execution.action_sources", value: [[0, 4]] }],
  });
  await assert.rejects(engine.publish(access, badTrace), /layer contract/);
});

test("same stored facts and budget compare preset defaults with explicit pins", async () => {
  const appOptions = {
    preset: "pin",
    presets: [
      {
        name: "pin",
        version: "1",
        extends: "default",
        overrides: {
          deliveryPolicy: { layerDefaults: { fact: "per_turn" } },
        },
      },
    ],
    deliveryPolicy: { budgets: { alwaysOnMaxChars: 32 } },
  };
  await using app = await new BestMemory(appOptions).start();
  const { engine } = app;
  await engine.observe(access, space, [event]);
  for (const [id, value] of [
    ["a", "Monday"],
    ["b", "Friday"],
  ])
    await engine.publish(
      access,
      revision("fact", id, { claims: [{ predicate: "due", value }] }),
    );
  const assemble = (policy) =>
    assembleContext({ engine, scope: access, request, policy });
  const baseline = await assemble({
    ...engine.deliveryPolicy,
    layerDefaults: { fact: "always_on" },
  });
  assert.deepEqual(
    baseline.alwaysOn.map((i) => i.text),
    ["[project · due] Monday"],
  );
  setDeliveryMode(engine, access, {
    space,
    targetKind: "memory",
    targetId: "b",
    mode: "always_on",
  });
  assert.deepEqual(
    (await assemble()).alwaysOn.map((i) => i.text),
    ["[project · due] Friday"],
  );
  const neutral = resolveEffectiveDelivery({
    targetKind: "memory",
    layer: "fact",
    states: [],
  });
  assert.equal(neutral.mode, "per_turn");
});

test("installing a field index on existing rows respects source index policy", async (t) => {
  const dir = mkdtempSync(join(tmpdir(), "best-memory-layer-index-"));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const options = {
    storageRoot: dir,
    connections: [
      { connectionId: "inline", providerId: "inline" },
      {
        connectionId: "private",
        providerId: "inline",
        policy: { indexContent: false },
      },
    ],
  };
  const privateSource = new SourceRef(space, "private", "s", "1");
  {
    await using app = await new BestMemory({
      ...options,
      layers: [{ id: note.id }],
    }).start();
    await app.engine.observe(access, space, [
      event,
      { ...event, ref: privateSource },
    ]);
    await app.engine.publish(
      access,
      revision(note.id, "indexed", { data: { ticket: "T-9" } }),
    );
    await app.engine.publish(
      access,
      revision(note.id, "direct", {
        data: { ticket: "T-9" },
        sources: [privateSource],
      }),
    );
  }
  {
    await using app = await new BestMemory({
      ...options,
      layers: [note],
    }).start();
    const matches = await app.engine.readLayer(
      access,
      note.id,
      selector("T-9"),
    );
    assert.deepEqual(
      matches.map((ev) => ev.ref.memoryId),
      ["indexed"],
    );
    assert.equal(
      (await app.engine.readEvidence(access, new MemoryRef(space, "direct", 1)))
        .data.ticket,
      "T-9",
    );
  }
});
