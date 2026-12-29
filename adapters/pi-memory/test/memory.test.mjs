import assert from "node:assert/strict";
import { readdir } from "node:fs/promises";
import test from "node:test";
import { fixture } from "../../pi/test/fixture.mjs";

const memory = (t) => fixture(t, { extensions: ["pi-memory"] });
const user = { role: "user", content: "aurora", timestamp: 1 };

test("Pi native commands persist notes; request-local recall rechecks withdrawal", async (t) => {
  const { start, manager } = await memory(t);
  const first = await start();
  const saved = await first.command("remember aurora ultramarine");
  const id = saved.split(" ")[1];
  const messages = await first.runner.emitContext([user]);
  assert.match(JSON.stringify(messages), /ultramarine/);
  assert.equal(user.content, "aurora");
  assert.match(await first.command("search aurora"), new RegExp(id));
  assert.equal(
    first.session.getActiveToolNames().includes("memory_search"),
    true,
  );
  assert.equal(
    first.session.getActiveToolNames().includes("memory_write"),
    false,
  );
  await first.close();
  const other = await start(manager());
  assert.equal(await other.command("search aurora"), "[]");
  await assert.rejects(other.command("forget " + id));
  await other.close();
  const resumed = await start();
  const hits = await resumed.tool("memory_search", { query: "aurora" });
  assert.equal(hits.details.count, 1);
  assert.equal(JSON.parse(hits.content[0].text)[0].id, id);
  await resumed.command("forget " + id);
  assert.deepEqual(await resumed.runner.emitContext([user]), [user]);
  assert.equal(
    (await resumed.tool("memory_search", { query: "aurora" })).details.count,
    0,
  );
  await resumed.command("forget " + id); // Replaying the same withdrawal is idempotent.
  assert.equal(await resumed.command("search aurora"), "[]");
});

async function turn(runner, stopReason = "stop") {
  await runner.emitBeforeAgentStart(
    { messageType: "user", prompt: "aurora amber" },
    { cwd: "/workspace" },
  );
  await runner.emit({
    type: "agent_end",
    messages: [
      user,
      {
        role: "assistant",
        content: [{ type: "text", text: "assistantsecret" }],
        stopReason,
      },
    ],
  });
}

test("Capture and project sharing are opt-in; changing scope narrows access", async (t) => {
  const { start, manager } = await memory(t);
  const privateSession = await start();
  await turn(privateSession.runner);
  assert.equal(await privateSession.command("search aurora"), "[]");
  await privateSession.close();
  process.env.BEST_PI_MEMORY_CAPTURE = "1";
  process.env.BEST_PI_MEMORY_SCOPE = "project";
  const project = await start();
  await turn(project.runner, "aborted");
  assert.equal(await project.command("search aurora"), "[]");
  await turn(project.runner);
  assert.match(await project.command("search aurora"), /amber/);
  assert.equal(await project.command("search assistantsecret"), "[]");
  await project.close();
  const second = await start(manager());
  assert.match(await second.command("search aurora"), /amber/);
  await second.close();
  delete process.env.BEST_PI_MEMORY_SCOPE;
  const narrowed = await start();
  assert.equal(await narrowed.command("search aurora"), "[]");
});

test("--no-session keeps both extensions ephemeral even with project sharing", async (t) => {
  const { start, agentDir } = await fixture(t, {
    extensions: ["pi-memory", "pi"],
    temporary: true,
  });
  process.env.BEST_PI_MEMORY_SCOPE = "project";
  const first = await start();
  await first.command("remember aurora private");
  await first.tool("write", { path: "file", content: "ephemeral" });
  await first.close();
  const second = await start();
  await assert.rejects(second.tool("read", { path: "file" }));
  assert.equal(await second.command("search aurora"), "[]");
  assert.deepEqual(
    (await readdir(agentDir)).filter((name) => name.startsWith("best-")),
    [],
  );
});
