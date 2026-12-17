import assert from "node:assert/strict";
import { test } from "node:test";
import { SandboxBackend, Sandbox, loggerPlugin } from "best-sandbox";

const backend = SandboxBackend.create({
  name: "custom",
  open: async () => ({
    instanceId: "provider-1",
    async run(frame, _, signal) {
      if (frame.code === "timeout") {
        await new Promise((resolve) =>
          setTimeout(resolve, frame.timeout * 1000),
        );
        return { exitCode: 124, timedOut: true, stdout: "", stderr: "Timeout" };
      }
      if (frame.code === "slow") {
        signal.throwIfAborted();
        await new Promise((_, reject) =>
          signal.addEventListener("abort", () => reject(signal.reason)),
        );
      }
      return {
        exitCode: frame.code === "fail" ? 7 : 0,
        stdout: "private output",
        stderr: "",
      };
    },
    async close() {},
  }),
});

test("each plugin gets the generic hook then the named hook, independently", async () => {
  const trace = [],
    events = [],
    lines = [],
    visibility = [];
  function specific(event) {
    trace.push(event.op);
    events.push(event);
    visibility.push(!!box.get(event.sandboxId));
    event.backend = "changed";
  }
  const plugins = [
    {
      onEvent() {
        trace.push("first");
        throw Error("broken");
      },
      onSessionOpen: specific,
      onInstanceOpen: specific,
      onExecutionStart: specific,
      onExecutionEnd: specific,
      onSessionClose: specific,
    },
    loggerPlugin({
      info(text) {
        trace.push("last");
        lines.push(JSON.parse(text));
      },
    }),
  ];
  const box = Sandbox.create({ backend, plugins });
  plugins.length = 0;
  const s = await box.spawn();
  try {
    const result = await s.bash("private input", {
      callId: "one",
      env: { SECRET: "hidden" },
    });
    assert.equal(result.exitCode, 0);
  } finally {
    await s.close();
    await box.close();
  }
  assert.deepEqual(
    events.map((e) => e.op),
    [
      "session.open",
      "execution.start",
      "instance.open",
      "execution.end",
      "session.close",
    ],
  );
  assert.deepEqual(
    trace,
    events.flatMap((e) => ["first", e.op, "last"]),
  );
  assert.deepEqual(visibility, [true, true, true, true, false]);
  assert.ok(
    events.every(
      (e) =>
        Object.isFrozen(e) &&
        e.sandboxId === s.sandboxId &&
        e.backend === "custom",
    ),
  );
  assert.deepEqual(lines, events);
  assert.equal(lines[1].kind, "bash");
  assert.equal(lines[1].callId, "one");
  assert.equal(lines[2].instanceId, "provider-1");
  assert.equal(lines[3].status, "succeeded");
  assert.ok(lines[3].elapsedMs >= 0);
  assert.doesNotMatch(JSON.stringify(lines), /private|hidden|SECRET/);
});

test("final statuses and elapsedMs include time in start hooks", async () => {
  const events = [];
  const box = Sandbox.create({
    backend,
    plugins: [
      {
        onEvent(e) {
          events.push(e);
        },
        onExecutionStart(e) {
          if (e.callId === "slow-hook")
            Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 25);
        },
      },
      {
        async onExecutionEnd() {
          throw Error("rejected hook");
        },
      },
    ],
  });
  const s = await box.spawn({ deferCompute: false });
  try {
    await s.bash("fail", { callId: "slow-hook" });
    await s.bash("timeout", { timeout: 0.02, callId: "timeout" });
    const job = s.bash("slow", { callId: "stop" });
    assert.equal(s.cancel("stop"), true);
    await assert.rejects(job);
  } finally {
    await s.close();
  }
  const other = await box.spawn();
  await other.vfs.listDir("/");
  await other.close();
  await box.close();
  const ends = events.filter((e) => e.op === "execution.end");
  assert.deepEqual(
    ends.map((e) => [e.callId, e.status]),
    [
      ["slow-hook", "failed"],
      ["timeout", "timed_out"],
      ["stop", "cancelled"],
    ],
  );
  assert.ok(ends[0].elapsedMs >= 20);
  assert.deepEqual(
    events.slice(0, 2).map((e) => e.op),
    ["session.open", "instance.open"],
  );
  assert.deepEqual(
    events.filter((e) => e.sandboxId === other.sandboxId).map((e) => e.op),
    ["session.open", "session.close"],
  );
});

test("failed eager opens release the session and notify once", async () => {
  const events = [];
  const box = Sandbox.create({
    backend: SandboxBackend.create({
      name: "custom",
      open: async () => {
        throw Error("cannot open");
      },
    }),
    plugins: [
      {
        onEvent(e) {
          events.push(e.op);
        },
      },
    ],
  });
  await assert.rejects(box.spawn({ deferCompute: false }), /cannot open/);
  assert.deepEqual(events, ["session.open", "session.close"]);
  assert.deepEqual(box.list(), []);
  await box.close();
});

test("unknown options and malformed plugins fail at configuration", () => {
  class RecordOnly {
    record() {}
  }
  assert.throws(() => loggerPlugin({}), /logger.info/);
  for (const options of [
    { unexpected: true },
    { plugins: [{ onUnknown() {} }] },
    { plugins: [new RecordOnly()] },
    { plugins: [{ name: "empty" }] },
    { plugins: [{ onEvent: 42 }] },
  ])
    assert.throws(() => Sandbox.create(options), TypeError);
});
