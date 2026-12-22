import assert from "node:assert/strict";
import test from "node:test";
import { mkdtemp, writeFile, rm } from "node:fs/promises";
import { join } from "node:path";
import { tmpdir } from "node:os";
import { SandboxHost } from "../dist/host.js";
import { decode, serialize } from "@best-sandbox/ui/model";

const inspect = { action: "inspect" },
  update = { action: "update", limits: { io_concurrency: 3 } };
const never = async () => assert.fail("unexpected approval");
const approved = async () => {};
const signal = new AbortController().signal;
async function fixture(t, options = {}) {
  const directory = await mkdtemp(join(tmpdir(), "bs-mgr-"));
  const base = join(directory, "private.toml");
  await writeFile(
    base,
    '[sandbox.limits]\nio_concurrency=5\n[sandbox.backend.microvm]\nhost="private-server"\n',
  );
  const host = new SandboxHost({
    directory,
    mode: "native",
    base,
    allowLocalHost: true,
    ...options,
  });
  const policy = {
    sessionId: "one",
    mode: "workspace-write",
    workspaceRoot: directory,
  };
  host.attach(policy);
  host.attach({ ...policy, sessionId: "two" });
  host.route("one", false);
  host.route("two", false);
  t.after(async () => {
    try {
      await host.close();
    } finally {
      await rm(directory, { recursive: true, force: true });
    }
  });
  const ask = (op = inspect, approve = never) =>
    host.manage("one", op, approve, signal);
  return { host, ask, base, policy };
}

test("agent updates are private, visible to the console and effective only on a new instance", async (t) => {
  const { host, ask, policy } = await fixture(t);
  const view = await ask();
  assert.equal(view.ceilings.io_concurrency, 5);
  assert.deepEqual(view.configuration.agent_can_change, ["limits"]);
  assert.equal(view.configuration.owner_can_add_sources, false);
  assert.equal(view.configuration.owner_can_add_connections, false);
  assert.equal(view.configuration.active, null);
  assert.equal(view.configuration.saved.scope, "global");
  const preview = await ask({ action: "preview" });
  assert.equal(preview.changed, false);
  assert.deepEqual(preview.configuration, view.configuration);
  await assert.rejects(ask({ action: "preview", limits: {} }), /non-empty/);
  await assert.rejects(
    ask({ action: "preview", backend: "docker" }),
    /request/,
  );
  assert.doesNotMatch(
    JSON.stringify(view),
    /private-server|private.toml|workspaceRoot|microvm/,
  );
  assert.equal(
    (await ask({ ...update, action: "preview" })).limits.io_concurrency,
    3,
  );
  assert.equal((await ask()).limits.io_concurrency, 5);
  await assert.rejects(
    ask({ ...update, limits: { io_concurrency: 6 } }),
    /integer/,
  );
  await assert.rejects(ask({ ...update, scope: "global" }), /request/);
  await assert.rejects(
    ask({ ...update, limits: { backend: "docker" } }),
    /delegated/,
  );
  await assert.rejects(
    ask(update, async () => {
      throw Error("denied");
    }),
    /denied/,
  );
  const first = await host.withSession("one", (w) => w);
  assert.equal(first.session.scope.limits.ioConcurrency, 5);
  const live = (await ask()).configuration;
  assert.equal(live.active.backend, first.stats.backend);
  assert.equal(live.active.cwd, "/workspace");
  assert.equal(live.active.private_volume, true);
  assert.deepEqual(
    live.active.mounts.map((m) => m.path),
    ["/workspace"],
  );
  assert.doesNotMatch(
    JSON.stringify(live),
    /dsh-runtime|private-server|private.toml|workspaceRoot|microvm/,
  );
  await first.session.vfs.writeFile("/workspace/result", "saved");
  const change = await ask(update, async (diff, mode) => {
    assert.deepEqual(diff, { io_concurrency: [5, 3] });
    assert.equal(mode, policy.mode);
  });
  assert.equal(change.application, "after_turn");
  assert.equal(change.active_limits.io_concurrency, 5);
  assert.equal((await ask()).limits.io_concurrency, 3);
  assert.equal(
    (await ask({ action: "reset" }, approved)).application,
    "current",
  );
  assert.equal(first.refreshLimits, false);
  await ask(update, approved);
  assert.equal(first.session.scope.limits.ioConcurrency, 5);
  assert.equal((await ask(update)).changed, false);
  const draft = await host.request({ op: "load", scope: "session:one" });
  assert.equal(decode(draft.text).limits.io_concurrency, 3);
  assert.equal(
    (await host.manage("two", inspect, never, signal)).limits.io_concurrency,
    5,
  );
  await host.release("session:one");
  await host.withSession("one", async (w) => {
    assert.equal(w.session.scope.limits.ioConcurrency, 3);
    assert.equal(await w.session.vfs.readFile("/workspace/result"), "saved");
  });
  await ask({ action: "reset" }, approved);
  assert.equal((await ask()).limits.io_concurrency, 5);
  await host.disposeSession("one");
  host.attach(policy);
  host.route("one", false);
  assert.equal((await ask()).application, "next_instance");
});
test("changing policy or settings during approval, cancellation and simultaneous writes cannot overwrite a newer decision", async (t) => {
  const { host, ask, base, policy } = await fixture(t);
  const controller = new AbortController();
  await assert.rejects(
    host.manage(
      "one",
      update,
      async () => controller.abort(),
      controller.signal,
    ),
    /abort/i,
  );
  await assert.rejects(
    ask(update, async () => {
      await writeFile(base, "[sandbox.limits]\nio_concurrency=4\n");
    }),
    /inspect/,
  );
  await assert.rejects(
    ask(update, async () => host.attach({ ...policy, mode: "read-only" })),
    /inspect/,
  );
  await assert.rejects(
    ask(update, async () => {
      await ask({ ...update, limits: { io_concurrency: 2 } }, approved);
    }),
    /inspect/,
  );
  assert.equal((await ask()).limits.io_concurrency, 2);
  const scope = "session:one";
  const { revision } = await host.request({ op: "load", scope });
  await host.request({
    op: "save",
    scope,
    revision,
    text: "[sandbox.limits]\nio_concurrency=1\n",
  });
  assert.equal((await ask()).limits.io_concurrency, 1);
  await assert.rejects(ask(update, approved), /integer/);
});
test("only registered private sandbox sessions may manage limits", async (t) => {
  const { host, ask, policy } = await fixture(t);
  await assert.rejects(
    host.manage("missing", inspect, never, signal),
    /独立沙盒/,
  );
  host.route("one", true);
  await assert.rejects(ask(), /独立沙盒/);
  host.route("one", false);
  host.attach({ ...policy, sessionId: "child" }, "one", true);
  await assert.rejects(ask(update), /独立沙盒/);
  await assert.rejects(host.manage("child", update, never, signal), /独立沙盒/);
  const disabled = await fixture(t, { allowAgentManagement: false });
  await assert.rejects(disabled.ask(), /独立沙盒/);
});

test("changing the administrator ceiling invalidates older approvals", async (t) => {
  const { ask, base } = await fixture(t);
  await ask(update, approved);
  await writeFile(base, "[sandbox.limits]\nio_concurrency=1\n");
  const next = await ask();
  assert.equal(next.limits.io_concurrency, 1);
  await assert.rejects(ask(update), /integer/);
  await writeFile(base, "[sandbox.limits]\nio_concurrency=5\n");
  assert.equal((await ask()).limits.io_concurrency, 5);
});

test("a new session using the same id cannot inherit an outstanding approval", async (t) => {
  const { host, ask, policy } = await fixture(t);
  await assert.rejects(
    ask(update, async () => {
      await host.disposeSession("one");
      host.attach(policy);
      host.route("one", false);
    }),
    /inspect/,
  );
  assert.equal((await ask()).limits.io_concurrency, 5);
});

test("saving global host controls preserves approved sandbox limits and never delegates host settings", async (t) => {
  const { host, ask } = await fixture(t);
  await ask(update, approved);
  const first = await host.request({ op: "load", scope: "global" });
  const data = decode(first.text);
  data.manager.max_instances = 8;
  data.routing.default_host = "sandbox";
  const next = await host.request({
    op: "save",
    scope: "global",
    revision: first.revision,
    text: serialize(data),
  });
  assert.equal((await ask()).limits.io_concurrency, 3);
  await assert.rejects(
    ask({ ...update, manager: { max_instances: 1 } }, approved),
    /request/,
  );
  data.limits = { io_concurrency: 2 };
  await host.request({
    op: "save",
    scope: "global",
    revision: next.revision,
    text: serialize(data),
  });
  assert.equal((await ask()).limits.io_concurrency, 2);
});
