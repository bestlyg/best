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
      "[sandbox.backend.macos]\nruntime_paths = [" +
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
      transport(host, "one"),
    );
    const signal = AbortSignal.timeout(10000);
    const facts = await registry.capabilities(handle, { signal });
    assert.ok(facts.cwd.endsWith("/view") || facts.cwd === "/");
    const run = registry.define(
      async (arg, env) => {
        await env.fs.writeFile(
          env.path.join(env.cwd, "workspace", "hello"),
          arg,
        );
        return env.fs.readFile(
          env.path.join(env.cwd, "workspace", "hello"),
          "utf8",
        );
      },
      { result: z.string() },
    );
    assert.equal(await run(handle, "ok", { signal }), "ok");
    await host.checkpoint("one");
    // Keep the same registry handle across turns, but open a fresh execution view.
    const read = registry.define(
      async (_, env) =>
        env.fs.readFile(env.path.join(env.cwd, "workspace", "hello"), "utf8"),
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
    await writeFile(
      base,
      '[sandbox.backend.docker]\nimage="python:3.12-slim"\n',
    );
    const host = new SandboxHost({
      base,
      directory,
      presets: {
        test: '[sandbox.backend]\ntype="docker"\n[sandbox.backend.docker]\nimage="python:3.12-slim"',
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
      await p.startSend({
        text: "test -t 0 && echo yes > workspace/check",
        submit: true,
      }).done;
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

import { nativeBash } from "../dist/native-bash.js";
for (const backend of ["macos", "docker"])
  test(
    backend +
      " workspace Bash honors guest boundaries, approval delegation, cancellation and jobs",
    {
      skip:
        backend === "macos"
          ? process.platform !== "darwin"
          : !process.env.BEST_TEST_DSH_DOCKER,
      timeout: 30000,
    },
    async (t) => {
      const directory = await mkdtemp(join(tmpdir(), "bs-outer-"));
      const base = join(directory, "grants.toml");
      const image = process.env.BEST_TEST_NODE_IMAGE ?? "node:24-bookworm-slim";
      const backendToml =
        backend === "docker"
          ? "[sandbox.backend.docker]\nimage=" + JSON.stringify(image) + "\n"
          : "";
      const volume =
        '[sandbox.mounts.assets]\ntype="directory"\npath=' +
        JSON.stringify(join(directory, "assets")) +
        "\nwritable=true\n";
      const fs = await import("node:fs/promises");
      await fs.mkdir(join(directory, "assets"));
      await writeFile(join(directory, "assets", "probe"), "readonly");
      await writeFile(base, backendToml + volume);
      const host = new SandboxHost({
        directory,
        base,
        mode: "native",
        presets: {
          test: [
            "[sandbox]",
            'cwd="/workspace"',
            "[sandbox.backend]",
            'type="' + backend + '"',
            backendToml.trim(),
            "[sandbox.mounts.workspace]",
            'type="session"',
            "writable=true",
            volume.trim(),
          ]
            .filter(Boolean)
            .join(String.fromCharCode(10)),
        },
      });
      t.after(async () => {
        try {
          await host.close();
        } finally {
          await rm(directory, { recursive: true, force: true });
        }
      });
      const policy = {
        sessionId: "one",
        workspaceRoot: directory,
        mode: "workspace-write",
      };
      host.attach(policy);
      host.select("one", "test");
      const w = await host.withSession("one", (w) => w);
      const guest = await host.guest(w);
      const cwd = await guest.ready;
      const signal = AbortSignal.timeout(17000);
      const exec = {
        host: { id: "best-1", cwd },
        agent: { id: "ag", session: { id: "one" } },
        definition: { host: "bound", parameters: { run_in_background: {} } },
        signal,
        callId: "call",
        rootCallId: "call",
      };
      const caps = { cwd, sandbox: { enforcement: "none", runners: [] } };
      const services = {
        execHosts: { handle: (id) => id, capabilities: async () => caps },
        sandboxPolicy: { resolve: () => policy },
      };
      let job,
        stdout = "";
      const shell = {
        resolve: (args) => ({ timeoutMs: 5000, stdoutMaxBytes: 4096, ...args }),
      };
      const jobs = {
        start(spec) {
          job = spec.run({
            append(text) {
              stdout += text;
            },
          });
          return "job";
        },
      };
      const ctx = { get: (name) => ({ shell, jobs })[name] };
      const run = (command, args = {}, overrides = {}) =>
        nativeBash(
          ctx,
          host,
          services,
          { ...exec, arguments: { command, ...args }, ...overrides },
          async () => "DSH",
        );
      assert.equal(
        await run("exit 1", {
          sandbox_permissions: "danger-full-access",
          justification: "check",
        }),
        "DSH",
      );
      caps.sandbox.runners.push("seatbelt");
      assert.equal(await run("exit 1"), "DSH");
      caps.sandbox.runners.length = 0;
      policy.mode = "read-only";
      assert.equal(await run("exit 1"), "DSH");
      policy.mode = "workspace-write";
      await assert.rejects(run("exit 1", { workdir: "../../" }), /挂载/);
      await assert.rejects(
        run("exit 1", {}, { signal: AbortSignal.abort() }),
        /abort/i,
      );
      const denied = await run("cat " + JSON.stringify(base));
      assert.notEqual(denied.value.exitCode, 0);
      assert.equal(denied.value.stdout.text, "");
      const result = await run(
        "echo ok > saved && cat saved && cat ../assets/probe",
      );
      assert.equal(result.value.stdout.text, "ok\nreadonly");
      assert.notEqual(
        (await run("echo no > ../assets/probe")).value.exitCode,
        0,
      );
      assert.equal(
        (await run("cat ../assets/probe")).value.stdout.text,
        "readonly",
      );
      const limited = await run("printf '%05000d' 1 >&2");
      assert.equal(limited.value.stdout.truncated, false);
      assert.equal(limited.value.stderr.truncated, true);
      assert.equal(limited.value.stderr.text.length, 4096);
      assert.equal(
        (await run("sleep 2", { timeoutMs: 40 })).value.timedOut,
        true,
      );
      assert.equal(
        (await run("echo job", { run_in_background: true })).value.jobId,
        "job",
      );
      assert.equal((await job.done).status, "completed");
      assert.equal(stdout, "job\n");
      await run("sleep 5", { run_in_background: true });
      job.cancel();
      assert.equal((await job.done).status, "killed");

      // A running shell keeps its original permissions until it finishes.
      await run("sleep 0.15; printf once >> saved", {
        run_in_background: true,
      });
      host.setMode("one", "danger-full-access");
      assert.equal((await job.done).status, "completed");
      await host.ready("one");
      const full = await host.withSession("one", async (world) => world);
      assert.notEqual(full, w);
      assert.equal(full.policy.mode, "danger-full-access");
      assert.equal(
        await full.session.vfs.readFile("/workspace/saved"),
        "ok\nonce",
      );
    },
  );
