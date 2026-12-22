import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";
import { Command, Sandbox } from "best-sandbox";
import { z } from "zod";

const cases = JSON.parse(
  await readFile(
    new URL("../../contracts/command.json", import.meta.url),
    "utf8",
  ),
);
const order = z.strictObject({
  quantity: z.int().positive(),
  offset: z.int().default(0),
  sku: z.string().default("NA"),
  tags: z.array(z.string()).default([]),
  gift: z.boolean().default(true),
  meta: z.object({ rate: z.int() }).default({ rate: 1 }),
});
const quote = z.strictObject({
  sku: z.string(),
  total: z.int().positive(),
  tags: z.array(z.string()),
  gift: z.boolean(),
});

test("command line contract", async (t) => {
  const calls = [];
  const box = Sandbox.create({
    commands: [
      new Command("quote", {
        input: order,
        output: quote,
        async handler(scope, request) {
          calls.push(scope.env.LABEL);
          const { sku, quantity, tags, gift, meta } = request;
          return {
            sku,
            total: quantity * meta.rate + request.offset,
            tags,
            gift,
          };
        },
      }),
      new Command("broken", {
        input: z.strictObject({}),
        output: quote,
        handler() {
          return { sku: "private", total: 0, tags: [], gift: true };
        },
      }),
      new Command("crash", {
        input: z.strictObject({}),
        output: quote,
        handler() {
          throw Error("private");
        },
      }),
    ],
  });
  t.after(() => box.close());
  const session = await box.spawn();
  try {
    for (const [line, status, stdout, stderr] of cases) {
      const result = await session.bash(line, { env: { LABEL: "local" } });
      assert.deepEqual(
        [result.exitCode, result.stdout, result.stderr],
        [status, stdout, stderr],
        line,
      );
    }
    assert.deepEqual(calls, ["local", "local", "local", "local"]);
  } finally {
    await session.close();
  }
});

test("structured invocation, async transforms and text", async (t) => {
  const command = new Command("show", {
    input: order.transform(async (o) => o.sku),
    output: z.string().transform(async (sku) => "#" + sku),
    handler(_, sku) {
      return sku;
    },
  });
  const box = Sandbox.create({ commands: [command] });
  t.after(() => box.close());
  const session = await box.spawn();
  try {
    assert.equal(
      (await session.bash("show --quantity 1 --sku 001")).stdout,
      "#001",
    );
    assert.equal(
      (await command.invoke(session.scope, { quantity: 1, sku: "001" })).stdout,
      "#001",
    );
    for (const invalid of [{ quantity: "1" }, ["--quantity", "1"], {}])
      assert.equal((await command.invoke(session.scope, invalid)).exitCode, 2);
  } finally {
    await session.close();
  }
});

test("untyped commands are rejected before a session is opened", async (t) => {
  const commands = [{ name: "show", handler() {} }];
  assert.throws(() => Sandbox.create({ commands }), /Command instance/);
  const box = Sandbox.create();
  t.after(() => box.close());
  await assert.rejects(box.spawn({ commands }), /Command instance/);
  assert.deepEqual(box.list(), []);
});

test("registration requires object input and schema output", () => {
  assert.throws(
    () =>
      new Command("show", { input: z.string(), output: quote, handler() {} }),
    TypeError,
  );
  assert.throws(
    () =>
      new Command("show", {
        input: order,
        output: { parseAsync: async (v) => v },
        handler() {},
      }),
    TypeError,
  );
});
