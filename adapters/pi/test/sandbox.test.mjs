import assert from "node:assert/strict";
import { readFile, writeFile, readdir } from "node:fs/promises";
import { join } from "node:path";
import test from "node:test";
import { fixture } from "./fixture.mjs";

test("Pi package discovery, native file tools, isolation and checkpoints", async (t) => {
  const { start, cwd, primary, manager } = await fixture(t);
  await writeFile(join(cwd, "host"), "private");
  const { tool, command, session, close } = await start();
  const path = "nested/doc.txt";
  await assert.rejects(tool("read", { path: "host" }));
  await assert.rejects(
    tool("write", { path: join(cwd, "host"), content: "overwritten" }),
    /workspace/,
  );
  await assert.rejects(
    tool("edit", { path: "../host", edits: [] }),
    /workspace/,
  );
  await assert.rejects(
    tool("write", { path: "cancel", content: "no" }, AbortSignal.abort()),
  );
  await tool("write", { path, content: "first\nsecond\n" });
  assert.equal(
    (
      await tool("read", { path: "/workspace/" + path, offset: 2, limit: 1 })
    ).content[0].text.split("\n")[0],
    "second",
  );
  await command("save v1");
  await assert.rejects(command("save v1"), /already exists/);
  await tool("edit", {
    path,
    edits: [{ oldText: "first", newText: "changed" }],
  });
  assert.deepEqual(JSON.parse(await command("diff v1")).changed, [path]);
  session.setActiveToolsByName(["ls", "read", "write", "find", "powershell"]);
  assert.match((await tool("ls", {})).content[0].text, /nested/);
  assert.equal(
    (await tool("find", { pattern: "*.txt" })).content[0].text,
    path,
  );
  await assert.rejects(tool("powershell", { command: "pwd" }), /unavailable/);
  assert.equal(await readFile(join(cwd, "host"), "utf8"), "private");
  assert.deepEqual(await readdir(cwd), ["host"]);
  await close();
  const branch = await start(manager(), {
    type: "session_start",
    reason: "fork",
    previousSessionFile: primary.getSessionFile(),
  });
  assert.match(
    (await branch.tool("read", { path })).content[0].text,
    /changed/,
  );
  await branch.tool("write", { path, content: "independent" });
  await assert.rejects(branch.command("restore v1"), /Unknown checkpoint/);
  await branch.close();
  const resumed = await start();
  assert.match(
    (await resumed.tool("read", { path })).content[0].text,
    /changed/,
  );
  const restored = await resumed.command("restore v1");
  const backup = restored.match(/before-[a-f0-9-]+/)[0];
  assert.match((await resumed.tool("read", { path })).content[0].text, /first/);
  await resumed.close();
  const next = await start();
  assert.match((await next.tool("read", { path })).content[0].text, /first/);
  await next.command("restore " + backup);
  assert.match((await next.tool("read", { path })).content[0].text, /changed/);
  const other = await start(manager());
  await assert.rejects(other.tool("read", { path }));
});

test("Pi Bash, !, grep and VFS share one versioned workspace", async (t) => {
  const { start, agentDir } = await fixture(t, {
    temporary: true,
    extensions: ["pi", "pi-memory"],
  });
  const { runner, session, tool, command } = await start();
  const path = "nested/a file.txt";
  await tool("write", { path, content: "21\n" });
  await command("save base");
  const result = await tool("bash", {
    command: "echo $((2 * $(cat 'nested/a file.txt'))) > answer && cat answer",
  });
  assert.equal(result.content[0].text.trim(), "42");
  assert.equal(
    (await tool("read", { path: "answer" })).content[0].text.trim(),
    "42",
  );
  const failed = await tool("bash", { command: "echo bad > answer; exit 9" });
  assert.equal(failed.isError, true);
  assert.equal(
    (await tool("read", { path: "answer" })).content[0].text.trim(),
    "42",
  );
  const { operations } = await runner.emitUserBash({
    type: "user_bash",
    command: "cat answer",
    cwd: agentDir,
    excludeFromContext: false,
  });
  const output = [];
  await operations.exec("cat answer", agentDir, {
    onData: (data) => output.push(data),
  });
  assert.equal(Buffer.concat(output).toString().trim(), "42");
  session.setActiveToolsByName(["grep", "read", "memory_search"]);
  assert.match(
    (await tool("grep", { pattern: "21", glob: "*.txt" })).content[0].text,
    /a file.txt:1:21/,
  );
  assert.match(
    (await tool("grep", { pattern: "$(touch injected)", literal: true }))
      .content[0].text,
    /No matches/,
  );
  await assert.rejects(tool("read", { path: "injected" }));
  await command("restore base");
  await assert.rejects(tool("read", { path: "answer" }));
  await command("remember cavegold secret", "best-memory");
  assert.match(
    (await tool("memory_search", { query: "cavegold" })).content[0].text,
    /secret/,
  );
  await assert.rejects(tool("read", { path: "/memory" }));
});

test("extension registration preserves Pi's tool allowlist", async (t) => {
  const { start } = await fixture(t, {
    extensions: ["pi", "pi-memory"],
    tools: ["read"],
    temporary: true,
  });
  const { session } = await start();
  assert.deepEqual(session.getActiveToolNames(), ["read"]);
  assert.match(session.agent.state.tools[0].description, /workspace/);
});

test("cancellation, timeout and queued checkpoint do not publish failed commands", async (t) => {
  const { start } = await fixture(t, { temporary: true });
  const { tool, command } = await start();
  await command("save clean");
  const call = tool("bash", {
    command: "echo no > timeout; sleep 10",
    timeout: 1,
  });
  const diff = command("diff clean");
  await assert.rejects(call, /timed out/i);
  assert.deepEqual(JSON.parse(await diff), {
    added: [],
    removed: [],
    changed: [],
  });
  const abort = new AbortController();
  const running = tool(
    "bash",
    { command: "echo no > interrupted; sleep 10" },
    abort.signal,
  );
  const timer = setTimeout(() => abort.abort(), 200);
  try {
    await assert.rejects(running);
  } finally {
    clearTimeout(timer);
  }
  assert.deepEqual(JSON.parse(await command("diff clean")), {
    added: [],
    removed: [],
    changed: [],
  });
  await tool("write", { path: "ok", content: "ready" });
  assert.equal((await tool("read", { path: "ok" })).content[0].text, "ready");
});
