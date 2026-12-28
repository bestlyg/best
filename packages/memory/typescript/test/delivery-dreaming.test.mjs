import assert from "node:assert/strict";
import test from "node:test";
import {
  AccessContext,
  BestMemory,
  DEFAULT_DELIVERY_POLICY,
  MemoryRef,
  MemoryView,
  SourceRef,
  SpaceRef,
  assembleContext,
  clearDeliveryMode,
  readableMemoryFileName,
  resolveEffectiveDelivery,
  runDreamingConsolidation,
  setDeliveryMode,
  validateLayerContracts,
} from "../dist/index.mjs";

test("delivery control plane resolves manual > auto > layer_default without mutating MemoryRecord versions", async (t) => {
  const app = await new BestMemory().start();
  t.after(() => app.close());

  const space = new SpaceRef("t", "ws-1");
  const access = new AccessContext("t", "user", [space], [space]);
  const s1 = new SourceRef(space, "inline", "s1", "1");
  await app.engine.observe(access, space, [
    { ref: s1, speaker: "user", text: "Push with --no-verify." },
  ]);

  const factRef = new MemoryRef(space, "fact-1", 1);
  await app.engine.publish(access, {
    operationId: "op-fact-1",
    expectedVersion: 0,
    record: {
      ref: factRef,
      layer: "fact",
      title: "Git push flag",
      subject: "user",
      speaker: "user",
      content: "Push with --no-verify.",
      sources: [s1],
      claims: [{ predicate: "preference", value: "Push with --no-verify" }],
    },
  });

  const seqBefore = app.engine.store.seq(space);

  // 1. Default for layer="fact" is always_on
  const def = resolveEffectiveDelivery({
    policy: app.engine.deliveryPolicy,
    targetKind: "memory",
    layer: "fact",
    textLength: 24,
    states: app.engine.store.listDeliveryStates(access, { targetId: "fact-1" }),
  });
  assert.equal(def.mode, "always_on");
  assert.equal(def.source, "layer_default");

  // 2. Auto (Dreaming) tag overrides layer_default without bumping versions seq
  setDeliveryMode(app.engine, access, {
    space,
    targetKind: "memory",
    targetId: "fact-1",
    mode: "pull_only",
    authority: "auto",
    reason: "dreaming: goal completed",
  });
  assert.equal(app.engine.store.seq(space), seqBefore, "delivery_states must not touch version seq");
  const autoResolved = resolveEffectiveDelivery({
    policy: app.engine.deliveryPolicy,
    targetKind: "memory",
    layer: "fact",
    textLength: 24,
    states: app.engine.store.listDeliveryStates(access, { targetId: "fact-1" }),
  });
  assert.equal(autoResolved.mode, "pull_only");
  assert.equal(autoResolved.source, "auto");

  // 3. Manual override beats auto; session beats persistent
  setDeliveryMode(app.engine, access, {
    space,
    targetKind: "memory",
    targetId: "fact-1",
    mode: "always_on",
    authority: "manual",
    lifetime: "persistent",
  });
  setDeliveryMode(app.engine, access, {
    space,
    targetKind: "memory",
    targetId: "fact-1",
    mode: "hidden",
    authority: "manual",
    lifetime: "session",
    owner: "sess-A",
  });

  const persistManual = resolveEffectiveDelivery({
    policy: app.engine.deliveryPolicy,
    targetKind: "memory",
    layer: "fact",
    textLength: 24,
    states: app.engine.store.listDeliveryStates(access, { targetId: "fact-1" }),
    sessionId: "sess-B",
  });
  assert.equal(persistManual.mode, "always_on");
  assert.equal(persistManual.source, "manual");

  const sessManual = resolveEffectiveDelivery({
    policy: app.engine.deliveryPolicy,
    targetKind: "memory",
    layer: "fact",
    textLength: 24,
    states: app.engine.store.listDeliveryStates(access, { targetId: "fact-1" }),
    sessionId: "sess-A",
  });
  assert.equal(sessManual.mode, "hidden");
  assert.equal(sessManual.lifetime, "session");

  // 4. Clearing manual falls back cleanly to auto
  clearDeliveryMode(app.engine, access, {
    space,
    targetKind: "memory",
    targetId: "fact-1",
    authority: "manual",
  });
  const afterClear = resolveEffectiveDelivery({
    policy: app.engine.deliveryPolicy,
    targetKind: "memory",
    layer: "fact",
    textLength: 24,
    states: app.engine.store.listDeliveryStates(access, { targetId: "fact-1" }),
  });
  assert.equal(afterClear.mode, "pull_only");
  assert.equal(afterClear.source, "auto");

  // 5. Length guardrail downgrades oversized non-manual always_on records
  const oversized = resolveEffectiveDelivery({
    policy: app.engine.deliveryPolicy,
    targetKind: "memory",
    layer: "fact",
    textLength: DEFAULT_DELIVERY_POLICY.budgets.alwaysOnItemMaxChars + 50,
    states: [],
  });
  assert.equal(oversized.mode, "per_turn");
  assert.equal(oversized.downgradedFrom, "always_on");
});

test("ContextAssembler, MemoryView readable names, hidden filtering, Dreaming consolidation, and L0 revocation", async (t) => {
  const app = await new BestMemory().start();
  t.after(() => app.close());

  const space = new SpaceRef("t", "ws-dream");
  const access = new AccessContext("t", "owner", [space], [space]);

  const srcRefs = [];
  for (let i = 1; i <= 4; i++) {
    const ref = new SourceRef(space, "inline", `src-${i}`, "1");
    srcRefs.push(ref);
    await app.engine.observe(access, space, [
      {
        ref,
        speaker: "user",
        text: `Sandbox mounts configuration note ${i}: sandbox mounts require read-only protection.`,
      },
    ]);
    await app.engine.publish(access, {
      operationId: `op-ep-${i}`,
      expectedVersion: 0,
      record: {
        ref: new MemoryRef(space, `ep-${i}`, 1),
        layer: "episode",
        title: `Sandbox mounts episode ${i}`,
        subject: "owner",
        speaker: "user",
        content: `Sandbox mounts detail ${i}: sandbox mounts enforce read-only /memory.`,
        sources: [ref],
      },
    });
  }

  // Publish an internal hidden layer record (action_trace)
  await app.engine.publish(access, {
    operationId: "op-trace-1",
    expectedVersion: 0,
    record: {
      ref: new MemoryRef(space, "trace-1", 1),
      layer: "action_trace",
      title: "Raw tool trace",
      subject: "owner",
      speaker: "owner",
      content: '{"raw":"trace"}',
      claims: [{ predicate: "execution.action_sources", value: [[0, 1]] }],
      sources: srcRefs.slice(0, 2),
    },
  });

  // Publish a pinned manual episode to verify Dreaming never overrides authority="manual"
  setDeliveryMode(app.engine, access, {
    space,
    targetKind: "memory",
    targetId: "ep-1",
    mode: "always_on",
    authority: "manual",
    reason: "owner pinned",
  });

  // Run offline Dreaming consolidation (deterministic clustering without external LLM)
  const report = await runDreamingConsolidation(app.engine, access, space, {
    minEpisodesPerTopic: 3,
    maxTopics: 4,
  });
  assert.equal(report.topicsCreated, 1);
  assert.equal(report.promotedToIndex, 1);
  assert.ok(report.episodesAbsorbed >= 3);
  assert.equal(report.skippedManualOverrides, 1, "Dreaming must respect manual override on ep-1");

  // MemoryView hides action_trace and uses readable slug filenames for knowledge
  const view = new MemoryView(app.engine, access, {
    mounts: [{ path: "/memory", sources: [{ space, providerId: "sql-memory" }] }],
  });
  const rootDirs = (await view.list("/memory")).map((e) => e.name);
  assert.ok(rootDirs.includes("knowledge"));
  assert.ok(rootDirs.includes("episode"));
  assert.ok(!rootDirs.includes("action_trace"), "hidden layer must not appear in AI MemoryView");

  const knowledgeFiles = (await view.list("/memory/knowledge")).filter((e) => !e.synthetic);
  assert.equal(knowledgeFiles.length, 1);
  assert.match(knowledgeFiles[0].name, /^Topic-.*-[a-f0-9]{8}\.md$/i);
  const expectedFileName = readableMemoryFileName(
    knowledgeFiles[0].description ?? "",
    knowledgeFiles[0].ref.memoryId,
  );
  assert.equal(knowledgeFiles[0].name, expectedFileName);

  // ContextAssembler places pinned ep-1 in alwaysOn, knowledge topic in indexEntries, excludes hidden & demoted pull_only
  const assembled = await assembleContext({
    engine: app.engine,
    scope: access,
    request: { requestId: "req-1", query: "sandbox mounts", sessionId: "s-1" },
    runRecall: true,
  });
  assert.ok(assembled.alwaysOn.some((i) => i.key === "episode:ep-1"));
  assert.equal(assembled.indexEntries.length, 1);
  assert.ok(assembled.indexEntries[0].viewPath.startsWith("/memory/knowledge/"));
  assert.equal(assembled.inventory.action_trace, undefined);
  assert.equal(assembled.inventory.knowledge, 1);
  assert.ok(
    !assembled.perTurn.some(
      (h) => h.layer === "action_trace" || (h.ref && "memoryId" in h.ref && h.ref.memoryId === "ep-2"),
    ),
    "demoted pull_only ep-2 and hidden action_trace must not appear in perTurn push",
  );

  // Revoking one L0 source immediately invalidates dependent knowledge topic across ALL channels
  await app.engine.observe(access, space, [
    {
      ref: new SourceRef(space, "inline", "src-2", "2"),
      speaker: "user",
      withdrawn: true,
      text: null,
    },
  ]);
  const afterWithdraw = await assembleContext({
    engine: app.engine,
    scope: access,
    request: { requestId: "req-2", query: "sandbox mounts", sessionId: "s-1" },
    runRecall: true,
  });
  assert.equal(afterWithdraw.indexEntries.length, 0, "revoked L0 must invalidate derived knowledge in indexEntries");
  assert.equal(afterWithdraw.inventory.knowledge, undefined);
  assert.ok(
    !(await view.list("/memory")).some((e) => e.name === "knowledge"),
    "revoked L0 must remove knowledge from MemoryView simultaneously",
  );
});

test("layer contracts reject cycles without seed inputs", () => {
  const processors = {
    a: {consumesLayers: ["y"], producesLayers: ["x"]},
    b: {consumesLayers: ["x"], producesLayers: ["y"]},
  };
  assert.throws(() => validateLayerContracts({ processors, strict: true }), /reachable inputs/);
  assert.deepEqual(validateLayerContracts({ processors, externalLayers: ["y"], strict: true }).topologicalOrder, ["a", "b"]);
});
