import test from "node:test";
import assert from "node:assert/strict";
import { once } from "node:events";
import { BestMemory, SpaceRef, AccessContext, ReadScope } from "best-memory";
import { createMemoryServer } from "best-memory/server";
const space = new SpaceRef("t", "notes");
const grant = new AccessContext("t", "editor", [space], [space]);
const reader = new ReadScope("t", "reader", [space]);
const other = new ReadScope("other", "other", [new SpaceRef("other", "notes")]);
const views = {
  notes: {
    mounts: [
      {
        path: "/notes",
        sources: [{ space, locator: "episode" }],
        writeSpace: space,
      },
    ],
  },
};
const injections = {
  notes: [{ key: "project", target: "aurora" }],
};
const item = {
  source_id: "x",
  source_version: "1",
  text: "project aurora",
  speaker: "user",
};
async function setup(t) {
  const app = await new BestMemory({ formation: true, views, injections }).start();
  const server = createMemoryServer(app, {
    maxBodyBytes: 2048,
    resolveAccess: async (token) => ({ editor: grant, reader, other })[token],
    summary: {
      model: {
        async generate() {
          return "cached";
        },
      },
      config: { generation: "test" },
    },
  });
  server.listen(0, "127.0.0.1");
  await once(server, "listening");
  t.after(async () => {
    await new Promise((resolve) => server.close(resolve));
    await app.close();
  });
  return async function call(path, body, expected = 200, token = "editor") {
    const r = await fetch("http://127.0.0.1:" + server.address().port + path, {
      method: body ? "POST" : "GET",
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: "Bearer " + token } : {}),
      },
      body: body ? JSON.stringify(body) : undefined,
    });
    const text = await r.text();
    assert.equal(r.status, expected, path + " " + text);
    assert.equal(r.headers.get("cache-control"), "no-store");
    return r.headers.get("content-type").includes("json")
      ? JSON.parse(text)
      : text;
  };
}
test("HTTP authenticates each operation, rejects malformed/oversize bodies and isolates matching space names", async (t) => {
  const call = await setup(t);
  assert.equal((await call("/healthz", null, 200, null)).status, "ready");
  await call("/v1/status", null, 401, null);
  await call("/v1/status", null, 401, "unknown");
  assert.deepEqual(
    (await call("/v1/status", null, 200, "reader")).write_spaces,
    [],
  );
  const batch = { sources: [item], space_id: "notes" };
  await call("/v1/observations", batch, 403, "reader");
  const bad = await call(
    "/v1/observations",
    { ...batch, tenant_id: "sensitive" },
    422,
  );
  assert.ok(!JSON.stringify(bad).includes("sensitive"));
  await call(
    "/v1/observations",
    { ...batch, sources: [{ ...item, text: "a".repeat(2500) }] },
    413,
  );
  const {
    receipts: [source, episode],
  } = await call("/v1/observations", batch);
  await call(
    "/v1/observations",
    { ...batch, sources: [{ ...item, text: "mismatch" }] },
    409,
  );
  const query = { query: "aurora", budget: 80 };
  await call("/v1/recall", { ...query, spaces: ["outside"] }, 403);
  assert.deepEqual(
    (await call("/v1/recall", query, 200, "other")).evidence,
    [],
  );
  assert.deepEqual(
    (await call("/v1/recall", { ...query, allowed_refs: [] })).evidence,
    [],
  );
  assert.equal(
    (await call("/v1/recall", { ...query, allowed_refs: [episode.ref] }))
      .evidence.length,
    1,
  );
  assert.equal(
    (await call("/v1/evidence", { ref: source.ref }, 200, "reader")).text,
    item.text,
  );
  await call("/v1/evidence", { ref: episode.ref }, 404, "other");
  assert.deepEqual(
    (
      await call("/v1/evidence/batch", {
        ordered_refs: [episode.ref, source.ref],
      })
    ).evidence.map((e) => e.ref),
    [episode.ref, source.ref],
  );
  const status = { space_id: "notes", operation_id: source.operation_id };
  assert.deepEqual(
    (await call("/v1/operations/status", status)).receipt,
    source,
  );
  await call("/v1/operations/status", { ...status, allowed_refs: [] }, 404);
  await call("/v1/processors/run", {
    space_id: "notes",
    processor: "episodes",
  });
});
test("HTTP views retain authorization when combined with context, summaries and withdrawals", async (t) => {
  const call = await setup(t);
  const path = "/v1/views/notes/";
  const batch = { path: "/notes", sources: [item] };
  await call(path + "observations", batch, 403, "reader");
  await call(path + "observations", { ...batch, allowed_refs: [] }, 403);
  const {
    receipts: [source, episode],
  } = await call(path + "observations", batch);
  const { entries } = await call(path + "list", { path: "/notes" });
  const file = entries.find((e) => e.kind === "file");
  assert.deepEqual(file.ref, episode.ref);
  assert.match(
    await call(path + "file", { path: "/notes/" + file.name }),
    /aurora/,
  );
  assert.deepEqual(
    (
      await call(path + "search", { query: "aurora", budget: 300 })
    ).evidence.map((e) => e.ref),
    [episode.ref],
  );
  const context = await call("/v1/context", { profile: "notes", budget: 10 });
  assert.equal(context.items[0].text, "aurora");
  const summary = await call("/v1/summaries/compact", {
    ordered_refs: [source.ref],
    limit: 1,
    budget: 20,
  });
  assert.equal(
    (await call("/v1/evidence", { ref: summary.refs[0] })).text,
    "cached",
  );
  await call(path + "observations", {
    ...batch,
    sources: [{ ...item, source_version: "2", withdrawn: true }],
  });
  await call(path + "file", { path: "/notes/" + file.name }, 404);
  await call("/v1/evidence", { ref: summary.refs[0] }, 404);
});
test("HTTP feedback and executions preserve explicit outcomes", async (t) => {
  const call = await setup(t);
  const input = [
    { role: "user", content: "read" },
    {
      role: "assistant",
      tool_calls: [{ id: "call", function: { name: "read", arguments: "{}" } }],
    },
    { role: "tool", tool_call_id: "call", content: "ok" },
    { status: "done" },
  ];
  const result = await call("/v1/observations", {
    space_id: "notes",
    wait_for: "accepted",
    sources: input.map((m, i) => ({
      ...item,
      source_id: "m" + i,
      text: JSON.stringify(m),
    })),
  });
  const refs = result.receipts.map((x) => x.ref);
  const outcome = {
    execution_id: "job",
    succeeded: true,
    observations: refs.slice(-1),
  };
  const trace = await call("/v1/executions", {
    ...outcome,
    messages: refs.slice(0, 3),
  });
  const feedback = await call("/v1/feedback", {
    ...outcome,
    target: trace.receipt.ref,
    stage: "applied",
  });
  assert.equal(
    (await call("/v1/evidence", { ref: feedback.receipt.ref })).layer,
    "feedback",
  );
});
