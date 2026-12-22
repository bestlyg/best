// A private child process executes commands for the application's existing DSH bash tool.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { createInterface } from "node:readline";
import { resolve } from "node:path";
import { ToolCallId } from "@deepseek-ai/dsh-llm/brand";
import { defineTool, type ToolExecutionToken } from "@deepseek-ai/dsh-tools";

const worker = spawn(
  "uv",
  ["run", "--isolated", "--locked", "--no-dev", "python", "main.py", "--stdio"],
  {
    cwd: resolve(import.meta.dirname, "../dsh-py"),
    stdio: ["pipe", "pipe", "inherit"],
  },
);
const closed = once(worker, "close");
const replies = createInterface({ input: worker.stdout })[
  Symbol.asyncIterator
]();
let busy = false;
const bash = defineTool({
  name: "bash",
  description: "Run a shell command and return its output.",
  parameters: { command: { type: "string", required: true } },
  output: {
    schema: { type: "string" },
    render: (_, text) => [{ type: "text", text }],
  },
  async execute({ command }, { callId, signal }) {
    signal.throwIfAborted();
    if (busy) throw Error("This demo accepts one call at a time");
    busy = true;
    const stop = () => worker.kill();
    signal.addEventListener("abort", stop, { once: true });
    try {
      worker.stdin.write(JSON.stringify({ command, callId }) + "\n");
      const reply = await replies.next();
      signal.throwIfAborted();
      if (reply.done) throw Error("Python worker closed");
      const result = JSON.parse(reply.value);
      assert.equal(result.call_id, callId);
      if (result.exit_code !== 0)
        throw Error(result.stderr || "Exit " + result.exit_code);
      return String(result.stdout);
    } finally {
      busy = false;
      signal.removeEventListener("abort", stop);
    }
  },
});

async function call(command: string, id: string) {
  const callId = ToolCallId(id);
  return bash.execute(
    { command },
    {
      name: bash.name,
      arguments: { command },
      callId,
      rootCallId: callId,
      token: Symbol() as ToolExecutionToken,
      signal: AbortSignal.timeout(30000),
      deferContext() {},
      concludeTurn() {},
    },
  );
}

try {
  assert.equal(bash.name, "bash");
  await call("echo 21 > workspace/value", "one");
  const output = await call("echo $((2 * $(cat workspace/value)))", "two");
  assert.ok(typeof output === "string");
  assert.equal(output.trim(), "42");
  console.log("DSH → Python", output.trim());
} finally {
  worker.stdin.end();
  const [status] = await closed;
  assert.equal(status, 0);
}
