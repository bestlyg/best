import {
  Sandbox,
  MemoryVolume,
  VirtualFileSystem,
  type Mounts,
  NodeRuntime,
  BashRuntime,
  PythonRuntime,
  type RuntimeKind,
  type SandboxResult,
} from "best-sandbox";
import {
  sandboxTools as langchain,
  sandboxMiddleware,
} from "best-sandbox/langchain";
import { sandboxTools as pi, attachSandboxTools } from "best-sandbox/piagent";
import { registerSandboxTools, sandboxPlugin } from "best-sandbox/dsh";
import type { Context } from "@deepseek-ai/cordis";
import type { Agent } from "@earendil-works/pi-agent-core";
import { createAgent } from "langchain";
import type { BaseChatModel } from "@langchain/core/language_models/chat_models";
declare const ctx: Context;
declare const agent: Agent;
declare const model: BaseChatModel;
const input = new MemoryVolume({ rate: "6" });
const mounts: Mounts = { "/catalog": input };
const fs = new VirtualFileSystem(mounts);
fs.mount("/data", input);
const box = Sandbox.create({
  mounts,
  services: { double: (_, x: number) => 2 * x },
});
const s = await box.spawn({
  sessionId: "job",
  executionId: "first",
  mounts: { "/input": input },
});
// @ts-expect-error A mount table is read-only.
mounts["/other"] = input;
// @ts-expect-error An array cannot serve as the mount table.
Sandbox.create({ mounts: [] });
// @ts-expect-error Mount keys must be absolute paths.
await box.spawn({ mounts: { input } });
// @ts-expect-error Mount values must implement Volume.
new VirtualFileSystem({ "/input": "data" });
const jsBox = Sandbox.create({
  runtimes: [new BashRuntime(), new PythonRuntime(), new NodeRuntime()],
});
const js = await jsBox.spawn();
const kind: RuntimeKind = js.runtimes[2];
const output: SandboxResult = await js.run(kind, "console.log(42)");
await js.js("console.log(process.env.LABEL)", { env: { LABEL: "js" } });
// @ts-expect-error Runtime names are a closed set.
await js.run("ruby", "invalid");
// @ts-expect-error Session runtime selections are immutable.
js.runtimes.push("js");
await js.close();
await jsBox.close();
const key: string = s.scope.identity.key;
const task: string | undefined = s.scope.env.TASK;
await s.bash('echo "$TASK"', { env: { TASK: "compile" } });
// @ts-expect-error Host callbacks have read-only access.
s.scope.env.TASK = "override";
// @ts-expect-error Process environments contain string values.
await s.ts("console.log(1)", { env: { NUMBER: 1 } });
const version: number = s.scope.identity.version;
const path: string = s.scope.storage.session;
Sandbox.create({ identity: "build" });
Sandbox.create({ identity: { key: "build", version: 2 } });
// @ts-expect-error Legacy identity fields cannot define an isolation key.
Sandbox.create({ identity: { userId: "old" } });
// @ts-expect-error Use sessionId to group runs.
await box.spawn({ conversationId: "old" });
const answer: number = await s.call("double", 21);
const cmd: SandboxResult = await s.ts("console.log(42)");
await langchain(s)[0].invoke({ code: "echo hi" });
await pi(s)[1].execute("sample", { code: "console.log(2)" });
const dispose = registerSandboxTools(ctx, s);
dispose();
const plugin = ctx.plugin(sandboxPlugin(s));
await plugin;
await plugin.dispose();
const detach = attachSandboxTools(agent, s);
detach();
createAgent({ model, middleware: [sandboxMiddleware(s)] });
await s.close();
await box.close();
// @ts-expect-error Unregistered service.
await s.call("missing", 1);
// @ts-expect-error Wrong parameter type.
await s.call("double", "x");
