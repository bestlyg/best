import test from "node:test";
import assert from "node:assert/strict";
import {
  BestMemory,
  assemble,
  defaultConfig,
  presetRegistry,
  refKey,
  AccessContext,
  MemoryRef,
  SourceRef,
  SpaceRef,
  compact,
  compactFrontier,
  readFacts,
  factPaths,
  FactPathLimitExceeded,
  FactPathRecall,
  FactQuestionPlanner,
  FactReader,
  RankedFactPathFallback,
  RecallPipeline,
  LatestEffective,
  resolveContext,
  recordActionTrace,
  recordFeedback,
  readActionStep,
  PermissionDenied,
  VersionConflict,
  SummaryInputBudgetError,
} from "best-memory";
const space = new SpaceRef("t", "preferences");
const grant = new AccessContext("t", "reader", [space], [space]);
const source = (id, text) => ({
  ref: new SourceRef(space, "inline", id, "1"),
  speaker: "author",
  text,
  occurredAt: "2025-01-01T00:00:00Z",
});
const note = source("a", "Aurora uses blue");
const withdraw = (s) => ({
  ...s,
  withdrawn: true,
  text: null,
  ref: { ...s.ref, sourceVersion: "2" },
});
function fact(key, subject, predicate, value, qualifiers = {}) {
  return {
    operationId: key,
    expectedVersion: 0,
    record: {
      ref: new MemoryRef(space, key, 1),
      layer: "fact",
      subject,
      title: predicate,
      speaker: "author",
      content: String(value),
      sources: [note.ref],
      claims: [{ predicate, value, qualifiers }],
    },
  };
}
async function open(t, options = {}) {
  const app = await new BestMemory(options).start();
  t.after(() => app.close());
  await app.engine.observe(grant, space, [note]);
  return app.engine;
}
test("current fact correction, path traversal, scope and time revalidation", async (t) => {
  const e = await open(t);
  const first = fact("one", "project", "name", "A");
  const second = fact("two", "project", "name", "Aurora", {
    links: [["corrects", "one", 1]],
  });
  const last = fact("three", "Aurora", "color", "blue");
  for (const r of [first, second, last]) await e.publish(grant, r);
  assert.deepEqual(
    (await readFacts(e, grant, { predicate: "name" })).map(
      (f) => f.claim.value,
    ),
    ["Aurora"],
  );
  assert.deepEqual(
    (await readFacts(e, grant, { allowedRefs: [first.record.ref] })).map(
      (f) => f.claim.value,
    ),
    ["A"],
  );
  const paths = await factPaths(e, grant, "project", ["name", "color"]);
  assert.deepEqual(
    paths.map((p) => p.map((e) => e.claim.value)),
    [["Aurora", "blue"]],
  );
  assert.deepEqual(
    await factPaths(e, grant.narrow([]), "project", ["name"]),
    [],
  );
  await e.observe(grant, space, [withdraw(note)]);
  assert.deepEqual(await readFacts(e, grant), []);
});
test("profile and episode reviewers publish verbatim citations in Unicode code points", async (t) => {
  const prefix = "🚀 Roster. ";
  const quote = "I use 🛠 tools.";
  const input = { ...source("unicode-review", prefix + quote), speaker: "user" };
  const model = {
    async completeJson(_system, _prompt, schema) {
      return schema.properties.facts
        ? { facts: [{ subject: "user", predicate: "preference", value: "tools", quote }] }
        : { items: [{ title: "Equipment", subject: "user", content: "Uses tools", quote }] };
    },
  };
  const base = defaultConfig();
  const processors = [
    { name: "profile", reviewer: "profile_reviewer", pluginId: "profile.review", layer: "fact" },
    { name: "episode", reviewer: "episode_reviewer", pluginId: "model.review", layer: "episode" },
  ];
  const app = await assemble({
    ...base,
    processors: processors.map(({ name }) => name),
    bindings: [
      ...base.bindings,
      { name: "test_model", pluginId: "host.model" },
      ...processors.flatMap(({ name, reviewer, pluginId }) => [{
        name: reviewer,
        pluginId,
        dependencies: pluginId === "model.review"
          ? { model: "test_model", store: base.storage }
          : { model: "test_model" },
      }, {
        name,
        pluginId: "review.processor",
        dependencies: { reviewer },
      }]),
    ],
  }, {}, presetRegistry({ model }));
  t.after(() => app.close());
  const { engine } = app;
  await engine.observe(grant, space, [input], { processors: processors.map(({ name }) => name) });

  const startChar = Array.from(prefix).length;
  const endChar = startChar + Array.from(quote).length;
  const citations = [];
  for (const { layer } of processors) {
    const [record] = engine.store.records(grant, layer);
    const evidence = await engine.readEvidence(grant, record.ref);
    assert.equal(evidence.sourceSelectors.length, 1);
    const [citation] = evidence.sourceSelectors;
    assert.equal(refKey(citation.source), refKey(input.ref));
    const { locator } = citation;
    assert.deepEqual(locator, { startChar, endChar });
    assert.equal(Array.from(input.text).slice(locator.startChar, locator.endChar).join(""), quote);
    assert.equal(await engine.readEvidence(grant.narrow([]), record.ref), undefined);
    citations.push(record.ref);
  }
  await engine.observe(grant, space, [withdraw(input)], { waitFor: "accepted" });
  for (const ref of citations) {
    assert.equal(await engine.readEvidence(grant, ref), undefined);
  }
});

test("configured recall delivers a complete directed path with current authorization", async (t) => {
  const query = "Which district contains the lab assigned to Meridian?";
  const plan = {
    subject: "Meridian",
    hops: [
      { predicate: "AssignedTo", reverse: true },
      { predicate: "district", reverse: false },
    ],
  };
  let planned = 0;
  const model = {
    async completeJson(_instructions, payload) {
      planned++;
      assert.deepEqual(JSON.parse(payload), {
        question: query,
        predicates: { AssignedTo: "Lab to team", district: "Lab to district" },
      });
      return plan;
    },
  };
  const base = defaultConfig();
  const app = await assemble({
    ...base,
    recall: "path",
    bindings: [
      ...base.bindings,
      { name: "test_model", pluginId: "host.model" },
      { name: "path_resolver", pluginId: "fact.corrections" },
      { name: "path_reader", pluginId: "fact.reader", dependencies: { resolver: "path_resolver" } },
      {
        name: "path_planner",
        pluginId: "fact.question",
        options: { predicates: { AssignedTo: "Lab to team", district: "Lab to district" } },
        dependencies: { model: "test_model" },
      },
      {
        name: "path",
        pluginId: "fact.path.recall",
        dependencies: { planner: "path_planner", reader: "path_reader", delegate: base.recall },
      },
    ],
  }, {}, presetRegistry({ model }));
  t.after(() => app.close());
  const firstSource = source("assignment", "North Lab is assigned to Meridian.");
  const secondSource = source("district", "North Lab is in Harbor.");
  await app.engine.observe(grant, space, [firstSource, secondSource]);
  const first = fact("assignment", "North Lab", "AssignedTo", "Meridian");
  const second = fact("district", "North Lab", "district", "Harbor");
  first.record.sources = [firstSource.ref];
  second.record.sources = [secondSource.ref];
  await app.engine.publish(grant, first);
  await app.engine.publish(grant, second);
  const output = [first.record.ref, second.record.ref].map(refKey);
  const evidence = await app.engine.recall(grant, query, 512);
  assert.deepEqual(evidence.map((item) => refKey(item.ref)), output);
  assert.deepEqual(evidence.flatMap((item) => item.sources.map(refKey)), [
    refKey(firstSource.ref),
    refKey(secondSource.ref),
  ]);

  for (const options of [
    { allowedRefs: [first.record.ref] },
    { limit: 1 },
    { overhead: () => 500 },
  ]) {
    const trace = {};
    await app.engine.recall(grant, query, 512, { ...options, trace });
    assert.equal(trace.channels?.fact_path, undefined);
  }
  const beforeNarrowing = planned;
  assert.deepEqual(await app.engine.recall(grant.narrow([]), query, 512), []);
  assert.equal(planned, beforeNarrowing);
  const ambiguity = fact("second-district", "North Lab", "district", "Hill");
  ambiguity.record.sources = [secondSource.ref];
  await app.engine.publish(grant, ambiguity);
  const ambiguous = {};
  await app.engine.recall(grant, query, 512, { trace: ambiguous });
  assert.equal(ambiguous.channels?.fact_path, undefined);

  await app.engine.observe(grant, space, [withdraw(secondSource)]);
  const revoked = {};
  const result = await app.engine.recall(grant, query, 512, { trace: revoked });
  assert.equal(revoked.channels?.fact_path, undefined);
  assert.ok(result.every((item) => !item.sources.some(
    (ref) => refKey(ref) === refKey(secondSource.ref),
  )));
});

test("ranked fact fallback only scores complete authorized paths and rechecks the winner", async (t) => {
  const query = "Where is the lab assigned to Meridian?";
  const route = (subject, ...predicates) => ({
    subject,
    hops: predicates.map(([predicate, reverse = false]) => ({ predicate, reverse })),
  });
  const north = route("Meridian", ["assigned", true], ["district"]);
  const south = route("Meridian", ["contract", true], ["district"]);
  const hidden = route("Meridian", ["hidden", true], ["district"]);
  const irrelevant = route("Aurora", ["assigned", true], ["district"]);
  let planned = { subject: null, hops: [] };
  let duringScore;
  const scoring = [];
  const fallback = new RankedFactPathFallback(
    { propose: () => [irrelevant, hidden, north, north, south] },
    { async score(actualQuery, texts) {
      assert.equal(actualQuery, query);
      scoring.push(texts);
      await duringScore?.();
      return texts.map((text) => text.endsWith("Harbor") ? 2 : 1);
    } },
  );
  const planner = new FactQuestionPlanner({ async completeJson() { return planned; } }, 1, {
    assigned: "Lab to team",
    contract: "Lab to contractor",
    hidden: "Unlisted lab to team",
    district: "Lab to district",
  });
  const delegate = new RecallPipeline({ retrievers: [{
    async retrieve() { return [{ ref: note.ref, score: 1, channel: "control" }]; },
  }] });
  const engine = await open(t, { recallPipeline: new FactPathRecall(
    planner, new FactReader(), delegate, { fallback },
  ) });
  const quoted = source("north", "The North Lab is in Harbor.");
  await engine.observe(grant, space, [quoted]);
  const northLink = fact("rank-north", "North Lab", "assigned", "Meridian");
  const northDistrict = fact("rank-harbor", "North Lab", "district", "Harbor");
  northDistrict.record.sources = [quoted.ref];
  const southLink = fact("rank-south", "South Lab", "contract", "Meridian");
  const southDistrict = fact("rank-hill", "South Lab", "district", "Hill");
  const hiddenLink = fact("rank-hidden", "Hidden Lab", "hidden", "Meridian");
  const hiddenDistrict = fact("rank-hidden-district", "Hidden Lab", "district", "Secret");
  for (const row of [northLink, northDistrict, southLink, southDistrict, hiddenLink, hiddenDistrict])
    await engine.publish(grant, row);
  const allowedRefs = [northLink, northDistrict, southLink, southDistrict].map((row) => row.record.ref);
  allowedRefs.push(note.ref);
  const trace = {};
  const result = await engine.recall(grant, query, 512, { allowedRefs, trace });
  assert.deepEqual(scoring, [["Meridian\nHarbor", "Meridian\nHill"]]);
  assert.deepEqual(result.map((item) => refKey(item.ref)), [
    refKey(northLink.record.ref),
    refKey(northDistrict.record.ref),
  ]);
  assert.deepEqual(trace.channels, { fact_path: 2 });

  planned = south;
  const primary = await engine.recall(grant, query, 512, { allowedRefs });
  assert.equal(primary.at(-1).text, "Hill");
  assert.equal(scoring.length, 1);
  planned = { subject: null, hops: [] };

  duringScore = () => engine.observe(grant, space, [withdraw(quoted)]);
  const revoked = {};
  const after = await engine.recall(grant, query, 512, { allowedRefs, trace: revoked });
  assert.deepEqual(after.map((item) => refKey(item.ref)), [refKey(note.ref)]);
  assert.equal(revoked.channels?.fact_path, undefined);
  assert.equal(scoring.length, 2);
});

test("path planning timeout returns the delegate result and ignores a late plan", async (t) => {
  const pending = Promise.withResolvers();
  const planner = new FactQuestionPlanner({
    async completeJson() { return pending.promise; },
  }, 1, { district: "Lab to district" });
  const delegate = new RecallPipeline({
    retrievers: [{
      async retrieve() {
        return [{ ref: note.ref, score: 1, channel: "control" }];
      },
    }],
  });
  const strategy = new FactPathRecall(
    planner, new FactReader(), delegate, { timeoutSeconds: 0.02 },
  );
  const engine = await open(t, { recallPipeline: strategy });
  const trace = {};
  const result = await engine.recall(grant, "Where is the lab?", 128, { trace });
  pending.resolve({
    subject: "lab",
    hops: [{ predicate: "district", reverse: false }],
  });
  assert.equal(result[0].text, note.text);
  assert.deepEqual(trace.channels, { control: 1 });
});

test("fact paths preserve reverse hops and search past incomplete branches without crossing spaces", async (t) => {
  const engine = await open(t);
  const other = new SpaceRef("t", "other");
  const both = new AccessContext("t", "reader", [space, other], [space, other]);
  const outside = {
    ...note,
    ref: new SourceRef(other, "inline", "outside", "1"),
  };
  await engine.observe(both, other, [outside]);
  const branch = fact("a-dead-end", "project", "assigned_to", "Ben");
  const live = fact("b-live", "project", "assigned_to", "Ana");
  const team = fact("c-team", "Ana", "member_of", "Platform");
  const unrelated = fact("d-other", "Ben", "member_of", "Operations");
  unrelated.record.ref = new MemoryRef(other, "d-other", 1);
  unrelated.record.sources = [outside.ref];
  for (const record of [branch, live, team, unrelated])
    await engine.publish(both, record);

  const paths = (result) =>
    result.map((path) => path.map((edge) => edge.ref.memoryId));
  assert.deepEqual(
    paths(
      await factPaths(engine, both, "project", ["assigned_to", "member_of"], {
        limit: 1,
      }),
    ),
    [["b-live", "c-team"]],
  );
  const reverse = [
    { predicate: "member_of", reverse: true },
    { predicate: "assigned_to", reverse: true },
  ];
  assert.deepEqual(paths(await factPaths(engine, both, "Platform", reverse)), [
    ["c-team", "b-live"],
  ]);
  assert.deepEqual(await factPaths(engine, both, "Operations", reverse), []);
  assert.deepEqual(
    await factPaths(engine, both, "Platform", reverse, {
      allowedRefs: [team.record.ref],
    }),
    [],
  );
  await assert.rejects(
    factPaths(engine, both, "Platform", reverse, { maxVisits: 1 }),
    FactPathLimitExceeded,
  FactPathRecall,
  FactQuestionPlanner,
  FactReader,
  RecallPipeline,
  );
  await engine.observe(grant, space, [withdraw(note)]);
  assert.deepEqual(await factPaths(engine, both, "Platform", reverse), []);
});
test("latest effective facts preserve tied, undated and multi-valued assertions", async (t) => {
  const engine = await open(t);
  const old = fact("old", "project", "owner", "A");
  const recent = fact("recent", "project", "owner", "B");
  const tied = fact("tied", "project", "owner", "C");
  const unknown = fact("unknown", "project", "owner", "D");
  const tagA = fact("tag-a", "project", "tag", "internal");
  const tagB = fact("tag-b", "project", "tag", "observed");
  old.record.effectiveFrom = tagA.record.effectiveFrom = "2025-01-01T00:00:00Z";
  recent.record.effectiveFrom =
    tied.record.effectiveFrom =
    tagB.record.effectiveFrom =
      "2025-02-01T00:00:00Z";
  for (const row of [old, recent, tied, unknown, tagA, tagB])
    await engine.publish(grant, row);
  const resolver = new LatestEffective(false, ["owner"]);
  const owners = await factPaths(engine, grant, "project", ["owner"], {
    resolver,
  });
  assert.deepEqual(owners.map(([edge]) => edge.claim.value).sort(), [
    "B",
    "C",
    "D",
  ]);
  const tags = await factPaths(engine, grant, "project", ["tag"], { resolver });
  assert.deepEqual(tags.map(([edge]) => edge.claim.value).sort(), [
    "internal",
    "observed",
  ]);
});
test("reverse fact lookups read conflicting values while retaining unscoped resolver inputs", async (t) => {
  const engine = await open(t);
  const previous = fact("previous", "project", "owner", "A");
  const replacement = fact("replacement", "project", "owner", "B");
  const unrelated = fact("unrelated", "other project", "owner", "C");
  previous.record.effectiveFrom = "2025-01-01T00:00:00Z";
  replacement.record.effectiveFrom = "2025-02-01T00:00:00Z";
  for (const row of [previous, replacement, unrelated])
    await engine.publish(grant, row);

  const hop = [{ predicate: "owner", reverse: true }];
  const latest = new LatestEffective(false, ["owner"]);
  const scoped = {
    selectionScope: latest.selectionScope,
    select(rows, context) {
      assert.deepEqual(rows.map((row) => row.ref.memoryId).sort(), [
        "previous",
        "replacement",
      ]);
      return latest.select(rows, context);
    },
  };
  assert.deepEqual(
    await factPaths(engine, grant, "A", hop, { resolver: scoped }),
    [],
  );
  assert.deepEqual(
    (await factPaths(engine, grant, "B", hop, { resolver: scoped })).map(
      ([edge]) => edge.ref.memoryId,
    ),
    ["replacement"],
  );
  const unscoped = {
    select(rows) {
      assert.deepEqual(rows.map((row) => row.ref.memoryId).sort(), [
        "previous",
        "replacement",
        "unrelated",
      ]);
      return latest.select(rows);
    },
  };
  assert.deepEqual(
    await factPaths(engine, grant, "A", hop, { resolver: unscoped }),
    [],
  );
});
test("predicate lookup checks the latest head even when its relation changes", async (t) => {
  const engine = await open(t);
  const original = fact("item", "project", "owner", "A");
  await engine.publish(grant, original);
  const newer = fact("second-write", "project", "contact", "B");
  newer.record.ref = new MemoryRef(space, "item", 2);
  newer.expectedVersion = 1;
  await engine.publish(grant, newer);
  assert.deepEqual(await factPaths(engine, grant, "project", ["owner"]), []);
  assert.deepEqual(await readFacts(engine, grant, { predicate: "owner" }), []);
  const contacts = await factPaths(engine, grant, "project", ["contact"]);
  assert.deepEqual(
    contacts.map(([item]) => item.claim.value),
    ["B"],
  );
  const removed = {
    operationId: "third-write",
    expectedVersion: 2,
    record: {
      ...newer.record,
      ref: new MemoryRef(space, "item", 3),
      withdrawn: true,
      content: null,
      claims: [],
      sources: [],
    },
  };
  await engine.publish(grant, removed);
  assert.deepEqual(await factPaths(engine, grant, "project", ["contact"]), []);
});
test("time guards affect both direct reads and descendants, including exact allowlists", async (t) => {
  const engine = await open(t);
  const guard = fact("guard", "project", "age", "old");
  guard.record.useRestrictions = [
    {
      connectionId: "inline",
      start: "2025-01-01T00:00:00Z",
      stop: "2025-02-01T00:00:00Z",
    },
  ];
  await engine.publish(grant, guard);
  const event = {
    ...source("new", "boundary"),
    occurredAt: "2025-02-01T00:00:00Z",
  };
  await engine.observe(grant, space, [event]);
  const child = fact("child", "project", "status", "boundary");
  child.record.sources = [event.ref];
  await engine.publish(grant, child);
  assert.deepEqual(await engine.recall(grant, "boundary", 128), []);
  assert.equal(
    await engine.readEvidence(grant, event.ref, { allowedRefs: [event.ref] }),
    undefined,
  );
  assert.equal(await engine.readEvidence(grant, child.record.ref), undefined);
  assert.ok(await engine.readEvidence(grant, note.ref));

  await engine.publish(grant, {
    expectedVersion: 1,
    operationId: "withdraw-time-guard",
    record: {
      ...guard.record,
      ref: new MemoryRef(space, "guard", 2),
      withdrawn: true,
      content: null,
      claims: [],
      sources: [],
      useRestrictions: [],
    },
  });
  assert.deepEqual(engine.store.restrictionRefs(grant), []);
  assert.equal((await engine.readEvidence(grant, event.ref)).text, event.text);
  assert.equal((await engine.readEvidence(grant, child.record.ref)).text, child.record.content);
});
test("unreviewable natural restrictions deny both delivery channels", async (t) => {
  const engine = await open(t);
  const guard = fact("guard", "project", "age", "old");
  guard.record.useRestrictions = ["only on request"];
  await engine.publish(grant, guard);
  assert.deepEqual(await engine.recall(grant, "Aurora", 512), []);
  assert.equal(await engine.readEvidence(grant, note.ref), undefined);
});
test("a restriction revision invalidates an in-flight eligibility decision", async (t) => {
  const checking = Promise.withResolvers();
  const decision = Promise.withResolvers();
  const engine = await open(t, {
    model: {
      async completeJson() {
        checking.resolve();
        return decision.promise;
      },
    },
  });
  const guard = fact("guard", "project", "policy", "reviewed");
  guard.record.useRestrictions = ["only on request"];
  await engine.publish(grant, guard);

  const pending = engine.readEvidence(grant, note.ref);
  await checking.promise;
  try {
    await engine.publish(grant, {
      expectedVersion: 1,
      operationId: "clear-policy",
      record: {
        ...guard.record,
        ref: new MemoryRef(space, "guard", 2),
        useRestrictions: [],
      },
    });
  } finally {
    decision.resolve([0]);
  }

  assert.equal(await pending, undefined);
  assert.deepEqual(engine.store.restrictionRefs(grant), []);
  assert.equal((await engine.readEvidence(grant, note.ref)).text, note.text);
});
test("hierarchical summaries persist exact dependencies, deduplicate and withdraw transitively", async (t) => {
  const engine = await open(t);
  const others = [
    source("b", "B"),
    source("c", "C"),
    source("d", "D"),
    source("e", "E"),
  ];
  await engine.observe(grant, space, others);
  const refs = [note, ...others].map((e) => e.ref);
  let calls = 0;
  const model = {
    async complete(_, prompt) {
      calls++;
      const input = JSON.parse(prompt);
      assert.ok(input.texts.length <= 2);
      return input.texts.join(" ");
    },
  };
  const options = { generation: "1", fanout: 2 };
  await assert.rejects(
    compact(engine, grant, refs, model, { ...options, maxInputChars: 2 }),
    SummaryInputBudgetError,
  );
  const root = await compact(engine, grant, refs, model, options);
  assert.equal((await engine.readEvidence(grant, root)).sources.length, 5);
  assert.deepEqual(await compact(engine, grant, refs, model, options), root);
  assert.equal(calls, 4);
  await engine.observe(grant, space, [withdraw(others[1])]);
  assert.equal(await engine.readEvidence(grant, root), undefined);
});
test("configured section selection retains original ranges and respects withdrawal", async (t) => {
  const base = defaultConfig();
  const app = await assemble({
    ...base,
    bindings: [
      ...base.bindings.map((binding) => binding.name === base.recall ? {
        ...binding,
        dependencies: { ...binding.dependencies, passage_filters: ["selected_section"] },
      } : binding),
      { name: "selected_section", pluginId: "relevant.section", options: { heading: "Entry [" } },
    ],
  });
  t.after(() => app.close());
  const prefix = "Entry [old]\n🧭 Previous verification is pending.\n";
  const selected = "Entry [new]\nThe beacon audit finished.\n";
  const archive = source("sectioned-archive", prefix + selected);
  await app.engine.observe(grant, space, [archive]);
  const [hit] = await app.engine.recall(grant, "beacon audit", 160);
  assert.equal(hit.text, selected);
  assert.deepEqual(hit.spans, [{ startChar: prefix.length, endChar: archive.text.length }]);
  assert.equal((await app.engine.readEvidence(grant, archive.ref)).text, archive.text);
  assert.deepEqual(await app.engine.recall(grant.narrow([]), "beacon audit", 160), []);
  await app.engine.observe(grant, space, [withdraw(archive)]);
  assert.deepEqual(await app.engine.recall(grant, "beacon audit", 160), []);
});

test("configured fallback filters only sources without a selected section", async (t) => {
  const base = defaultConfig();
  const app = await assemble({
    ...base,
    bindings: [
      ...base.bindings.map((binding) => binding.name === base.recall ? {
        ...binding,
        dependencies: { ...binding.dependencies, composition_filters: ["mixed"] },
      } : binding),
      { name: "sections", pluginId: "relevant.section", options: { heading: "Entry [" } },
      { name: "lexical_locator", pluginId: "term.window" },
      { name: "windows", pluginId: "lexical_window.passages", options: { max_chars: 18 },
        dependencies: { locator: "lexical_locator" } },
      { name: "mixed", pluginId: "source_fallback.passages",
        dependencies: { primary: "sections", fallback: "windows" } },
    ],
  });
  t.after(() => app.close());
  const prefix = "Entry [old]\n🧭 Previous verification is pending.\n";
  const selected = "Entry [new]\nThe beacon audit finished in May.\n";
  const archive = source("archive", prefix + selected);
  const loose = source("loose", "Field notes discuss a beacon verification and a pending review.");
  await app.engine.observe(grant, space, [archive, loose]);
  const bySource = new Map((await app.engine.recall(grant, "beacon", 200))
    .map((hit) => [hit.ref.sourceId, hit]));
  assert.deepEqual(bySource.get("archive").spans, [{ startChar: prefix.length, endChar: archive.text.length }]);
  assert.equal(bySource.get("archive").text, selected);
  assert.match(bySource.get("loose").text, /beacon/);
  assert.equal(bySource.get("loose").text.length, 18);
  assert.deepEqual(
    (await app.engine.recall(grant, "beacon", 200, { allowedRefs: [loose.ref] })).map((hit) => hit.text),
    [bySource.get("loose").text],
  );
  assert.deepEqual(await app.engine.recall(grant.narrow([]), "beacon", 200), []);
  await app.engine.observe(grant, space, [withdraw(archive)]);
  assert.deepEqual((await app.engine.recall(grant, "beacon", 200)).map((hit) => hit.text), [bySource.get("loose").text]);
});

test("configured BM25 section scoring weighs term frequency and section length", async (t) => {
  const long = "Entry [old]\n🧭 beacon " + "background ".repeat(24) + "\n";
  const short = "Entry [new]\nbeacon beacon reviewed.\n";
  const paragraphPrefix = "🧭 beacon " + "background ".repeat(24) + "\r\n \t\r\n";
  const paragraph = "Beacon beacon reviewed.\r\n";
  const scenarios = [
    { text: long + short, options: { heading: "Entry [" }, expected: long, startChar: 0 },
    { text: long + short, options: { heading: "Entry [", scoring: "bm25" }, expected: short, startChar: long.length },
    {
      text: paragraphPrefix + paragraph, options: { boundary: "paragraph", scoring: "bm25" },
      expected: paragraph, startChar: paragraphPrefix.length,
    },
  ];
  for (const { text, options, expected, startChar } of scenarios) {
    const archive = source("ranked-sections", text);
    const base = defaultConfig();
    const app = await assemble({
      ...base,
      bindings: [
        ...base.bindings.map((binding) => binding.name === base.recall ? {
          ...binding,
          dependencies: { ...binding.dependencies, passage_filters: ["selected_section"] },
        } : binding),
        {
          name: "selected_section", pluginId: "relevant.section",
          options,
        },
      ],
    });
    t.after(() => app.close());
    await app.engine.observe(grant, space, [archive]);
    const [hit] = await app.engine.recall(grant, "beacon", 500);
    assert.equal(hit.text, expected);
    assert.deepEqual(hit.spans, [{ startChar, endChar: startChar + expected.length }]);
    assert.deepEqual(await app.engine.recall(grant.narrow([]), "beacon", 500), []);
    await app.engine.observe(grant, space, [withdraw(archive)]);
    assert.deepEqual(await app.engine.recall(grant, "beacon", 500), []);
  }
});

test("summary frontier keeps ordered lineage, retains a fitting suffix and counts JSON escapes", async (t) => {
  const engine = await open(t);
  const inputs = [source("b", 'a"😀'), source("c", "bb"), source("d", "cc")];
  await engine.observe(grant, space, inputs);
  const refs = inputs.map((item) => item.ref);
  const prompts = [];
  const model = {
    async complete(_, prompt) {
      prompts.push(JSON.parse(prompt));
      return "mix";
    },
  };
  const options = { generation: "frontier", fanout: 2 };
  const budget = { limit: 2, maxChars: 5 };
  const firstPairSize = [
    ...JSON.stringify({ texts: ['a"😀', "bb"], target: null }),
  ].length;
  const frontier = await compactFrontier(
    engine,
    grant,
    refs,
    model,
    { ...options, maxInputChars: firstPairSize },
    budget,
  );
  const evidence = await engine.readEvidenceBatch(grant, frontier);
  assert.deepEqual(
    evidence.map((item) => item.text),
    ["mix", "cc"],
  );
  assert.deepEqual(
    evidence.flatMap((item) => item.sources),
    structuredClone(refs),
  );
  assert.deepEqual(prompts, [{ texts: ['a"😀', "bb"], target: null }]);
  assert.deepEqual(
    await compactFrontier(engine, grant, refs, model, options, budget),
    frontier,
  );
  assert.equal(prompts.length, 1);
  await assert.rejects(
    compactFrontier(
      engine,
      grant,
      refs.slice(0, 2),
      model,
      { ...options, maxInputChars: firstPairSize - 1 },
      { limit: 1, maxChars: 5 },
    ),
    SummaryInputBudgetError,
  );
  assert.equal(prompts.length, 1);
  await engine.observe(grant, space, [withdraw(inputs[0])]);
  await assert.rejects(
    compactFrontier(engine, grant, refs, model, options, budget),
    PermissionDenied,
  );
  assert.equal(await engine.readEvidence(grant, frontier[0]), undefined);
  assert.equal((await engine.readEvidence(grant, frontier[1])).text, "cc");
});
test("summary frontier can group by character budget while preserving ordered sources", async (t) => {
  const engine = await open(t);
  const inputs = Array.from({ length: 12 }, (_, index) =>
    source(`long-source-${index}`, String(index).padStart(2, "0") + "a".repeat(298)),
  );
  await engine.observe(grant, space, inputs);
  const refs = inputs.map((item) => item.ref);
  const requestWidths = [];
  const model = {
    async complete(_, prompt) {
      requestWidths.push(JSON.parse(prompt).texts.length);
      return "summary";
    },
  };
  for (const groupByCharacterBudget of [false, true]) {
    requestWidths.length = 0;
    const frontier = await compactFrontier(
      engine,
      grant,
      refs,
      model,
      { generation: `summary-grouping-${groupByCharacterBudget}`, fanout: 12, maxInputChars: 1700 },
      { limit: refs.length, maxChars: 800, groupByCharacterBudget },
    );
    const evidence = await engine.readEvidenceBatch(grant, frontier);
    assert.deepEqual(evidence.flatMap((item) => item.sources), structuredClone(refs));
    assert.ok(evidence.reduce((chars, item) => chars + item.text.length, 0) <= 800);
    assert.deepEqual(requestWidths, groupByCharacterBudget ? [5, 5] : [2, 2, 2, 2, 2]);
  }
});

test("context lifetime, precedence, UTF-8 spans, whole-item budgets and ambiguity", async (t) => {
  const engine = await open(t);
  const req = { requestId: "r", sessionId: "s", query: "Aurora" };
  const rules = [
    { key: "lang", target: "en" },
    { key: "lang", target: "中文", lifetime: "session", owner: "s" },
    { key: "lang", target: "other", lifetime: "request", owner: "other" },
    {
      key: "name",
      target: note.ref,
      sourceSpans: [{ startChar: 0, endChar: 6 }],
      required: true,
    },
  ];
  const result = await resolveContext(engine, grant, req, rules, 7);
  assert.deepEqual(
    result.items.map((i) => i.text),
    ["Aurora"],
  );
  assert.equal(result.missing[0].reason, "budget");
  assert.deepEqual(
    (await resolveContext(engine, grant, req, rules, 8)).items.map(
      (i) => i.text,
    ),
    ["Aurora", "中文"],
  );
  assert.equal(
    (await resolveContext(engine, grant, req, rules, 9, [])).missing[0]
      .required,
    true,
  );
  await assert.rejects(
    resolveContext(engine, grant, req, [rules[0], rules[0]], 9),
    /Ambiguous/,
  );
});
test("only completed actions form a trace, no inferred outcome or automatic feedback", async (t) => {
  const engine = await open(t);
  const rows = [
    { role: "user", content: "list notes" },
    {
      role: "assistant",
      tool_calls: [
        { id: "a", function: { name: "read", arguments: "{}" } },
        { id: "b", function: { name: "write", arguments: "{}" } },
      ],
    },
    { role: "tool", tool_call_id: "a", content: "ok" },
  ].map((m, i) => source("m" + i, JSON.stringify(m)));
  await engine.observe(grant, space, rows);
  const messages = rows.map((r) => r.ref);
  assert.equal(
    await recordActionTrace(engine, grant, messages.slice(0, 2)),
    undefined,
  );
  const { ref } = await recordActionTrace(engine, grant, messages);
  const body = JSON.parse((await engine.readEvidence(grant, ref)).text);
  assert.equal(body.observed_actions.length, 1);
  assert.ok(!("task_succeeded" in body));
  assert.equal((await readActionStep(engine, grant, ref, 0)).length, 2);
  assert.deepEqual(await readActionStep(engine, grant, ref, 0, [ref]), []);
  const args = {
    executionId: "run1",
    succeeded: true,
    observations: [note.ref],
  };
  const usage = { ref, stage: "applied" };
  const feedback = await recordFeedback(engine, grant, usage, args);
  assert.deepEqual(feedback, await recordFeedback(engine, grant, usage, args));
  await assert.rejects(
    recordFeedback(engine, grant, usage, { ...args, succeeded: false }),
    VersionConflict,
  );
  await engine.observe(grant, space, [withdraw(rows[2])]);
  assert.equal(await engine.readEvidence(grant, feedback.ref), undefined);
});
test("schedule requires explicit grants, drains in-flight authorization without doing work on close", async () => {
  let checks = 0,
    finish;
  const schedule = { space, processor: "episodes", intervalMs: 60000 };
  const authorize = () =>
    new Promise((resolve) => {
      checks++;
      finish = resolve;
    });
  assert.throws(
    () => new BestMemory({ formation: true, schedules: [schedule] }),
    /authorization/,
  );
  assert.throws(
    () =>
      new BestMemory({
        formation: true,
        authorize,
        schedules: [schedule, schedule],
      }),
    /Duplicate/,
  );
  const app = await new BestMemory({
    formation: true,
    authorize,
    schedules: [schedule],
  }).start();
  const closing = app.close();
  finish(grant);
  await closing;
  assert.equal(checks, 1);
  assert.equal(app.engine.state, "closed");
});
test("malformed or untrusted providers cannot widen access or leave a cursor after temporary failure", async (t) => {
  let unavailable = true;
  const e = await open(t, {
    connections: [
      {
        connectionId: "inline",
        providerId: "remote",
        policy: { recheckAccessOnUse: true },
      },
    ],
    providers: [
      {
        providerId: "remote",
        async readMany(_, rows) {
          return rows.map(({ ref }) => ({
            ref,
            status: unavailable ? "unavailable" : "ok",
            text: "test",
            actualVersion: ref.sourceVersion,
          }));
        },
      },
    ],
    embedding: {
      async embed() {
        return [[1]];
      },
    },
  });
  await assert.rejects(e.syncIndex(grant, space), /unavailable/);
  assert.equal(e.store.offset(space, "vector"), 0);
  unavailable = false;
  await e.syncIndex(grant, space);
  const [event] = e.store.changes(space, 0, e.store.seq(space));
  assert.ok(
    (await e.status(grant, space, event.operationId)).reached("vector"),
  );
  const bad = await open(t, {
    reranker: {
      async rank() {
        return [new MemoryRef(space, "injected", 1)];
      },
    },
  });
  await assert.rejects(bad.recall(grant, "aurora", 512), PermissionDenied);
});
