import test from "node:test";
import assert from "node:assert/strict";
import { mkdir, mkdtemp, rm, writeFile, realpath } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { setTimeout as sleep } from "node:timers/promises";
import { Context, Service } from "@deepseek-ai/cordis";
import ExecHosts from "@deepseek-ai/dsh-exec-host";
import { SandboxHost } from "../dist/host.js";
import { attachSidebarTerminals } from "../dist/sidebar-terminal.js";
import { nativeBash } from "../dist/native-bash.js";
import { workspaceAction } from "../dist/artifacts.js";

const CR = String.fromCharCode(13);
const LF = String.fromCharCode(10);
const native =
  process.platform === "darwin" || process.env.BEST_TEST_NATIVE === "1";

async function readUntil(stream, pattern, timeoutMs = 10000) {
  let buf = "";
  const deadline = Date.now() + timeoutMs;
  return await new Promise((resolve, reject) => {
    const timer = setInterval(() => {
      if (Date.now() > deadline) {
        cleanup();
        reject(
          new Error(`Timed out waiting for ${pattern}. Output so far: ${buf}`),
        );
      }
    }, 50);
    const onData = (chunk) => {
      buf += chunk.toString("utf8");
      if (pattern.test(buf)) {
        cleanup();
        resolve(buf);
      }
    };
    const onEnd = () => {
      cleanup();
      if (pattern.test(buf)) resolve(buf);
      else reject(new Error(`Stream ended before ${pattern}. Output: ${buf}`));
    };
    const cleanup = () => {
      clearInterval(timer);
      stream.off("data", onData);
      stream.off("end", onEnd);
    };
    stream.on("data", onData);
    stream.once("end", onEnd);
  });
}

// Mirrors @deepseek-ai/dsh-api-terminal-controller's execution(agent) lookup
// on agent.ctx.get('subprocess' | 'workingDirectory' | 'sandbox').
class FakeTerminalController extends Service {
  constructor(ctx) {
    super(ctx, "terminalController");
    // Simulate another plugin (such as dsh-remote) claiming host config.shell.
    this.config = {
      shell: {
        path: "/host-only/remote-terminal/remote ssh",
        name: "remote ssh",
        args: [],
      },
    };
  }
  execution(agent) {
    return {
      subprocess: agent.ctx.get("subprocess"),
      workingDirectory: agent.ctx.get("workingDirectory"),
      sandbox: agent.ctx.get("sandbox"),
    };
  }
  environment(agent, signal) {
    signal?.throwIfAborted();
    return { cwd: this.execution(agent).workingDirectory.get(agent.session) };
  }
  async shells(agent, signal) {
    const { subprocess } = this.execution(agent);
    const preferred = await subprocess.resolveExecutable(
      this.config.shell.path,
      undefined,
      signal,
    );
    const found = [preferred];
    for (const candidate of ["zsh", "bash", "fish", "pwsh", "powershell", "cmd"]) {
      try {
        const p = await subprocess.resolveExecutable(candidate, undefined, signal);
        if (!found.includes(p)) found.push(p);
      } catch (err) {
        if (err?.name !== "SubprocessExecutableNotFoundError") throw err;
      }
    }
    return found.map((path) => ({
      path,
      name: path.slice(path.lastIndexOf("/") + 1),
      args: ["-i"],
    }));
  }
  async create(agent, request, signal) {
    const { subprocess, workingDirectory } = this.execution(agent);
    const cwd = await workingDirectory.ensure(agent, signal);
    const shell = request.shellPath
      ? (await this.shells(agent, signal)).find((s) => s.path === request.shellPath)
      : {
          ...this.config.shell,
          path: await subprocess.resolveExecutable(
            this.config.shell.path,
            undefined,
            signal,
          ),
        };
    if (!shell) throw Error("Selected shell is not available");
    const handle = await subprocess.spawnTerminal({
      argv: [shell.path, ...shell.args],
      cwd,
      cols: request.cols,
      rows: request.rows,
      terminalType: "xterm-256color",
      env: { DSH_SESSION_ID: agent.id },
      shellActivity: true,
      graceMs: 1000,
      signal,
    });
    return { shell, cwd, handle };
  }
  async openForAgent(agent, request, signal) {
    const { subprocess, workingDirectory, sandbox } = this.execution(agent);
    const cwd = request.cwd ?? (await workingDirectory.ensure(agent, signal));
    const shells = await this.shells(agent, signal);
    const shell = shells[0];
    const confined =
      request.policy.mode === "danger-full-access"
        ? { argv: [shell.path, ...shell.args] }
        : await sandbox.confine([shell.path, ...shell.args], request.policy, signal);
    const handle = await subprocess.spawnTerminal({
      argv: confined.argv,
      cwd,
      cols: request.cols,
      rows: request.rows,
      terminalType: "xterm-256color",
      env: { DSH_SESSION_ID: agent.id },
      shellActivity: true,
      graceMs: 1000,
      signal,
    });
    return { shell, cwd, handle };
  }
}

test(
  "sidebar terminal connects directly to sandbox bash, supports resize/SIGINT, and allows concurrent bash tool calls",
  { skip: !native, timeout: 40000 },
  async (t) => {
    const directory = await realpath(
      await mkdtemp(join(tmpdir(), "bs-sidebar-term-")),
    );
    await writeFile(join(directory, "local-only.txt"), "host-secret");
    const assetsDir = join(directory, "assets-src");
    await mkdir(assetsDir);
    await writeFile(join(assetsDir, "hello.txt"), "from-assets");
    const base = join(directory, "grants.toml");
    const assetsToml = [
      "[sandbox.mounts.assets]",
      'type = "directory"',
      "path = " + JSON.stringify(assetsDir),
      'mode = "bind"',
      "writable = false",
    ].join(LF);
    await writeFile(base, assetsToml + LF);
    const ctx = new Context();
    const localCalls = [];
    ctx.provide("subprocess", {
      terminalEnvironment: async () => {
        localCalls.push("terminalEnvironment");
        return { platform: "posix", defaultShell: "/bin/zsh" };
      },
      resolveExecutable: async (cmd) => {
        localCalls.push("resolveExecutable:" + cmd);
        return cmd.startsWith("/") ? cmd : "/bin/" + cmd;
      },
      spawnTerminal: async (spec) => {
        localCalls.push("spawnTerminal:" + spec.cwd);
        return { pid: 1, output: null, done: Promise.resolve({ exitCode: 0, signal: null }) };
      },
    });
    ctx.provide("workingDirectory", {
      get: () => directory,
      ensure: async () => {
        localCalls.push("workingDirectory.ensure");
        return directory;
      },
    });
    ctx.provide("sandbox", {
      confine: async () => {
        throw Error("Host sandbox.confine should not be called for sandbox guest");
      },
    });
    ctx.provide("shell", {
      resolve: (spec) => ({
        command: spec.command,
        timeoutMs: spec.timeoutMs ?? 15000,
        stdoutMaxBytes: 1048576,
      }),
    });
    new FakeTerminalController(ctx);

    const host = new SandboxHost({
      directory,
      base,
      mode: "native",
      allowLocalHost: true,
    });
    const loaded = await host.request({ scope: "global", op: "load" });
    await host.request({
      scope: "global",
      op: "save",
      revision: loaded.revision,
      text: loaded.text + LF + assetsToml + LF,
    });
    const policyFor = (id) => ({
      sessionId: id,
      workspaceRoot: directory,
      mode: "workspace-write",
    });
    const pluginCtx = ctx.plugin((scope) => {
      attachSidebarTerminals(scope, host, (session) => policyFor(session.id));
    });
    t.after(async () => {
      try {
        await host.close();
      } finally {
        await ctx.fiber.dispose();
        await rm(directory, { recursive: true, force: true });
      }
    });

    // 1. Local session still routes to local subprocess/workingDirectory.
    host.attach(policyFor("local-sess"));
    assert.equal(host.local("local-sess"), true);
    const localAgent = { id: "local-sess", session: { id: "local-sess" }, ctx };
    const tc = ctx.get("terminalController");
    assert.equal(tc.environment(localAgent).cwd, directory);
    const localShells = await tc.shells(localAgent, AbortSignal.timeout(5000));
    assert.equal(localShells[0].path, "/host-only/remote-terminal/remote ssh");
    assert.ok(localCalls.includes("resolveExecutable:/host-only/remote-terminal/remote ssh"));
    localCalls.length = 0;

    // 2. Sandbox session connects directly without prior turn, discovers /bin/bash only.
    host.attach(policyFor("sb-sess"), undefined, false, undefined, true, false);
    assert.equal(host.local("sb-sess"), false);
    assert.equal(await host.live("sb-sess"), undefined);
    const sbAgent = { id: "sb-sess", session: { id: "sb-sess" }, ctx };
    assert.equal(tc.environment(sbAgent).cwd, "/");

    const sbShells = await tc.shells(sbAgent, AbortSignal.timeout(15000));
    assert.ok(sbShells.length >= 1);
    assert.equal(sbShells[0].name, "bash");
    assert.match(sbShells[0].path, new RegExp("/bash$"));
    assert.ok(!sbShells.some((s) => s.path.includes("remote ssh")));
    assert.equal(localCalls.length, 0, "sandbox mode must never call local subprocess");

    // Even if a stale host shellPath (e.g. dsh-remote) or omitted shellPath is passed,
    // sandbox mode ignores host config.shell and connects directly to guest bash.
    const { cwd, handle } = await tc.create(
      sbAgent,
      { id: "term-1", shellPath: "/host-only/remote-terminal/remote ssh", cols: 80, rows: 24 },
      AbortSignal.timeout(15000),
    );
    assert.equal(cwd, "/");
    assert.ok(handle.pid > 0);
    // Environment switching is locked while terminal is open.
    assert.equal(host.routeInfo("sb-sess", await host.live("sb-sess")).locked, true);

    // 3. Interactive bash opens at sandbox view root with ./assets and ./workspace directly visible.
    const out1Promise = readUntil(handle.output, /TERM_FILE_WRITTEN/);
    await handle.write(
      `test -t 0 && echo PTY_YES; cat ./assets/hello.txt; echo; echo from-term > workspace/term.txt; test ! -f ${JSON.stringify(join(directory, "local-only.txt"))} && echo HOST_ISOLATED; echo TERM_FILE_"WRITTEN"` + CR,
    );
    const out1 = await out1Promise;
    assert.match(out1, /PTY_YES/);
    assert.match(out1, /from-assets/);
    assert.match(out1, /HOST_ISOLATED/);

    await handle.resize(100, 35);
    const sizeOutPromise = readUntil(handle.output, /35 100/);
    await handle.write("stty size" + CR);
    await sizeOutPromise;

    // 4. Foreground activity & SIGINT interruption.
    await handle.write("sleep 30" + CR);
    await sleep(250);
    const busy = await handle.inspectActivity();
    assert.equal(busy.state, "busy");
    const sigPgid = await handle.signalForeground("SIGINT");
    assert.ok(sigPgid > 0);
    const afterIntPromise = readUntil(handle.output, /AFTER_SIGINT/);
    await handle.write("echo AFTER_SIGINT" + CR);
    await afterIntPromise;

    // 5. Check Bash routing and concurrent guest access while the PTY stays open.
    const w = await host.live("sb-sess");
    assert.ok(w?.guest);
    const guestCwd = await w.guest.ready;
    const services = {
      execHosts: {
        handle: (id) => id,
        capabilities: async () => ({
          cwd: guestCwd,
          sandbox: { enforcement: "none", runners: [] },
        }),
      },
      sandboxPolicy: { resolve: () => policyFor("sb-sess") },
    };
    const command =
      "cat workspace/term.txt && cat ./assets/hello.txt && echo from-agent > workspace/agent.txt";
    const signal = AbortSignal.timeout(10000);
    const delegated = Symbol("DSH runner");
    const bashResult = await nativeBash(
      ctx,
      host,
      services,
      {
        agent: sbAgent,
        host: { id: "best-1", cwd: guestCwd },
        definition: { host: "bound" },
        signal,
        arguments: { command },
      },
      async () => delegated,
    );
    const expected = ["from-term", "from-assets"].join(LF);
    if (w.box.backend.name === "linux") {
      // Linux keeps DSH's runner policy. This fixture has no DSH runner,
      // so verify delegation and exercise the shared guest view separately.
      assert.equal(bashResult, delegated);
      const result = await w.guest.view.bash(
        ctx.get("shell").resolve({ command }),
        "/",
        signal,
      );
      assert.equal(result.exitCode, 0, result.stderr);
      assert.equal(result.stdout.trim(), expected);
    } else {
      assert.notEqual(bashResult, delegated);
      assert.equal(bashResult.isError, false);
      assert.equal(bashResult.value.exitCode, 0);
      assert.equal(bashResult.value.stdout.text.trim(), expected);
    }
    assert.deepEqual(localCalls, []);

    // 6. Workspace browsing works while terminal is open; turn checkpoint preserves live terminal!
    const rootListing = await workspaceAction(host, {
      scope: "session:sb-sess",
      op: "workspace/list",
    });
    assert.ok(rootListing.entries.some((e) => e.name === "assets"));
    assert.ok(rootListing.entries.some((e) => e.name === "workspace"));
    const listing = await workspaceAction(host, {
      scope: "session:sb-sess",
      op: "workspace/list",
      id: "/workspace",
    });
    assert.ok(listing.entries.some((e) => e.name === "term.txt"));
    assert.ok(listing.entries.some((e) => e.name === "agent.txt"));
    const cp = await host.checkpoint("sb-sess", "1");
    assert.ok(cp);

    // Terminal is STILL alive and sees the file written by Agent bash!
    const seeAgentPromise = readUntil(handle.output, /from-agent/);
    await handle.write("cat workspace/agent.txt" + CR);
    await seeAgentPromise;

    // 7. Agent-opened terminal (openForAgent) also works inside the sandbox without host confine!
    const agentTerm = await tc.openForAgent(
      sbAgent,
      {
        title: "agent-shell",
        cols: 80,
        rows: 24,
        policy: policyFor("sb-sess"),
        preferredShells: ["bash"],
      },
      AbortSignal.timeout(15000),
    );
    const agentOutPromise = readUntil(agentTerm.handle.output, /from-term/);
    await agentTerm.handle.write("cat workspace/term.txt" + CR);
    await agentOutPromise;
    await agentTerm.handle.terminate();

    // 8. Closing the last terminal commits workspace & unlocks route switching.
    await handle.terminate();
    const exit = await handle.done;
    assert.ok(exit.exitCode !== undefined);
    // Allow idle checkpoint microtask to settle.
    for (let i = 0; i < 40; i++) {
      if (!host.routeInfo("sb-sess", await host.live("sb-sess")).locked) break;
      await sleep(50);
    }
    assert.equal(host.routeInfo("sb-sess", await host.live("sb-sess")).locked, false);

    // Dispose and re-attach: files written in sidebar terminal & agent bash persisted in journal!
    await host.disposeSession("sb-sess");
    host.attach(policyFor("sb-sess"), undefined, false, undefined, true, false);
    assert.equal(
      await host.withSession("sb-sess", (world) =>
        world.session.vfs.readFile("/workspace/term.txt"),
      ),
      "from-term" + LF,
    );
    assert.equal(
      await host.withSession("sb-sess", (world) =>
        world.session.vfs.readFile("/workspace/agent.txt"),
      ),
      "from-agent" + LF,
    );

    // 9. Disposing plugin cleanly restores original TerminalController methods.
    await pluginCtx.dispose();
    assert.equal(tc.environment(sbAgent).cwd, directory);
  },
);
