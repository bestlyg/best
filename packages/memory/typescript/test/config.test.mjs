import test from "node:test";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import {
  AccessContext,
  SpaceRef,
  SourceRef,
  PluginRuntime,
  PluginRegistry,
  VolumeMemoryFileStore,
} from "best-memory";
import { openMemory, resolveConfig } from "best-memory/config";
const configFile = fileURLToPath(
  new URL("../../contracts/offline.toml", import.meta.url),
);
test("shared TOML, named overrides and environment precedence", async (t) => {
  const environ = {
    BEST_MEMORY_CONFIG:
      '{"connections":{"inline":{"policy":{"index_content":false}}}}',
  };
  assert.equal(
    resolveConfig({ configFile, environ }).options.connections[0].policy
      .indexContent,
    false,
  );
  const config = {
    connections: { inline: { policy: { index_content: true } } },
  };
  const app = await openMemory({ configFile, environ, config });
  t.after(() => app.close());
  assert.ok(app.engine.reader.files instanceof VolumeMemoryFileStore);
  assert.equal(app.engine.sources.get("inline").policy.indexContent, true);
  const space = new SpaceRef("t", "demo"),
    access = new AccessContext("t", "reader", [space], [space]);
  const receipts = await app.engine.observe(access, space, [
    {
      ref: new SourceRef(space, "inline", "x", "1"),
      text: "body",
      speaker: "me",
    },
  ]);
  assert.equal(receipts.length, 2);
  assert.equal(
    (await app.engine.readEvidence(access, receipts[1].ref)).text,
    "body",
  );
});
test("unknown options, prototype keys and malformed environment are rejected without exposing secrets", () => {
  assert.throws(
    () => resolveConfig({ environ: { BEST_MEMORY_CONFIG: "hidden key" } }),
    (e) => !e.message.includes("hidden key"),
  );
  assert.throws(() => resolveConfig({ config: { unknown: 1 } }));
  assert.throws(() =>
    resolveConfig({ environ: { BEST_MEMORY_CONFIG: '{"__proto__":{"x":1}}' } }),
  );
  assert.throws(() =>
    resolveConfig({
      config: { connections: { inline: { policy: { index_content: "yes" } } } },
    }),
  );
});
test("dependency cycle and cardinality validation precede construction, lifecycle unwinds on startup failure", async () => {
  const events = [],
    registry = new PluginRegistry();
  const validate = (o) => o;
  registry.register({ pluginId: "leaf", port: "test", validate }, () => ({
    close() {
      events.push("leaf");
    },
  }));
  registry.register(
    { pluginId: "chain", port: "test", requires: ["input"], validate },
    (_, deps) => ({
      input: deps.input,
      close() {
        events.push("chain");
      },
    }),
  );
  registry.register(
    {
      pluginId: "fail",
      port: "test",
      requires: ["list"],
      many: ["list"],
      validate,
    },
    () => {
      throw Error("startup");
    },
  );
  assert.throws(
    () =>
      new PluginRuntime(registry, [
        { name: "a", pluginId: "chain", dependencies: { input: "a" } },
      ]),
    /Cyclic/,
  );
  const base = { name: "a", pluginId: "leaf" };
  assert.throws(
    () =>
      new PluginRuntime(registry, [
        base,
        { name: "b", pluginId: "chain", dependencies: { input: ["a"] } },
      ]),
    /cardinality/,
  );
  const runtime = new PluginRuntime(registry, [
    { name: "c", pluginId: "fail", dependencies: { list: ["a", "b"] } },
    { name: "b", pluginId: "chain", dependencies: { input: "a" } },
    base,
  ]);
  await assert.rejects(runtime.start(), /startup/);
  assert.deepEqual(events, ["chain", "leaf"]);
});
