import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import assert from "node:assert/strict";
import Ajv2020 from "ajv/dist/2020.js";
import { VirtualFileSystem } from "best-sandbox";
import { MemoryVolume, VolumeCapabilities, VolumeFileNotFoundError } from "best-vfs";

const input = JSON.parse(readFileSync(0, "utf8"));
if (input.schemas) {
  const ajv = new Ajv2020({ strict: false });
  for (const [name, cases] of Object.entries(input.schemas)) {
    const schema = JSON.parse(
      readFileSync("../../docs/public/" + name + ".schema.json", "utf8"),
    );
    const validate = ajv.compile(schema);
    for (const [value, expected] of cases)
      assert.equal(validate(value), expected, JSON.stringify(validate.errors));
  }
} else {
  const fc = createRequire(
    new URL("../typescript/package.json", import.meta.url),
  )("fast-check");
  const operation = fc.tuple(
    fc.constantFrom("put", "get", "remove"),
    fc.constantFrom(...input.names),
    fc.string({ maxLength: 30 }),
  );
  const cases = fc.sample(
    fc.array(operation, { minLength: 1, maxLength: 40 }),
    { seed: input.seed, numRuns: 4 },
  );
  const results = [];
  for (const ops of [input.ops, ...cases]) {
    const fs = new VirtualFileSystem({
      "/data": new MemoryVolume(
        {},
        { capabilities: VolumeCapabilities.readWrite() },
      ),
      "/locked": new MemoryVolume({ file: "safe" }),
    });
    const log = [];
    for (const [op, name, value] of ops) {
      const path = "/data/" + name;
      if (op === "put") await fs.writeFile(path, value);
      else if (op === "get") {
        try {
          log.push(await fs.readFile(path));
        } catch (e) {
          if (!(e instanceof VolumeFileNotFoundError)) throw e;
          log.push(null);
        }
      } else if ((await fs.listDir("/data")).some((e) => e.name === name))
        await fs.remove(path);
    }
    await assert.rejects(fs.writeFile("/locked/file", "bad"));
    await assert.rejects(fs.writeFile("/data/../locked/file", "bad"));
    assert.equal(await fs.readFile("/locked/file"), "safe");
    const files = {};
    for (const e of await fs.listDir("/data"))
      files[e.name] = await fs.readFile("/data/" + e.name);
    results.push({ log, files });
  }
  console.log(JSON.stringify({ cases, results }));
}

if (input.schemas) {
  const ajv = new Ajv2020({ strict: false });
  const read = (name) =>
    JSON.parse(readFileSync("../../docs/public/" + name + ".schema.json", "utf8"));
  ajv.addSchema(read("sandbox"), "sandbox.schema.json");
  const valid = ajv.compile(read("dsh-settings"));
  const sandbox = {
    backend: { type: "local" },
    mounts: { data: { type: "http" } },
  };
  assert.ok(
    valid({
      host: {
        manager: { max_instances: 2 },
        routing: { default_host: "local" },
      },
      sandbox,
    }),
    JSON.stringify(valid.errors),
  );
  for (const bad of [
    { manager: {}, sandbox },
    { sandbox, scope: "global" },
    { host: { routing: { show_switcher: 1 } }, sandbox },
    { sandbox: { env: { A: "test" } } },
    { sandbox: { mounts: { repo: { type: "directory" } } } },
    { sandbox: { runtimes: ["ts"] } },
  ])
    assert.equal(valid(bad), false);
}
