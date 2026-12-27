import test from "node:test";
import { MemoryVolume, VolumeCapabilities } from "best-sandbox";
import assert from "node:assert/strict";
import { mkdtemp, rm, writeFile, readFile, realpath } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { Context } from "@deepseek-ai/cordis";
import Workflow from "@deepseek-ai/dsh-workflow-ptc";
import { SandboxHost, SandboxShell, SandboxFiles } from "../dist/index.js";
import { workspaceAction } from "../dist/artifacts.js";
import Ptc from "../dist/ptc.js";
const native =
  process.platform === "darwin" || process.env.BEST_TEST_NATIVE === "1";
const cases = [
  ["function-body", { executionMode: "per-call" }, false],
  ["repl", { executionMode: "persistent-in-memory", replScoped: false }, true],
  [
    "scoped-repl",
    { executionMode: "persistent-in-memory", replScoped: true },
    true,
  ],
  ["script", { executionMode: "vm-script", scriptPersistence: false }, false],
  ["script", { executionMode: "vm-script", scriptPersistence: true }, true],
];
async function setup(t, config = {}, mode = "native", docker = false, mounts) {
  const directory = await realpath(await mkdtemp(join(tmpdir(), "bs-ptc-")));
  const ctx = new Context();
  const policy = {
    sessionId: "ptc",
    workspaceRoot: directory,
    mode: "workspace-write",
  };
  const host = new SandboxHost({
    directory,
    mode,
    mounts,
    ptc: true,
    allowBackendManagement: true,
    allowLocalHost: false,
  });
  t.after(async () => {
    try {
      await ctx.fiber.dispose();
    } finally {
      await host.close();
      await rm(directory, { recursive: true, force: true });
    }
  });
  await writeFile(join(directory, "only-on-host"), "private");
  ctx.provide("bestSandbox", { host });
  ctx.provide("sandboxPolicy", {
    defaultMode: policy.mode,
    resolve: () => policy,
  });
  ctx.provide("subagents", { getProvider: () => ({}) });
  ctx.provide("workingDirectory", { ensure: async () => directory });
  if (mode === "provider") {
    new SandboxShell(ctx, host, policy.mode);
    new SandboxFiles(ctx, host, policy.mode);
  }
  host.attach(policy);
  if (docker) {
    const load = await host.request({ scope: "global", op: "load" });
    await host.request({
      scope: "global",
      op: "save-backend",
      id: "docker",
      text: JSON.stringify({ settings: { image: "node:24-bookworm-slim" } }),
      revision: load.management.connections.revision,
    });
    await host.request({
      scope: "global",
      op: "save",
      text: [
        "[sandbox]",
        'cwd="/"',
        "[sandbox.backend]",
        'type="docker"',
        "[sandbox.mounts.workspace]",
        'type="session"',
        "writable=true",
      ].join(String.fromCharCode(10)),
      revision: load.revision,
    });
  }
  const ptc = new Ptc(
    ctx,
    Ptc.Config({ timeoutMs: 5000, graceMs: 600, ...config }),
  );
  const owner = {};
  const run = (program, opts = {}) =>
    ptc.run(ptc.resolve({ program, stateOwner: owner, bindings: [], ...opts }));
  const ok = async (...args) => {
    const result = await run(...args);
    assert.equal(result.error, undefined, JSON.stringify(result.error));
    return result.output.map((o) => o.text).join("");
  };
  return { host, ctx, ptc, policy, run, ok, owner, directory };
}

for (const docker of [false, true])
  for (const [format, config, retains] of cases) {
    test(
      `PTC ${docker ? "Docker" : "native"} ${format} retained=${retains} + Workflow`,
      {
        skip: docker ? !process.env.BEST_TEST_DSH_DOCKER : !native,
        timeout: 25000,
      },
      async (t) => {
        const { host, ctx, ptc, policy, ok, owner, directory } = await setup(
          t,
          config,
          "native",
          docker,
        );
        assert.equal(ptc.programFormat, format);
        const a = await ok(
          `const count:number=37; const fs=await import("node:fs");inspect([fs.existsSync("only-on-host"),fs.existsSync("workspace"),process.cwd(),await tools.plus(8)]);fs.writeFileSync("workspace/inside","guest");`,
          {
            bindings: [
              { global: "tools", functions: { plus: async (n) => n + 1 } },
            ],
          },
        );
        assert.match(a, /false/);
        assert.match(a, /true/);
        assert.match(a, /9/);
        assert.ok(!a.includes(directory));
        assert.match(
          await ok("inspect(typeof count)"),
          retains ? /number/ : /undefined/,
        );
        assert.match(
          await ok("inspect(typeof count)", { stateOwner: {} }),
          /undefined/,
        );
        const workflow = new Workflow(ctx, Workflow.Config({}));
        const result = await workflow.start({
          parent: { session: { id: policy.sessionId } },
          meta: { name: "check", description: "PTC execution" },
          args: { value: 7 },
          script:
            'log("testing");return await parallel([async()=>args.value,async()=>9])',
        }).result;
        assert.equal(result.stopReason, "completed", result.error);
        assert.deepEqual(result.value, [7, 9]);
        const point = await host.checkpoint("ptc", "1");
        assert.ok(point);
        if (retains) {
          assert.match(await ok("inspect(count)"), /37/);
          const list = await workspaceAction(host, {
            scope: "session:ptc",
            op: "workspace/list",
            id: "/workspace",
          });
          assert.ok(list.entries.some((e) => e.name === "inside"));
          assert.equal(list.points[0].version, point);
        }
        await ptc.release(owner);
        await host.release("session:ptc");
        const contents = await host.withSession("ptc", (w) =>
          w.session.vfs.readFile("/workspace/inside"),
        );
        assert.equal(contents, "guest");
        await assert.rejects(readFile(join(directory, "inside")), /ENOENT/);
      },
    );
  }

test(
  "PTC Provider callbacks see direct changes in either direction, nested Bash does not block",
  { skip: !native, timeout: 15000 },
  async (t) => {
    const { host, ctx, ok, policy } = await setup(t, {}, "provider");
    const output = await ok(
      `const fs=await import("node:fs");fs.writeFileSync("workspace/from-ptc","ONE");inspect(await tools.exchange({}));inspect(fs.readFileSync("workspace/from-shell","utf8"))`,
      {
        bindings: [
          {
            global: "tools",
            functions: {
              exchange: async () =>
                host.run(policy, async () => {
                  const content = await ctx.fs.readText(
                    await ctx.fs.resolve("workspace/from-ptc"),
                  );
                  await ctx.fs.writeText(
                    await ctx.fs.resolve("workspace/from-host"),
                    "TWO",
                  );
                  const command = await ctx.shell.execute(
                    ctx.shell.resolve({
                      command:
                        "cat workspace/from-host > workspace/from-shell && cat workspace/from-ptc",
                    }),
                  );
                  const r = await command.result();
                  return [content, r.stdout.text];
                }),
            },
          },
        ],
      },
    );
    assert.match(output, /ONE/);
    assert.match(output, /TWO/);
  },
);
test(
  "PTC respects owner isolation, configured API restrictions, termination and missing policy",
  { skip: !native, timeout: 18000 },
  async (t) => {
    const { run, ok, ptc, policy, host } = await setup(t, {
      disableNodeApi: true,
      stopGraceMs: 100,
    });
    assert.match(await ok("inspect(typeof process)"), /undefined/);
    await assert.rejects(
      ptc.run({ program: "", bindings: [], cwd: "/", timeoutMs: 1000 }),
      /会话/,
    );
    await assert.rejects(
      run("inspect(1)", { sandboxPolicy: { ...policy, sessionId: "unknown" } }),
      /尚未注册/,
    );
    const timeout = await run("while(true){}", { timeoutMs: 300 });
    assert.match(timeout.error.kind, /timeout/);
    const controller = new AbortController();
    const active = run("while(true){}", {
      signal: controller.signal,
      stateOwner: undefined,
    });
    const timer = setTimeout(() => controller.abort(), 250);
    assert.equal((await active).error.kind, "abort");
    clearTimeout(timer);
    assert.match(await ok("inspect(123)"), /123/);
    await host.release("session:ptc");
    assert.match(await ok("inspect(321)"), /321/);
  },
);

test(
  "permission changes reset retained PTC state and preserve the last complete guest checkpoint on revocation",
  { skip: !native, timeout: 15000 },
  async (t) => {
    const { host, policy, ok, run } = await setup(t, {
      executionMode: "persistent-in-memory",
      replScoped: true,
    });
    await ok(
      'const x = 17; (await import("node:fs")).writeFileSync("workspace/saved","first")',
    );
    const full = { ...policy, mode: "danger-full-access" };
    host.setMode("ptc", full.mode);
    const answer = await ok(
      'inspect(typeof x); const fs=await import("node:fs"); inspect(fs.readFileSync("workspace/saved","utf8")); fs.writeFileSync("workspace/saved","checkpoint")',
      { sandboxPolicy: full },
    );
    assert.match(answer, /undefined/);
    assert.match(answer, /first/);
    await host.checkpoint("ptc", "second");
    const w = await host.live("ptc");
    const task = run(
      'fs.writeFileSync("workspace/saved","unfinished"); await new Promise(r=>setTimeout(r,10000))',
      { sandboxPolicy: full },
    );
    const outcome = task.catch(() => ({ error: true }));
    for (let n = 0; n < 100 && !w.busy; n++)
      await new Promise((resolve) => setTimeout(resolve, 5));
    assert.ok(w.busy);
    host.setMode("ptc", "read-only");
    await host.ready("ptc");
    assert.ok((await outcome).error);
    assert.equal(
      await host.withSession("ptc", (w) =>
        w.session.vfs.readFile("/workspace/saved"),
      ),
      "checkpoint",
    );
    const next = await ok("inspect(typeof fs)", {
      sandboxPolicy: { ...policy, mode: "read-only" },
    });
    assert.match(next, /undefined/);
  },
);
test(
  "PTC preserves read-only sessions even with a more permissive tool request",
  { skip: !native, timeout: 15000 },
  async (t) => {
    const { host, ok, policy, run, owner } = await setup(t);
    const ro = { ...policy, mode: "read-only", sessionId: "ro" };
    host.attach(ro);
    const result = await ok(
      'const fs=await import("node:fs");try {fs.writeFileSync("must-not-exist","x")} catch (e){ inspect(e.code) }inspect(fs.existsSync("must-not-exist"))',
      {
        stateOwner: undefined,
        sandboxPolicy: { ...ro, mode: "danger-full-access" },
      },
    );
    assert.match(result, /EACCES|EPERM|EROFS/);
    assert.match(result, /false/);
    await ok("inspect(1)");
    await assert.rejects(
      run("inspect(2)", { stateOwner: owner, sandboxPolicy: ro }),
      /跨会话/,
    );
    await host.release("session:ro");
  },
);

test("Provider cannot launch PTC without opting into a guest runtime", async () => {
  const host = new SandboxHost({ mode: "provider" });
  try {
    assert.throws(() => host.guest({}), /显式启用 ptc/);
  } finally {
    await host.close();
  }
});

for (const cwd of ["/code", "/"])
  test(
    "PTC uses the selected guest directory " + cwd,
    { skip: !native, timeout: 15000 },
    async (t) => {
      const code = new MemoryVolume(
        { input: "hello" },
        { capabilities: VolumeCapabilities.readWrite() },
      );
      const { host, ok, owner, ptc } = await setup(
        t,
        {},
        "provider",
        false,
        () => ({ "/code": code }),
      );
      const scope = "global";
      const { revision } = await host.request({ scope, op: "load" });
      await host.request({
        scope,
        op: "save",
        revision,
        text: `[sandbox]\ncwd="${cwd}"`,
      });
      const path = cwd === "/code" ? "input" : "code/input";
      assert.match(
        await ok(
          `const fs=await import("node:fs");inspect([process.cwd(),fs.readFileSync("${path}","utf8")]);`,
        ),
        /hello/,
      );
      if (cwd === "/code")
        await ok(
          'const f=await import("node:fs");f.writeFileSync("out","changed");inspect("done")',
        );
      await ptc.release(owner);
      assert.equal(await host.checkpoint("ptc"), undefined);
      if (cwd === "/code")
        assert.equal(Buffer.from(await code.read("out")).toString(), "changed");
    },
  );
