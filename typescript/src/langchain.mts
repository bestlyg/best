import { tool } from "@langchain/core/tools";
import { z } from "zod";
import { commands, type Runner, type ToolOptions } from "./harness.mjs";

/** Bind Bash and Python tools to an existing session. Keep it open for the entire agent run. */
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
