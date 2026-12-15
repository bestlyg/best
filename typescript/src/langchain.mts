import { tool } from "@langchain/core/tools";
import { createMiddleware, SystemMessage } from "langchain";
import { z } from "zod";
import { commands, type Runner, type ToolOptions } from "./harness.mjs";

/** Bind the enabled runtime tools to an existing session. Keep it open for the entire agent run. */
export function sandboxTools(session: Runner, options: ToolOptions = {}) {
  const schema = z.strictObject({ code: z.string().min(1) });
  return commands(session, options).map(({ name, description, run }) =>
    tool(
      async ({ code }, config) =>
        JSON.stringify(await run(code, config.signal)),
      { name, description, schema },
    ),
  );
}

/**
 * Supply tools to a LangChain agent and extend its system message per request.
 * Scope the middleware to one agent and keep its caller-owned session open.
 */
export function sandboxMiddleware(session: Runner, options: ToolOptions = {}) {
  const tools = sandboxTools(session, options);
  const guidance =
    "Use the sandbox tools for code execution. Keep files under workspace/ and check exitCode before using command output.";
  return createMiddleware({
    name: "SandboxMiddleware",
    tools,
    wrapModelCall(request, handler) {
      if (
        !request.tools.some(
          (t) => "name" in t && tools.some((tool) => tool.name === t.name),
        )
      )
        return handler(request);
      const { systemPrompt, systemMessage } = request;
      const original = systemMessage ?? new SystemMessage(systemPrompt ?? "");
      return handler({
        ...request,
        systemMessage: original.concat("\n\n" + guidance),
      });
    },
  });
}
