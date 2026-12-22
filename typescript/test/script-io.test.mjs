import { workMounts } from "./mounts.mjs";
import { test } from "node:test";
import assert from "node:assert/strict";
import { z } from "zod";
import { Sandbox, Command } from "../dist/index.mjs";
test("file arguments, stdin and logical working directory", async (t) => {
  const box = Sandbox.create(),
    s = await box.spawn({ mounts: workMounts() });
  t.after(async () => {
    await s.close();
    await box.close();
  });
  await s.vfs.mkdir("/workspace/out");
  await s.vfs.writeFile("/workspace/mod.mts", "export const value:number=17");
  await s.vfs.writeFile(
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
      query: z.array(z.string()),
      list: z.boolean().default(false),
      within: z.string().optional(),
      output: z.string().optional(),
    }),
    output: z.object({
      stdout: z.string(),
      stderr: z.string().optional(),
      exitCode: z.number().optional(),
      file: z.string().optional(),
    }),
    positionals: ["query"],
    fileInput: "within",
    fileOutput: "output",
    resultMode: "streams",
    handler: (_, req) => {
      if (req.list) return { stdout: req.query.join(" ") };
      if (req.query[0] === "fail")
        return {
          stdout: "partial",
          stderr: "no data",
          exitCode: 7,
          file: "wrong",
        };
      assert.equal(req.within, "seed\n");
      return {
        stdout: "matched 1\n",
        file: req.output === "list.tsv" ? "x".repeat(8 << 20) : "small",
      };
    },
  });
  const box = Sandbox.create({ commands: [cmd], workspaceMode: "incremental" }),
    s = await box.spawn({ mounts: workMounts() });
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
  assert.equal((await s.bash("scout north east --list")).stdout, "north east");
  const r = await s.bash(
    "mkdir tmp; cd tmp && echo seed > prior.tsv && scout query --within prior.tsv --output list.tsv && wc -c < list.tsv",
    { cwd: "/workspace" },
  );
  assert.equal(r.exitCode, 0, r.stderr);
  const [summary, count] = r.stdout.split("\n");
  assert.equal(summary, "matched 1");
  assert.equal(Number(count), 8 << 20);
  const opts = { cwd: "/workspace/tmp" };
  assert.equal(
    (
      await s.bash(
        "scout query --within prior.tsv --output=small && cat small",
        opts,
      )
    ).stdout,
    "matched 1\nsmall",
  );
  for (const command of [
    "scout query --within prior.tsv --output missing/file",
    "scout report --list --output list.tsv",
  ]) {
    const result = await s.bash(command, opts);
    assert.notEqual(result.exitCode, 0);
    assert.equal(result.stdout, "");
  }
  const fail = await s.bash("scout fail --output list.tsv", opts);
  assert.deepEqual(
    [fail.exitCode, fail.stdout, fail.stderr],
    [7, "partial", "no data"],
  );
  assert.equal(
    (await s.vfs.download("/workspace/tmp/list.tsv")).length,
    8 << 20,
  );
});

test("stream budgets and chunked file", async (t) => {
  const limit = 1_000_000,
    summary = "数".repeat(333_333) + "\n",
    error = "检".repeat(333_333) + "\n",
    body = "x".repeat(8 << 20);
  const cmd = new Command("search", {
    input: z.object({ query: z.string(), output: z.string() }),
    output: z.object({
      stdout: z.string(),
      stderr: z.string().optional(),
      file: z.string(),
    }),
    positionals: ["query"],
    fileOutput: "output",
    resultMode: "streams",
    handler: (_, req) =>
      req.query === "small"
        ? {
            stdout: summary.slice(0, 28_097) + "\n",
            file: body.slice(0, 83_215),
          }
        : {
            stdout: summary + (req.query === "stdout" ? "!" : ""),
            stderr: error + (req.query === "stderr" ? "!" : ""),
            file: req.query === "large" ? body : "wrong",
          },
  });
  const box = Sandbox.create({
    commands: [cmd],
    workspaceMode: "incremental",
    workspaceCommit: "completed",
    limits: { outputBytes: limit, stderrBytes: limit },
  });
  const s = await box.spawn({ mounts: workMounts() });
  t.after(async () => {
    await s.close();
    await box.close();
  });
  const small = await s.bash("search small --output workspace/list");
  assert.equal(small.exitCode, 0);
  assert.equal(Buffer.byteLength(small.stdout), 84_292);
  assert.equal((await s.vfs.download("/workspace/list")).length, 83_215);
  const result = await s.bash(
    'search large --output workspace/list && test "$(wc -c < workspace/list)" -eq 8388608',
    { timeout: 90 },
  );
  assert.equal(result.exitCode, 0);
  assert.ok(result.stdout === summary && result.stderr === error);
  for (const key of ["stdout", "stderr"]) {
    const failed = await s.bash("search " + key + " --output workspace/list");
    assert.equal(failed.exitCode, 1);
    assert.equal(failed.stdout, "");
    assert.equal(failed.stderr, "Invalid command output\n");
    assert.ok(
      Buffer.from(await s.vfs.download("/workspace/list")).equals(
        Buffer.from(body),
      ),
    );
  }
});
