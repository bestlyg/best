import test from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, writeFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { termPositions, terms } from "../dist/text.mjs";
import {
  AccessContext,
  ActionExampleComposer,
  ActionExampleCurator,
  BeforeSectionFilter,
  BestMemory,
  BigramFeatures,
  BudgetComposer,
  CrossEncoderPassageFilter,
  CrossEncoderRanker,
  FactPredicates,
  FactResolutionComposer,
  HttpPairScorer,
  HttpVectorIndex,
  InMemoryVectorIndex,
  JsonFieldFilter,
  LatestEffective,
  LexicalRetriever,
  LinkedPassageFilter,
  LocalDirectoryProvider,
  LongSourcePassageFilter,
  MemoryEngine,
  MemoryRef,
  MilvusVectorIndex,
  OpenAIEmbeddingModel,
  OpenAIModel,
  OverflowExcerpt,
  PluginRuntime,
  QWEN_PRESET,
  QdrantVectorIndex,
  RecallPipeline,
  RetainedNeighborComposer,
  SentenceSpanContext,
  SQLiteSemanticStore,
  SQLiteVectorIndex,
  SessionCohesionComposer,
  SessionComposer,
  SourceProjectionComposer,
  SourceProjectionRanker,
  SourceRef,
  SpaceRef,
  SlidingTextChunker,
  TermFeatures,
  TermWindowLocator,
  TypePolicy,
  VectorRetriever,
  advancedConfig,
  assemble,
  builtinRegistry,
  coreRegistry,
  createOpenAIClient,
  createRecallRequest,
  defaultConfig,
  passagesFromEvidence,
  refKey,
  recommendedConfig,
  validateLayerContracts,
} from "best-memory";

test("linked passage path scores retain the earlier evidence within a shared passage budget", async () => {
  const space = new SpaceRef("tenant", "history");
  const notes = ["harbor cedar", "cedar violet", "violet atlantic", "harbor plum", "plum forest"];
  const refs = notes.map((_, i) => new SourceRef(space, "inline", String(i), "1"));
  const passages = new Map(refs.map((ref, i) => [
    refKey(ref),
    { ref, chunks: [{ startChar: 0, endChar: notes[i].length, text: notes[i] }] },
  ]));
  const scores = new Map([["violet atlantic", 5], ["plum forest", 4], ["harbor plum", 3]]);
  const calls = [];
  const scorer = {
    async score(query, texts) {
      calls.push(texts);
      assert.equal(query, "harbor");
      return texts.map((text) => text === "harbor plum\nplum forest" ? 8 : scores.get(text) ?? 0);
    },
  };
  const options = { anchors: 2, links: 3, hops: 2, maxPathPassages: 3 };
  const selected = async (filter) => [...(await filter.select("harbor", passages)).keys()];
  const path = new LinkedPassageFilter(options, { pathScorer: scorer });
  assert.deepEqual(await selected(path), refs.slice(0, 3).map(refKey));
  assert.deepEqual(new Set(calls[0]), new Set(notes));

  const registry = builtinRegistry().register(
    { pluginId: "fixture.scorer", port: "scorer", validate: (value) => value },
    () => scorer,
  );
  const runtime = await new PluginRuntime(registry, [
    { name: "scorer", pluginId: "fixture.scorer" },
    {
      name: "path",
      pluginId: "linked.passages",
      options: { anchors: 2, links: 3, hops: 2, max_path_passages: 3, path_score_max_chars: 80 },
      dependencies: { path_scorer: "scorer" },
    },
  ]).start();
  try {
    const filter = runtime.get("path", "passage_filter");
    assert.deepEqual(await selected(filter), [refs[0], refs[3], refs[4]].map(refKey));
    assert.ok(calls[1].includes("harbor cedar\ncedar violet\nviolet atlantic"));
    assert.equal(calls[1].length, notes.length);

    const access = new AccessContext("tenant", "user", [space], [space]);
    const recallPipeline = new RecallPipeline({
      retrievers: [{ async retrieve() {
        return refs.map((ref) => ({ ref, score: 1, channel: "fixture" }));
      } }],
      passageFilters: [filter],
    });
    await using engine = await new MemoryEngine({ recallPipeline }).start();
    await engine.observe(access, space, refs.map((ref, i) => ({ ref, text: notes[i], speaker: "user" })),
      { waitFor: "indexed" });
    const recall = (allowedRefs) => engine.recall(access, "harbor", 1024, { limit: 5, allowedRefs });
    const sourceIds = (hits) => hits.map((item) => item.ref.sourceId).sort();
    assert.deepEqual(sourceIds(await recall()), ["0", "3", "4"]);
    assert.deepEqual(sourceIds(await recall(refs.filter((_, i) => i !== 3))), ["0", "1", "2"]);
    await engine.observe(access, space, [{
      ref: new SourceRef(space, "inline", "3", "2"), speaker: "user", withdrawn: true,
    }], { waitFor: "indexed" });
    assert.deepEqual(sourceIds(await recall()), ["0", "1", "2"]);
  } finally {
    await runtime.close();
  }

  const bounded = new LinkedPassageFilter({ ...options, pathScoreMaxChars: 12 }, { pathScorer: scorer });
  assert.deepEqual(await selected(bounded), refs.slice(0, 3).map(refKey));
  assert.deepEqual(new Set(calls.at(-1)), new Set(notes));

  const callsBeforeFitting = calls.length;
  const fits = new LinkedPassageFilter({ ...options, maxPathPassages: 5 }, { pathScorer: scorer });
  assert.deepEqual(await selected(fits), refs.map(refKey));
  assert.equal(calls.length, callsBeforeFitting);
  assert.throws(() => new LinkedPassageFilter(options), /both a scorer and a passage budget/);
  assert.throws(() => new LinkedPassageFilter({}, { pathScorer: scorer }), /both a scorer and a passage budget/);
  const malformed = new LinkedPassageFilter(options, { pathScorer: { async score() { return [NaN]; } } });
  await assert.rejects(() => selected(malformed), /Invalid path relevance scores/);
});

test("linked passage line context expands only the offered line after path scoring", async () => {
  const space = new SpaceRef("tenant", "line-context");
  const line = "harbor cedar. Batch log 📄.";
  const notes = [`${line}\nUnrelated header.`, "cedar violet", "violet atlantic", "harbor plum", "plum forest"];
  const refs = notes.map((_, i) => new SourceRef(space, "inline", String(i), "1"));
  const passages = new Map(refs.map((ref, i) => [
    refKey(ref),
    { ref, chunks: [{ startChar: 40, endChar: 40 + notes[i].length, text: notes[i] }] },
  ]));
  passages.get(refKey(refs[0])).chunks.unshift({ startChar: 0, endChar: 7, text: "Minutes" });
  const calls = [];
  const scorer = {
    async score(_query, texts) {
      calls.push(texts);
      return texts.map((text) => text.endsWith("violet atlantic") ? 1 : 0);
    },
  };
  const options = { anchors: 2, links: 3, hops: 2, maxPathPassages: 3, pathScoreMaxChars: 768 };
  const ordinary = new LinkedPassageFilter(options, { pathScorer: scorer });
  const plain = await ordinary.select("harbor", passages);
  const key = refKey(refs[0]);
  assert.deepEqual(plain.get(key), [{ startChar: 40, endChar: 40 + "harbor cedar.".length }]);

  const registry = builtinRegistry().register(
    { pluginId: "fixture.scorer", port: "scorer", validate: (value) => value },
    () => scorer,
  );
  const limit = [...line].length;
  const runtime = await new PluginRuntime(registry, [
    { name: "scorer", pluginId: "fixture.scorer" },
    {
      name: "path",
      pluginId: "linked.passages",
      options: { anchors: 2, links: 3, hops: 2, max_path_passages: 3, path_score_max_chars: 768, line_context_chars: limit },
      dependencies: { path_scorer: "scorer" },
    },
  ]).start();
  try {
    const filter = runtime.get("path", "passage_filter");
    const expanded = await filter.select("harbor", passages);
    assert.deepEqual([...expanded.keys()], [...plain.keys()]);
    assert.deepEqual(expanded.get(key), [{ startChar: 40, endChar: 40 + line.length }]);
    assert.deepEqual(calls[1], calls[0]);
  } finally {
    await runtime.close();
  }

  const bounded = new LinkedPassageFilter({ ...options, lineContextChars: limit - 1 }, { pathScorer: scorer });
  assert.deepEqual(await bounded.select("harbor", passages), plain);
  assert.deepEqual(calls[2], calls[0]);
  assert.throws(() => new LinkedPassageFilter({ lineContextChars: -1 }), /nonnegative character limit/);
});

test("term windows preserve slice scoring and tie order across overlapping windows", () => {
  function sliceWindows(text, weights, { width, overlap, limit }) {
    const candidates = [];
    for (const [, start] of termPositions(text, new Set(weights.keys()))) {
      const startChar = Math.max(0, Math.min(text.length - width, start - Math.floor(width / 3)));
      const endChar = Math.min(text.length, startChar + width);
      const span = { startChar, endChar };
      const score = [...new Set(terms(text, span))].reduce((total, term) => total + (weights.get(term) ?? 0), 0);
      if (score > 0) candidates.push({ score, span });
    }
    candidates.sort((a, b) => b.score - a.score || a.span.startChar - b.span.startChar);
    const chosen = [];
    const separation = Math.max(1, (width - Math.min(overlap, width - 1)) / 2);
    for (const { span } of candidates) {
      if (chosen.length >= limit) break;
      if (chosen.every((item) => Math.abs(item.startChar - span.startChar) >= separation)) chosen.push(span);
    }
    return chosen;
  }

  const locator = new TermWindowLocator();
  const texts = [
    "alpha ALPHABET, alpha beta betamax beta alpha alpha gamma beta",
    "甲乙A甲 alpha甲𠮷乙 alpha·beta・乙 gamma 甲 ALPHA",
    "İ alpha K K İ beta 甲 beta ALPHA ΣΣ alpha",
    "甲 alphabet alpha beta𠮷alpha gamma.beta ".repeat(24),
  ];
  const weightSets = [
    new Map([["alpha", 1], ["beta", 3], ["甲", 2], ["乙", 0], ["k", 1]]),
    new Map([["alpha", 0.3], ["beta", -0.2], ["甲", 0.1], ["i", 0.5]]),
  ];
  for (const text of texts) {
    for (const weights of weightSets) {
      for (const width of [1, 2, 5, 8, 17, 30, 128]) {
        for (const overlap of [0, 3, width]) {
          const options = { width, overlap, limit: 5 };
          assert.deepEqual(locator.locate(text, weights, options), sliceWindows(text, weights, options));
        }
      }
    }
  }
});

test("builtinRegistry and coreRegistry expose full plugin catalog and presets", async (t) => {
  const core = coreRegistry();
  assert.equal(core.plugins.size, 6);
  const full = builtinRegistry();
  assert.ok(full.plugins.size >= 159);
  for (const id of [
    "memory.store",
    "sqlite.store",
    "lexical.bm25",
    "vector.search",
    "long_source.passages",
    "cross_encoder.passages",
    "linked.passages",
    "source_projection.compose",
    "retained_neighbor.compose",
    "session.compose",
    "session_cohesion.compose",
    "action.example.replace_sources",
    "profile.review",
    "profile.evolution",
    "fact.path.recall",
    "view.service",
  ]) {
    assert.ok(full.has(id), `missing plugin ${id}`);
  }

  const defCfg = defaultConfig();
  assert.equal(defCfg.recall, "recall");
  const assembled = await assemble(defCfg);
  t.after(() => assembled.close());
  const space = new SpaceRef("t", "s");
  const access = new AccessContext("t", "u", [space], [space]);
  await assembled.engine.observe(access, space, [
    {
      ref: new SourceRef(space, "inline", "m1", "1"),
      speaker: "user",
      text: "Aurora deployment budget approved",
    },
  ]);
  const hits = await assembled.engine.recall(access, "Aurora budget", 512);
  assert.equal(hits.length, 1);
  assert.match(hits[0].text, /Aurora/);
  assert.equal(QWEN_PRESET.name, "qwen38-27b");
  assert.equal(QWEN_PRESET.version, "2.0.2");
  const qwenApp = await new BestMemory({ preset: "qwen38-27b@2.0.2" }).start();
  t.after(() => qwenApp.close());
  assert.equal(qwenApp.describe().preset, "qwen38-27b");
  assert.equal(qwenApp.describe().version, "2.0.2");
  assert.equal(qwenApp.describe().targetModel, "qwen38_27b_junlian_tp4");
  assert.deepEqual(qwenApp.describe().extends, ["advanced@1.0.0"]);
  assert.ok(recommendedConfig().bindings.some((b) => b.pluginId === "rrf.fusion"));
  assert.ok(advancedConfig({ offline: true }).bindings.some((b) => b.pluginId === "adaptive.routing"));
});

test("source projection can discount late lineage using its global rank", async (t) => {
  const space = new SpaceRef("tenant", "space");
  const access = new AccessContext("tenant", "agent", [space], [space]);
  const direct = Array.from({ length: 6 }, (_, i) => {
    const ref = new SourceRef(space, "inline", String(i), "1");
    return { ref, text: String(i), title: "", subject: "user", score: 1, sources: [ref] };
  });
  const derived = {
    ref: new MemoryRef(space, "summary", 1), text: "summary", title: "",
    subject: "user", score: 0, sources: [direct[1].ref], layer: "knowledge",
  };
  const bindings = [{ name: "budget", pluginId: "budget.compose" }];
  for (const [name, options] of [
    ["local", { k: 1, retain_derived: true }],
    ["global", { k: 1, retain_derived: true, global_lineage_rank: true }],
  ]) {
    bindings.push({
      name, pluginId: "source_projection.compose", options,
      dependencies: { delegate: "budget" },
    });
  }
  const runtime = await new PluginRuntime(builtinRegistry(), bindings).start();
  t.after(() => runtime.close());
  const request = createRecallRequest({
    access, query: "query", budget: 100, limit: 1, at: new Date().toISOString(),
    historical: false, sourceQueries: [],
  });
  const local = runtime.get("local", "composer");
  const global = runtime.get("global", "composer");
  const late = [...direct, derived];
  assert.deepEqual(await local.compose(request, late), [direct[1]]);
  assert.deepEqual(await global.compose(request, late), [direct[0]]);
  const early = [direct[0], derived, ...direct.slice(1)];
  assert.deepEqual(await global.compose(request, early), [direct[1]]);
  const uncovered = createRecallRequest({
    ...request, uncoveredCitations: new Set([`${refKey(derived.ref)}|${refKey(direct[1].ref)}`]),
  });
  assert.deepEqual(await global.compose(uncovered, early), [direct[0]]);
  const expanded = createRecallRequest({ ...request, limit: early.length });
  const selected = await global.compose(expanded, early);
  assert.equal(selected[1], derived);
});

test("query-window cross-encoder scores late matches and returns the original evidence", async (t) => {
  const space = new SpaceRef("tenant", "archive");
  const texts = [
    "background ".repeat(14) + "start",
    "history ".repeat(14) + "rare cedar leaf is growing near the bridge.",
    "brief entry",
  ];
  const sources = texts.map((text, i) => {
    const ref = new SourceRef(space, "inline", String(i), "1");
    return { ref, text, title: "", subject: "user", speaker: "user", score: 3 - i, sources: [ref] };
  });
  const calls = [];
  const registry = builtinRegistry().register(
    { pluginId: "recorded.scorer", port: "scorer", validate: (raw) => raw },
    () => ({
      async score(query, documents) {
        calls.push({ query, documents });
        return documents.map((doc) => doc.includes("rare cedar") ? 1 : 0);
      },
    }),
  );
  const runtime = await new PluginRuntime(registry, [
    { name: "scorer", pluginId: "recorded.scorer" },
    {
      name: "ranker", pluginId: "cross_encoder.rank",
      options: { max_candidates: 3, query_window_chars: 32 },
      dependencies: { scorer: "scorer" },
    },
  ]).start();
  t.after(() => runtime.close());
  const picked = await runtime.get("ranker", "ranker").rank("rare cedar", sources);
  const metadata = "user\nuser\n\n";
  assert.equal(calls[0].query, "rare cedar");
  assert.equal(calls[0].documents.length, sources.length);
  assert.equal(calls[0].documents[0], metadata + texts[0].slice(0, 32));
  assert.ok(calls[0].documents[1].startsWith(metadata));
  assert.ok(calls[0].documents[1].includes("rare cedar"));
  assert.ok(calls[0].documents[1].length <= metadata.length + 32);
  assert.equal(calls[0].documents[2], metadata + texts[2]);
  assert.deepEqual(picked, [sources[1], sources[0], sources[2]]);
  assert.equal(picked[0], sources[1]);
});

test("BM25 LexicalRetriever and VectorIndex + RecallPipeline work end-to-end", async (t) => {
  const store = new SQLiteSemanticStore();
  t.after(() => store.close());
  const space = new SpaceRef("t", "demo");
  const access = new AccessContext("t", "u", [space], [space]);
  const s1 = new SourceRef(space, "inline", "s1", "1");
  const s2 = new SourceRef(space, "inline", "s2", "1");

  const mem = new BestMemory({ store });
  await mem.start();
  t.after(() => mem.close());
  await mem.engine.observe(access, space, [
    {
      ref: s1,
      speaker: "alice",
      text: "PostgreSQL vacuum tuning reduces bloat",
      locator: { session: "sess-1", ordinal: 0 },
    },
    {
      ref: s2,
      speaker: "bob",
      text: "Redis cluster failover guide",
      locator: { session: "sess-1", ordinal: 1 },
    },
  ]);

  const bm25 = new LexicalRetriever(store);
  const lexHits = await bm25.retrieve("PostgreSQL vacuum", access, 5);
  assert.equal(lexHits.length, 1);
  assert.equal(lexHits[0].ref.sourceId, "s1");

  const vecIndex = new InMemoryVectorIndex();
  const embedder = {
    async embed(texts) {
      return texts.map((txt) =>
        txt.toLowerCase().includes("redis") ? [0, 1] : [1, 0],
      );
    },
  };
  vecIndex.upsert(s1, [{ ref: s1, text: "pg", vector: [1, 0], startChar: 0, endChar: 2 }]);
  vecIndex.upsert(s2, [{ ref: s2, text: "redis", vector: [0, 1], startChar: 0, endChar: 5 }]);

  const sqlVec = new SQLiteVectorIndex();
  t.after(() => sqlVec.close());
  sqlVec.upsert(s2, [{ ref: s2, text: "redis", vector: [0, 1], startChar: 0, endChar: 5 }]);
  const sqlHits = sqlVec.search(access, [0, 1], 5);
  assert.equal(sqlHits.length, 1);
  assert.equal(sqlHits[0].ref.sourceId, "s2");

  const vecRetriever = new VectorRetriever(vecIndex, embedder, {
    projectMatches: false,
  });
  const pipeline = new RecallPipeline({
    retrievers: [bm25, vecRetriever],
    composer: new BudgetComposer({ coverage: true }),
  });
  const req = createRecallRequest({
    access,
    query: "Redis failover",
    budget: 2000,
    limit: 5,
    at: new Date().toISOString(),
    historical: false,
    sourceQueries: [],
  });
  const delivered = await pipeline.run(req, async (refs) =>
    mem.engine.readEvidenceBatch(access, refs),
  );
  assert.ok(delivered.length >= 1);
  assert.equal(delivered[0].ref.sourceId, "s2");
});

test("recall filters keep projected passages in original source coordinates", async () => {
  const space = new SpaceRef("tenant", "space");
  const access = new AccessContext("tenant", "user", [space], [space]);
  const ref = new SourceRef(space, "inline", "evidence", "1");
  const key = refKey(ref);
  const prefix = "Unselected 🧾 introduction. ";
  const first = "Renewal starts in April.";
  const middle = " Omitted material. ";
  const second = "Notify the assigned reviewer.";
  const text = prefix + first + middle + second + " An unrelated ending.";
  const firstSpan = { startChar: prefix.length, endChar: prefix.length + first.length };
  const secondSpan = {
    startChar: firstSpan.endChar + middle.length,
    endChar: firstSpan.endChar + middle.length + second.length,
  };
  const source = { ref, text, title: "", subject: "", speaker: "", score: 0, sources: [] };
  const sourceChars = Array.from(text).length;
  const choose = (startChar, endChar) => new Map([[key, [{ startChar, endChar }]]]);
  const pipeline = new RecallPipeline({
    retrievers: [{
      async retrieve() {
        return [{ ref, score: 1, channel: "test", spans: [firstSpan, secondSpan] }];
      },
    }],
    passageFilters: [{
      async select(_query, entries) {
        assert.deepEqual(entries.get(key).chunks.map((chunk) => chunk.text), [first, second]);
        assert.deepEqual(entries.get(key).chunks.map((chunk) => chunk.sourceChars), [sourceChars, sourceChars]);
        return choose(secondSpan.startChar + 11, secondSpan.startChar + 19);
      },
    }],
    deliveryFilters: [{
      async select(_query, entries) {
        assert.deepEqual(entries.get(key).chunks.map((chunk) => chunk.text), [second]);
        return choose(secondSpan.startChar, secondSpan.endChar);
      },
    }],
    spanContext: new SentenceSpanContext(),
  });
  const request = createRecallRequest({ access, query: "assigned reviewer", budget: 100, limit: 2 });
  const delivered = await pipeline.run(request, async () => [source]);
  assert.equal(delivered[0].text, second);
  assert.deepEqual(delivered[0].spans, [secondSpan]);
  const crossesGap = new RecallPipeline({
    ...pipeline.options,
    passageFilters: [{
      async select() {
        return choose(firstSpan.endChar - 2, secondSpan.startChar + 2);
      },
    }],
  });
  await assert.rejects(crossesGap.run(request, async () => [source]), /unavailable source range/);
});

test("cross-encoder expands passages by Unicode characters within the offered source range", async (t) => {
  const space = new SpaceRef("tenant", "passage-expansion");
  const access = new AccessContext("tenant", "user", [space], [space]);
  const ref = new SourceRef(space, "inline", "receipt", "1");
  const key = refKey(ref);
  const text = "Outside🧾 甲🌱needle📚乙 unoffered material. Secondary passage.";
  const spanOf = (part) => {
    const startChar = text.indexOf(part);
    return { startChar, endChar: startChar + part.length };
  };
  const candidateFilter = {
    async select() {
      return new Map([[key, [spanOf("needle"), spanOf("Secondary passage.")]]]);
    },
  };
  const scorer = {
    async score(_query, passages) {
      assert.deepEqual(passages, ["needle", "Secondary passage."]);
      return [1, 0];
    },
  };
  for (const [padding, expected] of [[1, "🌱needle📚"], [2, "甲🌱needle📚乙"], [20, "甲🌱needle📚乙"]]) {
    await t.test(`expand ${padding} characters`, async () => {
      const recallPipeline = new RecallPipeline({
        retrievers: [{
          async retrieve() {
            return [{ ref, score: 1, channel: "test", spans: [
              spanOf("甲🌱needle📚乙"), spanOf("Secondary passage."),
            ] }];
          },
        }],
        passageFilters: [new CrossEncoderPassageFilter({
          maxPairs: 2, maxPassages: 1, expandBeforeChars: padding, expandAfterChars: padding,
        }, scorer, candidateFilter)],
      });
      await using engine = await new MemoryEngine({ recallPipeline }).start();
      await engine.observe(access, space, [{ ref, text, speaker: "user" }], { waitFor: "indexed" });
      const [native] = await engine.recall(access, "needle", 100);
      assert.equal(native.text, expected);
      assert.deepEqual(native.spans, [spanOf(expected)]);
      const [portable] = await engine.recall(access, "needle", 100, { spanOffsets: "codePoint" });
      const startChar = Array.from(text.slice(0, spanOf(expected).startChar)).length;
      assert.equal(portable.text, expected);
      assert.deepEqual(portable.spans, [{ startChar, endChar: startChar + Array.from(expected).length }]);
      assert.deepEqual(await engine.recall(access.narrow([]), "needle", 100), []);
      await engine.observe(access, space, [{
        ref: new SourceRef(space, ref.connectionId, ref.sourceId, "2"), speaker: "user", withdrawn: true,
      }], { waitFor: "indexed" });
      assert.deepEqual(await engine.recall(access, "needle", 100), []);
    });
  }
});

test("long-source filtering counts Unicode characters in available and original source text", async (t) => {
  const space = new SpaceRef("tenant", "long-source-length");
  const access = new AccessContext("tenant", "user", [space], [space]);
  const short = new SourceRef(space, "inline", "short", "1");
  const long = new SourceRef(space, "inline", "long", "1");
  const sources = [
    { ref: short, text: "🌱🌱🌱🌱", speaker: "user" },
    { ref: long, text: "甲🌱乙📚丙丁", speaker: "user" },
  ];
  const firstTwoCharacters = [{ startChar: 0, endChar: 2, offsetUnit: "codePoint" }];
  for (const [lengthBasis, spans, expectedText] of [
    ["available", undefined, sources[1].text],
    ["source", firstTwoCharacters, "甲🌱"],
  ]) {
    await t.test(lengthBasis, async () => {
      const calls = [];
      const delegate = {
        async select(_query, entries) {
          calls.push([...entries.values()].map(({ ref, chunks }) =>
            [ref.sourceId, chunks.map(({ text, sourceChars }) => [text, sourceChars])]));
          return null;
        },
      };
      const recallPipeline = new RecallPipeline({
        retrievers: [{
          async retrieve() {
            return sources.map(({ ref }) => ({ ref, score: 1, channel: "test", spans }));
          },
        }],
        passageFilters: [new LongSourcePassageFilter({ minChars: 6, lengthBasis }, delegate)],
      });
      await using engine = await new MemoryEngine({ recallPipeline }).start();
      await engine.observe(access, space, sources, { waitFor: "indexed" });
      await engine.recall(access, "notes", 100);
      assert.deepEqual(calls, [[[long.sourceId, [[expectedText, 6]]]]]);
      const narrowed = await engine.recall(access, "notes", 100, { allowedRefs: [short] });
      assert.deepEqual(narrowed.map(({ ref }) => ref), [short]);
      assert.equal(calls.length, 1);
    });
  }
});

test("recall can keep an affordable whole-source match alongside oversized and passage-only matches", async () => {
  const space = new SpaceRef("tenant", "whole-match");
  const access = new AccessContext("tenant", "user", [space], [space]);
  const text = ["Header. quartz note. End.", `${"x".repeat(44)}quartz entry`, "Prefix. quartz route"];
  const sources = text.map((body, index) => ({
    ref: new SourceRef(space, "inline", String(index), "1"), text: body, speaker: "user",
  }));
  const matchedText = ["quartz note", "quartz entry", "quartz route"];
  const spans = text.map((body, index) => {
    const from = body.indexOf(matchedText[index]);
    return { startChar: from, endChar: from + matchedText[index].length };
  });
  const registry = builtinRegistry();
  registry.register({ pluginId: "test.whole", port: "retriever", validate: (options) => options }, () => ({
    async retrieve() {
      return sources.slice(0, 2).map(({ ref }) => ({ ref, score: 1, channel: "lexical" }));
    },
  }));
  registry.register({ pluginId: "test.passages", port: "retriever", validate: (options) => options }, () => ({
    async retrieve() {
      return sources.map(({ ref }, index) => ({ ref, score: 1, channel: "vector", spans: [spans[index]] }));
    },
  }));
  const runtime = await new PluginRuntime(registry, [
    { name: "whole", pluginId: "test.whole" },
    { name: "passages", pluginId: "test.passages" },
    {
      name: "recall", pluginId: "recall.pipeline", options: { prefer_whole_source_matches: true },
      dependencies: { retrievers: ["whole", "passages"] },
    },
  ]).start();
  try {
    const recallPipeline = runtime.get("recall", "recall");
    await using engine = await new MemoryEngine({ recallPipeline }).start();
    await engine.observe(access, space, sources, { waitFor: "indexed" });
    const recall = (allowedRefs) => engine.recall(access, "quartz", 66, {
      limit: 3, overhead: (item) => item.text === text[1] ? 11 : 1, allowedRefs,
    });
    const delivered = await recall();
    assert.deepEqual(delivered.map((item) => item.text), [text[0], matchedText[1], matchedText[2]]);
    assert.equal(delivered[0].spans, undefined);
    assert.deepEqual(delivered[1].spans, [spans[1]]);
    assert.deepEqual(delivered[2].spans, [spans[2]]);
    assert.deepEqual((await recall([sources[2].ref])).map((item) => item.text), [matchedText[2]]);
    await engine.observe(access, space, [{
      ref: new SourceRef(space, "inline", "0", "2"), speaker: "user", withdrawn: true,
    }], { waitFor: "indexed" });
    assert.deepEqual((await recall()).map((item) => item.text), matchedText.slice(1));
  } finally {
    await runtime.close();
  }
});

test("recall can include adjacent Unicode text around authorized source matches within budget", async () => {
  const space = new SpaceRef("tenant", "match-context");
  const access = new AccessContext("tenant", "user", [space], [space]);
  const ref = new SourceRef(space, "inline", "1", "1");
  const text = "P😀qREVIEW😀tailZ";
  const match = { startChar: 4, endChar: 10 };
  const registry = builtinRegistry();
  registry.register({ pluginId: "test.padded_match", port: "retriever", validate: (options) => options }, () => ({
    async retrieve() {
      return [{ ref, score: 1, channel: "vector", spans: [match] }];
    },
  }));
  const runtime = await new PluginRuntime(registry, [
    { name: "matches", pluginId: "test.padded_match" },
    {
      name: "recall", pluginId: "recall.pipeline", options: { match_span_context_chars: 2 },
      dependencies: { retrievers: ["matches"] },
    },
  ]).start();
  try {
    const recallPipeline = runtime.get("recall", "recall");
    await using engine = await new MemoryEngine({ recallPipeline }).start();
    await engine.observe(access, space, [{ ref, text, speaker: "user" }], { waitFor: "indexed" });
    const recall = (budget, allowedRefs) => engine.recall(access, "review", budget, {
      limit: 1, overhead: () => 4, allowedRefs,
    });
    const [expanded] = await recall(13, [ref]);
    assert.equal(expanded.text, "😀qREVIEW😀");
    assert.deepEqual(expanded.spans, [{ startChar: 1, endChar: 12 }]);
    const [original] = await recall(12, [ref]);
    assert.equal(original.text, "REVIEW");
    assert.deepEqual(original.spans, [match]);
    assert.deepEqual(await recall(13, []), []);
    const baseline = new RecallPipeline({ ...recallPipeline.options, matchSpanContextChars: 0 });
    const request = createRecallRequest({ access, query: "review", budget: 13, limit: 1 });
    const [unexpanded] = await baseline.run(request, async () => [{ ...expanded, text, spans: undefined }]);
    assert.equal(unexpanded.text, "REVIEW");
  } finally {
    await runtime.close();
  }
});

test("budget composition fits a ranked window inside an already projected source", async () => {
  const space = new SpaceRef("tenant", "fit-budget");
  const access = new AccessContext("tenant", "user", [space], [space]);
  const paragraph = "words before atlas confirmation after";
  const texts = ["atlas", `noise hidden background ${paragraph} omitted`, "short"];
  const sources = texts.map((text, index) => {
    const ref = new SourceRef(space, "inline", String(index), "1");
    return { ref, text, title: "", subject: "", speaker: "user", score: 0, sources: [ref] };
  });
  const paragraphStart = texts[1].indexOf(paragraph);
  const retrievers = [{
    async retrieve() {
      return sources.map(({ ref }, index) => ({
        ref, score: 3 - index, channel: "test",
        ...(index === 1 ? { spans: [
          { startChar: 0, endChar: 5 },
          { startChar: paragraphStart, endChar: paragraphStart + paragraph.length },
        ] } : {}),
      }));
    },
  }];
  const runtime = await new PluginRuntime(builtinRegistry(), [{
    name: "budget", pluginId: "budget.compose", options: { fit_min_chars: 12 },
  }]).start();
  try {
    const withBudget = new RecallPipeline({ retrievers, composer: runtime.get("budget", "composer") });
    const request = createRecallRequest({
      access, query: "atlas", budget: 34, limit: 3, overhead: () => 1,
    });
    const baseline = await new RecallPipeline({ retrievers }).run(request, async () => sources);
    assert.deepEqual(baseline.map((item) => item.ref), [sources[0].ref, sources[2].ref]);

    const [first, window, ...rest] = await withBudget.run(request, async () => sources);
    assert.deepEqual(rest, []);
    assert.equal(first.text, texts[0]);
    assert.deepEqual(window.ref, sources[1].ref);
    assert.match(window.text, /atlas/);
    const [span] = window.spans;
    assert.ok(span.startChar >= paragraphStart && span.endChar <= paragraphStart + paragraph.length);
    assert.equal(window.text, texts[1].slice(span.startChar, span.endChar));
    assert.equal(request.cost(first, 0) + request.cost(window, 1), 34);

    const costly = createRecallRequest({ ...request, overhead: (item) => item.spans?.length === 1 ? 2 : 1 });
    assert.deepEqual((await withBudget.run(costly, async () => sources)).map((item) => item.ref),
      baseline.map((item) => item.ref));
  } finally {
    await runtime.close();
  }
});

test("remainder composition appends budget-rejected sources under the original quotas", async () => {
  const space = new SpaceRef("tenant", "remainder-budget");
  const access = new AccessContext("tenant", "user", [space], [space]);
  const texts = [
    "Atlas ".repeat(3),
    "historical detail ".repeat(6) + "Atlas verified.",
    "Atlas",
    "other background ".repeat(6) + "Atlas caveat.",
  ];
  const ranked = texts.map((text, index) => {
    const ref = new SourceRef(space, "inline", String(index), "1");
    return { ref, text, title: "", subject: "", speaker: "user", score: 4 - index, sources: [ref] };
  });
  const request = createRecallRequest({ access, query: "Atlas", budget: 55, limit: 4, overhead: (_, index) => index });
  const baseline = await new BudgetComposer().compose(request, ranked);
  const options = { remainderWindowChars: 12, remainderLimit: 1, sourceLimit: 3 };
  const selected = await new BudgetComposer(options).compose(request, ranked);
  assert.deepEqual(selected.slice(0, 2), baseline);
  assert.equal(selected.length, 3);
  const last = selected[2];
  assert.equal(last.ref, ranked[1].ref);
  assert.match(last.text, /Atlas/);
  const [span] = last.spans;
  assert.equal(last.text, ranked[1].text.slice(span.startChar, span.endChar));
  assert.ok(selected.reduce((sum, item, index) => sum + request.cost(item, index), 0) <= 55);
  assert.deepEqual(await new BudgetComposer({ ...options, sourceLimit: 2 }).compose(request, ranked), baseline);
  assert.deepEqual(await new BudgetComposer({
    ...options, sourceSpeakerBudgetPercent: { user: 45 },
  }).compose(request, ranked), baseline);
});

test("remainder budgeting can retain a continuous window from a rejected projection", async () => {
  const space = new SpaceRef("tenant", "projected-remainder");
  const access = new AccessContext("tenant", "user", [space], [space]);
  const first = "opening note";
  const relevant = "documented quartz result with an exact timestamp";
  const original = `📄 ${first} omitted middle ${relevant} omitted suffix`;
  const sources = ["metadata", original, "end"].map((text, index) => {
    const ref = new SourceRef(space, "inline", String(index), "1");
    return { ref, text, title: "", subject: "", speaker: "user", score: 0, sources: [ref] };
  });
  const { ref } = sources[1];
  const start = (phrase) => original.indexOf(phrase);
  const spans = [first, relevant].map((phrase) => ({
    startChar: start(phrase), endChar: start(phrase) + phrase.length,
  }));
  const retrievers = [{
    async retrieve() {
      return sources.map((item, index) => ({
        ref: item.ref, score: 3 - index, channel: "test",
        ...(index === 1 ? { spans } : {}),
      }));
    },
  }];
  const options = { remainder_window_chars: 18, remainder_limit: 1, source_limit: 3 };
  const runtime = await new PluginRuntime(builtinRegistry(), [
    { name: "default", pluginId: "budget.compose", options },
    {
      name: "projected", pluginId: "budget.compose",
      options: { ...options, remainder_include_projected: true },
    },
  ]).start();
  try {
    const request = createRecallRequest({
      access, query: "quartz timestamp", budget: 36, limit: 3, overhead: (_, index) => index,
    });
    const assemble = (composer) => new RecallPipeline({ retrievers, composer }).run(request, async () => sources);
    const baseline = await assemble(runtime.get("default", "composer"));
    assert.deepEqual(baseline.map((item) => item.ref), [sources[0].ref, sources[2].ref]);
    const selected = await assemble(runtime.get("projected", "composer"));
    assert.deepEqual(selected.slice(0, 2), baseline);

    const window = selected[2];
    assert.equal(window.ref, ref);
    assert.equal(window.spans.length, 1);
    assert.match(window.text, /quartz|timestamp/);
    const [{ startChar, endChar }] = window.spans;
    assert.ok(startChar >= spans[1].startChar && endChar <= spans[1].endChar);
    assert.equal(window.text, original.slice(startChar, endChar));
    assert.ok(selected.reduce((sum, item, index) => sum + request.cost(item, index), 0) <= request.budget);

    const capped = new BudgetComposer({
      remainderWindowChars: 18, remainderIncludeProjected: true, sourceLimit: 2,
    });
    assert.deepEqual(await assemble(capped), baseline);

    const recallPipeline = new RecallPipeline({ retrievers, composer: runtime.get("projected", "composer") });
    await using engine = await new MemoryEngine({ recallPipeline }).start();
    await engine.observe(access, space, sources, { waitFor: "indexed" });
    const recall = (allowedRefs) => engine.recall(access, request.query, request.budget, {
      limit: request.limit, overhead: request.overhead, allowedRefs,
    });
    assert.deepEqual((await recall()).map((item) => item.ref), [sources[0].ref, sources[2].ref, ref]);
    const visible = [sources[0].ref, sources[2].ref];
    assert.deepEqual((await recall(visible)).map((item) => item.ref), visible);
    await engine.observe(access, space, [{
      ref: new SourceRef(space, ref.connectionId, ref.sourceId, "2"),
      speaker: "user",
      withdrawn: true,
    }], { waitFor: "indexed" });
    assert.deepEqual((await recall()).map((item) => item.ref), visible);
  } finally {
    await runtime.close();
  }
});

test("overflow excerpts preserve original source coordinates across projected passages", async () => {
  const space = new SpaceRef("tenant", "overflow-projection");
  const access = new AccessContext("tenant", "user", [space], [space]);
  const ref = new SourceRef(space, "inline", "receipt", "1");
  const source = {
    ref, text: "🧾prefix alpha diagnostic hidden beta complete tail",
    title: "", subject: "", speaker: "", score: 0, sources: [ref],
  };
  const sourceSpan = (text) => {
    const startChar = source.text.indexOf(text);
    return { startChar, endChar: startChar + text.length };
  };
  const recallPipeline = new RecallPipeline({
    retrievers: [{
      async retrieve() {
        return [{
          ref, score: 1, channel: "test",
          spans: [sourceSpan("alpha diagnostic"), sourceSpan("beta complete")],
        }];
      },
    }],
    overflow: new OverflowExcerpt({ start: () => "alpha ".length }),
  });
  await using engine = await new MemoryEngine({ recallPipeline }).start();
  await engine.observe(access, space, [source], { waitFor: "indexed" });

  const [item] = await engine.recall(access, "diagnostic beta", 17);
  assert.equal(item.text, "diagnostic\n…\nbeta");
  assert.deepEqual(item.spans, [sourceSpan("diagnostic"), sourceSpan("beta")]);
  assert.equal(item.spans.map(({ startChar, endChar }) =>
    source.text.slice(startChar, endChar)).join("\n…\n"), item.text);

  const [portable] = await engine.recall(access, "diagnostic beta", 17, { spanOffsets: "codePoint" });
  assert.deepEqual(portable.spans, item.spans.map(({ startChar, endChar }) =>
    ({ startChar: startChar - 1, endChar: endChar - 1 })));
});

test("vector recall skips query embeddings when the granted space has no indexed chunks", async (t) => {
  const requested = new SpaceRef("tenant", "requested");
  const unrelated = new SpaceRef("tenant", "unrelated");
  const writer = new AccessContext("tenant", "owner", [requested, unrelated], [requested, unrelated]);
  const reader = writer.narrow([requested]);
  const source = (space) => ({
    ref: new SourceRef(space, "inline", "receipt", "1"),
    text: "not a lexical match",
    speaker: "user",
  });
  for (const Index of [InMemoryVectorIndex, SQLiteVectorIndex]) {
    for (const usePipeline of [false, true]) {
      await t.test(`${Index.name} with ${usePipeline ? "configured" : "default"} recall`, async () => {
        const index = new Index();
        let queryCalls = 0;
        let available = false;
        const embedQuery = () => {
          queryCalls++;
          if (!available) throw Error("Embedding service unavailable");
          return [1, 0];
        };
        const query = "needle";
        const embedding = {
          async embed(texts) {
            return texts.map((text) => text === query ? embedQuery() : [1, 0]);
          },
          async embedQuery() { return embedQuery(); },
        };
        const recallPipeline = usePipeline
          ? new RecallPipeline({ retrievers: [new VectorRetriever(index, embedding)] })
          : undefined;
        await using engine = await new MemoryEngine({ embedding, vectors: index, recallPipeline }).start();
        assert.deepEqual(await engine.recall(reader, query, 100), []);
        await engine.observe(writer, unrelated, [source(unrelated)], { waitFor: "indexed" });
        assert.deepEqual(await engine.recall(reader, query, 100, { historical: true }), []);
        assert.equal(queryCalls, 0);

        await engine.observe(writer, requested, [source(requested)], { waitFor: "indexed" });
        await assert.rejects(engine.recall(reader, query, 100), /Embedding service unavailable/);
        available = true;
        const hits = await engine.recall(reader, query, 100);
        assert.deepEqual(hits.map(({ ref }) => refKey(ref)), [refKey(source(requested).ref)]);
        assert.equal(queryCalls, 2);
      });
    }
  }
});

test("vector recall projects real chunk offsets after supplementary Unicode characters", async () => {
  const space = new SpaceRef("tenant", "unicode");
  const access = new AccessContext("tenant", "user", [space], [space]);
  const ref = new SourceRef(space, "inline", "receipt", "1");
  const source = {
    ref, text: "🧾旧计划：停用。🚀新任务：归档。结束。", title: "", subject: "", speaker: "", score: 0, sources: [],
  };
  const chunker = new SlidingTextChunker(8, 0);
  const parts = chunker.chunks(source);
  const wanted = parts[1];
  const index = new InMemoryVectorIndex();
  const embedding = {
    async embed(values) {
      return values.map((value) => value === wanted.text ? [1, 0] : [0, 1]);
    },
    async embedQuery() { return [1, 0]; },
  };
  const retriever = new VectorRetriever(index, embedding);
  const recallPipeline = new RecallPipeline({ retrievers: [retriever] });
  await using engine = await new MemoryEngine({ embedding, chunker, recallPipeline, vectors: index }).start();
  await engine.observe(access, space, [source], { waitFor: "indexed" });
  const [item] = await engine.recall(access, "新任务", 100);
  const startChar = source.text.indexOf(wanted.text);
  assert.equal(item.text, wanted.text);
  assert.deepEqual(item.spans, [{ startChar, endChar: startChar + wanted.text.length }]);
  const [portable] = await engine.recall(access, "新任务", 100, { spanOffsets: "codePoint" });
  assert.equal(portable.text, wanted.text);
  assert.deepEqual(portable.spans, [{ startChar: wanted.startChar, endChar: wanted.endChar }]);
  const lexical = new LexicalRetriever(engine.store, { scoringUnit: "passage", spanChars: 8 });
  const [hit] = await lexical.retrieve("新任务", access, 2);
  assert.deepEqual(hit.spans, item.spans);
});

test("configured delivery expansion appends verified source passages within the remaining budget", async () => {
  const space = new SpaceRef("tenant", "delivery-expansion");
  const access = new AccessContext("tenant", "user", [space], [space]);
  const anchor = new MemoryRef(space, "summary", 1);
  const sources = ["note alpha", "note beta", "note ignored"].map((text, index) => ({
    ref: new SourceRef(space, "inline", String(index), "1"),
    text,
    speaker: "user",
  }));
  const registry = builtinRegistry();
  registry.register({ pluginId: "test.anchor", port: "retriever", validate: (options) => options }, () => ({
    async retrieve() {
      return [{ ref: anchor, score: 1, channel: "summary" }];
    },
  }));
  registry.register({ pluginId: "test.supplement", port: "passage_filter", validate: (options) => options }, () => ({
    async select(_query, passages) {
      const selected = new Map();
      for (const source of sources.slice(0, 2)) {
        if (passages.has(refKey(source.ref))) {
          selected.set(refKey(source.ref), [{ startChar: 5, endChar: source.text.length }]);
        }
      }
      return selected;
    },
  }));
  registry.register({ pluginId: "test.supplement-ranker", port: "ranker", validate: (options) => options }, () => ({
    async rank(_query, evidence) {
      return [...evidence].reverse().map((item) => ({ ...item, text: "not the source" }));
    },
  }));
  const runtime = await new PluginRuntime(registry, [
    { name: "anchor", pluginId: "test.anchor" },
    { name: "linked", pluginId: "source.lineage" },
    { name: "filter", pluginId: "test.supplement" },
    { name: "rank", pluginId: "test.supplement-ranker" },
    {
      name: "recall", pluginId: "recall.pipeline",
      dependencies: {
        retrievers: ["anchor"], delivery_expander: "linked",
        supplement_filters: ["filter"], supplement_ranker: "rank",
      },
    },
  ]).start();
  try {
    await using engine = await new MemoryEngine({ recallPipeline: runtime.get("recall", "recall") }).start();
    await engine.observe(access, space, sources);
    await engine.publish(access, {
      operationId: "summary", expectedVersion: 0,
      record: {
        ref: anchor, layer: "episode", title: "Summary", subject: "user", speaker: "user",
        content: "diagnosis", sources: sources.map(({ ref }) => ref),
      },
    });
    const recall = (budget, options = {}) => engine.recall(access, "diagnosis", budget, {
      overhead: (_, index) => index + 1, ...options,
    });
    const result = await recall(24);
    assert.deepEqual(result.map((item) => item.text), ["diagnosis", "beta", "alpha"]);
    assert.deepEqual(result[1].spans, [{ startChar: 5, endChar: 9 }]);
    assert.deepEqual((await recall(16)).map((item) => item.text), ["diagnosis", "beta"]);
    assert.deepEqual((await recall(24, { limit: 1 })).map((item) => item.text), ["diagnosis"]);
    assert.deepEqual((await recall(24, { allowedRefs: [anchor, sources[0].ref] })).map((item) => item.text),
      ["diagnosis", "alpha"]);
    assert.deepEqual(await recall(24, { allowedRefs: [sources[0].ref] }), []);
    await engine.publish(access, {
      operationId: "withdraw-summary", expectedVersion: 1,
      record: {
        ref: new MemoryRef(space, "summary", 2), layer: "episode",
        title: "Summary", subject: "user", speaker: "user", withdrawn: true,
      },
    });
    assert.deepEqual(await recall(24), []);
  } finally {
    await runtime.close();
  }
});

test("delivery expansion skips cropped sources and drops additions when their adjacent anchor is withdrawn", async () => {
  const space = new SpaceRef("tenant", "adjacent-delivery");
  const access = new AccessContext("tenant", "user", [space], [space]);
  const sources = [
    ["before", "session", 1],
    ["anchor", "session", 2],
    ["cropped content", "session", 3],
    ["other session", "separate", 1],
  ].map(([text, session, ordinal], index) => ({
    ref: new SourceRef(space, "inline", String(index), "1"),
    text,
    speaker: "user",
    locator: { session, ordinal },
  }));
  const [before, anchor, cropped] = sources;
  const registry = builtinRegistry();
  let revokeOnRank = false;
  let engine;
  registry.register({ pluginId: "test.adjacent-hits", port: "retriever", validate: (options) => options }, () => ({
    async retrieve() {
      return [
        { ref: anchor.ref, score: 1, channel: "lexical" },
        { ref: cropped.ref, score: 0.5, channel: "lexical", spans: [{ startChar: 0, endChar: 7 }] },
      ];
    },
  }));
  registry.register({ pluginId: "test.anchor-composer", port: "composer", validate: (options) => options }, () => ({
    async compose(_request, items) {
      return items.filter((item) => refKey(item.ref) === refKey(anchor.ref));
    },
  }));
  registry.register({ pluginId: "test.revoke-anchor", port: "ranker", validate: (options) => options }, () => ({
    async rank(_query, items) {
      if (revokeOnRank) {
        await engine.observe(access, space, [{
          ref: new SourceRef(space, "inline", anchor.ref.sourceId, "2"),
          speaker: "user", withdrawn: true,
        }]);
      }
      return items;
    },
  }));
  const runtime = await new PluginRuntime(registry, [
    { name: "store", pluginId: "memory.store" },
    { name: "hits", pluginId: "test.adjacent-hits" },
    { name: "composer", pluginId: "test.anchor-composer" },
    { name: "adjacent", pluginId: "source.adjacent", dependencies: { store: "store" } },
    { name: "rank", pluginId: "test.revoke-anchor" },
    {
      name: "recall", pluginId: "recall.pipeline",
      dependencies: {
        retrievers: ["hits"], composer: "composer", delivery_expander: "adjacent", supplement_ranker: "rank",
      },
    },
  ]).start();
  try {
    await using memory = await new MemoryEngine({
      store: runtime.get("store", "storage"),
      recallPipeline: runtime.get("recall", "recall"),
    }).start();
    engine = memory;
    await memory.observe(access, space, sources);
    assert.deepEqual((await memory.recall(access, "context", 80)).map((item) => item.text), ["anchor", "before"]);
    assert.deepEqual((await memory.recall(access, "context", 80, {
      allowedRefs: [anchor.ref, cropped.ref],
    })).map((item) => item.text), ["anchor"]);
    assert.deepEqual((await memory.readEvidence(access, before.ref)).text, "before");
    revokeOnRank = true;
    assert.deepEqual(await memory.recall(access, "context", 80), []);
    assert.deepEqual((await memory.readEvidence(access, before.ref)).text, "before");
  } finally {
    await runtime.close();
  }
});

test("tool-gated session cohesion is independent of how hosts number messages", async (t) => {
  const space = new SpaceRef("t", "ordinal-encoding");
  const access = new AccessContext("t", "agent", [space], [space]);
  const request = createRecallRequest({ access, query: "archive status", budget: 500, limit: 4 });
  const refs = ["a-start", "b-start", "a-result", "b-result"]
    .map((id) => new SourceRef(space, "inline", id, "1"));
  const sessions = ["a", "b", "a", "b"];
  const roles = ["user", "user", "tool", "tool"];
  const texts = ["Inspect the first archive", "Inspect the second archive",
    "First archive available", "Second archive unavailable"];
  for (const ordinals of [[0, 0, 1, 1], [0, 2, 1, 3], [1, 1, 2, 2]]) {
    await t.test(ordinals.join(","), async () => {
      const store = new SQLiteSemanticStore();
      const app = await new BestMemory({ store }).start();
      try {
        await app.engine.observe(access, space, refs.map((ref, i) => ({
          ref, speaker: roles[i], text: texts[i],
          occurredAt: "2025-01-01T00:00:00Z",
          locator: { session: sessions[i], ordinal: ordinals[i], role: roles[i] },
        })));
        const observed = await app.engine.readEvidenceBatch(access, refs);
        const byId = new Map(observed.map((item) => [item.ref.sourceId, item]));
        const ranked = refs.map((ref) => byId.get(ref.sourceId));
        const composer = new SessionCohesionComposer(store, new BudgetComposer(), { requireToolResult: true });
        const paired = await composer.compose(request, ranked);
        assert.deepEqual(paired.map((item) => item.ref.sourceId), ["a-start", "a-result", "b-start", "b-result"]);
        const narrow = createRecallRequest({ ...request, allowedRefs: refs.slice(0, 2) });
        const unchangedOrder = await composer.compose(narrow, ranked);
        assert.deepEqual(unchangedOrder.map((item) => item.ref.sourceId), refs.map((ref) => ref.sourceId));
        const permitted = await app.engine.recall(access, "archive", 500, { limit: 4, allowedRefs: narrow.allowedRefs });
        assert.deepEqual(new Set(permitted.map((item) => refKey(item.ref))), new Set(narrow.allowedRefs.map(refKey)));
      } finally {
        await app.close();
      }
    });
  }
});

test("unified v2 passage filters and composers (long_source, cross_encoder, linked, source_projection, session_cohesion, retained_neighbor, session)", async (t) => {
  const store = new SQLiteSemanticStore();
  t.after(() => store.close());
  const app = new BestMemory({ store });
  await app.start();
  t.after(() => app.close());

  const space = new SpaceRef("t", "u2");
  const access = new AccessContext("t", "agent", [space], [space]);
  const refs = [];
  for (let s = 0; s < 3; s++) {
    for (let o = 0; o < 2; o++) {
      const ref = new SourceRef(space, "inline", `s${s}_o${o}`, "1");
      refs.push(ref);
      await app.engine.observe(access, space, [
        {
          ref,
          speaker: o === 0 ? "user" : "assistant",
          text: `Session ${s} turn ${o} discussing launch checklist item ${s}-${o}`,
          locator: { session: `sess-${s}`, ordinal: o, role: o === 0 ? "user" : "tool" },
        },
      ]);
    }
  }
  const evs = await app.engine.readEvidenceBatch(access, refs);
  // Interleave session starts before their tool results.
  const flooded = [evs[0], evs[2], evs[4], evs[1], evs[3], evs[5]];
  const req = createRecallRequest({
    access,
    query: "launch checklist",
    budget: 5000,
    limit: 10,
    at: new Date().toISOString(),
    historical: false,
    sourceQueries: [],
  });

  const base = new BudgetComposer();
  const projected = new SourceProjectionComposer(
    new SourceProjectionRanker(60),
    base,
    { retainDerived: true, restoreSourceRank: true },
  );
  const retained = new RetainedNeighborComposer(store, { retainPercent: 85 }, projected);
  const adjacent = new SessionComposer(store, retained, { groupAdjacent: true });
  const orderedExcerpts = new SessionComposer(store, adjacent, {
    projectedSourcesOnly: true,
  });
  const cohesion = new SessionCohesionComposer(
    store,
    base,
    { maxSessions: 8, maxFollowups: 6, maxSessionChars: 4096, requireToolResult: true },
    orderedExcerpts,
  );
  const delivered = await cohesion.compose(req, flooded);
  // Session 0's follow-up (s0_o1) should be pulled immediately after s0_o0
  assert.equal(delivered[0].ref.sourceId, "s0_o0");
  assert.equal(delivered[1].ref.sourceId, "s0_o1");

  // LongSource + CrossEncoder + Linked passage filter with local window expansion
  const NL = String.fromCharCode(10);
  const longText = Array.from(
    { length: 20 },
    (_, i) =>
      `Paragraph ${i}: detailed architectural notes about project module-${i} and budget item alpha-${i} with extended context padding.`,
  ).join(NL);
  const longRef = new SourceRef(space, "inline", "long-doc", "1");
  const longEv = {
    ref: longRef,
    text: longText,
    title: "Source",
    subject: "user",
    speaker: "user",
    score: 1,
    sources: [longRef],
  };
  const linked = new LinkedPassageFilter({
    anchors: 4,
    links: 6,
    hops: 2,
    diversifyAnchors: true,
    diversifyLinkOrigins: true,
  });
  const scorer = {
    async score(_q, texts) {
      return texts.map((txt) => (txt.includes("alpha-12") ? 0.95 : 0.1));
    },
  };
  const ceFilter = new CrossEncoderPassageFilter(
    {
      maxPairs: 16,
      maxPassages: 2,
      minScoreMargin: 0.1,
      expandBeforeChars: 40,
      expandAfterChars: 60,
      expandMinUnitChars: 50,
    },
    scorer,
    linked,
  );
  const longFilter = new LongSourcePassageFilter(
    { minChars: 200, minSources: 1 },
    ceFilter,
  );
  const selectedSpans = await longFilter.select(
    "alpha-12 module-12",
    passagesFromEvidence([longEv]),
  );
  assert.ok(selectedSpans && selectedSpans.size === 1);
  const spans = selectedSpans.get([...selectedSpans.keys()][0]);
  assert.ok(spans && spans.length >= 1);
  const excerpt = spans.map((s) => longText.slice(s.startChar, s.endChar)).join(NL);
  assert.match(excerpt, /alpha-12/);

  // Feature extractors & structured filters
  const bf = new BigramFeatures().extract("hello world");
  assert.ok(bf.has("hello world"));
  assert.ok(new TermFeatures().extract("Hello!").has("hello"));
  const beforeSec = await new BeforeSectionFilter("## Appendix").select(
    "q",
    passagesFromEvidence([
      { ...longEv, text: ["Intro line", "## Appendix", "Hidden details"].join(NL) },
    ]),
  );
  assert.equal(beforeSec.size, 1);
  const jsonF = await new JsonFieldFilter(["name"]).select(
    "q",
    passagesFromEvidence([
      { ...longEv, text: '{"name": "BestMemory", "secret": "x"}' },
    ]),
  );
  assert.equal(jsonF.size, 1);
});

test("OpenAIModel, OpenAIEmbeddingModel, HttpPairScorer and createOpenAIClient work via fetch", async () => {
  let chatCalls = 0;
  const mockFetch = async (url, init) => {
    const u = String(url);
    const body = JSON.parse(String(init.body));
    if (u.endsWith("/chat/completions")) {
      chatCalls++;
      if (chatCalls === 1) {
        return new Response(
          JSON.stringify({
            model: body.model,
            choices: [{ message: { content: '{"partial":' }, finish_reason: "length" }],
          }),
          { status: 200 },
        );
      }
      return new Response(
        JSON.stringify({
          model: body.model,
          choices: [{ message: { content: '{"ok":true}' }, finish_reason: "stop" }],
        }),
        { status: 200 },
      );
    }
    if (u.endsWith("/embeddings")) {
      return new Response(
        JSON.stringify({
          data: [
            { index: 1, embedding: [0, 1] },
            { index: 0, embedding: [1, 0] },
          ],
        }),
        { status: 200 },
      );
    }
    if (u.endsWith("/rerank")) {
      return new Response(
        JSON.stringify({
          results: [
            { index: 1, relevance_score: 0.9 },
            { index: 0, relevance_score: 0.2 },
          ],
        }),
        { status: 200 },
      );
    }
    return new Response("not found", { status: 404 });
  };

  const client = createOpenAIClient({
    baseUrl: "http://127.0.0.1:9999/v1/",
    apiKey: "test-token",
    fetchImpl: mockFetch,
  });
  const model = new OpenAIModel(client, "qwen38_27b_junlian_tp4", {
    maxTokens: 64,
    jsonRetryMaxTokens: 128,
  });
  const parsed = await model.completeJson("sys", "usr", { type: "object" });
  assert.deepEqual(parsed, { ok: true });
  assert.equal(chatCalls, 2);

  const emb = new OpenAIEmbeddingModel(client, "conan-v1", 2);
  const vecs = await emb.embed(["a", "b"]);
  assert.deepEqual(vecs, [
    [1, 0],
    [0, 1],
  ]);

  const reranker = new HttpPairScorer({
    baseUrl: "http://127.0.0.1:9999/v1",
    model: "alime-reranker",
    fetchImpl: mockFetch,
  });
  const scores = await reranker.score("q", ["d0", "d1"]);
  assert.deepEqual(scores, [0.2, 0.9]);
});

test("Facts, Experience, Views, DependencyPolicy, LayerContracts and BestMemory.advanced", async (t) => {
  const dir = mkdtempSync(join(tmpdir(), "best-memory-dir-"));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const guideBody = ["# Guide", "hello"].join(String.fromCharCode(10));
  writeFileSync(join(dir, "guide.md"), guideBody);
  const space = new SpaceRef("t", "docs");
  const access = new AccessContext("t", "u", [space], [space]);
  const localDir = new LocalDirectoryProvider([{ space, path: dir }]);
  const entries = await localDir.list(access, space, "");
  assert.equal(entries[0].name, "guide.md");
  assert.equal(await localDir.read(access, space, "guide.md"), guideBody);

  const preds = new FactPredicates({ preference: ["likes", "fav"] });
  assert.equal(preds.normalize("LIKES"), "preference");

  const policy = new TypePolicy({ skill: ["knowledge"] });
  assert.throws(() =>
    policy.validate(
      {
        ref: new MemoryRef(space, "m2", 1),
        layer: "skill",
        title: "t",
        subject: "s",
        speaker: "u",
        content: "c",
      },
      [
        {
          ref: new MemoryRef(space, "m1", 1),
          layer: "episode",
          title: "t",
          subject: "s",
          speaker: "u",
          content: "c",
        },
      ],
    ),
  );

  const app = BestMemory.advanced(undefined, undefined, {
    scorer: { async score(_q, texts) { return texts.map((_, i) => 1 / (i + 1)); } },
  });
  await app.start();
  t.after(() => app.close());
  assert.ok(app.engine.config.reranker instanceof CrossEncoderRanker);
  const report = app.layerContracts();
  assert.equal(report.ok, true);

  const badReport = validateLayerContracts({
    processors: {
      c: { consumesLayers: ["nonexistent"], producesLayers: ["skill"], process: () => [] },
    },
  });
  assert.equal(badReport.ok, false);

  const store = app.engine.store;
  const exComposer = new ActionExampleComposer(
    new BudgetComposer({ layerLimits: { example: 0 } }),
    {
      replaceSources: true,
      maxExamples: 1,
    },
  );
  const sRef = new SourceRef(space, "inline", "s1", "1");
  const exRef = new MemoryRef(space, "ex1", 1);
  const req = createRecallRequest({
    access,
    query: "do task",
    budget: 1000,
    limit: 5,
    at: new Date().toISOString(),
    historical: false,
    sourceQueries: [],
  });
  const out = await exComposer.compose(req, [
    { ref: exRef, layer: "example", title: "ex", text: "short ex", subject: "u", speaker: "u", score: 1, sources: [sRef] },
    { ref: sRef, title: "Source", text: "raw source longer body", subject: "u", speaker: "u", score: 0.9, sources: [sRef] },
  ]);
  assert.equal(out.length, 1);
  assert.equal(out[0].layer, "example");
  assert.ok(new ActionExampleCurator(store));
  assert.ok(new FactResolutionComposer(store, new LatestEffective(), new BudgetComposer()));
});

test("External vector DB adapters (Qdrant, Milvus, HTTP) honor scope and allowedRefs", async () => {
  const spA = new SpaceRef("t1", "sA");
  const spB = new SpaceRef("t1", "sB");
  const accessA = new AccessContext("t1", "u1", [spA], [spA]);
  const refA = new SourceRef(spA, "inline", "docA", "1");
  const refB = new SourceRef(spB, "inline", "docB", "1");

  // 1. Qdrant
  const qdrantPoints = new Map();
  let qdrantCreated = false;
  const qdrant = new QdrantVectorIndex({
    baseUrl: "http://qdrant.local:6333",
    collection: "mem_col",
    apiKey: "q-key",
    fetchImpl: async (url, init) => {
      const u = String(url);
      const method = init?.method ?? "GET";
      if (u.endsWith("/collections/mem_col") && method === "GET") {
        if (!qdrantCreated) return new Response("not found", { status: 404 });
        return new Response(
          JSON.stringify({ result: { status: "green", points_count: qdrantPoints.size } }),
          { status: 200 },
        );
      }
      if (u.endsWith("/collections") && method === "GET") {
        return new Response(JSON.stringify({ result: { collections: [] } }), { status: 200 });
      }
      if (u.endsWith("/collections/mem_col") && method === "PUT") {
        qdrantCreated = true;
        return new Response(JSON.stringify({ result: true }), { status: 200 });
      }
      if (u.includes("/points/delete")) {
        const body = JSON.parse(String(init?.body ?? "{}"));
        const must = body.filter?.must ?? [];
        const targetRef = must.find((m) => m.key === "ref_key")?.match?.value;
        for (const [id, pt] of qdrantPoints) {
          if (pt.payload.ref_key === targetRef) qdrantPoints.delete(id);
        }
        return new Response(JSON.stringify({ result: { status: "completed" } }), { status: 200 });
      }
      if (u.includes("/points?wait=true") && method === "PUT") {
        const body = JSON.parse(String(init?.body ?? "{}"));
        for (const pt of body.points) qdrantPoints.set(pt.id, pt);
        return new Response(JSON.stringify({ result: { status: "completed" } }), { status: 200 });
      }
      if (u.includes("/points/search")) {
        // Return both A and B to verify client-side scope enforcement as well
        const rows = [...qdrantPoints.values()].map((pt) => ({
          score: 0.91,
          payload: pt.payload,
        }));
        return new Response(JSON.stringify({ result: rows }), { status: 200 });
      }
      return new Response("unexpected", { status: 404 });
    },
  });
  const qh1 = await qdrant.healthCheck();
  assert.equal(qh1.ok, true);
  await qdrant.upsert(refA, [{ ref: refA, startChar: 0, endChar: 10, vector: [1, 0] }]);
  await qdrant.upsert(refB, [{ ref: refB, startChar: 0, endChar: 10, vector: [1, 0] }]);
  const qHits = await qdrant.search(accessA, [1, 0], 5);
  assert.equal(qHits.length, 1);
  assert.equal(qHits[0].ref.sourceId, "docA");
  await qdrant.remove(refA);
  assert.equal((await qdrant.search(accessA, [1, 0], 5)).length, 0);

  // 2. Milvus
  const milvusRows = [];
  let milvusExists = false;
  const milvus = new MilvusVectorIndex({
    baseUrl: "http://milvus.local:19530",
    collection: "mem_milvus",
    token: "root:Milvus",
    fetchImpl: async (url, init) => {
      const u = String(url);
      const body = JSON.parse(String(init?.body ?? "{}"));
      if (u.endsWith("/collections/list")) {
        return new Response(JSON.stringify({ code: 0, data: milvusExists ? ["mem_milvus"] : [] }), { status: 200 });
      }
      if (u.endsWith("/collections/describe")) {
        return new Response(
          JSON.stringify(milvusExists ? { code: 0, data: { collectionName: "mem_milvus" } } : { code: 100, message: "not found" }),
          { status: 200 },
        );
      }
      if (u.endsWith("/collections/create")) {
        milvusExists = true;
        return new Response(JSON.stringify({ code: 0, data: {} }), { status: 200 });
      }
      if (u.endsWith("/entities/upsert")) {
        milvusRows.push(...body.data);
        return new Response(JSON.stringify({ code: 0, data: { upsertCount: body.data.length } }), { status: 200 });
      }
      if (u.endsWith("/entities/delete")) {
        return new Response(JSON.stringify({ code: 0, data: {} }), { status: 200 });
      }
      if (u.endsWith("/entities/search")) {
        return new Response(
          JSON.stringify({
            code: 0,
            data: milvusRows.map((r) => ({ ...r, distance: 0.88 })),
          }),
          { status: 200 },
        );
      }
      return new Response("unexpected", { status: 404 });
    },
  });
  assert.equal((await milvus.healthCheck()).ok, true);
  await milvus.upsert(refA, [{ ref: refA, startChar: 0, endChar: 8, vector: [0, 1] }]);
  await milvus.upsert(refB, [{ ref: refB, startChar: 0, endChar: 8, vector: [0, 1] }]);
  const mHits = await milvus.search(accessA, [0, 1], 5);
  assert.equal(mHits.length, 1);
  assert.equal(mHits[0].ref.sourceId, "docA");

  // 3. HTTP Vector
  const httpStore = new Map();
  const httpIdx = new HttpVectorIndex({
    baseUrl: "http://vec.local:8090",
    collection: "pgvec",
    apiKey: "tok",
    fetchImpl: async (url, init) => {
      const u = String(url);
      if (u.includes("/health")) {
        return new Response(JSON.stringify({ ok: true, count: httpStore.size }), { status: 200 });
      }
      const body = JSON.parse(String(init?.body ?? "{}"));
      if (u.endsWith("/upsert")) {
        httpStore.set(body.refKey, body);
        return new Response(JSON.stringify({ ok: true }), { status: 200 });
      }
      if (u.endsWith("/remove")) {
        httpStore.delete(body.refKey);
        return new Response(JSON.stringify({ ok: true }), { status: 200 });
      }
      if (u.endsWith("/search")) {
        const results = [...httpStore.values()].map((entry) => ({
          ref: entry.ref,
          score: 0.77,
          spans: [{ startChar: 0, endChar: 5 }],
        }));
        return new Response(JSON.stringify({ results }), { status: 200 });
      }
      return new Response("unexpected", { status: 404 });
    },
  });
  assert.equal((await httpIdx.healthCheck()).ok, true);
  await httpIdx.upsert(refA, [{ ref: refA, startChar: 0, endChar: 5, vector: [1, 1] }]);
  await httpIdx.upsert(refB, [{ ref: refB, startChar: 0, endChar: 5, vector: [1, 1] }]);
  const hHits = await httpIdx.search(accessA, [1, 1], 5);
  assert.equal(hHits.length, 1);
  assert.equal(hHits[0].ref.sourceId, "docA");
  await httpIdx.remove(refA);
  assert.equal((await httpIdx.search(accessA, [1, 1], 5)).length, 0);
});

test("the reference preset resolves the same bindings in SDK and assessment bridge", async () => {
  const { execFileSync } = await import("node:child_process");
  const { fileURLToPath } = await import("node:url");
  const bridge = fileURLToPath(new URL("../dist/eval-bridge.mjs", import.meta.url));
  const init = (preset) => {
    const json = { id: 1, method: "init", params: { preset, has_model: true, has_embedding: true } };
    const result = execFileSync(process.execPath, [bridge], {
      input: JSON.stringify(json) + "\n", encoding: "utf8", timeout: 10000,
    });
    return JSON.parse(result.trim());
  };
  assert.match(init("qwen38-27b@0.0.0").error.message, /Unknown preset/);
  const preset = "qwen38-27b@2.0.2";
  const model = { async complete() { return {}; } };
  const embedding = { async embed(values) { return values.map(() => [1]); } };
  await using sdk = await new BestMemory({ preset, model, embedding }).start();
  const { result } = init(preset);
  assert.equal(result.preset_version, sdk.describe().version);
  assert.deepEqual(result.bindings.map(({ name, plugin_id }) => [name, plugin_id]),
    sdk.describe().bindings.map(({ name, pluginId }) => [name, pluginId]));
  assert.deepEqual(result.eager_processors, sdk.engine.config.eagerProcessors);
});
