import {
  defineTool,
  type ToolDefinition,
  type ToolsService,
} from "@deepseek-ai/dsh-tools";
import { commands, type Runner, type ToolOptions } from "./harness.mjs";

/** Bind the enabled runtime tools to an existing session. Keep it open for the entire agent run. */
export function sandboxTools(
  session: Runner,
  options: ToolOptions = {},
): ToolDefinition[] {
  return commands(session, options).map(({ name, description, run }) =>
    defineTool({
      name,
      description,
      parameters: { code: { type: "string", required: true } },
      output: {
        schema: { type: "string" },
        render: (_args, value) => [{ type: "text", text: value }],
      },
      async execute({ code }, exec) {
        return JSON.stringify(await run(code, exec.signal, exec.callId));
      },
    }),
  );
}

/** Register in the caller's DSH scope and release all registered tools together. */
export function registerSandboxTools(
  ctx: { tools: Pick<ToolsService, "register"> },
  session: Runner,
  options: ToolOptions = {},
) {
  const disposers: Array<() => void> = [];
  const dispose = () => {
    while (disposers.length) disposers.pop()!();
  };
  try {
    for (const tool of sandboxTools(session, options))
      disposers.push(ctx.tools.register(tool));
    return dispose;
  } catch (error) {
    dispose();
    throw error;
  }
}

/**
 * Mount with ctx.plugin(sandboxPlugin(session)). DSH binds the registrations
 * to the plugin fiber and disposes them when the plugin is unloaded.
 */
export function sandboxPlugin(session: Runner, options: ToolOptions = {}) {
  return {
    name: "best-sandbox",
    inject: ["tools"],
    apply(ctx: { tools: Pick<ToolsService, "register"> }) {
      registerSandboxTools(ctx, session, options);
    },
  };
}
