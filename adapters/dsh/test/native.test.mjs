import { z } from "zod";
import test from "node:test";
import assert from "node:assert/strict";
import { Context } from "@deepseek-ai/cordis";
import ExecHosts from "@deepseek-ai/dsh-exec-host";
import { SandboxHost } from "../dist/host.js";
import { transport } from "../dist/exec-host.js";
import { mkdtemp, writeFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";

test(
  "real DSH exec-host daemon over isolated stdio commits the workspace on EOF",
  {
    skip: process.platform !== "darwin" && process.env.BEST_TEST_NATIVE !== "1",
    timeout: 30000,
  },
  async (t) => {
    const ctx = new Context();
    const directory = await mkdtemp(join(tmpdir(), "bs-native-"));
    const base = join(directory, "grants.toml");
    await writeFile(
      base,
      "[backend.macos]\nruntime_paths = [" +
        JSON.stringify(process.execPath) +
        "]\n",
    );
    const options = { directory, base, mode: "native" };
    const host = new SandboxHost(options);
    t.after(async () => {
      try {
        await host.close();
      } finally {
        await ctx.fiber.dispose();
        await rm(directory, { recursive: true, force: true });
      }
    });
    host.attach({
      sessionId: "one",
      workspaceRoot: directory,
      mode: "workspace-write",
    });
    const registry = new ExecHosts(ctx, {
      maxFrameBytes: 1048576,
      maxMessageBytes: 16777216,
      maxPending: 8,
      cancelGraceMs: 5000,
      killGraceMs: 1000,
      connectTimeoutMs: 8000,
    });
    const handle = registry.handle("best-1");
    const off = registry.register(
      { handle, displayName: "Sandbox" },
      transport(host, "one", options),
    );
    const signal = AbortSignal.timeout(10000);
    const facts = await registry.capabilities(handle, { signal });
    assert.ok(facts.cwd.endsWith("/workspace"));
    const run = registry.define(
      async (arg, env) => {
        await env.fs.writeFile(env.path.join(env.cwd, "hello"), arg);
        return env.fs.readFile(env.path.join(env.cwd, "hello"), "utf8");
      },
      { result: z.string() },
    );
    assert.equal(await run(handle, "ok", { signal }), "ok");
    await host.checkpoint("one");
    // Keep the same registry handle across turns, but open a fresh execution view.
    const read = registry.define(
      async (_, env) =>
        env.fs.readFile(env.path.join(env.cwd, "hello"), "utf8"),
      { result: z.string() },
    );
    assert.equal(await read(handle, "", { signal }), "ok");
    await host.checkpoint("one");
    off();
    await host.disposeSession("one");
    host.attach({
      sessionId: "one",
      workspaceRoot: directory,
      mode: "workspace-write",
    });
    assert.equal(
      await host.withSession("one", (w) =>
        w.session.vfs.readFile("/workspace/hello"),
      ),
      "ok",
    );
  },
);
import { terminalBackend } from "../dist/terminal.js";
test(
  "guest PTY writes via bash in the Docker sandbox",
  { skip: !process.env.BEST_TEST_DOCKER, timeout: 30000 },
  async (t) => {
    const directory = await mkdtemp(join(tmpdir(), "bs-pty-"));
    const base = join(directory, "base.toml");
    await writeFile(base, '[backend.docker]\nimage="python:3.12-slim"\n');
    const host = new SandboxHost({
      base,
      directory,
      presets: {
        test: '[backend]\ntype="docker"\n[backend.docker]\nimage="python:3.12-slim"',
      },
    });
    t.after(async () => {
      try {
        await host.close();
      } finally {
        await rm(directory, { recursive: true, force: true });
      }
    });
    host.attach({
      sessionId: "one",
      workspaceRoot: directory,
      mode: "workspace-write",
    });
    host.select("one", "test");
    const p = await terminalBackend(host).spawn({
      owner: { session: { id: "one" } },
    });
    try {
      await p.startSend({ text: "test -t 0 && echo yes > check", submit: true })
        .done;
    } finally {
      await p.close();
    }
    assert.equal(
      await host.withSession("one", (w) =>
        w.session.vfs.readFile("/workspace/check"),
      ),
      "yes\n",
    );
  },
);
