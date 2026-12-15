import type { Agent, AgentTool } from "@earendil-works/pi-agent-core";
import { obj, str } from "@earendil-works/pi-schema";
import type { SandboxResult } from "./contracts.mjs";
import { commands, type Runner, type ToolOptions } from "./harness.mjs";

const parameters = obj({ code: str({ minLength: 1 }) });
/** Bind the enabled runtime tools to an existing session. Keep it open for the entire agent run. */
export function sandboxTools(
  session: Runner,
  options: ToolOptions = {},
): AgentTool<typeof parameters, SandboxResult>[] {
  return commands(session, options).map(({ name, description, run }) => ({
    name,
    label: name,
    description,
    parameters,
    executionMode: "sequential",
    replay: "never",
    async execute(callId, { code }, signal) {
      const details = await run(code, signal, callId);
      return {
        content: [{ type: "text", text: JSON.stringify(details) }],
        details,
        isError: details.exitCode !== 0,
      };
    },
  }));
}

/** Attach tools to an existing Pi agent. The disposer only removes this registration. */
export function attachSandboxTools(
  agent: Pick<Agent, "state">,
  session: Runner,
  options: ToolOptions = {},
) {
  const additions = sandboxTools(session, options);
  const current = agent.state.tools ?? [];
  if (current.some((tool) => additions.some((next) => next.name === tool.name)))
    throw Error("Sandbox tools already registered");
  agent.state.tools = [...current, ...additions];
  return () => {
    agent.state.tools = (agent.state.tools ?? []).filter(
      (tool) => !additions.some((next) => tool === next),
    );
  };
}
