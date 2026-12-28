import test from "node:test";
import { createHash } from "node:crypto";
import assert from "node:assert/strict";
import { mkdtemp, rm, writeFile, mkdir, readFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { Context } from "@deepseek-ai/cordis";
import Registry from "@deepseek-ai/dsh-typert-registry";
import * as ClientGateway from "@deepseek-ai/dsh-api-gateway/client";
import Gateway from "@deepseek-ai/dsh-api-gateway";
import Tools from "@deepseek-ai/dsh-tools";
import Policy from "@deepseek-ai/dsh-sandbox-policy";
import WorkingDirectory from "@deepseek-ai/dsh-working-directory";
import Prompt from "@deepseek-ai/dsh-system-prompt";
import * as FsTools from "@deepseek-ai/dsh-tool-fs";
import * as Bash from "@deepseek-ai/dsh-tool-bash";
import {
  checked,
  decode,
  serialize,
  initial,
  dshInitial,
} from "@best-sandbox/ui/model";
import * as plugin from "../dist/index.js";
import { createClient } from "../dist/client-module.js";
const clientPlugin = createClient({});
const signal = new AbortController().signal;
async function fixture(t, setup = async () => ({}), background = false) {
  const directory = await mkdtemp(join(tmpdir(), "bs-dsh-"));
  const ctx = new Context();
  t.after(async () => {
    await ctx.fiber.dispose();
    await rm(directory, { recursive: true, force: true });
  });
  await ctx.plugin(Registry);
  // Even if the wider DSH gateway permits a caller, the plugin checks ownership.
  ctx.provide("remoteAccess", { decide: () => ({ kind: "allow" }) });
  const gateway = new Gateway(ctx, {});
  ctx.provide("sessionProjections", {
    register: ({ key }) => ({
      stateOf: (session) =>
        key === "workingDirectoryHost"
          ? session.selected
          : key === "toolExecHost"
            ? { cwds: {}, worktreeUsed: false }
            : key === "sandboxMode"
              ? (session.mode ?? null)
              : key === "workingDirectory"
                ? directory
                : undefined,
    }),
  });
  ctx.provide("shellEnv", { collect: () => ({}) });
  await ctx.plugin(Policy, {
    mode: "workspace-write",
    workspaceRoot: directory,
  });
  await ctx.plugin(Prompt);
  await ctx.plugin(Tools);
  const sources = new Set();
  ctx.tools.setRoot({
    include(s) {
      sources.add(s);
      return () => sources.delete(s);
    },
    get(...args) {
      for (const s of sources) {
        const tool = s.get(...args);
        if (tool) return tool;
      }
    },
    getAll(...args) {
      return [...sources].flatMap((s) => [...s.getAll(...args)]);
    },
  });
  const { default: ExecHosts } = await import("@deepseek-ai/dsh-exec-host");
  new ExecHosts(ctx, {
    maxFrameBytes: 1048576,
    maxMessageBytes: 16777216,
    maxPending: 8,
    cancelGraceMs: 5000,
    killGraceMs: 1000,
    connectTimeoutMs: 8000,
  });
  ctx.provide("fs", {});
  ctx.provide("shell", {
    resolve: (x) => x,
    execute: async () => ({ result: async () => ({ exitCode: 0, stdout: { text: "" }, stderr: { text: "" } }) }),
  });
  await ctx.plugin(WorkingDirectory, { defaultDirectory: directory });
  await ctx.plugin(await import("@deepseek-ai/dsh-tool-exec-host"), {
    style: "switch",
    allowHostSwitch: false,
  });
  await ctx.plugin(plugin, { directory, ...(await setup(directory)) });
  await ctx.plugin(Bash, { enableRunInBackground: background });
  const host = ctx.get("bestSandbox").host;
  const agent = (id, mode) => ({
    id,
    ctx,
    session: { id, mode, header: { cwd: directory } },
  });
  const ensure = (id, mode) => {
    const a = agent(id, mode);
    if (!host.registered(id)) {
      host.attach(ctx.sandboxPolicy.resolve({ session: a.session }));
    }
    return a;
  };
  const run = (id, fn, mode) =>
    ctx.waterfall("tools/execute", { agent: ensure(id, mode) }, fn);
  const rpc = async (payload, kind = "owner") =>
    JSON.parse(
      await gateway.invoke({
        namespace: "bestSandbox",
        method: "control",
        args: { payload: JSON.stringify({ scope: "global", ...payload }) },
        peer: { id: kind, ctx, principal: { kind }, signal },
      }),
    );
  const bash = async (id, command, mode) => {
    ensure(id, mode);
    const r = await host.withSession(id, async (w) => {
      const res = await w.session.bash(command);
      w.stats.stdoutBytes += Buffer.byteLength(res.stdout);
      w.stats.stderrBytes += Buffer.byteLength(res.stderr);
      return res;
    });
    return {
      exitCode: r.exitCode,
      stdout: { text: r.stdout },
      stderr: { text: r.stderr },
    };
  };
  return { ctx, host, directory, agent, ensure, run, rpc, bash, gateway };
}
test("DSH can omit sandbox_manager without disabling ordinary tools", async (t) => {
  const { ctx } = await fixture(t, async () => ({
    allowAgentManagement: false,
  }));
  assert.deepEqual(
    ctx.tools.getAll().map((tool) => tool.name),
    ["bash"],
  );
});

test("native mode routes sandbox_manager through DSH approval for the invoking session", async (t) => {
  const { ctx, ensure } = await fixture(t);
  const requests = [];
  ctx.provide("approval", {
    request: async (request) => {
      requests.push(request);
      return requests.length === 1 ? "rejected" : "allowed-once";
    },
  });
  const call = (action) =>
    ctx.tools.execute({
      agent: ensure("private"),
      signal,
      calls: [
        {
          type: "tool_call",
          id: "manager-" + action,
          name: "sandbox_manager",
          arguments: JSON.stringify(
            action === "inspect"
              ? { action }
              : { action, limits: { io_concurrency: 3 } },
          ),
        },
      ],
    });
  assert.match(JSON.stringify(await call("update")), /rejected/);
  assert.match(JSON.stringify(await call("inspect")), /io_concurrency.{1,3}:8/);
  assert.match(JSON.stringify(await call("update")), /io_concurrency.{1,3}:3/);
  assert.equal(requests.length, 2);
  assert.equal(requests[0].agent.session.id, "private");
  assert.equal(requests[0].toolName, "sandbox_manager");
  assert.match(requests[0].reason, /io_concurrency.*8,3/);
});

test("host enforces revisions, protected inputs, inheritance, probe and immutable live configuration", async (t) => {
  const { rpc, bash, ctx, directory } = await fixture(t);
  const { value: base } = await rpc({ op: "load" });
  const save = (text, scope = "global", revision = base.revision) =>
    rpc({ op: "save", scope, text, revision });
  assert.match(
    (await save('[sandbox.mounts.workspace]\ntype="directory"\npath="/tmp"'))
      .error,
    /授权/,
  );
  assert.match(
    (await save('[sandbox.mounts.data]\ntype="directory"\npath="/tmp"')).error,
    /授权/,
  );
  assert.match(
    (await save('[sandbox.backend.macos]\npython="/tmp/x"')).error,
    /批准/,
  );
  assert.match((await save('[sandbox.env]\nTOKEN="test"')).error, /环境变量/);
  await assert.rejects(async () => ctx.bestSandbox.control("{}"), /所有者/);
  await assert.rejects(rpc({ op: "load" }, "guest"), /所有者/);
  await assert.rejects(rpc({ op: "grant", id: "data" }, "guest"), /所有者/);
  for (const op of ["save-backend", "remove-backend", "test-backend"])
    await assert.rejects(rpc({ op, id: "cube" }, "guest"), /所有者/);
  assert.match(
    (await rpc({ op: "check", text: base.text })).value.notice,
    /检测通过/,
  );
  assert.match(
    (await rpc({ op: "probe", text: base.text })).value.notice,
    /workspace/,
  );
  assert.equal((await bash("a", "echo old > workspace/a")).exitCode, 0);
  const s = (await rpc({ op: "load", scope: "session:a" })).value;
  const ws = s.scopes.find((n) => n.startsWith("workspace:"));
  const locked = serialize({
    ...initial,
    default_permissions: "locked",
    permissions: { locked: { filesystem: { deny_write: ["/workspace"] } } },
  });
  assert.ok(
    (
      await save(
        locked,
        ws,
        (await rpc({ op: "load", scope: ws })).value.revision,
      )
    ).value,
  );
  assert.equal(
    (await rpc({ op: "load", scope: "session:a" })).value.source,
    ws,
  );
  assert.match((await save("", "session:a")).error, /重新加载/);
  assert.equal((await bash("a", "cat workspace/a")).stdout.text.trim(), "old");
  assert.notEqual((await bash("b", "echo invalid > workspace/b")).exitCode, 0);
  const restored = new plugin.SandboxHost({ directory });
  await restored.run(
    { sessionId: "new", mode: "workspace-write", workspaceRoot: directory },
    async () =>
      assert.equal(
        (await restored.request({ op: "load", scope: "session:new" })).source,
        ws,
      ),
  );
  await restored.close();
});
test("configurator rejects invalid profiles, limits, paths and unsupported combinations", () => {
  assert.throws(() => checked("[sandbox.limits]\ntimeout = 0"));
  assert.throws(() => checked('[sandbox.permissions.a]\nextends="a"'));
  assert.doesNotThrow(() =>
    checked('[sandbox.mounts.workspace]\ntype="directory"\npath="/tmp"'),
  );
  assert.throws(() => checked('[sandbox.backend]\ntype="docker"'));
  assert.throws(() =>
    checked('[sandbox.backend]\ntype="macos"\n[sandbox.limits]\nprocesses=1'),
  );
  assert.deepEqual(
    JSON.parse(JSON.stringify(checked(serialize(initial)))),
    initial,
  );
});
test("live usage, volume inventory and effective TOML stay scoped to the original instance", async (t) => {
  const { MemoryVolume, VolumeCapabilities } = await import("best-vfs");
  let samples = 0,
    lists = 0;
  class ReportsVolume extends MemoryVolume {
    async listDir(path) {
      lists++;
      return super.listDir(path);
    }
  }
  const { rpc, host, ensure, bash } = await fixture(t, async (directory) => {
    const base = join(directory, "grants.toml");
    await writeFile(
      base,
      serialize({
        limits: { timeout: 8 },
        backend: {
          linux: { volume_mode: "sync" },
          macos: { volume_mode: "sync" },
        },
      }),
    );
    return {
      base,
      mounts: () => ({
        "/reports": new ReportsVolume(
          { report: "x" },
          { capabilities: VolumeCapabilities.readWrite() },
        ),
      }),
      usage: ({ session }) => {
        assert.equal(session, "session:one");
        if (samples++ === 0) throw Error("not ready");
        return {
          cpuPercent: 12.5,
          rssBytes: 4096,
          secret: "should not cross the wire",
        };
      },
    };
  });
  const { value: before } = await rpc({ op: "load" });
  const draft = serialize({
    ...dshInitial,
    limits: { timeout: 55, workspace_bytes: 4194304 },
  });
  const projected = decode(
    (await rpc({ op: "preview", text: draft })).value.effectiveText,
  );
  assert.equal(projected.limits.timeout, 8);
  assert.notEqual(projected.backend.type, "local");
  assert.equal((await rpc({ op: "load" })).value.instances.length, 0);
  await rpc({ op: "save", text: draft, revision: before.revision });
  ensure("one");
  await host.withSession("one", async (w) => {
    await w.session.vfs.writeFile("/workspace/note", "数据");
    const { value: s } = await rpc({ op: "load" });
    assert.equal(s.instances[0].workspaceBytes, 6);
    assert.equal(s.instances[0].usage, undefined);
    assert.ok(s.hostUsage.rssBytes > 0);
    await w.session.vfs.writeFile("/workspace/note", "ok");
  });
  assert.equal(
    (
      await bash(
        "one",
        "printf one; printf two >&2; printf added > workspace/data",
      )
    ).exitCode,
    0,
  );
  const afterRun = lists;
  const { value: live } = await rpc({ op: "load" });
  const [row] = live.instances;
  assert.equal(lists, afterRun);
  assert.equal(row.workspaceBytes, 7);
  assert.equal(row.workspaceFiles, 2);
  assert.equal(row.workspaceLimit, 4194304);
  assert.equal(row.executions, 1);
  assert.equal(row.stdoutBytes, 3);
  assert.equal(row.stderrBytes, 3);
  assert.deepEqual(row.usage, { cpuPercent: 12.5, rssBytes: 4096 });
  assert.deepEqual(
    row.volumes.find((v) => v.path === "/reports"),
    { path: "/reports", type: "Reports", mode: "sync", access: "只读" },
  );
  await rpc({
    op: "save",
    revision: live.revision,
    text: serialize({ ...initial, limits: { timeout: 2 } }),
  });
  const { value: view } = await rpc({ op: "preview", id: row.id });
  assert.equal(
    checked(view.effectiveText, undefined, false, true).limits.timeout,
    8,
  );
  assert.deepEqual(
    checked(view.effectiveText, undefined, false, true).permissions.effective
      .filesystem.deny_write,
    ["/reports", "/dsh-runtime"],
  );
  assert.ok(!JSON.stringify(view).includes("should not cross"));
  await bash("one", "rm workspace/note");
  const [updated] = (await rpc({ op: "load" })).value.instances;
  assert.equal(updated.workspaceBytes, 5);
  assert.equal(updated.workspaceFiles, 1);
  await rpc({ op: "release", id: row.id });
  assert.match((await rpc({ op: "preview", id: row.id })).error, /已释放/);
});

test(
  "DSH switch policy binds real tools to a guest daemon without local fallback",
  {
    skip: process.platform !== "darwin" && process.env.BEST_TEST_NATIVE !== "1",
    timeout: 25000,
  },
  async (t) => {
    const directory = await mkdtemp(join(tmpdir(), "bs-switch-"));
    const ctx = new Context();
    let switchHost, switchRoute;
    t.after(async () => {
      try {
        await switchHost?.close();
      } finally {
        switchRoute?.close();
        await ctx.fiber.dispose();
        await rm(directory, { recursive: true, force: true });
      }
    });
    await ctx.plugin(Registry);
    ctx.provide("sessionProjections", {
      register: ({ key }) => ({
        stateOf: (session) =>
          key === "workingDirectoryHost"
            ? session.selected
            : key === "toolExecHost"
              ? { cwds: {}, worktreeUsed: false }
              : key === "sandboxMode"
                ? (session.mode ?? null)
                : key === "workingDirectory"
                  ? directory
                  : undefined,
      }),
    });
    ctx.provide("shellEnv", { collect: () => ({}) });
    await ctx.plugin(Policy, {
      mode: "workspace-write",
      workspaceRoot: directory,
    });
    await ctx.plugin(Prompt);
    await ctx.plugin(Tools);
    const sources = new Set();
    ctx.tools.setRoot({
      include(s) {
        sources.add(s);
        return () => sources.delete(s);
      },
      get(...args) {
        for (const s of sources) {
          const tool = s.get(...args);
          if (tool) return tool;
        }
      },
      getAll(...args) {
        return [...sources].flatMap((s) => [...s.getAll(...args)]);
      },
    });
    const { default: ExecHosts } = await import("@deepseek-ai/dsh-exec-host");
    const { NativeHosts } = await import("../dist/exec-host.js");
    new ExecHosts(ctx, {
      maxFrameBytes: 1048576,
      maxMessageBytes: 16777216,
      maxPending: 8,
      cancelGraceMs: 5000,
      killGraceMs: 1000,
      connectTimeoutMs: 8000,
    });
    ctx.provide("fs", {});
    ctx.provide("shell", {
      resolve: (x) => x,
      execute: async () => ({
        result: async () => ({ exitCode: 0, stdout: { text: "" }, stderr: { text: "" } }),
      }),
    });
    await ctx.plugin(WorkingDirectory, { defaultDirectory: directory });
    await ctx.plugin(await import("@deepseek-ai/dsh-tool-exec-host"), {
      style: "switch",
      allowHostSwitch: false,
    });
    await ctx.plugin(Bash, { enableRunInBackground: true });
    await ctx.plugin(FsTools, { readImage: false });
    const host = new plugin.SandboxHost({
      directory,
      allowLocalHost: true,
    });
    const route = new NativeHosts(ctx, host);
    switchHost = host;
    switchRoute = route;
    const agent = (id, mode) => ({
      id,
      ctx,
      session: { id, mode, header: { cwd: directory } },
    });
    const a = agent("rs", "workspace-write");
    a.session.append = (type, data) => {
      if (type === "workspace-root/change") a.session.selected = data.host;
    };
    host.attach(ctx.sandboxPolicy.resolve({ session: a.session }));
    assert.ok(host.local("rs"));
    host.route("rs", false);
    await route.place(a, signal);
    assert.ok(a.session.selected.id.startsWith("best-"));
    assert.throws(() => route.check("rs", "other"));
    ctx.on(
      "tools/execute",
      (exec, next) => {
        route.check(exec.agent.session.id, exec.host?.id);
        return next();
      },
      { global: true },
    );
    for (const [name, args] of [
      ["write", { file_path: "workspace/out", content: "host-test-425" }],
      ["read", { file_path: "workspace/out" }],
    ]) {
      const result = JSON.stringify(
        await ctx.tools.execute({
          agent: a,
          signal,
          calls: [
            {
              id: name,
              name,
              type: "tool_call",
              arguments: JSON.stringify(args),
            },
          ],
        }),
      );
      assert.doesNotMatch(result, /"isError":true/);
      if (name === "read") assert.match(result, /host-test-425/);
    }
    await host.checkpoint("rs");
    assert.equal(
      await host.withSession("rs", (w) =>
        w.session.vfs.readFile("/workspace/out"),
      ),
      "host-test-425",
    );
    await host.release("session:rs");
    host.route("rs", true);
    await route.place(a, signal);
    assert.equal(a.session.selected, undefined);
    route.check("rs", undefined);
    assert.throws(() => route.check("rs", "other"));
    host.route("rs", false);
    await route.place(a, signal);
    assert.ok(a.session.selected.id.startsWith("best-"));
    assert.throws(() => route.check("rs", undefined));
    await host.checkpoint("rs");
    // Explicit test-only inner policy. The outer Seatbelt/bwrap sandbox remains in force.
    const jobAgent = agent("bg", "danger-full-access");
    jobAgent.session.append = (type, data) => {
      if (type === "workspace-root/change")
        jobAgent.session.selected = data.host;
    };
    ctx.provide("agents", {
      get: (id) => (id === "bg" ? jobAgent : undefined),
    });
    await ctx.plugin((await import("@deepseek-ai/dsh-jobs-local")).default);
    ctx.jobs.attachController("test");
    host.attach(ctx.sandboxPolicy.resolve({ session: jobAgent.session }));
    host.route("bg", false);
    await route.place(jobAgent, signal);
    const job = await ctx.tools.execute({
      agent: jobAgent,
      signal,
      calls: [
        {
          id: "bg",
          name: "bash",
          type: "tool_call",
          arguments: JSON.stringify({
            command:
              process.platform === "darwin"
                ? "node --version > workspace/background"
                : "printf done > workspace/background",
            run_in_background: true,
          }),
        },
      ],
    });
    assert.doesNotMatch(JSON.stringify(job), /"isError":true/);
    for (
      let i = 0;
      i < 100 && ctx.jobs.list("bg")[0]?.status === "running";
      i++
    )
      await new Promise((r) => setTimeout(r, 50));
    assert.equal(ctx.jobs.list("bg")[0]?.status, "completed");
    await host.checkpoint("bg");
    assert.equal(
      await host.withSession("bg", (w) =>
        w.session.vfs.readFile("/workspace/background"),
      ),
      process.platform === "darwin" ? process.version + "\n" : "done",
    );
  },
);

test("DSH refuses local PTC and workflow engines for sandbox sessions", async (t) => {
  const { ctx, agent } = await fixture(t);
  ctx.provide("ptcRuntime", { language: "typescript" });
  for (const name of ["run_code", "workflow"]) {
    await assert.rejects(
      async () =>
        ctx.waterfall(
          "tools/execute",
          { name, agent: agent("missing-ptc") },
          async () => assert.fail("must not fall back to local tools"),
        ),
      /需要启用 @best-sandbox\/dsh\/ptc/,
    );
  }
});

test("native agent/created preserves local routing for forked, side and subagent sessions while keeping sandbox sessions confined", async (t) => {
  const directory = await mkdtemp(join(tmpdir(), "bs-fork-route-"));
  const ctx = new Context();
  t.after(async () => {
    await ctx.fiber.dispose();
    await rm(directory, { recursive: true, force: true });
  });
  await ctx.plugin(Registry);
  ctx.provide("remoteAccess", { decide: () => ({ kind: "allow" }) });
  const gateway = new Gateway(ctx, {});
  ctx.provide("sessionProjections", {
    register: ({ key }) => ({
      stateOf: (session) =>
        key === "workingDirectoryHost"
          ? session.selected
          : key === "toolExecHost"
            ? { cwds: {}, worktreeUsed: false }
            : key === "sandboxMode"
              ? (session.mode ?? null)
              : key === "workingDirectory"
                ? directory
                : undefined,
    }),
  });
  await ctx.plugin(Policy, {
    mode: "workspace-write",
    workspaceRoot: directory,
  });
  await ctx.plugin(Prompt);
  await ctx.plugin(Tools);
  const sources = new Set();
  ctx.tools.setRoot({
    include(s) {
      sources.add(s);
      return () => sources.delete(s);
    },
    get(...args) {
      for (const s of sources) {
        const tool = s.get(...args);
        if (tool) return tool;
      }
    },
    getAll(...args) {
      return [...sources].flatMap((s) => [...s.getAll(...args)]);
    },
  });
  const { default: ExecHosts } = await import("@deepseek-ai/dsh-exec-host");
  new ExecHosts(ctx, {
    maxFrameBytes: 1048576,
    maxMessageBytes: 16777216,
    maxPending: 8,
    cancelGraceMs: 5000,
    killGraceMs: 1000,
    connectTimeoutMs: 8000,
  });
  ctx.provide("fs", {});
  await ctx.plugin(WorkingDirectory, { defaultDirectory: directory });
  await ctx.plugin(await import("@deepseek-ai/dsh-tool-exec-host"), {
    style: "switch",
    allowHostSwitch: false,
  });
  await ctx.plugin(plugin, {
    directory,
    allowLocalHost: true,
    presets: { alt: serialize({ backend: { type: "local" } }) },
  });
  const rpc = async (payload) =>
    JSON.parse(
      await gateway.invoke({
        namespace: "bestSandbox",
        method: "control",
        args: { payload: JSON.stringify({ scope: "global", ...payload }) },
        peer: { id: "owner", ctx, principal: { kind: "owner" }, signal },
      }),
    );
  const info = async (id) =>
    (await rpc({ scope: "session:" + id, op: "workspace/info" })).value;
  const denied = new Map();
  const makeAgent = (id, header = {}, events = [], selected) => ({
    id,
    ctx: {
      get: (key) =>
        key === "tools"
          ? {
              restrict: ({ deny }) => {
                denied.set(id, deny);
                return () => {};
              },
            }
          : undefined,
    },
    session: {
      id,
      mode: "workspace-write",
      selected,
      header: { cwd: directory, ...header },
      seq: events.length,
      readEvents: async (from, to) => events.slice(from, to),
    },
  });
  const create = async (id, header, events, selected) => {
    const a = makeAgent(id, header, events, selected);
    await ctx.parallel("agent/created", { agent: a });
    return a;
  };
  const checkpoint = (id, preset) => ({
    type: "plugin:best-sandbox/checkpoint",
    ignorable: true,
    data: { id, version: "a".repeat(64), ...(preset ? { preset } : {}) },
  });

  // Local parent -> ordinary fork, side conversation, and subagent all stay local.
  await create("local-parent");
  const freshLocal = await info("local-parent");
  assert.equal(freshLocal.local, true);
  assert.equal(freshLocal.started, false);

  await create("resumed-local", {}, [{ type: "turn/start", data: { turn: 1 } }]);
  const resumedLocal = await info("resumed-local");
  assert.equal(resumedLocal.local, true);
  assert.equal(resumedLocal.started, true);

  await create("local-fork", { isSeeded: true });
  const forkedLocal = await info("local-fork");
  assert.equal(forkedLocal.local, true);
  assert.equal(forkedLocal.started, true);
  assert.deepEqual(denied.get("local-fork"), ["sandbox_manager"]);

  await create("local-side", {
    isSeeded: true,
    origin: "side",
    parentSession: "local-parent",
  });
  assert.equal((await info("local-side")).local, true);
  assert.deepEqual(denied.get("local-side"), ["sandbox_manager"]);

  await create("local-subagent", {
    origin: "subagent",
    parentSession: "local-parent",
  });
  assert.equal((await info("local-subagent")).local, true);
  assert.deepEqual(denied.get("local-subagent"), ["sandbox_manager"]);

  // Sandbox fork with toolExecHosts selection (e.g. external mount, no checkpoint) stays in sandbox.
  await create(
    "sandbox-fork-selected",
    { isSeeded: true },
    [],
    { id: "best-1234", cwd: "/tmp/view/workspace" },
  );
  assert.equal((await info("sandbox-fork-selected")).local, false);
  assert.deepEqual(denied.get("sandbox-fork-selected"), [
    "plugin_manager",
    "validate_dsh_ui",
  ]);

  // Sandbox fork with checkpoint restores sandbox mode and preset.
  await create(
    "sandbox-fork-checkpoint",
    { isSeeded: true },
    [checkpoint("sandbox-origin", "alt")],
  );
  const cpInfo = await info("sandbox-fork-checkpoint");
  assert.equal(cpInfo.local, false);
  assert.equal(cpInfo.preset, "alt");

  // Session that explicitly switched back to local after an earlier sandbox checkpoint stays local.
  await create("switched-back-local", { isSeeded: true }, [
    checkpoint("old-sandbox", "alt"),
    { type: "workspace-root/change", data: { cwd: directory } },
  ]);
  assert.equal((await info("switched-back-local")).local, true);

  // Session that switched to local and then back to sandbox still inherits the earlier checkpoint.
  await create(
    "switched-back-sandbox",
    { isSeeded: true },
    [
      checkpoint("old-sandbox", "alt"),
      { type: "workspace-root/change", data: { cwd: directory } },
      {
        type: "workspace-root/change",
        data: { cwd: directory, host: { id: "best-1234", cwd: "/tmp/view" } },
      },
    ],
    { id: "best-1234", cwd: "/tmp/view" },
  );
  const backSandbox = await info("switched-back-sandbox");
  assert.equal(backSandbox.local, false);
  assert.equal(backSandbox.preset, "alt");

  // Live sandbox parent -> side conversation and subagent stay in sandbox.
  await create("sandbox-side", {
    isSeeded: true,
    origin: "side",
    parentSession: "sandbox-fork-selected",
  });
  assert.equal((await info("sandbox-side")).local, false);

  await create("sandbox-subagent", {
    origin: "subagent",
    parentSession: "sandbox-fork-selected",
  });
  assert.equal((await info("sandbox-subagent")).local, false);

  // Switching global default to sandbox does not move already-forked local sessions,
  // while new forked sessions and subagents follow sandbox default.
  const { value: current } = await rpc({ op: "load" });
  const saved = await rpc({
    op: "save",
    revision: current.revision,
    text: serialize({
      routing: { default_host: "sandbox", show_switcher: true },
    }),
  });
  assert.ok(saved.value, saved.error);
  assert.equal((await info("local-fork")).local, true);

  await create("fork-under-sandbox-default", { isSeeded: true });
  assert.equal((await info("fork-under-sandbox-default")).local, false);

  await create("subagent-under-sandbox-default", {
    origin: "subagent",
    parentSession: "local-parent",
  });
  assert.equal((await info("subagent-under-sandbox-default")).local, false);
});

test("EnvironmentPicker hides switcher after session starts or when switching is unavailable", () => {
  const Menu = (props) => ({ kind: "Menu", props });
  const IconHubOutlineRegular = () => "hub";
  const IconChevronDownOutlineRegular = () => "chevron";
  const ui = createClient({
    Menu,
    IconHubOutlineRegular,
    IconChevronDownOutlineRegular,
  });
  const base = {
    presets: [],
    localAllowed: true,
    showSwitcher: true,
    registered: true,
    locked: false,
    started: false,
    local: false,
    active: false,
  };
  const render = (info) =>
    ui.EnvironmentPicker({
      info,
      current: info.local ? "DSH 本机" : "默认沙盒",
      busy: false,
      menu: false,
      onClose: () => {},
      onSelect: () => {},
      onToggle: () => {},
    });

  // Switchable: renders Menu dropdown with button anchor and chevron.
  assert.equal(ui.canSwitchEnvironment(base), true);
  const switchable = render(base);
  assert.equal(switchable.type, Menu);
  assert.equal(switchable.props.anchor.type, "button");
  assert.equal(switchable.props.anchor.props["aria-haspopup"], "menu");
  assert.equal(
    switchable.props.anchor.props.children.some(
      (c) => c?.type === IconChevronDownOutlineRegular,
    ),
    true,
  );

  // Started session: hides dropdown completely.
  const started = { ...base, started: true };
  assert.equal(ui.canSwitchEnvironment(started), false);
  assert.equal(render(started), null);

  // Locked (running / terminal / shared session): hides dropdown completely.
  const locked = { ...base, locked: true };
  assert.equal(ui.canSwitchEnvironment(locked), false);
  assert.equal(render(locked), null);

  // Only one environment option (no presets & localAllowed=false): hides dropdown completely.
  const singleChoice = { ...base, localAllowed: false, presets: [] };
  assert.equal(ui.canSwitchEnvironment(singleChoice), false);
  assert.equal(render(singleChoice), null);

  // Multiple choices via presets without localAllowed: still switchable.
  const presetSwitchable = { ...base, localAllowed: false, presets: ["dev"] };
  assert.equal(ui.canSwitchEnvironment(presetSwitchable), true);
  assert.equal(render(presetSwitchable).type, Menu);

  // Switcher hidden: renders nothing.
  assert.equal(render({ ...base, showSwitcher: false }), null);
});

test("plugin load adopts already-live blank and started agents from ctx.agents", async (t) => {
  const directory = await mkdtemp(join(tmpdir(), "bs-dsh-adopt-"));
  const ctx = new Context();
  t.after(async () => {
    await ctx.fiber.dispose();
    await rm(directory, { recursive: true, force: true });
  });
  await writeFile(
    join(directory, "global.toml"),
    serialize({ routing: { default_host: "local", show_switcher: true } }),
  );
  await ctx.plugin(Registry);
  ctx.provide("remoteAccess", { decide: () => ({ kind: "allow" }) });
  const gateway = new Gateway(ctx, {});
  ctx.provide("sessionProjections", {
    register: ({ key }) => ({
      stateOf: (session) =>
        key === "workingDirectoryHost"
          ? session.selected
          : key === "toolExecHost"
            ? { cwds: {}, worktreeUsed: false }
            : key === "sandboxMode"
              ? (session.mode ?? null)
              : key === "workingDirectory"
                ? directory
                : undefined,
    }),
  });
  await ctx.plugin(Policy, {
    mode: "workspace-write",
    workspaceRoot: directory,
  });
  await ctx.plugin(Prompt);
  await ctx.plugin(Tools);
  const sources = new Set();
  ctx.tools.setRoot({
    include(s) {
      sources.add(s);
      return () => sources.delete(s);
    },
    get(...args) {
      for (const s of sources) {
        const tool = s.get(...args);
        if (tool) return tool;
      }
    },
    getAll(...args) {
      return [...sources].flatMap((s) => [...s.getAll(...args)]);
    },
  });
  const { default: ExecHosts } = await import("@deepseek-ai/dsh-exec-host");
  new ExecHosts(ctx, {
    maxFrameBytes: 1048576,
    maxMessageBytes: 16777216,
    maxPending: 8,
    cancelGraceMs: 5000,
    killGraceMs: 1000,
    connectTimeoutMs: 8000,
  });
  ctx.provide("fs", {});
  await ctx.plugin(WorkingDirectory, { defaultDirectory: directory });
  await ctx.plugin(await import("@deepseek-ai/dsh-tool-exec-host"), {
    style: "switch",
    allowHostSwitch: false,
  });

  const denied = new Map();
  const liveAgents = new Map();
  const makeAgent = (id, header = {}, events = [], selected) => {
    const a = {
      id,
      ctx: {
        get: (key) =>
          key === "tools"
            ? {
                restrict: ({ deny }) => {
                  denied.set(id, deny);
                  return () => {};
                },
              }
            : undefined,
      },
      session: {
        id,
        mode: "workspace-write",
        selected,
        header: { cwd: directory, ...header },
        seq: events.length,
        readEvents: async (from, to) => events.slice(from, to),
      },
    };
    liveAgents.set(id, a);
    return a;
  };
  const checkpoint = (id, preset) => ({
    type: "plugin:best-sandbox/checkpoint",
    ignorable: true,
    data: { id, version: "b".repeat(64), ...(preset ? { preset } : {}) },
  });

  // Agents already live before plugin loads (simulating plugin hot-reload with a reused blank session).
  makeAgent("live-blank", {}, [
    { type: "sandbox/mode", data: { mode: "danger-full-access" } },
    { type: "approval/policy", data: { mode: "never" } },
  ]);
  makeAgent("live-started-local", {}, [{ type: "turn/start", data: { turn: 1 } }]);
  makeAgent(
    "live-sandbox-parent",
    {},
    [checkpoint("live-sandbox-parent", "alt"), { type: "turn/start", data: { turn: 1 } }],
  );
  makeAgent("live-sandbox-child", {
    origin: "subagent",
    parentSession: "live-sandbox-parent",
  });
  ctx.provide("agents", {
    list: () => [...liveAgents.values()],
    get: (id) => liveAgents.get(id),
  });

  await ctx.plugin(plugin, {
    directory,
    allowLocalHost: true,
    presets: { alt: serialize({ backend: { type: "local" } }) },
  });

  const rpc = async (payload) =>
    JSON.parse(
      await gateway.invoke({
        namespace: "bestSandbox",
        method: "control",
        args: { payload: JSON.stringify({ scope: "global", ...payload }) },
        peer: { id: "owner", ctx, principal: { kind: "owner" }, signal },
      }),
    );
  const info = async (id) =>
    (await rpc({ scope: "session:" + id, op: "workspace/info" })).value;

  // Reused blank session is immediately registered, unstarted, and switchable.
  const blankInfo = await info("live-blank");
  assert.equal(blankInfo.registered, true);
  assert.equal(blankInfo.started, false);
  assert.equal(blankInfo.local, true);
  assert.equal(blankInfo.showSwitcher, true);
  assert.equal(clientPlugin.canSwitchEnvironment(blankInfo), true);
  assert.deepEqual(denied.get("live-blank"), ["sandbox_manager"]);

  // Switching the adopted blank session to sandbox works right away.
  const switched = await rpc({
    scope: "session:live-blank",
    op: "workspace/route",
    text: "sandbox",
  });
  assert.equal(switched.value.local, false);
  assert.equal(switched.value.registered, true);
  assert.deepEqual(denied.get("live-blank"), ["plugin_manager", "validate_dsh_ui"]);

  // Started local session stays local and hides the switcher.
  const startedInfo = await info("live-started-local");
  assert.equal(startedInfo.registered, true);
  assert.equal(startedInfo.started, true);
  assert.equal(startedInfo.local, true);
  assert.equal(clientPlugin.canSwitchEnvironment(startedInfo), false);

  // Existing sandbox session and its subagent keep sandbox mode and preset.
  const sandboxInfo = await info("live-sandbox-parent");
  assert.equal(sandboxInfo.registered, true);
  assert.equal(sandboxInfo.started, true);
  assert.equal(sandboxInfo.local, false);
  assert.equal(sandboxInfo.preset, "alt");

  const childInfo = await info("live-sandbox-child");
  assert.equal(childInfo.registered, true);
  assert.equal(childInfo.started, true);
  assert.equal(childInfo.local, false);
});

test("attaches sibling bestMemorySandboxMount as read-only /memory without shadowing explicit mounts", async (t) => {
  const { ctx, host, ensure, rpc, bash } = await fixture(t);
  const enc = new TextEncoder();
  const nl = String.fromCharCode(10);
  let withdrawn = false;
  const seenTargets = [];

  // Simulate @best-memory/dsh providing the cross-bundle bridge service on Cordis
  ctx.provide("bestMemorySandboxMount", {
    mountPath: "/memory",
    async openMount(target) {
      seenTargets.push(target);
      return {
        async listDir(path) {
          if (!path) {
            return [
              { name: "sources", type: "directory" },
              { name: "index.md", type: "file" },
            ];
          }
          if (path === "sources") {
            return withdrawn
              ? [{ name: "index.md", type: "file" }]
              : [
                  { name: "note.md", type: "file" },
                  { name: "index.md", type: "file" },
                ];
          }
          const err = new Error("Not found");
          err.code = "ENOENT";
          throw err;
        },
        async read(path, maxBytes) {
          const map = {
            "index.md": ["# Memory", "", "- [sources](./sources)", ""].join(nl),
            "sources/index.md": ["# sources", "", "- [note.md](./note.md)", ""].join(nl),
            ...(withdrawn ? {} : { "sources/note.md": "Release uses pnpm test" + nl }),
          };
          if (!Object.hasOwn(map, path)) {
            const err = new Error("Not found");
            err.code = "ENOENT";
            throw err;
          }
          const bytes = enc.encode(map[path]);
          if (bytes.length > maxBytes) throw Error("File exceeds limit");
          return bytes;
        },
      };
    },
  });

  // Real Bash and ctx.fs can read /memory, and writes are denied even in danger-full-access
  const out = await bash(
    "mem-sess",
    'cat "$BEST_SANDBOX_ROOT/memory/sources/note.md"',
    "danger-full-access",
  );
  assert.equal(out.exitCode, 0);
  assert.equal(out.stdout.text, "Release uses pnpm test" + nl);
  assert.equal(seenTargets[0]?.session, "mem-sess");

  ensure("mem-sess", "danger-full-access");
  await host.withSession("mem-sess", async (w) => {
    assert.match(await w.session.vfs.readFile("/memory/index.md"), /# Memory/);
    await assert.rejects(
      w.session.vfs.writeFile("/memory/hack.md", "forbidden"),
      /denied|read-only|只读|禁止|writable/i,
    );
  });

  // Workspace panel can browse and preview /memory even while a shell command is running
  const ac = new AbortController();
  const running = host
    .withSession("mem-sess", (w) =>
      w.session.bash("sleep 10", { signal: ac.signal }),
    )
    .catch(() => {});
  try {
    const listedDuringRun = await rpc({
      scope: "session:mem-sess",
      op: "workspace/list",
      id: "/memory",
    });
    assert.ok(!listedDuringRun.error, listedDuringRun.error);
    assert.ok(listedDuringRun.value.entries.some((e) => e.name === "index.md"));
    const previewDuringRun = await rpc({
      scope: "session:mem-sess",
      op: "workspace/download",
      id: "/memory/index.md",
      text: "0",
    });
    assert.ok(!previewDuringRun.error, previewDuringRun.error);
    assert.match(atob(previewDuringRun.value.data), /# Memory/);
    const internalDenied = await rpc({
      scope: "session:mem-sess",
      op: "workspace/download",
      id: "/dsh-runtime/guest.mjs",
      text: "0",
    });
    assert.match(internalDenied.error, /无权|不存在/);
  } finally {
    ac.abort();
    await running;
  }

  // Instance volume inventory reports /memory as BestMemory read-only
  const route = ctx.get("bestSandboxSessionRoute");
  assert.ok(route, "expected bestSandboxSessionRoute Cordis service");
  assert.equal(await route.isSandboxed("mem-sess"), true);
  assert.equal(await route.isSandboxed("unknown-local-sess"), false);
  const { value: live } = await rpc({ op: "load" });
  const memVol = live.instances[0].volumes.find((v) => v.path === "/memory");
  assert.deepEqual(memVol, {
    path: "/memory",
    type: "BestMemory",
    mode: "sync",
    access: "只读",
  });

  // Live withdrawal is immediately reflected on subsequent reads
  withdrawn = true;
  const after = await bash(
    "mem-sess",
    'ls "$BEST_SANDBOX_ROOT/memory/sources"',
    "danger-full-access",
  );
  assert.equal(after.exitCode, 0);
  assert.equal(after.stdout.text.trim(), "index.md");

  // Explicit /memory mount takes precedence without conflict
  const { MemoryVolume } = await import("best-vfs");
  const second = await fixture(t, () => ({
    mounts: () => ({
      "/memory": new MemoryVolume({ "custom.txt": "owner-custom" }),
    }),
  }));
  let openedWhenTaken = false;
  second.ctx.provide("bestMemorySandboxMount", {
    mountPath: "/memory",
    async openMount() {
      openedWhenTaken = true;
      return null;
    },
  });
  const customOut = await second.bash(
    "mem-sess-2",
    'cat "$BEST_SANDBOX_ROOT/memory/custom.txt"',
  );
  assert.equal(customOut.exitCode, 0);
  assert.equal(customOut.stdout.text, "owner-custom");
  assert.equal(openedWhenTaken, false);
});
