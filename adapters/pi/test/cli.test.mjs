import { spawn } from "node:child_process";
import { once } from "node:events";
import { mkdtemp, rm, readdir } from "node:fs/promises";
import { createInterface } from "node:readline";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import assert from "node:assert/strict";
import test from "node:test";

test(
  "standalone Pi CLI loads both local packages, switches sessions and runs offline",
  { timeout: 30000 },
  async (t) => {
    const dir = await mkdtemp(join(tmpdir(), "pi-cli-"));
    const adapter = fileURLToPath(new URL("../", import.meta.url));
    const proc = spawn(
      join(adapter, "node_modules/.bin/pi"),
      [
        "--mode",
        "rpc",
        "--no-session",
        "--no-extensions",
        "-e",
        adapter,
        "-e",
        join(adapter, "../pi-memory"),
      ],
      {
        cwd: dir,
        env: {
          PATH: process.env.PATH,
          HOME: dir,
          PI_CODING_AGENT_DIR: join(dir, "agent"),
          PI_OFFLINE: "1",
          PI_SKIP_VERSION_CHECK: "1",
        },
        stdio: ["pipe", "pipe", "ignore"],
      },
    );
    const exited = once(proc, "exit");
    const lines = createInterface({ input: proc.stdout })[
      Symbol.asyncIterator
    ]();
    t.after(async () => {
      proc.kill();
      await exited;
      await rm(dir, { recursive: true, force: true });
    });
    let number = 0;
    const notices = [];
    async function rpc(type, args = {}) {
      const id = String(++number);
      proc.stdin.write(JSON.stringify({ id, type, ...args }) + "\n");
      for (;;) {
        const { value, done } = await lines.next();
        assert.equal(done, false, "Pi exited before replying");
        const msg = JSON.parse(value);
        if (msg.method === "notify") notices.push(msg.message);
        if (msg.type === "response" && msg.id === id) {
          assert.equal(msg.success, true, msg.error);
          return msg.data;
        }
      }
    }
    const commands = (await rpc("get_commands")).commands.map((c) => c.name);
    assert.ok(
      commands.includes("best-workspace") && commands.includes("best-memory"),
    );
    async function prompt(message) {
      const { disposition } = await rpc("prompt", { message });
      assert.equal(disposition, "handled");
      return notices.at(-1);
    }
    const bash = async (command) =>
      (await rpc("bash", { command })).output.trim();
    assert.match(await prompt("/best-workspace status"), /^work\//);
    assert.equal(await bash("echo hello > sample && cat sample"), "hello");
    assert.equal((await readdir(dir)).includes("sample"), false);
    await prompt("/best-workspace save one");
    await bash("echo updated > sample");
    assert.match(await prompt("/best-workspace diff one"), /sample/);
    await prompt("/best-workspace restore one");
    assert.equal(await bash("cat sample"), "hello");
    await prompt("/best-memory remember caramel lime");
    assert.match(await prompt("/best-memory search caramel"), /lime/);
    await rpc("new_session");
    assert.equal(await prompt("/best-memory search caramel"), "[]");
    assert.equal(await bash("test ! -e sample && echo empty"), "empty");
  },
);
