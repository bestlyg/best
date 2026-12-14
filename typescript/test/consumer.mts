import { Sandbox, type SandboxResult } from "best-sandbox";
import { sandboxTools as langchain } from "best-sandbox/langchain";
import { sandboxTools as pi } from "best-sandbox/piagent";
import { registerSandboxTools } from "best-sandbox/dsh";
import type { Context } from "@deepseek-ai/cordis";
declare const ctx: Context;
const box = Sandbox.create({ services: { double: (_, x: number) => 2 * x } });
const s = await box.spawn();
const answer: number = await s.call("double", 21);
const cmd: SandboxResult = await s.python("print(42)");
await langchain(s)[0].invoke({ code: "echo hi" });
await pi(s)[1].execute("sample", { code: "print(2)" });
const dispose = registerSandboxTools(ctx, s);
dispose();
await s.close();
await box.close();
// @ts-expect-error Unregistered service.
await s.call("missing", 1);
// @ts-expect-error Wrong parameter type.
await s.call("double", "x");
