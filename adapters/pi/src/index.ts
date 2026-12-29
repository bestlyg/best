import type {
  ExtensionAPI,
  ExtensionContext,
} from "@earendil-works/pi-coding-agent";
import { registerTools } from "./tools.js";
import { Workspace } from "./workspace.js";

export default function bestSandbox(pi: ExtensionAPI) {
  let current: { id: string; workspace: Workspace } | undefined;
  // Commands, !, model tools and lifecycle transitions share the same queue.
  let tail = Promise.resolve();
  function serialize<T>(fn: () => Promise<T>) {
    const task = tail.then(fn);
    tail = task.then(
      () => {},
      () => {},
    );
    return task;
  }
  async function close() {
    const previous = current;
    current = undefined;
    await previous?.workspace.close();
  }
  function use<T>(
    ctx: ExtensionContext,
    fn: (workspace: Workspace) => Promise<T>,
  ) {
    const id = ctx.sessionManager.getSessionId();
    return serialize(async () => {
      if (!current || current.id !== id)
        throw Error("BestSandbox session is unavailable");
      return fn(current.workspace);
    });
  }

  pi.on("session_start", (event, ctx) =>
    serialize(async () => {
      await close();
      current = {
        id: ctx.sessionManager.getSessionId(),
        workspace: await Workspace.open(ctx, event),
      };
      ctx.ui.setStatus("best-sandbox", "BestSandbox · /workspace");
    }),
  );
  pi.on("session_shutdown", () => serialize(close));
  pi.on("before_agent_start", (event) => {
    event.systemPromptOptions.appendSystemPrompt +=
      "\nBestSandbox: file tools and Bash share a private /workspace. Use relative paths. The host project is not mounted.";
  });
  registerTools(pi, (ctx, fn) =>
    use(ctx, async (workspace) => fn(await workspace.connect())),
  );
  pi.registerCommand("best-workspace", {
    description: "BestSandbox: status | save NAME | diff NAME | restore NAME",
    async handler(args, ctx) {
      const message = await use(ctx, (workspace) => workspace.command(args));
      ctx.ui.notify(message, "info");
    },
  });
}
