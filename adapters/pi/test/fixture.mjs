import assert from "node:assert/strict";
import { mkdtemp, mkdir, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import {
  createAgentSession,
  DefaultResourceLoader,
  SessionManager,
} from "@earendil-works/pi-coding-agent";

export async function fixture(
  t,
  { extensions = ["pi"], temporary = false, tools } = {},
) {
  const base = await mkdtemp(join(tmpdir(), "best-pi-"));
  const cwd = join(base, "project"),
    agentDir = join(base, "profile");
  await mkdir(cwd);
  const env = [
    "PI_CODING_AGENT_DIR",
    "BEST_PI_MEMORY_CAPTURE",
    "BEST_PI_MEMORY_SCOPE",
  ];
  const previous = env.map((k) => process.env[k]);
  for (const key of env) delete process.env[key];
  process.env.PI_CODING_AGENT_DIR = agentDir;
  const errors = [],
    cleanups = [];
  let sequence = 0;
  t.after(async () => {
    for (const close of cleanups) await close();
    env.forEach((key, i) => {
      if (previous[i] === undefined) delete process.env[key];
      else process.env[key] = previous[i];
    });
    await rm(base, { recursive: true, force: true });
    assert.deepEqual(errors, []);
  });
  const manager = () =>
    temporary
      ? SessionManager.inMemory(cwd)
      : SessionManager.create(cwd, join(agentDir, "sessions"));
  const primary = manager();
  async function start(sessionManager = primary, sessionStartEvent) {
    const loader = new DefaultResourceLoader({
      cwd,
      agentDir,
      additionalExtensionPaths: extensions.map((name) =>
        fileURLToPath(new URL("../../" + name + "/", import.meta.url)),
      ),
      noExtensions: true,
      noSkills: true,
      noPromptTemplates: true,
      noThemes: true,
      noContextFiles: true,
    });
    await loader.reload();
    assert.deepEqual(loader.getExtensions().errors, []);
    assert.equal(loader.getExtensions().extensions.length, extensions.length);
    const { session } = await createAgentSession({
      cwd,
      agentDir,
      resourceLoader: loader,
      tools,
      sessionManager,
      sessionStartEvent,
    });
    const notices = [];
    await session.bindExtensions({
      onError: (e) => errors.push(e.message),
      uiContext: {
        setStatus() {},
        notify(text) {
          notices.push(text);
        },
      },
    });
    const runner = session.extensionRunner;
    let closed = false;
    async function close() {
      if (closed) return;
      closed = true;
      try {
        await runner.emit({ type: "session_shutdown", reason: "quit" });
      } finally {
        session.dispose();
      }
    }
    cleanups.push(close);
    assert.deepEqual(errors, []);
    async function tool(name, params, signal) {
      const tool = session.agent.state.tools.find((x) => x.name === name);
      assert.ok(tool, "Missing active tool: " + name);
      return tool.execute("call-" + name + "-" + ++sequence, params, signal);
    }
    async function command(
      args,
      name = extensions[0] === "pi" ? "best-workspace" : "best-memory",
    ) {
      await runner
        .getCommand(name)
        .handler(args, runner.createCommandContext());
      return notices.at(-1);
    }
    return { session, runner, close, tool, command };
  }
  return { start, manager, primary, cwd, agentDir };
}
