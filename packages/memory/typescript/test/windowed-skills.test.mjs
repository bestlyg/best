import test from "node:test";
import assert from "node:assert/strict";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import {
  AccessContext,
  ActionExampleComposer,
  ActiveSkillRetriever,
  BestMemory,
  refKey,
  BudgetComposer,
  MemoryEngine,
  MemoryRef,
  PluginRuntime,
  SQLiteSemanticStore,
  SourceRef,
  SpaceRef,
  WindowedActionSkillProcessor,
  builtinRegistry,
  recordActionTrace,
} from "../dist/index.mjs";

test("WindowedActionSkillProcessor, ActiveSkillRetriever, and ActionExampleComposer work end-to-end in TS", async () => {
  const registry = builtinRegistry();
  assert.ok(registry.has("action.skill_window.processor"));
  assert.ok(registry.has("action.skills.active"));

  const store = new SQLiteSemanticStore(":memory:");
  const calls = [];
  const model = {
    async completeJson(_sys, prompt) {
      calls.push(prompt);
      return {
        failure_audit: "Repeated examine without checking container state.",
        skills: [
          {
            title: "Check containers before repeating",
            content: "Open closed containers before taking objects.",
            evidence_traces: [1, 2],
            existing_slot: null,
          },
        ],
      };
    },
  };
  const processor = new WindowedActionSkillProcessor(model, {
    windowSize: 2,
    maxSkills: 2,
  });
  const engine = new MemoryEngine({
    store,
    processors: { windowed_skills: processor },
  });
  await engine.start();
  const space = new SpaceRef("t", "s");
  const access = new AccessContext("t", "u", [space], [space]);

  for (let i = 1; i <= 2; i++) {
    const uRef = new SourceRef(space, "inline", `u-${i}`, "1");
    const aRef = new SourceRef(space, "inline", `a-${i}`, "1");
    const tRef = new SourceRef(space, "inline", `t-${i}`, "1");
    await engine.observe(access, space, [
      { ref: uRef, speaker: "user", text: JSON.stringify({ role: "user", content: `Task ${i}: put mug on desk` }) },
      {
        ref: aRef,
        speaker: "assistant",
        text: JSON.stringify({
          role: "assistant",
          tool_calls: [{ id: `c${i}`, function: { name: "act", arguments: '{"cmd":"go to desk 1"}' } }],
        }),
      },
      {
        ref: tRef,
        speaker: "tool",
        text: JSON.stringify({ role: "tool", tool_call_id: `c${i}`, content: "You arrive at desk 1." }),
      },
    ]);
    await recordActionTrace(engine, access, [uRef, aRef, tRef], {
      feedback: { executionId: `exec-${i}`, succeeded: i === 2, observations: [] },
      executionReceipts: [tRef],
    });
  }

  const receipts = await engine.runProcessor(access, space, "windowed_skills");
  assert.equal(calls.length, 1);
  assert.equal(receipts.length, 1);

  const retriever = new ActiveSkillRetriever(store, { maxSkills: 2, baseScore: 0.65 });
  const hits = await retriever.retrieve("open container desk", access, 5);
  assert.equal(hits.length, 1);
  assert.equal(hits[0].channel, "action_skill");

  const s1 = new SourceRef(space, "inline", "s1", "1");
  const s2 = new SourceRef(space, "inline", "s2", "1");
  const skillEv = {
    ref: hits[0].ref,
    layer: "skill",
    title: "Check containers",
    text: "Open closed containers first.",
    subject: "u",
    speaker: "u",
    score: 0.8,
    sources: [s1],
  };
  const exLow = {
    ref: new MemoryRef(space, "ex-low", 1),
    layer: "example",
    title: "ex-low",
    text: "unrelated example",
    subject: "u",
    speaker: "u",
    score: 0.02,
    sources: [s1],
  };
  const exHigh = {
    ref: new MemoryRef(space, "ex-high", 1),
    layer: "example",
    title: "ex-high",
    text: "relevant high-fused example",
    subject: "u",
    speaker: "u",
    score: 0.06,
    sources: [s2],
  };
  const srcEv = {
    ref: s1,
    layer: "source",
    title: "src1",
    text: "raw source body",
    subject: "u",
    speaker: "u",
    score: 0.03,
    sources: [s1],
  };
  const composer = new ActionExampleComposer(
    new BudgetComposer({ layerLimits: { example: 0, skill: 0 } }),
    {
      replaceSources: true,
      maxExamples: 1,
      maxSkills: 1,
      rankByScore: true,
      allowDirectInsert: true,
    },
  );
  const req = {
    access,
    query: "open container",
    budget: 4000,
    limit: 5,
    cost: (item) => item.text.length,
  };
  const out = await composer.compose(req, [srcEv, exLow, exHigh, skillEv]);
  assert.deepEqual(
    out.map((x) => x.layer),
    ["skill", "example", "source"],
  );
  assert.equal(out[1].ref.memoryId, "ex-high");
});

test("action delivery keeps sources when a later skill cannot fit", async () => {
  const space = new SpaceRef("tenant", "maintenance");
  const sourceRef = new SourceRef(space, "inline", "note", "1");
  const base = { subject: "equipment", speaker: "operator", score: 1, sources: [sourceRef] };
  const source = { ...base, ref: sourceRef, title: "Log", text: "step log" };
  const first = { ...base, ref: new MemoryRef(space, "first", 1), title: "Check", text: "Check", layer: "skill" };
  const oversized = {
    ...base, ref: new MemoryRef(space, "oversized", 1), title: "Oversized", text: "x".repeat(18), layer: "skill",
  };
  const composer = new ActionExampleComposer(new BudgetComposer({ layerLimits: { skill: 0 } }), { maxSkills: 2 });
  const request = { budget: 17, limit: 5, cost: (item) => item.text.length };
  assert.deepEqual(await composer.compose(request, [source, first, oversized]), [first, source]);
});

test("a rejected skill reorder keeps the previously selected skill", async () => {
  const space = new SpaceRef("tenant", "maintenance");
  const sourceRef = new SourceRef(space, "inline", "log", "1");
  const base = { subject: "equipment", speaker: "operator", score: 1, sources: [sourceRef] };
  const source = { ...base, ref: sourceRef, title: "Log", text: "log", requestOnly: true };
  const notesRef = new SourceRef(space, "inline", "notes", "1");
  const notes = { ...base, ref: notesRef, title: "Notes", text: "oil", sources: [notesRef] };
  const previous = {
    ...base, ref: new MemoryRef(space, "previous", 1), layer: "skill", title: "Previous", text: "inspection",
  };
  const next = {
    ...base, ref: new MemoryRef(space, "next", 1), layer: "skill", title: "Next", text: "sensor",
  };
  const composer = new ActionExampleComposer({ compose: () => [source, notes, previous] }, { maxSkills: 2 });
  const request = {
    budget: 23,
    limit: 4,
    cost: (item, index) => item.text.length + (item === previous && index === 1 ? 10 : 0),
  };
  assert.deepEqual(await composer.compose(request, [next, previous, source, notes]), [next, source, notes, previous]);
});

test("direct action insertion cannot replace grouped or request-only evidence", async () => {
  const space = new SpaceRef("tenant", "maintenance");
  const source = (id, text) => {
    const ref = new SourceRef(space, "inline", id, "1");
    return { ref, title: id, text, subject: "equipment", speaker: "operator", score: 1, sources: [ref] };
  };
  const opening = source("opening", "start");
  const result = source("result", "state");
  opening.deliveryGroup = [opening.ref, result.ref];
  const requested = { ...source("requested", "id"), requestOnly: true };
  const example = {
    ...result, ref: new MemoryRef(space, "example", 1), layer: "example", title: "Example", text: "act",
  };
  const selected = [opening, result, requested];
  const composer = new ActionExampleComposer({ compose: () => selected }, { allowDirectInsert: true });
  const request = { budget: 12, limit: 5, cost: (item) => item.text.length };
  assert.deepEqual(await composer.compose(request, [...selected, example]), selected);
});

test("final background source cap runs after example replacement and preserves protected evidence", async () => {
  const space = new SpaceRef("tenant", "maintenance");
  const source = (id, text = id) => {
    const ref = new SourceRef(space, "inline", id, "1");
    return { ref, title: id, text, subject: "equipment", speaker: "operator", score: 1, sources: [ref] };
  };
  const replaced = source("replaced");
  const retained = source("retained");
  const excess = source("excess");
  const groupFirst = source("group-first");
  const groupLast = source("group-last");
  groupFirst.deliveryGroup = [groupFirst.ref, groupLast.ref];
  const requested = { ...source("request-only"), requestOnly: true };
  const example = {
    ...replaced,
    ref: new MemoryRef(space, "example", 1),
    layer: "example",
    title: "Example",
    text: "fix",
  };
  const ranked = [replaced, retained, excess, groupFirst, groupLast, requested, example];
  const delegate = { compose: () => ranked.slice(0, -1) };
  const request = { budget: 100, limit: 8, cost: (item) => item.text.length };
  const registry = builtinRegistry();
  registry.register({ pluginId: "test.selected", port: "composer", validate: () => ({}) }, () => delegate);
  const runtime = await new PluginRuntime(registry, [
    { name: "delegate", pluginId: "test.selected" },
    {
      name: "delivery",
      pluginId: "action.example.replace_sources",
      dependencies: { delegate: "delegate" },
      options: { max_background_sources: 1 },
    },
  ]).start();
  try {
    const enabled = runtime.get("delivery", "composer");
    const disabled = new ActionExampleComposer(delegate);
    assert.deepEqual(await enabled.compose(request, ranked), [example, retained, groupFirst, groupLast, requested]);
    assert.deepEqual(await disabled.compose(request, ranked),
      [example, retained, excess, groupFirst, groupLast, requested]);
    assert.deepEqual(await enabled.compose(request, ranked.slice(0, -1)),
      [replaced, groupFirst, groupLast, requested]);
    const positionCost = {
      ...request,
      budget: 70,
      cost: (item, index) => item.text.length + (item === groupFirst && index < 3 ? 70 : 0),
    };
    assert.deepEqual(await enabled.compose(positionCost, ranked),
      [example, retained, excess, groupFirst, groupLast, requested]);
  } finally {
    await runtime.close();
  }
  assert.throws(() => new ActionExampleComposer(delegate, { maxBackgroundSources: -1 }), RangeError);
});

test("active skill ordering uses indexed body terms with inline and file-backed storage", async () => {
  const root = await mkdtemp(join(tmpdir(), "best-skill-refs-"));
  try {
    for (const options of [{}, { storageRoot: root }]) {
      const app = await new BestMemory(options).start();
      try {
        const { engine } = app;
        const space = new SpaceRef("tenant", "maintenance");
        const access = new AccessContext("tenant", "operator", [space], [space]);
        const source = new SourceRef(space, "inline", "guide", "1");
        await engine.observe(access, space, [{ ref: source, speaker: "operator", text: "Field notes" }]);
        const records = [
          { ref: new MemoryRef(space, "a", 1), content: "Label spare parts by shelf." },
          { ref: new MemoryRef(space, "z", 1), content: "Calibrate the pressure sensor before replacement." },
        ].map((record) => ({
          ...record,
          layer: "skill",
          subject: "equipment",
          speaker: "operator",
          title: "Maintenance",
          sources: [source],
        }));
        for (const record of records) {
          await engine.publish(access, { record, expectedVersion: 0, operationId: record.ref.memoryId });
        }
        if (options.storageRoot)
          assert.equal(engine.store.get(records[1].ref).content, null);
        const retriever = new ActiveSkillRetriever(engine.store, { maxSkills: 1 });
        const query = "pressure sensor";
        const top = async (scope = access, allowed) =>
          (await retriever.retrieve(query, scope, 10, allowed)).map(({ ref }) => refKey(ref));

        assert.deepEqual(await top(), [refKey(records[1].ref)]);
        assert.deepEqual(await top(access, [records[0].ref]), [refKey(records[0].ref)]);
        assert.deepEqual(await top(access.narrow([])), []);
        await engine.publish(access, {
          expectedVersion: 1,
          operationId: "withdraw-sensor",
          record: {
            ...records[1],
            ref: new MemoryRef(space, "z", 2),
            withdrawn: true,
            content: null,
            sources: [],
          },
        });
        assert.deepEqual(await top(), [refKey(records[0].ref)]);
      } finally {
        await app.close();
      }
    }
  } finally {
    await rm(root, { recursive: true, force: true });
  }
});

test("windowed skills can retain terminal steps and multiline observations within budget", async () => {
  const variants = [
    { retainTraceTail: false, useObservationPrefix: false },
    { retainTraceTail: true, useObservationPrefix: false },
    { retainTraceTail: true, useObservationPrefix: true },
    { retainTraceTail: true, useObservationPrefix: true, useSpareObservationBudget: true },
    { distributeTraceSteps: true, useObservationPrefix: true },
  ];
  let compactTail;
  for (const variant of variants) {
    const { retainTraceTail, distributeTraceSteps, useObservationPrefix, useSpareObservationBudget } = variant;
    const store = new SQLiteSemanticStore(":memory:");
    let prompt;
    const model = {
      async completeJson(_instructions, input) {
        prompt = input;
        return { failure_audit: "", skills: [] };
      },
    };
    const maxTraceChars = 300;
    const processor = new WindowedActionSkillProcessor(model, {
      windowSize: 2,
      maxTraceChars,
      maxObservationChars: 40,
      ...variant,
    });
    const engine = new MemoryEngine({ store, processors: { skills: processor } });
    await engine.start();
    try {
      const space = new SpaceRef("t", "s");
      const access = new AccessContext("t", "u", [space], [space]);
      for (let trace = 1; trace <= 2; trace++) {
        const messages = [];
        const add = (speaker, message) => {
          const ref = new SourceRef(space, "inline", `trace-${trace}-${messages.length}`, "1");
          messages.push({ ref, speaker, text: JSON.stringify({ role: speaker, ...message }) });
          return ref;
        };
        add("user", { content: `Check station ${trace}` });
        const observations = [];
        const steps = trace === 1 ? 1 : 12;
        for (let step = 1; step <= steps; step++) {
          const id = `call-${step}`;
          add("assistant", {
            tool_calls: [{ id, function: { name: "inspect", arguments: JSON.stringify({ step }) } }],
          });
          observations.push(add("tool", {
            tool_call_id: id,
            content: step === steps
              ? `Terminal observation ${trace}\nResult: ready${trace === 1 ? " and status checked" : ""}`
              : distributeTraceSteps && step === 6 ? "Withdrawn intermediate observation" : `Intermediate result ${step}`,
          }));
        }
        await engine.observe(access, space, messages);
        await recordActionTrace(engine, access, messages.map(({ ref }) => ref), {
          feedback: { executionId: `execution-${trace}`, succeeded: trace === 1, observations: [] },
          executionReceipts: observations,
        });
        if (distributeTraceSteps && trace === 2) {
          const observation = observations[5];
          await engine.observe(access, space, [{
            ref: new SourceRef(space, observation.connectionId, observation.sourceId, "2"),
            speaker: "tool",
            withdrawn: true,
          }]);
        }
      }

      if (distributeTraceSteps) {
        const writeOnly = new AccessContext("t", "u", [], [space]);
        await assert.rejects(engine.runProcessor(writeOnly, space, "skills"), /requires readable source scope/);
        assert.equal(prompt, undefined);
      }
      await engine.runProcessor(access, space, "skills");
      assert.match(prompt, /  1\. inspect\({"step":1}\) -> Terminal observation 1/);
      if (useObservationPrefix) {
        assert.match(prompt, /Terminal observation 1 Result: ready an…/);
        assert.doesNotMatch(prompt, /status checked/);
      } else {
        assert.doesNotMatch(prompt, /Result: ready/);
      }
      const longTrace = prompt.match(/outcome=failed \| steps=12[^\n]*\n(?:  [^\n]*\n?)*/)?.[0].trimEnd();
      assert.ok(longTrace);
      assert.ok(longTrace.length <= maxTraceChars);
      assert.match(longTrace, /  1\. inspect/);
      if (retainTraceTail || distributeTraceSteps) {
        const numbers = Array.from(longTrace.matchAll(/^  (\d+)\./gm), (match) => Number(match[1]));
        assert.deepEqual(numbers, [...new Set(numbers)].sort((a, b) => a - b));
        assert.ok(longTrace.includes(`(${12 - numbers.length} steps omitted)`));
        const terminal = "  12. inspect({\"step\":12}) -> Terminal observation 2";
        if (distributeTraceSteps) {
          assert.match(longTrace, /^  6\. inspect\(\{"step":6\}\)$/m);
          assert.doesNotMatch(prompt, /Withdrawn intermediate observation/);
          assert.ok(longTrace.includes(`${terminal} Result: ready`));
        } else if (useSpareObservationBudget) {
          const compact = compactTail.split("\n");
          const actual = longTrace.split("\n");
          assert.equal(actual.length, compact.length);
          for (const [index, line] of compact.entries()) {
            assert.ok(actual[index] === line || actual[index].startsWith(line + " "));
          }
        } else {
          if (!useObservationPrefix) compactTail = longTrace;
          assert.ok(longTrace.endsWith(useObservationPrefix ? `${terminal} Result: ready` : terminal));
        }
      } else {
        assert.doesNotMatch(longTrace, /Terminal observation 2/);
        assert.match(longTrace, /more steps/);
      }
    } finally {
      await engine.close();
      store.close();
    }
  }
});

test("windowed skills reuse short observations' spare capacity for earlier tool output", async () => {
  const store = new SQLiteSemanticStore(":memory:");
  const maxTraceChars = 200;
  let prompt;
  const processor = new WindowedActionSkillProcessor({
    async completeJson(_instructions, input) {
      prompt = input;
      return { failure_audit: "", skills: [] };
    },
  }, { windowSize: 2, maxTraceChars, maxObservationChars: 160, useSpareObservationBudget: true });
  const engine = new MemoryEngine({ store, processors: { skills: processor } });
  await engine.start();
  try {
    const space = new SpaceRef("t", "s");
    const access = new AccessContext("t", "u", [space], [space]);
    const details = "a".repeat(140);
    for (let trace = 1; trace <= 2; trace++) {
      const messages = [];
      const add = (role, fields) => {
        const ref = new SourceRef(space, "inline", `trace-${trace}-${messages.length}`, "1");
        messages.push({ ref, speaker: role, text: JSON.stringify({ role, ...fields }) });
        return ref;
      };
      add("user", { content: `Inspect devices ${trace}` });
      const receipts = [`Details\n${details}`, "Status\nok"].map((content, index) => {
        const id = `inspect-${index}`;
        add("assistant", {
          tool_calls: [{ id, function: { name: "inspect", arguments: JSON.stringify({ device: index }) } }],
        });
        return add("tool", { tool_call_id: id, content });
      });
      await engine.observe(access, space, messages);
      await recordActionTrace(engine, access, messages.map(({ ref }) => ref), {
        feedback: { executionId: `inspection-${trace}`, succeeded: true, observations: [] },
        executionReceipts: receipts,
      });
    }
    await engine.runProcessor(access, space, "skills");

    const summaries = [...prompt.matchAll(/outcome=succeeded \| steps=2 \| task=Inspect devices \d\n  1\. [^\n]*\n  2\. [^\n]*/g)];
    assert.equal(summaries.length, 2);
    for (const [summary] of summaries) {
      assert.equal(summary.length, maxTraceChars);
      assert.match(summary, / -> Details a+…\n  2\./);
      assert.match(summary, / -> Status ok$/);
    }
  } finally {
    await engine.close();
    store.close();
  }
});
