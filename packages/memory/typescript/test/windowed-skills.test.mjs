import test from "node:test";
import assert from "node:assert/strict";
import {
  AccessContext,
  ActionExampleComposer,
  ActiveSkillRetriever,
  BudgetComposer,
  MemoryEngine,
  MemoryRef,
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
