import { readFileSync } from "node:fs";
import {
  AccessContext,
  ActionExampleComposer,
  BeforeSectionFilter,
  BestMemory,
  BigramFeatures,
  BudgetComposer,
  CrossEncoderPassageFilter,
  ExplicitCorrections,
  JsonFieldFilter,
  LatestEffective,
  LexicalRetriever,
  LinkedPassageFilter,
  LongSourcePassageFilter,
  RelevantSectionFilter,
  SourceFallbackPassageFilter,
  MemoryRef,
  PluginRuntime,
  RetainedNeighborComposer,
  SQLiteSemanticStore,
  SessionCohesionComposer,
  SessionComposer,
  SourceProjectionComposer,
  SourceProjectionRanker,
  SourceRef,
  SpaceRef,
  TermFeatures,
  builtinRegistry,
  createRecallRequest,
  passagesFromEvidence,
  refKey,
} from "best-memory";

const input = JSON.parse(readFileSync(0, "utf8"));
const reg = builtinRegistry();
const registryMap = Object.fromEntries(
  [...reg.plugins.entries()].map(([id, spec]) => [id, spec.port]),
);

const space = new SpaceRef("t", "s");
const access = new AccessContext("t", "u", [space], [space]);
const store = new SQLiteSemanticStore();
const app = new BestMemory({ store });
await app.start();

const refs = [];
for (const doc of input.docs) {
  const ref = new SourceRef(space, "inline", doc.id, "1");
  refs.push(ref);
  await app.engine.observe(access, space, [
    {
      ref,
      speaker: doc.speaker,
      text: doc.text,
      locator: doc.locator ?? {},
    },
  ]);
}

const bm25 = new LexicalRetriever(store);
const bm25Hits = (await bm25.retrieve(input.query, access, 10)).map((h) => [
  h.ref.sourceId,
  Math.round(h.score * 1e6) / 1e6,
]);

const evs = await app.engine.readEvidenceBatch(access, refs);
const req = createRecallRequest({
  access,
  query: input.query,
  budget: 4000,
  limit: 10,
  at: "2026-12-26T00:00:00Z",
  historical: false,
  sourceQueries: [],
});

const cohesion = new SessionCohesionComposer(
  store,
  new BudgetComposer(),
  { maxSessions: 8, maxFollowups: 6, maxSessionChars: 4096, requireToolResult: true },
  new SessionComposer(
    store,
    new SessionComposer(
      store,
      new RetainedNeighborComposer(
        store,
        { retainPercent: 85 },
        new SourceProjectionComposer(new SourceProjectionRanker(60), new BudgetComposer(), {
          retainDerived: true,
          restoreSourceRank: true,
        }),
      ),
      { groupAdjacent: true },
    ),
    { projectedSourcesOnly: true },
  ),
);
const flooded = input.floodOrder.map((id) => evs.find((e) => e.ref.sourceId === id));
const cohesionIds = (await cohesion.compose(req, flooded)).map((e) => e.ref.sourceId);

const densityRuntime = await new PluginRuntime(reg, [
  { name: "density", pluginId: "density.compose", options: { rank_k: input.densityRankK } },
]).start();
const density = densityRuntime.get("density", "composer");
const densityEvidence = input.densityRows.map(([text, score], index) => ({
  ref: new SourceRef(space, "inline", `density-${index}`, "1"),
  text, score, title: "", subject: "user", speaker: "user", sources: [],
}));
const densityCases = [
  { rows: densityEvidence },
  { rows: densityEvidence, overhead: (item, i) => Number(i === 1 && item === densityEvidence[3]) },
  { rows: densityEvidence.map((item, i) => i === 3
    ? { ...item, deliveryGroup: [item.ref, densityEvidence[4].ref] }
    : item) },
];
const densityOutputs = [];
for (const { rows, overhead } of densityCases) {
  const densityRequest = createRecallRequest({ ...req, budget: 20, limit: 5, overhead });
  const picks = await density.compose(densityRequest, rows);
  densityOutputs.push(picks.map((item) => [item.ref.sourceId, item.score]));
}
await densityRuntime.close();

const longEv = {
  ref: new SourceRef(space, "inline", "long", "1"),
  text: input.longText,
  title: "Source",
  subject: "user",
  speaker: "user",
  score: 1,
  sources: [new SourceRef(space, "inline", "long", "1")],
};
const scorer = {
  async score(_q, texts) {
    return texts.map((t) => (t.includes(input.needle) ? 0.95 : 0.1));
  },
};
const longFilter = new LongSourcePassageFilter(
  { minChars: 200, minSources: 1 },
  new CrossEncoderPassageFilter(
    {
      maxPairs: 32,
      maxPassages: 2,
      minScoreMargin: 0.12,
      expandBeforeChars: 20,
      expandAfterChars: 30,
      expandMinUnitChars: 20,
    },
    scorer,
    new LinkedPassageFilter({
      anchors: 4,
      links: 6,
      hops: 2,
      diversifyAnchors: true,
      diversifyLinkOrigins: true,
    }),
  ),
);
const spansMap = await longFilter.select(input.needle, passagesFromEvidence([longEv]));
const longHasNeedle =
  spansMap !== null &&
  [...spansMap.values()].some((spans) =>
    spans.some((s) => input.longText.slice(s.startChar, s.endChar).includes(input.needle)),
  );

const expansionGate = new CrossEncoderPassageFilter(
  { maxPairs: 2, maxPassages: 1, expandAfterChars: 6, expandMinUnitChars: 140 },
  {
    async score(_query, texts) {
      return texts.map((text) => text.includes("needle") ? 0.95 : 0.1);
    },
  },
  new BeforeSectionFilter("Notes"),
);
const expansionOther = {
  ...longEv,
  ref: new SourceRef(space, "inline", "other", "1"),
  text: "x".repeat(200),
};
const expansionGateTexts = [];
for (const prefix of input.expansionGatePrefixes) {
  const text = prefix + "Notes🌱 tail";
  const selected = await expansionGate.select(
    "needle", passagesFromEvidence([{ ...longEv, text }, expansionOther]),
  );
  const spans = selected.get(refKey(longEv.ref));
  expansionGateTexts.push(spans.map((span) => text.slice(span.startChar, span.endChar)).join(""));
}

const features = {
  terms: [...new TermFeatures().extract(input.featureText)].sort(),
  bigrams: [...new BigramFeatures().extract(input.featureText)].sort(),
};

const NL = String.fromCharCode(10);
const beforeDoc = ["keep", "## End", "drop"].join(NL);
const beforeSpans = await new BeforeSectionFilter("## End").select(
  "q",
  passagesFromEvidence([{ ...longEv, text: beforeDoc }]),
);
const beforeText = beforeSpans
  ? [...beforeSpans.values()][0]
      .map((s) => beforeDoc.slice(s.startChar, s.endChar))
      .join("")
  : "";

const sectionEntries = new Map(input.sectionDocs.map(({ id, connection, text, complete }) => {
  const ref = new SourceRef(space, connection, id, "1");
  return [refKey(ref), {
    ref,
    chunks: [{ text, startChar: 0, endChar: text.length, coversSource: complete }],
  }];
}));
const chosenSections = await new RelevantSectionFilter("Entry [", {
  connectionIds: ["inline"],
}).select(input.sectionQuery, sectionEntries);
function sectionText(spansByRef) {
  return Object.fromEntries([...spansByRef].map(([key, spans]) => {
    const { ref, chunks: [{ text }] } = sectionEntries.get(key);
    return [ref.sourceId, spans.map(({ startChar, endChar }) => text.slice(startChar, endChar))];
  }));
}
const sectionTexts = sectionText(chosenSections);
const fallbackSections = new SourceFallbackPassageFilter(
  new RelevantSectionFilter("Entry [", { connectionIds: ["inline"] }),
  new BeforeSectionFilter("## Appendix"),
);
const fallbackSectionTexts = sectionText(await fallbackSections.select(input.sectionQuery, sectionEntries));
const paragraphs = await new RelevantSectionFilter(undefined, {
  boundary: "paragraph", scoring: "bm25",
}).select("Beacon", sectionEntries);
const paragraphTexts = sectionText(paragraphs);

const jsonSpans = await new JsonFieldFilter(["a"]).select(
  "q",
  passagesFromEvidence([{ ...longEv, text: '{"a": 1, "b": 2}' }]),
);
const jsonText = jsonSpans
  ? [...jsonSpans.values()][0]
      .map((s) => '{"a": 1, "b": 2}'.slice(s.startChar, s.endChar))
      .join("")
  : "";

const r1 = {
  ref: new MemoryRef(space, "f1", 1),
  layer: "fact",
  title: "color",
  subject: "alice",
  speaker: "alice",
  content: "blue",
  claims: [{ predicate: "color", value: "blue" }],
  effectiveFrom: "2026-01-01T00:00:00Z",
};
const r2 = {
  ref: new MemoryRef(space, "f2", 1),
  layer: "fact",
  title: "color",
  subject: "alice",
  speaker: "alice",
  content: "green",
  claims: [
    {
      predicate: "color",
      value: "green",
      qualifiers: { links: [["corrects", "f1", 1]] },
    },
  ],
  effectiveFrom: "2026-02-01T00:00:00Z",
};
const resolvedExplicit = new ExplicitCorrections()
  .select([r1, r2])
  .map((r) => r.ref.memoryId);
const resolvedLatest = new LatestEffective()
  .select([r1, { ...r2, claims: [{ predicate: "color", value: "green" }] }])
  .map((r) => r.ref.memoryId);

const exOut = await new ActionExampleComposer(
  new BudgetComposer({ layerLimits: { example: 0 } }),
  {
    replaceSources: true,
    maxExamples: 1,
  },
).compose(req, [
  {
    ref: new MemoryRef(space, "ex", 1),
    layer: "example",
    title: "ex",
    text: "example",
    subject: "u",
    speaker: "u",
    score: 1,
    sources: [refs[0]],
  },
  evs[0],
]);

await app.close();
console.log(
  JSON.stringify({
    registryMap,
    bm25Hits,
    cohesionIds,
    densityOutputs,
    longHasNeedle,
    expansionGateTexts,
    features,
    beforeText,
    sectionTexts,
    fallbackSectionTexts,
    paragraphTexts,
    jsonText,
    resolvedExplicit,
    resolvedLatest,
    exLayers: exOut.map((e) => e.layer ?? "source"),
  }),
);
