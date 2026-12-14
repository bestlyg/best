import assert from "node:assert/strict";
import { test } from "node:test";
import { Sandbox } from "best-sandbox";
import { sandboxTools as langchain } from "best-sandbox/langchain";
import { sandboxTools as pi } from "best-sandbox/piagent";
import { registerSandboxTools, sandboxTools as dsh } from "best-sandbox/dsh";

test("LangChain validates input, applies host limits and respects session closure", async () => {
  const box = Sandbox.create();
  const session = await box.spawn();
  const [bash] = langchain(session, { timeout: 0.2 });
  try {
    await assert.rejects(bash.invoke({ code: "echo ignored", timeout: 60 }));
    assert.deepEqual(session.inspect().executions, {});
    const result = JSON.parse(await bash.invoke({ code: "sleep 5" }));
    assert.equal(result.exitCode, 124);
    assert.equal(result.timedOut, true);
  } finally {
    await session.close();
    await box.close();
  }
  await assert.rejects(bash.invoke({ code: "echo after-close" }), /closed/i);
});

test("Pi forwards call IDs, abort and error status", async () => {
  const box = Sandbox.create();
  const session = await box.spawn();
  try {
    const [bash] = pi(session);
    const failed = await bash.execute("failed", { code: "exit 7" });
    assert.equal(failed.isError, true);
    assert.equal(failed.details.exitCode, 7);
    const ac = new AbortController();
    const pending = bash.execute("stop", { code: "sleep 10" }, ac.signal);
    ac.abort();
    await assert.rejects(pending, { name: "AbortError" });
    assert.equal(session.inspect().executions.stop, "cancelled");
    assert.equal(
      (
        await bash.execute("again", { code: "echo ready" })
      ).details.stdout.trim(),
      "ready",
    );
  } finally {
    await session.close();
    await box.close();
  }
});

test("DSH refuses malformed arguments and rolls back partial registration", async () => {
  const box = Sandbox.create();
  const session = await box.spawn();
  try {
    const [bash] = dsh(session);
    await assert.rejects(async () =>
      bash.execute({ code: 1 }, { signal: new AbortController().signal }),
    );
    assert.deepEqual(session.inspect().executions, {});
    const registry = new Set(["sandbox_python"]);
    const ctx = {
      tools: {
        register({ name }) {
          if (registry.has(name)) throw Error("duplicate");
          registry.add(name);
          return () => registry.delete(name);
        },
      },
    };
    assert.throws(() => registerSandboxTools(ctx, session), /duplicate/);
    assert.deepEqual([...registry], ["sandbox_python"]);
  } finally {
    await session.close();
    await box.close();
  }
});

test("Pi attachment leaves unrelated tools on the scoped agent", async () => {
  const { attachSandboxTools } = await import("best-sandbox/piagent");
  const { Agent } = await import("@earendil-works/pi-agent-core");
  const box = Sandbox.create();
  const session = await box.spawn();
  try {
    const original = { ...pi(session)[0], name: "existing" };
    const agent = new Agent({
      initialState: { tools: [original] },
      streamFn: () => {
        throw Error("offline");
      },
    });
    const detach = attachSandboxTools(agent, session);
    assert.equal(agent.state.tools.length, 3);
    assert.throws(
      () => attachSandboxTools(agent, session),
      /already registered/,
    );
    detach();
    detach();
    assert.deepEqual(agent.state.tools, [original]);
  } finally {
    await session.close();
    await box.close();
  }
});
