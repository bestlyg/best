import { test } from "node:test";
import assert from "node:assert/strict";
import { z } from "zod";
import { Sandbox, Command } from "../dist/index.mjs";
test("file arguments, stdin and logical working directory", async (t) => {
  const box = Sandbox.create(),
    s = await box.spawn();
  t.after(async () => {
    await s.close();
    await box.close();
  });
  await s.mkdir("/workspace/out");
  await s.writeFile("/workspace/mod.mts", "export const value:number=17");
  await s.writeFile(
    "/workspace/test.mts",
    'import {value} from "./mod.mts";import {readFileSync} from "node:fs";import {basename} from "node:path";console.log(JSON.stringify([value,process.argv.slice(2),JSON.parse(readFileSync(0,"utf8")),basename(process.cwd())]))',
  );
  const argv = [" --a", "$(echo no)", "-e", 'a"b\\', "中文", ""];
  const r = await s.runFile("/workspace/test.mts", {
    argv,
    cwd: "/workspace/out",
    stdin: '{"k":3}',
  });
  assert.equal(r.exitCode, 0, r.stderr);
  assert.deepEqual(JSON.parse(r.stdout), [17, argv, { k: 3 }, "out"]);
  const inline = await s.ts(
    'import{readFileSync}from "node:fs"; console.log(JSON.stringify([process.argv.slice(1),readFileSync(0,"utf8")]))',
    { argv, stdin: "data" },
  );
  assert.equal(inline.exitCode, 0, inline.stderr);
  assert.deepEqual(JSON.parse(inline.stdout), [argv, "data"]);
  assert.equal((await s.bash('echo "$1"', { argv: ["-n0"] })).stdout, "-n0\n");
  for (const opts of [
    { cwd: "/tmp" },
    { cwd: "/workspace/../x" },
    { argv: "x" },
    { argv: ["x\0"] },
  ])
    await assert.rejects(s.bash("true", opts));
});
test("typed positionals and command file bridge", async (t) => {
  const cmd = new Command("scout", {
    input: z.object({
      query: z.string(),
      list: z.boolean().default(false),
      within: z.string().optional(),
      output: z.string().optional(),
    }),
    output: z.string(),
    positionals: ["query"],
    fileInput: "within",
    fileOutput: "output",
    handler: (_, req) => {
      if (req.list) return req.query;
      assert.equal(req.within, "seed\n");
      assert.equal(req.output, "list.tsv");
      return "x".repeat(8 << 20);
    },
  });
  const box = Sandbox.create({ commands: [cmd], workspaceMode: "incremental" }),
    s = await box.spawn();
  t.after(async () => {
    await s.close();
    await box.close();
  });
  for (const args of [
    "report --list",
    "--query report --list",
    "--list report",
  ])
    assert.equal((await s.bash("scout " + args)).stdout, "report");
  assert.equal((await s.bash("scout a --query b --list")).exitCode, 2);
  const r = await s.bash(
    "mkdir tmp; cd tmp && echo seed > prior.tsv && scout query --within prior.tsv --output list.tsv && wc -c < list.tsv",
    { cwd: "/workspace" },
  );
  assert.equal(r.exitCode, 0, r.stderr);
  assert.equal(Number(r.stdout), 8 << 20);
  assert.equal((await s.download("/workspace/tmp/list.tsv")).length, 8 << 20);
});
